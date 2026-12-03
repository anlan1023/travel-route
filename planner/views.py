"""功能说明：AI 路线规划助手视图。"""
import json
from typing import Optional

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from planner.models import RoutePlan
from planner.services import (
    clean_planner_form,
    create_route_plan,
    get_recent_plans,
    get_user_plan,
    serialize_route_stops,
    stream_route_plan_events,
)


@login_required
def planner_view(request: HttpRequest) -> HttpResponse:
    """功能说明：展示 AI 路线规划页面并处理规划提交。"""
    # GET 请求展示空表单和最近的规划记录。
    if request.method != 'POST':
        return render_planner_page(request)

    # POST 请求清洗和校验表单数据。
    cleaned_data, errors = clean_planner_form(request.POST)
    if errors:
        return render_planner_page(request, form_data=cleaned_data, errors=errors)

    # 创建规划记录并跳转到结果详情页。
    plan = create_route_plan(request.user, cleaned_data)
    return redirect('planner:route_plan_detail', plan_id=plan.id)


@login_required
def route_plan_detail_view(request: HttpRequest, plan_id: int) -> HttpResponse:
    """功能说明：展示当前用户的 AI 路线规划结果。"""
    # 查询当前用户自己的规划结果。
    plan = get_user_plan(request.user, plan_id)
    return render_planner_page(request, plan=plan)


@login_required
@require_POST
def stream_route_plan_view(request: HttpRequest) -> StreamingHttpResponse:
    """功能说明：以 SSE 流式返回 AI 路线规划过程和结果。"""
    # 先校验表单，校验失败也用 SSE 事件返回，便于前端统一处理。
    cleaned_data, errors = clean_planner_form(request.POST)
    if errors:
        response = StreamingHttpResponse(
            [_format_sse('validation_error', {'errors': errors})],
            content_type='text/event-stream; charset=utf-8',
        )
        response['Cache-Control'] = 'no-cache'
        response['X-Accel-Buffering'] = 'no'
        return response

    # 返回流式响应，逐步推送 LangGraph 执行过程。
    response = StreamingHttpResponse(
        _build_sse_stream(request.user, cleaned_data),
        content_type='text/event-stream; charset=utf-8',
    )
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response

from typing import Optional

def _build_form_data_from_plan(plan: Optional[RoutePlan]) -> dict[str, str]:
    """功能说明：根据已有规划记录，生成页面表单回显数据"""
    if plan is None:
        return {"city": "", "budget": "", "travel_time": "", "preferences": ""}

    # 修复了 preferences 错误取值为 travel_time 的 Bug
    return {
        "city": plan.city,
        "budget": plan.budget,
        "travel_time": plan.travel_time,
        "preferences": plan.preferences
    }

def render_planner_page(
    request: HttpRequest,
    form_data: Optional[dict[str, str]] = None,
    errors: Optional[list[str]] = None,
    plan: Optional[RoutePlan] = None,
) -> HttpResponse:
    """功能说明：渲染 AI 路线规划页面的通用模板。"""
    # 整理模板所需的表单、历史记录和地图数据。
    context = {
        'form_data': form_data or _build_form_data_from_plan(plan),
        'errors': errors or [],
        'plan': plan,
        'recent_plans': get_recent_plans(request.user),
        'map_stops': serialize_route_stops(plan) if plan else [],
        'gaode_map_ak': settings.GAODE_MAP_AK,
    }
    return render(request, 'planner/route_planner.html', context)


def _build_sse_stream(user: object, cleaned_data: dict[str, str]):
    """功能说明：生成 AI 路线规划 SSE 文本流。"""
    # 转换服务层事件为标准 SSE 文本。
    for event_payload in stream_route_plan_events(user, cleaned_data):
        yield _format_sse(
            event_payload.get('event', 'message'),
            event_payload.get('data', {}),
        )


def _format_sse(event_name: str, data: dict) -> str:
    """功能说明：将事件名称和数据转换为 SSE 协议文本。"""
    # 使用 ensure_ascii=False，确保中文过程可以直接在浏览器中显示。
    payload = json.dumps(data, ensure_ascii=False)
    return f'event: {event_name}\ndata: {payload}\n\n'
