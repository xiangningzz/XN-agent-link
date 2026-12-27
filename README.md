# XN-agent-link ｜让 Codex 和反重力互相配合

在 Codex 里说「让反重力独立检查这段代码」，或者在 Antigravity 里说「让 Codex 检查这个方案有没有遗漏」。你可以拿到对方的回答、查看进度，并接着追问。

[English](README.en.md) · [数据与权限](SECURITY.md) · [贡献和测试](CONTRIBUTING.md) · [MIT 许可证](LICENSE)

## 先了解三件事

1. 两端通过各自的命令行工具工作。安装桌面应用后，仍需确认命令行可用并已登录。工具调用可能消耗订阅额度或产生费用。
2. 反重力请教 Codex 时，会启动独立的临时会话。它不会继承你正在使用的 Codex 窗口的记忆。如果想把一段话带回原对话，用留言功能，下次在原对话主动查收。
3. 日常协作按需启动。没有常驻服务或全天候监控。查看正在运行的反重力会话属于实验功能，取决于本地索引的可用性。

## 安装

准备 Python 3.10 或更高版本，以及 [Codex CLI](https://developers.openai.com/codex/cli/) 和 [Antigravity CLI](https://antigravity.google/docs/cli/using/)。请在各自工具中登录。无需把密钥交给 Agent Link。

**方法一，直接安装 Skill 包（推荐）。** 前往页面右侧 **Releases** 下载文件名含 `skill` 的 ZIP 并解压，把里面的 `agent-link` 整个文件夹放到两端共同打开的项目的 `.agents/skills/` 下。目录不存在时可以新建。确认文件路径为 `.agents/skills/agent-link/SKILL.md`。已有同名技能时，先把旧版移到其他位置备份。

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

如果用方法一，直接在项目根目录运行对应的最后一行。两端在同一台电脑、同一用户下打开同一项目，建议新开一次会话发现技能。[Codex](https://developers.openai.com/codex/skills/) 与 [Antigravity](https://antigravity.google/docs/skills/) 都支持这个项目目录。

## 从一句话开始

| 在哪说 | 可以直接这样说 |
| --- | --- |
| Codex | 用 $agent-link 让反重力复核下面这段代码，只发我贴出的片段。 |
| 反重力 | /agent-link 请 Codex 独立分析这次报错，给出两条排查建议。 |
| 任一端 | 帮我发个后台任务，给我编号。我稍后再看结果。 |
| Codex | 监控刚才指定的反重力会话两分钟，告诉我状态变化。 |
| 反重力 | 用 agent-link 留言，下一轮需要复核导出格式。 |
| 原对话 | 用 agent-link 查收本项目新留言，告诉我还有哪些问题。 |

你也可以在本地运行命令。下列示例使用 PowerShell。多行或敏感内容不要拼进命令行，建议只传必要的脱敏信息。

```powershell
$link = '.agents/skills/agent-link/scripts/link.py'
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask agy
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask codex
py -3 -X utf8 $link list
```

## 常用操作

下面写的是脚本名之后的参数。

| 参数 | 用途 |
| --- | --- |
| `doctor` | 检查两端可执行文件和参数，检查可选索引。不会发送模型提问。 |
| `ask agy`、`ask codex` | 从 UTF-8 标准输入或单个参数接收任务。默认使用独立目录。 |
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
