"""Audit stored Phase 5 responses with Ragas 0.4.4."""
import asyncio
import hashlib
import math
import os
from xml.etree import ElementTree as ET
os.environ["RAGAS_DO_NOT_TRACK"] = "true"
import instructor
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness
from score import QwenAsyncClient
from snow import ROOT, DEFAULT_ENV, connection, read_json, save_json


class AuditedFaithfulness(Faithfulness):
    async def _create_verdicts(self, statements, context):
        result = await super()._create_verdicts(statements, context)
        self.verdicts = [s.model_dump() for s in result.statements]
        return result


async def main():
    runs = ROOT / "experiments" / "runs"
    source = runs / "phase5.json"
    dest = runs / "phase5_ragas.json"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    report = read_json(dest) if dest.exists() else dict(source_sha256=digest, results={})
    assert report["source_sha256"] == digest
    url, key, model = connection(DEFAULT_ENV)
    tasks = []
    async with QwenAsyncClient(base_url=url, api_key=key, timeout=180) as client:
        llm = llm_factory(model, provider="openai", client=client, adapter="instructor",
                          mode=instructor.Mode.JSON, max_tokens=6000, temperature=0)
        gate = asyncio.Semaphore(3)
        async def evaluate(name, question, response, evidence):
            async with gate:
                metric = AuditedFaithfulness(llm)
                result = await metric.ascore(user_input=question, response=response, retrieved_contexts=evidence)
                report["results"][name] = dict(score=result.value if math.isfinite(result.value) else None,
                                                verdicts=getattr(metric,"verdicts",[]))
                save_json(dest, report)
                print(name, report["results"][name]["score"],flush=True)
        for row in read_json(source)["rows"]:
            question = row["scenario"]["user_input"]
            contexts = [question]
            for arm in ("zero_shot","few_shot","few_shot_rag"):
                root = ET.fromstring(row["prompts"][arm])
                cards = root.findall("./current_context/*/card")
                assert {n.get("id") for n in cards} == (set(row["knowledge"]) if arm=="few_shot_rag" else set())
                assert len(root.findall("./examples/example")) == (0 if arm=="zero_shot" else len(row["examples"]))
                contexts.extend(n.get("title")+" — "+n.findtext("core_concept") for n in cards)
            for arm, response in row["answers"].items():
                name = row["scenario"]["id"]+"/"+arm
                if name not in report["results"]:
                    tasks.append(evaluate(name, question, response, contexts))
        await asyncio.gather(*tasks)
if __name__ == "__main__":
    asyncio.run(main())

