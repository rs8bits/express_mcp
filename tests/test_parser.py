from __future__ import annotations

import unittest

from tracking_mcp.business.parser import parse_baidu_tracking


class ParseBaiduTrackingTests(unittest.TestCase):
    def test_should_extract_carrier_latest_and_timeline(self) -> None:
        text = """
        百度一下
        顺丰速运 快递单号 SF1234567890
        最新物流
        2026-04-21 11:03 您的快件已签收，签收人本人
        2026-04-21 09:15 快件派送中，派送员张三
        2026-04-20 18:22 快件已到达上海转运中心
        """

        result = parse_baidu_tracking(
            text=text,
            tracking_no="SF1234567890",
            source="baidu_search_result_page",
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.status, "success")
        self.assertEqual(result.carrier, "顺丰速运")
        self.assertIsNotNone(result.latest)
        self.assertEqual(result.latest.status, "您的快件已签收")
        self.assertEqual(result.latest.detail, "签收人本人")
        self.assertGreaterEqual(len(result.timeline), 3)

    def test_should_return_parse_failed_when_no_logistics_text(self) -> None:
        text = """
        百度一下
        这里是普通搜索结果。
        没有明确的物流摘要，也没有可识别的时间线。
        """

        result = parse_baidu_tracking(
            text=text,
            tracking_no="TEST123456",
            source="baidu_search_result_page",
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.status, "parse_failed")

    def test_should_return_blocked_when_challenge_page_detected(self) -> None:
        text = """
        百度安全验证
        请输入验证码
        """

        result = parse_baidu_tracking(
            text=text,
            tracking_no="TEST123456",
            source="baidu_search_result_page",
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.status, "blocked")

    def test_should_extract_split_time_and_status_lines_with_afternoon_marker(self) -> None:
        text = """
        圆通速递
        物流追踪
        2026年04月20日 下午03:58:35 最新
        您的快件已到达[代收点][南昌大学27栋拼多多驿站]，请及时取件
        2026年04月20日 下午02:26:45
        [江西省南昌市红角洲] 的袁双欢（15979185807） 正在为您派件
        """

        result = parse_baidu_tracking(
            text=text,
            tracking_no="YT8860548256557",
            source="baidu_search_result_page",
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.carrier, "圆通速递")
        self.assertIsNotNone(result.latest)
        self.assertEqual(result.latest.time, "2026-04-20 下午03:58:35")
        self.assertIn("已到达", result.latest.status)
        self.assertGreaterEqual(len(result.timeline), 2)


if __name__ == "__main__":
    unittest.main()
