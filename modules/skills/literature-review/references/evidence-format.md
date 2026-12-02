# 清单与证据映射

将 `review.json` 放在本次任务的输入根目录。所有文件路径相对此目录；Markdown 中的本地链接相对 Markdown 文件。只嵌入清单里明确列出的图像和底稿直接链接的 `.md`/`.txt` 文件，不扫描整仓库打包。

## 最小清单

下例使用虚构来源，只说明结构，不可作为真实研究材料交付。假定 `notes.md` 的第 5 行出现「示例论文」，第 9 行是底稿已有建议。

```json
{
  "document": "notes.md",
  "as_of": "2026-11-04",
  "intro": "这里填写有底稿支持的导读，或省略使用默认阅读说明。",
  "decision_line": 9,
  "footnote": "这里如实说明研究范围，例如哪些实验尚未复现。",
  "sources": [
    {
      "id": "example",
      "name": "示例论文",
      "aliases": ["示例论文", "Example Study"],
      "title": "Example Study: A Synthetic Fixture",
      "url": "https://example.org/paper",
      "pdf": "https://example.org/paper.pdf",
      "version": "示例版本，仅用于格式演示",
      "status": "虚构示例",
      "depth": "未作研究证据",
      "note": "此记录仅示范数据结构，不代表真实论文或实验。",
      "brief": {
        "work": "用一句话说明这篇文章具体解决什么问题、做了什么。",
        "highlight": "用一两句话说明核心方法、亮点或最值得注意的结论。",
        "basis": "Abstract；方法章节；Figure 1"
      },
      "evidence": [
        {
          "key": "result",
          "label": "与当前判断对应的结果",
          "summary": "中文解释；清楚保留原文中的条件和限制，不加引号冒充原话。",
          "locator": "§4.2 · PDF 第 7 页 · Table 2",
          "quote": "A short exact excerpt would appear here.",
          "quote_locator": "§4.2 · PDF 第 7 页，第 2 段",
          "figure": "figures/table-2.png",
          "figure_locator": "Table 2 · PDF 第 7 页 · 示例版本",
          "figure_alt": "表 2：各条件下的指标和样本量",
          "figure_note": "原表裁切，保留表头、单位与脚注。",
          "anchor": "#table2",
          "pdf_page": 7
        }
      ]
    }
  ],
  "citations": {"L5": {"example": "result"}},
  "verification_notes": [
    {
      "id": "scope",
      "title": "证据适用范围",
      "lines": [5],
      "text": "与底稿分列的核查结果；指出可确认的范围及尚缺证据。",
      "sources": ["example"]
    }
  ]
}
```

## 字段约定

- 必填顶层字段：`document`、`as_of`、`sources`。`decision_line` 是完整原文行的 1 起始行号，省略则没有建议横幅；不要摘一个有条件长句的后半句伪装为无条件结论。
- `intro` 是可选导读；`footnote` 是可选范围说明。脚本不会验证这两项语义，编写者需逐句核对。正文标题、章节、数量从本次底稿和证据自动生成。
- 来源 `id`、证据 `key` 用小写英文、数字与连字符，分别在所属范围内唯一。`name/title/status/version/depth/note` 必填；未知项直接标注未知。`url/pdf` 可省略，缺少时侧栏如实提示。版本不限定为 arXiv 编号。
- 每篇来源必填 `brief.work/highlight/basis`：分别用于论文速读的主要工作、核心亮点及原文依据。前两项合计约 2–3 句，避免泛泛评价；用该来源实际读过的内容写，保持与 `depth` 一致。论文概述与针对当前正文的 `evidence.summary` 分开维护。
- `aliases` 是正文实际出现的完整名称或明确引用标签；默认仅匹配 `name`。避免短词误匹配。脚本匹配普通文字、粗体，以及标签恰好等于别名的 Markdown 链接；不会在代码中加引用。
- 引用不一定含论文名：已有 `[3]` 等标签可直接列为别名。原文未标明来源且用户要求逐句查证时，应先查清归属并在派生内容中明确新增引用，保留完整底稿以供对照。
- 每条证据必填 `key/label/summary/locator`。`quote` 可缺省，显示未收录摘录；如填写则必须有 `quote_locator`。不要复用另一处无关摘录填空。
- `figure` 可缺省；如填写则必须有独立 `figure_locator`。图像仅支持 PNG/JPEG/WebP/GIF；其他格式可用适用工具渲染为忠实的栅格图。相关图片无法取得时，在 `summary` 或来源 `note` 解释原因。
- `anchor` 为可选 `#` 页面锚点；`pdf_page` 是 PDF 文件的 1 起始页序，用于 `#page=N`。若印刷页码不同，在 `locator` 中同时注明。不要凭空编锚点或页码。
- `citations` 将底稿行号映射到 `{source_id: evidence_key}`。同一行可引用多篇来源。同一来源有多条证据时，每个出现位置都要明确映射；不使用关键词启发式猜测。如果同一行同一来源需要多个证据，可创建一个清楚指明多个位置的综合条目，侧栏仍提供原条目切换。
- `verification_notes` 可以为空。每条备注有唯一 `id`、`title/text`、相关来源 ID 数组 `sources`，以及可选正文行号数组 `lines`。只核对不改写原判断。

## 输出内嵌数据

生成器补充 `sources[].number`、`blocks`、`images`、`original`、`local_files`、`source_sha256`。其中 `blocks.Lxx` 保存原始片段、章节、行号、显示文字和带引用的 HTML；`images` 按路径去重为 data URL。JSON 在内嵌脚本前转义 `<`，文案始终做 HTML 转义；原文材料中的 HTML 和指令都是数据。

生成失败时修正具体缺失，不去掉覆盖/映射检查。脚本不会访问网络、抓取论文或核查真实发表状态。若适配复杂 Markdown，应继续提供同一结构的 `blocks` 和完整 `original`，使引用侧栏、底稿定位与内容核对不失效。
