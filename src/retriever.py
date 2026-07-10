"""多策略检索器：VSM / BM25 / 关键词匹配，支持标题与正文分权"""
import json
import math
import re
from dataclasses import dataclass

import jieba

from .config import (
    DEFAULT_TOP_K,
    DOCUMENTS_FILE,
    IDF_FILE,
    INDEX_META_FILE,
    INVERTED_INDEX_FILE,
    RETRIEVAL_STRATEGIES,
)
from .indexer import tokenize_chinese

BM25_K1 = 1.5
BM25_B = 0.75


@dataclass
class SearchResult:
    doc_id: int
    title: str
    relevance: float
    snippet: str
    url: str
    date: str
    matched_terms: list[str]
    strategy: str = ""


class VectorSpaceRetriever:
    """支持多种检索策略与标题/正文加权"""

    def __init__(self):
        self.documents: list[dict] = []
        self.inverted_index: dict = {}
        self.idf_map: dict[str, float] = {}
        self.meta: dict = {}
        self.doc_map: dict[str, dict] = {}
        self._load()

    def _load(self):
        with open(DOCUMENTS_FILE, "r", encoding="utf-8") as f:
            self.documents = json.load(f)
        with open(INVERTED_INDEX_FILE, "r", encoding="utf-8") as f:
            self.inverted_index = json.load(f)
        with open(IDF_FILE, "r", encoding="utf-8") as f:
            self.idf_map = json.load(f)
        with open(INDEX_META_FILE, "r", encoding="utf-8") as f:
            self.meta = json.load(f)
        self.doc_map = {str(d["id"]): d for d in self.documents}

    def _effective_tf(self, posting: dict, title_w: float, body_w: float) -> float:
        if isinstance(posting, int):
            return float(posting)
        return title_w * posting.get("title", 0) + body_w * posting.get("body", 0)

    def _doc_length(self, doc_id: str, title_w: float, body_w: float) -> float:
        sq = 0.0
        for term, postings in self.inverted_index.items():
            if doc_id not in postings:
                continue
            tf = self._effective_tf(postings[doc_id], title_w, body_w)
            if tf > 0:
                w = (1 + math.log(tf)) * self.idf_map.get(term, 1.0)
                sq += w * w
        return math.sqrt(sq) if sq > 0 else 1.0

    def _compute_query_vector(self, query_tokens: list[str]) -> tuple[dict[str, float], float]:
        tf: dict[str, int] = {}
        for token in query_tokens:
            tf[token] = tf.get(token, 0) + 1
        qvec = {}
        for term, count in tf.items():
            if term in self.idf_map:
                qvec[term] = (1 + math.log(count)) * self.idf_map[term]
        qlen = math.sqrt(sum(v * v for v in qvec.values()))
        return qvec, qlen

    def _extract_snippet(self, content: str, matched_terms: list[str], window: int = 100) -> str:
        if not matched_terms:
            return content[:180] + ("..." if len(content) > 180 else "")

        best_pos = len(content)
        for term in matched_terms:
            pos = content.find(term)
            if pos != -1 and pos < best_pos:
                best_pos = pos
        if best_pos == len(content):
            for term in matched_terms:
                for word in jieba.lcut(term):
                    pos = content.find(word)
                    if pos != -1 and pos < best_pos:
                        best_pos = pos

        start = max(0, best_pos - window // 2)
        end = min(len(content), start + window * 2)
        snippet = content[start:end]
        if start > 0:
            snippet = "..." + snippet
        if end < len(content):
            snippet += "..."
        return snippet

    def _score_vsm(
        self, doc_id: str, qvec: dict, qlen: float, title_w: float, body_w: float
    ) -> tuple[float, list[str]]:
        dot = 0.0
        matched = []
        for term, qweight in qvec.items():
            postings = self.inverted_index.get(term, {})
            if doc_id not in postings:
                continue
            tf = self._effective_tf(postings[doc_id], title_w, body_w)
            if tf <= 0:
                continue
            dweight = (1 + math.log(tf)) * self.idf_map[term]
            dot += qweight * dweight
            matched.append(term)

        dlen = self._doc_length(doc_id, title_w, body_w)
        score = dot / (qlen * dlen) if qlen > 0 and dlen > 0 else 0.0
        return score, matched

    def _score_bm25(
        self, doc_id: str, qvec: dict, title_w: float, body_w: float
    ) -> tuple[float, list[str]]:
        avg_dl = self.meta.get("avg_doc_length", 100.0)
        doc = self.doc_map.get(doc_id, {})
        dl = len(tokenize_chinese(doc.get("title", ""))) * title_w + len(
            tokenize_chinese(doc.get("content", ""))
        ) * body_w
        dl = max(dl, 1.0)

        score = 0.0
        matched = []
        for term in qvec:
            postings = self.inverted_index.get(term, {})
            if doc_id not in postings:
                continue
            tf = self._effective_tf(postings[doc_id], title_w, body_w)
            if tf <= 0:
                continue
            idf = self.idf_map[term]
            denom = tf + BM25_K1 * (1 - BM25_B + BM25_B * dl / avg_dl)
            score += idf * (tf * (BM25_K1 + 1)) / denom
            matched.append(term)
        return score, matched

    def _score_keyword(
        self, doc_id: str, qvec: dict, title_w: float, body_w: float
    ) -> tuple[float, list[str]]:
        score = 0.0
        matched = []
        for term in qvec:
            postings = self.inverted_index.get(term, {})
            if doc_id not in postings:
                continue
            posting = postings[doc_id]
            if isinstance(posting, dict):
                tf = title_w * posting.get("title", 0) + body_w * posting.get("body", 0)
            else:
                tf = float(posting)
            if tf > 0:
                score += tf * self.idf_map.get(term, 1.0)
                matched.append(term)
        return score, matched

    def search(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        strategy_key: str = "vsm_balanced",
    ) -> list[SearchResult]:
        query = query.strip()
        if not query:
            return []

        strategy = RETRIEVAL_STRATEGIES.get(strategy_key, RETRIEVAL_STRATEGIES["vsm_balanced"])
        title_w = strategy["title_weight"]
        body_w = strategy["body_weight"]
        algorithm = strategy["algorithm"]

        query_tokens = tokenize_chinese(query)
        if not query_tokens:
            query_tokens = [c for c in query if re.match(r"[\u4e00-\u9fff]", c)]

        qvec, qlen = self._compute_query_vector(query_tokens)
        if not qvec:
            return []

        candidate_docs: set[str] = set()
        for term in qvec:
            if term in self.inverted_index:
                candidate_docs.update(self.inverted_index[term].keys())

        scores: list[tuple[str, float, list[str]]] = []
        for doc_id in candidate_docs:
            if algorithm == "vsm":
                if qlen == 0:
                    continue
                score, matched = self._score_vsm(doc_id, qvec, qlen, title_w, body_w)
            elif algorithm == "bm25":
                score, matched = self._score_bm25(doc_id, qvec, title_w, body_w)
            else:
                score, matched = self._score_keyword(doc_id, qvec, title_w, body_w)

            if score > 0 and matched:
                scores.append((doc_id, score, matched))

        scores.sort(key=lambda x: x[1], reverse=True)

        results: list[SearchResult] = []
        max_score = scores[0][1] if scores else 1.0
        for doc_id, score, matched in scores[:top_k]:
            doc = self.doc_map.get(doc_id)
            if not doc:
                continue
            norm_score = score / max_score if algorithm != "vsm" else score
            results.append(
                SearchResult(
                    doc_id=int(doc_id),
                    title=doc["title"],
                    relevance=round(norm_score if algorithm != "vsm" else score, 4),
                    snippet=self._extract_snippet(doc["content"], matched),
                    url=doc["url"],
                    date=doc.get("date", "未知"),
                    matched_terms=matched,
                    strategy=strategy["label"],
                )
            )
        return results
