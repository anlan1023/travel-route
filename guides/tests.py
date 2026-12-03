"""功能说明：旅游攻略业务逻辑测试，覆盖表单清洗、关联景点解析与攻略创建。"""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import QueryDict
from django.test import TestCase, override_settings

from accounts.models import User
from guides import services
from guides.models import TravelGuide, TravelGuideAttraction, TravelGuideImage
from travel.models import Attraction


class GuideTestBase(TestCase):
    """功能说明：为攻略测试提供临时媒体目录和公共测试数据。"""

    @classmethod
    def setUpClass(cls):
        """把媒体目录指向临时文件夹，避免测试写入项目 media 目录。"""
        cls._temp_media = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        """恢复媒体目录配置并清理临时文件。"""
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._temp_media, ignore_errors=True)

    def setUp(self):
        """创建测试用户和两个不同城市的景点。"""
        self.user = User.objects.create_user(username='tester', password='test-pass-123')
        self.attraction_hz = Attraction.objects.create(
            poi_id=1001,
            name='西湖',
            city_name='杭州',
            detail_url='https://example.com/xihu',
            actual_price='免费',
            longitude=120.15,
            latitude=30.25,
            score=4.8,
            is_free=True,
            tags='风景',
        )
        self.attraction_cd = Attraction.objects.create(
            poi_id=1002,
            name='宽窄巷子',
            city_name='成都',
            detail_url='https://example.com/kuanzhai',
            actual_price='免费',
            longitude=104.06,
            latitude=30.67,
            score=4.6,
            is_free=True,
            tags='人文',
        )

    def make_image(self, name='cover.png', content_type='image/png', size=1024):
        """构造一个符合校验规则的测试图片。"""
        return SimpleUploadedFile(name, b'0' * size, content_type=content_type)

    def valid_post(self, **overrides) -> QueryDict:
        """构造一份可通过校验的攻略表单数据。"""
        data = {
            'title': '杭州两日慢游攻略',
            'city': '杭州',
            'summary': '西湖与灵隐寺的轻松行程',
            'content': '第一天西湖，第二天灵隐寺。',
        }
        data.update(overrides)
        post = QueryDict('', mutable=True)
        for key, value in data.items():
            post[key] = value
        return post


class ParseAttractionIdsTests(GuideTestBase):
    """功能说明：景点 ID 列表解析测试。"""

    def test_filters_invalid_and_duplicate_ids(self):
        """应过滤空值、非数字和重复项，并保持原顺序。"""
        self.assertEqual(services.parse_attraction_ids(['2', '', '1', '2', 'x']), [2, 1])

    def test_empty_input(self):
        """空输入应返回空列表。"""
        self.assertEqual(services.parse_attraction_ids([]), [])


class SplitAttractionNamesTests(TestCase):
    """功能说明：景点名称文本拆分测试。"""

    def test_mixed_separators(self):
        """中文逗号、分号与换行都应作为分隔符。"""
        names = services.split_attraction_names('西湖，断桥；雷峰塔\n灵隐寺')
        self.assertEqual(names, ['西湖', '断桥', '雷峰塔', '灵隐寺'])

    def test_duplicates_removed(self):
        """重复名称应只保留一次。"""
        self.assertEqual(services.split_attraction_names('西湖,西湖'), ['西湖'])


class CleanGuideFormTests(GuideTestBase):
    """功能说明：攻略表单校验测试。"""

    def test_valid_form_passes(self):
        """完整表单应无错误，并正确解析关联景点。"""
        post = self.valid_post(attraction_names='西湖')
        cleaned, errors = services.clean_guide_form(post, [self.make_image()])
        self.assertEqual(errors, [])
        self.assertEqual(cleaned['attraction_ids'], [self.attraction_hz.id])

    def test_missing_required_fields(self):
        """标题、城市、摘要、正文为空时应逐项报错。"""
        post = self.valid_post(title='  ', city='', summary='', content='')
        _, errors = services.clean_guide_form(post, [self.make_image()])
        self.assertEqual(len(errors), 4)

    def test_title_too_long(self):
        """标题超过 120 字符应报错。"""
        post = self.valid_post(title='长' * 121)
        _, errors = services.clean_guide_form(post, [self.make_image()])
        self.assertTrue(any('120' in error for error in errors))

    def test_image_required(self):
        """未上传图片应提示至少上传一张。"""
        _, errors = services.clean_guide_form(self.valid_post(), [])
        self.assertTrue(any('至少一张' in error for error in errors))

    def test_too_many_images(self):
        """图片超过 9 张应报错。"""
        images = [self.make_image(name=f'{index}.png') for index in range(10)]
        _, errors = services.clean_guide_form(self.valid_post(), images)
        self.assertTrue(any('最多上传' in error for error in errors))

    def test_invalid_image_type(self):
        """非图片类型应被拒绝。"""
        _, errors = services.clean_guide_form(
            self.valid_post(), [self.make_image(name='a.txt', content_type='text/plain')]
        )
        self.assertTrue(any('不是支持的图片格式' in error for error in errors))

    def test_image_too_large(self):
        """单张图片超过 5MB 应报错。"""
        _, errors = services.clean_guide_form(
            self.valid_post(),
            [self.make_image(size=services.MAX_GUIDE_IMAGE_SIZE + 1)],
        )
        self.assertTrue(any('5MB' in error for error in errors))

    def test_unknown_attraction_name_reported(self):
        """输入的名称在库中不存在时应给出提示。"""
        _, errors = services.clean_guide_form(
            self.valid_post(attraction_names='不存在的景点'), [self.make_image()]
        )
        self.assertTrue(any('未找到关联景点' in error for error in errors))

    def test_name_resolution_prefers_city(self):
        """同名景点存在多个城市时优先匹配当前攻略城市。"""
        other = Attraction.objects.create(
            poi_id=1003,
            name='西湖',
            city_name='惠州',
            detail_url='https://example.com/xihu2',
            actual_price='免费',
            longitude=114.4,
            latitude=23.1,
        )
        post = self.valid_post(attraction_names='西湖')
        cleaned, _ = services.clean_guide_form(post, [self.make_image()])
        self.assertEqual(cleaned['attraction_ids'], [self.attraction_hz.id])
        self.assertNotIn(other.id, cleaned['attraction_ids'])


class CreateGuideTests(GuideTestBase):
    """功能说明：攻略创建测试。"""

    def test_creates_guide_with_images_and_attractions(self):
        """创建攻略应同时写入图片与关联景点。"""
        post = self.valid_post(attraction_names='西湖')
        cleaned, errors = services.clean_guide_form(
            post, [self.make_image(name='1.png'), self.make_image(name='2.png')]
        )
        self.assertEqual(errors, [])

        guide = services.create_guide(self.user, cleaned, [self.make_image(name='1.png'), self.make_image(name='2.png')])

        self.assertEqual(guide.author, self.user)
        self.assertEqual(TravelGuideImage.objects.filter(guide=guide).count(), 2)
        self.assertEqual(TravelGuideAttraction.objects.filter(guide=guide).count(), 1)
        self.assertEqual(guide.guide_attractions.first().attraction, self.attraction_hz)

    def test_attraction_ids_popped_from_cleaned_data(self):
        """创建后不应把关联景点字段传给模型，避免字段不存在的报错。"""
        post = self.valid_post(attraction_names='西湖')
        cleaned, _ = services.clean_guide_form(post, [self.make_image()])
        services.create_guide(self.user, cleaned, [self.make_image()])
        self.assertNotIn('attraction_ids', cleaned)


class SearchGuidesTests(GuideTestBase):
    """功能说明：攻略检索测试。"""

    def setUp(self):
        """准备两篇不同城市与内容的攻略。"""
        super().setUp()
        self.hz_guide = TravelGuide.objects.create(
            author=self.user, title='杭州慢游', city='杭州', summary='西湖散步', content='西湖边看日落'
        )
        self.cd_guide = TravelGuide.objects.create(
            author=self.user, title='成都美食', city='成都', summary='火锅串串', content='宽窄巷子吃小吃'
        )

    def test_filter_by_keyword_in_title(self):
        """关键词命中标题时应返回对应攻略。"""
        result = services.search_guides(keyword='杭州')
        self.assertIn(self.hz_guide, result)
        self.assertNotIn(self.cd_guide, result)

    def test_filter_by_city(self):
        """按城市筛选应只返回该城市的攻略。"""
        result = services.search_guides(city='成都')
        self.assertEqual(list(result), [self.cd_guide])

    def test_filter_by_related_attraction_name(self):
        """关键词命中关联景点名称时也应返回攻略。"""
        TravelGuideAttraction.objects.create(guide=self.cd_guide, attraction=self.attraction_cd)
        result = services.search_guides(keyword='宽窄巷子')
        self.assertIn(self.cd_guide, result)

    def test_no_condition_returns_all(self):
        """不传条件应返回全部攻略。"""
        self.assertEqual(services.search_guides().count(), 2)


class GuideDetailTests(GuideTestBase):
    """功能说明：攻略详情浏览量测试。"""

    def test_view_count_increments(self):
        """每次打开详情页浏览量应加一。"""
        guide = TravelGuide.objects.create(
            author=self.user, title='标题', city='杭州', summary='摘要', content='正文'
        )
        first = services.get_guide_detail(guide.id)
        self.assertEqual(first.view_count, 1)

        second = services.get_guide_detail(guide.id)
        self.assertEqual(second.view_count, 2)


class SearchAttractionForGuideTests(GuideTestBase):
    """功能说明：创建攻略时的景点搜索测试。"""

    def test_search_by_name(self):
        """按名称搜索应返回匹配景点。"""
        result = services.search_attraction_for_guide('西湖')
        self.assertEqual(list(result), [self.attraction_hz])

    def test_search_by_tag(self):
        """按标签搜索应返回匹配景点。"""
        result = services.search_attraction_for_guide('人文')
        self.assertEqual(list(result), [self.attraction_cd])

    def test_blank_keyword_returns_empty(self):
        """空关键词应返回空结果，避免全表返回。"""
        self.assertEqual(list(services.search_attraction_for_guide('   ')), [])
