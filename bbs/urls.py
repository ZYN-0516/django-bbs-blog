"""
URL configuration for bbs project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path,re_path
from app01 import views
from app01 import ai_views
from django.views.static import serve

from bbs import settings

urlpatterns = [
    path('admin/', admin.site.urls),
    path('register/', views.register),
    path('login/', views.login),
    path('get_code/', views.get_code),
    path('home/',views.home),
    path('logout/',views.logout),
    path('set_password/',views.set_password),
    path('up_or_down/',views.up_or_down),
    path('comment/',views.comment),
    #AI Agent 智能问答
    path('ai/chat/',ai_views.ai_chat,name='ai_chat'),
    path('ai/ask/',ai_views.ai_ask,name='ai_ask'),
    path('ai/history/',ai_views.ai_history,name='ai_history'),
    path('ai/new/',ai_views.ai_new_session,name='ai_new'),
    path('ai/rebuild/',ai_views.ai_rebuild,name='ai_rebuild'),
    #后台管理部分
    path('backend/',views.backend),
    path('add_article/',views.add_article),
    path('add_category/',views.add_category),
    path('add_tag/',views.add_tag),
    path('user/edit/',views.user_edit),
    path('set_avatar/',views.set_avatar),

    re_path(r'article/edit/(?P<article_id>\d+)',views.article_edit,name='article_edit'),
    re_path(r'article/delete/(?P<article_id>\d+)',views.article_delete,name='article_delete'),
    re_path(r'category/edit/(?P<category_id>\d+)',views.category_edit,name='category_edit'),
    re_path(r'category/delete/(?P<category_id>\d+)',views.category_delete,name='category_delete'),
    re_path(r'tag/edit/(?P<tag_id>\d+)', views.tag_edit, name='tag_edit'),
    re_path(r'tag/delete/(?P<tag_id>\d+)',views.tag_delete, name='tag_delete'),
    re_path(r'comment/delete/(?P<comment_id>\d+)',views.comment_delete,name='comment_delete'),
    re_path(r'media/(?P<path>.*)',serve,{'document_root':settings.MEDIA_ROOT}),
    re_path(r'(?P<username>\w+)/p/(?P<article_id>\d+)',views.article_detail),
    re_path(r'(?P<username>\w+)/(?P<condition>category|tag|achieve)/(?P<param>.*)', views.site),
    re_path(r'(?P<username>\w+)',views.site),


]
