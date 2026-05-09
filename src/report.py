from __future__ import annotations

from datetime import datetime
from html import escape

import pandas as pd

from src.analyzer import AnalysisResult


def dataframe_to_markdown(dataframe: pd.DataFrame, max_rows: int = 10) -> str:
    """把 DataFrame 转成简单 Markdown 表格，避免额外依赖 tabulate。"""
    if dataframe.empty:
        return "暂无数据"

    table = dataframe.head(max_rows).copy()
    columns = [str(column) for column in table.columns]
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]

    for _, row in table.iterrows():
        values = [str(row[column]).replace("|", "\\|") for column in table.columns]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def dataframe_to_html(dataframe: pd.DataFrame, max_rows: int = 10) -> str:
    """把 DataFrame 转成 HTML 表格。pandas 会自动转义单元格内容。"""
    if dataframe.empty:
        return "<p>暂无数据</p>"
    return dataframe.head(max_rows).to_html(index=False, border=0, classes="data-table")


def get_top_value(dataframe: pd.DataFrame, name_column: str, value_column: str) -> tuple[str, int] | None:
    """取排行榜第一名，用于自动总结。"""
    if dataframe.empty:
        return None
    first_row = dataframe.iloc[0]
    return str(first_row[name_column]), int(first_row[value_column])


def generate_auto_summary(analysis: AnalysisResult) -> str:
    """根据统计结果生成一段新手也能读懂的文字总结。"""
    top_user = get_top_value(analysis.user_message_counts, "sender", "消息数")
    top_day = get_top_value(analysis.daily_trend.sort_values("消息数", ascending=False), "日期", "消息数")
    top_hour = get_top_value(analysis.hourly_activity.sort_values("消息数", ascending=False), "小时", "消息数")
    top_word = get_top_value(analysis.high_frequency_words, "词语", "次数")
    top_expression = get_top_value(analysis.expression_counts, "表情", "次数")
    top_package_sender = get_top_value(analysis.expression_package_sender_counts, "sender", "表情包数量")

    parts = [
        f"本次共分析 {analysis.summary['总消息数']} 条文本消息，涉及 {analysis.summary['总发言人数']} 位发言人。",
        f"总字数为 {analysis.summary['总字数']}，平均每条消息约 {analysis.summary['平均消息长度']} 个字。",
    ]

    if top_user:
        parts.append(f"最活跃的用户是 {top_user[0]}，共发送 {top_user[1]} 条消息。")
    if top_day:
        parts.append(f"最活跃的日期是 {top_day[0]}，当天共有 {top_day[1]} 条消息。")
    if top_hour:
        parts.append(f"最活跃的时间段大约是 {top_hour[0]} 点，共有 {top_hour[1]} 条消息。")
    if top_word:
        parts.append(f"最常出现的高频词是“{top_word[0]}”，出现 {top_word[1]} 次。")
    if top_expression:
        parts.append(f"最常出现的表情是 {top_expression[0]}，出现 {top_expression[1]} 次。")
    if top_package_sender:
        parts.append(f"发送表情包最多的是 {top_package_sender[0]}，共发送 {top_package_sender[1]} 个。")

    return "".join(parts)


def generate_markdown_report(analysis: AnalysisResult) -> str:
    """生成 Markdown 分析报告。"""
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary = analysis.summary
    auto_summary = generate_auto_summary(analysis)

    return f"""# 微信群聊记录分析报告

生成时间：{generated_at}

## 自动总结

{auto_summary}

## 基本统计

| 指标 | 数值 |
| --- | --- |
| 总消息数 | {summary["总消息数"]} |
| 总发言人数 | {summary["总发言人数"]} |
| 总字数 | {summary["总字数"]} |
| 平均消息长度 | {summary["平均消息长度"]} |

## 活跃用户

### 用户发言数量 Top 10

{dataframe_to_markdown(analysis.user_message_counts, max_rows=10)}

### 用户发言字数 Top 10

{dataframe_to_markdown(analysis.user_char_counts, max_rows=10)}

## 时间趋势

### 每日消息趋势

{dataframe_to_markdown(analysis.daily_trend, max_rows=30)}

### 24 小时活跃度

{dataframe_to_markdown(analysis.hourly_activity, max_rows=24)}

### 星期活跃度

{dataframe_to_markdown(analysis.weekday_activity, max_rows=7)}

## 高频词

{dataframe_to_markdown(analysis.high_frequency_words, max_rows=30)}

## 表情/emoji 频率

{dataframe_to_markdown(analysis.expression_counts, max_rows=30)}

## 表情包发送数量排行榜

{dataframe_to_markdown(analysis.expression_package_sender_counts, max_rows=10)}
"""


def generate_html_report(analysis: AnalysisResult) -> str:
    """生成 HTML 分析报告。"""
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary = analysis.summary
    auto_summary = escape(generate_auto_summary(analysis))

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>微信群聊记录分析报告</title>
  <style>
    body {{
      font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", Arial, sans-serif;
      max-width: 980px;
      margin: 32px auto;
      padding: 0 20px 48px;
      color: #1f2937;
      line-height: 1.7;
      background: #ffffff;
    }}
    h1, h2, h3 {{ color: #111827; }}
    .summary {{
      padding: 16px 18px;
      background: #f3f4f6;
      border-left: 4px solid #2563eb;
      border-radius: 6px;
    }}
    .data-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0 24px;
      font-size: 14px;
    }}
    .data-table th, .data-table td {{
      border: 1px solid #e5e7eb;
      padding: 8px 10px;
      text-align: left;
    }}
    .data-table th {{ background: #f9fafb; }}
  </style>
</head>
<body>
  <h1>微信群聊记录分析报告</h1>
  <p>生成时间：{escape(generated_at)}</p>

  <h2>自动总结</h2>
  <p class="summary">{auto_summary}</p>

  <h2>基本统计</h2>
  <table class="data-table">
    <thead><tr><th>指标</th><th>数值</th></tr></thead>
    <tbody>
      <tr><td>总消息数</td><td>{summary["总消息数"]}</td></tr>
      <tr><td>总发言人数</td><td>{summary["总发言人数"]}</td></tr>
      <tr><td>总字数</td><td>{summary["总字数"]}</td></tr>
      <tr><td>平均消息长度</td><td>{summary["平均消息长度"]}</td></tr>
    </tbody>
  </table>

  <h2>活跃用户</h2>
  <h3>用户发言数量 Top 10</h3>
  {dataframe_to_html(analysis.user_message_counts, max_rows=10)}
  <h3>用户发言字数 Top 10</h3>
  {dataframe_to_html(analysis.user_char_counts, max_rows=10)}

  <h2>时间趋势</h2>
  <h3>每日消息趋势</h3>
  {dataframe_to_html(analysis.daily_trend, max_rows=30)}
  <h3>24 小时活跃度</h3>
  {dataframe_to_html(analysis.hourly_activity, max_rows=24)}
  <h3>星期活跃度</h3>
  {dataframe_to_html(analysis.weekday_activity, max_rows=7)}

  <h2>高频词</h2>
  {dataframe_to_html(analysis.high_frequency_words, max_rows=30)}

  <h2>表情/emoji 频率</h2>
  {dataframe_to_html(analysis.expression_counts, max_rows=30)}

  <h2>表情包发送数量排行榜</h2>
  {dataframe_to_html(analysis.expression_package_sender_counts, max_rows=10)}
</body>
</html>
"""
