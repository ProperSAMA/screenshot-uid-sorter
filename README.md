# Screenshot UID Sorter

一个本地截图整理工具：使用 PaddleOCR 识别截图角落里的 UID，并把截图移动到对应 UID 文件夹。

## 功能

- 支持右下角 UID 识别。
- 支持左下角 UID 识别。
- 只会归类到你提供的合法 UID 列表。
- 支持预览模式，不移动文件。
- 支持正式移动模式。
- 目标文件夹中存在同名文件时，会覆盖旧文件。
- 会输出 CSV 日志，方便人工复核。

## 安装

建议使用 Python 3.12。

```powershell
python -m venv .paddleocr-venv
.\.paddleocr-venv\Scripts\python.exe -m pip install paddlepaddle==3.2.0 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
.\.paddleocr-venv\Scripts\python.exe -m pip install paddleocr numpy==2.3.5
```

也可以使用：

```powershell
.\.paddleocr-venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果 `paddlepaddle` 安装失败，请参考 PaddlePaddle 官方安装文档选择适合自己系统的版本。

## 推荐目录结构

把待处理图片放到目标目录的 `未识别` 文件夹中：

```text
D:\Screenshots
└─ 未识别
   ├─ image1.png
   ├─ image2.png
   └─ image3.png
```

处理后会变成类似这样：

```text
D:\Screenshots
├─ 123456789
├─ 987654321
├─ 1234567890
└─ 未识别
```

## 小白用法

运行交互式脚本：

```powershell
.\Run-UidSortingEasy.ps1
```

如果 PowerShell 提示不能运行脚本：

```powershell
powershell -ExecutionPolicy Bypass -File .\Run-UidSortingEasy.ps1
```

脚本会依次询问：

1. 要处理哪个目录。
2. 图片是在 `未识别` 文件夹里，还是直接放在目标目录里。
3. UID 在右下角还是左下角。
4. 只预览，还是正式移动。

建议第一次选择“只预览”，确认 CSV 日志无误后，再选择“正式移动”。

## 命令行用法

右下角示例：

```powershell
.\.paddleocr-venv\Scripts\python.exe .\paddle_rescan_unknown.py --root "D:\Screenshots" --fast --corner right-bottom --known-uids 123456789 987654321 1234567890 --min-overlap 5 --log right_bottom_preview.csv
```

正式移动时加 `--move`：

```powershell
.\.paddleocr-venv\Scripts\python.exe .\paddle_rescan_unknown.py --root "D:\Screenshots" --fast --move --corner right-bottom --known-uids 123456789 987654321 1234567890 --min-overlap 5 --log right_bottom_log.csv
```

左下角示例：

```powershell
.\.paddleocr-venv\Scripts\python.exe .\paddle_rescan_unknown.py --root "D:\Screenshots" --fast --move --corner left-bottom --known-uids 111222333 444555666 7778889990 --min-overlap 6 --log left_bottom_log.csv
```

## 参数说明

- `--root`：目标截图目录。
- `--unknown-folder`：要扫描的子目录，默认是 `未识别`。如果图片直接在目标目录里，用 `--unknown-folder "."`。
- `--corner`：UID 位置，支持 `right-bottom` 和 `left-bottom`。
- `--known-uids`：合法 UID 列表。脚本只会归类到这些 UID。
- `--min-overlap`：最小连续重合位数。UID 较短可用 `5`，较长可用 `6`。
- `--fast`：快速模式。
- `--move`：正式移动。不加这个参数时只预览。
- `--limit`：只处理前 N 张，适合测试。
- `--progress-every`：每处理多少张输出一次进度。
- `--log`：CSV 日志文件名。

## 隐私说明

本仓库不应包含：

- 真实截图。
- OCR 结果日志。
- 真实 UID。
- 本地绝对路径。
- Python 虚拟环境。

请把这些内容留在本地，不要提交到 GitHub。
