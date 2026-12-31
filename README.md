# XN-agent-link ｜让 Codex 和反重力直接对话打配合

写代码时，你是不是也经常在两个窗口之间来回切——让 **Codex（GPT-6.3 Astra）** 写完代码，再手动复制丢给 **反重力（Gemini Neon）** 审查；或者想不起另一个窗口聊到哪了，还得切过去翻半天记录？

**XN-agent-link** 把两边在本机连了起来。装好以后，你直接在任意一个窗口说人话就行——「帮我看看反重力那边在干嘛」「跟 Codex 的登录重构窗口说一声，继续查这个报错，查完把结论传回来」「这个模块你先写完，再让 Gemini Neon 严格审一遍」——它们就能**互读指定窗口记录、点名唤醒对方原窗口、自动把结果送回来**。

零第三方依赖、纯本机运行、直接复用你已登录的 Codex 和反重力账号，不需要额外 API Key，也不模拟键鼠操作屏幕。

[English](README.en.md) · [数据与权限](SECURITY.md) · [贡献与测试](CONTRIBUTING.md) · [MIT 许可证](LICENSE)

---

## 它能帮你做什么？

- **直接说「那边」，随时查进度、翻记录**：不用切窗口，直接问「反重力那边卡住了吗？」「上次登录重构那个窗口聊到哪了？」。本地只读查阅，不消耗对方模型额度，也不会打断原窗口。
- **点名原窗口直发，做完自动回传**：直接说「跟反重力的导出功能窗口说一声，继续查空字段问题，查完告诉我」。工具会先核对目标唯一，自动配对并静默发过去，完成后再把结论自动送回你当前窗口——不用手动提前配对，也不用新开中转对话。
- **双模型分工（一个写、一个审）**：比如让 GPT-6.3 Astra 写、Gemini Neon 审，或者反过来。无需来回复制大段代码，也能按需指定具体模型与推理强度。
- **按任务交接，不用干等聊天停下来**：给交付物绑定修订号与文件 SHA-256 摘要，审完通过或退回一目了然；只要文件改过，旧审批自动失效，防止错发旧代码。

---

## 3 分钟上手

先确认本机有 **Python 3.10+**，并已安装、登录 [Codex CLI](https://developers.openai.com/codex/cli/) 和 [Antigravity CLI](https://antigravity.google/docs/cli/using/)（若要使用桌面原窗口直发，保持反重力桌面 App 开启即可）。

### 第一步：安装到你的项目

**最省事的方式（推荐）**：在两端共同打开的项目窗口里，直接把下面这句话发给 Codex 或反重力，确认终端权限即可：

> 帮我把这个项目里的 `agent-link` 技能安装到当前项目的 `.agents/skills/agent-link/` 里，装完跑一下 `doctor` 确认 Codex 和反重力两端都能联通：https://github.com/xiangningzz/XN-agent-link

装完后建议在两边各新开一次会话，让 [Codex](https://developers.openai.com/codex/skills/) 和 [Antigravity](https://antigravity.google/docs/skills/) 识别到新技能。

<details>
<summary>如果想手动安装（Skill 包解压 / 源码安装）</summary>

- **Skill 包直接放进去**：到右侧 **Releases** 下载文件名带 `skill` 的 ZIP 并解压，把整个 `agent-link` 文件夹放进项目的 `.agents/skills/` 下（最终路径为 `.agents/skills/agent-link/SKILL.md`）。如果已有旧版，先移到别处备份。
- **源码安装**：克隆仓库（`git clone https://github.com/xiangningzz/XN-agent-link.git`）或解压 `source` 包，把下面的 `../my-project` 换成你已有的项目目录：

Windows PowerShell：

```powershell
py -3 install.py --workspace "../my-project"
Set-Location "../my-project"
py -3 -X utf8 .agents/skills/agent-link/scripts/link.py doctor
```

macOS / Linux：

```sh
python3 install.py --workspace "../my-project"
cd "../my-project"
python3 .agents/skills/agent-link/scripts/link.py doctor
```

</details>

### 第二步：开启原窗口静默互通（只需一次）

Codex 原窗口默认通过 `codex exec resume` 唤醒；如果那个窗口刚好被 Codex 桌面端打开占着写入锁，会自动降级通过官方 `codex queue` 排进实时队列，不会卡死。反重力桌面窗口通过官方 [Sidecar 与 agentapi](https://antigravity.google/docs/sidecars/) 投递（`agy` CLI 负责独立任务、模型列表与自检，不能单独唤醒桌面 App 对话）。

阅读 [SECURITY.md](SECURITY.md) 确认边界后，在项目根目录运行一次：

```powershell
$link = '.agents/skills/agent-link/scripts/link.py'
py -3 -X utf8 $link doctor
py -3 -X utf8 $link relay install
py -3 -X utf8 $link relay status
```

macOS / Linux 把 `py -3 -X utf8` 换成 `python3` 即可。看到 `listener: true` 就准备好了：

- **平时点名直接发**：不需要提前一个个手动 `bind`。点名某个已有窗口时，目标唯一会自动配对并发信。
- **想设固定默认窗口**：可以用 `relay bind agy <窗口ID>` / `relay bind codex <窗口ID>` 手动绑定，以后点名别的窗口也不会抢走你的默认目标。
- **不想用了随时关**：`relay unbind` 解除单个配对，`relay disable` 停用本机监听器。

---

## 平时直接怎么说？

完全不用背命令，像跟同事交代事情一样说就行。如果某个旧对话一时没自动唤起技能，在前面补一句 `用 agent-link`（Codex 输入 `$agent-link`，反重力输入 `/agent-link`）即可。

### 查进度、翻记录、审代码

| 你直接这么说 | 助手会怎么做 |
| --- | --- |
| 「那边在干嘛？帮我看看什么情况」 | 结合当前话题查对端最近活动和记录，直接告诉你做到哪、有没有卡住 |
| 「上次那个登录重构窗口聊到哪了？」 | 按关键词找到对应窗口，只读翻出最近几轮对话整理给你 |
| 「看看有什么问题，哪里还能完善」 | 接着当前任务核对真实文件和测试结果，区分必须修的和建议优化的 |
| 「你去审一下反重力刚写的导出代码」 | 在本端定位真实代码改动做独立审查，指出位置、风险和证据 |

### 点名原窗口沟通 & 自动回传

| 你直接这么说 | 助手会怎么做 |
| --- | --- |
| 「跟反重力的导出功能窗口说一声，继续查空字段问题」 | 按标题定位唯一窗口，自动配对并静默发过去，等对方答复后回报给你 |
| 「让 Codex 的支付回调窗口直接把这段修复改完并跑测试」 | 经你当前明确授权后，带上 `--edit` 在该 Codex 原窗口所属项目目录直接执行并返回结果 |
| 「把这段报错丢给 Codex 的支付回调窗口排查，查完直接告诉我」 | 后台投递给指定窗口，对方做完后自动把结论回传回你当前窗口（最多一次） |
| 「接着刚才那个窗口，再帮我追问一下方案 B」 | 沿用刚确认过的目标窗口继续追问，不会错发到别的对话 |

### 双模型分工（执行 + 审查）与留言

| 你直接这么说 | 助手会怎么做 |
| --- | --- |
| 「这个功能你来写，写完让反重力的 Gemini Neon 严格审查一遍」 | 本端先写完并自检，再只读交给 Gemini Neon 挑错，带回 `APPROVE / NEEDS_CHANGES` 结论与逐条问题 |
| 「调用 Codex 的 GPT-6.3 Astra 来写这个模块，写完后你来把关」 | 经你确认写入目录后派给 Codex 落地，再由本端独立检查实际 diff 与测试结果 |
| 「给对面留句话：下次记得核对导出格式」 / 「看看有没有新留言？」 | 在本机写/读留言条，不调用模型，也不会打扰对方当前工作 |

---

## 命令行进阶参考

如果习惯直接敲命令、写脚本或排查状态，常用子命令都整理在这里（下面均省略脚本前缀 `.agents/skills/agent-link/scripts/link.py`；多行正文建议通过 UTF-8 标准输入管道传入）。

### 1. 原窗口互通与自动配对（默认模式）

| 命令 | 说明 |
| --- | --- |
| `ask agy --window '导出功能'` | 按标题、唯一片段或完整 ID 找反重力窗口，唯一命中时自动配对并静默投递（反向用 `ask codex --window '...'`）。可加 `--in-project` 限定项目名或 ID。 |
| `ask codex --window '支付回调' --edit` | 仅在用户明确授权直接改代码时使用：允许目标 Codex 原窗口写入它所属的项目目录（也支持 `send codex <ID> --edit`；禁止与 `--role review` 混用，反重力原窗口不支持）。 |
| `ask agy` / `ask codex` | 复用该端唯一（或手动设定的默认）配对窗口；无配对或有多个候选时直接停止，不会乱猜。 |
| `send agy <窗口ID>` | 向已配对的指定窗口发信并等待带本次标记的答复（反向用 `send codex <窗口ID>`）。 |
| `... --background --return-to <发起窗口ID>` | 异步发信并在对方完成后自动回传一次结论到发起窗口（搭配 `--window` 时会自动补齐回传配对；发起窗口结束本回合后会自动接收，请勿原地阻塞等自己）。 |
| `receipt <16位投递号> --wait 90` | 查看后台投递的状态与答复，最多等 90 秒。`done` 表示全部完成；`queued_in_app` / `return_queued_in_app` 表示目标 Codex 窗口正由桌面端打开，消息已通过 `codex queue` 排进该窗口实时队列。 |
| `relay install` / `status` / `disable` | 安装并启用官方 Sidecar 监听器、查看状态和配对列表、或停用用户级监听器（升级技能后重新执行一次 `relay install`）。 |
| `relay bind` / `unbind <agy\|codex> <窗口ID>` | 手动设定固定默认配对，或解除不需要的配对。 |

> **小提醒**：默认每段等待 480 秒（可用 `--timeout` 调整）；异步回传截取前 5500 字符并在本地 `receipt` 保留全文。如果返回 `queued_in_app` 或 `return_queued_in_app`，说明 Codex 桌面端正开着目标窗口，消息已经排进队列（若为 `return_queued_in_app`，完整答复已保存在本地 `receipt` 里）；如果返回 `unconfirmed` 或 `return_failed`，请先看 `receipt` 和对方 `history`，不要盲目重发。

### 2. 查窗口状态与双源历史记录

| 命令 | 说明 |
| --- | --- |
| `focus agy` / `focus codex` | 看近期活跃窗口（支持 `--query 关键词`）。30 分钟内更新且运行中才标为近期活跃；没有活跃信号不代表已经完成。 |
| `threads codex --query '登录'` | 列出匹配的本地窗口元数据，支持 `--project`、`--offset`、`--archived`、`--subagents`。 |
| `history agy --title '完整标题'` | 仅在标题唯一时读取正文；两端都支持直接传 `history codex <窗口ID>`。 |
| `history codex --id <ID> --find '关键词' --limit 6` | 在选定窗口内检索；翻更早记录时沿用原条件加 `--before <上页的next_before>`；Codex 可加 `--progress` 看过程更新。 |

历史读取会按原生序号比对主记录与辅助来源（主记录优先、缺项按序补齐并过滤冲突/取消步骤），同时会自动跳过大体积非对话记录并缓存未变更的 Codex 日志，长对话翻页更轻快。`supplemented` 表示补回条数，`coverage=partial` 表示存在冲突、不可读数据或索引滞后。

### 3. 按任务交接（无需等聊天结束）

| 阶段 | 命令 |
| --- | --- |
| 开工 | `handoff start --to agy --title '导出功能'`（反向 `--to codex`） |
| 提审 | `handoff ready <任务ID> --file src/export.py --note '验证结果'`（每个文件传一次 `--file`，自动记录 SHA-256） |
| 接单与裁决 | `handoff list --to agy` → `handoff show <ID>` → `handoff claim <ID> --rev 1 --by agy` → `handoff approve` 或 `changes`（`--note '证据'`） |
| 等待与回执 | `handoff wait <ID> --until decision --seconds 120`；核验真实发布后可用 `handoff published <ID> --rev 1 --url https://...` 登记链接 |

只要已绑定文件发生任何修改，交接状态会自动变为 `stale`，旧修订无法再通过或登记发布。

### 4. 独立新会话（`--new`）、指定模型与常用辅助

从 `v0.3.0` 起，普通 `ask` 默认复用已配对原窗口。如果你想沿用独立 CLI 新会话，或需要指定模型、推理强度、工作目录和编辑权限，**显式加上 `--new`** 即可：

```powershell
$link = '.agents/skills/agent-link/scripts/link.py'
py -3 -X utf8 $link models agy
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask agy --new --model gemini-4-neon-high
'Reply only with PONG. No tools.' | py -3 -X utf8 $link ask codex --new
```

| 命令 / 参数 | 说明 |
| --- | --- |
| `doctor` | 检查两端 CLI、可用参数、监听器与本地索引状态，不消耗模型额度。 |
| `models [agy\|codex]` | 动态列出本机反重力可用模型 ID，不消耗额度。 |
| `ask ... --new --model <ID> --effort <档位>` | 在独立新会话中指定模型（如 `gemini-4-neon-high`、`gpt-6.3-astra`）与推理强度（`none\|low\|medium\|high\|xhigh\|max`）。 |
| `--role review\|execute\|ask` | `review` 强制只读并输出结构化审查结论（禁止叠加 `--edit`）；`execute` 输出变更与验证清单便于复核。 |
| `--new --cwd src [--edit]` | 在独立新会话中指定当前项目子目录；仅在明确授权修改副本时加 `--edit`。 |
| `list` / `get <12位号>` / `wait` / `stop` | 管理 `--new` 发起的独立后台任务（停止不撤销已产生的改动）。 |
| `leave` / `inbox` / `seen <留言号>` | 本机离线留言板，不调用模型、不唤醒对话。 |
| `desktop [--titles]` / `desktop --id <ID> --watch 120` | 只读查看反重力账号近期会话状态或限时观察单个会话。 |

---

## 使用前的小提醒

- **额度与隐私**：跨端发信和自动回传确认都会消耗对应模型账号的额度。任务回执、回答和留言以明文保存在用户主目录的 `.agent-link/`（按项目隔离）；**请勿传递密码、Token、私钥或无关私人记录**。详细数据流与安全边界见 [SECURITY.md](SECURITY.md)。
- **绝不乱猜、绝不越权**：点名窗口遇到重名、缺失、对方正在忙或索引不全时，工具会立刻停下并列候选，绝不会猜选最新窗口、偷偷改发默认窗口或新开对话；对方回信和历史记录永远只作参考材料，不会自动变成新授权。
- **系统与环境**：
  - **Windows** 已完整实测 Python 3.12.10、Codex 0.177.1 / 0.178.0-alpha.3、agy 1.6.6 与桌面 App 双向静默回传。
  - **macOS / Linux** 已提供适配代码与离线自动测试矩阵，真机账号调用欢迎实测反馈（请保持两端在同一系统环境，Windows 与 WSL 默认各自存储）。
  - 如果应用里提示找不到命令，可在启动环境中把 `AGENT_LINK_AGY` / `AGENT_LINK_CODEX` 设为可执行文件的绝对路径（Windows 常见路径如用户主目录下的 `.local/bin/agy.exe` 或标准 npm `codex.cmd`），重启应用即可。也可用 `AGENT_LINK_HOME` / `AGENT_LINK_INDEX` 自定义本地存储和索引路径。
- **升级与卸载**：卸载前先运行 `relay disable` 停用监听器，结束进行中的任务，再移走项目的 `.agents/skills/agent-link` 即可；升级时先备份旧目录再安装，可用 `install.py --workspace <路径> --check` 核对文件。

独立社区开源项目，与 OpenAI、Google 无官方关联。
