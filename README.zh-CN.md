# EntroRR-AF

[English](README.md) · [投稿版本 v1.0.0](https://github.com/zLongZz/EntroRR-AF/releases/tag/v1.0.0) · [算法](docs/method.md) · [研究复现](docs/reproduction.md) · [开发过程](CONTRIBUTING.md)

EntroRR-AF 用 RR 间期的修正熵对单导联心电逐分钟分类。每个完整的 **60 秒**窗口输出房颤（`AF`）、窦律候选（`SR`）或未判（`U`）。独立分类器 R1 使用固定阈值 K0，无需训练或人工标注。

## 安装与试用

使用 Python 3.10 或更高版本，在虚拟环境中运行。

```bash
git clone https://github.com/zLongZz/EntroRR-AF.git
cd EntroRR-AF
python -m pip install '.[ecg]'
python examples/waveform.py
```

示例用合成波形核对数组、WFDB 文件和命令行的输出，预期依次为 SR、AF。仅使用 R 峰时，可改用 `python -m pip install .` 和 `python examples/three_minutes.py`。

## 接入自己的数据

**本地 WFDB 记录**　路径省略扩展名。导联和起始样点从 0 计数。以下命令逐窗写出 JSON，去掉 `--all` 只处理第一窗。

```bash
entrorr-af data/record --lead 0 --all > labels.jsonl
```

**波形数组**　选择一个导联，按真实的整数采样率传入一维 mV 数组。下例处理连续的 250 Hz 心电，`ecg_mv` 为已读入的波形。每窗独立运行 WFDB 4.3.1 的 XQRS 检峰器。

```python
from entrorr_af import classify_ecg

fs = 250
width = 60 * fs
for start in range(0, len(ecg_mv) - width + 1, width):
    row = classify_ecg(ecg_mv[start:start + width], fs)
    print(start, row["rhythm"], row["unresolved_reason"], row["gap_at_least_30s"])
```

**CSV 示例**　[读取脚本](examples/csv_ecg.py)要求一条记录一个文件，含从 0 连续递增的整数 `sample` 列。以下示例读取以微伏为单位的 II 导联。缺失电压保留空单元格，勿删行。

```bash
python examples/csv_ecg.py record.csv --fs 250 --column II --unit uV > labels.jsonl
```

**已有 R 峰**　从 `entrorr_af` 导入以下函数。单窗调用 `classify_peaks(peaks, fs)`，传入窗内严格递增的整数样点，范围为 `[0, 60*fs)`。整条记录调用 `classify_peak_train(peaks, fs, n_samples=len(ecg_mv))`，传入相对记录起点的峰坐标和真实样点总数。两者均使用原始峰位置，请勿传入 RR 间期或秒数。

## 如何读结果

- 每条记录独立分窗。末尾不足 60 秒的部分不分类，不拼接不同片段。
- 读取 `rhythm`。若为 U，查看 `unresolved_reason`。含 NaN 或掩码缺失值的窗口返回 `source_missing`。
- `gap_at_least_30s` 提示至少 30 秒无检出峰，原判决仍保留。SR 窗用于 HRV 分析前仍需核实节律与心搏质量。仅供科研。

[分类代码](entrorr_af/)包含波形读取、RR 筛选和判决。[研究脚本](study/)用于复算阈值和比较结果。接入新数据时，先按实际采样率[核对检峰质量](docs/method.md#check-a-new-recording-format)，尤其是高采样率心电。再用独立标注评估分类表现和未判比例。

运行 `python -m unittest discover -s tests` 进行自测。引用请参阅 [CITATION.cff](CITATION.cff) 并记录提交号。代码采用 [MIT 许可证](LICENSE)，数据按各自条款获取。
