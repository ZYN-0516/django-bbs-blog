#注册相关的forms组件
from django import forms
from app01 import models
from django.core.validators import RegexValidator

class RegForm(forms.Form):
    username=forms.CharField(max_length=8,min_length=4,label='用户名',error_messages={
        'max_length':'用户名最多为8位',
        'min_length':'用户名最少为4位',
        'required':'用户名不能为空'},widget=forms.TextInput(attrs={'class':'form-control','placeholder':'用户名'}))

    password=forms.CharField(max_length=10, min_length=6,label='密码',error_messages={
        'max_length':'密码最长为10位',
        'min_length':'密码最短为6位',
        'required':'密码不能为空'
    },widget=forms.PasswordInput(attrs={'class':'form-control','placeholder':'密码'}))

    confirm_password=forms.CharField(max_length=10, min_length=6,label='确认密码',error_messages={
        'max_length':'确认密码最长为10位',
        'min_length':'确认密码最短为6位',
        'required':'确认密码不能为空'
    },widget=forms.PasswordInput(attrs={'class': 'form-control','placeholder':'确认密码'}))

    email=forms.EmailField(label='邮箱',error_messages={
        'invalid':'邮箱格式不正确',
        'required':'邮箱不能为空'
    },widget=forms.EmailInput(attrs={'class': 'form-control','placeholder':'邮箱'}))

    phone=forms.CharField(label='手机号',error_messages={
        'required':'手机号不能为空'
    },validators=[RegexValidator(r'1[3-9]\d{9}','请输入正确格式的手机号')],
                          widget=forms.TextInput(attrs={'class':'form-control','placeholder':'手机号'}))

    #局部钩子：校验用户名是否存在
    def clean_username(self):
        #拿到通过第一次验证的用户名
        username=self.cleaned_data.get('username')
        user_obj=models.UserInfo.objects.filter(username=username).first()
        if user_obj:
            self.add_error('username','用户名已存在')
        return username

    #全局钩子：校验密码和确认密码是否一致
    def clean(self):
        password=self.cleaned_data.get('password')
        confirm_password = self.cleaned_data.get('confirm_password')
        if password != confirm_password:
            self.add_error('confirm_password','两次密码不一致')
        return self.cleaned_data
