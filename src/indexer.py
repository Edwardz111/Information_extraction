"""倒排索引构建与持久化（标题/正文字段分离）"""
import json
import math
import re
from collections import Counter, defaultdict

import jieba

from .config import (
    DATA_DIR,
    DOC_LENGTHS_FILE,
    DOCUMENTS_FILE,
    IDF_FILE,
    INDEX_META_FILE,
    INDEX_VERSION,
    INVERTED_INDEX_FILE,
)


def tokenize_chinese(text: str) -> list[str]:
    text = re.sub(r"[^\u4e00-\u9fff\w\s]", " ", text)
    tokens = jieba.lcut(text.lower())
    return [t.strip() for t in tokens if len(t.strip()) >= 2]


def _is_legacy_index(inverted_index: dict) -> bool:
    if not inverted_index:
        return True
    sample = next(iter(inverted_index.values()))
    if not sample:
        return True
    inner = next(iter(sample.values()))
    return isinstance(inner, int)


def build_index(documents: list[dict] | None = None, force: bool = False) -> tuple[dict, dict, dict]:
    if (
        not force
        and INVERTED_INDEX_FILE.exists()
        and IDF_FILE.exists()
        and INDEX_META_FILE.exists()
    ):
        with open(INVERTED_INDEX_FILE, "r", encoding="utf-8") as f:
            inverted_index = json.load(f)
        if not _is_legacy_index(inverted_index):
            with open(IDF_FILE, "r", encoding="utf-8") as f:
                idf_map = json.load(f)
            with open(INDEX_META_FILE, "r", encoding="utf-8") as f:
                meta = json.load(f)
            print("已加载现有倒排索引（字段分离版）。")
            return inverted_index, idf_map, meta

    if documents is None:
        with open(DOCUMENTS_FILE, "r", encoding="utf-8") as f:
            documents = json.load(f)

    print(f"正在为 {len(documents)} 篇文档构建字段分离倒排索引...")
    inverted_index: dict[str, dict[str, dict]] = defaultdict(lambda: defaultdict(dict))
    doc_lengths: dict[str, float] = {}
    total_dl = 0.0

    for doc in documents:
        doc_id = str(doc["id"])
        title_tokens = tokenize_chinese(doc["title"])
        body_tokens = tokenize_chinese(doc["content"])
        title_tf = Counter(title_tokens)
        body_tf = Counter(body_tokens)

        all_terms = set(title_tf) | set(body_tf)
        for term in all_terms:
            inverted_index[term][doc_id] = {
                "title": title_tf.get(term, 0),
                "body": body_tf.get(term, 0),
            }

        dl = sum(body_tf.values()) + sum(title_tf.values()) * 2
        doc_lengths[doc_id] = dl
        total_dl += dl

    n_docs = len(documents)
    avg_dl = total_dl / n_docs if n_docs else 1.0

    idf_map: dict[str, float] = {}
    for term, postings in inverted_index.items():
        df = len(postings)
        idf_map[term] = math.log((n_docs + 1) / (df + 1)) + 1

    inverted_index = {k: {dk: dict(dv) for dk, dv in v.items()} for k, v in inverted_index.items()}
    meta = {
        "version": INDEX_VERSION,
        "n_docs": n_docs,
        "avg_doc_length": avg_dl,
        "term_count": len(inverted_index),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(INVERTED_INDEX_FILE, "w", encoding="utf-8") as f:
        json.dump(inverted_index, f, ensure_ascii=False)
    with open(IDF_FILE, "w", encoding="utf-8") as f:
        json.dump(idf_map, f, ensure_ascii=False)
    with open(DOC_LENGTHS_FILE, "w", encoding="utf-8") as f:
        json.dump(doc_lengths, f, ensure_ascii=False)
    with open(INDEX_META_FILE, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"倒排索引构建完成，共 {len(inverted_index)} 个词条。")
    return inverted_index, idf_map, meta


if __name__ == "__main__":
    build_index(force=True)
