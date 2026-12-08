"""
生成演示数据：3 个用户、5 篇文章、若干分类标签与评论。

用法（在项目根目录执行）：
    python scripts/seed_demo.py

演示账号密码统一为：Demo12345
"""
import os
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bbs.settings')

import django

django.setup()

from app01 import models

DEMO_PASSWORD = 'Demo12345'

users = []
for username, title in [
    ('alice', 'Alice 的技术笔记'),
    ('bob', 'Bob 的日常分享'),
    ('carol', 'Carol 读书随笔'),
]:
    user, created = models.UserInfo.objects.get_or_create(
        username=username,
        defaults={'email': f'{username}@example.com'},
    )
    if created:
        user.set_password(DEMO_PASSWORD)
        user.save()
        blog = models.Blog.objects.create(site_name=username, site_title=title)
        user.blog = blog
        user.save()
    users.append(user)

topics = [
    ('alice', 'Django', ['Python', 'Web开发']),
    ('alice', '读书笔记', ['随笔']),
    ('bob', '生活', ['随笔', '摄影']),
    ('carol', '技术翻译', ['Python', '翻译']),
]
for username, cat_name, tag_names in topics:
    user = models.UserInfo.objects.get(username=username)
    cat, _ = models.Category.objects.get_or_create(name=cat_name, blog=user.blog)
    for tag_name in tag_names:
        models.Tag.objects.get_or_create(name=tag_name, blog=user.blog)

articles = [
    ('alice', 'Django ORM 进阶：F 表达式与聚合查询',
     'Django ORM 提供了强大的数据操作能力。本文介绍 F 表达式如何在数据库层面执行原子更新，避免并发场景下的竞态条件。同时讲解 annotate、aggregate 与 TruncMonth 的组合使用。',
     'Django'),
    ('alice', '用 inclusion_tag 封装复杂模板逻辑',
     '当模板中需要展示聚合数据时，自定义 inclusion_tag 是比在视图里堆砌上下文更优雅的方案。本文通过一个侧边栏文章统计的例子说明其用法。',
     'Django'),
    ('bob', '周末城市漫步随记',
     '记录一次城市漫步的见闻。街角的咖啡馆、旧书店和傍晚的夕阳，构成了这个周末最惬意的片段。',
     '生活'),
    ('bob', '摄影入门：光线的运用',
     '摄影的本质是记录光。本文从顺光、侧光、逆光三种基础光线条件出发，介绍日常拍摄中的构图与曝光技巧。',
     '生活'),
    ('carol', 'Python 数据类（dataclass）实战',
     'dataclass 能够显著减少样板代码。本文通过实际案例对比手写类与 dataclass 的差异，并讨论 field、post_init 等高级用法。',
     '技术翻译'),
]
for username, title, desc, cat_name in articles:
    user = models.UserInfo.objects.get(username=username)
    cat = models.Category.objects.get(name=cat_name, blog=user.blog)
    article, created = models.Article.objects.get_or_create(
        title=title,
        defaults={
            'desc': desc,
            'content': (f'<h2>{title}</h2><p>{desc}</p>'
                        '<p>这是一篇用于演示的示例文章。完整内容由富文本编辑器生成，支持标题、段落、列表等 HTML 结构。</p>'
                        '<ul><li>第一点：数据结构设计</li><li>第二点：查询性能优化</li>'
                        '<li>第三点：安全防护措施</li></ul>'),
            'blog': user.blog,
            'category': cat,
            'up_num': 12,
            'down_num': 1,
            'comment_num': 2,
        },
    )
    if created:
        article.tags.set(models.Tag.objects.filter(blog=user.blog))

alice_article = models.Article.objects.get(
    title='Django ORM 进阶：F 表达式与聚合查询'
)
bob = models.UserInfo.objects.get(username='bob')
carol = models.UserInfo.objects.get(username='carol')
if not models.Comment.objects.filter(article=alice_article).exists():
    c1 = models.Comment.objects.create(
        user=bob, article=alice_article,
        content='讲得很清楚！F 表达式确实能避免很多并发问题。',
    )
    models.Comment.objects.create(
        user=carol, article=alice_article,
        content='同意，补充一点：update() 不会调用 save()，所以也不会触发信号。',
        parent=c1,
    )

print('Demo data ready.')
print(f'Users: {models.UserInfo.objects.count()}')
print(f'Articles: {models.Article.objects.count()}')
print(f'Comments: {models.Comment.objects.count()}')
print(f'Login with any demo user, password: {DEMO_PASSWORD}')
