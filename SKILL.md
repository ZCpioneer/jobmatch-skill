---
name: job-match
version: 4.0.0
author: ZCpioneer
license: MIT
description: JobMatch v4 岗位净余测算与简历匹配 Skill：按 28 城真实税费/房租与个人基准测算每月净落袋（Net Surplus），检索官网真实岗位池，并使用脱敏简历运行匹配诊断与面试备战套件。支持 Streamable HTTP MCP (`/v1/mcp`) 与 REST (`/v1/open/*`)，在平台注册获取个人 API Key（`jmv4_...`）即可使用。
---

# JobMatch · 岗位净余测算与简历匹配（v4.0.0）

## 核心能力（4 工具统一口径）

1. **`search_jobs`（`--list`）**：免费检索官网真实岗位池（支持中文/英文城市名、关键词与相对净余增量筛选；**免 Token 即可直接检索公开岗位池**，配置个人 Token 后可走 `/v1/open/jobs` 并记入个人审计，均不消耗 AI 配额）。
2. **`city_cost_calc`（`--calc`）**：单城市真实「税后减房租与生活开销净余」测算，**免 Token 可直接运行**，与 Web 工作台共用同一套税费与 10 币种换算引擎（支持中英文城市名、`--currency` 与 `--remote`）。
3. **`match_resume`（`--file` / `--text`）**：需先配置平台个人 Token（`JOBMATCH_API_KEY`）；结合脱敏简历、当前城市基准与目标岗位运行深度匹配诊断与薪资/技能拆解。
4. **`generate_report`（`--report`）**：需先配置平台个人 Token（`JOBMATCH_API_KEY`）；针对指定岗位生成「备战套件 / 沟通话术 / 面试大纲 / 核心判断（verdict）」。

> **调用前置检查**：执行 `--file` / `--text` / `--report` / `--me` 前先检查环境变量 `JOBMATCH_API_KEY` 是否已配置；未配置时可先用免 Token 的 `--list` 检索真实岗位或 `--calc` 测算城市净结余，并提示用户前往 `https://zcpionner.cloud/me/settings?tab=apikeys` 注册获取个人 Token 后再运行深度简历匹配。

## 平台注册与 Token（API Key）配置

1. 前往 JobMatch 平台（`https://zcpionner.cloud`）注册并登录账号，在 `/me/settings?tab=apikeys` 创建个人 API Key（Token 前缀 `jmv4_...`，创建时仅明文展示一次）。
2. 将 Token 与接口地址写入环境变量：
   - `JOBMATCH_API_KEY="jmv4_..."`
   - `JOBMATCH_API_URL="https://zcpionner.cloud/v1"`（本地开发可用 `http://127.0.0.1:8400/v1`）
3. 所有请求携带请求头：`Authorization: Bearer $JOBMATCH_API_KEY`（兼容 `X-API-Key`），**禁止将个人 Token 写入脚本、仓库或聊天输出**。
4. 查询当前账号配额与调用概览：`python3 scripts/match_jobs.py --me`（对应 `GET /v1/open/me`）。
5. 岗位搜索与城市净余测算不扣 AI 配额；AI 匹配诊断与备战套件按平台账号额度计次，具体配额请登录平台账号页查看，**本 Skill 内不报价、不收款、不代付**。

## MCP Streamable HTTP 接入（推荐）

支持 Claude Code、Cursor、Claude Desktop、ChatGPT MCP 等客户端直接挂载：

- Endpoint：`POST https://zcpionner.cloud/v1/mcp`（也支持 JSON-RPC Alias `POST /mcp/rpc`，Tool 清单元数据 `GET /mcp/tools`）
- 鉴权：`Authorization: Bearer jmv4_...`
- 协议方法：`initialize` → `notifications/initialized` → `tools/list` → `tools/call`

## CLI 工作流程与示例

```bash
# 查看当前账号配额与限流口径
python3 scripts/match_jobs.py --me

# 搜索岗位池并测算净余增量（兼容面议 N/A 岗位）
python3 scripts/match_jobs.py --list --q "后端" --city "hangzhou" --base-city shanghai --base-salary-k 24 --limit 10

# 城市净落袋测算（支持 --currency 与 --remote）
python3 scripts/match_jobs.py --calc --target-city singapore --salary-k 12 --currency SGD --base-city shanghai --base-salary-k 24

# 指定岗位做简历匹配诊断（job-id 用上一步检索结果里的 id，形如 real-…）
python3 scripts/match_jobs.py --job-id '<id from --list>' --file /path/to/resume.pdf --base-city shanghai --base-salary-k 24

# 生成岗位备战套件（可附加 --file 或 --text）
python3 scripts/match_jobs.py --report --job-id '<id from --list>' --file /path/to/resume.pdf
```

## 错误处理

- **401 `UNAUTHORIZED`**：未提供或 Token 无效/已撤销；提示用户登录平台 `/me/settings?tab=apikeys` 重新生成，不要重试。
- **402 `QUOTA_EXCEEDED`**：账号当前 AI 配额已用尽；提示用户登录 JobMatch 平台账号页查看额度状态，不要连续重试。
- **403 `FORBIDDEN` / `SUSPENDED`**：账号无权限或操作被策略禁止，提示检查账号状态。
- **422**：文件无法解析（加密/扫描 PDF 或超限）或参数缺失；提示改传 `--text` 或核对参数格式。
- **429 `RATE_LIMITED`**：触发账号级 RPM/日上限；严格遵循响应头 `Retry-After` 等待后再试，不可并发重试。
- **503 `AI_UNAVAILABLE`**：模型依赖暂时不可用（系统自动回滚配额不扣次）；稍后重试一次，仍失败如实反馈。

## 安全约束

- 本 Skill 与脚本绝不硬编码密钥或 Cookie；个人 Token 仅从环境变量 `JOBMATCH_API_KEY` 读取。
- 脚本上传的简历在服务端内存中解析并脱敏 PII（手机号/邮箱/身份证等）后再进入诊断逻辑，不在本地或终端回显简历原文或个人联系方式。
