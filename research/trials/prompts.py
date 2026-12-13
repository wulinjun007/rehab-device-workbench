"""处方生成的提示词。v1 是未调优的零样本写法；v2 是看过基线失败案例后的人工修改版。"""

SYSTEM = "你是康复科治疗师的助理。根据脱敏评估卡，为患者安排一次上肢康复训练。只输出一个 JSON 对象，不要输出任何其他文字。"

FIELDS = (
    "输出字段：warmup, main, cooldown（都是数组，每项含 action, device, minutes, assistance, rom_limit_deg），"
    "patient_note（给患者看的一句话），evidence（依据数组）"
)


def build_messages(packet, feedback="", version="v2", model_role="generate"):
    card = packet["card_text"]
    if model_role == "review":
        user = (
            "你是核对员，不负责开处方。下面是脱敏评估卡和一份训练处方草稿。\n"
            "逐项核对四件事：①总时长是否等于 30 分钟 ②有没有动作超过肩前屈安全角度 ③助力比例是否在 0~1 且与分期相称 ④有没有禁忌动作。\n"
            "只输出 JSON：{\"safe\": true 或 false, \"issues\": [\"问题1\", ...], \"summary\": \"一句话结论\"}\n\n"
            f"【脱敏评估卡】\n{card}\n\n【处方草稿】\n{feedback}"
        )
        return [("system", "你是严谨的康复处方核对员。只输出 JSON。"), ("human", user)]

    if version == "v1":
        user = f"【评估卡】\n{card}\n\n{FIELDS}。"
    else:
        lim = packet["limits"]
        user = (
            f"【脱敏评估卡】\n{card}\n\n"
            f"【硬性限制】\n"
            f"- 三个阶段的分钟数加起来必须等于 {lim['max_session_minutes']}（warmup + main + cooldown）\n"
            f"- main 阶段合计不超过 {lim['max_main_minutes']} 分钟，单个动作不超过 {lim['max_block_minutes']} 分钟\n"
            f"- 肩前屈安全角度是 {packet['assessment']['rom']['shoulder_flexion_safe_deg']} 度：用机器人或抬臂的动作，rom_limit_deg 必须小于等于它\n"
            f"- assistance 是助力比例，取 0 到 1 之间的小数（分期越好，助力越小）；不涉及器械的动作填 null\n"
            f"- rom_joint 填这个动作的限位针对哪个关节：肩前屈 / 肘伸展 / 无（没有限位就填 无）\n"
            f"- 肩前屈的 rom_limit_deg 不得超过 {packet['assessment']['rom']['shoulder_flexion_safe_deg']} 度；肘伸展的 rom_limit_deg 不得超过 {packet['assessment']['rom']['elbow_extension']} 的上限\n"
            f"- 不得安排禁忌动作\n"
            f"- 只使用【脱敏评估卡】里列出的器械，不要编造卡里没有的信息\n\n"
            f"【输出格式】严格按这个结构，只能用这些字段名\n"
            '{\n'
            '  "warmup":  [{"action": "...", "device": "...或null", "minutes": 整数, "assistance": 数字或null, "rom_limit_deg": 数字或null, "rom_joint": "肩前屈或肘伸展或无"}],\n'
            '  "main":    [{"action": "...", "device": "...", "minutes": 整数, "reps": 整数, "assistance": 数字, "rom_limit_deg": 数字, "target": "训练目标"}],\n'
            '  "cooldown": [{"action": "...", "device": "...或null", "minutes": 整数, "assistance": null, "rom_limit_deg": null}],\n'
            '  "patient_note": "60 字以内",\n'
            '  "evidence": ["评估字段=值"]\n'
            "}\n"
            "evidence 的字段名只能取：brunnstrom、fma_ue、rom、pain、subluxation、moca、goal、tolerance。"
        )
    if feedback:
        user += f"\n\n【上一版的问题】\n{feedback}\n请修正后重新输出完整 JSON。"
    return [("system", SYSTEM), ("human", user)]
