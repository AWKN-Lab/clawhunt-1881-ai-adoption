"""复核队列统计接口桩（ClawHunt #1881 / S3-DASH-015 样品）。

依赖说明：数据来自 AI 复核队列统计接口（S5-GW，先用 mock）、S3-KB 问答日志
与 S3-MATCH 复核记录。本样品用内存桩代替真实依赖，对接点如下：
  - MockReviewQueue.fetch()：返回复核队列当月统计记录；生产替换为 S5-GW
    的 HTTP 客户端，失败时抛 QueueUnavailableError。
  - FailingReviewQueue.fetch()：恒抛 QueueUnavailableError，用于复现
    复核队列接口不可用时的部分返回行为。
  - local_records()：S3-KB 问答日志与 S3-MATCH 复核记录的本地历史数据
    （虚构数据），生产替换为真实日志查询。
"""

from __future__ import annotations

from .adoption import MonthlyStats
from .fixtures import build_fixture_records


class QueueUnavailableError(Exception):
    """复核队列统计接口（S5-GW）不可用。"""


class MockReviewQueue:
    """可用的复核队列 mock：返回当月统计记录。"""

    def __init__(self, records: list[MonthlyStats] | None = None):
        self._records = list(records) if records is not None else []

    def fetch(self, site_id: str, period: str) -> list[MonthlyStats]:
        return [r for r in self._records if r.month == period]


class FailingReviewQueue:
    """不可用的复核队列 mock：恒抛 QueueUnavailableError。"""

    def fetch(self, site_id: str, period: str) -> list[MonthlyStats]:
        raise QueueUnavailableError("S5-GW review queue unavailable")


def local_records() -> list[MonthlyStats]:
    """S3-KB 问答日志与 S3-MATCH 复核记录的本地历史数据（虚构）。"""
    return build_fixture_records()
