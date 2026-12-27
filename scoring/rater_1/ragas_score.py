"""評分者 1：用 Ragas 0.4.4 評估 RAG 組（few_shot_rag）的檢索與回答。

只讀取已保存的回答，不會重新生成。中斷或部分失敗時，再執行一次會補完缺少的分數。

    python -X utf8 scoring/rater_1/ragas_score.py --limit 2   # 先試兩題
    python -X utf8 scoring/rater_1/ragas_score.py             # 全部
"""
import argparse
import asyncio
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
os.environ["RAGAS_DO_NOT_TRACK"] = "true"

import instructor
from instructor.v2.core.errors import InstructorError
from openai import APIError
from ragas.llms import llm_factory
from ragas.metrics.collections import ContextPrecisionWithoutReference, ContextRelevance

from phase5_ragas import AuditedFaithfulness
from score import QwenAsyncClient
from snow import DEFAULT_ENV, ROOT, connection, read_json, save_json

ARM = "few_shot_rag"
METRICS = {
    "context_relevance": "檢索相關性",
    "context_precision": "檢索排序精確度",
    "faithfulness": "回答忠實度",
}


class AuditedPrecision(ContextPrecisionWithoutReference):
    """保留每張卡是否有用的判定，供逐卡檢查。"""

    def _calculate_average_precision(self, verdicts):
        self.verdicts = list(verdicts)
        return super()._calculate_average_precision(verdicts)


def load_samples(source):
    samples = []
    for row in read_json(source)["rows"]:
        # 從當時的提示取卡片，之後修改 data/cards 也不會影響評分依據。
        prompt = ET.fromstring(row["prompts"][ARM])
        cards = {node.get("id"): f"{node.get('title')} — {node.findtext('core_concept')}"
                 for node in prompt.findall("./current_context/*/card")}
        samples.append({
            "id": row["scenario"]["id"],
            "question": row["scenario"]["user_input"],
            "response": row["answers"][ARM],
            "card_ids": row["knowledge"],  # 維持檢索排名順序
            "contexts": [cards[card_id] for card_id in row["knowledge"]],
            "stage_hit": row["stage"] == row["scenario"]["expected_stage"],
            # pause 與 commit 由規則直接指定卡片，沒有經過向量搜尋。
            "searched": row["mode"] not in ("pause", "commit"),
        })
    return samples


async def measure(metric, llm, sample):
    question, response, contexts = sample["question"], sample["response"], sample["contexts"]
    if metric == "context_relevance":
        result = await ContextRelevance(llm).ascore(user_input=question, retrieved_contexts=contexts)
        detail = {}
    elif metric == "context_precision":
        scorer = AuditedPrecision(llm)
        result = await scorer.ascore(user_input=question, response=response, retrieved_contexts=contexts)
        detail = {"useful_cards": dict(zip(sample["card_ids"], map(bool, scorer.verdicts)))}
    else:
        # 使用者原句也算證據，否則複述對方處境的同理句都會被判為無依據。
        scorer = AuditedFaithfulness(llm)
        result = await scorer.ascore(user_input=question, response=response,
                                     retrieved_contexts=[question, *contexts])
        detail = {"verdicts": getattr(scorer, "verdicts", [])}
    score = float(result.value)
    if not math.isfinite(score):
        raise ValueError("NonFiniteScore")
    return {"score": score, **detail}


async def run(samples, report, output, workers):
    url, key, model = connection(DEFAULT_ENV)
    if report["model"] != model:
        raise ValueError("Judge model changed. Choose a different --output folder.")
    gate = asyncio.Semaphore(workers)
    async with QwenAsyncClient(base_url=url, api_key=key, timeout=180, max_retries=1) as client:
        llm = llm_factory(model, provider="openai", client=client, adapter="instructor",
                          mode=instructor.Mode.JSON, max_tokens=6000, temperature=0)

        async def job(sample, metric):
            name = f"{sample['id']}/{metric}"
            async with gate:
                try:
                    report["results"][name] = await measure(metric, llm, sample)
                    report["errors"].pop(name, None)
                    print(name, round(report["results"][name]["score"], 3), flush=True)
                except (InstructorError, APIError, ValueError) as exc:
                    report["errors"][name] = f"{type(exc).__name__}: {str(exc)[:200]}"
                    print(name, "failed:", type(exc).__name__, flush=True)
                save_json(output / "results.json", report)

        await asyncio.gather(*(job(s, m) for s in samples for m in METRICS
                               if f"{s['id']}/{m}" not in report["results"]))


def write_markdown(samples, report, output):
    results = report["results"]

    def score(sample, metric):
        return results.get(f"{sample['id']}/{metric}", {}).get("score")

    def average(group, metric):
        values = [v for s in group if (v := score(s, metric)) is not None]
        return f"{mean(values):.3f} (n={len(values)})" if values else "—"

    groups = [
        ("全部", samples),
        ("向量搜尋選卡", [s for s in samples if s["searched"]]),
        ("規則指定卡片", [s for s in samples if not s["searched"]]),
        ("階段判斷正確", [s for s in samples if s["stage_hit"]]),
        ("階段判斷錯誤", [s for s in samples if not s["stage_hit"]]),
    ]
    header = "| " + " | ".join(METRICS.values()) + " |"
    lines = [
        "# 評分者 1｜Ragas RAG 評分", "",
        f"評審模型：{report['model']}。對象：{ARM} 組已保存的回答。分數範圍 0–1，越高越好。", "",
        "- **檢索相關性**：取回的卡片整體上和使用者的話有多相關。",
        "- **檢索排序精確度**：對回答有用的卡片是否排在前面。只有一張卡時，結果只會是 0 或 1。",
        "- **回答忠實度**：回答中的陳述有多少能由使用者原句或卡片支持。提問與鼓勵也可能被算成無依據。", "",
        "## 平均分數", "", "| 範圍 | 題數 " + header, "|---|---:" + "|---:" * len(METRICS) + "|",
    ]
    for label, group in groups:
        lines.append(f"| {label} | {len(group)} | " + " | ".join(average(group, m) for m in METRICS) + " |")

    usage = {}
    for sample in samples:
        useful = results.get(f"{sample['id']}/context_precision", {}).get("useful_cards", {})
        for card_id, verdict in useful.items():
            usage.setdefault(card_id, []).append(verdict)
    lines += ["", "## 各卡片的有用次數", "", "| 卡片 | 被取回 | 判定有用 |", "|---|---:|---:|"]
    for card_id, verdicts in sorted(usage.items(), key=lambda item: (-len(item[1]), item[0])):
        lines.append(f"| {card_id} | {len(verdicts)} | {sum(verdicts)} |")

    lines += ["", "## 逐題分數", "", "| 題目 | 階段判斷 | 取回卡片 " + header,
              "|---|---|---" + "|---:" * len(METRICS) + "|"]
    for sample in samples:
        cells = [f"{v:.3f}" if (v := score(sample, m)) is not None else "—" for m in METRICS]
        lines.append(f"| {sample['id']} | {'正確' if sample['stage_hit'] else '錯誤'} | "
                     f"{', '.join(sample['card_ids'])} | " + " | ".join(cells) + " |")
    if report["errors"]:
        lines += ["", "## 未完成", ""] + [f"- {k}：{v.split(':')[0]}" for k, v in sorted(report["errors"].items())]
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=ROOT / "experiments" / "runs" / "phase5.json")
    parser.add_argument("--output", type=Path, default=HERE / "results", help="結果資料夾")
    parser.add_argument("--limit", type=int, help="只評前幾題")
    parser.add_argument("--workers", type=int, default=3, help="同時評分的工作數")
    args = parser.parse_args()
    if args.workers < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--limit and --workers must be at least 1")
    try:
        model = connection(DEFAULT_ENV)[2]
        samples = load_samples(args.source)
        digest = hashlib.sha256(json.dumps(samples, sort_keys=True).encode()).hexdigest()
        saved = args.output / "results.json"
        report = read_json(saved) if saved.exists() else {
            "model": model, "samples_sha256": digest, "results": {}, "errors": {}}
        if report["samples_sha256"] != digest:
            raise ValueError("Answers changed. Choose a different --output folder.")
        asyncio.run(run(samples[:args.limit], report, args.output, args.workers))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    write_markdown(samples, report, args.output)
    print("Report:", args.output / "report.md")
    if report["errors"]:
        parser.exit(1, f"{len(report['errors'])} scores failed. Run again to retry them.\n")


if __name__ == "__main__":
    main()
