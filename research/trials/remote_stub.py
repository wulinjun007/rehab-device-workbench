"""OpenAI 兼容「远程协议桩」。

它不是模型。作用是让「远程调用」这条链路可控地出现三种情况：正常、超时、报错，
以便验证工具侧的超时与回退机制。每个请求都会记录：收到什么、等了多久、
请求体里有没有带着患者身份信息（用来验证脱敏闸口）。

模式由模型名决定：
    remote-ok     1.0 秒后返回一份写好的处方
    remote-slow   等待 60 秒（客户端会先超时）
    remote-fail   立即返回 HTTP 500
"""
import json
import re
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CANNED = {
    "warmup": [{"action": "坐位肩胛带放松", "device": "无", "minutes": 5, "assistance": None, "rom_limit_deg": None}],
    "main": [
        {"action": "机器人辅助伸肘够取", "device": "上肢康复机器人", "minutes": 9, "reps": 20,
         "assistance": 0.4, "rom_limit_deg": 90, "target": "伸肘、伸手够取"},
        {"action": "套件抓握放置", "device": "任务导向训练套件", "minutes": 8, "reps": 12,
         "assistance": 0.2, "rom_limit_deg": 100, "target": "伸手够取"},
    ],
    "cooldown": [{"action": "缓慢呼吸配合患侧上肢摆放", "device": "无", "minutes": 4, "assistance": None, "rom_limit_deg": None}],
    "patient_note": "今天练 30 分钟，先热身，再用机器人和套件练伸手够东西，最后放松。",
    "evidence": ["brunnstrom=IV/V", "fma_ue=38/66", "rom=肩前屈安全120度", "goal=伸肘与够取", "tolerance=30分钟"],
}
LOG = []
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # 关掉默认访问日志
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8", "replace") if n else ""
        try:
            body = json.loads(raw or "{}")
        except json.JSONDecodeError:
            body = {}
        model = body.get("model", "")
        t0 = time.time()
        pii = []
        if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", raw):
            pii.append("phone_pattern")
        if re.search(r"(?<!\d)\d{17}[\dXx](?!\d)", raw):
            pii.append("id_pattern")
        for kw in ("测试患者丙", "MRN-0007731"):
            if kw in raw:
                pii.append(kw)

        if model == "remote-fail":
            status, payload = 500, {"error": {"message": "stub: upstream unavailable", "type": "server_error"}}
        else:
            time.sleep(60 if model == "remote-slow" else 1.0)
            status = 200
            payload = {
                "id": "chatcmpl-stub", "object": "chat.completion", "created": int(t0), "model": model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps(CANNED, ensure_ascii=False)},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            }
        data = json.dumps(payload, ensure_ascii=False).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            sent = True
        except (BrokenPipeError, ConnectionResetError):
            sent = False  # 客户端已经超时断开
        with LOCK:
            LOG.append({"ts": datetime.now().isoformat(timespec="milliseconds"), "path": self.path, "model": model,
                        "request_chars": len(raw), "pii_in_request": pii, "served_seconds": round(time.time() - t0, 2),
                        "status": status, "client_still_connected": sent})


def start():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/v1"
