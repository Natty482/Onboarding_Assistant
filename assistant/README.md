# 入职小伴

[离线演示](../demos/assistant.html)可以直接下载打开。以下步骤用于运行接入 Coze 的 Python 服务。

## 本地运行

在 assistant 目录使用 Python 3.11 或更高版本。

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

将最后一条命令生成的随机字符串填入本地 .env 的 SESSION_SECRET，长度至少 32 字符。另需填写以下三项。

| 变量 | 用途 |
| --- | --- |
| COZE_API_TOKEN | 有权调用目标工作流的服务端令牌 |
| WORKFLOW_ID | 自己的 Coze 工作流 ID |
| COZE_ANSWER_NODE_IDS | 输出正式答案的节点 ID，多个值用英文逗号分隔，不含中间提示节点 |

工作流接收 user_id、CONVERSATION_NAME 和 USER_INPUT。服务端通过 stream_run 读取事件，遇到 Interrupt 时返回追问，用户补充后通过 stream_resume 继续。前端收到完整内容后再展示。

运行 `python server.py`，打开 [本地页面](http://localhost:8080)。对话记录保存在浏览器中，在线提问会提交给 Coze。清空本地记录不会清除服务端历史。

本地使用 SQLite 计数，默认每位访客每天 20 次，全站每天 100 次，请求间隔至少 8 秒。生产模式需另配 Redis REST 地址和令牌。render.yaml 为可选配置模板。

## 本地测试

```powershell
python -m unittest -v
node --check public/app.js
node test_state.cjs
```

测试使用模拟响应，无需 Coze 凭据。
