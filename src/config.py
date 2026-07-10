"""全局配置"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DOCUMENTS_FILE = DATA_DIR / "documents.json"
BUNDLED_DOCUMENTS_FILE = DATA_DIR / "bundled_documents.json"
INVERTED_INDEX_FILE = DATA_DIR / "inverted_index.json"
IDF_FILE = DATA_DIR / "idf.json"
DOC_LENGTHS_FILE = DATA_DIR / "doc_lengths.json"
INDEX_META_FILE = DATA_DIR / "index_meta.json"
EVALUATIONS_FILE = DATA_DIR / "evaluations.json"

MIN_DOCUMENTS = 100
DEFAULT_TOP_K = 10
REQUEST_TIMEOUT = 12
INDEX_VERSION = 2

# 检索策略：(显示名, 内部key, 标题权重, 正文权重, 算法)
RETRIEVAL_STRATEGIES = {
    "vsm_balanced": {
        "label": "VSM 均衡 (标题×1 + 正文×1)",
        "title_weight": 1.0,
        "body_weight": 1.0,
        "algorithm": "vsm",
    },
    "vsm_title_first": {
        "label": "VSM 标题优先 (标题×3 + 正文×1)",
        "title_weight": 3.0,
        "body_weight": 1.0,
        "algorithm": "vsm",
    },
    "vsm_body_first": {
        "label": "VSM 正文优先 (标题×1 + 正文×2)",
        "title_weight": 1.0,
        "body_weight": 2.0,
        "algorithm": "vsm",
    },
    "bm25_balanced": {
        "label": "BM25 均衡 (标题×2 + 正文×1)",
        "title_weight": 2.0,
        "body_weight": 1.0,
        "algorithm": "bm25",
    },
    "keyword_match": {
        "label": "关键词匹配 (标题×2 + 正文×1)",
        "title_weight": 2.0,
        "body_weight": 1.0,
        "algorithm": "keyword",
    },
}

STRATEGY_CHOICES = [(v["label"], k) for k, v in RETRIEVAL_STRATEGIES.items()]

PEOPLE_SECTIONS = [
    ("http://scitech.people.com.cn/", "人民网-科技"),
    ("http://env.people.com.cn/", "人民网-环保"),
    ("http://it.people.com.cn/", "人民网-IT"),
    ("http://finance.people.com.cn/", "人民网-财经"),
    ("http://energy.people.com.cn/", "人民网-能源"),
]

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

WEB_HOST = "127.0.0.1"
WEB_PORT = 7860


def is_system_ready() -> bool:
    if not DOCUMENTS_FILE.exists():
        return False
    try:
        import json
        with open(DOCUMENTS_FILE, "r", encoding="utf-8") as f:
            docs = json.load(f)
        if len(docs) < MIN_DOCUMENTS:
            return False
    except (json.JSONDecodeError, OSError):
        return False
    return INVERTED_INDEX_FILE.exists() and IDF_FILE.exists() and INDEX_META_FILE.exists()
