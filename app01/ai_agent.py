"""
AI Agent - 站内智能问答（RAG）核心引擎。

设计目标：
1. 零额外依赖：检索层用纯 Python 实现 BM25，生成层默认 Mock 模式，无密钥也能运行演示。
2. 可平滑升级：预留 OpenAI 兼容接口（百炼 / DeepSeek / OpenAI），填入环境变量即可切换真实大模型。
3. 与业务结合：检索语料来自 Article 表，回答附带引用来源，可回溯到站内文章。

流程：文章 → 清洗分块 → 建立 BM25 索引 → 召回 Top-K → 拼接上下文 → LLM 生成 → 带引用回答
"""
import math
import os
import re
import time
from collections import Counter

from bs4 import BeautifulSoup

from app01 import models

# ---------------------------------------------------------------------------
# 文本处理
# ---------------------------------------------------------------------------
# 中文按单字切分 + 相邻二字词，英文/数字按单词切分。无需 jieba 等分词依赖。
_EN_TOKEN = re.compile(r'[a-zA-Z0-9]+')


def tokenize(text):
    """轻量分词：中文单字 + 二元词，英文数字整词。"""
    if not text:
        return []
    tokens = []
    for seg in _EN_TOKEN.findall(text):
        tokens.append(seg.lower())
    chinese = re.sub(r'[a-zA-Z0-9\s\W_]+', ' ', text)
    for word in chinese.split():
        if len(word) == 1:
            tokens.append(word)
        else:
            tokens.extend(word)
            tokens.extend(word[i:i + 2] for i in range(len(word) - 1))
    return tokens


def strip_html(html):
    """用 BeautifulSoup 去除 HTML 标签与脚本，提取纯文本（复用项目已有依赖）。"""
    if not html:
        return ''
    soup = BeautifulSoup(html, 'html.parser')
    for tag in soup(['script', 'style']):
        tag.decompose()
    return soup.get_text(separator=' ', strip=True)


def split_chunks(text, size=300, overlap=50):
    """按字符数切块并保留重叠，避免长文章超出上下文。"""
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) <= size:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + size])
        if start + size >= len(text):
            break
        start += size - overlap
    return chunks


# ---------------------------------------------------------------------------
# BM25 检索
# ---------------------------------------------------------------------------
class BM25Index:
    """纯 Python BM25 倒排索引，K1/B 为经验参数。"""

    def __init__(self, k1=1.5, b=0.75):
        self.k1 = k1
        self.b = b
        self.docs = []          # [{'text', 'article_id', 'title', 'author', 'url'}]
        self.doc_tokens = []    # 每篇文档的词频 Counter
        self.doc_len = []
        self.avgdl = 0.0
        self.df = Counter()
        self.idf = {}

    def build(self, documents):
        self.docs = documents
        self.doc_tokens = [Counter(tokenize(d['text'])) for d in documents]
        self.doc_len = [sum(t.values()) for t in self.doc_tokens]
        self.avgdl = sum(self.doc_len) / len(documents) if documents else 0.0
        for tf in self.doc_tokens:
            self.df.update(tf.keys())
        n = len(documents)
        for term, freq in self.df.items():
            self.idf[term] = math.log(1 + (n - freq + 0.5) / (freq + 0.5))

    def search(self, query, top_k=3, min_score=2.0, min_matched=2):
        if not self.docs:
            return []
        q_tokens = [t for t in tokenize(query) if t in self.idf]
        if not q_tokens:
            return []
        scored = []
        for i, tf in enumerate(self.doc_tokens):
            score = 0.0
            matched = 0
            for term in q_tokens:
                freq = tf.get(term, 0)
                if not freq:
                    continue
                matched += 1
                denom = freq + self.k1 * (1 - self.b + self.b * self.doc_len[i] / (self.avgdl or 1))
                score += self.idf[term] * (freq * (self.k1 + 1)) / denom
            # 双重过滤：分数阈值 + 最少命中词数，避免通用词偶发重合导致答非所问
            if score >= min_score and matched >= min_matched:
                scored.append((score, i))
        scored.sort(reverse=True)
        results = []
        for score, i in scored[:top_k]:
            d = dict(self.docs[i])
            d['score'] = round(score, 4)
            results.append(d)
        return results


# ---------------------------------------------------------------------------
# 生成层：统一 Provider 接口
# ---------------------------------------------------------------------------
class BaseProvider:
    name = 'base'

    def generate(self, question, context_docs):
        raise NotImplementedError


class MockProvider(BaseProvider):
    """
    无密钥占位实现：基于召回片段做抽取式回答。
    输出结构与真实大模型一致（结论 + 要点 + 引用），便于前端与后续升级共用。
    """

    name = 'mock'

    def generate(self, question, context_docs):
        if not context_docs:
            return (
                '抱歉，站内暂时没有与这个问题相关的文章。'
                '你可以先发布相关文章，或换一个关键词再试。'
            )
        lines = ['根据站内相关文章，我为你整理了以下信息：', '']
        for i, doc in enumerate(context_docs, 1):
            snippet = doc['text']
            if len(snippet) > 220:
                snippet = snippet[:220] + '…'
            lines.append('{}. 《{}》（作者：{}）'.format(i, doc['title'], doc['author']))
            lines.append('   {}'.format(snippet))
            lines.append('')
        lines.append('以上来自 {} 篇文章，可点击引用来源查看原文。'.format(len(context_docs)))
        return '\n'.join(lines)


class OpenAICompatProvider(BaseProvider):
    """
    OpenAI 兼容接口，适用于百炼 / DeepSeek / OpenAI。
    通过环境变量 AI_API_KEY / AI_BASE_URL / AI_MODEL 配置。
    用标准库 urllib 调用，不引入 requests/openai 等额外依赖。
    """

    name = 'openai-compatible'

    def __init__(self):
        self.api_key = os.environ.get('AI_API_KEY', '')
        self.base_url = os.environ.get('AI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
        self.model = os.environ.get('AI_MODEL', 'gpt-3.5-turbo')

    def generate(self, question, context_docs):
        import json
        from urllib import request, error

        context = '\n\n'.join(
            '[{}] 标题：{}\n内容：{}'.format(i, d['title'], d['text'][:1200])
            for i, d in enumerate(context_docs, 1)
        ) or '（无相关文档）'
        system = (
            '你是博客站的智能问答助手。只依据提供的站内文章内容回答问题，'
            '不要编造信息；若资料不足请如实说明。回答末尾用 [编号] 标注引用来源。'
        )
        payload = {
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': '站内资料：\n{}\n\n问题：{}'.format(context, question)},
            ],
            'temperature': 0.3,
        }
        req = request.Request(
            '{}/chat/completions'.format(self.base_url),
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Authorization': 'Bearer {}'.format(self.api_key),
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            return data['choices'][0]['message']['content'].strip()
        except (error.URLError, KeyError, ValueError) as exc:
            return '模型调用失败（{}）。请检查 AI_API_KEY / AI_BASE_URL 配置，或改用 Mock 模式。'.format(exc)


def get_provider():
    """按环境变量选择生成后端；默认 Mock，保证零配置可运行。"""
    mode = os.environ.get('AI_PROVIDER', 'mock').lower()
    if mode in ('openai', 'compatible', 'bailian', 'deepseek'):
        return OpenAICompatProvider()
    return MockProvider()


# ---------------------------------------------------------------------------
# Agent 编排
# ---------------------------------------------------------------------------
class RAGAgent:
    """检索增强问答 Agent：构建索引 → 召回 → 生成 → 返回带引用的结果。"""

    def __init__(self, provider=None):
        self.provider = provider or get_provider()
        self.index = None
        self._built_at = 0

    def build_index(self, force=False):
        """从 Article 表构建索引，5 分钟内复用缓存，避免每次提问都全表扫描。"""
        now = time.time()
        if self.index is not None and not force and now - self._built_at < 300:
            return
        articles = models.Article.objects.filter(
            is_deleted=False
        ).select_related('blog__userinfo').order_by('-id')

        documents = []
        for article in articles:
            plain = strip_html(article.content)
            username = getattr(article.blog.userinfo, 'username', 'unknown') if article.blog else 'unknown'
            for chunk in split_chunks(plain):
                documents.append({
                    'text': chunk,
                    'article_id': article.id,
                    'title': article.title,
                    'author': username,
                    'url': '/{}/p/{}/'.format(username, article.id),
                })
        index = BM25Index()
        index.build(documents)
        self.index = index
        self._built_at = now

    def ask(self, question, top_k=3):
        question = (question or '').strip()
        if not question:
            return {'answer': '请输入你的问题。', 'sources': [], 'provider': self.provider.name}
        self.build_index()
        docs = self.index.search(question, top_k=top_k)
        answer = self.provider.generate(question, docs)
        sources = [
            {'title': d['title'], 'author': d['author'], 'url': d['url'], 'score': d['score']}
            for d in docs
        ]
        return {'answer': answer, 'sources': sources, 'provider': self.provider.name}


# 全局单例：进程内复用索引缓存
_agent = None


def get_agent():
    global _agent
    if _agent is None:
        _agent = RAGAgent()
    return _agent
