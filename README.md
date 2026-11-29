# job-match Skill（v4.0.0）

JobMatch v4 公开版 Agent Skill。通过 Streamable HTTP MCP（`/v1/mcp`）或零依赖 Python CLI（`/v1/open/*`），按 28 城真实税费与房租测算每月净落袋（Net Surplus）、检索官网真实岗位池，并使用脱敏简历运行匹配诊断与面试备战套件。

## 安装与配置

1. 解压到客户端的 skills 目录（以 Claude Code 为例）：

   ```bash
   unzip job-match-skill-v4.0.0.zip -d ~/.claude/skills/
   ```

   解压后应包含 `SKILL.md` 与 `scripts/match_jobs.py`。

2. 前往 JobMatch 平台（`https://zcpionner.cloud`）注册并登录账号，在 `/me/settings?tab=apikeys` 创建个人 API Key（Token 前缀 `jmv4_...`，创建时仅明文展示一次）。

3. 将 Token 写入环境变量（勿写入本目录或仓库）：

   ```bash
   export JOBMATCH_API_URL="https://zcpionner.cloud/v1"
   export JOBMATCH_API_KEY="jmv4_..."
   ```

## CLI 常用示例

```bash
# 查看当前账号配额使用情况与限流口径
python3 scripts/match_jobs.py --me

# 搜索岗位池并测算净余增量（免费，不扣配额）
python3 scripts/match_jobs.py --list --q "后端" --city "hangzhou" --base-city shanghai --base-salary-k 24 --limit 10

# 单城市税后租后真实净结余测算
python3 scripts/match_jobs.py --calc --target-city singapore --salary-k 12 --currency SGD --base-city shanghai --base-salary-k 24

# 指定岗位运行简历匹配诊断（job-id 用 --list 返回的 id，形如 real-…）
python3 scripts/match_jobs.py --job-id '<id from --list>' --file /path/to/resume.pdf --base-city shanghai --base-salary-k 24

# 生成岗位备战套件
python3 scripts/match_jobs.py --report --job-id '<id from --list>' --file /path/to/resume.pdf
```

## MCP 接入

也支持直接以 Streamable HTTP MCP 方式挂载到 Claude Code / Cursor / Claude Desktop 等客户端：

- Endpoint：`POST https://zcpionner.cloud/v1/mcp`
- 鉴权请求头：`Authorization: Bearer jmv4_...`

## 账号额度与隐私安全

- 岗位检索（`--list`）与城市净余测算（`--calc`）不消耗 AI 配额；深度匹配与备战套件按平台账号额度计次，具体配额请登录 `https://zcpionner.cloud` 账号页查看。
- 简历文件仅在请求内存中解析并做 PII 脱敏（手机号/邮箱/身份证等），不保存原始二进制文件。
- 失败、超时或限流请求通过 `AiQuotaGateway` 自动回滚配额并记入用量审计明细。
- 禁止在脚本、仓库或对话中硬编码任何个人 Token 或敏感密钥。
