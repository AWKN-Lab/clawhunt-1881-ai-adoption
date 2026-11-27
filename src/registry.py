"""口径库（ClawHunt #1881 / S3-DASH-015 样品）。

按口径库编码取数：每个 AI 功能在口径库里登记中文名、采纳率阈值与
附加指标；阈值默认 30%，可在口径库里按功能覆盖。
"""

from __future__ import annotations

DEFAULT_THRESHOLD = 0.30

FEATURES: dict[str, dict] = {
    "knowledge_qa": {
        "name": "知识问答",
        "threshold": 0.30,
        "extras": ["refusal_rate", "helpful_rate"],
    },
    "supply_extract": {
        "name": "供需抽取",
        "threshold": 0.30,
        "extras": [],
    },
    "match_recommend": {
        "name": "匹配推荐",
        "threshold": 0.30,
        "extras": [],
    },
    "customer_service": {
        "name": "智能客服",
        "threshold": 0.30,
        "extras": ["escalation_rate"],
    },
}


class Registry:
    """口径库：功能编码 -> 阈值与附加指标。"""

    def __init__(self, features: dict[str, dict] | None = None):
        self.features = dict(features) if features is not None else dict(FEATURES)

    def threshold_for(self, feature: str) -> float:
        entry = self.features.get(feature)
        if entry is None:
            return DEFAULT_THRESHOLD
        return float(entry.get("threshold", DEFAULT_THRESHOLD))

    def name_for(self, feature: str) -> str:
        entry = self.features.get(feature)
        return entry.get("name", feature) if entry else feature

    def registered_features(self) -> list[str]:
        return sorted(self.features)
