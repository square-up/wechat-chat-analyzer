# 微信群聊记录分析工具

这是一个本地运行的 Python + Streamlit 小工具，用来分析微信群聊 CSV 聊天记录。

你上传 CSV 后，工具会自动读取、识别字段、清洗数据、生成统计图表，并支持导出 Markdown 和 HTML 分析报告。

整个项目只在你的电脑本地运行，不会调用外部 API，也不会上传你的聊天记录。

## 已实现功能

- 上传 CSV 文件
- 自动尝试 `utf-8-sig`、`utf-8`、`gbk` 三种编码读取
- 自动识别时间列、发送者/昵称列、消息内容列、消息类型列
- 识别失败时，可以在页面中手动选择字段
- 清洗空消息、重复消息、系统消息、撤回消息、图片、语音、视频、文件等非文本消息
- 生成标准字段：`datetime`、`sender`、`content`、`msg_type`
- 统计总消息数、总发言人数、总字数、平均消息长度
- 展示用户发言数量 Top 10、用户发言字数 Top 10
- 展示每日消息趋势、24 小时活跃度、星期活跃度
- 使用 `jieba` 分词生成高频词统计
- 高频词会过滤 `msg`、`wxid`、疑似随机 ID，以及 `[旺柴]` 这类表情占位符
- 单独统计 `[旺柴]`、`[捂脸]`、emoji 等表情频率
- 单独统计 `<...>` 这类尖括号表情包消息，并生成表情包发送数量排行榜
- 展示词云图
- 导出 Markdown 报告
- 导出 HTML 报告

## 1. 准备 Python 环境

建议使用项目自己的虚拟环境，避免把依赖装到系统 Python 里。

在项目根目录打开 PowerShell，然后运行：

```powershell
python -m venv .venv
```

激活虚拟环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

激活成功后，命令行前面一般会出现：

```text
(.venv)
```

如果 PowerShell 提示不允许执行脚本，可以运行：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

然后重新执行：

```powershell
.\.venv\Scripts\Activate.ps1
```

## 2. 安装依赖

确认已经激活 `.venv` 后，运行：

```powershell
pip install -r requirements.txt
```

如果安装很慢，可以换国内镜像，例如：

```powershell
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## 3. 启动项目

在项目根目录运行：

```powershell
streamlit run app.py
```

启动成功后，浏览器会打开一个本地页面。常见地址是：

```text
http://localhost:8501
```

## 4. 上传 CSV

你可以先用项目里的测试文件试一下：

```text
sample_data/sample_chat.csv
```

页面流程是：

1. 点击上传 CSV。
2. 查看前 20 行预览。
3. 检查字段识别结果。
4. 如果识别错了，手动选择正确列。
5. 点击“开始清洗数据”。
6. 查看指标、排行榜、图表和高频词。
7. 查看表情/emoji 频率统计。
8. 查看表情包发送数量排行榜。
9. 点击下载 Markdown 或 HTML 报告。

## 5. 关于 nickname 和微信号

如果你的 CSV 同时有微信号和昵称，比如：

```text
wxid,nickname,时间,消息内容
```

请在页面的“发送者/昵称列（图表显示名）”里选择 `nickname` 或 `昵称`。

后续用户排行榜、图表横轴、报告里的活跃用户都会使用这个字段显示。

## 6. CSV 字段识别不了怎么办

不同导出工具的列名可能不一样，这是正常的。

如果自动识别失败，请在页面中手动选择：

- 时间列：聊天消息的发送时间
- 发送者/昵称列：建议选择 nickname、昵称、群昵称，不建议选择 wxid
- 消息内容列：真正的聊天文本
- 消息类型列：如果有就选择，没有可以选“不使用”

至少要选中时间列、发送者/昵称列、消息内容列，才能继续分析。

## 7. 常见报错

### 找不到 streamlit

可能是没有安装依赖，或者没有激活虚拟环境。

先运行：

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

再运行：

```powershell
streamlit run app.py
```

### ModuleNotFoundError: No module named pandas / jieba / plotly

说明依赖没有装完整。运行：

```powershell
pip install -r requirements.txt
```

### CSV 读取失败

工具会自动尝试 `utf-8-sig`、`utf-8`、`gbk`。

如果还是失败，请检查：

- 文件是不是 `.csv`
- 文件有没有被 Excel 占用
- 文件内容是不是表格格式
- 导出工具是否生成了特殊分隔符

### 中文字体乱码或词云失败

项目会优先查找 Windows 常见中文字体，比如微软雅黑、黑体、宋体。

如果词云失败，通常是系统没有找到中文字体。Windows 用户一般安装系统默认字体即可；如果你使用的是精简系统，可以安装微软雅黑或黑体后再试。

### 高频词里出现 wxid、msg 或乱码

当前版本会自动过滤常见微信号、消息 ID 和疑似随机字符串。

如果你发现还有新的噪声词，可以在 `src/analyzer.py` 里的 `DEFAULT_STOPWORDS` 或 `is_noise_token()` 继续补规则。

### [旺柴] 这类表情进了高频词

当前版本会把中括号表情从高频词中移除，并放到“表情/emoji 频率统计”里。

### <msg> 或 <emoji> 这类内容进了高频词

很多微信导出工具会用 `<...>` 这类尖括号内容表示表情包。

当前版本会把尖括号内容从高频词中移除，并放到“表情包发送数量排行榜”里按发送者统计。

### 页面打不开

检查终端里是否有类似地址：

```text
Local URL: http://localhost:8501
```

复制这个地址到浏览器打开即可。

如果端口被占用，可以换端口：

```powershell
streamlit run app.py --server.port 8502
```

## 8. 项目结构

```text
wechat-analyze/
  app.py
  requirements.txt
  README.md
  src/
    analyzer.py
    cleaner.py
    loader.py
    report.py
    visualizer.py
  sample_data/
    sample_chat.csv
  outputs/
```

## 9. 隐私说明

本项目不会上传你的聊天记录。

所有读取、清洗、统计、图表生成、报告导出都在本地完成。
