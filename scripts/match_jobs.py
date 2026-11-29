#!/usr/bin/env python3
"""Thin CLI client for JobMatch v4 Open REST endpoints (/v1/open/*). Zero third-party deps."""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_URL = os.getenv("JOBMATCH_API_URL", "https://zcpionner.cloud/v1").rstrip("/")
API_KEY = os.getenv("JOBMATCH_API_KEY", "").strip()
USER_AGENT = "jobmatch-skill/4.0"

CITY_ALIASES = {
    "全部": "all",
    "全国": "all",
    "上海": "shanghai",
    "北京": "beijing",
    "深圳": "shenzhen",
    "杭州": "hangzhou",
    "广州": "guangzhou",
    "成都": "chengdu",
    "苏州": "suzhou",
    "南京": "nanjing",
    "武汉": "wuhan",
    "西安": "xian",
    "重庆": "chongqing",
    "天津": "tianjin",
    "长沙": "changsha",
    "郑州": "zhengzhou",
    "合肥": "hefei",
    "厦门": "xiamen",
    "青岛": "qingdao",
    "大连": "dalian",
    "香港": "hongkong",
    "新加坡": "singapore",
    "东京": "tokyo",
    "伦敦": "london",
    "柏林": "berlin",
    "阿姆斯特丹": "amsterdam",
    "硅谷": "siliconvalley",
    "旧金山": "siliconvalley",
    "纽约": "newyork",
    "悉尼": "sydney",
    "多伦多": "toronto",
}


def _norm_city(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return "all"
    return CITY_ALIASES.get(val, val.lower())


def _headers() -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    return headers


def _request_json(url: str, *, method: str = "GET", payload: dict | None = None, timeout: int = 90) -> dict:
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = _headers()
    if data_bytes is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _print_me(data: dict) -> None:
    print(f"当前套餐：{data.get('planName', data.get('plan', 'free'))}（{data.get('plan', 'free')}）")
    print(
        f"API 限流：{data.get('apiRpm', 6)} RPM / {data.get('apiDailyLimit', 600)} 次每日"
        f"（今日已调用 {data.get('apiTodayCount', 0)} 次）"
    )
    quotas = data.get("quotas") or {}
    label_map = {"match": "AI 匹配诊断", "kit": "AI 备战套件", "interview": "AI 模拟面试", "export": "导出次数"}
    for key, label in label_map.items():
        q = quotas.get(key)
        if not q:
            continue
        lim = "不限" if q.get("unlimited") or q.get("limit") is None else str(q.get("limit"))
        print(f"- {label}：已用 {q.get('used', 0)} / {lim}")
    print(f"近期审计调用数：{len(data.get('traces') or [])}")


def _print_jobs(data: dict) -> None:
    items = data.get("items") or []
    print(f"共检索到 {len(items)} 个真实岗位（总匹配 {data.get('total', len(items))} 条；搜索免费，不扣配额）：")
    for idx, job in enumerate(items, 1):
        raw_delta = job.get("deltaCny")
        if raw_delta is None and isinstance(job.get("eval"), dict):
            raw_delta = job["eval"].get("deltaCny")
        if raw_delta is None:
            delta_str = "薪资面议 (N/A)"
        else:
            sign = "+" if raw_delta >= 0 else ""
            delta_str = f"相对净余 {sign}¥{raw_delta:,}/月"
        city_name = job.get("cityName") or job.get("cityId") or ""
        print(
            f"{idx}. [{job.get('id')}] {job.get('company', '')} · {job.get('title', '')} "
            f"| {city_name} | {job.get('salaryText', '面议')} | {delta_str}"
        )
        if job.get("reason"):
            print(f"   亮点：{job['reason']}")
        if job.get("sourceUrl"):
            print(f"   {job['sourceUrl']}")
    if not items:
        print("未找到符合条件的岗位；可精简关键词或放宽城市/相对净余阈值再试。")


def _print_calc(data: dict) -> None:
    target = data.get("targetCity") or {}
    base = data.get("baseline") or {}
    print(f"城市净余测算：{target.get('name', '')} vs {base.get('cityName', '')}（币种：{data.get('currency', 'CNY')}）")
    print(f"- 目标税前折合：¥{data.get('grossMonthlyCny', 0):,}/月｜税后+开销净余：¥{data.get('netSurplusCny', 0):,}/月")
    print(f"- 当前基准净余：¥{data.get('baselineNetSurplusCny', 0):,}/月")
    delta = data.get("deltaCny")
    if delta is None:
        print("- 每月真实净余差：N/A")
    else:
        sign = "+" if delta >= 0 else ""
        print(f"- 每月真实净余差：¥{delta:+,}/月（年化 {sign}¥{delta * 12:,}）")
    print(f"- 有效税费率：{round(float(data.get('effectiveTaxRate', 0)) * 100, 1)}%｜房租 ¥{data.get('rentCny', 0):,}｜生活 ¥{data.get('livingCny', 0):,}")


def _print_match(data: dict) -> None:
    print(f"匹配完成（岗位：{data.get('jobId', '')}｜净余差：{data.get('deltaCny', 'N/A')}）：")
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _print_report(data: dict) -> None:
    print(f"报告生成完成（岗位：{data.get('jobId', '')}）：")
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _attach_resume_fields(payload: dict[str, object], file_arg: str | None, text_arg: str | None) -> int | None:
    if file_arg:
        p = Path(file_arg).expanduser()
        if not p.is_file():
            print(f"文件不存在：{p}", file=sys.stderr)
            return 2
        payload["filename"] = p.name
        payload["file_base64"] = base64.b64encode(p.read_bytes()).decode("ascii")
    elif text_arg:
        payload["resume_text"] = text_arg
    return None


def _handle_http_error(exc: urllib.error.HTTPError) -> int:
    body = exc.read().decode("utf-8", errors="replace")
    retry_after = exc.headers.get("Retry-After") if exc.headers else None
    if exc.code == 401:
        print(
            "鉴权失败（401）：请先到 JobMatch /me/settings?tab=apikeys 创建 jmv4_... 个人 Key，"
            "并导出 JOBMATCH_API_KEY。",
            file=sys.stderr,
        )
        return 1
    if exc.code == 402:
        print(f"账号 AI 配额已用尽（402）：{body[:300]} — 请登录 JobMatch 平台账号查看额度状态。", file=sys.stderr)
        return 1
    if exc.code == 403:
        print(f"无权操作（403）：{body[:300]}", file=sys.stderr)
        return 1
    if exc.code == 429:
        wait_tip = f"建议等待 {retry_after}s 后再试" if retry_after else "请稍后再试"
        print(f"触发请求限流（429）：{wait_tip}。", file=sys.stderr)
        return 1
    if exc.code in (502, 503, 504):
        print("服务器暂时不可用（本次配额已自动回滚）：请稍后再试。", file=sys.stderr)
        return 1
    print(f"请求失败（HTTP {exc.code}）：{body[:400]}", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="JobMatch v4 Open REST CLI")
    mode = parser.add_mutually_exclusive_group(required=False)
    mode.add_argument("--me", action="store_true", help="查看套餐配额与审计概览")
    mode.add_argument("--list", action="store_true", help="检索岗位池并测算净余增量")
    mode.add_argument("--calc", action="store_true", help="单城市净余落袋测算")
    mode.add_argument("--report", action="store_true", help="生成指定岗位备战报告与话术")
    parser.add_argument("--file", help="简历文件路径（PDF/DOCX/TXT/MD），用于匹配/报告")
    parser.add_argument("--text", help="直接传简历纯文本，用于匹配/报告")
    parser.add_argument("--job-id", default="", help="岗位 ID（配合 --file/--text 或 --report 使用）")
    parser.add_argument("--q", default="", help="搜索关键词或公司名")
    parser.add_argument("--city", default="all", help="过滤城市 ID，例如 hangzhou / shenzhen")
    parser.add_argument("--base-city", default="shanghai", help="个人基准城市 ID")
    parser.add_argument("--base-salary-k", type=int, default=24, help="个人当前基准月薪（k）")
    parser.add_argument("--target-city", default="hangzhou", help="--calc 目标城市 ID")
    parser.add_argument("--salary-k", type=int, default=30, help="--calc 目标税前月薪（千单位）")
    parser.add_argument("--currency", default="", help="--calc 可选指定币种，如 SGD / JPY / USD / CNY")
    parser.add_argument("--remote", action="store_true", help="--calc 按远程办公口径测算（按基准城市扣除房租与生活成本）")
    parser.add_argument("--limit", type=int, default=10, help="返回数量上限（1-20）")
    parser.add_argument("--api-url", default=DEFAULT_URL, help="v4 Open API 基础地址")
    parser.add_argument("--json", action="store_true", help="输出原始 JSON")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()

    base = args.api_url.rstrip("/")
    try:
        if args.me:
            data = _request_json(f"{base}/open/me", timeout=args.timeout)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.json else _print_me(data)
            return 0

        if args.list:
            city_id = _norm_city(args.city)
            base_city = _norm_city(args.base_city)
            limit = max(1, min(args.limit, 20))
            if API_KEY:
                params = urllib.parse.urlencode(
                    {
                        "q": args.q,
                        "city_id": city_id,
                        "base_city": base_city,
                        "base_salary_k": str(args.base_salary_k),
                        "limit": str(limit),
                    }
                )
                data = _request_json(f"{base}/open/jobs?{params}", timeout=args.timeout)
            else:
                q_params: dict[str, str] = {
                    "q": args.q,
                    "base_city": base_city,
                    "base_salary_k": str(args.base_salary_k),
                    "page_size": str(limit),
                }
                if city_id and city_id != "all":
                    q_params["city_id"] = city_id
                params = urllib.parse.urlencode(q_params)
                data = _request_json(f"{base}/jobs?{params}", timeout=args.timeout)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.json else _print_jobs(data)
            return 0

        if args.calc:
            payload: dict[str, object] = {
                "target_city": _norm_city(args.target_city),
                "target_salary_monthly": int(args.salary_k) * 1000,
                "base_city": _norm_city(args.base_city),
                "base_salary_k": args.base_salary_k,
                "is_remote": bool(args.remote),
            }
            if args.currency:
                payload["currency"] = args.currency.strip().upper()
            data = _request_json(
                f"{base}/open/city-cost-calc", method="POST", payload=payload, timeout=args.timeout
            )
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.json else _print_calc(data)
            return 0

        if args.report:
            if not args.job_id:
                parser.error("--report requires --job-id")
            payload = {"job_id": args.job_id, "base_city": args.base_city, "base_salary_k": args.base_salary_k}
            err_code = _attach_resume_fields(payload, args.file, args.text)
            if err_code is not None:
                return err_code
            data = _request_json(f"{base}/open/report", method="POST", payload=payload, timeout=args.timeout)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.json else _print_report(data)
            return 0

        if args.file or args.text:
            if not args.job_id:
                parser.error("--file / --text matching requires --job-id")
            payload = {"job_id": args.job_id, "base_city": args.base_city, "base_salary_k": args.base_salary_k}
            err_code = _attach_resume_fields(payload, args.file, args.text)
            if err_code is not None:
                return err_code
            data = _request_json(f"{base}/open/match", method="POST", payload=payload, timeout=args.timeout)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.json else _print_match(data)
            return 0

        parser.error("one of --me, --list, --calc, --report, --file or --text is required")
    except urllib.error.HTTPError as exc:
        return _handle_http_error(exc)
    except urllib.error.URLError as exc:
        print(f"网络连接失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
