"""功能说明：账号模块测试，覆盖个人资料表单校验与资料更新。"""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from accounts import service
from accounts.models import User


class ProfileTestBase(TestCase):
    """功能说明：为资料测试提供临时媒体目录与测试用户。"""

    @classmethod
    def setUpClass(cls):
        """把媒体目录指向临时文件夹，避免头像写入项目 media 目录。"""
        cls._temp_media = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        """恢复媒体目录配置。"""
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._temp_media, ignore_errors=True)

    def setUp(self):
        """创建两个测试用户。"""
        self.user = User.objects.create_user(username='tester', password='test-pass-123')
        self.other = User.objects.create_user(username='someone', password='test-pass-123')

    def make_avatar(self, name='avatar.png', content_type='image/png', size=1024):
        """构造一个符合校验规则的头像文件。"""
        return SimpleUploadedFile(name, b'0' * size, content_type=content_type)


class CleanProfileFormTests(ProfileTestBase):
    """功能说明：个人资料表单校验测试。"""

    def test_valid_input_passes(self):
        """合法输入应无错误。"""
        cleaned, errors = service.clean_profile_form(
            self.user, {'username': 'newname', 'email': 'a@b.com'}, None
        )
        self.assertEqual(errors, [])
        self.assertEqual(cleaned['username'], 'newname')

    def test_empty_username(self):
        """用户名为空应报错。"""
        _, errors = service.clean_profile_form(self.user, {'username': '  '}, None)
        self.assertIn('请输入用户名。', errors)

    def test_duplicate_username(self):
        """使用他人已占用的用户名应报错。"""
        _, errors = service.clean_profile_form(self.user, {'username': 'someone'}, None)
        self.assertIn('用户名已存在。', errors)

    def test_same_username_for_self_allowed(self):
        """沿用自己当前用户名不应被判为重复。"""
        _, errors = service.clean_profile_form(self.user, {'username': 'tester'}, None)
        self.assertEqual(errors, [])

    def test_username_too_long(self):
        """用户名超过 150 字符应报错。"""
        _, errors = service.clean_profile_form(self.user, {'username': 'a' * 151}, None)
        self.assertTrue(any('150' in error for error in errors))

    def test_avatar_wrong_type(self):
        """头像类型不在允许列表内应报错。"""
        avatar = self.make_avatar(name='a.pdf', content_type='application/pdf')
        _, errors = service.clean_profile_form(self.user, {'username': 'tester'}, avatar)
        self.assertTrue(any('仅支持' in error for error in errors))

    def test_avatar_too_large(self):
        """头像超过 3MB 应报错。"""
        avatar = self.make_avatar(size=service.MAX_AVATAR_SIZE + 1)
        _, errors = service.clean_profile_form(self.user, {'username': 'tester'}, avatar)
        self.assertTrue(any('3MB' in error for error in errors))


class UpdateProfileTests(ProfileTestBase):
    """功能说明：个人资料更新测试。"""

    def test_updates_username_and_email(self):
        """用户名与邮箱应被持久化。"""
        cleaned, _ = service.clean_profile_form(
            self.user, {'username': 'anlan', 'email': 'anlan@example.com'}, None
        )
        service.update_profile(self.user, cleaned)

        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'anlan')
        self.assertEqual(self.user.email, 'anlan@example.com')

    def test_avatar_saved_when_uploaded(self):
        """上传头像后用户头像字段应被写入。"""
        avatar = self.make_avatar()
        cleaned, errors = service.clean_profile_form(
            self.user, {'username': 'tester'}, avatar
        )
        self.assertEqual(errors, [])

        service.update_profile(self.user, cleaned)

        self.user.refresh_from_db()
        self.assertTrue(self.user.avatar.name)


class UserFavoriteQueryTests(ProfileTestBase):
    """功能说明：个人中心收藏查询测试。"""

    def test_only_returns_current_user_favorites(self):
        """只应返回当前用户自己的收藏。"""
        from travel.models import Attraction, AttractionFavorite

        attraction = Attraction.objects.create(
            poi_id=3001,
            name='测试景点',
            city_name='杭州',
            detail_url='https://example.com/c',
            actual_price='免费',
            longitude=120.1,
            latitude=30.2,
        )
        AttractionFavorite.objects.create(user=self.user, attraction=attraction)

        self.assertEqual(service.get_user_favorites(self.user).count(), 1)
        self.assertEqual(service.get_user_favorites(self.other).count(), 0)
