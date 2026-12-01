"""Evaluación por página de las consultas de referencia. Uso: python -m evaluation.run."""

import argparse
import asyncio
import json
import os
import statistics
import time
from pathlib import Path

import django


async def judge(case, output):
    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerAccuracy, Faithfulness

    alias = "tributario-chat"
    async with AsyncOpenAI(
        base_url=os.getenv("GATEWAY_URL", "http://gateway:4000/v1"),
        api_key=os.environ["LITELLM_MASTER_KEY"],
    ) as client:
        llm = llm_factory(alias, client=client, provider="openai")
        args = {"user_input": case["question"], "response": output["answer"]}
        accuracy = await AnswerAccuracy(llm=llm).ascore(**args, reference=case["reference"])
        fidelity = await Faithfulness(llm=llm).ascore(
            **args, retrieved_contexts=[s["text"] for s in output["sources"]]
        )
        return {"answer_accuracy": accuracy.value, "faithfulness": fidelity.value}


def main():
    from sklearn.metrics import recall_score
    from statsmodels.stats.proportion import proportion_confint

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    from tributario import gateway, rag, vectors

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, choices=range(1, 5), default=2)
    parser.add_argument(
        "--con-ia", action="store_true", help="Activa generación y juez, puede generar costes."
    )
    options = parser.parse_args()
    if not options.con_ia and vectors.model_id()[0] != "local":
        parser.error("La evaluación gratuita requiere EMBEDDING_MODE=local.")
    if options.con_ia and not gateway.enabled("CHAT"):
        parser.error("Configure el gateway y habilite CHAT_ENABLED primero.")
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        if (
            not rag.eligible()
            .filter(version__official_url=case["url"], version__label=case["version"])
            .exists()
        ):
            parser.error(
                "Falta indexar la edición verificada del dataset con su URL y etiqueta exactas."
            )
        start = time.perf_counter()
        sources = rag.retrieve(case["question"])
        seconds = time.perf_counter() - start
        ranked = list(dict.fromkeys((s["url"], s["version"], s["page"]) for s in sources))[: options.k]
        target = {(case["url"], case["version"], page) for page in case["pages"]}
        hits = target.intersection(ranked)
        row = {
            "question": case["question"],
            "precision_at_k": len(hits) / options.k,
            "recall_at_k": float(
                recall_score([1] * len(target), [int(p in ranked) for p in target], zero_division=0)
            ),
            "retrieval_seconds": round(seconds, 3),
            "found": bool(hits),
        }
        if options.con_ia:
            output = rag.orient(case["question"], [])
            row["mode"] = output["mode"]
            if output["mode"] == "generado":
                row.update(asyncio.run(judge(case, output)))
        rows.append(row)
    count = sum(r["found"] for r in rows)
    report = {
        "k": options.k,
        "unit": "URL, versión y página",
        "collection": vectors.collection(),
        "cases": rows,
        "mean_precision": statistics.mean(r["precision_at_k"] for r in rows),
        "mean_recall": statistics.mean(r["recall_at_k"] for r in rows),
        "hit_rate_wilson_95": list(proportion_confint(count, len(rows), method="wilson")),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
