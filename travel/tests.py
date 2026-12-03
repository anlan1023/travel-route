"""功能说明：景点模块测试，覆盖分页工具、列表筛选、收藏与评论。"""
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from travel.models import Attraction, AttractionComment, AttractionFavorite
from travel.views import build_pagination_items


class BuildPaginationItemsTests(TestCase):
    """功能说明：分页页码生成测试。"""

    def test_single_page(self):
        """只有一页时固定返回 [1]。"""
        self.assertEqual(build_pagination_items(1, 1), [1])

    def test_middle_page_window(self):
        """中间页应返回当前页前后各两页。"""
        self.assertEqual(build_pagination_items(5, 10, window_size=2), [3, 4, 5, 6, 7])

    def test_first_page_does_not_go_below_one(self):
        """第一页不应产生 0 或负数页码。"""
        self.assertEqual(build_pagination_items(1, 10, window_size=2), [1, 2, 3])

    def test_last_page_does_not_exceed_total(self):
        """最后一页不应超出总页数。"""
        self.assertEqual(build_pagination_items(10, 10, window_size=2), [8, 9, 10])


class AttractionFixtureMixin:
    """功能说明：提供景点与用户的公共测试数据。"""

    def setUp(self):
        """创建两个景点和一个已登录用户。"""
        self.user = User.objects.create_user(username='tester', password='test-pass-123')
        self.free_attraction = Attraction.objects.create(
            poi_id=2001,
            name='免费公园',
            city_name='杭州',
            detail_url='https://example.com/a',
            actual_price='免费',
            longitude=120.1,
            latitude=30.2,
            score=4.5,
            heat_score=90,
            is_free=True,
            tags='风景',
        )
        self.paid_attraction = Attraction.objects.create(
            poi_id=2002,
            name='收费乐园',
            city_name='成都',
            detail_url='https://example.com/b',
            actual_price='200元',
            longitude=104.0,
            latitude=30.6,
            score=4.8,
            heat_score=80,
            is_free=False,
            tags='亲子',
        )
        self.client.force_login(self.user)


class AttractionListViewTests(AttractionFixtureMixin, TestCase):
    """功能说明：景点列表筛选测试。"""

    def test_requires_login(self):
        """未登录访问列表页应跳转登录。"""
        self.client.logout()
        response = self.client.get(reverse('travel:attraction_list'))
        self.assertEqual(response.status_code, 302)

    def test_lists_all_attractions(self):
        """默认应返回全部景点。"""
        response = self.client.get(reverse('travel:attraction_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_count'], 2)

    def test_filter_by_city(self):
        """按城市筛选应只返回对应城市景点。"""
        response = self.client.get(reverse('travel:attraction_list'), {'city': '杭州'})
        names = [item.name for item in response.context['page_obj']]
        self.assertEqual(names, ['免费公园'])

    def test_filter_by_free_flag(self):
        """免费筛选参数应生效。"""
        response = self.client.get(reverse('travel:attraction_list'), {'is_free': '0'})
        names = [item.name for item in response.context['page_obj']]
        self.assertEqual(names, ['收费乐园'])

    def test_filter_by_keyword(self):
        """关键词应能匹配名称、标签等字段。"""
        response = self.client.get(reverse('travel:attraction_list'), {'keyword': '亲子'})
        names = [item.name for item in response.context['page_obj']]
        self.assertEqual(names, ['收费乐园'])


class ToggleFavoriteTests(AttractionFixtureMixin, TestCase):
    """功能说明：收藏切换测试。"""

    def test_toggle_creates_then_removes(self):
        """首次调用创建收藏，再次调用取消收藏。"""
        url = reverse('travel:toggle_favorite', args=[self.free_attraction.poi_id])

        self.client.post(url)
        self.assertTrue(
            AttractionFavorite.objects.filter(user=self.user, attraction=self.free_attraction).exists()
        )

        self.client.post(url)
        self.assertFalse(
            AttractionFavorite.objects.filter(user=self.user, attraction=self.free_attraction).exists()
        )

    def test_get_method_not_allowed(self):
        """收藏接口只接受 POST。"""
        url = reverse('travel:toggle_favorite', args=[self.free_attraction.poi_id])
        self.assertEqual(self.client.get(url).status_code, 405)


class AddCommentTests(AttractionFixtureMixin, TestCase):
    """功能说明：景点评论测试。"""

    def test_valid_comment_created(self):
        """正常内容应写入评论表。"""
        url = reverse('travel:add_comment', args=[self.free_attraction.poi_id])
        self.client.post(url, {'content': '环境很好，适合散步。'})
        self.assertEqual(
            AttractionComment.objects.filter(attraction=self.free_attraction).count(), 1
        )

    def test_blank_comment_rejected(self):
        """空白内容不应创建评论。"""
        url = reverse('travel:add_comment', args=[self.free_attraction.poi_id])
        self.client.post(url, {'content': '   '})
        self.assertEqual(AttractionComment.objects.count(), 0)

    def test_too_long_comment_rejected(self):
        """超过 500 字符的评论应被拒绝。"""
        url = reverse('travel:add_comment', args=[self.free_attraction.poi_id])
        self.client.post(url, {'content': '长' * 501})
        self.assertEqual(AttractionComment.objects.count(), 0)


class AttractionDetailTests(AttractionFixtureMixin, TestCase):
    """功能说明：景点详情页测试。"""

    def test_detail_renders_with_favorite_state(self):
        """详情页应正确返回收藏状态与数量。"""
        AttractionFavorite.objects.create(user=self.user, attraction=self.free_attraction)
        response = self.client.get(
            reverse('travel:attraction_detail', args=[self.free_attraction.poi_id])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_favorited'])
        self.assertEqual(response.context['favorite_count'], 1)

    def test_unknown_poi_returns_404(self):
        """不存在的景点标识应返回 404。"""
        response = self.client.get(reverse('travel:attraction_detail', args=[999999]))
        self.assertEqual(response.status_code, 404)
