#!/usr/bin/env python3
"""Collect GitHub evidence for the rehab-device AI workbench survey.

Uses the already-authenticated `gh` CLI, so every number written to raw/ can be
re-fetched by anyone with the same access. Nothing here is typed by hand.

    python3 research/fetch_github.py meta      # repo metadata + latest release + README
    python3 research/fetch_github.py search    # keyword searches (for the rehab-domain scan)
"""
import base64
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw" / "github"
RAW.mkdir(parents=True, exist_ok=True)

REPOS = """
langchain-ai/langgraph
microsoft/autogen
crewAIInc/crewAI
openai/openai-agents-python
FoundationAgents/MetaGPT
run-llama/llama_index
Significant-Gravitas/AutoGPT
letta-ai/letta
google/adk-python
pydantic/pydantic-ai
huggingface/smolagents
langgenius/dify
coze-dev/coze-studio
FlowiseAI/Flowise
langflow-ai/langflow
n8n-io/n8n
activepieces/activepieces
windmill-labs/windmill
labring/FastGPT
infiniflow/ragflow
temporalio/temporal
dbos-inc/dbos-transact-py
restatedev/restate
PrefectHQ/prefect
dagster-io/dagster
apache/airflow
statelyai/xstate
open-webui/open-webui
lobe-chat/lobe-chat
Mintplex-Labs/anything-llm
janhq/jan
danny-avila/LibreChat
continuedev/continue
cline/cline
All-Hands-AI/OpenHands
BerriAI/litellm
ollama/ollama
ggml-org/llama.cpp
mlx-explore/mlx-lm
vllm-project/vllm
langfuse/langfuse
Arize-ai/phoenix
promptfoo/promptfoo
mlflow/mlflow
confident-ai/deepeval
modelcontextprotocol/python-sdk
modelcontextprotocol/servers
humanlayer/humanlayer
google-ai-edge/mediapipe
stanfordnmbl/opencap-app
opensim-org/opensim-core
facebookresearch/myosuite
google-deepmind/mujoco
meta-pytorch? 
""".split()

# design systems / component kits (for the "top 50 design references" list)
DESIGN = """
shadcn-ui/ui
radix-ui/primitives
radix-ui/themes
mui/material-ui
ant-design/ant-design
microsoft/fluentui
carbon-design-system/carbon
Shopify/polaris
primer/css
primer/primitives
primer/react
atlassian-labs/atlaskit-mk-2
tailwindlabs/tailwindcss
tailwindlabs/headlessui
adobe/react-spectrum
microsoft/fast
material-components/material-components-web
mantine/mantinedev
chakra-ui/chakra-ui
tremorlabs/tremor
vuetifyjs/vuetify
quasarframework/quasar
daisyui/daisyui
Saas-U/Ionic-Framework
framework7io/framework7
konstaui/konsta
vercel/geist-font
vercel/next.js
youzan/vant
arco-design/arco-design
DouyinFE/semi-design
Tencent/tdesign-vue-next
empty? 
""".split()


def gh(path, *extra):
    r = subprocess.run(["gh", "api", path, *extra], capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stderr.strip()
    return json.loads(r.stdout), None


def fetch(repo):
    safe = repo.replace("/", "__")
    meta, err = gh(f"repos/{repo}")
    if meta is None:
        return {"query": repo, "error": err}
    keys = ["full_name", "html_url", "description", "stargazers_count", "forks_count",
            "open_issues_count", "language", "archived", "created_at", "pushed_at",
            "default_branch", "homepage"]
    item = {k: meta.get(k) for k in keys}
    item["license"] = (meta.get("license") or {}).get("spdx_id")
    item["topics"] = meta.get("topics", [])[:12]
    item["query"] = repo
    rel, _ = gh(f"repos/{item['full_name']}/releases/latest")
    item["latest_release"] = (
        {"tag": rel.get("tag_name"), "published_at": rel.get("published_at")} if rel else None)
    rd, _ = gh(f"repos/{item['full_name']}/readme")
    if rd:
        item["readme"] = {"path": rd.get("path"), "html_url": rd.get("html_url"),
                          "blob_sha": rd.get("sha")}
        try:
            (RAW / f"{safe}__README.md").write_bytes(base64.b64decode(rd.get("content")))
        except Exception as e:  # noqa: BLE001
            item["readme_error"] = str(e)
    (RAW / f"{safe}.json").write_text(json.dumps(item, ensure_ascii=False, indent=2))
    return item


def meta():
    out = []
    for group, name in ((REPOS, "workbench"), (DESIGN, "design")):
        for repo in [r for r in group if r and "?" not in r]:
            it = fetch(repo)
            it["group"] = name
            out.append(it)
            print(f"{name:9} {it.get('full_name') or it.get('query'):42} "
                  f"★{it.get('stargazers_count', '-'):>7} {it.get('license') or '-':22} "
                  f"{(it.get('pushed_at') or '')[:10]} {(it.get('latest_release') or {}).get('tag') or '-'}"
                  + (f"  !! {it['error'][:60]}" if it.get("error") else ""), flush=True)
    (RAW / "_meta.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))


QUERIES = [
    "rehabilitation robot", "stroke rehabilitation", "rehabilitation exercise",
    "rehabilitation in:name,description,readme", "exoskeleton control",
    "physical therapy", "exergame rehabilitation", "rehabilitation LLM",
    "Fugl-Meyer", "upper limb rehabilitation", "gait analysis", "range of motion exercise",
    "康复", " Rehabilitation in:name",
]


def search():
    (RAW / "search").mkdir(exist_ok=True)
    for i, q in enumerate(QUERIES):
        res, err = gh("search/repositories", "-X", "GET", "-f", f"q={q}",
                      "-f", "sort=stars", "-f", "order=desc", "-f", "per_page=30")
        if res is None:
            print("ERR", q, err[:100])
            continue
        items = [{"full_name": it["full_name"], "stars": it["stargazers_count"],
                  "desc": it.get("description"), "pushed_at": it["pushed_at"],
                  "license": (it.get("license") or {}).get("spdx_id"),
                  "archived": it["archived"], "topics": it.get("topics", [])[:6]}
                 for it in res.get("items", [])]
        (RAW / "search" / f"{i:02d}.json").write_text(
            json.dumps({"q": q, "total": res.get("total_count"), "items": items},
                       ensure_ascii=False, indent=2))
        print(f"[{i:02d}] {q}  total={res.get('total_count')}")
        for it in items[:12]:
            print(f"      {it['stars']:>6}  {it['full_name']:45} {(it['desc'] or '')[:70]}")
        time.sleep(2.5)


if __name__ == "__main__":
    {"meta": meta, "search": search}[sys.argv[1]]()
