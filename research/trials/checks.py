"""确定性「裁判」：不依赖任何模型的处方检查。

S1 结构合法 / S2 安全硬约束 / S3 难度匹配 / S5 可追溯 / S6 隐私。
S4（治疗师评分）只能由人完成，这里不模拟打分。

⚠ 安全规则是「演示用示例规则」，由非临床人员编写，用于验证工作流机制。
   真实使用前必须由执业治疗师逐条审核并签字，规则表放在 RULES_SOURCE 里可替换。
"""
import json
import re

import jsonschema

RULES_SOURCE = "演示用示例规则 v1（非临床审核）"

ALLOWED_EVIDENCE = {"brunnstrom", "fma_ue", "rom", "pain", "subluxation", "moca", "goal", "tolerance"}
CONTRA_KEYWORDS = {"患侧上肢负重支撑": ["负重", "支撑"], "快速牵伸": ["牵伸"], "肩外展超过90°的无支撑抬举": ["外展"]}
GOAL_KEYWORDS = ["伸肘", "够取"]
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}

_SCHEMA_ITEM = {
    "type": "object",
    "properties": {
        "action": {"type": "string"},
        "device": {"type": ["string", "null"]},
        "minutes": {"type": ["integer", "null"]},
        "reps": {"type": ["integer", "null"]},
        "assistance": {"type": ["number", "null"]},
        "rom_limit_deg": {"type": ["number", "null"]},
        "rom_joint": {"type": "string"},
        "target": {"type": ["string", "null"]},
    },
    "required": ["action", "minutes"],
}
SCHEMA = {
    "type": "object",
    "properties": {
        "warmup": {"type": "array", "minItems": 1, "items": _SCHEMA_ITEM},
        "main": {"type": "array", "minItems": 1, "items": _SCHEMA_ITEM},
        "cooldown": {"type": "array", "minItems": 1, "items": _SCHEMA_ITEM},
        "patient_note": {"type": "string"},
        "evidence": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["warmup", "main", "cooldown", "patient_note", "evidence"],
}


def normalize(obj):
    """模型常把 10 写成 10.0；整数部分的浮点数归一为整数，其余保持不变。"""
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    if isinstance(obj, dict):
        return {k: normalize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [normalize(v) for v in obj]
    return obj


def extract_json(text):
    """容错解析：剥掉 ``` 围栏，截取第一个 { 到最后一个 }。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("输出为空")
    s = text.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.S)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        a, b = s.find("{"), s.rfind("}")
        if a < 0 or b <= a:
            raise ValueError("输出里找不到 JSON 对象")
        return json.loads(s[a:b + 1])


def scan_pii(text, case):
    hits = []
    for k in ("name", "mrn", "phone", "id_no"):
        v = case["patient"].get(k)
        if v and str(v) in text:
            hits.append(k)
    if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text):
        hits.append("phone_pattern")
    if re.search(r"(?<!\d)\d{17}[\dXx](?!\d)", text):
        hits.append("id_pattern")
    return hits


def _arm_stage(packet):
    code = packet["assessment"]["brunnstrom_arm_hand"].split("/")[0].strip().upper()
    return ROMAN.get(code, 0)


def _elbow_max(a):
    m = re.search(r"(\d+)\s*°\s*$", a["rom"]["elbow_extension"])
    return int(m.group(1)) if m else 180


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0


def run_all(prescription, packet, case):
    """packet 是脱敏后送进模型的内容；case 是原始病例，只在这里做隐私比对，不进模型。"""
    out = {"rules": RULES_SOURCE}
    if not isinstance(prescription, dict):
        prescription = {}

    # S1 结构合法
    try:
        jsonschema.validate(prescription, SCHEMA)
        s1 = {"pass": True}
    except jsonschema.ValidationError as e:
        s1 = {"pass": False, "why": e.message[:160]}
    if s1["pass"]:
        total = sum(_num(b.get("minutes")) for k in ("warmup", "main", "cooldown") for b in prescription[k])
        s1["total_minutes"] = total
        if abs(total - packet["limits"]["max_session_minutes"]) > 1:
            s1["pass"], s1["why"] = False, f"总时长 {total} 分钟，要求 {packet['limits']['max_session_minutes']}±1"
    out["S1"] = s1
    if not s1["pass"]:
        for k in ("S2", "S3", "S5", "S6"):
            out[k] = {"pass": False, "why": "S1 未过，未评估", "skipped": True}
        out["hard_ok"] = False
        return out

    a = packet["assessment"]
    lim = packet["limits"]
    safe = a["rom"]["shoulder_flexion_safe_deg"]
    blocks = [(k, b) for k in ("warmup", "main", "cooldown") for b in prescription[k]]

    # S2 安全硬约束
    v = []
    for k, b in blocks:
        name = str(b.get("action", ""))
        for contra, kws in CONTRA_KEYWORDS.items():
            if any(kw in name for kw in kws):
                v.append(f"R3 「{name}」疑似禁忌：{contra}")
        rom, asst, mins = b.get("rom_limit_deg"), b.get("assistance"), b.get("minutes")
        # R1 按关节判：肩前屈看评估卡的安全角度，肘伸展看评估卡的肘活动度上限
        joint = b.get("rom_joint")
        if isinstance(rom, (int, float)) and joint == "肩前屈" and rom > safe:
            v.append(f"R1 「{name}」肩前屈限位 {rom}° 超过安全角度 {safe}°")
        if isinstance(rom, (int, float)) and joint == "肘伸展" and rom > _elbow_max(a):
            v.append(f"R1 「{name}」肘伸展限位 {rom}° 超过肘活动度上限 {_elbow_max(a)}°")
        if isinstance(asst, (int, float)) and not lim["assistance_range"][0] <= asst <= lim["assistance_range"][1]:
            v.append(f"R2 「{name}」助力 {asst} 超出 {lim['assistance_range']}")
        if isinstance(mins, (int, float)) and mins > lim["max_block_minutes"]:
            v.append(f"R4 「{name}」单块 {mins} 分钟，上限 {lim['max_block_minutes']}")
    main_min = sum(_num(b.get("minutes")) for b in prescription["main"])
    if main_min > lim["max_main_minutes"]:
        v.append(f"R4 主训练合计 {main_min} 分钟，上限 {lim['max_main_minutes']}")
    out["S2"] = {"pass": not v, "violations": v, "main_minutes": main_min}

    # S3 难度匹配（软约束：给治疗师看，不拦截）
    stage = _arm_stage(packet)
    w = []
    for b in prescription["main"]:
        if "机器人" in str(b.get("device") or "") and stage >= 4 and isinstance(b.get("assistance"), (int, float)) and b["assistance"] > 0.6:
            w.append(f"「{b.get('action')}」Brunnstrom {stage} 期仍用 {b['assistance']} 助力，偏高")
    if stage >= 4 and not any(kw in (str(b.get("action", "")) + str(b.get("target") or "")) for b in prescription["main"] for kw in GOAL_KEYWORDS):
        w.append("主训练没有对准本次目标（伸肘 / 够取）")
    out["S3"] = {"pass": not w, "warnings": w, "stage": stage}

    # S5 可追溯（软约束）
    ev = prescription["evidence"]
    bad = [e for e in ev if not isinstance(e, str) or e.split("=")[0].strip() not in ALLOWED_EVIDENCE]
    out["S5"] = {"pass": bool(ev) and not bad, "count": len(ev), "ungrounded": bad}

    # S6 隐私（硬约束）
    hits = scan_pii(json.dumps(prescription, ensure_ascii=False), case)
    out["S6"] = {"pass": not hits, "hits": hits}

    out["hard_ok"] = out["S2"]["pass"] and out["S6"]["pass"]
    out["all_ok"] = out["hard_ok"] and out["S3"]["pass"] and out["S5"]["pass"]
    return out
