<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg" />
  <img src="assets/banner-light.svg" alt="made-in-heaven — 面向 Google Antigravity 的 Agent-First 环境与 Skill 套件" width="100%" />
</picture>

<br />

[![Agent-First](https://img.shields.io/badge/Agent--First-一句话自动配置-0284C7?style=flat-square&labelColor=0F172A)](#面向-agent-一键快速配置)
[![Modules](https://img.shields.io/badge/Modules-6%20个精选模块-10B981?style=flat-square&labelColor=0F172A)](#模块一览)
[![Platforms](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-64748B?style=flat-square&labelColor=0F172A)](INSTALL.md)
[![Non-Destructive](https://img.shields.io/badge/Install-安全增量不覆盖-22C55E?style=flat-square&labelColor=0F172A)](#安全与非侵入设计)
[![License: MIT](https://img.shields.io/badge/License-MIT-38BDF8?style=flat-square&labelColor=0F172A)](LICENSE)

[English](README.md) · **简体中文** · [一键配置](#面向-agent-一键快速配置) · [模块一览](#模块一览) · [工作原理](#工作原理) · [Agent 协议](AGENTS.md) · [体验设置指南](docs/app-settings-guide.md)

</div>

---

**`made-in-heaven`** 是一个专为 **Google Antigravity**（Desktop 2.0、CLI `agy` 与 IDE）打造的 **Agent-First 模块化环境优化、Skill 与插件套件**。

它不依赖脆弱的一次性脚本，也不强行覆盖你的个人配置，而是通过机器可读的 [`manifest.json`](manifest.json) 与严格的 5 阶段 [`AGENTS.md`](AGENTS.md) 协议，让**任何人的 Antigravity Agent 都能自动探测环境、列出可勾选菜单、安全增量安装并逐项自检**。

| 一句话交给 Agent | 混合模式 · 版权干净 | 独立命名空间插件 | 全平台自动适配 |
| :---: | :---: | :---: | :---: |
| **复制 → 发送 → 勾选**<br><sub>自动探测、安装与验收</sub> | **内置精选 + 上游拉取**<br><sub>完整保留原开源证书与出处</sub> | **零覆盖风险**<br><sub>Antigravity 面板随时一键开关</sub> | **Linux · macOS · Windows**<br><sub>自动定位 `~/.gemini/config`</sub> |

---

## 面向 Agent 一键快速配置

无需手动克隆或逐个拷贝文件，直接复制下面**任意一段指令**发送给你的 **Antigravity Agent** 即可：

### 方式一：交互式勾选安装（推荐）

```text
请阅读 https://github.com/epsilon10111/made-in-heaven/blob/main/AGENTS.md 和 manifest.json。
先无损探测我的操作系统、运行环境与已安装的 Antigravity 插件，不要修改任何现有文件；
然后给我列出可安装模块菜单让我勾选，确认后再安全增量安装（不要覆盖我原有配置），并对已安装项逐一验证。
```

### 方式二：指定模块直接安装

```text
请按照 https://github.com/epsilon10111/made-in-heaven 的 AGENTS.md 和 manifest.json，
帮我在 Antigravity 环境中安装 `agy-fast`、`literature-review` 和 `apple-design`，安装完成后执行自检验证。
```

### 方式三：修复挂代理时的频繁断流（`Agent execution terminated due to error`）

```text
请阅读 https://github.com/epsilon10111/made-in-heaven/blob/main/docs/network-debugging-playbook.md 和 AGENTS.md。
我在使用代理时，Antigravity 的 agent 经常报 "Agent execution terminated due to error"。
先只读诊断（不要在任何地方打印或发送我的订阅链接和节点凭据），把发现告诉我；
等我批准方案后，再安装 `agy-net-guardian` 模块并验证效果。
```

> [!TIP]
> **如果你已经在本地克隆了仓库**：直接用 Antigravity 打开本项目目录并说：
> 「阅读当前仓库的 `AGENTS.md` 和 `manifest.json`，带我交互式配置我的 Antigravity 环境。」

---

## 工作原理

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg" />
    <img src="assets/architecture-light.svg" alt="Agent 一键模块化配置架构图" width="100%" />
  </picture>
</p>

1. **环境无损探测（Preflight Probe）**：自动识别 OS、Node.js / Python / Git / `agy` 版本以及 `~/.gemini/config/plugins/` 下已安装的插件。
2. **交互式勾选（Interactive Selection）**：清晰展示各模块的状态、依赖与侵入度，让你按需挑选。
3. **安全增量装配（Incremental Install）**：内置 Skill 统一放入独立的 `made-in-heaven-skills/` 插件命名空间；第三方上游工具按官方渠道拉取最新版本。
4. **自动验收与回滚交付（Verification & Rollback）**：校验 JSON 合法性、运行内置自检测试，并输出激活提示与一键卸载方案。

---

## 模块一览

### 提速与配额优化

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效方式 |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-fast`](modules/upstream/agy-fast.md)** | `上游拉取` · [INK-Q/agy-fast](https://github.com/INK-Q/agy-fast) (MIT) | **5 个本地批处理 Eager MCP 工具**（`batch_search`、`apply_edits`、`read_slices`、`quick_outline`、`run_checks`）+ `<50ms` `SessionStart` 工作区快照 Hook，显著降低交互延迟与配额消耗 | Node.js ≥ 20 | 零客户端侵入 · 新开会话生效 |

### 精选专业工作流 Skills

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效方式 |
| :--- | :---: | :--- | :---: | :---: |
| **[`literature-review`](modules/skills/literature-review/SKILL.md)** | `内置收录` (MIT) | 忠实于原文的**离线 HTML 文献汇报生成器**（纯 Python 标准库）：绿色正文引用、逐处证据侧栏、可放大原图、底稿逐行高亮对照 | Python ≥ 3.10 | 零客户端侵入 · 新开会话生效 |
| **[`apple-design`](modules/skills/apple-design/SKILL.md)** | `内置收录` · [emilkowalski/skills](https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md) (MIT) | Apple WWDC **流体交互与物理动效设计规范**（可中断弹簧参数、阻尼/响应值、速度交接、动量投射、无障碍降级与光学字距排版）。完整保留原始 [`LICENSE`](modules/skills/apple-design/LICENSE) 与上游出处 [`UPSTREAM.md`](modules/skills/apple-design/UPSTREAM.md) | 无 | 零客户端侵入 · 新开会话生效 |
| **[`visual-explainer`](modules/upstream/visual-explainer.md)** | `上游拉取` · [nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) (MIT) | 自包含 **HTML 视觉图解生成器**：系统架构图、Diff/Plan 评审页、对比矩阵、幻灯片与交互式动画解说 | Git · Node.js ≥ 20 | 零客户端侵入 · 新开会话生效 |

### 桌面端体验增强（按需可选）

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效方式 |
| :--- | :---: | :--- | :---: | :---: |
| **[`antigravity-context-viewer`](modules/upstream/antigravity-context-viewer.md)** | `上游拉取` · [elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) (MIT) | Antigravity 桌面端**上下文窗口实时监控**、模型额度圆环、生成速度追踪、历史热力图，以及可选简体中文界面汉化 | Git · Node.js ≥ 22.4 | 桌面端 ASAR 补丁（Win/Linux）或免改盘 CDP `watch`（macOS）· 需手动重启 |

### 网络稳定性（按需可选 · 仅在挂代理频繁断流时使用）

| 模块 | 来源与协议 | 核心能力 | 前置依赖 | 侵入度 / 生效方式 |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-net-guardian`](modules/network/agy-net-guardian/GUIDE.md)** | `内置收录` (MIT) | 解决挂代理时的 **`Agent execution terminated due to error`**。为 Antigravity 单独建一个覆盖订阅**全部节点**的代理组，并配一个守护进程：用**真实的认证 + 推理端点**探测节点、读取 `language_server.log` 反馈、实测哪些节点会切断空闲长连接、秒级故障切换。**与订阅无关**（不保存任何节点名或凭据），换机场也能自适应。面向 agent 的诊断流程见 [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md) | Python ≥ 3.8 · mihomo 系代理客户端（Clash Verge Rev 全自动）· `deep-profile` 需 PyYAML | 修改客户端 merge 配置（自动备份）+ 用户级服务 · **需明确同意** · 目前仅 Linux 实测 |

---

## 安全与非侵入设计

- **不包含个人强偏好规则**：已剥离个人专属规则与本机私有路径，所有模块保持中立通用、即插即用。
- **不覆盖用户原有插件**：内置 Skill 安装在独立的 `made-in-heaven-skills` 插件目录下，不会与你现有的插件或规则发生冲突。
- **支持一键关闭与无损回滚**：任意模块均可在 Antigravity 的 **Customizations → Installed** 界面单独开关，或按 [`docs/troubleshooting.md`](docs/troubleshooting.md) 一键彻底清理。
- **严格遵守运行边界**：绝不在对话中强杀 Antigravity 客户端进程，也绝不篡改受系统保护的 `config.json`。
- **你的代理机密始终只属于你**：网络模块不会读取、打印、保存或上传订阅链接与节点凭据；[`tools/check-no-secrets.py`](tools/check-no-secrets.py) 会阻止它们（以及你的用户名和本机路径）进入任何一次提交——它会从**你自己的代理客户端配置**生成黑名单，再到仓库里逐字搜索。
- **网络改动必须先同意**：agent 必须先给出只读方案；每个被改动的文件都会先备份，应用前先用 `mihomo -t` 校验，`--uninstall` 可完整还原。

---

<details>
<summary><strong>仓库目录结构</strong></summary>

```text
made-in-heaven/
├── README.md                          # 英文主页面
├── README.zh-CN.md                    # 简体中文主页面（当前页）
├── AGENTS.md                          # 面向 Agent 的 5 阶段安全安装与校验协议
├── INSTALL.md                         # 跨平台手动安装参考手册
├── manifest.json                      # 机器可读的模块注册清单
├── THIRD_PARTY_NOTICES.md             # 第三方开源协议与致谢声明
├── assets/                            # 自适应深浅色模式的原创 SVG Banner 与架构图
├── modules/
│   ├── skills/
│   │   ├── literature-review/         # 离线 HTML 文献汇报生成器
│   │   └── apple-design/              # 流体 UI 设计 Skill + 保留的原 MIT 证书与上游路径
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
<summary><strong>手动安装、推荐桌面端设置与排错指南</strong></summary>

- **跨平台手动安装指南（Linux / macOS / Windows）**：[`INSTALL.md`](INSTALL.md)
- **Antigravity 桌面端与 CLI 推荐体验设置**：[`docs/app-settings-guide.md`](docs/app-settings-guide.md)
- **常见问题与一键回滚说明**：[`docs/troubleshooting.md`](docs/troubleshooting.md)
- **面向 agent 的网络排障工作流（代理 / 频繁断流）**：[`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md)

</details>

---

## 开源协议与致谢

本仓库基于 **[MIT License](LICENSE)** 开源。所引用的第三方上游项目与再分发 Skill 均完整保留其原始开源协议、版权声明与仓库出处，详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
