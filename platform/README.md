# 知新 · 企业入职助手 Plan + Skill 可配置执行平台

独立 Next.js 16 / React 19 / TypeScript 5 MVP。页面包含 Agent 执行台、Skill 列表与编辑、Skill 单测、Tool 管理、执行日志。业务数据均为模拟数据。

## 环境要求与安装

- Node.js 20.9+、pnpm 9+
- `pnpm install`
- 复制 `.env.example` 为 `.env.local`，填写可选的 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 和 `PORT`
- `pnpm dev` 启动开发环境；`pnpm build && pnpm start` 启动生产环境
- 默认访问 `http://localhost:3000`。若修改端口，可使用 `pnpm dev -p 3001`。

## 示例提问

“我入职第一天需要做什么？”、“公司请假制度是什么？”、“我的入职培训有哪些？”、“我的直属领导是谁？”、“我的电脑和账号什么时候可以领取？”

## 数据结构

`data/` 包含 `employees.json`（10 名员工）、`onboarding_tasks.json`（32 项任务）、`contacts.json`（业务联系人）、`policies.json`（制度及版本）、`trainings.json`（课程）、`skills.json`（六项 Skill 配置）、`tools.json`（六项 Tool 注册表）、`local-execution_logs.json`（最近 100 次执行）。所有数据为演示模拟，不代表真实企业制度或人员。

Skill 配置保存名称、描述、Prompt、模型名、temperature、max_tokens、启用状态及最近测试。保存后下一次执行直接读取 JSON，因此立即生效。禁用必需 Skill 会使 Planner 拒绝生成计划；Executor 和单独测试也会拒绝调用。Tool 配置保存 ID、描述、数据源与启用状态；执行前同样检查白名单。Tool 使用代码读取 JSON，不由模型生成事实。

Skill 与 Tool 管理页采用左侧能力列表、右侧配置和测试面板。Skill 可编辑名称、描述、Prompt、模型参数和启用状态，并查看最近一次测试；选择 Skill 时会载入基于当前模拟数据的测试样例。Tool 可编辑描述与启用状态，查看参数定义，并使用 JSON 参数单独测试本地查询或代码计算；测试接口会校验参数类型和必填项。管理员禁用必需 Tool 后，相关问题会提示能力不可用；重新启用即可恢复。Agent 页会显示启用状态和每次调用的输入输出。

## Plan 与执行机制

服务端先执行“入职问题结构化 Skill”，将其意图和查询需求用于生成计划；代码中的关键词规则作为必需查询的保底约束，避免漏查 Tool。系统始终查询当前员工，并在最终回复前执行风险审核。任务类问题读取任务、计算状态并生成建议；制度、培训、联系人类问题分别调用对应 Tool。Planner 仅使用当前启用的注册能力，计划包含目标、输入、依赖和预期输出。Executor 顺序执行，记录每一步实际输入与输出。禁用能力或跨员工查询会被拒绝。数据缺失时给出明确提示。

## 大模型与 Mock 模式

配置 OpenAI 兼容 Chat Completions API 后，六个 Skill 可使用各自 Prompt 与参数。结构化、任务决策和风控 Skill 解析 JSON；流程解释、制度问答和沟通话术 Skill 接受自然语言文本，与各自 Prompt 的输出要求一致。未配置 Key、调用失败或输出格式不合要求时自动采用 Mock 输出，工具查询与进度计算始终由本地代码执行。Mock 便于演示，但不等于真实模型推理。模型风控之后，代码还会核对回复中的企业邮箱、电话、员工编号、日期、制度标题及敏感承诺；未通过时尝试重新生成并复审，仍未通过则输出安全兜底回复。

JSON 配置和日志采用跨进程文件锁与原子替换，避免多个请求同时保存时覆盖彼此的结果。锁等待超时会返回明确错误。

## 目录

- `src/app`: 页面与 API Routes
- `src/lib/engine.ts`: Planner、Executor、Tool 注册调用、Skill Mock、风控
- `src/lib/llm.ts`: 大模型 API 调用
- `src/lib/store.ts`: JSON 读写及类型
- `data`: 模拟数据及日志

管理页保存的配置和测试记录写入 data/local-skills.json 和 data/local-tools.json，初始配置保留在 skills.json 和 tools.json。执行日志在首次运行后生成。离线版使用初始配置，可在此目录运行 python scripts/build-standalone.py 重新生成。平台仅供本地演示，请使用虚构信息。启用外部模型后，问题和相关模拟数据会发送给配置的模型服务。
