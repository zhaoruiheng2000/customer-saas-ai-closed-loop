# 项目5｜可复现脚本与运行环境

## 环境

- Python 3.14.7（`D:\python\python.exe`），仅用标准库；Node v22.23.4 仅用于 Demo JS 语法校验。
- 无 OCR/VLM/模型 API Key；全部数据为模拟/自测。
- Mock ERP：SQLite `03_数据与模拟资产/mock_erp.db` + JSON 镜像 `mock_erp_state.json`。

## 复现命令（PowerShell）

```powershell
$py = "D:\python\python.exe"
$root = "D:\SaaS个人项目\05_客户侧SaaS_AI功能闭环"

# 1 生成模拟资产（单据/对话/报价/schema/GT）
& $py -X utf8 "$root\09_脚本与可复现环境\generate_data.py"

# 2 闭环演示 + 闸门断言（应输出 ASSERTIONS 5/5 PASS）
& $py -X utf8 "$root\09_脚本与可复现环境\run_demo.py"

# 3 评测 v1/v2（输出字段/分级/回写指标）
& $py -X utf8 "$root\09_脚本与可复现环境\eval_run.py"

# 4 生成指标看板 HTML
& $py -X utf8 "$root\09_脚本与可复现环境\make_dashboard.py"

# 查看 Mock ERP 状态
& $py -X utf8 "$root\09_脚本与可复现环境\pipeline.py" state
```

## 脚本说明

| 脚本 | 职责 |
|---|---|
| `generate_data.py` | 生成 6 份模拟单据、2 组对话、2 组报价、字段 Schema、供应商目录、GT |
| `pipeline.py` | 核心引擎：模拟解析、置信度、分级、闸门、幂等回写、审计、Mock ERP 状态 |
| `run_demo.py` | 六单闭环演示与 5 项硬断言 |
| `eval_run.py` | v1/v2 对照评测，输出评测集 CSV、结果 JSON、badcase 表、metrics.json |
| `make_dashboard.py` | 从 metrics.json 生成自包含指标看板 HTML |

## 断言清单（run_demo.py）

1. DOC001 判 A_AUTO；
2. B 级未确认回写返回 `HITL_REQUIRED`；
3. DOC003/DOC004 回写被强制阻断；
4. DOC006 重复单号返回 `DUPLICATE`；
5. 汇总回写数=3、审计数=3。

## 注意

- `reset` 采用 SQL `DELETE` 清表而非删除文件，避免沙箱回收站限制。
- 所有指标均为脚本实测的模拟数据，不代表真实模型或真实业务表现。
