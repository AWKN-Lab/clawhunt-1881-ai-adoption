"""虚构数据集（ClawHunt #1881 / S3-DASH-015 样品）。

4 个功能 x 6 个月（2026-07 至 2026-12），每月输出数均为 100，
采纳数即采纳率 x 100，数字全部可手工复算：
  - 知识问答：采纳率 0.80 / 0.82 / 0.78 / 0.85 / 0.81 / 0.83，拒答与有用投票齐全。
  - 供需抽取：采纳率逐月下滑，11 月 0.25、12 月 0.20，连续 2 个月低于
    阈值 0.30，应带 low_adoption 标记。
  - 匹配推荐：采纳率 0.60 / 0.62 / 0.58 / 0.61 / 0.59 / 0.63。
  - 智能客服：采纳率 0.50 / 0.52 / 0.48 / 0.51 / 0.49 / 0.53，升级人工数齐全。
只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。
"""

from __future__ import annotations

from .adoption import MonthlyStats

MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]


def _month(feature: str, month: str, adopted: int, ratios: list[float],
           rejections: dict[str, int] | None = None, **extra) -> MonthlyStats:
    return MonthlyStats(
        feature=feature,
        month=month,
        outputs=100,
        adopted=adopted,
        edit_ratios=list(ratios),
        rejections=dict(rejections or {}),
        **extra,
    )


def build_fixture_records() -> list[MonthlyStats]:
    records: list[MonthlyStats] = []
    qa_adopted = [80, 82, 78, 85, 81, 83]
    qa_refused = [10, 9, 12, 8, 11, 10]
    qa_helpful = [70, 72, 68, 75, 71, 73]
    for month, adopted, refused, helpful in zip(MONTHS, qa_adopted, qa_refused, qa_helpful):
        records.append(_month(
            "knowledge_qa", month, adopted, [0.10, 0.20, 0.30],
            {"事实错误": 2, "格式问题": 1},
            refused=refused, helpful=helpful, answered=100,
        ))
    extract_adopted = [50, 45, 40, 35, 25, 20]
    for month, adopted in zip(MONTHS, extract_adopted):
        records.append(_month(
            "supply_extract", month, adopted, [0.20, 0.30, 0.40],
            {"抽取不全": 3, "字段错位": 1},
        ))
    match_adopted = [60, 62, 58, 61, 59, 63]
    for month, adopted in zip(MONTHS, match_adopted):
        records.append(_month(
            "match_recommend", month, adopted, [0.15, 0.25, 0.35],
            {"推荐不相关": 2},
        ))
    cs_adopted = [50, 52, 48, 51, 49, 53]
    cs_escalated = [15, 14, 16, 13, 15, 14]
    for month, adopted, escalated in zip(MONTHS, cs_adopted, cs_escalated):
        records.append(_month(
            "customer_service", month, adopted, [0.10, 0.15, 0.20],
            {"答非所问": 1, "超时未答": 2},
            escalated=escalated,
        ))
    return records
