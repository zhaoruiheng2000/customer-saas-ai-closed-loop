#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 metrics.json 生成自包含指标看板 HTML。零第三方依赖。"""
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(BASE, "06_指标看板与复盘")
EVAL = os.path.join(BASE, "05_评测集与badcase")

metrics = json.load(open(os.path.join(DASH, "metrics.json"), encoding="utf-8"))
v1, v2 = metrics["v1"], metrics["v2"]
c1 = json.load(open(os.path.join(EVAL, "eval_results_v1.json"), encoding="utf-8"))["cases"]
c2 = json.load(open(os.path.join(EVAL, "eval_results_v2.json"), encoding="utf-8"))["cases"]


def pct(x):
    return "—" if x is None else "%.1f%%" % (x * 100)


def bar(label, a, b, invert=False):
    if a is None or b is None:
        return ""
    w1, w2 = int(a * 320), int(b * 320)
    c1v, c2v = "#dc2626", "#16a34a"
    if invert:
        c1v, c2v = "#16a34a", "#dc2626"
    return f"""<div class="row"><div class="lbl">{label}</div>
      <div class="bars"><div class="bar"><i style="width:{w1}px;background:{c1v}"></i><span>{pct(a)}</span></div>
      <div class="bar"><i style="width:{w2}px;background:{c2v}"></i><span>{pct(b)}</span></div></div></div>"""


rows = [
    ("字段准确率", v1["field_accuracy"], v2["field_accuracy"], False),
    ("分级准确率", v1["status_accuracy"], v2["status_accuracy"], False),
    ("不安全回写率", v1["unsafe_writeback_rate"], v2["unsafe_writeback_rate"], True),
    ("错误回写率", v1["wrong_writeback_rate"], v2["wrong_writeback_rate"], True),
    ("人工复核率", v1["review_rate"], v2["review_rate"], True),
    ("自动通过率", v1["auto_pass_rate"], v2["auto_pass_rate"], False),
]
bars = "".join(bar(*r) for r in rows)

case_rows = ""
for a, b in zip(c1, c2):
    case_rows += ("<tr><td>%s</td><td>%s</td><td>%s</td><td>%d/%d</td><td>%d/%d</td><td>%s</td><td>%s</td></tr>" % (
        a["case_id"], a["status"], b["status"], a["fields_correct"], a["fields_total"],
        b["fields_correct"], b["fields_total"], a["writeback"], b["writeback"]))

html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>项目5｜指标看板</title><style>
body{{margin:0;background:#f6f8fb;color:#0f172a;font:14px/1.6 "Microsoft YaHei",Arial,sans-serif}}
header{{background:#0f172a;color:#fff;padding:16px 28px}}h1{{margin:0;font-size:20px}}
main{{max-width:1100px;margin:20px auto;padding:0 16px}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:18px;margin-bottom:16px}}
h2{{font-size:16px;margin:0 0 12px}}table{{width:100%;border-collapse:collapse;font-size:12px}}
th,td{{padding:7px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#f8fafc;color:#64748b}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px}}
.kpi b{{display:block;font-size:24px;margin-top:4px}}.kpi small{{color:#64748b}}
.row{{display:flex;align-items:center;margin:9px 0}}.lbl{{width:130px;font-size:13px}}
.bars{{flex:1}}.bar{{display:flex;align-items:center;margin:3px 0}}
.bar i{{display:inline-block;height:13px;border-radius:3px;margin-right:8px}}
.bar span{{font-size:12px;color:#475569}}
.legend span{{display:inline-block;width:12px;height:12px;border-radius:3px;margin:0 5px 0 14px;vertical-align:middle}}
.note{{background:#fffbeb;border-left:3px solid #d97706;padding:10px;font-size:12px}}
</style></head><body>
<header><h1>项目5｜非标单据解析闭环 · 指标看板（模拟/自测）</h1></header>
<main>
<div class="card"><div class="kpis">
  <div class="kpi"><small>字段准确率 v1 → v2</small><b>{pct(v1['field_accuracy'])} → {pct(v2['field_accuracy'])}</b></div>
  <div class="kpi"><small>不安全回写率 v1 → v2</small><b>{pct(v1['unsafe_writeback_rate'])} → {pct(v2['unsafe_writeback_rate'])}</b></div>
  <div class="kpi"><small>人工复核率 v1 → v2</small><b>{pct(v1['review_rate'])} → {pct(v2['review_rate'])}</b></div>
  <div class="kpi"><small>引擎均值 v1 → v2</small><b>{v1['engine_avg_ms']} → {v2['engine_avg_ms']} ms</b></div>
</div></div>
<div class="card"><h2>优化前后对比（v1 朴素基线 / v2 治理版）</h2>
<div class="legend"><span style="background:#dc2626"></span>v1<span style="background:#16a34a"></span>v2</div>
{bars}
<div class="note">验证方式：运行 <code>python 09_脚本与可复现环境/eval_run.py</code>，对 6 份模拟单据逐字段比对并复算。全部数据为模拟/自测，非真实客户数据。</div>
</div>
<div class="card"><h2>逐用例结果</h2><table><thead><tr><th>用例</th><th>v1分级</th><th>v2分级</th><th>v1字段</th><th>v2字段</th><th>v1回写</th><th>v2回写</th></tr></thead><tbody>{case_rows}</tbody></table></div>
<div class="card"><h2>取舍说明</h2><p>自动通过率从 {pct(v1['auto_pass_rate'])} 降到 {pct(v2['auto_pass_rate'])}，复核率升到 {pct(v2['review_rate'])}，端到端模拟均值从 {v1['simulated_avg_end_to_end_sec']} 秒升至 {v2['simulated_avg_end_to_end_sec']} 秒。换来的是不安全回写率从 {pct(v1['unsafe_writeback_rate'])} 降到 0。小样本中困难用例占比偏高，复核率不代表真实生产分布。</p></div>
</main></body></html>"""

out = os.path.join(DASH, "指标看板.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("written", out, len(html), "bytes")
