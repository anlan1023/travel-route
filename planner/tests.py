"""功能说明：路线规划核心逻辑单元测试，覆盖解析、排序、路线生成与质量校验。"""
from django.test import SimpleTestCase

from planner.Agent.Utils.route_utils import (
    build_route_stops,
    build_stop_intro,
    normalize_float,
    parse_budget_amount,
    parse_travel_days,
    rank_candidate_dicts,
    split_preferences,
    validate_route_plan_quality,
)


class ParseBudgetAmountTests(SimpleTestCase):
    """功能说明：预算文本解析测试。"""

    def test_plain_number_with_unit(self):
        """纯数字加单位应正确提取金额。"""
        self.assertEqual(parse_budget_amount('2000元'), 2000.0)

    def test_number_with_prefix_text(self):
        """带「人均」前缀的常见输入也应能提取金额。"""
        self.assertEqual(parse_budget_amount('人均2000元'), 2000.0)

    def test_decimal_amount(self):
        """小数预算应保留小数部分。"""
        self.assertEqual(parse_budget_amount('500.5元'), 500.5)

    def test_text_without_digits_returns_none(self):
        """不含数字的文本应返回 None，由调用方跳过预算判断。"""
        self.assertIsNone(parse_budget_amount('预算充足'))


class ParseTravelDaysTests(SimpleTestCase):
    """功能说明：出行天数解析测试。"""

    def test_standard_day_format(self):
        """「5天4晚」应解析为 5 天。"""
        self.assertEqual(parse_travel_days('5天4晚'), 5)

    def test_weekend_keyword(self):
        """「周末」默认按 2 天计算。"""
        self.assertEqual(parse_travel_days('周末'), 2)

    def test_one_day_keyword(self):
        """「一日游」按 1 天计算。"""
        self.assertEqual(parse_travel_days('一日游'), 1)

    def test_days_are_capped_at_ten(self):
        """超过 10 天的输入应被截断，避免路线规模失控。"""
        self.assertEqual(parse_travel_days('20天'), 10)

    def test_empty_input_falls_back_to_one_day(self):
        """空输入应回退为 1 天。"""
        self.assertEqual(parse_travel_days(''), 1)


class SplitPreferencesTests(SimpleTestCase):
    """功能说明：偏好关键词拆分测试。"""

    def test_mixed_separators(self):
        """中英文分隔符混用时应拆分出干净的关键词。"""
        self.assertEqual(
            split_preferences('风景,美食；亲子、夜景'),
            ['风景', '美食', '亲子', '夜景'],
        )

    def test_blank_input(self):
        """空白输入应返回空列表。"""
        self.assertEqual(split_preferences('   '), [])


class NormalizeFloatTests(SimpleTestCase):
    """功能说明：数值安全转换测试。"""

    def test_valid_values(self):
        """数字与数字字符串均应转换成功。"""
        self.assertEqual(normalize_float(4), 4.0)
        self.assertEqual(normalize_float('4.5'), 4.5)

    def test_invalid_values_use_default(self):
        """空值与非法值应返回默认值。"""
        self.assertEqual(normalize_float(None, -1), -1)
        self.assertEqual(normalize_float('未知', 0), 0)


class RankCandidateDictsTests(SimpleTestCase):
    """功能说明：候选景点排序测试。"""

    def test_higher_score_ranks_first(self):
        """在偏好与预算相同的前提下，评分更高的景点应排前面。"""
        candidates = [
            {'id': 1, 'name': '普通景点', 'score': 4.0, 'heat_score': 0},
            {'id': 2, 'name': '高分景点', 'score': 4.9, 'heat_score': 0},
        ]
        ranked = rank_candidate_dicts(candidates, preferences='', budget='')
        self.assertEqual([item['id'] for item in ranked], [2, 1])

    def test_preference_keyword_boost(self):
        """命中偏好关键词时应获得加分并改变排序。"""
        candidates = [
            {'id': 1, 'name': '城市广场', 'score': 4.5, 'heat_score': 0, 'tags': '城市'},
            {'id': 2, 'name': '森林景区', 'score': 4.0, 'heat_score': 0, 'tags': '风景'},
        ]
        ranked = rank_candidate_dicts(candidates, preferences='风景', budget='')
        self.assertEqual(ranked[0]['id'], 2)

    def test_free_attraction_preferred(self):
        """免费景点应比同评分收费景点得分更高。"""
        candidates = [
            {'id': 1, 'name': '收费景点', 'score': 4.5, 'heat_score': 0, 'market_price': 200},
            {'id': 2, 'name': '免费景点', 'score': 4.5, 'heat_score': 0, 'is_free': True},
        ]
        ranked = rank_candidate_dicts(candidates, preferences='', budget='300元')
        self.assertEqual(ranked[0]['id'], 2)

    def test_over_budget_attraction_penalized(self):
        """超出预算的收费景点应被扣分。"""
        candidates = [
            {'id': 1, 'name': '高价景点', 'score': 4.6, 'heat_score': 0, 'market_price': 900},
            {'id': 2, 'name': '低价景点', 'score': 4.0, 'heat_score': 0, 'market_price': 50},
        ]
        ranked = rank_candidate_dicts(candidates, preferences='', budget='100元')
        self.assertEqual(ranked[0]['id'], 2)

    def test_empty_candidates(self):
        """空列表应原样返回，不抛异常。"""
        self.assertEqual(rank_candidate_dicts([], '风景', '2000元'), [])


class BuildRouteStopsTests(SimpleTestCase):
    """功能说明：路线站点生成测试。"""

    def _candidates(self, count: int) -> list[dict]:
        """构造测试用候选景点。"""
        return [
            {
                'id': index,
                'name': f'景点{index}',
                'city_name': '杭州',
                'score': 4.0 + index * 0.01,
                'longitude': 120.0 + index * 0.01,
                'latitude': 30.0 + index * 0.01,
                'tags': '风景',
                'is_free': True,
            }
            for index in range(1, count + 1)
        ]

    def test_stop_count_limited_by_days(self):
        """2 天行程最多安排 8 个站点。"""
        stops = build_route_stops(
            self._candidates(12), travel_time='2天', budget='2000元', preferences='风景'
        )
        self.assertEqual(len(stops), 8)

    def test_day_index_and_sequence(self):
        """站点应按每 4 站一天切分，序号从 1 重新计数。"""
        stops = build_route_stops(
            self._candidates(6), travel_time='2天', budget='2000元', preferences='风景'
        )
        self.assertEqual([stop['day_index'] for stop in stops], [1, 1, 1, 1, 2, 2])
        self.assertEqual([stop['sequence'] for stop in stops], [1, 2, 3, 4, 1, 2])

    def test_required_fields_present(self):
        """生成的站点应包含地图渲染与展示所需字段。"""
        stops = build_route_stops(
            self._candidates(2), travel_time='1天', budget='2000元', preferences='风景'
        )
        for stop in stops:
            for field in (
                'attraction_id', 'day_index', 'sequence',
                'name', 'longitude', 'latitude', 'intro',
            ):
                self.assertIn(field, stop)


class BuildStopIntroTests(SimpleTestCase):
    """功能说明：站点介绍文案生成测试。"""

    def test_free_attraction_text(self):
        """免费景点应输出「免费游览」文案。"""
        intro = build_stop_intro({'tags': '风景', 'score': 4.8, 'is_free': True}, '风景')
        self.assertIn('免费游览', intro)

    def test_paid_attraction_uses_actual_price(self):
        """收费景点应带上实际票价信息。"""
        intro = build_stop_intro(
            {'tags': '博物馆', 'score': 4.5, 'is_free': False, 'actual_price': '80元'},
            '人文',
        )
        self.assertIn('80元', intro)


class ValidateRoutePlanQualityTests(SimpleTestCase):
    """功能说明：路线质量校验测试。"""

    def test_empty_route_is_invalid(self):
        """空路线应判定为不可用并给出建议。"""
        result = validate_route_plan_quality(
            [], budget='2000元', travel_time='3天', preferences='风景'
        )
        self.assertFalse(result['is_valid'])
        self.assertEqual(result['score'], 0)
        self.assertTrue(result['suggestions'])

    def test_good_route_scores_full(self):
        """符合天数、偏好与预算的路线应拿到满分且无问题项。"""
        stops = [
            {
                'day_index': 1,
                'sequence': 1,
                'name': '西湖',
                'intro': '风景，评分 4.8。免费游览，适合偏好“风景”的行程安排。',
                'longitude': 120.15,
                'latitude': 30.25,
            }
        ]
        result = validate_route_plan_quality(
            stops, budget='2000元', travel_time='1天', preferences='风景'
        )
        self.assertTrue(result['is_valid'])
        self.assertEqual(result['score'], 100)
        self.assertEqual(result['issues'], [])

    def test_day_overflow_detected(self):
        """站点天数超过用户出行天数时应报出问题。"""
        stops = [
            {'day_index': 4, 'sequence': 1, 'name': '景点A', 'intro': '风景'},
            {'day_index': 4, 'sequence': 2, 'name': '景点B', 'intro': '风景'},
        ]
        result = validate_route_plan_quality(
            stops, budget='2000元', travel_time='2天', preferences='风景'
        )
        self.assertFalse(result['is_valid'])
        self.assertTrue(any('超过用户输入的' in issue for issue in result['issues']))

    def test_preference_mismatch_detected(self):
        """站点与偏好完全不匹配时应给出提示。"""
        stops = [
            {'day_index': 1, 'sequence': 1, 'name': '城市商场', 'intro': '购物，评分 4.2。'},
        ]
        result = validate_route_plan_quality(
            stops, budget='2000元', travel_time='1天', preferences='海滩'
        )
        self.assertTrue(any('匹配度偏低' in issue for issue in result['issues']))

    def test_low_budget_without_free_stop_detected(self):
        """低预算路线缺少免费景点时应给出提示。"""
        stops = [
            {'day_index': 1, 'sequence': 1, 'name': '主题乐园', 'intro': '门票参考: 300元'},
        ]
        result = validate_route_plan_quality(
            stops, budget='200元', travel_time='1天', preferences=''
        )
        self.assertTrue(any('低预算' in issue for issue in result['issues']))

    def test_stop_count_overflow_detected(self):
        """站点数量超过天数承载上限时应报出问题。"""
        stops = [
            {'day_index': 1, 'sequence': index, 'name': f'景点{index}', 'intro': '风景'}
            for index in range(1, 10)
        ]
        result = validate_route_plan_quality(
            stops, budget='2000元', travel_time='1天', preferences='风景'
        )
        self.assertTrue(any('合理承载数量' in issue for issue in result['issues']))
