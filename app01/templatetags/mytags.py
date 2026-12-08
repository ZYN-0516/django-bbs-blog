from django import template
from django.db.models import Count
from django.db.models.functions import TruncMonth

register=template.Library()
from app01 import models
@register.inclusion_tag('left_menu.html')
def left_menu(username):
    #通过username拿到对应的blog
    user_obj=models.UserInfo.objects.filter(username=username).first()
    blog=user_obj.blog
    # 1.获取到当前个人站点的分类以及分类下面的文章数
    category_list = (models.Category.objects.filter(blog=blog, is_deleted=False).
                     annotate(count_num=Count('article__id')).values_list('name', 'count_num', 'id'))  # 返回列表包元组形式

    # 2.获取当前个人站点的标签以及标签下面的文章数
    tag_list = (models.Tag.objects.filter(blog=blog, is_deleted=False).
                annotate(count_num=Count('article__id')).values_list('name', 'count_num', 'id'))

    # 3.获取当前个人站点的分布月份以及月份下面的文章数
    date_list = (models.Article.objects.filter(blog=blog).annotate(month=TruncMonth('create_time')).
                 values('month').annotate(count_num=Count('id')).values_list('month', 'count_num'))
    return locals()