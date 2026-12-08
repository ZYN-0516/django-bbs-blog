# Django BBS 开发文档

本文档面向开发者，描述系统的架构设计、模块职责、核心业务流程与关键实现细节。README 提供快速上手，本文提供深入的技术说明。

---

## 1. 系统架构

项目采用 Django 经典的 MVT（Model-View-Template）分层结构，单个业务应用 `app01` 承载全部领域逻辑。

```
浏览器
  │  HTTP / AJAX(JSON)
  ▼
Django URL 路由 (bbs/urls.py)
  │
  ▼
视图层 (app01/views.py)  ──► 表单层 (app01/regform.py)  ──► 模板标签 (app01/templatetags/mytags.py)
  │
  ▼
模型层 (app01/models.py)
  │
  ▼
数据库 (SQLite / MySQL)  +  文件系统 (MEDIA_ROOT 用户上传)
```

### 分层职责

| 层 | 文件 | 职责 |
| --- | --- | --- |
| 配置层 | `bbs/settings.py`、`bbs/urls.py` | 环境配置、路由分发、静态/媒体文件映射 |
| 视图层 | `app01/views.py` | 请求处理、权限校验、业务编排、响应构造 |
| 表单层 | `app01/regform.py` | 输入校验、钩子校验、错误信息本地化 |
| 模型层 | `app01/models.py` | 数据结构、关系定义、业务逻辑抽象 |
| 模板层 | `templates/` | 页面渲染、块继承、AJAX 前端交互 |
| 标签层 | `app01/templatetags/mytags.py` | 侧边栏聚合查询封装 |

---

## 2. 数据设计详解

### 2.1 逻辑删除抽象基类

```python
class Delete(models.Model):
    is_deleted = models.BooleanField(default=False, verbose_name='是否删除')

    class Meta:
        abstract = True
```

`abstract = True` 确保 Django 不为其创建物理表，仅将字段注入继承者。使用该基类的模型：`Blog`、`Category`、`Tag`、`Article`、`Comment`。

所有列表查询必须显式追加 `is_deleted=False`，例如：

```python
article_queryset = models.Article.objects.filter(is_deleted=False)
```

删除操作统一为 `update(is_deleted=True)`，不执行物理删除。

### 2.2 用户与个人站点

`UserInfo` 继承 `AbstractUser`，通过 `AUTH_USER_MODEL = 'app01.UserInfo'` 替换 Django 默认用户模型。注册时同步创建 `Blog` 对象：

```python
blog_obj = models.Blog.objects.create(site_name=username)
models.UserInfo.objects.create_user(**clean_data, blog=blog_obj)
```

`UserInfo.blog` 为 `OneToOneField`，反向访问器为 `user.blog`；从 `Blog` 反向访问用户为 `blog.userinfo`。

### 2.3 文章与统计冗余字段

`Article` 包含三个冗余计数字段：`up_num`、`down_num`、`comment_num`。设计目的是"以空间换时间"——避免在文章列表页对每篇文章执行跨表 `COUNT` 查询。写入时通过 ORM 更新保持一致性。

### 2.4 评论自关联

```python
parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE)
```

`parent=None` 表示根评论，否则表示对某条评论的回复。前端点击"回复"时记录 `parentId`，随评论请求提交。

---

## 3. 核心业务流程

### 3.1 注册流程

```
POST /register/
  → RegForm(request.POST).is_valid()
      → clean_username(): 查询用户名是否已存在
      → clean(): 校验 password == confirm_password
      → RegexValidator: 手机号格式 1[3-9]\d{9}
  → 创建 Blog(site_name=username)
  → create_user(**clean_data, blog=blog_obj)
  → 返回 JsonResponse({code: 0, url: '/login/'})
```

前端根据 `code` 判断：0 跳转登录页，2000 展示表单错误。

### 3.2 登录与验证码

```
GET /get_code/
  → Pillow 生成 430x35 RGB 图片，随机背景色
  → 循环 5 次，每次随机取大写/小写/数字，写入图片
  → code 存入 request.session['code']
  → BytesIO 内存中保存 PNG 并返回 HttpResponse

POST /login/
  → code.upper() == session['code'].upper()
  → auth.authenticate(username, password)
  → auth.login(request, user)
  → 读取 GET 参数 next，决定跳转目标
```

### 3.3 个人站点筛选

`site(request, username, **kwargs)` 通过路由的可选命名组接收筛选条件：

| URL 形式 | kwargs | 查询行为 |
| --- | --- | --- |
| `/username/` | `{}` | 全部文章 |
| `/username/category/<id>/` | `{'condition': 'category', 'param': id}` | `filter(category_id=param)` |
| `/username/tag/<id>/` | `{'condition': 'tag', 'param': id}` | `filter(tags__id=param)` |
| `/username/achieve/<year-month>/` | `{'condition': 'achieve', 'param': '2026-12'}` | `filter(create_time__year=..., create_time__month=...)` |

多对多字段筛选使用 `tags__id` 跨表查询。

### 3.4 点赞/点踩状态机

```
                    ┌──────────────────────────┐
                    │ 用户点击 赞 或 踩         │
                    └────────────┬─────────────┘
                                 ▼
                     是否已登录？ ──否──► code=1003 提示登录
                                 │是
                                 ▼
                     是否为自己文章？ ─是─► code=1002 禁止
                                 │否
                                 ▼
                   UpAndDown 是否存在记录？
                    ┌────────────┴────────────┐
                  否                          是
                    ▼                          ▼
            创建记录 + 计数+1           判断 is_up 是否相同
                    │                    ┌─────┴─────┐
                    │                  是            否
                    │                   ▼             ▼
                    │            取消操作 计数-1   提示已点过相反按钮
                    │            删除 UpAndDown   code=1004/1005
                    ▼                   ▼
                code=0 成功         code=1001 取消成功
```

### 3.5 文章发布与富文本处理

```
POST /add_article/
  → 读取 title, content, category_id, tags[]
  → BeautifulSoup(content, 'html.parser')
  → desc = soup.text[:150]
  → 移除所有 <script> 节点
  → Article.objects.create(title, content=str(soup), ...)
  → article.tags.add(*tags)
  → 重定向 /backend/
```

摘要提取与脚本清理在同一解析过程中完成，避免重复解析 HTML。

---

## 4. 关键实现说明

### 4.1 F 表达式的并发安全性

```python
# 安全：UPDATE SET comment_num = comment_num + 1
models.Article.objects.filter(id=article_id).update(
    comment_num=F('comment_num') + 1
)

# 存在竞态：先读后写，两个并发请求可能基于同一旧值计算
article = Article.objects.get(id=article_id)
article.up_num += 1
article.save()
```

`F()` 表达式将增加值交给数据库执行单条 `UPDATE` 语句，避免应用层读取-写入之间的时间窗口。

### 4.2 侧边栏聚合查询

`left_menu` 标签在模板中以 `{% left_menu username %}` 调用，返回包含 `category_list`、`tag_list`、`date_list` 的上下文字典。

分类与标签计数：

```python
Category.objects.filter(blog=blog, is_deleted=False)
    .annotate(count_num=Count('article__id'))
    .values_list('name', 'count_num', 'id')
```

按 `TruncMonth` 归档：

```python
Article.objects.filter(blog=blog)
    .annotate(month=TruncMonth('create_time'))
    .values('month')
    .annotate(count_num=Count('id'))
    .values_list('month', 'count_num')
```

注意：`annotate(month=...)` 后再 `values('month')` 再 `annotate(count_num=...)` 是关键的两阶段分组写法。

### 4.3 自定义表单校验钩子

| 钩子 | 类型 | 作用 |
| --- | --- | --- |
| `clean_username` | 局部钩子 | 查询 `UserInfo`，用户名存在则 `add_error` |
| `clean` | 全局钩子 | 比较 password 与 confirm_password |

`add_error` 会将错误挂载到对应字段，`form_obj.errors` 以 JSON 序列化后返回前端。

### 4.4 权限控制

- 后台相关视图使用 `@login_required` 装饰器，未登录访问跳转 `/login/?next=...`
- 编辑/删除操作在查询条件中追加 `blog=request.user.blog`，确保用户只能操作自己站点下的资源
- 点赞接口在视图内部检查 `request.user.is_authenticated` 并返回结构化错误码，而非直接跳转

### 4.5 路由设计

项目混合使用 `path` 与 `re_path`：

- 固定路径使用 `path('login/', views.login)`
- 含动态参数的使用 `re_path` 命名组，如 `(?P<username>\w+)/p/(?P<article_id>\d+)`
- 最宽松的 `re_path(r'(?P<username>\w+)', views.site)` 放在列表末尾，避免提前匹配

`media` 路径在开发环境下由 `django.views.static.serve` 直接提供：

```python
re_path(r'media/(?P<path>.*)', serve, {'document_root': settings.MEDIA_ROOT})
```

生产环境应改由 Nginx/Apache 托管静态资源。

---

## 5. 前端交互约定

所有 AJAX 接口返回统一结构：

```json
{ "code": 0, "msg": "操作成功", "url": "/login/" }
```

| code 范围 | 含义 |
| --- | --- |
| 0 | 成功 |
| 1001 - 1005 | 业务规则拒绝（取消操作、禁止给自己点赞、未登录等） |
| 2000 | 表单校验失败，`msg` 为字段错误字典 |
| 3000 | 验证码错误 |

前端通过 `csrfmiddlewaretoken: '{{ csrf_token }}'` 传递 CSRF Token。

---

## 6. 本地开发建议

```bash
# 查看 SQL 查询（调试 ORM 性能）
# 在 Django shell 中：
from django.db import connection
print(connection.queries)

# 检查迁移一致性
python manage.py makemigrations --check --dry-run

# 运行系统检查
python manage.py check
```

数据库表结构变更流程：修改 `models.py` → `makemigrations` → `migrate`。

---

## 7. 发布前安全处理记录

本项目从本地学习工程改造为可公开的作品集项目，已完成以下处理：

1. 移除 `settings.py` 中硬编码的 MySQL 密码与 `SECRET_KEY`，改为环境变量读取
2. 排除 `.idea/` 目录、所有 `__pycache__` 与 `.pyc` 文件
3. 排除 `media/avatar/` 与 `media/site_theme/` 下的个人上传文件，仅保留 `.gitkeep` 占位
4. 修复 `urls.py` 中分类删除路由拼写错误及视图函数误绑定
5. 为评论接口补充登录校验，为编辑/删除接口补充资源归属校验
6. 修复 `STATIC_URL` 缺少前导斜杠导致子路径下样式失效的问题
7. 为头像渲染增加缺省图片回退，避免无头像时出现破图
8. 新增 `.gitignore`、`.env.example`、`requirements.txt` 与完整文档

---

## 8. 后续迭代方向

| 优先级 | 改进项 | 说明 |
| --- | --- | --- |
| 高 | 数据库唯一约束 | `UniqueConstraint(fields=['user', 'article'])` 防止重复投票 |
| 高 | 会话保持 | 修改密码后调用 `update_session_auth_hash()` |
| 中 | XSS 防护 | 使用 bleach 等白名单过滤库替代简单 script 移除 |
| 中 | 分页 | 文章列表接入 Paginator |
| 中 | 单元测试 | 覆盖注册、登录、投票、评论等核心路径 |
| 低 | REST 化 | 将 AJAX 接口迁移至 Django REST Framework |
| 低 | 前端升级 | 替换 Bootstrap 3 与 jQuery，改用现代前端框架 |
