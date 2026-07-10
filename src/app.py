"""Gradio 用户界面"""
import json

import gradio as gr

from .config import (
    DATA_DIR,
    DOCUMENTS_FILE,
    MIN_DOCUMENTS,
    RETRIEVAL_STRATEGIES,
    STRATEGY_CHOICES,
    WEB_HOST,
    WEB_PORT,
    is_system_ready,
)
from .crawler import crawl_documents
from .evaluator import RetrievalEvaluator
from .indexer import build_index
from .net_utils import find_available_port
from .retriever import VectorSpaceRetriever

_retriever: VectorSpaceRetriever | None = None
_evaluator = RetrievalEvaluator()

STRATEGY_LABEL_TO_KEY = {label: key for label, key in STRATEGY_CHOICES}

LAYOUT_CSS = """
.gradio-container {
    max-width: 100% !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    background: linear-gradient(180deg, #eef3ff 0%, #f5f8fc 40%, #ffffff 100%) !important;
    min-height: 100vh;
}

.app-shell {
    align-items: stretch !important;
    min-height: calc(100vh - 1rem);
    gap: 0 !important;
    width: 100% !important;
}

.sidebar-col {
    min-width: 200px !important;
    max-width: 220px !important;
    padding: 1.75rem 1rem !important;
    background: rgba(255, 255, 255, 0.78) !important;
    border-right: 1px solid #e5eaf3 !important;
    flex-shrink: 0 !important;
}

.sidebar-col .nav-btn { margin-bottom: 0.5rem !important; }

.sidebar-col .nav-btn button {
    width: 100% !important;
    justify-content: flex-start !important;
    padding: 0.85rem 1.1rem !important;
    font-size: 1.05rem !important;
    font-weight: 500 !important;
    border-radius: 10px !important;
    border: 1px solid transparent !important;
    background: transparent !important;
    color: #475569 !important;
    transition: all 0.2s ease !important;
}

.sidebar-col .nav-btn button:hover {
    background: #e8f0fe !important;
    color: #1d4ed8 !important;
    border-color: #bfdbfe !important;
}

.sidebar-col .nav-active button {
    background: #2563eb !important;
    color: #fff !important;
    border-color: #2563eb !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.28) !important;
}

.sidebar-col .nav-active button:hover {
    background: #1d4ed8 !important;
    color: #fff !important;
}

.main-area {
    flex: 1 !important;
    min-width: 0 !important;
    width: 100% !important;
    padding: 1.75rem 2.5rem 2.5rem !important;
    align-items: stretch !important;
}

.panel-wrap {
    width: 100% !important;
    max-width: 100% !important;
}

.hero-title { text-align: center !important; margin-bottom: 0.25rem !important; }
.hero-title h1 { font-size: 2.2rem !important; font-weight: 700 !important; color: #0f172a !important; margin: 0 !important; }
.hero-subtitle { text-align: center !important; margin-bottom: 1.5rem !important; }
.hero-subtitle p { font-size: 1.1rem !important; color: #64748b !important; margin: 0 !important; }

.panel-wrap label { font-size: 1.05rem !important; font-weight: 600 !important; color: #334155 !important; }

.search-box textarea, .search-box input {
    font-size: 1.2rem !important;
    line-height: 1.65 !important;
    min-height: 140px !important;
    padding: 1.3rem 1.4rem !important;
    border-radius: 18px !important;
    border: 1px solid #dbeafe !important;
    box-shadow: 0 8px 32px rgba(37, 99, 235, 0.08) !important;
}

.eval-box textarea, .eval-box input {
    font-size: 1.08rem !important;
    line-height: 1.6 !important;
    padding: 1rem 1.15rem !important;
    border-radius: 14px !important;
}

.eval-card {
    margin-top: 2rem !important;
    padding: 1.75rem !important;
    border-radius: 18px !important;
    background: rgba(255,255,255,0.9) !important;
    border: 1px solid #e8edf5 !important;
    width: 100% !important;
}

.search-action button, .mgmt-action button {
    font-size: 1.05rem !important;
    padding: 0.65rem 1.5rem !important;
    border-radius: 12px !important;
}

.section-label h3 { font-size: 1.2rem !important; font-weight: 600 !important; color: #334155 !important; }

.panel-title h2 { font-size: 1.9rem !important; font-weight: 700 !important; color: #0f172a !important; text-align: center !important; margin-bottom: 1.25rem !important; }

.strategy-row { width: 100% !important; gap: 1rem !important; }

.comment-list-wrap { width: 100% !important; max-height: 520px; overflow-y: auto; padding-right: 4px; }

.mgmt-detail textarea, .stats-box textarea, .admin-box textarea {
    font-size: 1.05rem !important;
    line-height: 1.65 !important;
    border-radius: 14px !important;
}
"""


def get_retriever() -> VectorSpaceRetriever:
    global _retriever
    if not is_system_ready():
        raise FileNotFoundError("索引尚未构建，请先在「系统管理」中初始化系统。")
    if _retriever is None:
        _retriever = VectorSpaceRetriever()
    return _retriever


def initialize_system(force_crawl: bool = False, progress=gr.Progress()):
    def on_crawl_progress(ratio: float, msg: str):
        progress(0.05 + ratio * 0.7, desc=msg)

    try:
        progress(0.02, desc="开始初始化...")
        yield "正在初始化，请稍候..."
        docs = crawl_documents(min_count=MIN_DOCUMENTS, force=force_crawl, progress_callback=on_crawl_progress)
        progress(0.82, desc="构建倒排索引...")
        yield f"正在构建倒排索引（{len(docs)} 篇文档）..."
        build_index(docs, force=True)
        global _retriever
        _retriever = VectorSpaceRetriever()
        progress(1.0, desc="完成")
        yield f"系统就绪：共 {len(docs)} 篇文档，已构建字段分离索引，支持多策略检索。"
    except Exception as e:
        progress(1.0, desc="失败")
        yield f"初始化失败：{e}"


def format_results_html(results, strategy_label: str) -> str:
    if not results:
        return "<p style='color:#888;font-size:1.05rem;'>未找到相关文档，请尝试其他关键词或切换检索策略。</p>"

    parts = [
        f'<p style="color:#64748b;margin-bottom:12px;font-size:1rem;">当前策略: <strong>{strategy_label}</strong></p>',
        '<div class="result-card" style="width:100%;">',
    ]
    for i, r in enumerate(results, 1):
        terms = "、".join(r.matched_terms[:5]) if r.matched_terms else "—"
        parts.append(f"""
        <div style="border:1px solid #e2e8f0;border-radius:14px;padding:18px 22px;margin-bottom:14px;background:#fff;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;">
                <h3 style="margin:0;color:#1e40af;font-size:1.15rem;flex:1;">#{i} {r.title}</h3>
                <span style="background:#eff6ff;color:#1d4ed8;padding:6px 14px;border-radius:20px;font-weight:600;">相关度: {r.relevance}</span>
            </div>
            <p style="color:#475569;margin:12px 0;line-height:1.75;font-size:1.05rem;">{r.snippet}</p>
            <div style="font-size:1rem;color:#64748b;">
                日期: {r.date} | 链接: <a href="{r.url}" target="_blank" style="color:#2563eb;">{r.url[:70]}...</a> | 匹配词: {terms}
            </div>
        </div>
        """)
    parts.append("</div>")
    return "".join(parts)


def search_query(query: str, top_k: int, strategy_label: str):
    if not query.strip():
        return "<p style='font-size:1.05rem;'>请输入查询内容</p>", gr.update(choices=[])

    if not is_system_ready():
        return (
            "<p style='color:#c62828;font-weight:bold;font-size:1.05rem;'>"
            "系统尚未初始化。请切换到「系统管理」点击「初始化系统」（需重建字段分离索引）。"
            "</p>",
            gr.update(choices=[]),
        )

    strategy_key = STRATEGY_LABEL_TO_KEY.get(strategy_label, "vsm_balanced")
    try:
        retriever = get_retriever()
    except FileNotFoundError as e:
        return f"<p style='color:#c62828;font-size:1.05rem;'>{e}</p>", gr.update(choices=[])

    results = retriever.search(query, top_k=int(top_k), strategy_key=strategy_key)
    choices = [f"[{r.doc_id}] {r.title} (相关度:{r.relevance})" for r in results]
    html = format_results_html(results, RETRIEVAL_STRATEGIES[strategy_key]["label"])
    return html, gr.update(choices=choices, value=choices[0] if choices else None)


def submit_evaluation(query: str, selected_doc: str, label: str, notes: str):
    if not query.strip() or not selected_doc:
        return "请先执行检索并选择要评价的文档。", _evaluator.format_eval_list_html(), _eval_choices()

    try:
        doc_id = int(selected_doc.split("[")[1].split("]")[0])
        title = selected_doc.split("] ", 1)[1].rsplit(" (相关度:", 1)[0]
    except (IndexError, ValueError):
        return "文档选择格式错误，请重新检索。", _evaluator.format_eval_list_html(), _eval_choices()

    label_map = {"不相关 (0)": 0, "部分相关 (1)": 1, "高度相关 (2)": 2}
    _evaluator.record_evaluation(query, doc_id, title, label_map.get(label, 1), notes)
    stats = _evaluator.get_overall_stats()
    msg = (
        f"评价已保存。\n累计评价: {stats['total_evaluations']} 条 | "
        f"Precision: {stats.get('overall_precision', 0):.2%}"
    )
    return msg, _evaluator.format_eval_list_html(), _eval_choices()


def _eval_choices():
    choices = [f"[{e['id']}] {e['title'][:35]}" for e in _evaluator.list_evaluations()]
    return gr.update(choices=choices, value=choices[0] if choices else None)


def _reply_choices(eval_label: str):
    e = _evaluator.get_by_id(eval_label.split("[")[1].split("]")[0]) if eval_label and "[" in eval_label else None
    if not e or not e.get("replies"):
        return gr.update(choices=[], value=None)
    choices = [f"[{r['id']}] {r['content'][:30]}" for r in e["replies"]]
    return gr.update(choices=choices, value=choices[0] if choices else None)


def refresh_eval_mgmt():
    return (
        _evaluator.format_eval_list_html(),
        _eval_choices(),
        show_eval_stats(),
    )


def show_eval_stats():
    stats = _evaluator.get_overall_stats()
    if stats.get("total_evaluations", 0) == 0:
        return "暂无评价数据。"
    return (
        f"总评价数: {stats['total_evaluations']} | 查询数: {stats['unique_queries']}\n"
        f"整体 Precision: {stats['overall_precision']:.2%} | "
        f"高度相关: {stats['highly_relevant_ratio']:.2%} | "
        f"平均得分: {stats['avg_relevance_score']:.2f}/2.0"
    )


def load_eval_detail(eval_label: str):
    if not eval_label:
        return "请选择一条评价。", gr.update(choices=[], value=None)
    eval_id = eval_label.split("[")[1].split("]")[0]
    detail = _evaluator.format_eval_detail(eval_id)
    reply_choices = _reply_choices(eval_label)
    return detail, reply_choices


def reply_to_eval(eval_label: str, reply_text: str):
    if not eval_label:
        return "请先选择评价。", _evaluator.format_eval_list_html(), "", gr.update()
    eval_id = eval_label.split("[")[1].split("]")[0]
    if not reply_text.strip():
        return "请输入回复内容。", _evaluator.format_eval_list_html(), _evaluator.format_eval_detail(eval_id), _reply_choices(eval_label)
    _evaluator.add_reply(eval_id, reply_text)
    return (
        "回复已添加。",
        _evaluator.format_eval_list_html(),
        _evaluator.format_eval_detail(eval_id),
        _reply_choices(eval_label),
    )


def delete_eval(eval_label: str):
    if not eval_label:
        return "请先选择评价。", _evaluator.format_eval_list_html(), "", _eval_choices(), gr.update()
    eval_id = eval_label.split("[")[1].split("]")[0]
    ok = _evaluator.delete_evaluation(eval_id)
    msg = "评价已删除。" if ok else "删除失败。"
    return msg, _evaluator.format_eval_list_html(), "", _eval_choices(), gr.update(choices=[], value=None)


def delete_reply(eval_label: str, reply_label: str):
    if not eval_label or not reply_label:
        return "请选择评价和回复。", _evaluator.format_eval_list_html(), "", gr.update()
    eval_id = eval_label.split("[")[1].split("]")[0]
    reply_id = reply_label.split("[")[1].split("]")[0]
    ok = _evaluator.delete_reply(eval_id, reply_id)
    msg = "回复已删除。" if ok else "删除失败。"
    return (
        msg,
        _evaluator.format_eval_list_html(),
        _evaluator.format_eval_detail(eval_id),
        _reply_choices(eval_label),
    )


def show_system_info():
    if not DOCUMENTS_FILE.exists():
        return "系统尚未初始化，请先点击「初始化系统」。"
    with open(DOCUMENTS_FILE, "r", encoding="utf-8") as f:
        docs = json.load(f)
    from .config import INVERTED_INDEX_FILE, INDEX_META_FILE
    index_size = 0
    meta_line = ""
    if INVERTED_INDEX_FILE.exists():
        with open(INVERTED_INDEX_FILE, "r", encoding="utf-8") as f:
            index_size = len(json.load(f))
    if INDEX_META_FILE.exists():
        with open(INDEX_META_FILE, "r", encoding="utf-8") as f:
            meta = json.load(f)
        meta_line = f"索引版本: {meta.get('version')} | 平均文档长度: {meta.get('avg_doc_length', 0):.1f}\n"
    strategies = "\n".join(f"  - {v['label']}" for v in RETRIEVAL_STRATEGIES.values())
    return (
        f"文档数量: {len(docs)}\n索引词条数: {index_size}\n{meta_line}"
        f"数据目录: {DATA_DIR}\n数据源: 人民网\n"
        f"检索策略:\n{strategies}\n分词: jieba"
    )


def _nav_classes(active: str, name: str) -> list[str]:
    return ["nav-btn", "nav-active"] if active == name else ["nav-btn"]


def _show_panel(panel: str):
    return (
        gr.update(visible=panel == "search"),
        gr.update(visible=panel == "mgmt"),
        gr.update(visible=panel == "admin"),
        gr.update(elem_classes=_nav_classes(panel, "search")),
        gr.update(elem_classes=_nav_classes(panel, "mgmt")),
        gr.update(elem_classes=_nav_classes(panel, "admin")),
    )


def create_app() -> gr.Blocks:
    default_strategy = STRATEGY_CHOICES[0][0]

    with gr.Blocks(title="中文信息检索系统") as app:
        with gr.Row(elem_classes=["app-shell"]):
            with gr.Column(scale=0, min_width=200, elem_classes=["sidebar-col"]):
                nav_search = gr.Button("文档检索", elem_classes=["nav-btn", "nav-active"])
                nav_mgmt = gr.Button("评价管理", elem_classes=["nav-btn"])
                nav_admin = gr.Button("系统管理", elem_classes=["nav-btn"])

            with gr.Column(scale=1, elem_classes=["main-area"]):
                # ── 文档检索 ──
                with gr.Group(visible=True, elem_classes=["panel-wrap"]) as panel_search:
                    gr.Markdown("# 中文信息检索系统", elem_classes=["hero-title"])
                    gr.Markdown(
                        "<p>支持多种检索策略，可对标题与正文采用不同权重进行相关度计算</p>",
                        elem_classes=["hero-subtitle"],
                    )

                    query_input = gr.Textbox(
                        label="查询输入",
                        placeholder="输入自然语言查询，例如：人工智能、可再生能源、环保政策...",
                        lines=4,
                        elem_classes=["search-box"],
                    )

                    with gr.Row(elem_classes=["strategy-row"]):
                        strategy_dropdown = gr.Dropdown(
                            label="检索策略",
                            choices=[c[0] for c in STRATEGY_CHOICES],
                            value=default_strategy,
                            scale=3,
                        )
                        top_k_slider = gr.Slider(3, 20, value=10, step=1, label="返回结果数", scale=2)
                        search_btn = gr.Button("检索", variant="primary", elem_classes=["search-action"], scale=1)

                    gr.Markdown("### 检索结果", elem_classes=["section-label"])
                    results_html = gr.HTML()

                    with gr.Group(elem_classes=["eval-card"]):
                        gr.Markdown("### 提交评价")
                        with gr.Row():
                            doc_dropdown = gr.Dropdown(label="选择文档", choices=[], interactive=True, scale=2, elem_classes=["eval-box"])
                            relevance_radio = gr.Radio(
                                ["高度相关 (2)", "部分相关 (1)", "不相关 (0)"],
                                label="相关性",
                                value="部分相关 (1)",
                                scale=1,
                            )
                        notes_input = gr.Textbox(label="评价备注", lines=3, placeholder="填写评价理由...", elem_classes=["eval-box"])
                        eval_btn = gr.Button("提交评价", elem_classes=["search-action"])
                        eval_output = gr.Textbox(label="提交反馈", interactive=False, lines=2, elem_classes=["eval-box"])

                # ── 评价管理 ──
                with gr.Group(visible=False, elem_classes=["panel-wrap"]) as panel_mgmt:
                    gr.Markdown("## 评价管理", elem_classes=["panel-title"])
                    stats_box = gr.Textbox(label="统计概览", interactive=False, lines=2, elem_classes=["stats-box"])

                    gr.Markdown("### 全部评价与回复", elem_classes=["section-label"])
                    comment_list_html = gr.HTML(elem_classes=["comment-list-wrap"])

                    with gr.Row():
                        mgmt_eval_select = gr.Dropdown(label="选择评价", choices=[], interactive=True, scale=2, elem_classes=["eval-box"])
                        refresh_mgmt_btn = gr.Button("刷新列表", elem_classes=["mgmt-action"])

                    mgmt_detail = gr.Textbox(label="评价详情", interactive=False, lines=10, elem_classes=["mgmt-detail"])

                    with gr.Row():
                        reply_input = gr.Textbox(label="回复内容", placeholder="输入回复...", lines=2, scale=3, elem_classes=["eval-box"])
                        reply_btn = gr.Button("回复", variant="primary", elem_classes=["mgmt-action"])

                    with gr.Row():
                        delete_eval_btn = gr.Button("删除该评价", variant="stop", elem_classes=["mgmt-action"])
                        reply_select = gr.Dropdown(label="选择回复", choices=[], interactive=True, scale=2, elem_classes=["eval-box"])
                        delete_reply_btn = gr.Button("删除该回复", variant="stop", elem_classes=["mgmt-action"])

                    mgmt_status = gr.Textbox(label="操作反馈", interactive=False, lines=2, elem_classes=["eval-box"])

                # ── 系统管理 ──
                with gr.Group(visible=False, elem_classes=["panel-wrap"]) as panel_admin:
                    gr.Markdown("## 系统管理", elem_classes=["panel-title"])
                    info_output = gr.Textbox(label="系统信息", lines=12, interactive=False, elem_classes=["admin-box"])
                    with gr.Row():
                        init_btn = gr.Button("初始化系统", variant="primary", elem_classes=["mgmt-action"])
                        reinit_btn = gr.Button("强制重新爬取并建索引", elem_classes=["mgmt-action"])
                        info_btn = gr.Button("查看系统信息", elem_classes=["mgmt-action"])
                    init_status = gr.Textbox(
                        label="状态",
                        interactive=False,
                        lines=3,
                        elem_classes=["admin-box"],
                        value=(
                            "检测到本地数据已就绪。若升级后检索异常，请点击「强制重新爬取并建索引」。"
                            if is_system_ready()
                            else "首次使用请点击「初始化系统」。"
                        ),
                    )

        nav_outputs = [panel_search, panel_mgmt, panel_admin, nav_search, nav_mgmt, nav_admin]
        nav_search.click(lambda: _show_panel("search"), outputs=nav_outputs)
        nav_mgmt.click(lambda: _show_panel("mgmt"), outputs=nav_outputs)
        nav_admin.click(lambda: _show_panel("admin"), outputs=nav_outputs)

        search_inputs = [query_input, top_k_slider, strategy_dropdown]
        search_btn.click(search_query, inputs=search_inputs, outputs=[results_html, doc_dropdown])
        query_input.submit(search_query, inputs=search_inputs, outputs=[results_html, doc_dropdown])

        eval_btn.click(
            submit_evaluation,
            inputs=[query_input, doc_dropdown, relevance_radio, notes_input],
            outputs=[eval_output, comment_list_html, mgmt_eval_select],
        )

        refresh_mgmt_btn.click(refresh_eval_mgmt, outputs=[comment_list_html, mgmt_eval_select, stats_box])
        mgmt_eval_select.change(load_eval_detail, inputs=mgmt_eval_select, outputs=[mgmt_detail, reply_select])
        reply_btn.click(
            reply_to_eval,
            inputs=[mgmt_eval_select, reply_input],
            outputs=[mgmt_status, comment_list_html, mgmt_detail, reply_select],
        )
        delete_eval_btn.click(
            delete_eval,
            inputs=mgmt_eval_select,
            outputs=[mgmt_status, comment_list_html, mgmt_detail, mgmt_eval_select, reply_select],
        )
        delete_reply_btn.click(
            delete_reply,
            inputs=[mgmt_eval_select, reply_select],
            outputs=[mgmt_status, comment_list_html, mgmt_detail, reply_select],
        )

        stats_btn_load = refresh_eval_mgmt
        info_btn.click(show_system_info, outputs=info_output)
        init_btn.click(initialize_system, inputs=[gr.State(False)], outputs=init_status)
        reinit_btn.click(initialize_system, inputs=[gr.State(True)], outputs=init_status)

        def on_load():
            html = _evaluator.format_eval_list_html()
            choices = _eval_choices()
            stats = show_eval_stats()
            return html, choices, stats

        app.load(on_load, outputs=[comment_list_html, mgmt_eval_select, stats_box])

    return app


def launch():
    port = find_available_port()
    url = f"http://{WEB_HOST}:{port}"
    print("=" * 50, flush=True)
    print("  中文信息检索系统 - Web 界面", flush=True)
    print("=" * 50, flush=True)
    if is_system_ready():
        with open(DOCUMENTS_FILE, "r", encoding="utf-8") as f:
            print(f"  状态: 已就绪（{len(json.load(f))} 篇文档）", flush=True)
    else:
        print("  状态: 请初始化并重建索引", flush=True)
    if port != WEB_PORT:
        print(f"  提示: 端口 {WEB_PORT} 被占用，已改用 {port}", flush=True)
    print(f"  访问地址: {url}", flush=True)
    print("=" * 50, flush=True)

    app = create_app()
    app.launch(
        server_name=WEB_HOST,
        server_port=port,
        inbrowser=True,
        show_error=True,
        theme=gr.themes.Soft(primary_hue="blue"),
        css=LAYOUT_CSS,
    )
