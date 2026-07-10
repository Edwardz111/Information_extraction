"""检索结果人工评价与评论管理"""
import json
import uuid
from datetime import datetime

from .config import DATA_DIR, EVALUATIONS_FILE

LABEL_TEXT = {0: "不相关", 1: "部分相关", 2: "高度相关"}


class RetrievalEvaluator:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.evaluations: list[dict] = self._load()
        self._migrate_legacy()

    def _load(self) -> list[dict]:
        if EVALUATIONS_FILE.exists():
            with open(EVALUATIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def _save(self):
        with open(EVALUATIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.evaluations, f, ensure_ascii=False, indent=2)

    def _migrate_legacy(self):
        changed = False
        for e in self.evaluations:
            if "id" not in e:
                e["id"] = str(uuid.uuid4())[:8]
                changed = True
            if "replies" not in e:
                e["replies"] = []
                changed = True
        if changed:
            self._save()

    def record_evaluation(
        self,
        query: str,
        doc_id: int,
        title: str,
        relevance_label: int,
        notes: str = "",
    ) -> dict:
        entry = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "query": query,
            "doc_id": doc_id,
            "title": title,
            "relevance_label": relevance_label,
            "notes": notes,
            "replies": [],
        }
        self.evaluations.append(entry)
        self._save()
        return entry

    def get_by_id(self, eval_id: str) -> dict | None:
        for e in self.evaluations:
            if e["id"] == eval_id:
                return e
        return None

    def delete_evaluation(self, eval_id: str) -> bool:
        before = len(self.evaluations)
        self.evaluations = [e for e in self.evaluations if e["id"] != eval_id]
        if len(self.evaluations) < before:
            self._save()
            return True
        return False

    def add_reply(self, eval_id: str, content: str) -> dict | None:
        content = content.strip()
        if not content:
            return None
        for e in self.evaluations:
            if e["id"] == eval_id:
                reply = {
                    "id": str(uuid.uuid4())[:8],
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "content": content,
                }
                e.setdefault("replies", []).append(reply)
                self._save()
                return reply
        return None

    def delete_reply(self, eval_id: str, reply_id: str) -> bool:
        for e in self.evaluations:
            if e["id"] == eval_id:
                replies = e.get("replies", [])
                new_replies = [r for r in replies if r["id"] != reply_id]
                if len(new_replies) < len(replies):
                    e["replies"] = new_replies
                    self._save()
                    return True
        return False

    def list_evaluations(self) -> list[dict]:
        return list(reversed(self.evaluations))

    def get_overall_stats(self) -> dict:
        if not self.evaluations:
            return {"total_evaluations": 0}

        queries = set(e["query"] for e in self.evaluations)
        total = len(self.evaluations)
        relevant = sum(1 for e in self.evaluations if e["relevance_label"] >= 1)
        highly = sum(1 for e in self.evaluations if e["relevance_label"] == 2)
        avg_rel = sum(e["relevance_label"] for e in self.evaluations) / total

        return {
            "total_evaluations": total,
            "unique_queries": len(queries),
            "overall_precision": round(relevant / total, 4),
            "highly_relevant_ratio": round(highly / total, 4),
            "avg_relevance_score": round(avg_rel, 4),
        }

    def get_history(self, limit: int = 20) -> list[dict]:
        return list(reversed(self.evaluations[-limit:]))

    def format_eval_detail(self, eval_id: str) -> str:
        e = self.get_by_id(eval_id)
        if not e:
            return "未找到该评价。"

        lines = [
            f"评价ID: {e['id']}",
            f"时间: {e['timestamp']}",
            f"查询: {e['query']}",
            f"文档: [{e['doc_id']}] {e['title']}",
            f"相关性: {LABEL_TEXT.get(e['relevance_label'], '?')}",
            f"评论: {e.get('notes') or '（无）'}",
            "",
            "回复列表:",
        ]
        replies = e.get("replies", [])
        if not replies:
            lines.append("  （暂无回复）")
        else:
            for r in replies:
                lines.append(f"  [{r['id']}] {r['timestamp']}: {r['content']}")
        return "\n".join(lines)

    def format_eval_list_html(self) -> str:
        if not self.evaluations:
            return "<p style='color:#64748b;font-size:1.05rem;'>暂无评价记录。</p>"

        parts = ['<div style="width:100%;">']
        for e in reversed(self.evaluations):
            label = LABEL_TEXT.get(e["relevance_label"], "?")
            notes = (e.get("notes") or "（无备注）").replace("<", "&lt;")
            replies = e.get("replies", [])
            reply_html = ""
            if replies:
                reply_items = "".join(
                    f'<li style="margin:4px 0;color:#475569;">'
                    f'<span style="color:#94a3b8;">[{r["id"]}]</span> {r["content"].replace("<", "&lt;")}'
                    f'</li>'
                    for r in replies
                )
                reply_html = f'<ul style="margin:8px 0 0 20px;padding:0;">{reply_items}</ul>'
            else:
                reply_html = '<p style="margin:6px 0 0;color:#94a3b8;font-size:0.95rem;">暂无回复</p>'

            parts.append(f"""
            <div style="border:1px solid #e2e8f0;border-radius:12px;padding:16px 18px;margin-bottom:12px;background:#fff;">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
                    <div>
                        <strong style="color:#1e40af;font-size:1.05rem;">[{e['id']}] {e['title'][:40]}</strong>
                        <div style="color:#64748b;font-size:0.95rem;margin-top:4px;">
                            查询: {e['query']} | 相关度: {label} | {e['timestamp']}
                        </div>
                    </div>
                </div>
                <p style="margin:10px 0 6px;color:#334155;font-size:1.02rem;line-height:1.6;">{notes}</p>
                {reply_html}
            </div>
            """)
        parts.append("</div>")
        return "".join(parts)
