# clawhunt-1881-ai-adoption

ClawHunt #1881 样品仓（任务编码 S3-DASH-015）：会员空间平台 · AI 采纳率面板的聚合接口。

实现 `GET /api/dash/ai-adoption?site_id=&period=` 的聚合逻辑：按 AI 功能返回
输出数、采纳数、采纳率、修改幅度中位数（草稿与定稿的差异比例）、驳回原因分布；
知识问答另返回拒答率与有用率；智能客服另返回升级人工率；近 6 个月趋势。
采纳率连续 2 个月低于阈值（默认 30%，口径库配置）的功能返回 flag=low_adoption。
只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。

## 接口与响应信封

```http
GET /api/dash/ai-adoption?site_id=site-001&period=2026-12
```

统一响应信封：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "site_id": "site-001",
    "period": "2026-12",
    "features": [
      {
        "feature": "knowledge_qa",
        "outputs": 600,
        "adopted": 489,
        "adoption_rate": 0.815,
        "median_edit_ratio": 0.2,
        "rejections": {"事实错误": 12, "格式问题": 6},
        "refusal_rate": 0.1,
        "helpful_rate": 0.715,
        "flag": null,
        "trend": [{"month": "2026-07", "outputs": 100, "adopted": 80, "adoption_rate": 0.8, "median_edit_ratio": 0.2}]
      }
    ]
  },
  "partial": false,
  "missing_sources": []
}
```

复核队列接口（S5-GW）不可用时仍返回 200 与部分数据，`partial` 为 true，
`missing_sources` 为 `["S5-GW"]`，`message` 为 `partial: missing S5-GW`；
其余功能的数据照常按本地记录（S3-KB、S3-MATCH）计算。

参数校验：`site_id` 缺失返回 400（`DASH_SITE_ID_REQUIRED`）；
`period` 不是 YYYY-MM 返回 400（`DASH_PERIOD_INVALID`）。

## 口径库

`src/registry.py` 登记每个功能的阈值与附加指标，默认阈值 0.30：

| 功能编码 | 功能 | 阈值 | 附加指标 |
|---|---|---|---|
| knowledge_qa | 知识问答 | 0.30 | refusal_rate（拒答率）、helpful_rate（有用率） |
| supply_extract | 供需抽取 | 0.30 | 无 |
| match_recommend | 匹配推荐 | 0.30 | 无 |
| customer_service | 智能客服 | 0.30 | escalation_rate（升级人工率） |

后续接入的新功能先在口径库登记编码、阈值与附加指标，再接入聚合。

## 运行与测试

```bash
bash setup.sh
```

一键自测分三步：1/3 pytest；2/3 变异自证；3/3 MANIFEST 核验。
全部通过打印 `SELFTEST: PASS`。首次运行会自动建仓内 `.venv` 并安装 pytest。

也可直接跑：

```bash
python3 -m pytest -q tests/                 # 29 个测试
python3 scripts/mutation_check.py           # 变异自证（3 个变异均须被测试抓住）
```

## 验收结果（本机实测，见 evidence/ 原始日志）

- pytest：29 passed（见 `evidence/pytest-20261127.log`）。
- 变异自证：MUTATION CHECK: PASS，3/3 变异均被对应测试抓住（见 `evidence/mutation-check-20261127.log`）。
- 一键复跑：SELFTEST: PASS（见 `evidence/selftest-setup-sh-20261127.log`）。

验收标准对照：

1. 虚构数据集上各功能采纳率与修改幅度中位数与手工计算一致（测试）——手工计算测试用字面算式写死期望值（知识问答 489/600=0.815、修改幅度中位数 0.20、匹配推荐 122/200=0.61），不是调被测函数算出来的；29 个测试全部通过。
2. 连续 2 个月低于阈值的功能带 low_adoption 标记（测试）——虚构数据里供需抽取 11 月 0.25、12 月 0.20，连续 2 个月低于 0.30，带 low_adoption 标记；单月低于阈值、恰等于阈值、最新月回升、自定义阈值四种边界情形各有测试通过。
3. 复核队列接口不可用时接口返回部分数据并标明缺失来源（测试）——FailingReviewQueue 恒抛 QueueUnavailableError 时接口仍返回 200，partial 为 true，missing_sources 为 ["S5-GW"]，4 个功能的数据照常按本地记录算出，采纳率与中位数与本地聚合逐项一致。

## 文件说明

- `src/adoption.py`：聚合计算本体（采纳率、中位数、驳回原因分布、附加指标、近 6 个月趋势、low_adoption 判定）。
- `src/registry.py`：口径库（功能编码、阈值、附加指标）。
- `src/api.py`：聚合接口适配层，`get_ai_adoption()` 返回 `(http_status, body)`，与约定接口的映射一致。
- `src/stubs.py`：S5-GW 复核队列统计接口的 mock 与恒失败 mock、S3-KB / S3-MATCH 本地历史数据的对接点。
- `src/fixtures.py`：虚构数据集（4 个功能 x 6 个月）。
- `tests/test_adoption.py`：29 个 pytest 测试。
- `scripts/mutation_check.py`：变异自证脚本。
- `MANIFEST`：交付文件 SHA256 清单（不含 MANIFEST 自身与自测输出日志 `evidence/selftest-setup-sh-20261127.log`——后者是自测的输出文件，写入即改变自身哈希，无法列入清单自证）。

## 生产接线（FastAPI）

`get_ai_adoption()` 是约定接口的纯函数等价实现，生产时挂到 FastAPI 路由即可：

```python
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from src.api import get_ai_adoption
from src.stubs import MockReviewQueue, local_records

router = APIRouter()

@router.get("/api/dash/ai-adoption")
def ai_adoption(site_id: str = Query(...), period: str = Query(...)):
    status, payload = get_ai_adoption(site_id, period, queue_client,
                                      local_records())
    return JSONResponse(status_code=status, content=payload)
```

其中 `queue_client` 替换为 S5-GW 的真实 HTTP 客户端（失败时抛
QueueUnavailableError，走部分返回分支），`local_records()` 替换为
S3-KB 问答日志与 S3-MATCH 复核记录的真实查询；权限依赖与缓存按平台
统一约定接在路由层；业务表统一含 id(UUID)、org_id、site_id、created_at、
created_by、updated_at、deleted_at（软删除），金额以「分」存整数，
配置与密钥只从环境变量读取。

## 未做项（诚实记录）

- 未接真实 FastAPI / PostgreSQL / Redis：样品用内存模型与纯函数接口层，状态码与响应信封映射与约定一致，生产接线见上节。
- 未接真实 S5-GW、S3-KB 与 S3-MATCH：用内存桩代替，对接点见 `src/stubs.py`。
- 未做前端驾驶舱页面与小程序侧：本单范围是聚合接口、口径库计算函数注册、虚构数据集与测试、OpenAPI 文档片段。
- 未接真实权限依赖与缓存：路由层待接，接口层已预留 site_id 入参与统一响应信封。
