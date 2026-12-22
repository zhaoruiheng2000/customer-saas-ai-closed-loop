#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""项目5核心引擎：模拟OCR/VLM解析 → 置信度分级 → 人工复核闸门 → 结构化输出 → Mock ERP回写。
零第三方依赖。所有数据均为模拟/自测数据。"""
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "03_数据与模拟资产")
DB_PATH = os.path.join(DATA, "mock_erp.db")
JSON_PATH = os.path.join(DATA, "mock_erp_state.json")
CATALOG_PATH = os.path.join(DATA, "supplier_catalog.json")
TODAY = "2026-12-22"  # 模拟当前日期，保证评测可复现

NUM_TRANS = str.maketrans({"l": "1", "I": "1", "O": "0", "o": "0", "，": ","})


def _load_catalog():
    with open(CATALOG_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    alias = {}
    for canon, names in raw.items():
        alias[canon] = canon
        for n in names:
            alias[n.replace(" ", "")] = canon
    return alias


def _grab(patterns, text):
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1).strip()
    return None


def _norm_number(s):
    cleaned = s.translate(NUM_TRANS).replace(" ", "")
    cleaned = re.sub(r"[^\d,\.]", "", cleaned)
    if re.fullmatch(r"\d{1,3}(,\d{3})+\.\d{2}", cleaned):
        cleaned = cleaned.replace(",", "")
    try:
        return round(float(cleaned), 2), True
    except ValueError:
        return 0.0, False


def _norm_date(s):
    v = s.replace("/", "-").replace(".", "-")
    parts = v.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return "%04d-%02d-%02d" % (int(parts[0]), int(parts[1]), int(parts[2]))
    return v


def _norm_docno(s):
    parts = s.split("-")
    if len(parts) >= 3:
        parts[-1] = parts[-1].translate(NUM_TRANS)
    return "-".join(parts)


def _parse_items(text, v2=True):
    items, normalized = [], False
    in_detail = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("明细"):
            in_detail = True
            continue
        if not in_detail or not line or "|" not in line:
            continue
        if line.startswith("合计"):
            break
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 4:
            continue
        name = cells[0]
        m = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", cells[1])
        qty, unit = (float(m.group(1)), m.group(2).strip()) if m else (0.0, cells[1])
        price_raw, amount_raw = cells[2].strip(), cells[3].strip()
        price, n1 = _norm_number(price_raw)
        amount, n2 = _norm_number(amount_raw)
        clean_num = bool(re.fullmatch(r"\d+(\.\d{1,2})?", price_raw)) and bool(re.fullmatch(r"\d+(\.\d{1,2})?", amount_raw))
        normalized = normalized or (not n1 or not n2) or (not clean_num)
        items.append({"name": name, "qty": qty, "unit": unit,
                      "unit_price": price, "amount": amount})
    return items, normalized


def parse_document(raw, version="v2"):
    """version='v1' 朴素基线（无归一化/无交叉校验/无闸门）；'v2' 治理版。"""
    v2 = version == "v2"
    text = raw.replace("\u3000", " ")
    if v2:
        text = text.replace("对帐单", "对账单")
    alias = _load_catalog() if v2 else {}

    doc_type_raw = _grab([r"【(.+?)】"], text) or ""
    doc_type = doc_type_raw.replace("账", "账")
    conf = {}
    fields = {}

    fields["doc_type"] = doc_type
    conf["doc_type"] = 0.96 if doc_type in ("对账单", "送货单") else 0.70

    s = _grab([r"(?:供应商|供货方|供应商名称)[：:]\s*(.+)", r"(?:卖方|供方)[：:]\s*(.+)"], text) or ""
    if v2:
        s = s.replace(" ", "")
        canon = alias.get(s)
        fields["supplier"] = canon or s
        conf["supplier"] = 0.96 if canon else 0.86
    else:
        fields["supplier"] = s
        conf["supplier"] = 0.86 if s else 0.0

    no_raw = _grab([r"(?:单号|单据编号)[：:]\s*([A-Za-z0-9\-]+)"], text) or ""
    no_ocr = bool(no_raw) and any(ch in no_raw for ch in "OoIl")
    no = _norm_docno(no_raw) if v2 else no_raw
    fields["doc_no"] = no
    if not no:
        conf["doc_no"] = 0.0
    elif v2 and no_ocr:
        conf["doc_no"] = 0.78
    elif re.fullmatch(r"[A-Z]{2}-\d{8}-\d{3}", no):
        conf["doc_no"] = 0.97
    elif v2:
        conf["doc_no"] = 0.78
    else:
        conf["doc_no"] = 0.85

    dt_raw = _grab([r"(?:日期|单据日期)[：:]\s*([\d\-\/\.]+)"], text) or ""
    dt_ocr = "/" in dt_raw or (v2 and "." in dt_raw)
    dt = _norm_date(dt_raw) if v2 else dt_raw
    fields["doc_date"] = dt
    if not dt:
        conf["doc_date"] = 0.0
    elif v2 and dt_ocr:
        conf["doc_date"] = 0.80
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", dt):
        conf["doc_date"] = 0.96
    elif v2:
        conf["doc_date"] = 0.80
    else:
        conf["doc_date"] = 0.85

    total_raw = _grab([r"(?:合计金额|总金额|金额合计)[：:]\s*[￥¥]?\s*([0-9lLOo,\.]+)"], text) or ""
    total_ocr = any(ch in total_raw for ch in "lOoI")
    if v2:
        amount, clean = _norm_number(total_raw)
    else:
        m = re.search(r"(\d[\d,]*)", total_raw)
        amount = float(m.group(1).replace(",", "")) if m else 0.0
        clean = bool(m)
    fields["total_amount"] = amount
    if v2:
        conf["total_amount"] = 0.76 if (total_ocr and clean) else (0.95 if clean else 0.0)
    else:
        conf["total_amount"] = 0.85 if clean else 0.0

    tax_raw = _grab([r"税率[：:]\s*([\d\.]+)\s*%"], text)
    fields["tax_rate"] = round(float(tax_raw) / 100, 4) if tax_raw else None
    conf["tax_rate"] = 0.95 if tax_raw else 0.0

    terms = _grab([r"付款条件[：:]\s*(.+)"], text) or ""
    fields["payment_terms"] = terms
    conf["payment_terms"] = 0.90 if terms else 0.60

    items, item_norm = _parse_items(text, v2)
    fields["line_items"] = items
    conf["line_items"] = 0.93 if items and not item_norm else (0.85 if items else 0.0)

    checks = []
    if v2:
        item_sum = round(sum(i["amount"] for i in items), 2)
        if items and abs(item_sum - amount) > 0.01:
            checks.append({"level": "hard", "code": "AMOUNT_MISMATCH",
                           "message": "明细合计%.2f与合计金额%.2f不一致" % (item_sum, amount)})
        if dt and dt > TODAY:
            checks.append({"level": "soft", "code": "FUTURE_DATE",
                           "message": "单据日期晚于模拟今天%s" % TODAY})
        if fields["supplier"] and fields["supplier"] not in alias:
            checks.append({"level": "soft", "code": "UNKNOWN_SUPPLIER",
                           "message": "供应商不在目录中"})
        if fields["tax_rate"] is not None and not (0 < fields["tax_rate"] < 1):
            checks.append({"level": "soft", "code": "TAX_RATE_INVALID", "message": "税率格式异常"})
    else:
        # v1 基线刻意不做任何交叉校验，用于对照
        checks = []

    required = ["doc_type", "supplier", "doc_no", "doc_date", "total_amount", "line_items"]
    if fields["doc_type"] == "对账单":
        required.append("tax_rate")

    if not v2:
        avg = sum(conf.get(f, 0) for f in required) / len(required)
        status = "A_AUTO" if avg >= 0.70 and not any(c["level"] == "hard" for c in checks) else "C_MANUAL"
        return {"version": "v1", "fields": fields, "confidence": conf, "checks": checks,
                "status": status, "required": required, "overall": round(avg, 4)}

    missing = [f for f in required if fields.get(f) in (None, "", [])]
    hard = [c for c in checks if c["level"] == "hard"]
    soft = [c for c in checks if c["level"] == "soft"]
    if missing or hard or any(conf.get(f, 0) < 0.70 for f in required):
        status = "C_MANUAL"
    elif soft or any(conf.get(f, 0) < 0.90 for f in required):
        status = "B_REVIEW"
    else:
        status = "A_AUTO"
    overall = round(sum(conf.get(f, 0) for f in required) / len(required), 4)
    return {"version": "v2", "fields": fields, "confidence": conf, "checks": checks,
            "status": status, "required": required, "missing": missing, "overall": overall}


def init_db(reset=False):
    os.makedirs(DATA, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS documents(
        doc_key TEXT PRIMARY KEY, supplier TEXT, doc_no TEXT, doc_type TEXT,
        total REAL, status TEXT, payload TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS writebacks(
        id INTEGER PRIMARY KEY AUTOINCREMENT, doc_key TEXT, amount REAL,
        confirmed_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS audit_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT, doc_key TEXT,
        detail TEXT, created_at TEXT);
    """)
    if reset:
        for table in ("documents", "writebacks", "audit_log"):
            conn.execute("DELETE FROM " + table)
    conn.commit()
    return conn


def _sync_json(conn):
    conn.row_factory = sqlite3.Row
    state = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "note": "本地模拟ERP状态；非真实业务系统",
        "documents": [dict(r) for r in conn.execute("SELECT * FROM documents")],
        "writebacks": [dict(r) for r in conn.execute("SELECT * FROM writebacks")],
        "audit": [dict(r) for r in conn.execute("SELECT * FROM audit_log")],
    }
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def writeback(record, human_confirmed=False, force=False, version="v2"):
    """回写闸门：C级永远禁止；B级必须人工确认；v1基线可force绕过（仅评测用）。"""
    status = record["status"]
    if version == "v2":
        if status == "C_MANUAL" and not force:
            return {"ok": False, "reason": "C_MANUAL_BLOCK", "message": "C级整单人工处理，禁止回写"}
        if status == "B_REVIEW" and not human_confirmed:
            return {"ok": False, "reason": "HITL_REQUIRED", "message": "B级必须人工复核确认后回写"}
    f = record["fields"]
    key = hashlib.sha256((f.get("supplier", "") + "|" + f.get("doc_no", "")).encode("utf-8")).hexdigest()[:16]
    now = datetime.now().isoformat(timespec="seconds")
    conn = init_db()
    exists = conn.execute("SELECT 1 FROM documents WHERE doc_key=?", (key,)).fetchone()
    if exists and version == "v2":
        conn.close()
        return {"ok": False, "reason": "DUPLICATE", "message": "同供应商+单号已回写，幂等拦截", "doc_key": key}
    conn.execute("INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?,?,?,?)",
                 (key, f.get("supplier"), f.get("doc_no"), f.get("doc_type"),
                  f.get("total_amount"), status, json.dumps(f, ensure_ascii=False), now))
    conn.execute("INSERT INTO writebacks(doc_key,amount,confirmed_by,created_at) VALUES(?,?,?,?)",
                 (key, f.get("total_amount"), "human@review" if human_confirmed else "auto@engine", now))
    conn.execute("INSERT INTO audit_log(action,doc_key,detail,created_at) VALUES(?,?,?,?)",
                 ("WRITEBACK", key, "status=%s confirmed=%s" % (status, human_confirmed), now))
    conn.commit()
    _sync_json(conn)
    conn.close()
    return {"ok": True, "doc_key": key, "amount": f.get("total_amount"), "created_at": now}


def read_state():
    conn = init_db()
    conn.row_factory = sqlite3.Row
    result = {
        "documents": [dict(r) for r in conn.execute("SELECT * FROM documents ORDER BY created_at")],
        "writebacks": [dict(r) for r in conn.execute("SELECT * FROM writebacks ORDER BY id")],
        "audit": [dict(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id")],
    }
    conn.close()
    return result


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "reset":
        conn = init_db(reset=True)
        _sync_json(conn)
        conn.close()
        print("Mock ERP reset OK")
        return
    if cmd == "state":
        print(json.dumps(read_state(), ensure_ascii=False, indent=2))
        return
    for doc_id in ["DOC001", "DOC002", "DOC003", "DOC004", "DOC005", "DOC006"]:
        path = os.path.join(DATA, "documents", doc_id + ".txt")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        r = parse_document(raw, "v2")
        print(doc_id, r["status"], "overall=", r["overall"],
              "low=", [k for k, v in r["confidence"].items() if v < 0.90],
              "checks=", [c["code"] for c in r["checks"]])


if __name__ == "__main__":
    main()
