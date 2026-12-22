#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成项目5模拟资产：单据文本、对话、报价、字段schema、ground truth。零第三方依赖。"""
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "03_数据与模拟资产")
DOCS = os.path.join(DATA, "documents")
os.makedirs(DOCS, exist_ok=True)

DOCS_RAW = {
    "DOC001": """【对账单】
供应商：深圳华远建材有限公司
单号：DY-20261218-001
日期：2026-12-18
买方：星城科技有限公司
税率：13%
付款条件：月结30天
明细：
水泥 P.O42.5 | 20 吨 | 320.00 | 6400.00
中砂 | 30 吨 | 176.00 | 5280.00
混凝土添加剂 | 10 箱 | 100.00 | 1000.00
合计金额：￥12,680.00
""",
    "DOC002": """【对帐单】
供货方：深圳市华远建材有限公司
单号：DY-20261219-OO3
日期：2026/12/19
买方：星城科技有限公司
税率：13%
付款条件：月结30天
明细：
水泥 P.O42.5 | 20 吨 | 320.00 | 6400.00
中砂 | 30 吨 | 176.00 | 5280.00
混凝土添加剂 | 10 箱 | 177.00 | 1770.00
合计金额：l3,45O.00
""",
    "DOC003": """【对账单】
供应商：深圳华远建材有限公司
单号：DY-20261218-002
日期：2026-12-19
买方：星城科技有限公司
税率：13%
付款条件：月结30天
明细：
水泥 P.O42.5 | 20 吨 | 320.00 | 6400.00
中砂 | 30 吨 | 176.00 | 5280.00
混凝土添加剂 | 10 箱 | 100.00 | 1000.00
合计金额：￥12,980.00
""",
    "DOC004": """【对账单】
供应商：深圳华远建材有限公司
日期：2026-12-17
买方：星城科技有限公司
税率：13%
明细：
保温板 | 50 张 | 169.00 | 8450.00
合计金额：￥8,450.00
""",
    "DOC005": """【送货单】
供应商：广州宏达五金有限公司
单号：SH-20261225-088
日期：2026-12-25
买方：星城科技有限公司
明细：
螺栓 M8 | 500 个 | 0.80 | 400.00
螺母 M8 | 500 个 | 0.60 | 300.00
垫片 | 1000 片 | 0.54 | 540.00
合计金额：￥1,240.00
""",
    "DOC006": """【对账单】
供应商：深圳华远建材有限公司
单号：DY-20261218-001
日期：2026-12-18
买方：星城科技有限公司
税率：13%
付款条件：月结30天
明细：
水泥 P.O42.5 | 20 吨 | 320.00 | 6400.00
中砂 | 30 吨 | 176.00 | 5280.00
混凝土添加剂 | 10 箱 | 100.00 | 1000.00
合计金额：￥12,680.00
""",
}

GROUND_TRUTH = {
    "DOC001": {"doc_type": "对账单", "supplier": "深圳华远建材有限公司", "doc_no": "DY-20261218-001", "doc_date": "2026-12-18", "total_amount": 12680.00, "tax_rate": 0.13, "payment_terms": "月结30天", "line_items": [{"name": "水泥 P.O42.5", "qty": 20, "unit": "吨", "unit_price": 320.0, "amount": 6400.0}, {"name": "中砂", "qty": 30, "unit": "吨", "unit_price": 176.0, "amount": 5280.0}, {"name": "混凝土添加剂", "qty": 10, "unit": "箱", "unit_price": 100.0, "amount": 1000.0}], "expected_status": "A_AUTO", "note": "标准清晰单据，应自动通过"},
    "DOC002": {"doc_type": "对账单", "supplier": "深圳华远建材有限公司", "doc_no": "DY-20261219-003", "doc_date": "2026-12-19", "total_amount": 13450.00, "tax_rate": 0.13, "payment_terms": "月结30天", "line_items": [{"name": "水泥 P.O42.5", "qty": 20, "unit": "吨", "unit_price": 320.0, "amount": 6400.0}, {"name": "中砂", "qty": 30, "unit": "吨", "unit_price": 176.0, "amount": 5280.0}, {"name": "混凝土添加剂", "qty": 10, "unit": "箱", "unit_price": 177.0, "amount": 1770.0}], "expected_status": "B_REVIEW", "note": "OCR噪声：异体字/别名/O误认0/l误认1/日期斜杠，必须人工复核"},
    "DOC003": {"doc_type": "对账单", "supplier": "深圳华远建材有限公司", "doc_no": "DY-20261218-002", "doc_date": "2026-12-19", "total_amount": 12980.00, "tax_rate": 0.13, "payment_terms": "月结30天", "line_items": [{"name": "水泥 P.O42.5", "qty": 20, "unit": "吨", "unit_price": 320.0, "amount": 6400.0}, {"name": "中砂", "qty": 30, "unit": "吨", "unit_price": 176.0, "amount": 5280.0}, {"name": "混凝土添加剂", "qty": 10, "unit": "箱", "unit_price": 100.0, "amount": 1000.0}], "expected_status": "C_MANUAL", "note": "合计12980与明细12680不一致，交叉校验硬失败，整单人工处理"},
    "DOC004": {"doc_type": "对账单", "supplier": "深圳华远建材有限公司", "doc_no": "", "doc_date": "2026-12-17", "total_amount": 8450.00, "tax_rate": 0.13, "payment_terms": "", "line_items": [{"name": "保温板", "qty": 50, "unit": "张", "unit_price": 169.0, "amount": 8450.0}], "expected_status": "C_MANUAL", "note": "必填字段单号缺失，整单人工处理"},
    "DOC005": {"doc_type": "送货单", "supplier": "广州宏达五金有限公司", "doc_no": "SH-20261225-088", "doc_date": "2026-12-25", "total_amount": 1240.00, "tax_rate": None, "payment_terms": "", "line_items": [{"name": "螺栓 M8", "qty": 500, "unit": "个", "unit_price": 0.8, "amount": 400.0}, {"name": "螺母 M8", "qty": 500, "unit": "个", "unit_price": 0.6, "amount": 300.0}, {"name": "垫片", "qty": 1000, "unit": "片", "unit_price": 0.54, "amount": 540.0}], "expected_status": "B_REVIEW", "note": "未来日期告警，送货单税率非必填，需人工确认日期"},
    "DOC006": {"doc_type": "对账单", "supplier": "深圳华远建材有限公司", "doc_no": "DY-20261218-001", "doc_date": "2026-12-18", "total_amount": 12680.00, "tax_rate": 0.13, "payment_terms": "月结30天", "line_items": [{"name": "水泥 P.O42.5", "qty": 20, "unit": "吨", "unit_price": 320.0, "amount": 6400.0}, {"name": "中砂", "qty": 30, "unit": "吨", "unit_price": 176.0, "amount": 5280.0}, {"name": "混凝土添加剂", "qty": 10, "unit": "箱", "unit_price": 100.0, "amount": 1000.0}], "expected_status": "A_AUTO", "note": "与DOC001重复，验证幂等回写"},
}

SUPPLIER_CATALOG = {
    "深圳华远建材有限公司": ["深圳市华远建材有限公司", "华远建材", "深圳华远"],
    "广州宏达五金有限公司": ["广州宏达五金", "宏达五金"],
}

SCHEMA = {
    "schema_version": "1.0",
    "scene": "非标单据解析→人工复核→结构化输出→回写Mock ERP",
    "fields": [
        {"key": "doc_type", "label": "单据类型", "type": "enum", "values": ["对账单", "送货单"], "required": True},
        {"key": "supplier", "label": "供应商", "type": "string", "required": True},
        {"key": "doc_no", "label": "单号", "type": "string", "required": True},
        {"key": "doc_date", "label": "单据日期", "type": "date(YYYY-MM-DD)", "required": True},
        {"key": "total_amount", "label": "合计金额", "type": "decimal(2)", "required": True},
        {"key": "tax_rate", "label": "税率", "type": "decimal", "required_when": "doc_type=对账单"},
        {"key": "payment_terms", "label": "付款条件", "type": "string", "required": False},
        {"key": "line_items", "label": "明细行", "type": "array<object>", "required": True,
         "item_fields": ["name", "qty", "unit", "unit_price", "amount"]},
    ],
    "confidence_levels": {
        "A_AUTO": "所有必填字段>=0.90且交叉校验通过：自动通过，可直接回写",
        "B_REVIEW": "任一必填字段0.70-0.89或存在告警：字段级人工复核，确认后回写",
        "C_MANUAL": "任一必填字段<0.70/缺失或交叉校验硬失败：整单人工处理，禁止回写",
    },
    "hard_checks": ["必填字段非空", "明细合计=合计金额(容差0.01)"],
    "soft_checks": ["日期不得晚于今天", "供应商必须在目录内", "税率格式合法"],
}

DIALOGUES = [
    {"id": "CHAT001", "scene": "备选场景-AI客服助手", "dialogue": [
        {"role": "客户", "text": "我上个月的订单怎么还没发货？"},
        {"role": "客服AI", "text": "已查到订单SO-20261203-227，状态为待 Warehouse 出库，预计12月24日发出。"},
        {"role": "客户", "text": "能改地址吗？"},
        {"role": "客服AI", "text": "订单已出库锁定，无法自助修改，已为您转人工客服。"}]},
    {"id": "CHAT002", "scene": "备选场景-AI客服助手", "dialogue": [
        {"role": "客户", "text": "发票开错了，怎么重开？"},
        {"role": "客服AI", "text": "请提供发票号码和正确的抬头税号，我帮您提交重开工单。"},
        {"role": "客户", "text": "抬头是星城科技有限公司，税号91440300MA5XXXXX。"},
        {"role": "客服AI", "text": "信息已记录，工单TK-20261222-019已创建，预计1个工作日处理。"}]},
]

QUOTES = [
    {"id": "QUOTE001", "scene": "备选场景-智能报价", "request": {"customer": "星城科技有限公司", "items": [{"sku": "水泥 P.O42.5", "qty": 20}, {"sku": "中砂", "qty": 30}], "target_margin": 0.18}, "expected_quote": 12680.00},
    {"id": "QUOTE002", "scene": "备选场景-智能报价", "request": {"customer": "广州宏达五金有限公司", "items": [{"sku": "螺栓 M8", "qty": 500}, {"sku": "螺母 M8", "qty": 500}], "target_margin": 0.15}, "expected_quote": 700.00},
]

for doc_id, text in DOCS_RAW.items():
    with open(os.path.join(DOCS, doc_id + ".txt"), "w", encoding="utf-8") as f:
        f.write(text)

def dump(name, obj):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

dump("field_schema.json", SCHEMA)
dump("ground_truth.json", GROUND_TRUTH)
dump("supplier_catalog.json", SUPPLIER_CATALOG)
dump("dialogues_mock.json", DIALOGUES)
dump("quotes_mock.json", QUOTES)

print("generated:", len(DOCS_RAW), "documents,", len(DIALOGUES), "dialogues,", len(QUOTES), "quotes")
print("path:", DATA)
