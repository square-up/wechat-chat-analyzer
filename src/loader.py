from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd


# 微信聊天记录常见导出编码。utf-8-sig 可以处理带 BOM 的 UTF-8 文件。
SUPPORTED_ENCODINGS = ("utf-8-sig", "utf-8", "gbk")


def read_csv_bytes(file_bytes: bytes) -> tuple[pd.DataFrame | None, str | None, str | None]:
    """用多种编码尝试读取 CSV。

    返回值是：(数据表, 成功使用的编码, 错误信息)。
    如果全部失败，数据表和编码会是 None，错误信息会包含每种编码的失败原因。
    """
    errors: list[str] = []

    for encoding in SUPPORTED_ENCODINGS:
        try:
            dataframe = pd.read_csv(BytesIO(file_bytes), encoding=encoding)
            return dataframe, encoding, None
        except Exception as exc:
            errors.append(f"{encoding}: {exc}")

    error_message = "三种常见编码都读取失败，请确认文件是 CSV 格式。\n\n" + "\n".join(errors)
    return None, None, error_message


def read_csv_file(path: str | Path) -> tuple[pd.DataFrame | None, str | None, str | None]:
    """读取本地 CSV 文件，主要用于开发测试 sample_data。"""
    file_bytes = Path(path).read_bytes()
    return read_csv_bytes(file_bytes)
