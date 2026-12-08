import json

from django.contrib import auth
from django.db.models import Count, F
from django.db.models.functions import TruncMonth
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect
from app01 import regform
from app01 import models
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
import random
from django.contrib.auth.decorators import login_required

#随机颜色获取
def get_color():
    return random.randint(0,255),random.randint(0,255),random.randint(0,255)

#生成验证码
def get_code(request):
    #利用pillow模块生成图片
    #new('RGB',(图片的宽，图片的高),图片的颜色)
    image_obj=Image.new('RGB',(430,35),get_color())

    #生成一个在图片上写字的笔
    img_draw=ImageDraw.Draw(image_obj)

    #导入字体样式 turetype(字体样式，字体大小)
    img_font=ImageFont.truetype('static/font/111.ttf',30)

    #5位随机验证码（大写字母/小写字母/数字）
    code=''
    for i in range(5):
        #大写字母,chr(数字)：将数字转换为ASCII码中的字符
        random_upper=chr(random.randint(65,90))
        #小写字母
        random_lower=chr(random.randint(97,122))
        #数字
        random_int=str(random.randint(0,9))
        #随机从上面的三种情况中选择一个拼接到code中
        tem=random.choice([random_upper,random_lower,random_int])
        #一个一个写到图片上面去
        img_draw.text(((i+1)*70,0),tem,get_color(),img_font)
        #将随机选择的字符添加到验证码中
        code+=tem
    #随机验证码需要在登录功能中进行校验：判断用户输入的验证码是否是图片上的验证码
    request.session['code']=code

    #利用内存管理器模块操作图片
    #1.生成内存管理器对象
    io_obj=BytesIO() #io_obj可以理解为文件操作中的f
    #2.保存在内存管理器中
    image_obj.save(io_obj,'png')
    #3.读取保存的图片
    data=io_obj.getvalue()
    return HttpResponse(data)

def register(request):
    #1.生成空对象
    form_obj=regform.RegForm()
    #2.接收数据
    if request.method == 'POST':
        back_dict={'code':0,'msg':''}
        form_obj=regform.RegForm(request.POST)
        if form_obj.is_valid(): #所有的字段都通过校验才会返回True
            #获取通过校验的数据
            clean_data=form_obj.cleaned_data
            #删除不需要的字段(confirm_password)
            clean_data.pop('confirm_password')
            #获取用户上传的头像信息
            avatar=request.FILES.get('avatar')
            if avatar: #如果获取到了头像信息，将其保存到clean_data中
                clean_data['avatar']=avatar
            #添加个人站点
            username=clean_data.get('username')
            blog_obj=models.Blog.objects.create(site_name=username)

            #操作数据库保存信息(**字典：将字典变成关键字参数传给函数)
            models.UserInfo.objects.create_user(**clean_data,blog=blog_obj)
            back_dict['url']='/login/'
        else:
            back_dict['code']=2000
            back_dict['msg']=form_obj.errors
        #返回字典给前端页面进行判断
        return JsonResponse(back_dict)
    return render(request,'register.html',locals())


def login(request):
    if request.method == 'POST':
        back_dict={'code':0,'msg':''} #ajax请求
        username=request.POST.get('username')
        password=request.POST.get('password')
        code=request.POST.get('code')
        #1.先去验证验证码是否正确
        #忽略大小写
        if code.upper()==request.session.get('code').upper():
            #2.用户名和密码是否正确
            user_obj=auth.authenticate(request,username=username,password=password)
            if user_obj:
                #登陆成功，保存用户登陆状态
                auth.login(request,user_obj)
                target_url=request.GET.get('next')
                if target_url:
                    back_dict['url']=target_url
                else:
                    back_dict['url']='/home/'
            else:
                #用户名或者密码错误
                back_dict['code']=2000
                back_dict['msg']='用户名或者密码错误'
        else:
            back_dict['code']=3000
            back_dict['msg']='验证码错误'
        return JsonResponse(back_dict)
    return render(request,'login.html',locals())

def home(request):
    #获取所有的文章进行展示
    article_queryset=models.Article.objects.filter(is_deleted=False)
    return render(request,'home.html',locals())
@login_required()
def logout(request):
    auth.logout(request)
    return redirect('/home/')

@login_required()
def set_password(request):
    if request.method=='POST':
        back_dict={'code':0,'msg':''}
        old_password=request.POST.get('old_password')
        new_password=request.POST.get('new_password')
        re_password=request.POST.get('re_password')
        #1.判断旧密码是否正确
        is_right=request.user.check_password(old_password)
        if is_right:
            #2.判断两次密码是否一致
            if new_password==re_password:
                #3.修改密码
                request.user.set_password(new_password) #修改的是属性
                request.user.save()
                back_dict['msg']='修改成功'
            else:
                back_dict['code']=1001
                back_dict['msg']='两次密码不一致'
        else:
            back_dict['code']=1002
            back_dict['msg']='旧密码不正确'
        return JsonResponse(back_dict)

def site(request,username,**kwargs):
    #先校验用户名所对应的个人站点是否存在
    user_obj=models.UserInfo.objects.filter(username=username).first()
    if not user_obj:
        return render(request,'error.html')
    blog=user_obj.blog
    #查询当前个人站点下面的所有文章
    article_list=models.Article.objects.filter(is_deleted=False,blog=blog)
    if kwargs: #如果接收到了额外的参数
        condition=kwargs.get('condition') #kwargs:{'condition':'','param':''}
        param=kwargs.get('param')
        #判断当前用户是按照哪个条件去筛选文章的
        if condition=='category':
            #条件是分类，通过分类的id进行过滤
            article_list=article_list.filter(category_id=param)
        elif condition=='tag':
            #条件是标签，通过标签的id进行过滤，通过虚拟字段tags__进行跨表，再通过id进行过滤
            article_list=article_list.filter(tags__id=param)
        else: #条件是年月，param拿到的数据是‘年-月’的格式
            year,month=param.split('-')
            article_list=article_list.filter(create_time__year=year,create_time__month=month)



    return render(request,'site.html',locals())

def article_detail(request,username,article_id):
    #获取username和article_id对应的文章对象
    user_obj=models.UserInfo.objects.filter(username=username).first()
    if not user_obj:
        return render(request,'error.html')
    blog=user_obj.blog
    article_obj=models.Article.objects.filter(blog=blog,id=article_id).first()
    #获取这篇文章的所有评论进行展示
    comment_list=models.Comment.objects.filter(article=article_obj)

    return render(request,'article_detail.html',locals())

@login_required
def comment(request):
    if request.method=='POST':
        back_dict={'code':0,'msg':''}
        article_id=request.POST.get('article_id')
        content=request.POST.get('content')
        #如果是直接评论（根评论）的就没有值，如果是回复其他评论就有值
        parent_id=request.POST.get('parent_id')
        #操作数据库，保存数据
        models.Article.objects.filter(id=article_id).update(comment_num=F('comment_num')+1)
        models.Comment.objects.create(user=request.user,article_id=article_id,content=content,parent_id=parent_id)
        back_dict['msg']='评论成功'
        return JsonResponse(back_dict)

# @login_required()
def up_or_down(request):
    if request.method=='POST':
        back_dict={'code':0,'msg':''}
        #1.判断用户是否登录
        if request.user.is_authenticated:
            article_id=request.POST.get('article_id')
            is_up=request.POST.get('is_up') #is_up是字符串‘true
            is_up=json.loads(is_up) #转换位python的布尔类型
            #2.判断当前文章是否是当前登录用户自己写的
            article_obj=models.Article.objects.filter(id=article_id).first()
            #判断文章对象所关联的用户是否是当前登录的用户
            if not article_obj.blog.userinfo==request.user: #不是同一个用户
                #3.判断用户是否已经点过了
                is_click=models.UpAndDown.objects.filter(user=request.user,article=article_obj).first()
                if not is_click:#没有点过
                    #4.操作数据库，保存数据
                    #判断点了赞还是点了踩
                    if is_up: #点了赞
                        article_obj.up_num+=1
                        article_obj.save()
                        back_dict['msg']='点赞成功'
                    else: #点了踩
                        models.Article.objects.filter(id=article_id).update(down_num=F('down_num')+1)
                        back_dict['msg']='点踩成功'
                    #操作点赞点踩表
                    models.UpAndDown.objects.create(user=request.user,article=article_obj,is_up=is_up)
                else: #用户已经点过,判断是否是一个重复点击:判断是否和历史操作一致
                    if is_up==is_click.is_up:
                        #表示点击的是相同的按钮：取消操作
                        if is_up:
                            article_obj.up_num-=1
                        else:
                            article_obj.down_num-=1
                        article_obj.save()
                        models.UpAndDown.objects.filter(user=request.user,article=article_obj).delete()
                        back_dict['code']=1001
                        back_dict['msg']='取消成功'
                    else:
                        back_dict['code']=1004 if is_up else 1005
                        back_dict['msg']='已经点过踩了' if is_up else '已经点过赞了'
            else:
                back_dict['code']=1002
                back_dict['msg']='不可以给自己点'
        else:#用户是否登录
            back_dict['code']=1003
            back_dict['msg']='请先<a href="/login/">登录</a>'
        return JsonResponse(back_dict)

@login_required
def backend(request):
    #获取到当前登录的用户，通过用户对象获取到个人站点对象
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog=user_obj.blog
    #获取当前用户的所有文章
    article_queryset=models.Article.objects.filter(blog=blog,is_deleted=False)
    #获取当前用户的所有分类
    category_queryset=models.Category.objects.filter(blog=blog,is_deleted=False)
    #获取当前用户的所有标签
    tag_queryset=models.Tag.objects.filter(blog=blog,is_deleted=False)
    #获取当前用户的所有评论
    comment_queryset=models.Comment.objects.filter(user=user_obj)
    return render(request,'backend/backend.html',locals())

from bs4 import BeautifulSoup
@login_required
def add_article(request):
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog=user_obj.blog
    # 获取当前用户的所有分类
    category_queryset = models.Category.objects.filter(blog=blog, is_deleted=False)
    # 获取当前用户的所有标签
    tag_queryset = models.Tag.objects.filter(blog=blog, is_deleted=False)
    if request.method=='POST':
        title=request.POST.get('title')
        content=request.POST.get('content')
        category_id=request.POST.get('category_id')
        tags=request.POST.getlist('tags')
        #利用模块处理获得的content
        soup=BeautifulSoup(content,'html.parser')
        #获取简介：从文章内容中截取150个字符
        desc=soup.text[0:150]
        #操作内容中的script标签
        script_tags=soup.find_all('script')
        for i in script_tags:
            i.decompose()
        #操作数据库保存文章
        article_obj=models.Article.objects.create(title=title,content=str(soup),category_id=category_id,blog=blog)
        article_obj.tags.add(*tags)
        return redirect('/backend/')

    return render(request,'backend/add_article.html',locals())

@login_required
def add_category(request):
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog_obj=user_obj.blog
    if request.method=='POST':
        name=request.POST.get('name')
        #操作数据库保存数据
        models.Category.objects.create(name=name,blog=blog_obj)
        return redirect('/backend/')
    return render(request,'backend/add_category.html')

@login_required
def add_tag(request):
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog_obj=user_obj.blog
    if request.method=='POST':
        name=request.POST.get('name')
        models.Tag.objects.create(name=name,blog=blog_obj)
        return redirect('/backend/')
    return render(request,'backend/add_tag.html')

@login_required
def article_edit(request,article_id):
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog_obj=user_obj.blog
    article_obj = models.Article.objects.filter(id=article_id, blog=blog_obj).first()
    #去获取当前登录用户的所有分类以及标签
    category_queryset=models.Category.objects.filter(blog=blog_obj,is_deleted=False)
    tag_queryset=models.Tag.objects.filter(blog=blog_obj,is_deleted=False)
    if request.method=='POST':
        title=request.POST.get('title')
        content=request.POST.get('content')
        category_id=request.POST.get('category_id')
        tags=request.POST.getlist('tags')
        soup=BeautifulSoup(content,'html.parser')
        desc=soup.text[0:150]
        script_tags=soup.find_all('script')
        for i in script_tags:
            i.decompose()
        #操作数据库
        models.Article.objects.filter(id=article_id).update(title=title,content=str(soup),desc=desc,category_id=category_id)
        article_obj.tags.set(tags)
        return redirect('/backend/')
    return render(request,'backend/article_edit.html',locals())

@login_required
def article_delete(request,article_id):
    models.Article.objects.filter(id=article_id, blog=request.user.blog).update(is_deleted=True)
    return redirect('/backend/')


@login_required
def category_edit(request,category_id):
    category_obj=models.Category.objects.filter(id=category_id, blog=request.user.blog).first()
    if request.method=='POST':
        name=request.POST.get('name')
        category_obj.name=name
        category_obj.save()
        return redirect('/backend/')
    return render(request,'backend/category_edit.html',locals())

@login_required
def category_delete(request,category_id):
    models.Category.objects.filter(id=category_id, blog=request.user.blog).update(is_deleted=True)
    return redirect('/backend')

@login_required
def tag_edit(request,tag_id):
    tag_obj=models.Tag.objects.filter(id=tag_id, blog=request.user.blog).first()
    if request.method=='POST':
        name=request.POST.get('name')
        tag_obj.name=name
        tag_obj.save()
        return redirect('/backend/')
    return render(request,'backend/tag_edit.html',locals())

@login_required
def tag_delete(request,tag_id):
    models.Tag.objects.filter(id=tag_id, blog=request.user.blog).update(is_deleted=True)
    return redirect('/backend')

@login_required
def comment_delete(request,comment_id):
    models.Comment.objects.filter(id=comment_id, article__blog=request.user.blog).update(is_deleted=True)
    return redirect('/backend')

@login_required
def user_edit(request):
    if request.method=='POST':
        username=request.POST.get('username')
        email=request.POST.get('email')
        phone=request.POST.get('phone')
        site_name=request.POST.get('site_name')
        site_title=request.POST.get('site_title')
        site_theme=request.FILES.get('site_theme')
        #修改userinfo表数据
        models.UserInfo.objects.filter(username=request.user.username).update(username=username,email=email,phone=phone)
        #修改blog表的数据
        #文件字段不能够通过update上传需要手动处理文件存储和路径更新
        user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
        blog_obj=user_obj.blog
        blog_obj.site_name=site_name
        blog_obj.site_title=site_title
        blog_obj.site_theme=site_theme
        blog_obj.save()
    return redirect('/backend/')

@login_required
def set_avatar(request):
    user_obj=models.UserInfo.objects.filter(username=request.user.username).first()
    blog=user_obj.blog
    if request.method=='POST':
        avatar=request.FILES.get('file')
        request.user.avatar=avatar
        request.user.save()
        return redirect('/home/')
    return render(request,'backend/set_avatar.html',locals())

