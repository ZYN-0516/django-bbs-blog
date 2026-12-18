"""AI Agent 问答视图：页面、问答接口、历史记录。"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from app01 import ai_agent, models


@login_required
def ai_chat(request):
    """问答页面。"""
    sessions = models.ChatSession.objects.filter(user=request.user).order_by('-create_time')[:10]
    return render(request, 'ai_chat.html', {
        'sessions': sessions,
        'username': request.user.username,
    })


@login_required
def ai_ask(request):
    """问答接口：POST question，可选 session_id；返回答案 + 引用来源。"""
    if request.method != 'POST':
        return JsonResponse({'code': 1, 'msg': '仅支持 POST 请求'})
    question = (request.POST.get('question') or '').strip()
    if not question:
        return JsonResponse({'code': 1, 'msg': '问题不能为空'})
    if len(question) > 500:
        return JsonResponse({'code': 1, 'msg': '问题不能超过 500 字'})

    session_id = request.POST.get('session_id')
    session = None
    if session_id:
        session = models.ChatSession.objects.filter(id=session_id, user=request.user).first()
    if session is None:
        # 用问题前 20 字作为会话标题
        title = question[:20] + ('…' if len(question) > 20 else '')
        session = models.ChatSession.objects.create(user=request.user, title=title)

    try:
        result = ai_agent.get_agent().ask(question)
    except Exception as exc:
        return JsonResponse({'code': 1, 'msg': '问答服务异常：{}'.format(exc)})

    models.ChatMessage.objects.create(
        session=session, role='user', content=question, sources='[]'
    )
    models.ChatMessage.objects.create(
        session=session,
        role='assistant',
        content=result['answer'],
        sources=json.dumps(result['sources'], ensure_ascii=False),
    )
    return JsonResponse({
        'code': 0,
        'answer': result['answer'],
        'sources': result['sources'],
        'provider': result['provider'],
        'session_id': session.id,
    })


@login_required
def ai_history(request):
    """获取某会话的消息历史。"""
    session_id = request.GET.get('session_id')
    session = models.ChatSession.objects.filter(id=session_id, user=request.user).first()
    if not session:
        return JsonResponse({'code': 1, 'msg': '会话不存在'})
    messages = []
    for msg in session.messages.order_by('id'):
        messages.append({
            'role': msg.role,
            'content': msg.content,
            'sources': json.loads(msg.sources or '[]'),
            'time': msg.create_time.strftime('%H:%M'),
        })
    return JsonResponse({'code': 0, 'messages': messages})


@login_required
def ai_new_session(request):
    """新建空会话。"""
    if request.method != 'POST':
        return JsonResponse({'code': 1, 'msg': '仅支持 POST 请求'})
    session = models.ChatSession.objects.create(user=request.user, title='新的对话')
    return JsonResponse({'code': 0, 'session_id': session.id})


@login_required
def ai_rebuild(request):
    """手动重建索引（发布新文章后可点击刷新）。"""
    if request.method != 'POST':
        return JsonResponse({'code': 1, 'msg': '仅支持 POST 请求'})
    ai_agent.get_agent().build_index(force=True)
    return JsonResponse({'code': 0, 'msg': '索引已更新'})
