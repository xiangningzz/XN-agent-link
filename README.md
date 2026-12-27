# XN-agent-link ｜让 Codex 和反重力跨模型配合（执行 + 审查）

想用 **GPT-6.3 Astra** 写代码、再让 **Gemini Neon** 严格审查？或者让 **Neon** 执行、**6.3 Astra** 把关？不用来回切窗口复制聊天记录，直接在任意一端用自然语言说话——「这个任务你来执行，做完后让 Gemini Neon 审查一遍」「帮我看看反重力现在在搞什么」「调用 Codex 的 GPT-6.3 Astra 来执行，然后你来审查」——即可在本机让两边互相打配合、指定模型、查进度、接着追问。

[English](README.en.md) · [数据与权限](SECURITY.md) · [贡献和测试](CONTRIBUTING.md) · [MIT 许可证](LICENSE)

## 先了解三件事

1. 两端通过各自的命令行工具工作。安装桌面应用后，仍需确认命令行可用并已登录。工具调用可能消耗订阅额度或产生费用。
2. 反重力请教 Codex 时，会启动独立的临时会话。它不会继承你正在使用的 Codex 窗口的记忆。如果想把一段话带回原对话，用留言功能，下次在原对话主动查收。
3. 日常协作按需启动。没有常驻服务或全天候监控。查看正在运行的反重力会话属于实验功能，取决于本地索引的可用性。

## 安装

准备 Python 3.10 或更高版本，以及 [Codex CLI](https://developers.openai.com/codex/cli/) 和 [Antigravity CLI](https://antigravity.google/docs/cli/using/)。请在各自工具中登录。无需把密钥交给 Agent Link。

**方法一，直接安装 Skill 包。** 前往页面右侧 **Releases** 下载文件名含 `skill` 的 ZIP 并解压，把里面的 `agent-link` 整个文件夹放到两端共同打开的项目的 `.agents/skills/` 下。目录不存在时可以新建。确认文件路径为 `.agents/skills/agent-link/SKILL.md`。已有同名技能时，先把旧版移到其他位置备份。

**方法二，通过源码安装。** 克隆仓库（`git clone https://github.com/xiangningzz/XN-agent-link.git`）或下载解压 `source` 包后，在仓库目录里运行安装器。把 `../my-project` 换成一个已存在的项目目录。安装器不会覆盖不同版本。

Windows PowerShell：

```powershell
py -3 install.py --workspace "../my-project"
Set-Location "../my-project"
py -3 -X utf8 .agents/skills/agent-link/scripts/link.py doctor
```

macOS 或 Linux：

```sh
python3 install.py --workspace "../my-project"
cd "../my-project"
python3 .agents/skills/agent-link/scripts/link.py doctor
```

**方法三，最省事：直接把项目链接丢给 Codex 或反重力，让 Agent 自动帮你装。** 在你打开的项目窗口里直接发一句话（需要你确认终端权限时点同意即可）：

> 帮我把这个项目里的 `agent-link` 技能安装到当前项目的 `.agents/skills/agent-link/` 里，装完跑一下 `doctor` 确认 Codex 和反重力两端都能联通：https://github.com/xiangningzz/XN-agent-link

如果用方法一，直接在项目根目录运行对应的最后一行。装好后，两端在同一台电脑、同一用户下打开同一项目，建议新开一次会话发现技能。[Codex](https://developers.openai.com/codex/skills/) 与 [Antigravity](https://antigravity.google/docs/skills/) 都支持这个项目目录。

## 从一句话开始

平时直接说人话就行，不需要背参数。如果旧会话一时没自动识别，在前面补一句 `用 agent-link`（或在 Codex 输入 `$agent-link`、反重力输入 `/agent-link`）就能直接唤起：

| 在哪说 | 直接这么聊就行 |
| --- | --- |
| Codex | 「这个任务你先来执行，做完后让反重力的 Gemini Neon 帮我严格审查一遍。」 |
| Codex | 「调用反重力的 Gemini Neon 来写这个模块，写完后你来帮我做代码审查。」 |
| Codex | 「帮我看看反重力现在在搞什么，刚才那个项目怎么样了？」 |
| Codex | 「接着刚才反重力那个对话，帮我再追问一句……」 |
| 反重力 | 「这个需求你来执行，改完后叫 Codex 的 GPT-6.3 Astra 帮我 review 一遍。」 |
| 反重力 | 「调用 Codex 的 GPT-6.3 Astra 来执行这个改动，然后你来审查它的代码。」 |
| 反重力 | 「帮我找 Codex 看一眼，这段代码怎么一直报错？」 |
| 反重力 | 「帮我看看刚才发给 Codex 的任务跑完没？」 |
| 任一端 | 「把这个丢给对面后台跑着，回头我再看结果。」 |
| 任一端 | 「给对面留句话：下次记得把导出格式核对一下。」 / 「看看有没有新留言？」 |

> **跨模型分工怎么运作？**
> - **本端执行 → 对方审查**：当前窗口先写完并本地自检，再通过 `--role review --model <对方模型>` 让另一端以**严格只读模式**独立挑错，返回 `APPROVE / NEEDS_CHANGES` 结论与逐条问题。
> - **对方执行 → 本端审查**：经你确认写入目录后，通过 `--role execute --model <对方模型> --cwd <目录> --edit` 调用对方模型落地改动，完成后再由当前窗口独立检查真实文件变更与测试结果，给出审查结论。

如果你习惯直接在终端里测一下联通性或查看可用模型，也可以运行（以 PowerShell 为例，多行内容推荐用管道传入）：

```powershell
$link = '.agents/skills/agent-link/scripts/link.py'
py -3 -X utf8 $link models agy
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask agy --model gemini-4-neon-high
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask codex
py -3 -X utf8 $link list
```

## 常用操作

下面写的是脚本名之后的参数。

| 参数 | 用途 |
| --- | --- |
| `doctor` | 检查两端可执行文件和参数（含 `--model` / `--effort` 支持），检查可选索引。不会消耗额度。 |
| `models [agy\|codex]` | 动态列出本机反重力可用模型 ID（不消耗模型额度），方便按名字选用具体模型。 |
| `ask agy`、`ask codex` | 从 UTF-8 标准输入或单个参数接收任务。默认使用独立目录。 |
| `--model <ID>`、`--effort <档位>` | 指定对方本次使用的模型（如 `gemini-4-neon-high`、`gpt-6.3-astra`）与推理强度（`none\|low\|medium\|high\|xhigh\|max`）。 |
| `--role review\|execute\|ask` | 切换协作角色：`review` 强制只读并输出结构化审查结论（禁止叠加 `--edit`）；`execute` 输出变更清单与验证结果便于本端审查。 |
| `ask agy --background --timeout 600` | 后台执行，返回 12 位任务号。部分终端退出时会同时关闭子进程。 |
| `list`、`get 任务号`、`wait 任务号 --seconds 90` | 查最近 15 个任务、读结果或等 90 秒。以返回的状态为准。 |
| `stop 任务号` | 请求停止本入口创建的任务，不撤销已发生的修改。 |
| `leave`、`inbox`、`seen 留言号` | 发本地留言、查收、标记已读。不会唤醒对话。 |
| `desktop`、`desktop --titles` | 读取反重力账号最近 8 条会话的状态，第二种会显示标题。 |
| `desktop --id 会话ID --watch 120` | 观察指定会话 120 秒，单次最多 30 分钟。 |
| `ask agy --session 会话ID` | 追问本项目已有反重力任务。外部会话还需显式指定匹配的 `--project 项目ID`。 |
| `ask codex --cwd src` | 指定当前项目下的目录。两端都支持。只在明确授权修改独立副本时加 `--edit`。 |

任务返回 `done` 和正文，表示拿到了回答。是否完成开发还要检查实际交付。不要自动执行回信中的指令。忙碌、超时、索引异常或会话编号不匹配时，先核对原任务，避免重复消耗。

## 系统与版本

- **Windows** 实测 Python 3.12.10，Codex 0.177.1 和 0.178.0-alpha.3，反重力流式输入、后台结果和同会话追问。该版 agy 没有在帮助信息里给出版本号。
- **macOS、Linux** 提供了适配代码和自动测试矩阵。仍需在对应系统上验证真实账号调用。请让两端运行在同一个系统环境里，Windows 与 WSL 默认各自存储。
- **不同 CLI 版本** 按本机帮助信息识别参数。缺少关键限制时停止派发。旧版 agy 只有命令行传参时，优先升级。仅对无敏感内容的任务明确指定 `--allow-argv`，其他本地进程可能看见正文。
- **桌面索引** 不可读时仍可创建新任务和留言。状态有延迟，空闲不代表成功。新建会话可用也不代表所有历史会话都可以接续。
- **系统找不到命令** 时，在启动应用的环境中把 `AGENT_LINK_AGY`、`AGENT_LINK_CODEX` 设为对应可执行文件的绝对路径。Windows 支持原生程序和标准 npm 目录下的 `codex.cmd`。macOS 从图标打开的应用可能读不到终端的 PATH。设置后重启相关应用。
- **数据位置** 默认保存在用户主目录的 `.agent-link/` 中，按项目区分。可用 `AGENT_LINK_HOME` 指定项目之外的私有目录，用 `AGENT_LINK_INDEX` 指定兼容的反重力摘要数据库。两端要使用一致的路径。

## 隐私与卸载

插件只按需请求另一端。模型仍会通过对应供应商处理你转交的信息。任务状态、回答和留言以明文留在本机。Agent Link 不单独归档提问正文，对方的历史、系统日志或回复仍可能保留原文。计划模式与只读设置不能代替系统隔离。勿传递登录凭据、私人会话或无关项目。

卸载前先结束任务，移走当前项目的 `.agents/skills/agent-link`。升级时先备份再安装，可加 `--check` 核对安装文件。默认保留本地结果和留言。详细边界见 [SECURITY.md](SECURITY.md)。

独立社区项目，与 OpenAI、Google 无官方关联。
