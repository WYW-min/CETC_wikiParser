# wiki_parser_refactored

从 PostgreSQL 读取已入库的 wiki 页面正文，解析出结构化字段，并落盘为 `meta_*.jsonl` 和 markdown 文件。

## 能力边界

- 输入：数据库中的 wiki 当前页面快照
- 输出：
  - `meta_*.jsonl`
  - `text/<partition>/<title>.md`
- 提取字段：
  - infobox
  - category
  - disambiguation
  - abstract
  - markdown

当前仓库负责“再解析”，不负责原始 dump 下载，也不负责 dump 初次入库。

## 上游依赖

这个仓库默认依赖上游已经准备好以下数据库对象：

- `content_blob`
- `v_page_with_current_revision`

其中读取逻辑依赖 `v_page_with_current_revision` 提供这些字段：

- `page_id`
- `latest_rev_id`
- `content_id`
- `title`
- `is_redirect`

如果只完成了基础入库但没有准备这个视图，程序不能直接运行。

## 运行方式

```bash
python3 main.py -c config.toml
```

核心配置在 `config.toml`：

- `[database]`：数据库连接参数与 schema
- `[parser].outpath`：解析结果输出目录
- `[parser].batch_size`：数据库批量读取大小
- `[parser].save_batch_size`：元信息分片阈值
- `[parser].workers`：并行解析 worker 数
- `[parser].per_task_timeout`：单任务超时秒数

## 输出结构

程序会在 `outpath/<timestamp>/` 下输出：

```text
data/parsed/<timestamp>/
├── meta_0.jsonl
├── meta_1.jsonl
└── text/
    ├── 0/
    ├── 1/
    └── ...
```

其中：

- `meta_*.jsonl` 保存结构化解析结果，不包含 markdown 正文
- markdown 文件单独保存到 `text/` 目录
- `meta` 里会带 `markdown_path`

## 处理流程

1. 从数据库批量读取非重定向页面
2. 解析 wikitext
3. 提取 infobox、消歧义信息、分类
4. 生成 abstract 和 markdown
5. 将结构化结果写入 `meta_*.jsonl`
6. 将 markdown 写入文件系统

## 代码结构

- `src/app/`：应用编排与批处理入口
- `src/data_access/`：数据库读取
- `src/core/`：解析主流程
- `src/extractors/`：字段提取器
- `src/processors/`：文本预处理与 markdown 转换
- `src/entities/`：输入输出数据模型
- `src/utils/`：日志、异常、验证工具

## 依赖

主要依赖见 `requirements.txt`，包括：

- `mwparserfromhell`
- `pandas`
- `ibis-framework`
- `psycopg2-binary`
- `pypandoc`
- `loguru`
- `tqdm`

## 已知限制

- 部分复杂 CSS 风格表格解析效果不稳定
- 部分化学相关模板处理仍不完整
- 当前结果落文件，不回写数据库
