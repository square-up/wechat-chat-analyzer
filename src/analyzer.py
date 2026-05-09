from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html import unescape
import logging
import re

import jieba
import pandas as pd


jieba.setLogLevel(logging.WARNING)

WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 一个轻量内置停用词表，先保证项目开箱可用。后续可以扩展成外部 stopwords.txt。
DEFAULT_STOPWORDS = {
    "的",
    "了",
    "和",
    "是",
    "我",
    "你",
    "他",
    "她",
    "它",
    "我们",
    "你们",
    "他们",
    "这个",
    "那个",
    "一个",
    "没有",
    "不是",
    "什么",
    "怎么",
    "就是",
    "还是",
    "可以",
    "然后",
    "因为",
    "所以",
    "如果",
    "已经",
    "还有",
    "一下",
    "今天",
    "明天",
    "昨天",
    "时候",
    "觉得",
    "知道",
    "这样",
    "那样",
    "啊",
    "呀",
    "呢",
    "吧",
    "吗",
    "哦",
    "嗯",
    "哈",
    "哈哈",
    "msg",
    "wxid",
    "null",
    "none",
    "nan",
    "true",
    "false",
    "image",
    "emoji",
    "file",
    "md5",
    "cdnurl",
    "aeskey",
    "len",
    "thumburl",
    "xml",
    "amp",
    "lt",
    "gt",
    "quot",
    "apos",
    "nbsp",
}

TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]+")
BRACKET_EXPRESSION_PATTERN = re.compile(r"\[[^\[\]\r\n]{1,20}\]")
ANGLE_EXPRESSION_PACKAGE_PATTERN = re.compile(r"<[^<>\r\n]{1,500}>")
UNICODE_EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "]"
)
WECHAT_ID_PATTERN = re.compile(r"\bwxid[_a-z0-9-]*\b", re.IGNORECASE)
MESSAGE_ID_PATTERN = re.compile(r"\bmsg[_a-z0-9-]*\b", re.IGNORECASE)
RANDOM_ID_PATTERN = re.compile(r"^[a-z]{1,5}\d[a-z0-9]{4,}$", re.IGNORECASE)
HTML_ENTITY_PATTERN = re.compile(r"&(?:amp|lt|gt|quot|apos|nbsp|#\d+|#x[0-9a-f]+);?", re.IGNORECASE)


@dataclass
class AnalysisResult:
    """保存所有统计结果，方便页面和报告复用。"""

    summary: dict[str, float | int]
    user_message_counts: pd.DataFrame
    user_char_counts: pd.DataFrame
    daily_trend: pd.DataFrame
    hourly_activity: pd.DataFrame
    weekday_activity: pd.DataFrame
    high_frequency_words: pd.DataFrame
    expression_counts: pd.DataFrame
    expression_package_sender_counts: pd.DataFrame
    word_frequencies: dict[str, int]


def extract_expressions(contents: pd.Series) -> Counter[str]:
    """统计 [旺柴] 这类微信表情占位符，以及常见 Unicode emoji。"""
    counter: Counter[str] = Counter()

    for content in contents.dropna().astype(str):
        text = normalize_chat_text(content)
        for expression in BRACKET_EXPRESSION_PATTERN.findall(text):
            counter[expression] += 1
        for emoji in UNICODE_EMOJI_PATTERN.findall(text):
            counter[emoji] += 1

    return counter


def normalize_chat_text(content: str) -> str:
    """先把 HTML 实体还原，解决 &amp; 被分词成 amp 的问题。"""
    return unescape(str(content))


def remove_expressions_and_ids(content: str) -> str:
    """从分词文本里移除表情占位符和常见技术 ID，避免进入高频词。"""
    text = normalize_chat_text(content)
    text = BRACKET_EXPRESSION_PATTERN.sub(" ", text)
    text = ANGLE_EXPRESSION_PACKAGE_PATTERN.sub(" ", text)
    text = UNICODE_EMOJI_PATTERN.sub(" ", text)
    text = HTML_ENTITY_PATTERN.sub(" ", text)
    text = WECHAT_ID_PATTERN.sub(" ", text)
    text = MESSAGE_ID_PATTERN.sub(" ", text)
    return text


def find_expression_package_rows(dataframe: pd.DataFrame) -> pd.Series:
    """识别 <...> 这类表情包消息。

    很多微信导出工具会把表情包保存成 XML/尖括号片段，例如
    <msg><emoji ...></emoji></msg>。这种内容不应该进入词频，但可以统计谁发得多。
    """
    content = dataframe["content"].fillna("").astype(str).map(normalize_chat_text)
    msg_type = dataframe["msg_type"].fillna("").astype(str) if "msg_type" in dataframe else pd.Series("", index=dataframe.index)
    content_mask = content.str.contains(ANGLE_EXPRESSION_PACKAGE_PATTERN, na=False)
    type_mask = msg_type.str.contains(r"表情|emoji|动画表情|sticker", case=False, na=False, regex=True)
    return content_mask | type_mask


def count_expression_packages_by_sender(dataframe: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """按发送者统计表情包发送数量。"""
    if dataframe.empty or "sender" not in dataframe or "content" not in dataframe:
        return pd.DataFrame(columns=["sender", "表情包数量"])

    package_rows = dataframe[find_expression_package_rows(dataframe)].copy()
    if package_rows.empty:
        return pd.DataFrame(columns=["sender", "表情包数量"])

    return (
        package_rows.groupby("sender", as_index=False)
        .size()
        .rename(columns={"size": "表情包数量"})
        .sort_values("表情包数量", ascending=False)
        .head(top_n)
    )


def is_noise_token(word: str, stopwords: set[str]) -> bool:
    """判断一个分词结果是否是噪声词，例如 wxid、msg、随机 ID。"""
    if not word or word in stopwords:
        return True
    if len(word) <= 1:
        return True
    if not TOKEN_PATTERN.fullmatch(word):
        return True
    if word.isdigit():
        return True
    if word.startswith(("wxid", "msg")):
        return True
    if "_" in word:
        return True
    if RANDOM_ID_PATTERN.fullmatch(word):
        return True
    if len(word) >= 8 and any(char.isdigit() for char in word) and any(char.isalpha() for char in word):
        return True
    return False


def tokenize_messages(contents: pd.Series, stopwords: set[str] | None = None) -> Counter[str]:
    """使用 jieba 对中文聊天内容分词，并过滤停用词和标点。"""
    stopword_set = DEFAULT_STOPWORDS if stopwords is None else stopwords
    counter: Counter[str] = Counter()

    for content in contents.dropna().astype(str):
        text = remove_expressions_and_ids(content)
        for token in jieba.cut(text):
            word = token.strip().lower()
            if is_noise_token(word, stopword_set):
                continue
            counter[word] += 1

    return counter


def analyze_chat_dataframe(
    dataframe: pd.DataFrame,
    top_n: int = 10,
    source_dataframe: pd.DataFrame | None = None,
) -> AnalysisResult:
    """基于清洗后的标准 DataFrame 生成统计分析结果。"""
    source_df = dataframe if source_dataframe is None else source_dataframe

    if dataframe.empty:
        empty_columns = pd.DataFrame()
        return AnalysisResult(
            summary={"总消息数": 0, "总发言人数": 0, "总字数": 0, "平均消息长度": 0.0},
            user_message_counts=empty_columns,
            user_char_counts=empty_columns,
            daily_trend=empty_columns,
            hourly_activity=empty_columns,
            weekday_activity=empty_columns,
            high_frequency_words=empty_columns,
            expression_counts=empty_columns,
            expression_package_sender_counts=count_expression_packages_by_sender(source_df, top_n=top_n),
            word_frequencies={},
        )

    df = dataframe.copy()
    df["content"] = df["content"].fillna("").astype(str)
    df["content_length"] = df["content"].str.len()

    total_messages = int(len(df))
    total_senders = int(df["sender"].nunique())
    total_chars = int(df["content_length"].sum())
    avg_message_length = round(total_chars / total_messages, 2) if total_messages else 0.0

    user_message_counts = (
        df.groupby("sender", as_index=False)
        .size()
        .rename(columns={"size": "消息数"})
        .sort_values("消息数", ascending=False)
        .head(top_n)
    )

    user_char_counts = (
        df.groupby("sender", as_index=False)["content_length"]
        .sum()
        .rename(columns={"content_length": "总字数"})
        .sort_values("总字数", ascending=False)
        .head(top_n)
    )

    daily_trend = (
        df.assign(date=df["datetime"].dt.date)
        .groupby("date", as_index=False)
        .size()
        .rename(columns={"date": "日期", "size": "消息数"})
        .sort_values("日期")
    )
    daily_trend["日期"] = daily_trend["日期"].astype(str)

    hourly_activity = (
        df.assign(hour=df["datetime"].dt.hour)
        .groupby("hour", as_index=False)
        .size()
        .rename(columns={"hour": "小时", "size": "消息数"})
    )
    # 补齐 0-23 点，避免没有消息的小时在图上消失。
    hourly_activity = (
        pd.DataFrame({"小时": range(24)})
        .merge(hourly_activity, on="小时", how="left")
        .fillna({"消息数": 0})
    )
    hourly_activity["消息数"] = hourly_activity["消息数"].astype(int)

    weekday_activity = (
        df.assign(weekday=df["datetime"].dt.weekday)
        .groupby("weekday", as_index=False)
        .size()
        .rename(columns={"weekday": "星期序号", "size": "消息数"})
    )
    weekday_activity = (
        pd.DataFrame({"星期序号": range(7)})
        .merge(weekday_activity, on="星期序号", how="left")
        .fillna({"消息数": 0})
    )
    weekday_activity["星期"] = weekday_activity["星期序号"].map(lambda value: WEEKDAY_NAMES[int(value)])
    weekday_activity["消息数"] = weekday_activity["消息数"].astype(int)

    word_counter = tokenize_messages(df["content"])
    high_frequency_words = pd.DataFrame(
        word_counter.most_common(30),
        columns=["词语", "次数"],
    )
    expression_counter = extract_expressions(df["content"])
    expression_counts = pd.DataFrame(
        expression_counter.most_common(30),
        columns=["表情", "次数"],
    )
    expression_package_sender_counts = count_expression_packages_by_sender(source_df, top_n=top_n)

    return AnalysisResult(
        summary={
            "总消息数": total_messages,
            "总发言人数": total_senders,
            "总字数": total_chars,
            "平均消息长度": avg_message_length,
        },
        user_message_counts=user_message_counts,
        user_char_counts=user_char_counts,
        daily_trend=daily_trend,
        hourly_activity=hourly_activity,
        weekday_activity=weekday_activity[["星期", "消息数"]],
        high_frequency_words=high_frequency_words,
        expression_counts=expression_counts,
        expression_package_sender_counts=expression_package_sender_counts,
        word_frequencies=dict(word_counter),
    )
