import json, time, urllib.request
def post(url, body):
    t = time.time(); req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r: raw = r.read().decode()
        return time.time() - t, raw
    except Exception as e: return time.time() - t, f"ERR {e}"
q = '只输出JSON：{"ok": true, "n": 3} 这种格式，把 n 改成 7。'
for model in ["qwen3:4b", "qwen2.5-coder:7b", "deepseek-r1:1.5b"]:
    # native, json format, think off
    dt, raw = post("http://127.0.0.1:11434/api/chat", {"model": model, "messages": [{"role": "user", "content": q}], "format": "json", "think": False, "stream": False, "options": {"temperature": 0.2, "num_predict": 200}})
    try:
        j = json.loads(raw); msg = j["message"]; print(f"{model:22} native think=False {dt:6.2f}s eval={j.get('eval_count')} tok -> content={msg.get('content')[:70]!r} thinking={str(msg.get('thinking'))[:40]!r}")
    except Exception as e: print(model, "native parse fail", raw[:200])
    # openai compat
    dt, raw = post("http://127.0.0.1:11434/v1/chat/completions", {"model": model, "messages": [{"role": "user", "content": q}], "response_format": {"type": "json_object"}, "temperature": 0.2, "max_tokens": 200})
    try:
        j = json.loads(raw); c = j["choices"][0]["message"]["content"]; print(f"{model:22} openai-compat        {dt:6.2f}s -> {c[:70]!r}")
    except Exception as e: print(model, "openai parse fail", raw[:200])
