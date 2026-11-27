"""AI 采纳率面板聚合计算（ClawHunt #1881 / S3-DASH-015 样品）。

对应任务约定的接口：
  GET /api/dash/ai-adoption?site_id=&period=

按 AI 功能返回输出数、采纳数、采纳率、修改幅度中位数（草稿与定稿的差异比例）、
驳回原因分布；知识问答另返回拒答率与有用率；智能客服另返回升级人工率；
近 6 个月趋势。采纳率连续 2 个月低于阈值（默认 30%，口径库配置）的功能
返回 flag=low_adoption。

本样品不用 Web 框架与数据库依赖：聚合函数是纯函数，输入为月度统计记录，
输出为面板数据结构；生产接线时把 aggregate() 与 get_ai_adoption() 的结果
原样挂到 FastAPI 路由上（见 README 的接线示例）。
只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field


@dataclass
class MonthlyStats:
    """一个功能某个月的统计记录（虚构数据）。"""

    feature: str
    month: str  # YYYY-MM
    outputs: int = 0
    adopted: int = 0
    edit_ratios: list[float] = field(default_factory=list)
    rejections: dict[str, int] = field(default_factory=dict)
    # 知识问答专用：拒答数 / 有用投票数 / 已回答总数
    refused: int = 0
    helpful: int = 0
    answered: int = 0
    # 智能客服专用：升级人工数
    escalated: int = 0


def adoption_rate(outputs: int, adopted: int) -> float:
    """采纳率 = 采纳数 / 输出数；输出数为 0 时返回 0.0。"""
    if outputs <= 0:
        return 0.0
    return adopted / outputs


def median_edit_ratio(ratios: list[float]) -> float:
    """修改幅度中位数；无样本时返回 0.0。"""
    if not ratios:
        return 0.0
    return statistics.median(ratios)


def _merge_rejections(records: list[MonthlyStats]) -> dict[str, int]:
    merged: dict[str, int] = {}
    for record in records:
        for reason, count in record.rejections.items():
            merged[reason] = merged.get(reason, 0) + count
    return dict(sorted(merged.items()))


def aggregate_feature(records: list[MonthlyStats], threshold: float) -> dict:
    """聚合一个功能的全部月度记录，返回面板行。"""
    ordered = sorted(records, key=lambda r: r.month)
    outputs = sum(r.outputs for r in ordered)
    adopted = sum(r.adopted for r in ordered)
    ratios = [v for r in ordered for v in r.edit_ratios]
    row: dict = {
        "feature": ordered[0].feature if ordered else "",
        "outputs": outputs,
        "adopted": adopted,
        "adoption_rate": adoption_rate(outputs, adopted),
        "median_edit_ratio": median_edit_ratio(ratios),
        "rejections": _merge_rejections(ordered),
        "trend": [
            {
                "month": r.month,
                "outputs": r.outputs,
                "adopted": r.adopted,
                "adoption_rate": adoption_rate(r.outputs, r.adopted),
                "median_edit_ratio": median_edit_ratio(r.edit_ratios),
            }
            for r in ordered[-6:]
        ],
    }
    feature = row["feature"]
    if feature == "knowledge_qa":
        answered = sum(r.answered for r in ordered)
        row["refusal_rate"] = (sum(r.refused for r in ordered) / answered) if answered > 0 else 0.0
        row["helpful_rate"] = (sum(r.helpful for r in ordered) / answered) if answered > 0 else 0.0
    if feature == "customer_service":
        row["escalation_rate"] = (sum(r.escalated for r in ordered) / outputs) if outputs > 0 else 0.0
    recent = [adoption_rate(r.outputs, r.adopted) for r in ordered[-2:]]
    below = len(recent) == 2 and all(rate < threshold for rate in recent)
    flag = "low_adoption" if below else None
    row["flag"] = flag
    return row


def aggregate(records: list[MonthlyStats], registry) -> list[dict]:
    """按功能聚合全部记录；阈值取自口径库（registry.threshold_for(feature)）。"""
    grouped: dict[str, list[MonthlyStats]] = {}
    for record in records:
        grouped.setdefault(record.feature, []).append(record)
    rows = []
    for feature in sorted(grouped):
        rows.append(aggregate_feature(grouped[feature], registry.threshold_for(feature)))
    return rows
