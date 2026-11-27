"""聚合接口适配层（ClawHunt #1881 / S3-DASH-015 样品）。

对应任务约定的接口：
  GET /api/dash/ai-adoption?site_id=&period=

本样品不用 Web 框架依赖：get_ai_adoption() 是该接口的纯函数等价实现，
返回 (http_status, body)，统一响应信封为
  {"code": 0, "message": ..., "data": {...}, "partial": bool, "missing_sources": [...]}；
复核队列接口（S5-GW）不可用时仍返回 200 与部分数据，并在 missing_sources
里标明缺失来源 S5-GW、partial 置为 true。生产接线时把本函数体原样挂到
FastAPI 路由上（见 README 的接线示例）。
"""

from __future__ import annotations

import re

from .adoption import MonthlyStats, aggregate
from .registry import Registry
from .stubs import QueueUnavailableError

_PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def get_ai_adoption(site_id: str, period: str, queue_client,
                    local_records: list[MonthlyStats],
                    registry: Registry | None = None):
    """处理一次聚合接口请求，返回 (http_status, body)。"""
    if not site_id or not str(site_id).strip():
        return 400, {"code": 400, "message": "site_id required",
                     "error_code": "DASH_SITE_ID_REQUIRED",
                     "data": None, "partial": False, "missing_sources": []}
    if not _PERIOD_RE.match(period or ""):
        return 400, {"code": 400, "message": "period must be YYYY-MM",
                     "error_code": "DASH_PERIOD_INVALID",
                     "data": None, "partial": False, "missing_sources": []}
    reg = registry or Registry()
    missing_sources: list[str] = []
    queue_records: list[MonthlyStats] = []
    try:
        queue_records = list(queue_client.fetch(site_id, period))
    except QueueUnavailableError:
        missing_sources.append("S5-GW")
    merged: dict[tuple[str, str], MonthlyStats] = {}
    for record in list(local_records) + queue_records:
        merged[(record.feature, record.month)] = record
    rows = aggregate(list(merged.values()), reg)
    partial = bool(missing_sources)
    message = "partial: missing S5-GW" if partial else "ok"
    body = {
        "code": 0,
        "message": message,
        "data": {
            "site_id": site_id,
            "period": period,
            "features": rows,
        },
        "partial": partial,
        "missing_sources": missing_sources,
    }
    return 200, body
