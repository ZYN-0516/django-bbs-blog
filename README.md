# Django BBS —— 多用户博客社区系统

一个基于 Django 从零实现的多用户博客平台（BBS），参照博客园的核心产品形态，覆盖用户体系、个人站点、文章创作、分类标签、时间归档、评论回复、点赞点踩与作者后台等完整业务链路。

> 面向简历展示：本项目包含 10 个数据模型、25+ 路由接口、16 个页面模板，重点体现 Django ORM 高级用法、原子计数更新、表单校验、AJAX 交互、权限控制，以及基于 BM25 的 RAG 智能问答（AI Agent）。

---

## 目录

- [技术栈](#技术栈)
- [核心功能](#核心功能)
- [AI Agent 智能问答](#ai-agent-智能问答)
- [快速开始](#快速开始)
- [项目结构](#项目结构)
- [数据模型](#数据模型)
- [技术实现亮点](#技术实现亮点)
- [接口一览](#接口一览)
- [配置说明](#配置说明)
- [已知限制与改进方向](#已知限制与改进方向)
- [简历使用建议](#简历使用建议)

---

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 后端框架 | Django 4.2+（本项目在 Django 6.1 下验证通过） |
| 数据库 | SQLite（默认，零配置）/ MySQL（可选，环境变量切换） |
| 模板引擎 | Django Templates + Bootstrap 3.4.1 |
| 前端交互 | jQuery 3.7 + AJAX + JsonResponse |
| 图片处理 | Pillow（验证码生成） |
| 文本处理 | BeautifulSoup4（富文本清洗、摘要提取） |
| 用户认证 | Django Auth + 自定义用户模型 `UserInfo` |
| 依赖管理 | requirements.txt + .env 环境变量 |
| AI Agent | BM25 检索（纯 Python 实现）+ 可切换 LLM Provider（Mock / OpenAI 兼容接口） |

---

## 核心功能

### 用户模块
- 注册：表单组件校验（用户名唯一性、密码一致性、手机号正则）、头像上传、自动创建个人站点
- 登录：Pillow 生成 5 位随机图形验证码（大小写字母 + 数字），Session 校验，支持 `next` 跳转
- 密码修改：原密码校验 + 两次新密码一致性校验
- 头像更换：文件字段上传写入 `MEDIA_ROOT`

### 博客与文章模块
- 首页文章流：展示标题、摘要、作者、发布时间、评论数与点赞数
- 个人站点：`/username/` 进入作者主页，支持按分类、标签、年月三种维度筛选
- 文章详情：富文本内容渲染、评论列表、点赞/点踩交互
- 作者后台：文章、分类、标签的新增/编辑/删除，站点信息配置，评论管理

### 互动模块
- 评论与回复：基于 `parent` 自关联字段实现楼中楼回复，AJAX 无刷新提交
- 点赞/点踩：同用户同文章仅允许一次，重复点击可取消，禁止给自己文章投票
- 侧边栏聚合：自定义 `inclusion_tag` + `annotate`/`TruncMonth` 统计分类、标签、月度文章数

### AI Agent 模块
- 基于站内全部文章构建检索索引，用户可用自然语言提问，答案附带可点击的原文引用
- 会话历史持久化（`ChatSession` / `ChatMessage`），支持新建对话与回放
- 默认 Mock 模式零密钥可运行；配置环境变量即可切换真实大模型（百炼 / DeepSeek / OpenAI）

---

## AI Agent 智能问答

基于 RAG（检索增强生成）思路实现的站内智能问答助手，登录后从导航栏「AI 智能问答」进入。

![AI 智能问答](docs/screenshots/ai_chat.png)

### 架构流程

```
文章表 Article
   ↓ BeautifulSoup 清洗 HTML → 按 300 字分块（重叠 50 字）
BM25 倒排索引（纯 Python，中文单字 + 二元词分词）
   ↓ 用户提问 → 相关性打分 → 双重阈值过滤（分数 ≥ 2.0 且命中 ≥ 2 词）
Top-K 文档 → 拼接上下文
   ↓ LLM Provider 生成
带引用来源的回答（可点击跳转原文）
```

### 两种运行模式

| 模式 | 环境变量 | 说明 |
| --- | --- | --- |
| Mock（默认） | `AI_PROVIDER=mock` | 无需密钥，抽取式生成，答案结构与真实模型一致，适合演示与离线开发 |
| 真实模型 | `AI_PROVIDER=openai` + `AI_API_KEY` 等 | OpenAI 兼容接口，支持百炼 / DeepSeek / OpenAI，用标准库 urllib 调用，无额外依赖 |

真实模型配置示例（以阿里云百炼为例）：

```bash
AI_PROVIDER=openai
AI_API_KEY=your-api-key
AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
AI_MODEL=qwen-plus
```

### 关键实现

- **零依赖检索**：BM25 用 `math` + `Counter` 手写，不引入向量库；中文无需 jieba，用单字 + 二元词兼顾召回与精度
- **相关性过滤**：分数阈值 + 最少命中词数双重判断，无关问题返回"站内暂无相关文章"，避免答非所问
- **索引缓存**：进程内缓存 5 分钟，页面提供「刷新文章索引」按钮手动失效
- **可回溯引用**：每条回答记录来源文章标题、作者、链接与 BM25 得分
- **Provider 抽象**：`BaseProvider` 统一接口，`MockProvider` 与 `OpenAICompatProvider` 可无缝切换

### 相关接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/ai/chat/` | 问答页面 |
| POST | `/ai/ask/` | 提问，参数 `question`、`session_id`，返回答案与引用 |
| GET | `/ai/history/` | 会话历史，参数 `session_id` |
| POST | `/ai/new/` | 新建会话 |
| POST | `/ai/rebuild/` | 手动重建索引 |

---

## 界面预览

**首页文章流**

![首页文章流](docs/screenshots/home.png)

**个人站点（含分类、标签、月度归档侧边栏）**

![个人站点](docs/screenshots/site.png)

**文章详情**

![文章详情](docs/screenshots/article_detail.png)

---

## 快速开始

### 1. 克隆与安装

```bash
git clone https://github.com/ZYN-0516/django-bbs-blog.git
cd django-bbs-blog

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 2. 数据库迁移与启动

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

访问 `http://127.0.0.1:8000/home/`，或进入 `http://127.0.0.1:8000/admin/` 管理后台。

默认使用 SQLite，数据库文件为项目根目录下的 `db.sqlite3`，无需额外配置。

可选：执行 `python scripts/seed_demo.py` 生成演示数据（3 个用户、5 篇文章、分类标签与评论），演示账号密码统一为 `Demo12345`。

### 3. 切换到 MySQL（可选）

复制 `.env.example` 为 `.env`，修改如下配置：

```env
DB_ENGINE=mysql
DB_NAME=bbs
DB_USER=root
DB_PASSWORD=your-password
DB_HOST=127.0.0.1
DB_PORT=3306
```

需提前创建名为 `bbs` 的数据库（建议字符集 `utf8mb4`），然后重新执行 `migrate`。

---

## 项目结构

```
django-bbs-blog/
├── bbs/                        # 项目配置
│   ├── settings.py             # 全局配置（环境变量注入敏感信息）
│   ├── urls.py                 # 根路由表（含正则路由）
│   ├── wsgi.py / asgi.py
│   └── __init__.py             # PyMySQL 兼容层
├── app01/                      # 业务应用
│   ├── models.py               # 8 个数据模型
│   ├── views.py                # 全部业务逻辑与视图函数
│   ├── regform.py              # 注册表单组件与钩子校验
│   ├── admin.py                # 后台模型注册
│   ├── templatetags/mytags.py  # 自定义 inclusion_tag
│   └── migrations/             # 数据库迁移文件
├── templates/                  # 页面模板
│   ├── base.html               # 公共基础模板
│   ├── home.html               # 首页文章流
│   ├── site.html               # 个人站点
│   ├── article_detail.html     # 文章详情与互动
│   ├── login.html / register.html
│   └── backend/                # 作者后台页面
├── static/                     # 静态资源（Bootstrap / jQuery / 字体 / 图片）
├── media/                      # 用户上传文件（Git 中仅保留目录占位）
├── requirements.txt
├── .env.example
└── README.md
```

---

## 数据模型

| 模型 | 说明 | 关键字段/关系 |
| --- | --- | --- |
| `Delete`（抽象基类） | 统一逻辑删除 | `is_deleted` |
| `UserInfo` | 自定义用户，继承 `AbstractUser` | `phone`、`avatar`、`create_time`、一对一关联 `Blog` |
| `Blog` | 个人站点 | `site_name`、`site_title`、`site_theme` |
| `Category` | 文章分类 | 外键关联 `Blog`，逻辑删除 |
| `Tag` | 文章标签 | 外键关联 `Blog`，逻辑删除 |
| `Article` | 文章 | `title`、`desc`、`content`、冗余计数 `up_num`/`down_num`/`comment_num`，多对多 `tags` |
| `UpAndDown` | 点赞点踩记录 | 联合语义：用户 + 文章 + `is_up` |
| `Comment` | 评论 | `parent` 自关联实现嵌套回复 |

```mermaid
erDiagram
    UserInfo ||--o| Blog : owns
    Blog ||--o{ Article : publishes
    Blog ||--o{ Category : has
    Blog ||--o{ Tag : has
    Article }o--o{ Tag : tagged
    Article }o--o{ Category : categorized
    Article ||--o{ Comment : receives
    Comment ||--o{ Comment : replies
    UserInfo ||--o{ Comment : writes
    UserInfo ||--o{ UpAndDown : votes
    Article ||--o{ UpAndDown : receives
    UserInfo ||--o{ ChatSession : starts
    ChatSession ||--o{ ChatMessage : contains
```

---

## 技术实现亮点

### 1. 原子计数更新，避免并发竞态

评论数与点踩数使用 Django ORM 的 `F()` 表达式执行数据库层面的原子自增，避免"先读后写"在并发场景下造成计数丢失：

```python
models.Article.objects.filter(id=article_id).update(
    comment_num=F('comment_num') + 1
)
```

点赞数采用对象属性自增 + `save()`，与 `F()` 形成对比，可在面试中展开讨论两种方案的取舍。

### 2. 抽象基类实现逻辑删除

`Delete` 抽象模型提供 `is_deleted` 字段，被 `Blog`/`Category`/`Tag`/`Article`/`Comment` 继承。所有列表查询统一过滤 `is_deleted=False`，删除操作仅更新标志位，保留数据可恢复性。

### 3. inclusion_tag 封装侧边栏聚合逻辑

自定义模板标签 `left_menu` 使用 `annotate(Count(...))` 与 `TruncMonth` 一次性聚合分类、标签、月度归档的文章数量，避免模板层出现复杂查询逻辑：

```python
@register.inclusion_tag('left_menu.html')
def left_menu(username):
    ...
    date_list = (models.Article.objects.filter(blog=blog)
                 .annotate(month=TruncMonth('create_time'))
                 .values('month').annotate(count_num=Count('id'))
                 .values_list('month', 'count_num'))
```

### 4. 富文本安全处理

用户提交的 HTML 内容使用 BeautifulSoup 解析，提取前 150 字符作为摘要，并主动移除 `<script>` 标签后再渲染，降低 XSS 风险：

```python
soup = BeautifulSoup(content, 'html.parser')
desc = soup.text[0:150]
for tag in soup.find_all('script'):
    tag.decompose()
```

### 5. 统一的 AJAX 响应协议

所有异步接口返回 `{'code': 0, 'msg': '', 'url': ...}` 结构，前端按 `code` 分支处理成功、校验失败、未登录等状态，前后端契约清晰。

### 6. 注册表单钩子校验

`RegForm` 使用局部钩子 `clean_username` 校验用户名唯一性，全局钩子 `clean` 校验两次密码一致性，配合 `RegexValidator` 校验手机号格式。

### 7. 安全加固（发布前改进）

- 敏感配置外置：`SECRET_KEY`、数据库密码全部改为环境变量注入
- 修复分类删除路由拼写错误（`catagory/delete` → `category/delete`）及错误视图绑定
- 评论接口补充 `@login_required`
- 文章/分类/标签/评论的编辑与删除增加作者归属校验，防止越权操作

### 8. RAG 智能问答（AI Agent）

在纯 Django 项目中实现检索增强问答，不依赖向量数据库或额外 SDK：

- **手写 BM25 检索**：用 `math` + `Counter` 实现倒排索引，中文采用单字 + 二元词分词，兼顾召回与精度
- **分块与清洗**：BeautifulSoup 去除 HTML/脚本后按 300 字切块（重叠 50 字），避免长文档超出上下文
- **相关性双重过滤**：BM25 分数阈值（≥2.0）+ 最少命中词数（≥2），无关问题返回兜底提示而非强行作答
- **Provider 抽象模式**：`BaseProvider` 统一接口，Mock 与 OpenAI 兼容实现可切换，无密钥也能完整演示
- **引用可回溯**：回答附带文章标题、作者、链接与得分，前端可点击跳转原文

```python
class RAGAgent:
    def ask(self, question, top_k=3):
        self.build_index()                       # 5 分钟进程内缓存
        docs = self.index.search(question, top_k)  # BM25 + 阈值过滤
        answer = self.provider.generate(question, docs)
        return {'answer': answer, 'sources': [...], 'provider': self.provider.name}
```

---

## 接口一览

| 方法 | 路径 | 功能 | 认证 |
| --- | --- | --- | --- |
| GET/POST | `/register/` | 用户注册 | 否 |
| GET/POST | `/login/` | 用户登录 | 否 |
| GET | `/get_code/` | 生成图形验证码 | 否 |
| GET | `/home/` | 首页文章列表 | 否 |
| GET | `/logout/` | 退出登录 | 是 |
| POST | `/set_password/` | 修改密码 | 是 |
| GET | `/username/` | 个人站点主页 | 否 |
| GET | `/username/category/<id>/` | 按分类筛选 | 否 |
| GET | `/username/tag/<id>/` | 按标签筛选 | 否 |
| GET | `/username/achieve/<year-month>/` | 按年月归档 | 否 |
| GET | `/username/p/<article_id>/` | 文章详情 | 否 |
| POST | `/comment/` | 发表/回复评论 | 是 |
| POST | `/up_or_down/` | 点赞或点踩 | 是 |
| GET | `/backend/` | 作者后台首页 | 是 |
| GET/POST | `/add_article/` | 新增文章 | 是 |
| GET/POST | `/add_category/` | 新增分类 | 是 |
| GET/POST | `/add_tag/` | 新增标签 | 是 |
| GET/POST | `/article/edit/<id>/` | 编辑文章 | 是 |
| GET | `/article/delete/<id>/` | 删除文章（逻辑删除） | 是 |
| GET/POST | `/category/edit/<id>/` | 编辑分类 | 是 |
| GET | `/category/delete/<id>/` | 删除分类 | 是 |
| GET/POST | `/tag/edit/<id>/` | 编辑标签 | 是 |
| GET | `/tag/delete/<id>/` | 删除标签 | 是 |
| GET/POST | `/set_avatar/` | 更换头像 | 是 |
| POST | `/user/edit/` | 更新站点信息 | 是 |
| GET | `/admin/` | Django 管理后台 | 是 |
| GET | `/ai/chat/` | AI 智能问答页面 | 是 |
| POST | `/ai/ask/` | 提问（question + session_id） | 是 |
| GET | `/ai/history/` | 会话历史（session_id） | 是 |
| POST | `/ai/new/` | 新建会话 | 是 |
| POST | `/ai/rebuild/` | 重建文章索引 | 是 |

---

## 配置说明

所有敏感配置通过环境变量注入，`.env.example` 提供模板：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | 本地开发占位值 | 生产环境必须设置 |
| `DJANGO_DEBUG` | `True` | 生产环境设为 `False` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | 逗号分隔 |
| `DB_ENGINE` | `sqlite` | 设为 `mysql` 切换数据库 |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | — | MySQL 连接参数 |
| `AI_PROVIDER` | `mock` | `mock`（默认，零密钥）或 `openai`（真实模型） |
| `AI_API_KEY` | — | 真实模型密钥，`AI_PROVIDER=openai` 时必填 |
| `AI_BASE_URL` | `https://api.openai.com/v1` | OpenAI 兼容接口地址（百炼/DeepSeek 填各自地址） |
| `AI_MODEL` | `gpt-3.5-turbo` | 模型名称 |

---

## 已知限制与改进方向

- 点赞点踩表缺少数据库层唯一约束，极端并发下可能产生重复记录，可通过 `UniqueConstraint(user, article)` 加固。
- 密码修改后未调用 `auth.update_session_auth_hash()`，会导致当前会话失效，可补充以保持登录态。
- 富文本清洗仅移除了 `<script>` 标签，生产环境建议使用白名单方案（如 bleach）做完整过滤。
- 文章列表未实现分页，数据量增长后建议使用 Django Pagination。
- 未提供自动化测试，后续可补充 `app01/tests.py` 覆盖核心视图与模型行为。
- AI 问答目前基于 BM25 关键词检索，无法理解同义语义；后续可引入向量检索（如 sentence-transformers + 轻量向量库）升级为语义召回，或在真实模型模式下接入联网搜索。
- AI 索引为进程内缓存，多进程部署（如 gunicorn 多 worker）时各进程独立缓存，可改用 Redis 共享索引或定时重建任务。

---

## 简历使用建议

**项目描述（可直接改写使用）：**

> 基于 Django 实现的多用户博客社区系统，支持用户注册登录、个人站点、文章发布与管理、分类标签、时间归档、评论回复、点赞点踩等功能。采用自定义用户模型与抽象基类实现逻辑删除，使用 F 表达式实现并发安全的计数更新，通过自定义 inclusion_tag 完成侧边栏数据聚合，并使用 AJAX 实现无刷新交互。

**面试高频追问准备：**

1. `F()` 表达式相比"读取-修改-保存"的优势是什么？什么场景下必须用 `F()`？
2. 为什么使用抽象基类而不是普通模型实现逻辑删除？
3. `inclusion_tag` 与普通 `simple_tag`、模板 `include` 的区别？
4. 如何防止用户通过 URL 直接编辑或删除他人文章？
5. 富文本 `|safe` 渲染存在什么风险，如何缓解？

---

## License

MIT License —— 仅用于学习与作品集展示。
