from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from django.http import HttpRequest, HttpResponse, JsonResponse

# 引入 create_guide
from .services import search_attraction_for_guide
from guides.services import (
    search_guides, get_city_options, get_guide_detail,
    clean_guide_form, get_attractions_by_ids, create_guide
)

@login_required
def guide_list_view(request: HttpRequest) -> HttpResponse:
    """功能说明：展示旅游攻略列表并支持搜索筛选。"""
    keyword = request.GET.get('keyword', '').strip()
    city = request.GET.get('city', '').strip()
    page_number = request.GET.get('page', 1)

    guides = search_guides(keyword=keyword, city=city)
    paginator = Paginator(guides, 9)
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        'guides/guide_list.html',
        {
            'page_obj': page_obj,
            'keyword': keyword,
            'city': city,
            'city_options': get_city_options(),
            'total_count': paginator.count,
        },
    )

@login_required
def guide_detail_view(request: HttpRequest, guide_id: int) -> HttpResponse:
    """功能说明：展示旅游攻略详情。"""
    guide = get_guide_detail(guide_id)
    return render(
        request,
        'guides/guide_detail.html',
        {
            'guide': guide,
            'guide_images': guide.images.all(),
            'guide_attractions': guide.guide_attractions.all(),
        },
    )

@login_required
def guide_create_view(request: HttpRequest) -> HttpResponse:
    """
    功能说明：旅游攻略发布页面并处理提交请求
    """
    # 1. 如果是 GET 请求（刚打开页面），直接返回干净的空表单，不进行任何校验
    if request.method == 'GET':
        context = {
            'form_data': {'title': '', 'city': '', 'summary': '', 'content': '', 'attraction_names': ''},
            'selected_attraction_ids': [],
            'selected_attractions': [],
            'errors': [],
        }
        return render(request, 'guides/guide_create.html', context)

    # 2. 如果是 POST 请求（用户点击了发布），才开始接收数据并校验
    uploaded_images = request.FILES.getlist('images')
    cleaned_data, errors = clean_guide_form(request.POST, uploaded_images)

    # 3. 如果校验有错误，带着用户刚才填的数据和错误信息重新渲染页面
    if errors:
        context = {
            'form_data': cleaned_data,
            'selected_attraction_ids': cleaned_data.get('attraction_ids', []),
            'selected_attractions': get_attractions_by_ids(cleaned_data.get('attraction_ids', [])),
            'errors': errors,
        }
        return render(request, 'guides/guide_create.html', context)

    # 4. 校验通过，调用 create_guide 存入数据库（注意这里传入了 cleaned_data）
    guide = create_guide(request.user, cleaned_data, uploaded_images)

    # 5. 创建成功，跳转到详情页
    return redirect('guides:guide_detail', guide_id=guide.id)

@login_required
def attraction_search_view(request: HttpRequest) -> JsonResponse:
    """
    功能说明：为攻略发布页提供关联景点搜索结果
    """
    keyword = request.GET.get('keyword', '').strip()
    attractions = search_attraction_for_guide(keyword)

    results = [
        {
            'id': attraction.id,
            'name': attraction.name,
            'city_name': attraction.city_name,
            'area': attraction.area or '',
            'score': attraction.score,
            'image': str(attraction.image) if attraction.image else '',
        }
        for attraction in attractions
    ]

    return JsonResponse({'results': results})