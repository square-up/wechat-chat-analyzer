from __future__ import annotations

from dataclasses import dataclass
import re

import pandas as pd


STANDARD_COLUMNS = ("datetime", "sender", "content", "msg_type")

FIELD_KEYWORDS: dict[str, list[str]] = {
    "datetime": [
        "时间",
        "日期",
        "消息时间",
        "发送时间",
        "time",
        "datetime",
        "date",
        "created_at",
        "timestamp",
    ],
    "sender": [
        "昵称",
        "群昵称",
        "备注",
        "nickname",
        "nick_name",
        "display_name",
        "displayname",
        "remark",
        "发送者",
        "发言人",
        "用户",
        "用户名",
        "sender",
        "from",
        "user",
        "name",
        "talker",
    ],
    "content": [
        "消息内容",
        "聊天内容",
        "文本",
        "内容",
        "message",
        "msg",
        "content",
        "text",
        "body",
    ],
    "msg_type": [
        "消息类型",
        "类型",
        "消息格式",
        "type",
        "msgtype",
        "content_type",
    ],
}

NON_TEXT_TYPE_PATTERN = re.compile(
    r"图片|图像|表情|emoji|语音|音频|视频|文件|位置|链接|名片|转账|红包|小程序|合并转发|image|voice|video|file|location",
    re.IGNORECASE,
)
TEXT_TYPE_PATTERN = re.compile(r"文本|文字|text|plain", re.IGNORECASE)
NON_TEXT_CONTENT_PATTERN = re.compile(
    r"^\s*(?:\[?(?:图片|表情|语音|视频|文件|位置|链接|名片|转账|红包|动画表情|小程序)\]?|<.+?>)\s*$",
    re.IGNORECASE,
)
SYSTEM_OR_RECALL_PATTERN = re.compile(
    r"撤回了一条消息|你撤回了一条消息|系统消息|加入了群聊|退出了群聊|邀请.+加入|修改群名|移出了群聊|开启了朋友验证|以下是新消息",
    re.IGNORECASE,
)


@dataclass
class CleanResult:
    """清洗结果，方便 app.py 一次拿到数据和统计信息。"""

    dataframe: pd.DataFrame
    stats: dict[str, int]
    standard_dataframe: pd.DataFrame


def normalize_column_name(name: object) -> str:
    """把列名转成更容易匹配的形式。"""
    text = str(name).strip().lower()
    return re.sub(r"[\s_\-:/\\]+", "", text)


def score_column(column_name: object, field: str) -> int:
    """根据列名关键字给字段匹配打分。分数越高越可能是目标字段。"""
    normalized = normalize_column_name(column_name)
    score = 0

    if field == "sender":
        nickname_keywords = ["昵称", "群昵称", "备注", "nickname", "nick", "displayname", "remark"]
        account_keywords = ["wxid", "微信号", "wechatid", "userid", "user_id", "account", "账号", "id"]
        if any(normalize_column_name(keyword) in normalized for keyword in nickname_keywords):
            score = max(score, 130)
        if any(normalize_column_name(keyword) in normalized for keyword in account_keywords):
            score = max(score, 60)

    for keyword in FIELD_KEYWORDS[field]:
        normalized_keyword = normalize_column_name(keyword)
        if normalized == normalized_keyword:
            score = max(score, 100)
        elif normalized_keyword in normalized:
            score = max(score, 70)

    return score


def parse_datetime_series(series: pd.Series) -> pd.Series:
    """尽量兼容常见时间格式，并统一成 pandas datetime。"""
    values = series.copy()

    # 如果是数字时间戳，自动判断秒/毫秒。
    numeric_values = pd.to_numeric(values, errors="coerce")
    if numeric_values.notna().mean() > 0.8:
        median_value = numeric_values.dropna().median()
        unit = "ms" if median_value > 10_000_000_000 else "s"
        return pd.to_datetime(numeric_values, unit=unit, errors="coerce")

    text_values = (
        values.fillna("")
        .astype(str)
        .str.strip()
        .str.replace("年", "-", regex=False)
        .str.replace("月", "-", regex=False)
        .str.replace("日", " ", regex=False)
        .str.replace("/", "-", regex=False)
    )

    try:
        return pd.to_datetime(text_values, errors="coerce", format="mixed")
    except TypeError:
        # 老版本 pandas 不支持 format="mixed"，退回普通解析。
        return pd.to_datetime(text_values, errors="coerce")


def detect_columns(dataframe: pd.DataFrame) -> dict[str, str | None]:
    """自动识别时间、发送者、内容、类型列。

    先用列名关键字匹配；如果列名不明显，再用少量数据特征兜底。
    """
    detected: dict[str, str | None] = {field: None for field in STANDARD_COLUMNS}
    used_columns: set[str] = set()

    for field in STANDARD_COLUMNS:
        best_column: str | None = None
        best_score = 0
        for column in dataframe.columns:
            if column in used_columns:
                continue
            score = score_column(column, field)
            if score > best_score:
                best_column = column
                best_score = score

        if best_column and best_score >= 70:
            detected[field] = best_column
            used_columns.add(best_column)

    # 时间列兜底：哪个列能解析出最多时间，就更可能是时间列。
    if detected["datetime"] is None:
        best_column = None
        best_ratio = 0.0
        for column in dataframe.columns:
            if column in used_columns:
                continue
            parsed = parse_datetime_series(dataframe[column])
            ratio = float(parsed.notna().mean()) if len(parsed) else 0.0
            if ratio > best_ratio:
                best_column = column
                best_ratio = ratio
        if best_column and best_ratio >= 0.6:
            detected["datetime"] = best_column
            used_columns.add(best_column)

    # 内容列兜底：通常是平均长度最长的文本列。
    if detected["content"] is None:
        best_column = None
        best_length = 0.0
        for column in dataframe.columns:
            if column in used_columns:
                continue
            text_series = dataframe[column].fillna("").astype(str)
            avg_length = float(text_series.str.len().mean())
            if avg_length > best_length:
                best_column = column
                best_length = avg_length
        if best_column and best_length > 0:
            detected["content"] = best_column
            used_columns.add(best_column)

    # 发送者列兜底：一般是文本列，唯一值不太多，平均长度也不会特别长。
    if detected["sender"] is None:
        best_column = None
        best_score = -1.0
        total_rows = max(len(dataframe), 1)
        for column in dataframe.columns:
            if column in used_columns:
                continue
            text_series = dataframe[column].fillna("").astype(str).str.strip()
            avg_length = float(text_series.str.len().mean())
            unique_ratio = float(text_series.nunique(dropna=True) / total_rows)
            candidate_score = (1 - unique_ratio) * 10 - avg_length
            if 0 < avg_length <= 30 and candidate_score > best_score:
                best_column = column
                best_score = candidate_score
        if best_column:
            detected["sender"] = best_column
            used_columns.add(best_column)

    # 消息类型可选；没有识别出来也可以继续清洗。
    if detected["msg_type"] is None:
        best_column = None
        best_score = 0
        for column in dataframe.columns:
            if column in used_columns:
                continue
            text_series = dataframe[column].fillna("").astype(str)
            unique_count = text_series.nunique(dropna=True)
            joined_sample = " ".join(text_series.head(100).tolist())
            type_score = 0
            if 1 < unique_count <= 20:
                type_score += 30
            if NON_TEXT_TYPE_PATTERN.search(joined_sample) or TEXT_TYPE_PATTERN.search(joined_sample):
                type_score += 50
            if type_score > best_score:
                best_column = column
                best_score = type_score
        if best_column and best_score >= 50:
            detected["msg_type"] = best_column

    return detected


def standardize_dataframe(dataframe: pd.DataFrame, mapping: dict[str, str | None]) -> pd.DataFrame:
    """根据字段映射生成统一字段：datetime、sender、content、msg_type。"""
    required_fields = ("datetime", "sender", "content")
    missing_fields = [field for field in required_fields if not mapping.get(field)]
    if missing_fields:
        raise ValueError("缺少必要字段：" + "、".join(missing_fields))

    standard = pd.DataFrame()
    standard["datetime"] = parse_datetime_series(dataframe[mapping["datetime"]])
    standard["sender"] = dataframe[mapping["sender"]].fillna("").astype(str).str.strip()
    standard["content"] = dataframe[mapping["content"]].fillna("").astype(str).str.strip()

    if mapping.get("msg_type"):
        standard["msg_type"] = dataframe[mapping["msg_type"]].fillna("").astype(str).str.strip()
    else:
        standard["msg_type"] = "文本"

    return standard


def clean_chat_dataframe(dataframe: pd.DataFrame, mapping: dict[str, str | None]) -> CleanResult:
    """标准化并清洗聊天记录。"""
    standard = standardize_dataframe(dataframe, mapping)
    stats: dict[str, int] = {"原始数据量": len(standard)}

    cleaned = standard.copy()

    before = len(cleaned)
    cleaned = cleaned.dropna(subset=["datetime"])
    stats["删除时间无效"] = before - len(cleaned)

    before = len(cleaned)
    cleaned = cleaned[cleaned["sender"].str.len() > 0]
    stats["删除发送者为空"] = before - len(cleaned)

    before = len(cleaned)
    cleaned = cleaned[cleaned["content"].str.len() > 0]
    stats["删除空消息"] = before - len(cleaned)

    before = len(cleaned)
    system_mask = cleaned["content"].str.contains(SYSTEM_OR_RECALL_PATTERN, na=False)
    system_sender_mask = cleaned["sender"].str.contains(r"系统消息|微信团队", na=False, regex=True)
    cleaned = cleaned[~(system_mask | system_sender_mask)]
    stats["删除系统或撤回消息"] = before - len(cleaned)

    before = len(cleaned)
    msg_type = cleaned["msg_type"].fillna("").astype(str)
    content = cleaned["content"].fillna("").astype(str)
    non_text_type_mask = msg_type.str.contains(NON_TEXT_TYPE_PATTERN, na=False)
    explicit_text_type_mask = msg_type.str.contains(TEXT_TYPE_PATTERN, na=False)
    non_text_content_mask = content.str.contains(NON_TEXT_CONTENT_PATTERN, na=False)
    cleaned = cleaned[~((non_text_type_mask & ~explicit_text_type_mask) | non_text_content_mask)]
    stats["删除非文本消息"] = before - len(cleaned)

    before = len(cleaned)
    cleaned = cleaned.drop_duplicates(subset=list(STANDARD_COLUMNS))
    stats["删除重复消息"] = before - len(cleaned)

    cleaned = cleaned.sort_values("datetime").reset_index(drop=True)
    stats["清洗后数据量"] = len(cleaned)
    stats["总删除数量"] = stats["原始数据量"] - stats["清洗后数据量"]

    return CleanResult(dataframe=cleaned, stats=stats, standard_dataframe=standard)
