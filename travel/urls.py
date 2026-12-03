"""功能说明：景点应用路由配置。"""
from django.urls import path

from travel import views


app_name = 'travel'

urlpatterns = [
    path('attraction', views.attraction_list_view, name='attraction_list'),
    path('attraction/<int:poi_id>/', views.attraction_detail_view, name='attraction_detail'),
    path('attraction/<int:poi_id>/favorite/', views.toggle_favorite_view, name='toggle_favorite'),
    path('attraction/<int:poi_id>/comments/', views.add_comment_view, name='add_comment'),
]
