"""Compare local BM25 and MiniLM retrieval. Run with .venv/Scripts/python.exe vector_cards.py."""
import argparse
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from cards import STAGES, load_cards, search_cards


MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MIN_EXAMPLE_SIMILARITY = 0.46
CASES = [
    ("STAGE_1", "SAD-SYM-01", "What are common winter SAD symptoms?"),
    ("STAGE_1", "SAD-SYM-01", "Why do I sleep so much and crave bread when the days get shorter?"),
    ("STAGE_2", "SCAF-04", "I know we talked about going outside, but I couldn't do it, and I feel like I let myself down."),
    ("STAGE_2", "SCAF-04", "I never made it out for that walk we discussed. Can we make it easier?"),
    ("STAGE_2", "CBT-T1-04", "Can we weigh the pros and cons of staying home?"),
    ("STAGE_2", "CBT-T1-04", "What do I gain and what do I lose by turning down invitations?"),
    ("STAGE_3", "SAD-RP-01", "What are the early warning signs of a winter relapse?"),
    ("STAGE_3", "SAD-RP-01", "How can I tell if I'm slipping back into last December's pattern?"),
]


class VectorRetriever:
    def __init__(self, documents, *, model=None, dialogue=False):
        self.documents = documents
        cache = Path.home() / ".cache" / "snow" / "fastembed"
        self.model = model if model is not None else TextEmbedding(model_name=MODEL, cache_dir=str(cache))
        if dialogue:
            texts = [doc["embedding_key"] for doc in documents]
        else:
            texts = [" ".join(doc[key] for key in ("title", "keywords", "text")) for doc in documents]
        self.matrix = self.encode(texts)

    def encode(self, texts):
        vectors = np.stack(list(self.model.embed(texts)))
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def examples(self, question, stage, mode):
        scores = self.matrix @ self.encode([question])[0]
        eligible = [
            i for i, doc in enumerate(self.documents)
            if doc["stage"] == stage
            and scores[i] >= MIN_EXAMPLE_SIMILARITY
            and (mode != "commit" or doc["response_strategy"] == "action_commitment")
            and (mode != "pause" or doc["response_strategy"] in ("dynamic_pause", "empathy", "validation"))
            and (mode not in ("pause", "commit") or "?" not in doc["ideal_response"])
        ]
        best = sorted(eligible, key=lambda i: scores[i], reverse=True)[:2]
        return [self.documents[i] for i in best]

    def search(self, question, top_k):
        scores = self.matrix @ self.encode([question])[0]
        order = np.argsort(-scores, kind="stable")[:top_k]
        return [dict(self.documents[i], score=float(scores[i])) for i in order]


def main():
    from snow import ROOT, Retriever

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?")
    parser.add_argument("--stage", choices=STAGES)
    args = parser.parse_args()
    if args.stage and not args.question:
        parser.error("--stage requires a question")
    docs = load_cards(ROOT / "data" / "cards")
    vector = VectorRetriever(docs)
    print("Card matrix:", vector.matrix.shape)
    cases = [(args.stage, None, args.question)] if args.question else CASES
    for name, index in [("BM25", Retriever(docs)), ("MiniLM", vector)]:
        print(name)
        ranks = []
        for stage, target, question in cases:
            hits = search_cards(index, question, stage, 3)
            ids = [doc["id"] for doc in hits]
            print(stage, target, question)
            print("  ", "  ".join(f"{doc['id']} ({doc['score']:.3f})" for doc in hits))
            if target:
                ranks.append(ids.index(target) + 1 if target in ids else 0)
        if ranks:
            print(f"Top 1: {ranks.count(1)}/{len(ranks)}  Top 3: {sum(bool(r) for r in ranks)}/{len(ranks)}")


if __name__ == "__main__":
    main()

