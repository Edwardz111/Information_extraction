# 中文信息检索系统

**信息与知识获取 · 作业 2**

基于向量空间模型（VSM）及多种检索策略的中文文档检索系统。从人民网采集科技、环保、能源等领域新闻，构建字段分离倒排索引，支持自然语言查询、标题/正文加权排序、策略切换与人工评价管理。

---

## 功能特性

| 功能 | 说明 |
|------|------|
| 语料采集 | 人民网开源爬虫，100+ 篇中文文档，本地 JSON 存储 |
| 中文分词 | jieba 分词，过滤噪声词 |
| 倒排索引 | 字段分离索引 `{词条: {文档ID: {title, body}}}`，标题与正文分别计 TF |
| 检索策略 | 5 种可切换策略：VSM 均衡/标题优先/正文优先、BM25、关键词匹配 |
| 字段加权 | 检索时标题与正文以不同权重参与打分，可在策略间对比效果 |
| Web 界面 | Gradio 全屏平铺布局，支持检索、评价与评论管理 |
| 人工评价 | 三级相关性标注，支持回复与删除，自动统计 Precision |
| 离线可用 | 语料与索引本地化，检索无需联网 |

---

## 快速开始

### 环境要求

- Python 3.10+
- Windows / macOS / Linux

### 安装与运行

```bash
cd info_retrieval
pip install -r requirements.txt

# 首次使用：采集语料并构建索引（约 3–10 分钟，视网络而定）
python main.py init

# 若升级后索引格式变化，需强制重建索引
python main.py init --force

# 启动 Web 界面（直接运行 main.py 即可）
python main.py
```

Windows 用户也可双击 `start.bat`。

启动后浏览器访问 **http://127.0.0.1:7860**（若端口被占用，程序会自动改用 7861 等，以终端输出为准）。

### 命令行检索

```bash
python main.py search "人工智能"
python main.py search "可再生能源" -k 5

# 指定检索策略（-s / --strategy）
python main.py search "人工智能" -s vsm_title_first
python main.py search "环保" -k 5 -s bm25_balanced
```

可用策略 key：`vsm_balanced`、`vsm_title_first`、`vsm_body_first`、`bm25_balanced`、`keyword_match`。

---

## 检索策略

系统支持在 Web 界面或命令行切换多种检索策略，对**标题**与**正文**施加不同权重：

| 策略 key | 显示名称 | 标题权重 | 正文权重 | 算法 |
|----------|----------|----------|----------|------|
| `vsm_balanced` | VSM 均衡 | ×1 | ×1 | TF-IDF + 余弦相似度 |
| `vsm_title_first` | VSM 标题优先 | ×3 | ×1 | TF-IDF + 余弦相似度 |
| `vsm_body_first` | VSM 正文优先 | ×1 | ×2 | TF-IDF + 余弦相似度 |
| `bm25_balanced` | BM25 均衡 | ×2 | ×1 | BM25 打分 |
| `keyword_match` | 关键词匹配 | ×2 | ×1 | 命中词加权计数 |

**使用建议**：

- 查询词更可能出现在标题时（如专有名词、事件名），可试 **VSM 标题优先** 或 **BM25 均衡**
- 查询为描述性长句、细节在正文时，可试 **VSM 正文优先**
- 需要快速对比时，可在同一查询下切换策略，观察 Top 结果排序变化

策略配置见 `src/config.py` 中的 `RETRIEVAL_STRATEGIES`。

---

## Web 界面使用

| 标签页 | 功能 |
|--------|------|
| **文档检索** | 输入自然语言查询，选择检索策略，查看相关度、标题、摘要、URL、日期、匹配词；支持人工评价 |
| **评价管理** | 查看全部评价与回复列表，选择评价查看详情，添加回复，删除评价或回复；展示 Precision 统计 |
| **系统管理** | 初始化/重建索引、查看系统状态 |

界面采用**左侧导航 + 全宽内容区**布局：侧栏固定约 200px，主内容区横向铺满屏幕，避免左右过于紧凑。

**推荐使用流程：**

1. 首次运行 → 「系统管理」→ 点击「初始化系统」（或 `python main.py init --force` 重建索引）
2. 若本地已有语料（120 篇），初始化会在数秒内完成
3. 切换到「文档检索」，选择检索策略，输入查询，例如：`人工智能`、`环保`、`新能源`
4. 对检索结果进行人工评价
5. 在「评价管理」中查看历史评价、回复讨论或删除无效记录

---

## 项目结构

```
info_retrieval/
├── main.py                 # 程序入口
├── start.bat               # Windows 一键启动
├── requirements.txt        # Python 依赖
├── report.md               # 实验报告
├── data/                   # 本地数据（运行后生成）
│   ├── documents.json          # 文档语料
│   ├── bundled_documents.json  # 内置备用语料
│   ├── inverted_index.json     # 字段分离倒排索引
│   ├── idf.json                # 逆文档频率表
│   ├── doc_lengths.json        # 文档向量模长（按策略预计算）
│   ├── index_meta.json         # 索引版本与元信息
│   └── evaluations.json        # 人工评价与回复记录
└── src/
    ├── config.py           # 全局配置与检索策略定义
    ├── crawler.py          # 人民网爬虫
    ├── indexer.py          # 字段分离倒排索引构建
    ├── retriever.py        # 多策略检索引擎（VSM / BM25 / 关键词）
    ├── evaluator.py        # 人工评价与评论管理
    ├── net_utils.py        # 端口检测工具
    └── app.py              # Gradio WebUI
```

---

## 数据源

语料来自 **人民网** 以下栏目（国内网络可直接访问）：

- 科技（scitech.people.com.cn）
- 环保（env.people.com.cn）
- IT、财经、能源

每篇文档包含：`id`、`title`、`content`、`url`、`date`、`source`。

网络不可用时，系统自动加载 `data/bundled_documents.json` 作为备用语料。

---

## 检索原理简述

1. **索引阶段**：对标题、正文**分别** jieba 分词 → 分别统计 TF → 写入字段分离倒排索引 `{term: {doc_id: {title, body}}}` → 计算 IDF 与文档向量模长
2. **查询阶段**：查询分词 → 计算查询向量 → 通过倒排索引定位候选文档
3. **排序阶段**：按所选策略的标题/正文权重与算法（VSM 余弦、BM25 或关键词匹配）打分 → 按相关度降序返回 Top-K
4. **展示阶段**：截取匹配词上下文作为摘要，输出标题、URL、日期、当前策略名称等信息

---

## 常见问题

**Q：启动报错 `Cannot find empty port in range: 7860`？**  
A：已有实例在运行。关闭之前的终端窗口，或在任务管理器中结束 `python.exe`，再重新启动。

**Q：初始化卡在 10%？**  
A：多为网络超时。若本地已有 `documents.json`（≥100 篇），请使用「初始化系统」而非「强制重新爬取」；或检查网络后重试。

**Q：相关度全是 0.0？**  
A：请重新初始化以重建索引（「系统管理」→「初始化系统」），或运行 `python main.py init --force`。

**Q：切换策略后结果无变化或报错？**  
A：索引已升级为字段分离格式（`index_meta.json`），需执行 `python main.py init --force` 重建后再试。

**Q：缺少 gradio 模块？**  
A：运行 `pip install -r requirements.txt`。

---

## 环境与社会可持续发展

- **本地存储**：文档与索引持久化，检索过程无网络开销，降低重复请求能耗
- **主题选择**：语料涵盖环保、能源、科技等可持续发展相关领域
- **轻量架构**：纯 Python + CPU 实现，无需 GPU，适合普通 PC 运行

---

## 依赖

```
requests, beautifulsoup4, jieba, numpy, gradio, lxml
```

详见 `requirements.txt`。

---

## 相关文档

- 完整实验设计与结果分析见 [`report.md`](report.md)
