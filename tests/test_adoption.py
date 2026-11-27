"""AI 采纳率面板聚合接口测试（ClawHunt #1881 / S3-DASH-015 样品）。

手工计算对照：test_hand_calc_* 用例的期望值是测试里用字面算式写死的，
不是调被测函数算出来的；改坏被测函数时这些用例必须变红。
"""

from src.adoption import (
    MonthlyStats,
    adoption_rate,
    aggregate,
    aggregate_feature,
    median_edit_ratio,
)
from src.api import get_ai_adoption
from src.fixtures import MONTHS, build_fixture_records
from src.registry import Registry
from src.stubs import FailingReviewQueue, MockReviewQueue, local_records


def _rec(feature, month, adopted, ratios=None, **kw):
    return MonthlyStats(feature=feature, month=month, outputs=100,
                        adopted=adopted, edit_ratios=list(ratios or []), **kw)


# ---- 基础计算 ----

def test_adoption_rate_basic():
    assert adoption_rate(100, 80) == 0.8


def test_adoption_rate_zero_outputs():
    assert adoption_rate(0, 0) == 0.0


def test_median_edit_odd():
    # 中位数 0.20；均值是 0.40，改成均值实现时本用例必须变红。
    assert median_edit_ratio([0.10, 0.20, 0.90]) == 0.20


def test_median_edit_even():
    assert median_edit_ratio([0.10, 0.20, 0.30, 0.40]) == 0.25


def test_median_edit_empty():
    assert median_edit_ratio([]) == 0.0


# ---- AC1：手工计算一致 ----

def test_hand_calc_single_month_matches_manual():
    row = aggregate_feature(
        [_rec("knowledge_qa", "2026-12", 80, [0.10, 0.20, 0.30],
              rejections={"格式问题": 2, "事实错误": 1},
              refused=10, helpful=70, answered=100)],
        threshold=0.30,
    )
    assert row["outputs"] == 100
    assert row["adopted"] == 80
    assert row["adoption_rate"] == 80 / 100
    assert row["median_edit_ratio"] == 0.20
    assert row["rejections"] == {"事实错误": 1, "格式问题": 2}
    assert row["refusal_rate"] == 10 / 100
    assert row["helpful_rate"] == 70 / 100
    assert row["flag"] is None


def test_hand_calc_multi_month_totals_match_manual():
    rows = aggregate([
        _rec("match_recommend", "2026-11", 60, [0.10, 0.20, 0.30]),
        _rec("match_recommend", "2026-12", 62, [0.20, 0.30, 0.40]),
    ], Registry())
    assert len(rows) == 1
    row = rows[0]
    assert row["outputs"] == 100 + 100
    assert row["adopted"] == 60 + 62
    assert row["adoption_rate"] == 122 / 200
    # 六个样本的中位数：0.10, 0.20, 0.20, 0.30, 0.30, 0.40 -> (0.20+0.30)/2
    assert row["median_edit_ratio"] == 0.25


def test_hand_calc_fixture_totals_match_manual():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    qa = rows["knowledge_qa"]
    assert qa["outputs"] == 6 * 100
    assert qa["adopted"] == 80 + 82 + 78 + 85 + 81 + 83
    assert qa["adoption_rate"] == 489 / 600
    assert qa["median_edit_ratio"] == 0.20
    assert qa["refusal_rate"] == (10 + 9 + 12 + 8 + 11 + 10) / 600
    assert qa["helpful_rate"] == (70 + 72 + 68 + 75 + 71 + 73) / 600
    cs = rows["customer_service"]
    assert cs["escalation_rate"] == (15 + 14 + 16 + 13 + 15 + 14) / 600


def test_rejection_distribution_merged():
    rows = aggregate([
        _rec("supply_extract", "2026-11", 25, [0.20],
             rejections={"抽取不全": 3, "字段错位": 1}),
        _rec("supply_extract", "2026-12", 20, [0.20],
             rejections={"抽取不全": 2}),
    ], Registry())
    assert rows[0]["rejections"] == {"抽取不全": 5, "字段错位": 1}


def test_qa_extra_rates_present():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    assert "refusal_rate" in rows["knowledge_qa"]
    assert "helpful_rate" in rows["knowledge_qa"]


def test_non_qa_features_have_no_refusal_rate():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    assert "refusal_rate" not in rows["match_recommend"]
    assert "helpful_rate" not in rows["supply_extract"]


def test_customer_service_escalation_rate():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    assert rows["customer_service"]["escalation_rate"] == 87 / 600
    assert "escalation_rate" not in rows["knowledge_qa"]


def test_trend_has_six_months_sorted():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    trend = rows["knowledge_qa"]["trend"]
    assert [t["month"] for t in trend] == MONTHS
    assert len(trend) == 6


def test_trend_month_rate_values():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    trend = {t["month"]: t for t in rows["supply_extract"]["trend"]}
    assert trend["2026-11"]["adoption_rate"] == 0.25
    assert trend["2026-12"]["adoption_rate"] == 0.20
    assert trend["2026-12"]["median_edit_ratio"] == 0.30


# ---- AC2：连续 2 个月低于阈值带 low_adoption ----

def test_low_adoption_two_consecutive_months_below():
    rows = aggregate([
        _rec("supply_extract", "2026-10", 35, [0.20]),
        _rec("supply_extract", "2026-11", 25, [0.20]),
        _rec("supply_extract", "2026-12", 20, [0.20]),
    ], Registry())
    assert rows[0]["flag"] == "low_adoption"


def test_low_adoption_only_one_month_below_no_flag():
    rows = aggregate([
        _rec("supply_extract", "2026-11", 35, [0.20]),
        _rec("supply_extract", "2026-12", 20, [0.20]),
    ], Registry())
    assert rows[0]["flag"] is None


def test_low_adoption_at_threshold_not_flagged():
    rows = aggregate([
        _rec("supply_extract", "2026-11", 30, [0.20]),
        _rec("supply_extract", "2026-12", 30, [0.20]),
    ], Registry())
    assert rows[0]["flag"] is None


def test_low_adoption_custom_threshold():
    custom = Registry({"supply_extract": {"name": "供需抽取", "threshold": 0.50, "extras": []}})
    rows = aggregate([
        _rec("supply_extract", "2026-11", 40, [0.20]),
        _rec("supply_extract", "2026-12", 45, [0.20]),
    ], custom)
    assert rows[0]["flag"] == "low_adoption"


def test_low_adoption_recovers_when_latest_above():
    rows = aggregate([
        _rec("supply_extract", "2026-11", 20, [0.20]),
        _rec("supply_extract", "2026-12", 80, [0.20]),
    ], Registry())
    assert rows[0]["flag"] is None


def test_fixture_supply_extract_is_low_adoption():
    rows = {r["feature"]: r for r in aggregate(build_fixture_records(), Registry())}
    assert rows["supply_extract"]["flag"] == "low_adoption"
    assert rows["knowledge_qa"]["flag"] is None
    assert rows["match_recommend"]["flag"] is None


# ---- AC3：复核队列不可用时返回部分数据并标明缺失来源 ----

def test_api_full_envelope_ok():
    status, body = get_ai_adoption(
        "site-001", "2026-12",
        MockReviewQueue(build_fixture_records()),
        local_records(), Registry())
    assert status == 200
    assert body["code"] == 0
    assert body["message"] == "ok"
    assert body["partial"] is False
    assert body["missing_sources"] == []
    assert body["data"]["site_id"] == "site-001"
    assert body["data"]["period"] == "2026-12"
    assert len(body["data"]["features"]) == 4


def test_api_partial_when_queue_down():
    status, body = get_ai_adoption(
        "site-001", "2026-12", FailingReviewQueue(), local_records(), Registry())
    assert status == 200
    assert body["code"] == 0
    assert body["partial"] is True
    assert body["missing_sources"] == ["S5-GW"]
    assert len(body["data"]["features"]) == 4


def test_api_partial_still_computes_rates():
    _, partial_body = get_ai_adoption(
        "site-001", "2026-12", FailingReviewQueue(), local_records(), Registry())
    expected = {r["feature"]: r for r in aggregate(local_records(), Registry())}
    for row in partial_body["data"]["features"]:
        assert row["adoption_rate"] == expected[row["feature"]]["adoption_rate"]
        assert row["median_edit_ratio"] == expected[row["feature"]]["median_edit_ratio"]
        assert row["flag"] == expected[row["feature"]]["flag"]


def test_api_missing_site_id_400():
    status, body = get_ai_adoption(
        "", "2026-12", MockReviewQueue([]), local_records(), Registry())
    assert status == 400
    assert body["error_code"] == "DASH_SITE_ID_REQUIRED"


def test_api_bad_period_400():
    status, body = get_ai_adoption(
        "site-001", "2026-13", MockReviewQueue([]), local_records(), Registry())
    assert status == 400
    assert body["error_code"] == "DASH_PERIOD_INVALID"


def test_api_period_echo_and_site_echo():
    _, body = get_ai_adoption(
        "site-002", "2026-11", MockReviewQueue([]), local_records(), Registry())
    assert body["data"]["site_id"] == "site-002"
    assert body["data"]["period"] == "2026-11"


# ---- 口径库与虚构数据集 ----

def test_registry_default_threshold_030():
    assert Registry().threshold_for("knowledge_qa") == 0.30
    assert Registry().threshold_for("unknown_feature") == 0.30


def test_registry_feature_names():
    reg = Registry()
    assert reg.registered_features() == [
        "customer_service", "knowledge_qa", "match_recommend", "supply_extract"]
    assert reg.name_for("knowledge_qa") == "知识问答"


def test_fixture_six_months_per_feature():
    records = build_fixture_records()
    assert len(records) == 4 * 6
    for feature in ("knowledge_qa", "supply_extract", "match_recommend", "customer_service"):
        months = sorted(r.month for r in records if r.feature == feature)
        assert months == MONTHS
