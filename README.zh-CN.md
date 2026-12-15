# EntroRR-AF

[English](README.md) · [投稿版本 v1.0.0](https://github.com/zLongZz/EntroRR-AF/releases/tag/v1.0.0) · [自动测试](https://github.com/zLongZz/EntroRR-AF/actions/workflows/tests.yml) · [算法细节](docs/method.md) · [复现说明](docs/reproduction.md) · [开发流程](CONTRIBUTING.md)

EntroRR-AF 将长程心电按完整的 60 秒窗口划分，逐窗输出房颤（AF）、窦性心律（SR）或未判（U）。已有 R 峰时可以直接接入，无需重新检峰。只有单导联心电时，程序用 WFDB 4.3.1 的 XQRS 在每个窗口独立定位 R 峰。

本仓库对应投稿研究中的独立分类器 **R1**。软件版本为 1.0.0，默认使用源数据库选定的固定阈值 **K0**。原研究的 15 分钟上游流程和可选机器学习复核均未纳入此版本。该程序用于科研，单个窗口的标签不能用于患者诊断或直接估计整条记录的房颤负荷。

## 快速试用

使用 Python 3.10 或更高版本。**仅安装论文对应版本**时，在已安装 Git 的虚拟环境中运行以下两条命令。

```bash
python -m pip install 'git+https://github.com/zLongZz/EntroRR-AF.git@v1.0.0'
python -m entrorr_af --demo
```

**需要示例和研究复算脚本**时，直接使用下面的主分支安装方式。合成波形示例和 AFDB 计数核验命令在 v1.0.0 发布后加入，分类代码及 K0 阈值保持不变。以下命令适用于 macOS 或 Linux。

```bash
git clone https://github.com/zLongZz/EntroRR-AF.git
cd EntroRR-AF
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m entrorr_af --demo
```

示例通过公式生成 R 峰，无需下载心电数据。预期结果为 SR，保留 59 个 RR 间期，有 57 个模板起点，短、长模板各匹配 513 对，修正熵约为 −5.1841。

再运行 `python examples/three_minutes.py`，可以看到连续三分钟的输出。前两分钟分别使用规则和不规则的合成峰序列，第三分钟没有峰。预期依次为 SR、AF、U，其中 U 的原因为 `zero_source_peaks`。该示例仅验证程序行为。

### 已有 R 峰

```python
from entrorr_af import classify_peaks, classify_peak_train

fs = 100
peaks = [100 * i + i % 3 for i in range(60)]
result = classify_peaks(peaks, fs)
print(result["rhythm"], result["unresolved_reason"])

train = peaks + [p + 6000 for p in peaks]
for row in classify_peak_train(train, fs, n_samples=12100):
    print(row["start_sample"], row["rhythm"])
```

单窗输入为窗内全部原始 R 峰的整数样点坐标，按时间严格递增，范围为左闭右开区间 `[0, 60*fs)`。请勿传入 RR 间期、秒数或毫秒数。批量处理使用从整条记录起点计算的峰坐标，另传真实记录长度。程序保留无峰的完整窗口，舍弃末尾不足一分钟的部分。若整窗源信号缺失，请单独传入 `None`。空列表 `[]` 表示已检峰但未发现峰。

### 无需下载心电数据的波形示例

```bash
python -m pip install '.[ecg]'
python examples/waveform.py
```

示例生成 200 Hz 的合成脉冲信号，分别通过数组、临时 WFDB 文件和命令行读取，核对逐窗输出。最后一秒不足整窗，程序只输出前两分钟。各列依次为起始样点、终止样点（不含）、判决、检出峰数及熵状态。

```text
0 12000 SR 59 finite
12000 24000 AF 62 finite
```

### 已有单导联波形或 WFDB 文件

安装上述波形依赖后，可将命令中的路径换成本地记录路径。

```bash
entrorr-af data/ltafdb/24 --lead 0 --start 46080
entrorr-af data/ltafdb/24 --lead 0 --all > labels.jsonl
```

示例需要自行取得 LTAFDB 的 24 号记录。路径省略文件扩展名。导联编号和起始样点均从 0 开始。`--all` 从指定起点处理全部完整窗口，逐行输出 JSON。直接使用数组时，调用 `from entrorr_af import classify_ecg`，再传入 `classify_ecg(ecg_mv, fs)`。波形必须是一维数组，单位为 mV，长度为采样率的 60 倍。

## 如何判断输出是否可用

先读 `rhythm`，若为 U，查看 `unresolved_reason`。随后核查 `kept_rr_count`、`template_starts`、`short_matches` 和 `long_matches`。当 `entropy_state` 为 `zero_long_matches` 时，熵为正无穷，JSON 中写成 null，判决为 AF。缺峰达到 30 秒时，`gap_at_least_30s` 为真，原判决仍保留。下游研究应单独制定信号质量标准。RR 序列规则并不能确认窦性心律。用于 HRV 分析时，请将 SR 输出作为候选窗口，进一步核查节律和心搏质量。

若 WFDB 的 XQRS 初始化出现除零警告，请保留警告并检查对应波形、检出峰和有效 RR 数。不能仅凭该警告决定窗口标签。

## 代码结构与复算入口

| 文件 | 用途 |
| --- | --- |
| [core.py](entrorr_af/core.py) | 检查峰坐标，筛选 RR，计算模板匹配数和修正熵，执行 K0 判决 |
| [waveform.py](entrorr_af/waveform.py) 与 [`__main__.py`](entrorr_af/__main__.py) | 读取波形、核对检峰器版本及单位、提供命令行接口 |
| [replay.py](study/replay.py) 与 [threshold.py](study/threshold.py) | 复算 LTAFDB 源阈值和 AFDB 辅助验证 |
| [icentia.py](study/icentia.py) 与 [metrics.py](study/metrics.py) | 评估 K0 及冻结的 20 组 K8 阈值，按患者分层配对重采样 |
| [historical.py](study/historical.py) 与 [comparators.py](study/comparators.py) | 历史检峰对照、同一组 R 峰上的不同规则及敏感性分析 |
| [tests](tests/) 与 [examples](examples/) | 合成数据示例、判决边界、文件读取和统计测试 |

安装波形依赖后，在仓库根目录运行 `python -m unittest discover -s tests -v`。测试不依赖真实心电。研究复算需按[复现说明](docs/reproduction.md)准备各数据库。AFDB 只比较整窗 AFIB 与整窗 N，N 不能解释为经确认的窦律。Icentia11k 需自行选定样本，每人一个首段记录。仓库不提供受试者清单或院内数据。

在已准备好 Icentia11k 样本的目录上运行 `python -m study.icentia data/icentia-selected --historical`。结果中的 `R1_minus_historical_K8_pp` 是论文主比较，原样本的平衡正确输出率提高 11.43 个百分点。`K8_minus_K0_pp` 只比较 R1 校准前后，原样本提高 0.30 个百分点。研究对照中的逻辑回归系数仅用于复算，默认分类器不加载这些参数。

### 核对 AFDB 参考标签

将 AFDB 1.0.0 中 23 条有波形的记录及配套 `.hea`、`.atr` 文件放入 `data/afdb`，运行 `python -m study.verify_afdb data/afdb`。预期输出 `matches_published_counts` 为 `true`。完整的 2,760 窗均接受分类，其中 2,637 窗纳入参考比较。另 123 窗包括整窗房扑 30 窗、混合节律 70 窗和起始参考缺失 23 窗。参考未纳入比较与分类器输出 U 是两个独立概念。详见[核对方法和预期结果](docs/reproduction.md#verify-the-afdb-counts)。

## 开发过程与当前状态

早期实现比较了多指标投票和单指标规则。开发过程中统一了整窗参考标签，保留异常 RR 造成的断点，随后将自动检峰与分类分开验证。最终 R1 用 XQRS 提取 R 峰，以修正熵单独判决，保留证据不足时的未判状态。

84 条源记录用于选择阈值。固定阈值在 Icentia11k 的 800 人确认组中，房颤和窦律的患者平均正确输出率分别为 96.74% 和 88.27%，两类均值为 92.50%。全部 55,200 个完整窗口中，98.37% 获得明确判决。独立的八人校准实验中，房颤覆盖率和总体覆盖率两项保护判据未通过。院内 Holter 仅用于计时。

上述 55,200 个窗口中，仅 24,530 个有完整 AF 或 SR 参考。两类正确输出率的分母保留 U。K0 判为 SR 的 24,404 窗中，12,005 窗可核对，其中 242 窗的参考为 AF（2.02%）。不能据此推断全部 SR 输出中的 AF 占比。

请按 [CITATION.cff](CITATION.cff) 引用代码并记录提交号。代码采用 [MIT 许可证](LICENSE)，公开数据库按各自条款获取和引用。
