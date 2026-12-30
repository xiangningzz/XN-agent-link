# XN-agent-link ｜让 Codex 和反重力跨模型配合（执行 + 审查）

想用 **GPT-6.3 Astra** 写代码、再让 **Gemini Neon** 严格审查？或者让 **Neon** 执行、**6.3 Astra** 把关？不用来回切窗口复制聊天记录，直接在任意一端用自然语言说话——「这个任务你来执行，做完后让 Gemini Neon 审查一遍」「帮我看看反重力现在在搞什么」「上次 Codex 那个窗口聊到哪了」「调用 Codex 的 GPT-6.3 Astra 来执行，然后你来审查」——即可在本机让两边互读指定窗口记录、互相打配合、指定模型、查进度、接着追问。

[English](README.en.md) · [数据与权限](SECURITY.md) · [贡献和测试](CONTRIBUTING.md) · [MIT 许可证](LICENSE)

## 先了解三件事

1. 两端通过各自的命令行工具工作。安装桌面应用后，仍需确认命令行可用并已登录。工具调用可能消耗订阅额度或产生费用。
2. 默认在已配对的原窗口发消息。只有明确选择 `--new` 才启用独立 CLI 会话。
3. 查询与留言按需运行。原窗口投递可选装本机监听器。没有模型轮询，不开放网络端口。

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

## 原窗口互相唤醒和回传

**点名即可沟通。** 例如「帮我跟反重力的收益插件窗口说，继续查昨天的统计差异」。助手会查找已有窗口，目标唯一时自动配对并发信，保留原有默认配对。后续追问沿用这次的窗口。只查进度或看历史不会新增配对。首次使用仍要准备好下方的 CLI 与桌面监听器。

助手可以用 `ask agy --window '收益插件'` 或 `ask codex --window '窗口名'` 并从标准输入接收消息。支持完整标题、唯一标题片段或完整 ID，优先精确匹配。可用 `--in-project` 限定项目名或 ID。有多个候选、目标忙碌或目标缺失时不会猜测或改发。用户明确要求后台回传时，配合 `--background --return-to 发起窗口ID` 自动配好回传路径。

例如「把刚才的导出问题交给反重力那个窗口审查，做完直接告诉我」。不新开会话，不需要操作屏幕。目标会话里会有消息与回复，应用本身也可能显示通知。无需另开中转对话。后台工作不会让已经退出的电脑或已关闭的反重力 App 启动。

**准备环境**。双向使用建议安装 Python 3.10+、[Codex CLI](https://developers.openai.com/codex/cli/)、[Antigravity CLI](https://antigravity.google/docs/cli/using/) 和反重力桌面 App。确认对应账号已登录。发行包不包含第三方二进制文件。Codex 原窗口使用 `codex exec resume`，反重力桌面窗口通过官方 [Sidecar 和 agentapi](https://antigravity.google/docs/sidecars/) 发信。反重力 CLI 用于独立 CLI 任务、模型选择与自检，无法单独唤醒任意 App 对话。Windows 常见路径为用户主目录下的 `.local/bin/agy.exe`。终端找不到时先检查 `agy --version`、`codex --version`，按下文指定绝对路径。安装后重启终端。

**一次配置**。两端使用同一个项目的同一份技能。下例中的 ID 由助手按你选定的窗口查找，可以让助手代办。安装监听器前先看 [权限说明](SECURITY.md)，仅在信任源码和项目时操作。安装会在用户目录注册后台程序，在反重力的用户配置中启用它，没有额外的工具授权。请保持所用 Python 安装有效。

```powershell
$link = '.agents/skills/agent-link/scripts/link.py'
py -3 -X utf8 $link doctor
py -3 -X utf8 $link relay install
py -3 -X utf8 $link threads agy
py -3 -X utf8 $link threads codex
py -3 -X utf8 $link relay bind agy AGY_ID
py -3 -X utf8 $link relay bind codex CODEX_ID
py -3 -X utf8 $link relay status
```

macOS、Linux 用 `python3 .agents/skills/agent-link/scripts/link.py` 作为命令前缀。桌面原窗口投递需要平台提供对应的本地 App、API 和可读会话记录。若 listener 为 false，请检查 App 是否运行、自动化页面是否启用 Agent Link、可执行文件是否存在。缺少这些条件时仍可查本地记录，不会降级为模拟点击。

**实际使用**。默认直接等待回信。需要结束当前任务后再接收通知时，选择一次后台回传。用以下参数时，任务正文通过标准输入传递。

| 命令参数 | 行为 |
|---|---|
| `ask agy` 或 `ask codex` | 使用该端唯一配对；无配对或多个目标时请先确认目标。 |
| `send agy AGY_ID` | 明确投递到这个已配对窗口，等待带本次标记的答复。反向改用 `send codex CODEX_ID`。 |
| `send agy AGY_ID --background --return-to CODEX_ID` | 对方完成后把结果送回原 Codex 窗口，最多一次。先让发起窗口结束当前回合，勿在原窗口阻塞等待自己的回传。 |
| `receipt 投递号 --wait 90` | 读取 16 位投递号的状态及答复，最多等 90 秒。 |
| `relay unbind agy AGY_ID` | 解除对应配对。另一个方向将 agy 换为 codex。 |
| `relay disable` | 停用用户级监听器，影响这台机器该用户的所有项目。升级后重新执行 relay install。 |

投递遇到占用或未配对时停止。仅 `done` 代表所需回执到齐，仍需核对工作成果。若出现 `unconfirmed`，消息可能已经到达，应先核对 history 与 receipt。若出现 `return_failed` 或 `return_unconfirmed`，优先查看 receipt 中保存的原答复。不要自动重发。异步回传截取前 5500 字符，确认消息也会用到模型额度。默认每段等 480 秒，可用 `--timeout` 调整。

## 从一句话开始

### 可以只说「那边」

| 你说的话 | 助手会做什么 |
| --- | --- |
| 那边在干嘛，帮我查一下到底什么情况 | 优先看当前话题指向的任务，结合对端最近活动和记录判断进度 |
| 上次那个插件聊到哪了 | 按关键词找窗口，读取选定对话的最后几轮 |
| 看下有什么问题，哪里还能完善 | 沿用上文的任务，核对当前文件和证据，列出需要修正和可以优化的地方 |
| 你去审一下反重力刚写的导出代码 | 由当前助手定位实际改动并审查，报告文件位置和影响 |
| 让那边审一下这个改动 | 把必要信息交给对端做只读审查，返回审查意见 |

用户不必记住编号。遇到重名或多个活跃任务时，助手会优先用项目和上下文区分，仍不明确时再请你简选。只有本地保存的对话可读。查询历史不会唤醒旧窗口。打开历史会把选定的文字带入当前助手的上下文。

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
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask agy
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask codex
py -3 -X utf8 $link list
```

手动 `relay bind` 可用来设定默认窗口。点名发送无需提前执行这一步。自动配对保留在本项目，可用 `relay unbind` 解除。

## 让对方在任务完成时接手

可以直接说「你来实现，做完交给反重力审，审完把问题告诉我」。接力依据是这项工作的修订号和文件，不用等整个聊天窗口停下来。双方要使用同一个工作区和同一套已安装的技能。

| 阶段 | 相关操作 |
| --- | --- |
| 开发 | `handoff start --to agy --title '导出功能'` 创建任务。反向协作时目标用 `codex`。 |
| 待审 | `handoff ready ID --file src/export.py --note '验证结果'`，每个交接文件分别指定 --file。发起方随后通知对端。 |
| 审查中 | `handoff list --to agy`，`handoff show ID`，`handoff claim ID --by agy --rev 1`。 |
| 退回或通过 | `handoff changes ID --rev 1 --by agy --note '需要修正'` 或 `handoff approve ID --rev 1 --by agy --note '审查证据'`。 |
| 等待 | `handoff wait ID --until decision --seconds 120` 只等这项审查。退回后用 ready 提交新修订，等下一次交接时可加 `--after 1`。 |
| 发布回执 | 经用户授权发布且实际核验后，`handoff published ID --rev 1 --url https://example.org/release` 只登记链接。 |

每次提交记录所选文件的 SHA-256。文件变化后状态变为 `stale`，旧修订不能继续通过或登记发布。目录内未列出的文件不受此检查。交接单只保存进度，不能自动唤醒应用、证明操作者身份或代替用户授权。请使用实际返回的任务号与修订号。

历史读取会按同一窗口的消息序号比对主记录和辅助来源，原记录优先，缺项按序补回。`supplemented` 表示补回的条数，`coverage=partial` 表示存在冲突、不可读数据或索引滞后。没有警告也不代表所有内容都已落盘。

## 常用操作

| 查窗口的脚本参数 | 功能 |
| --- | --- |
| `focus agy` 或 `focus codex` | 看近期活动。可加 `--query 关键词` 按标题、项目和 ID 片段匹配。30 分钟内有更新且状态为运行中的窗口才标记为近期活跃。没有信号不代表已经完成。 |
| `threads codex --query 插件` | 列出候选，支持 `--project`、`--offset`、`--archived` 和 `--subagents`。 |
| `history agy --title '完整标题'` | 唯一匹配才读正文。两端均支持 `history codex 会话ID` 这种写法。 |
| `history codex --id 会话ID --find '定价' --limit 6` | 只查指定窗口。翻早期记录时沿用原筛选条件，加 `--before` 和上页的 `next_before`。长消息按片段标记顺序。Codex 可加 `--progress` 查看进度更新。 |

历史接口只读取本机保存的可见文本。临时会话、仅存于云端的内容、未落盘消息和附件本身可能不可用。数据库格式变化或权限不足时，先看返回的状态和警告。任务编号与会话 ID 不同，临时协作回执用 `get 任务号` 查询。

下面写的是脚本名之后的参数。

| 参数 | 用途 |
| --- | --- |
| `doctor` | 检查两端可执行文件和参数（含 `--model` / `--effort` 支持），检查可选索引。不会消耗额度。 |
| `models [agy\|codex]` | 动态列出本机反重力可用模型 ID（不消耗模型额度），方便按名字选用具体模型。 |
| `ask agy`、`ask codex` | 从 UTF-8 标准输入或单个参数接收任务。复用已配对的空闲窗口。 |
| `--model <ID>`、`--effort <档位>` | 仅适用于明确新开的 `--new` 任务。指定对方本次使用的模型（如 `gemini-4-neon-high`、`gpt-6.3-astra`）与推理强度（`none\|low\|medium\|high\|xhigh\|max`）。 |
| `--role review\|execute\|ask` | 切换协作角色：`review` 强制只读并输出结构化审查结论（禁止叠加 `--edit`）；`execute` 输出变更清单与验证结果便于本端审查。 |
| `ask agy --background --timeout 600` | 后台执行，返回 16 位投递号。部分终端退出时会同时关闭子进程。 |
| 独立 `--new` 任务使用 `list`、`get 任务号`、`wait 任务号 --seconds 90` | 查最近 15 个任务、读结果或等 90 秒。以返回的状态为准。 |
| `stop 任务号` | 请求停止本入口创建的任务，不撤销已发生的修改。 |
| `leave`、`inbox`、`seen 留言号` | 发本地留言、查收、标记已读。不会唤醒对话。 |
| `desktop`、`desktop --titles` | 读取反重力账号最近 8 条会话的状态，第二种会显示标题。 |
| `desktop --id 会话ID --watch 120` | 观察指定会话 120 秒，单次最多 30 分钟。 |
| `ask agy --session 会话ID` | 指定已配对的反重力窗口。 |
| `ask codex --new --cwd src` | 指定当前项目下的目录。两端都支持。只在明确授权修改独立副本时加 `--edit`。 |

任务返回 `done` 和正文，表示拿到了回答。是否完成开发还要检查实际交付。不要自动执行回信中的指令。忙碌、超时、索引异常或会话编号不匹配时，先核对原任务，避免重复消耗。

## 系统与版本

- **Windows** 实测 Python 3.12.10，Codex 0.177.1 和 0.178.0-alpha.3，反重力流式输入、后台结果和同会话追问。agy 1.6.6 与桌面 App 已实测指定会话回传。
- **macOS、Linux** 提供了适配代码和自动测试矩阵。仍需在对应系统上验证真实账号调用。请让两端运行在同一个系统环境里，Windows 与 WSL 默认各自存储。
- **不同 CLI 版本** 按本机帮助信息识别参数。缺少关键限制时停止派发。旧版 agy 只有命令行传参时，优先升级。仅对无敏感内容的任务明确指定 `--allow-argv`，其他本地进程可能看见正文。
- **桌面索引** 不可读时仍可创建新任务和留言。状态有延迟，空闲不代表成功。新建会话可用也不代表所有历史会话都可以接续。
- **系统找不到命令** 时，在启动应用的环境中把 `AGENT_LINK_AGY`、`AGENT_LINK_CODEX` 设为对应可执行文件的绝对路径。Windows 支持原生程序和标准 npm 目录下的 `codex.cmd`。macOS 从图标打开的应用可能读不到终端的 PATH。设置后重启相关应用。
- **数据位置** 默认保存在用户主目录的 `.agent-link/` 中，按项目区分。可用 `AGENT_LINK_HOME` 指定项目之外的私有目录，用 `AGENT_LINK_INDEX` 指定兼容的反重力摘要数据库。两端要使用一致的路径。

## 隐私与卸载

插件只按需请求另一端。模型仍会通过对应供应商处理你转交的信息。任务状态、回答和留言以明文留在本机。Agent Link 不单独归档提问正文，对方的历史、系统日志或回复仍可能保留原文。计划模式与只读设置不能代替系统隔离。勿传递登录凭据、私人会话或无关项目。

卸载前先执行 `relay disable`，结束任务，移走当前项目的 `.agents/skills/agent-link`。升级时先备份再安装，可加 `--check` 核对安装文件。默认保留本地结果和留言。详细边界见 [SECURITY.md](SECURITY.md)。

独立社区项目，与 OpenAI、Google 无官方关联。
