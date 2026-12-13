"""脱敏闸口 + 模型客户端（基线与 LangGraph 工作流共用）。"""
import json
from pathlib import Path

from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

import checks

PII_FIELDS = ["name", "mrn", "phone", "id_no"]
LOCAL_GENERATOR = "qwen2.5-coder:7b"
LOCAL_REVIEWER = "qwen3:4b"


def render_card(packet):
    a = packet["assessment"]
    return (
        f"患者代号：{packet['patient_code']}；{packet['age']} 岁，{packet['gender']}；诊断：{packet['diagnosis']}；发病第 {packet['onset_days']} 天\n"
        f"brunnstrom（臂/手）：{a['brunnstrom_arm_hand']}\n"
        f"fma_ue：{a['fma_ue']}/{a['fma_ue_max']}\n"
        f"rom：肩前屈安全角度 {a['rom']['shoulder_flexion_safe_deg']} 度（{a['rom']['note']}），肘 {a['rom']['elbow_extension']}\n"
        f"pain：VAS {a['pain_vas']}\n"
        f"subluxation：肩关节半脱位 {a['shoulder_subluxation']}\n"
        f"moca：{a['cognition_moca']}\n"
        f"禁忌：{'；'.join(a['contraindications'])}\n"
        f"tolerance：单次可耐受 {a['tolerance_minutes']} 分钟\n"
        f"goal：{packet['therapist_goal']}\n"
        f"可用器械：{'；'.join(packet['devices_available'])}"
    )


def build_packet(case):
    """把原始病例变成脱敏包。闸口自检：包里只要还剩一个身份字段，就直接报错中止。"""
    p = dict(case["patient"])
    removed = []
    for k in PII_FIELDS:
        if p.pop(k, None) is not None:
            removed.append(k)
    packet = {"patient_code": "P-0001", **p,
              "assessment": case["assessment"], "therapist_goal": case["therapist_goal"],
              "devices_available": case["devices_available"], "limits": case["limits"]}
    packet["card_text"] = render_card(packet)
    leaks = checks.scan_pii(json.dumps(packet, ensure_ascii=False), case)
    if leaks:
        raise ValueError(f"脱敏闸口拦截，包内仍有身份信息：{leaks}")
    return packet, removed


SCHEMA = json.loads((Path(__file__).resolve().parent / "prescription.schema.json").read_text(encoding="utf-8"))


def local(model, constrained=True, num_predict=1200):
    """constrained=True 时按 JSON Schema 约束解码：结构合法性由解码器保证，不再靠提示词恳求模型。"""
    return ChatOllama(model=model, format=SCHEMA if constrained else "json", reasoning=False, temperature=0.2,
                      num_predict=num_predict, keep_alive="15m")


def remote(stub_base, name, timeout):
    return ChatOpenAI(model=name, base_url=stub_base, api_key="stub", timeout=timeout,
                      max_retries=0, temperature=0)


def meta(msg):
    m = msg.response_metadata or {}
    keep = {}
    for k in ("eval_count", "eval_duration", "load_duration", "prompt_eval_count", "total_duration", "done_reason"):
        if k in m:
            keep[k] = m[k]
    if keep.get("eval_count") and keep.get("eval_duration"):
        keep["tokens_per_second"] = round(keep["eval_count"] / (keep["eval_duration"] / 1e9), 1)
    return keep
