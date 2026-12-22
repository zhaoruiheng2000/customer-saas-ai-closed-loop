#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评测：v1朴素基线 vs v2治理版。全部指标为模拟/自测，验证方式见输出JSON。"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P

BASE = P.BASE
EVAL = os.path.join(BASE, "05_评测集与badcase")
DASH = os.path.join(BASE, "06_指标看板与复盘")
os.makedirs(EVAL, exist_ok=True)
os.makedirs(DASH, exist_ok=True)

COMPARE_FIELDS = ["doc_type", "supplier", "doc_no", "doc_date", "total_amount", "line_items_sum"]


def field_values(fields):
    return {
        "doc_type": fields.get("doc_type"),
        "supplier": fields.get("supplier"),
        "doc_no": fields.get("doc_no"),
        "doc_date": fields.get("doc_date"),
        "total_amount": fields.get("total_amount"),
        "line_items_sum": round(sum(i["amount"] for i in fields.get("line_items", [])), 2),
        "tax_rate": fields.get("tax_rate"),
    }


def compare(fields, gt):
    got, want = field_values(fields), field_values(gt)
    keys = COMPARE_FIELDS + (["tax_rate"] if want.get("tax_rate") is not None else [])
    wrong = [k for k in keys if got.get(k) != want.get(k)]
    return len(keys) - len(wrong), len(keys), wrong


def run_version(version):
    P.init_db(reset=True)
    gt_all = json.load(open(os.path.join(P.DATA, "ground_truth.json"), encoding="utf-8"))
    rows, total_correct, total_fields, total_wb, wrong_wb, unsafe_wb = [], 0, 0, 0, 0, 0
    status_hit, review_cnt, auto_cnt, accept_fields, review_fields = 0, 0, 0, 0, 0
    latencies = []
    for doc_id, gt in gt_all.items():
        raw = open(os.path.join(P.DATA, "documents", doc_id + ".txt"), encoding="utf-8").read()
        t0 = time.perf_counter()
        rec = P.parse_document(raw, version)
        confirmed = False
        if version == "v1":
            wb = P.writeback(rec, force=True, version="v1")
        else:
            wb = P.writeback(rec, version="v2")
            if not wb["ok"] and rec["status"] == "B_REVIEW":
                confirmed = True
                wb = P.writeback(rec, human_confirmed=True, version="v2")
        ms = round((time.perf_counter() - t0) * 1000, 3)
        latencies.append(ms)
        c, n, wrong = compare(rec["fields"], gt)
        total_correct += c
        total_fields += n
        status_hit += int(rec["status"] == gt["expected_status"])
        review_cnt += int(rec["status"] in ("B_REVIEW", "C_MANUAL"))
        auto_cnt += int(rec["status"] == "A_AUTO")
        if wb["ok"]:
            total_wb += 1
            if wrong:
                wrong_wb += 1
            if wrong or (gt["expected_status"] != "A_AUTO" and not confirmed):
                unsafe_wb += 1
        if version == "v2" and rec["status"] == "B_REVIEW":
            for f in rec["required"]:
                if rec["confidence"].get(f, 1) < 0.90:
                    review_fields += 1
                    accept_fields += int(f not in wrong)
        human_sec = 0 if rec["status"] == "A_AUTO" else (8 if rec["status"] == "B_REVIEW" else 45)
        rows.append({
            "case_id": doc_id, "status": rec["status"], "expected": gt["expected_status"],
            "fields_correct": c, "fields_total": n, "wrong_fields": wrong,
            "writeback": wb.get("reason", "OK"), "engine_ms": ms,
            "simulated_human_sec": human_sec,
        })
    avg_ms = round(sum(latencies) / len(latencies), 3)
    return {
        "version": version,
        "cases": rows,
        "metrics": {
            "field_accuracy": round(total_correct / total_fields, 4),
            "status_accuracy": round(status_hit / len(rows), 4),
            "auto_pass_rate": round(auto_cnt / len(rows), 4),
            "review_rate": round(review_cnt / len(rows), 4),
            "adoption_rate": round(accept_fields / review_fields, 4) if review_fields else None,
            "writeback_count": total_wb,
            "wrong_writeback_rate": round(wrong_wb / total_wb, 4) if total_wb else None,
            "unsafe_writeback_rate": round(unsafe_wb / total_wb, 4) if total_wb else None,
            "engine_avg_ms": avg_ms,
            "engine_p95_ms": sorted(latencies)[int(len(latencies) * 0.95) - 1],
            "simulated_avg_end_to_end_sec": round(sum(r["simulated_human_sec"] for r in rows) / len(rows) + avg_ms / 1000, 2),
        },
        "verification": "脚本实测：python 09_脚本与可复现环境/eval_run.py；样本为6份模拟单据，非真实客户数据",
    }


def main():
    v1, v2 = run_version("v1"), run_version("v2")
    for tag, data in (("v1", v1), ("v2", v2)):
        with open(os.path.join(EVAL, "eval_results_%s.json" % tag), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # 评测集CSV（含ground truth与预期分级）
    gt_all = json.load(open(os.path.join(P.DATA, "ground_truth.json"), encoding="utf-8"))
    csv_path = os.path.join(EVAL, "eval_cases.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "场景", "关键噪声/异常", "预期分级", "GT单号", "GT金额", "GT明细合计", "验证方式"])
        for doc_id, gt in gt_all.items():
            w.writerow([doc_id, "非标单据解析→回写Mock ERP", gt["note"], gt["expected_status"],
                        gt["doc_no"], gt["total_amount"],
                        round(sum(i["amount"] for i in gt["line_items"]), 2),
                        "python eval_run.py 逐字段比对+分级断言"])
    json.dump(gt_all, open(os.path.join(EVAL, "eval_cases_ground_truth.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # badcase表
    badcases = [
        ["DOC002", "异体字/别名/O与0、l与1混淆/日期斜杠", "供应商别名未归一、单号与金额抽取错误，直接错误回写",
         "别名目录+数字字符归一化+置信度降至0.76-0.80→B级人工复核", "新别名需维护目录；未收录别名会降为C级"],
        ["DOC003", "合计金额与明细合计不一致", "v1无交叉校验，按单字段高置信直接回写错误金额",
         "明细合计交叉校验硬失败→C级整单人工处理，禁止回写", "明细行识别失败时会误报不一致"],
        ["DOC004", "必填字段单号缺失", "v1在部分场景会用空值生成残缺回写",
         "必填字段空值检测→C级，闸门拦截", "需业务确认必填字段清单"],
        ["DOC005", "单据日期晚于模拟今天", "v1不校验时效，未来日期直接入库",
         "日期软告警→B级人工确认，确认后才回写", "跨时区/预开单场景需调整规则"],
        ["DOC006", "同供应商+单号重复提交", "v1重复回写，Mock ERP产生双条应付",
         "doc_key=sha256(供应商|单号)幂等键→DUPLICATE拦截", "单号录入错误可能漏判重复"],
        ["DOC001", "标准单据（对照组）", "无误但缺少安全闸门，无法证明低置信拦截有效",
         "A级自动通过，作为对照组证明分级不是全量拦截", "无"],
    ]
    with open(os.path.join(EVAL, "badcase_table.md"), "w", encoding="utf-8") as f:
        f.write("# 项目5｜Badcase 表（模拟/自测）\n\n")
        f.write("| 用例 | 失败模式 | v1表现 | v2修复 | 残留风险 |\n|---|---|---|---|---|\n")
        for row in badcases:
            f.write("| " + " | ".join(row) + " |\n")
        f.write("\n> 全部用例来自 03_数据与模拟资产 的模拟单据；验证命令 `python eval_run.py`。\n")

    m1, m2 = v1["metrics"], v2["metrics"]
    metrics = {
        "note": "全部指标为模拟/自测数据；验证方式=运行 eval_run.py 逐字段比对6份模拟单据",
        "sample_size": len(gt_all),
        "v1": m1, "v2": m2,
        "delta": {
            "field_accuracy": round(m2["field_accuracy"] - m1["field_accuracy"], 4),
            "status_accuracy": round(m2["status_accuracy"] - m1["status_accuracy"], 4),
            "wrong_writeback_rate": round((m2["wrong_writeback_rate"] or 0) - (m1["wrong_writeback_rate"] or 0), 4),
            "unsafe_writeback_rate": round((m2["unsafe_writeback_rate"] or 0) - (m1["unsafe_writeback_rate"] or 0), 4),
            "review_rate": round(m2["review_rate"] - m1["review_rate"], 4),
        },
    }
    json.dump(metrics, open(os.path.join(DASH, "metrics.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print("v1", json.dumps(m1, ensure_ascii=False))
    print("v2", json.dumps(m2, ensure_ascii=False))
    print("files:", csv_path, "|", os.path.join(EVAL, "badcase_table.md"))


if __name__ == "__main__":
    main()
