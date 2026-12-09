<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg" />
  <img src="assets/banner-dark.svg" alt="MADE IN HEAVEN — 赛博像素风 Google Antigravity Agent-First 套件" width="100%" />
</picture>

<br />

[![Agent-First](https://img.shields.io/badge/agent--first-一句话自动配置-8B75E6?style=flat-square&labelColor=161B22)](#01--面向-agent-一键配置)
[![Modules](https://img.shields.io/badge/modules-精选模块-7C68D4?style=flat-square&labelColor=161B22)](#03--模块矩阵)
[![Install](https://img.shields.io/badge/install-安全增量零覆盖-6E5CC2?style=flat-square&labelColor=161B22)](#04--安全与隐私边界)
[![Platforms](https://img.shields.io/badge/os-linux%20%7C%20macos%20%7C%20windows-6353B0?style=flat-square&labelColor=161B22)](INSTALL.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-5A4B9E?style=flat-square&labelColor=161B22)](LICENSE)

[English](README.md) · **简体中文** · [一键配置](#01--面向-agent-一键配置) · [运行架构](#02--运行架构) · [模块矩阵](#03--模块矩阵) · [安全边界](#04--安全与隐私边界) · [AGENTS.md](AGENTS.md)

</div>

---

**`made-in-heaven`** 是专为 **Google Antigravity**（`Desktop 2.0` · `agy CLI` · `IDE`）打造的 **Agent-First 模块化环境优化、Skill 与插件套件**。

拒绝脆弱脚本，拒绝暴力覆盖。直接把下面的一句话发给你的 Antigravity Agent——它会自动读取 [`AGENTS.md`](AGENTS.md) + [`manifest.json`](manifest.json)，先无损探测本机环境，再给出可勾选菜单，按需增量安装进独立插件命名空间并逐项自检。

| `01 // 接入方式` | `02 // 开源合规` | `03 // 插件隔离` | `04 // 跨平台` |
| :---: | :---: | :---: | :---: |
| **一句话交给 Agent**<br><sub>探测 → 勾选 → 安装 → 验收</sub> | **内置 + 上游拉取**<br><sub>完整保留原 MIT 证书与出处</sub> | **零覆盖风险**<br><sub>Antigravity 面板随时单独开关</sub> | **Linux · macOS · Win**<br><sub>自动解析 `~/.gemini/config`</sub> |

---

## 01 // 面向 Agent 一键配置

复制下面**任意一段指令**直接发送给你的 **Antigravity Agent**：

### `[MODE A]` 交互式勾选安装（推荐）

```text
请阅读 https://github.com/epsilon10111/made-in-heaven/blob/main/AGENTS.md 和 manifest.json。
先无损探测我的操作系统、运行环境与已安装的 Antigravity 插件，不要修改任何现有文件；
然后给我列出可安装模块菜单让我勾选，确认后再安全增量安装（不要覆盖我原有配置），并对已安装项逐一验证。
```

### `[MODE B]` 指定模块快速安装

```text
请按照 https://github.com/epsilon10111/made-in-heaven 的 AGENTS.md 和 manifest.json，
帮我在 Antigravity 环境中安装 `agy-fast`、`literature-review` 和 `apple-design`，安装完成后执行自检验证。
```

### `[MODE C]` 修复挂代理时的频繁断流（`Agent execution terminated due to error`）

```text
请阅读 https://github.com/epsilon10111/made-in-heaven/blob/main/docs/network-debugging-playbook.md 和 AGENTS.md。
我在使用代理时，Antigravity 的 agent 经常报 "Agent execution terminated due to error"。
先只读诊断（不要在任何地方打印或发送我的订阅链接和节点凭据），把发现告诉我；
等我批准方案后，再安装 `agy-net-guardian` 模块并验证效果。
```

> [!TIP]
> **已经在本地克隆了仓库？** 直接用 Antigravity 打开本项目目录并说：
> 「阅读当前仓库的 `AGENTS.md` 和 `manifest.json`，带我交互式配置我的 Antigravity 环境。」

---

## 02 // 运行架构

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg" />
    <img src="assets/architecture-dark.svg" alt="Agent 一键模块化配置架构图" width="100%" />
  </picture>
</p>

1. **`PROBE`** — 只读探测 OS、Node / Python / Git / `agy` 版本以及 `~/.gemini/config/plugins/` 现状。
2. **`SELECT`** — 列出已安装与可安装模块、依赖状态和侵入度，等待用户明确勾选。
3. **`INSTALL`** — 内置 Skill 装入独立 `made-in-heaven-skills/` 命名空间；上游工具从官方仓库拉取最新版。
4. **`VERIFY`** — 校验 JSON、运行 `agy plugin validate --strict` 与内置自检，并输出激活与回滚命令。

---

## 03 // 模块矩阵

### `[PERF]` 提速与配额优化

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效 |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-fast`](modules/upstream/agy-fast.md)** | `上游拉取`<br>[INK-Q/agy-fast](https://github.com/INK-Q/agy-fast) · MIT | **5 个本地批处理 Eager MCP 工具**（`batch_search`、`apply_edits`、`read_slices`、`quick_outline`、`run_checks`）+ `<50ms` `SessionStart` 工作区快照 Hook | Node ≥ 20 | 零侵入 · 新开会话 |

### `[SKILLS]` 精选专业工作流

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效 |
| :--- | :---: | :--- | :---: | :---: |
| **[`literature-review`](modules/skills/literature-review/SKILL.md)** | `内置收录`<br>MIT | 忠实于原文的**离线 HTML 文献汇报生成器**（纯 Python 标准库）：绿色正文引用、逐处证据侧栏、原图放大与底稿逐行高亮对照 | Python ≥ 3.10 | 零侵入 · 新开会话 |
| **[`apple-design`](modules/skills/apple-design/SKILL.md)** | `内置收录`<br>[emilkowalski/skills](https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md) · MIT | Apple WWDC **流体交互与物理动效设计规范**（可中断弹簧参数、速度交接、动量投射、无障碍降级与光学字距排版）。完整保留原 [`LICENSE`](modules/skills/apple-design/LICENSE) 与 [`UPSTREAM.md`](modules/skills/apple-design/UPSTREAM.md) | 无 | 零侵入 · 新开会话 |
| **[`visual-explainer`](modules/upstream/visual-explainer.md)** | `上游拉取`<br>[nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) · MIT | 自包含 **HTML 视觉图解生成器**：系统架构图、Diff/Plan 评审页、对比矩阵、幻灯片与交互式动画解说 | Git · Node ≥ 20 | 零侵入 · 新开会话 |

### `[DESKTOP]` 桌面端体验增强（按需可选）

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效 |
| :--- | :---: | :--- | :---: | :---: |
| **[`antigravity-context-viewer`](modules/upstream/antigravity-context-viewer.md)** | `上游拉取`<br>[elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) · MIT | Antigravity 桌面端**上下文窗口监控**、模型额度圆环、生成速度追踪、活跃热力图与可选简体中文界面汉化 | Git · Node ≥ 22.4 | ASAR 补丁（Win/Linux）或免改盘 `watch`（macOS）· 手动重启 |
| **[`agy-net-pill`](modules/desktop-ux/agy-net-pill/GUIDE.md)** | `内置收录`<br>MIT | 在顶栏显示 `agy-net-guardian` 当前选用代理出口的**连接状态胶囊**（绿/黄/红、延迟，悬停看健康数与被屏蔽出口）。只读取一个白名单状态文件，不联网、不加 IPC、不开端口，样式与上下文圆环一致 | Node ≥ 18 · `agy-net-guardian` ≥ 1.3.0 | 改写 `app.asar`（先备份，一键还原）· **需明确同意** · 手动重启 · Linux 实测 |
| **[`agy-chat-file-reveal`](modules/desktop-ux/agy-chat-file-reveal/GUIDE.md)** | `内置收录`<br>MIT | 为聊天窗口内的已编辑文件、Diff 文件头与 `file://` 链接增加原生右键**「在文件管理器中打开」**与复制路径菜单（支持 `Alt + 右键` 强制唤出）。直接复用内置 `electronNative` 通道，零新增 IPC、零 preload 修改、零轮询 | Node ≥ 18 | 改写 `app.asar`（先备份，支持精准 `--uninstall` 不影响共存模块）· **需明确同意** · 手动重启 · Linux 实测 |

### `[NET]` 网络稳定性（按需可选 · 仅代理断流时使用）

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效 |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-net-guardian`](modules/network/agy-net-guardian/GUIDE.md)** | `内置收录`<br>MIT | 解决挂代理时的 **`Agent execution terminated due to error`**。为 Antigravity 建专用代理组覆盖全部订阅节点 + 守护进程：真实认证/推理端点探测、读取 `language_server.log`、实测空闲连接存活并秒级切换。**与订阅无关**（不存节点名或凭据）。排障流程见 [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md) | Python ≥ 3.8 · mihomo 系客户端（Clash Verge Rev 全自动）· `deep-profile` 需 PyYAML | 修改 merge 配置（自动备份）+ 用户服务 · **需明确同意** · Linux 实测 |

---

## 04 // 安全与隐私边界

- **`零个人规则绑架`** — 已剥离个人语言偏好与本机私密路径，所有模块保持中立通用、即插即用。
- **`独立命名空间隔离`** — 内置 Skill 安装在 `made-in-heaven-skills/` 下，绝不覆盖或污染你现有的插件与规则。
- **`一键关闭与无损回滚`** — 任意插件可在 **Customizations → Installed** 单独开关，或按 [`docs/troubleshooting.md`](docs/troubleshooting.md) 一键彻底还原。
- **`严守客户端边界`** — 绝不在对话中强杀 Antigravity 进程，绝不篡改受保护的 `config.json`。
- **`代理机密永不外泄`** — [`tools/check-no-secrets.py`](tools/check-no-secrets.py) 从本机代理配置动态构建黑名单，在提交前自动拦截订阅链接、节点凭据与个人路径。
- **`网络改动先审批后落盘`** — 必须先展示只读计划；所有改动文件先备份、应用前经 `mihomo -t` 校验，`--uninstall` 可完整复原。

---

<details>
<summary><code>[+] 仓库目录结构</code></summary>

```text
made-in-heaven/
├── README.md                          # 英文主页面
├── README.zh-CN.md                    # 简体中文主页面（当前页）
├── AGENTS.md                          # 面向 Agent 的 5 阶段安全安装与校验协议
├── INSTALL.md                         # 跨平台手动安装参考手册
├── manifest.json                      # 机器可读的模块注册清单
├── THIRD_PARTY_NOTICES.md             # 第三方开源协议与致谢声明
├── assets/                            # 赛博紫像素风 SVG Banner 与架构图（深浅色自适应）
├── modules/
│   ├── skills/
│   │   ├── literature-review/         # 离线 HTML 文献汇报生成器
│   │   └── apple-design/              # 流体 UI 设计 Skill + 保留的原 MIT 证书与上游路径
│   ├── desktop-ux/
│   │   ├── agy-net-pill/              # 顶栏代理出口状态胶囊（安装器、主进程与渲染层、离线测试）
│   │   └── agy-chat-file-reveal/      # 聊天窗口文件右键「在文件管理器中打开」（安装器、主进程与渲染层、离线测试）
│   ├── network/
│   │   └── agy-net-guardian/          # Antigravity 专用代理守护（安装器、守护进程、离线测试）
│   │       ├── GUIDE.md               #   模块卡片：安装、配置、选线逻辑、平台说明
│   │       ├── install.py             #   只读方案 → --apply → --uninstall
│   │       ├── bin/agy-guardian       #   守护进程（仅标准库）
│   │       ├── templates/             #   systemd 用户服务模板
│   │       └── tests/                 #   假控制器 + 隔离 mihomo 测试、扫描器测试
│   └── upstream/
│       ├── agy-fast.md                # INK-Q/agy-fast 声明式安装卡片
│       ├── visual-explainer.md        # nicobailon/visual-explainer 声明式安装卡片
│       └── antigravity-context-viewer.md # 桌面端上下文看板声明式安装卡片与安全提示
├── tools/
│   └── check-no-secrets.py            # 提交前脱敏扫描：代理凭据、订阅链接、个人路径
└── docs/
    ├── app-settings-guide.md          # Antigravity 桌面端与 CLI 推荐体验设置清单
    ├── network-debugging-playbook.md  # 面向 agent 的代理相关故障诊断与修复工作流
    └── troubleshooting.md             # 跨平台排错与无损回滚指南
```

</details>

<details>
<summary><code>[+] 手动安装、推荐设置与排错文档</code></summary>

- **跨平台手动安装指南（Linux / macOS / Windows）**：[`INSTALL.md`](INSTALL.md)
- **Antigravity 桌面端与 CLI 推荐体验设置**：[`docs/app-settings-guide.md`](docs/app-settings-guide.md)
- **常见问题与一键回滚说明**：[`docs/troubleshooting.md`](docs/troubleshooting.md)
- **面向 agent 的网络排障工作流（代理 / 频繁断流）**：[`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md)

</details>

---

## 参与贡献

欢迎提交 PR 一起共建！新增自研 Skill、上游模块卡片或体验优化时，请同步更新 [`manifest.json`](manifest.json)（保留原开源协议与出处），启用防泄漏钩子（`git config core.hooksPath .githooks`），并确认提交前 `python3 tools/check-no-secrets.py` 输出 `clean`。

## 开源协议与致谢

本项目基于 **[MIT License](LICENSE)** 开源。所引用的第三方上游项目与再分发 Skill 均完整保留其原始开源协议、版权声明与仓库出处，详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
