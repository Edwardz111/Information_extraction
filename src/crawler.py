"""人民网爬虫：获取中文文档并本地存储"""
import json
import re
import time
from collections import deque
from datetime import datetime
from typing import Callable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .config import (
    BUNDLED_DOCUMENTS_FILE,
    DATA_DIR,
    DOCUMENTS_FILE,
    MIN_DOCUMENTS,
    PEOPLE_SECTIONS,
    REQUEST_HEADERS,
    REQUEST_TIMEOUT,
)


ProgressCallback = Callable[[float, str], None]


def _http_get(url: str, retries: int = 2) -> requests.Response | None:
    for attempt in range(retries):
        try:
            resp = requests.get(
                url,
                headers=REQUEST_HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp
        except requests.RequestException:
            if attempt == retries - 1:
                return None
            time.sleep(1)
    return None


def _extract_article_links(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    links: list[str] = []
    seen: set[str] = set()
    for a in soup.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith("#"):
            continue
        full = urljoin(base_url, href)
        if not _is_article_url(full):
            continue
        if full not in seen:
            seen.add(full)
            links.append(full)
    return links


def _is_article_url(url: str) -> bool:
    path = urlparse(url).path
    return bool(re.search(r"/n1/\d{4}/\d{4}/c\d+-\d+\.html", path))


def _parse_article(url: str, source: str) -> dict | None:
    resp = _http_get(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "lxml")
    title_el = soup.select_one("h1") or soup.select_one(".title") or soup.select_one("title")
    title = title_el.get_text(strip=True) if title_el else ""
    title = re.sub(r"_人民网.*$", "", title).strip()
    if not title:
        return None

    content_el = soup.select_one(".rm_txt_con") or soup.select_one("#rwb_zw")
    if not content_el:
        return None

    for tag in content_el.select("script, style, .edit"):
        tag.decompose()

    paragraphs = [p.get_text(strip=True) for p in content_el.find_all("p")]
    content = "\n".join(p for p in paragraphs if len(p) >= 10)
    if len(content) < 80:
        content = content_el.get_text(separator="\n", strip=True)
    if len(content) < 80:
        return None

    date = _extract_date(soup, url)
    return {
        "title": title,
        "content": content[:8000],
        "url": url,
        "date": date,
        "source": source,
    }


def _extract_date(soup: BeautifulSoup, url: str) -> str:
    for sel in [".year em", ".box01 .fl", ".channel time", "meta[name='publishdate']"]:
        el = soup.select_one(sel)
        if el:
            text = el.get("content") if el.name == "meta" else el.get_text(strip=True)
            m = re.search(r"(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})", text)
            if m:
                return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    m = re.search(r"/n1/(\d{4})/(\d{4})/", url)
    if m:
        y, md = m.group(1), m.group(2)
        return f"{y}-{md[:2]}-{md[2:]}"
    return datetime.now().strftime("%Y-%m-%d")


def _load_json(path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_documents(documents: list[dict]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DOCUMENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(documents, f, ensure_ascii=False, indent=2)


def load_bundled_documents() -> list[dict]:
    """加载内置备用语料（网络不可用时使用）"""
    if BUNDLED_DOCUMENTS_FILE.exists():
        return _load_json(BUNDLED_DOCUMENTS_FILE)
    if DOCUMENTS_FILE.exists():
        docs = _load_json(DOCUMENTS_FILE)
        if len(docs) >= MIN_DOCUMENTS:
            return docs
    raise FileNotFoundError(
        f"未找到备用语料文件 {BUNDLED_DOCUMENTS_FILE}，且本地文档不足 {MIN_DOCUMENTS} 篇。"
    )


def crawl_from_people(
    min_count: int = MIN_DOCUMENTS,
    progress_callback: ProgressCallback | None = None,
) -> list[dict]:
    """从人民网爬取中文文档"""
    def report(ratio: float, msg: str):
        if progress_callback:
            progress_callback(ratio, msg)

    report(0.0, "正在连接人民网...")
    seen_urls: set[str] = set()
    pending: deque[tuple[str, str]] = deque()
    documents: list[dict] = []

    for section_url, source in PEOPLE_SECTIONS:
        report(0.05, f"获取栏目链接: {source}")
        resp = _http_get(section_url)
        if not resp:
            continue
        for link in _extract_article_links(resp.text, section_url):
            pending.append((link, source))

    if not pending:
        raise RuntimeError("无法从人民网获取文章链接，请检查网络连接。")

    total_target = max(min_count + 10, min(len(pending), min_count + 30))
    report(0.1, f"开始下载文章，目标 {min_count} 篇...")

    while pending and len(documents) < total_target:
        url, source = pending.popleft()
        if url in seen_urls:
            continue
        seen_urls.add(url)

        try:
            doc = _parse_article(url, source)
        except Exception:
            doc = None

        if doc:
            doc["id"] = len(documents)
            documents.append(doc)

        done_ratio = min(len(documents) / min_count, 1.0)
        report(0.1 + done_ratio * 0.75, f"已采集 {len(documents)}/{min_count} 篇...")

        if len(documents) >= min_count:
            break
        time.sleep(0.15)

    if len(documents) < min_count:
        raise RuntimeError(
            f"网络爬取不足 {min_count} 篇，当前仅 {len(documents)} 篇。"
        )

    report(0.9, "保存文档到本地...")
    _save_documents(documents)
    return documents


def crawl_documents(
    min_count: int = MIN_DOCUMENTS,
    force: bool = False,
    progress_callback: ProgressCallback | None = None,
) -> list[dict]:
    """
    获取中文文档并保存到本地。
    优先使用已有本地数据；需要时从人民网爬取；失败则回退到内置语料。
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if DOCUMENTS_FILE.exists() and not force:
        docs = _load_json(DOCUMENTS_FILE)
        if len(docs) >= min_count:
            if progress_callback:
                progress_callback(1.0, f"已加载本地 {len(docs)} 篇文档")
            return docs

    try:
        return crawl_from_people(min_count, progress_callback)
    except Exception as network_error:
        if progress_callback:
            progress_callback(0.85, "网络爬取失败，正在加载内置语料...")
        try:
            docs = load_bundled_documents()
            for i, doc in enumerate(docs):
                doc["id"] = i
            if len(docs) < min_count:
                raise RuntimeError(
                    f"内置语料仅 {len(docs)} 篇，不足 {min_count} 篇。"
                ) from network_error
            _save_documents(docs)
            if progress_callback:
                progress_callback(0.95, f"已使用内置语料（{len(docs)} 篇）")
            return docs
        except Exception as fallback_error:
            raise RuntimeError(
                f"网络爬取失败（{network_error}），且无法加载备用语料（{fallback_error}）。"
            ) from network_error


if __name__ == "__main__":
    crawl_documents(force=True)
