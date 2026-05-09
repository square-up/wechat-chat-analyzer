from __future__ import annotations

import streamlit as st

from src.analyzer import analyze_chat_dataframe
from src.cleaner import clean_chat_dataframe, detect_columns
from src.loader import read_csv_bytes
from src.report import generate_html_report, generate_markdown_report
from src.visualizer import (
    create_daily_trend_line,
    create_hourly_activity_bar,
    create_user_message_bar,
    create_weekday_activity_bar,
    create_word_frequency_bar,
    create_wordcloud_image,
)


def show_plotly_chart(chart_name: str, create_chart, *args) -> None:
    """单独渲染一张图；失败时只提示当前图表，不影响其他图。"""
    try:
        fig = create_chart(*args)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:
        st.warning(f"{chart_name}生成失败：{exc}")


def show_wordcloud(word_frequencies: dict[str, int]) -> None:
    """渲染词云图，并给出中文字体缺失等友好提示。"""
    try:
        image = create_wordcloud_image(word_frequencies)
        st.image(image, use_container_width=True)
    except Exception as exc:
        st.warning(f"词云图生成失败：{exc}")


def main() -> None:
    st.set_page_config(
        page_title="微信群聊记录分析工具",
        page_icon="💬",
        layout="wide",
    )

    st.title("微信群聊记录分析工具")
    st.write("上传微信群聊 CSV 文件后，先预览数据，并自动识别字段、清洗聊天记录。")

    uploaded_file = st.file_uploader("请选择 CSV 文件", type=["csv"])

    if uploaded_file is None:
        st.info("你可以先用 `sample_data/sample_chat.csv` 测试。")
        return

    dataframe, encoding, error_message = read_csv_bytes(uploaded_file.getvalue())

    if error_message:
        st.error("CSV 读取失败")
        st.text(error_message)
        return

    if dataframe is None:
        st.error("CSV 读取失败，请换一个文件再试。")
        return

    st.success(f"CSV 读取成功，使用编码：{encoding}")
    st.caption(f"共读取到 {len(dataframe)} 行，{len(dataframe.columns)} 列。")

    st.subheader("数据预览（前 20 行）")
    st.dataframe(dataframe.head(20), use_container_width=True)

    st.subheader("字段识别")
    detected_columns = detect_columns(dataframe)
    all_columns = list(dataframe.columns)
    selectable_columns = ["不使用"] + all_columns

    def select_column(label: str, field: str, required: bool = True) -> str | None:
        """创建列选择框；自动识别失败时，用户可以在这里手动指定。"""
        detected = detected_columns.get(field)
        default_index = selectable_columns.index(detected) if detected in all_columns else 0
        help_text = "必选字段" if required else "可选字段，没有也可以继续"
        selected = st.selectbox(label, selectable_columns, index=default_index, help=help_text)
        return None if selected == "不使用" else selected

    col1, col2 = st.columns(2)
    with col1:
        datetime_column = select_column("时间列", "datetime")
        sender_column = select_column("发送者/昵称列（图表显示名）", "sender")
    with col2:
        content_column = select_column("消息内容列", "content")
        msg_type_column = select_column("消息类型列", "msg_type", required=False)

    st.info("如果你的 CSV 同时包含微信号和 nickname/昵称，请在“发送者/昵称列”里选择 nickname/昵称。后续图表和报告都会使用这一列作为用户名显示。")

    mapping = {
        "datetime": datetime_column,
        "sender": sender_column,
        "content": content_column,
        "msg_type": msg_type_column,
    }

    required_missing = [name for name in ("datetime", "sender", "content") if mapping[name] is None]
    if required_missing:
        st.warning("还有必要字段没有选择，请手动选择时间列、发送者列和消息内容列。")
        return

    if st.button("开始清洗数据", type="primary"):
        try:
            result = clean_chat_dataframe(dataframe, mapping)
        except Exception as exc:
            st.error("数据清洗失败，请检查字段选择是否正确。")
            st.exception(exc)
            return

        cleaned_dataframe = result.dataframe
        stats = result.stats

        st.subheader("清洗前后数据量对比")
        metric_col1, metric_col2, metric_col3 = st.columns(3)
        metric_col1.metric("清洗前", stats["原始数据量"])
        metric_col2.metric("清洗后", stats["清洗后数据量"])
        metric_col3.metric("删除数量", stats["总删除数量"])

        st.caption("清洗规则包括：空消息、重复消息、系统消息、撤回消息、非文本消息、无效时间、发送者为空。")
        st.dataframe(
            [{"清洗项": key, "数量": value} for key, value in stats.items()],
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("标准化后的数据预览（前 20 行）")
        st.dataframe(cleaned_dataframe.head(20), use_container_width=True)

        if cleaned_dataframe.empty:
            st.warning("清洗后没有可分析的文本消息，请检查清洗规则或字段选择。")
            return

        try:
            analysis = analyze_chat_dataframe(cleaned_dataframe, source_dataframe=result.standard_dataframe)
        except Exception as exc:
            st.error("统计分析失败，请检查清洗后的数据。")
            st.exception(exc)
            return

        st.subheader("关键指标")
        summary_col1, summary_col2, summary_col3, summary_col4 = st.columns(4)
        summary_col1.metric("总消息数", analysis.summary["总消息数"])
        summary_col2.metric("总发言人数", analysis.summary["总发言人数"])
        summary_col3.metric("总字数", analysis.summary["总字数"])
        summary_col4.metric("平均消息长度", analysis.summary["平均消息长度"])

        st.subheader("用户排行榜")
        rank_col1, rank_col2 = st.columns(2)
        with rank_col1:
            st.write("用户发言数量 Top 10")
            st.dataframe(analysis.user_message_counts, use_container_width=True, hide_index=True)
        with rank_col2:
            st.write("用户发言字数 Top 10")
            st.dataframe(analysis.user_char_counts, use_container_width=True, hide_index=True)

        st.subheader("图表分析")
        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            show_plotly_chart("用户发言数量柱状图", create_user_message_bar, analysis.user_message_counts)
            show_plotly_chart("24 小时活跃度柱状图", create_hourly_activity_bar, analysis.hourly_activity)
            if not analysis.high_frequency_words.empty:
                show_plotly_chart("高频词柱状图", create_word_frequency_bar, analysis.high_frequency_words)
            else:
                st.info("高频词数量不足，暂时没有生成高频词柱状图。")

        with chart_col2:
            show_plotly_chart("每日消息趋势折线图", create_daily_trend_line, analysis.daily_trend)
            show_plotly_chart("星期活跃度柱状图", create_weekday_activity_bar, analysis.weekday_activity)
            st.write("词云图")
            show_wordcloud(analysis.word_frequencies)

        st.subheader("高频词统计")
        if analysis.high_frequency_words.empty:
            st.info("没有识别到足够的高频词。")
        else:
            st.dataframe(analysis.high_frequency_words, use_container_width=True, hide_index=True)

        st.subheader("表情/emoji 频率统计")
        if analysis.expression_counts.empty:
            st.info("没有识别到表情占位符或 emoji。")
        else:
            st.dataframe(analysis.expression_counts, use_container_width=True, hide_index=True)

        st.subheader("表情包发送数量排行榜")
        if analysis.expression_package_sender_counts.empty:
            st.info("没有识别到尖括号 <...> 表情包消息。")
        else:
            st.dataframe(analysis.expression_package_sender_counts, use_container_width=True, hide_index=True)

        st.subheader("导出报告")
        try:
            markdown_report = generate_markdown_report(analysis)
            html_report = generate_html_report(analysis)
        except Exception as exc:
            st.warning(f"报告生成失败：{exc}")
            return

        download_col1, download_col2 = st.columns(2)
        with download_col1:
            st.download_button(
                "下载 Markdown 报告",
                data=markdown_report.encode("utf-8-sig"),
                file_name="wechat_chat_report.md",
                mime="text/markdown",
                on_click="ignore",
            )
        with download_col2:
            st.download_button(
                "下载 HTML 报告",
                data=html_report.encode("utf-8-sig"),
                file_name="wechat_chat_report.html",
                mime="text/html",
                on_click="ignore",
            )


if __name__ == "__main__":
    main()
