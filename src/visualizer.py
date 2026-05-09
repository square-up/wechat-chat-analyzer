from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

MATPLOTLIB_CACHE_DIR = Path("outputs") / "matplotlib-cache"
MATPLOTLIB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MATPLOTLIB_CACHE_DIR))

from wordcloud import WordCloud


PLOTLY_FONT_FAMILY = "Microsoft YaHei, SimHei, PingFang SC, Hiragino Sans GB, Noto Sans CJK SC, Arial"


def apply_common_layout(fig: go.Figure, title: str) -> go.Figure:
    """统一图表样式，并指定常见中文字体。"""
    fig.update_layout(
        title=title,
        font={"family": PLOTLY_FONT_FAMILY, "size": 14},
        margin={"l": 30, "r": 30, "t": 60, "b": 40},
        hovermode="x unified",
    )
    return fig


def create_user_message_bar(dataframe: pd.DataFrame) -> go.Figure:
    fig = px.bar(dataframe, x="sender", y="消息数", text="消息数", title="用户发言数量 Top 10")
    fig.update_traces(textposition="outside", marker_color="#3b82f6")
    fig.update_xaxes(title="用户")
    fig.update_yaxes(title="消息数")
    return apply_common_layout(fig, "用户发言数量 Top 10")


def create_daily_trend_line(dataframe: pd.DataFrame) -> go.Figure:
    fig = px.line(dataframe, x="日期", y="消息数", markers=True, title="每日消息趋势")
    fig.update_traces(line_color="#10b981")
    fig.update_xaxes(title="日期")
    fig.update_yaxes(title="消息数")
    return apply_common_layout(fig, "每日消息趋势")


def create_hourly_activity_bar(dataframe: pd.DataFrame) -> go.Figure:
    fig = px.bar(dataframe, x="小时", y="消息数", title="24 小时活跃度")
    fig.update_traces(marker_color="#f97316")
    fig.update_xaxes(title="小时", dtick=1)
    fig.update_yaxes(title="消息数")
    return apply_common_layout(fig, "24 小时活跃度")


def create_weekday_activity_bar(dataframe: pd.DataFrame) -> go.Figure:
    fig = px.bar(dataframe, x="星期", y="消息数", text="消息数", title="星期活跃度")
    fig.update_traces(textposition="outside", marker_color="#8b5cf6")
    fig.update_xaxes(title="星期")
    fig.update_yaxes(title="消息数")
    return apply_common_layout(fig, "星期活跃度")


def create_word_frequency_bar(dataframe: pd.DataFrame) -> go.Figure:
    chart_data = dataframe.head(20).sort_values("次数", ascending=True)
    fig = px.bar(chart_data, x="次数", y="词语", orientation="h", title="高频词 Top 20")
    fig.update_traces(marker_color="#06b6d4")
    fig.update_xaxes(title="出现次数")
    fig.update_yaxes(title="词语")
    return apply_common_layout(fig, "高频词 Top 20")


def find_chinese_font() -> str | None:
    """寻找本机可用的中文字体，优先兼容 Windows。"""
    candidate_paths = [
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyh.ttf"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/simsun.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Light.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    ]

    for path in candidate_paths:
        if path.exists():
            return str(path)

    return None


def create_wordcloud_image(word_frequencies: dict[str, int]):
    """根据词频生成词云图片对象。

    如果没有中文字体，WordCloud 仍可能生成失败，所以这里把错误交给页面层友好展示。
    """
    if not word_frequencies:
        raise ValueError("没有足够的词语生成词云。")

    font_path = find_chinese_font()
    if font_path is None:
        raise FileNotFoundError("没有找到可用的中文字体，暂时无法生成中文词云。")

    wordcloud = WordCloud(
        font_path=font_path,
        width=1000,
        height=520,
        background_color="white",
        max_words=120,
        colormap="tab20",
        prefer_horizontal=0.9,
    ).generate_from_frequencies(word_frequencies)

    return wordcloud.to_image()
