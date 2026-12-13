#!/usr/bin/env python3
"""取证小工具：读 GitHub 上的源码/文档，返回永久链接和原文行。

    python3 research/ev.py code owner/repo "关键词"              [--n 8]   代码搜索，列文件路径
    python3 research/ev.py grep owner/repo path "正则" [-C 3] [--n 5] [--ref 标签]  取文件并匹配，输出永久链接 + 原文
    python3 research/ev.py head owner/repo path [--n 12] [--ref 标签]

永久链接用 blob 的 sha：contents 接口返回的 html_url 里已经带着。
"""
import argparse
import base64
import json
import re
import subprocess
import sys


def gh(path, *extra):
    r = subprocess.run(["gh", "api", path, *extra], capture_output=True, text=True)
    if r.returncode:
        return None, r.stderr.strip()
    try:
        return json.loads(r.stdout), None
    except json.JSONDecodeError:
        return None, "non-json: " + r.stdout[:200]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["code", "grep", "head"])
    ap.add_argument("repo")
    ap.add_argument("a2")
    ap.add_argument("a3", nargs="?")
    ap.add_argument("-C", type=int, default=0)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--ref", default="")
    args = ap.parse_args()

    if args.cmd == "code":
        res, err = gh("search/code", "-X", "GET", "-f", f"q={args.a2} repo:{args.repo}", "-f", "per_page=30")
        if res is None:
            print("ERR", err[:200]); return
        for it in res.get("items", [])[: args.n]:
            print(f"{it['path']}  {it['html_url']}")
        print(f"total={res.get('total_count')}")

    else:
        path = args.a2
        q = f"repos/{args.repo}/contents/{path}" + (f"?ref={args.ref}" if args.ref else "")
        d, err = gh(q)
        if d is None:
            print("ERR", err[:200]); return
        try:
            text = base64.b64decode(d["content"]).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print("ERR decode", e, "(文件过大?)"); return
        lines = text.splitlines()
        print(f"# {d['html_url']}  ({len(lines)} 行)")
        if args.cmd == "head":
            for i, ln in enumerate(lines[: args.n], 1):
                print(f"{i:>5}  {ln[:200]}")
            return
        rx = re.compile(args.a3, re.I)
        shown, last = 0, -10
        for i, ln in enumerate(lines):
            if rx.search(ln):
                if i - last > args.C * 2 + 1:
                    for j in range(max(0, i - args.C), min(len(lines), i + args.C + 1)):
                        print(f"{j + 1:>5}  {lines[j][:220]}")
                    print("      ...")
                    shown += 1
                    last = i
                if shown >= args.n:
                    break


if __name__ == "__main__":
    sys.exit(main())
