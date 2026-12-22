#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闭环演示脚本：解析→分级→闸门→人工确认→回写→审计。所有输出为模拟/自测。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P

BASE = P.BASE
DOCS = os.path.join(P.DATA, "documents")


def main():
    P.init_db(reset=True)
    log = []
    for doc_id in ["DOC001", "DOC002", "DOC003", "DOC004", "DOC005", "DOC006"]:
        with open(os.path.join(DOCS, doc_id + ".txt"), encoding="utf-8") as f:
            raw = f.read()
        rec = P.parse_document(raw, "v2")
        blocked = P.writeback(rec, human_confirmed=False)
        final = blocked
        if blocked["ok"] is False and rec["status"] == "B_REVIEW":
            final = P.writeback(rec, human_confirmed=True)
        entry = {
            "doc_id": doc_id,
            "status": rec["status"],
            "overall_confidence": rec["overall"],
            "low_confidence_fields": [k for k, v in rec["confidence"].items() if v < 0.90],
            "checks": [c["code"] for c in rec["checks"]],
            "writeback_without_confirmation": blocked,
            "writeback_final": final,
        }
        log.append(entry)
        print("[%s] %s | 闸门:%s | 最终:%s" % (
            doc_id, rec["status"], blocked.get("reason", "PASS"),
            final.get("reason", "OK " + final.get("doc_key", ""))))
    state = P.read_state()
    out = {"note": "模拟/自测闭环运行日志，非真实业务数据", "cases": log,
           "summary": {"documents": len(state["documents"]),
                       "writebacks": len(state["writebacks"]),
                       "audit": len(state["audit"])}}
    path = os.path.join(P.DATA, "demo_run_log.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\nSUMMARY", out["summary"])
    print("LOG", path)

    # 硬性断言
    assert log[0]["status"] == "A_AUTO"
    assert log[1]["writeback_without_confirmation"]["reason"] == "HITL_REQUIRED"
    assert all(log[i]["writeback_final"]["ok"] is False for i in (2, 3))
    assert log[5]["writeback_final"]["reason"] == "DUPLICATE"
    print("ASSERTIONS 5/5 PASS")


if __name__ == "__main__":
    main()
