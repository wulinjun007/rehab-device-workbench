"""只读：打印某个 thread 的审计事件和最终处方。用法：peek_state.py <thread>"""
import json, sys
sys.argv = ["peek", "--thread", sys.argv[1]]
import graph_trial as g
thread = sys.argv[2]
snap = g.build().get_state({"configurable": {"thread_id": thread, "trial": "peek"}})
st = snap.values
if not st:
    print("没有找到 thread:", thread); sys.exit(1)
for e in st["events"]:
    print(f"- [{e['node']:16}] {e['what'][:260]}" + (f"  ({e.get('seconds')}s)" if "seconds" in e else ""))
print("\nFINAL prescription:")
for k in ("warmup", "main", "cooldown"):
    for b in st["prescription"].get(k, []):
        print(f"  {k:8} {b.get('minutes'):>3}min  助力={b.get('assistance')} 限位={b.get('rom_limit_deg')}  {b.get('action')}  [{b.get('device')}]")
print("  note:", st["prescription"].get("patient_note"))
print("  evidence:", st["prescription"].get("evidence"))
print("\nCHECK:", json.dumps(st["check"], ensure_ascii=False)[:900])
print("\nREVIEW:", json.dumps(st["review"], ensure_ascii=False)[:600])
