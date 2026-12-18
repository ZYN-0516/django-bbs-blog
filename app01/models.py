from django.db import models
from django.contrib.auth.models import AbstractUser
#逻辑删除
class Delete(models.Model):
    is_deleted = models.BooleanField(default=False,verbose_name='是否删除')
    class Meta(object):
        #防止迁移后生成delete表
        abstract=True

#用户表
class UserInfo(AbstractUser):
    #blank是让后台管理页面中phone字段可以为空
    phone =models.BigIntegerField(verbose_name='手机号',null=True,blank=True)
    #头像字段
    avatar=models.FileField(upload_to='avatar/',verbose_name='用户头像',null=True,blank=True)
    create_time = models.DateField(auto_now_add=True)
    #外键字段
    blog=models.OneToOneField(to='Blog',on_delete=models.CASCADE,null=True,blank=True)
    def __str__(self):
        return self.username
#个人站点表
class Blog(Delete):
    site_name=models.CharField(max_length=32,verbose_name='站点名称')
    site_title=models.CharField(max_length=32,verbose_name='站点标题')
    site_theme=models.FileField(upload_to='site_theme/',verbose_name='站点样式',null=True,blank=True)
    def __str__(self):
        return self.site_name
#标签表
class Tag(Delete):
    name=models.CharField(verbose_name='标签名',max_length=32)
    #外键字段
    blog=models.ForeignKey(to='Blog',on_delete=models.CASCADE,null=True,blank=True)
    def __str__(self):
        return self.name
#分类表
class Category(Delete):
    name=models.CharField(max_length=32,verbose_name='分类名')
    #外键字段
    blog=models.ForeignKey(to='Blog',on_delete=models.CASCADE,null=True,blank=True)
    def __str__(self):
        return self.name
#文章表
class Article(Delete):
    title=models.CharField(max_length=64,verbose_name='文章标题')
    desc=models.CharField(max_length=255,verbose_name='文章简介')
    content=models.TextField(verbose_name='文章内容')
    create_time = models.DateField(auto_now_add=True)

    #优化字段（用空间换时间策略）
    #如果文章有十万赞，每次每个用户打开文章都需要去跨表查询+计数，速度很慢
    up_num=models.BigIntegerField(verbose_name='点赞数',default=0)
    down_num=models.BigIntegerField(verbose_name='点踩数',default=0)
    comment_num=models.BigIntegerField(verbose_name='评论数',default=0)

    #外键字段
    #多对一个人站点
    blog=models.ForeignKey(to='Blog',on_delete=models.CASCADE,null=True,blank=True)
    #多对一分类
    category=models.ForeignKey(to='Category',on_delete=models.CASCADE,null=True,blank=True)
    #多对多标签
    tags=models.ManyToManyField(to='Tag')

    def __str__(self):
        return self.title
#点赞点踩表
class UpAndDown(models.Model):
    user=models.ForeignKey(to='UserInfo',on_delete=models.CASCADE)
    article=models.ForeignKey(to='Article',on_delete=models.CASCADE)
    is_up=models.BooleanField() #1表示点赞，0表示点踩

#评论表
class Comment(Delete):
    user=models.ForeignKey(to='UserInfo',on_delete=models.CASCADE)
    article=models.ForeignKey(to='Article',on_delete=models.CASCADE)
    content=models.CharField(max_length=255,verbose_name='评论内容')
    create_time = models.DateTimeField(auto_now_add=True,verbose_name='评论时间')
    #自关联
    parent=models.ForeignKey(to='self',on_delete=models.CASCADE,null=True,blank=True)

#AI问答会话表（RAG 智能问答）
class ChatSession(models.Model):
    user=models.ForeignKey(to='UserInfo',on_delete=models.CASCADE,verbose_name='用户')
    title=models.CharField(max_length=128,default='新的对话',verbose_name='会话标题')
    create_time=models.DateTimeField(auto_now_add=True,verbose_name='创建时间')
    def __str__(self):
        return self.title

#AI问答消息表
class ChatMessage(models.Model):
    session=models.ForeignKey(to='ChatSession',on_delete=models.CASCADE,verbose_name='会话',related_name='messages')
    role=models.CharField(max_length=16,verbose_name='角色')  # user / assistant
    content=models.TextField(verbose_name='内容')
    sources=models.TextField(default='[]',verbose_name='引用来源(JSON)')
    create_time=models.DateTimeField(auto_now_add=True,verbose_name='时间')
    def __str__(self):
        return '{}: {}'.format(self.role, self.content[:20])