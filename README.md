# 企业入职助手｜入职小伴 × 知新

新员工说「OA 登录不了」，下一步该找 HR 核对入职信息，还是找 IT 重置密码？**入职小伴**先追问页面提示，再给出处理步骤。换到管理者的视角，**知新**展示一条入职建议用到了哪些员工资料、任务和规则，以及如何逐步检查结果。

[员工端 Demo](demos/assistant.html) · [管理平台 Demo](demos/platform.html) · [本地运行](#本地运行) · [源码导览](#源码导览)

![入职小伴首页，提供入职材料、报到流程和 OA 登录三个常见问题入口](docs/screenshots/welcome.png)

## 两分钟体验

点击上方任一 Demo，在 GitHub 文件页点击 **Download raw file**，用浏览器打开下载的 HTML。两个文件都能单独运行，无需安装依赖或填写密钥。

| 想体验什么 | 操作 | 观察重点 |
| --- | --- | --- |
| 多轮追问 | 在入职小伴输入「OA 登录不了」，再回复「账号不存在」 | 助手沿用上一轮的排查场景，给出联系 HR 和 IT 的先后顺序 |
| 个人任务 | 在知新选择林晓，输入「我入职第一天需要做什么？」，点击「生成执行计划」并向下滚动 | 对照员工档案、待办事项和每一步的执行结果 |
| 不同问题如何分流 | 再问「我的入职培训有哪些？」 | 比较两次计划，查看课程信息来自哪一步 |
| 单独验证工具 | 在 Tool 管理中选「查询员工信息」，使用页面预填参数运行测试 | 将返回的员工编号、部门与执行台档案对照 |

**演示范围**　截图均来自仓库中的离线网页。员工端使用预设问答，管理平台在浏览器内模拟执行。两个项目独立运行，不共享会话和配置。员工、联系人、任务和制度均为虚构示例。

## 员工端｜把问题问清楚

「登录不了」可以对应多种故障。助手把需要补充的信息缩小到页面上的错误提示，员工无需提供密码、验证码或身份材料。

![OA 登录排查对话，员工补充账号不存在后，助手建议先确认入职信息再核查账号开通状态](docs/screenshots/chat.png)

这段对话有两个可以直接验证的设计选择。

- **保留上下文。** 第二轮只输入「账号不存在」就能继续排查。新建对话后，可以改问「上海几点报到？」体验另一类问题。
- **明确交接对象。** 先请 HR 核对入职信息是否录入。资料已录入却仍查不到账号时，再联系 IT 核查开通状态。助手不会宣称已替员工开通账号。

在线源码通过 Python 服务接入 Coze。服务端读取工作流事件，遇到追问时返回问题，并将恢复凭据绑定到访客和会话。员工补充信息后，服务端继续原流程，收齐指定节点的输出后再展示回答。

## 管理平台｜从答案追到依据

### 1. 选择员工和问题

执行台提供 **10 名模拟员工、32 项入职任务、6 项 Skill 和 6 个 Tool**。选择员工后，右侧显示部门、岗位、入职日期和阶段，方便核对本次查询的对象。

![知新执行台，选择产品部员工林晓并输入首日任务问题](docs/screenshots/agent.png)

### 2. 对照建议和执行计划

以林晓的首日咨询为例，页面先列出待办、负责人和联系方式，再展开 Planner 生成的计划。可以从「为什么推荐这项任务」反查员工资料、任务查询和状态计算步骤。

![首日待办建议与 Planner 执行计划，展示任务责任人和调用顺序](docs/screenshots/result.png)

服务端版本把语言理解和业务查询分开。下图概括任务类问题的处理路径，其他问题会按需选择制度、培训或联系人查询。

```mermaid
flowchart TD
    A[员工问题与当前员工编号] --> B[结构化意图和查询需求]
    B --> C[Planner 检查能力并生成计划]
    C --> D[查询员工档案与任务]
    D --> E[计算任务状态并生成建议]
    E --> F{风险与事实审核}
    F -->|通过| G[展示建议与执行记录]
    F -->|未通过| H[重新生成并复审]
    H -->|通过| G
    H -->|仍未通过| I[返回保守答复]
```

### 3. 单独测试一项能力

| 模块 | 负责什么 | 示例 |
| --- | --- | --- |
| Skill | 理解问题、组织回复、审核风险 | 把自然语言问题转换成意图和所需查询项 |
| Tool | 从指定数据源读取事实，或执行确定性计算 | 根据员工编号读取档案，计算任务完成状态 |
| Planner / Executor | 选择已启用的能力，按依赖顺序执行并记录输入输出 | 先获取员工信息，再查询适用的任务 |

**Skill 管理**支持编辑提示词、模型参数和启用状态。可以先用单条样例检查输出格式，再回到执行台验证整条流程。离线版可以体验配置与测试操作，评估真实提示词效果需要连接模型。

![Skill 管理页，左侧选择入职问题结构化，右侧编辑参数和提示词](docs/screenshots/skills.png)

**Tool 管理**展示数据源、参数类型和必填项。若回答里的部门有误，可以先单测员工查询，判断问题是否出在原始数据。

![Tool 管理页，员工信息查询的数据源、参数定义和测试输入](docs/screenshots/tools.png)

### 4. 回看一次执行

执行日志按时间列出员工编号、问题、执行模式和结果。点击「查看」可以回看一次运行，便于比较不同问题的调用路径。

![执行日志中记录了林晓的首日任务咨询和 Mock 执行结果](docs/screenshots/logs.png)

## 本地运行

如果只想体验页面，下载离线 HTML 即可。以下命令面向希望调试源码的读者，从仓库根目录开始执行。

### 知新管理平台

需要 Node.js 20.9+ 和 pnpm 9+。首次体验可直接使用 Mock 模式。

```sh
cd platform
pnpm install
pnpm dev
```

打开 [localhost:3000](http://localhost:3000)。如需接入兼容 Chat Completions 的服务，在 platform 目录自行创建 `.env.local`，设置 `LLM_API_KEY`、`LLM_BASE_URL` 和 `LLM_MODEL`，然后重启服务。连接外部模型时，提问和相关模拟数据会发送给该服务。

### 入职小伴在线版

需要 Python 3.11+ 和可调用的 Coze 工作流。仓库不包含云端工作流或凭据。

```sh
cd assistant
python -m pip install -r requirements.txt
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

在 assistant 目录自行创建 `.env`，填写下列变量。将上一步生成的随机字符串用于 `SESSION_SECRET`。

```dotenv
COZE_API_TOKEN=
WORKFLOW_ID=
COZE_ANSWER_NODE_IDS=
SESSION_SECRET=
APP_ENV=development
PORT=8080
```

工作流需接收 `user_id`、`CONVERSATION_NAME` 和 `USER_INPUT`。多个正式回复节点 ID 用英文逗号分隔。配置完成后执行 `python server.py`，打开 [localhost:8080](http://localhost:8080)。

**数据边界**　请使用虚构信息。本地环境文件、运行日志和测试记录应留在本机，提交前检查 Git 暂存区。离线演示的历史记录存放在当前浏览器中。管理平台用于本地演示，尚未对接企业身份系统和真实审批流程。

## 源码导览

| 关注点 | 入口 |
| --- | --- |
| 工作流调用、会话签名、调用限额 | [assistant/server.py](assistant/server.py) |
| 会话历史与失败重试 | [assistant/public/state.js](assistant/public/state.js) |
| 计划生成、工具调度与模拟执行 | [platform/src/lib/engine.ts](platform/src/lib/engine.ts) |
| 模型请求与输出解析 | [platform/src/lib/llm.ts](platform/src/lib/llm.ts) |
| 回复中的联系方式、日期和敏感承诺检查 | [platform/src/lib/risk.ts](platform/src/lib/risk.ts) |
| 提示词、工具定义与模拟数据 | [Skill 配置](platform/data/skills.json) · [Tool 注册表](platform/data/tools.json) · [数据目录](platform/data) |
| 子项目说明 | [入职小伴](assistant/README.md) · [知新](platform/README.md) |

