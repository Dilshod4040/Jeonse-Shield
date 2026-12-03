"""④ Legal RAG agent: retrieve relevant legal passages and answer follow-up questions.

Retrieval: TF-IDF over character n-grams (works for Korean and English without
downloading a model). Planned upgrade: BGE-M3 embeddings + ChromaDB.
Every answer must cite passage ids like [HLPA-3]; the knowledge base is data/legal/kb.jsonl
(summaries — Gofir verifies each one against law.go.kr / khug.or.kr).
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .. import config
from ..tracing import traced

# Which passages each risk finding needs (used by the workflow, no search required)
FINDING_REFS = {
    "RATIO": ["RISK-RATIO", "RISK-MORTGAGE", "HUG-GUARANTEE"],
    "FLAG_신탁": ["RISK-TRUST"],
    "FLAG_압류": ["RISK-SEIZURE", "HLPA-3-7"],
    "FLAG_가압류": ["RISK-SEIZURE"],
    "FLAG_가처분": ["RISK-SEIZURE"],
    "FLAG_경매개시결정": ["RISK-AUCTION"],
    "RECENT_OWNER_CHANGE": ["RISK-OWNER-CHANGE", "HLPA-3-7"],
}


@lru_cache(maxsize=1)
def load_kb() -> List[Dict]:
    return [json.loads(line) for line in config.LEGAL_KB.read_text(encoding="utf-8").splitlines() if line.strip()]


@lru_cache(maxsize=1)
def _index():
    kb = load_kb()
    docs = [f"{d['title']} {d['keywords']} {d['text']}" for d in kb]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
    return vec, vec.fit_transform(docs)


def get(ids: List[str]) -> List[Dict]:
    by_id = {d["id"]: d for d in load_kb()}
    return [by_id[i] for i in ids if i in by_id]


@traced("④ Legal retrieval", run_type="retriever")
def retrieve(query: str, k: int = 3) -> List[Dict]:
    vec, matrix = _index()
    scores = cosine_similarity(vec.transform([query]), matrix)[0]
    kb = load_kb()
    q = query.lower()
    for i, d in enumerate(kb):  # hybrid: boost passages whose tagged legal terms appear in the question
        hits = sum(1 for kw in d["keywords"].lower().split() if len(kw) >= 2 and kw in q)
        scores[i] += 0.15 * hits
    ranked = sorted(range(len(kb)), key=lambda i: -scores[i])[:k]
    return [dict(kb[i], score=round(float(scores[i]), 3)) for i in ranked if scores[i] > 0]


@traced("④ Legal RAG agent", run_type="retriever")
def refs_for_findings(codes: List[str]) -> List[Dict]:
    ids: List[str] = []
    for c in codes:
        for i in FINDING_REFS.get(c, []):
            if i not in ids:
                ids.append(i)
    return get(ids + ["CHECK-BEFORE", "CHECK-AFTER"])


ANSWER_SYSTEM = """You are the legal assistant of Jeonse Shield. Answer the tenant's question using ONLY
the passages provided, in {language}. Cite passage ids in square brackets, e.g. [HLPA-3].
If the passages do not contain the answer, say so and suggest HUG (1566-9009) or legal aid (132).
Keep Korean legal terms in Korean in brackets. This is decision support, not legal advice."""


@traced("④ Legal Q&A agent")
def answer(question: str, llm=None, language: str = "English", report_summary: str = "") -> Dict:
    passages = retrieve(question, k=4)
    if llm is None:
        return {"answer": "Offline mode (no API key): the most relevant passages are shown below.",
                "passages": passages}
    context = "\n\n".join(f"[{p['id']}] {p['title']} ({p['source']}): {p['text']}" for p in passages)
    prompt = (f"Analysis summary for this tenant:\n{report_summary}\n\nPassages:\n{context}\n\n"
              f"Question: {question}")
    text = llm.text(ANSWER_SYSTEM.format(language=config.LANGUAGES.get(language, language)), prompt, 900)
    return {"answer": text, "passages": passages}
