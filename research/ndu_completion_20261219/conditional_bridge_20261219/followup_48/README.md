# 固定模型的新参与者检验

本目录在既有模型完全固定后，选择与明确历史记录不重合的 6 名参与者、48 个上下文。训练步数为零；三个 checkpoint、三种推理策略和三枚抽样种子全部保留。源协议先发布到 `f4b6c93304b363ad555e040d57d6f641de2e856a`，随后才下载/选样；全部 1,008 条输出在评分前发布到 `22d3a822efcfbb3b5b3177a4811d4e47f6de0666`。

预注册主比较为完整条件分布的全局 entropic CE，rho=2。NDU − conditional NLL = **+0.0016776562**。期望缺字正确率分别为 0.5122495548 和 0.5064547250。实际三次抽样的缺字正确率则为 NDU 0.5164973144、NLL 0.5201955067；六人 CE 为三增三减。完整结果及负向取舍见 [RESULTS_ZH.md](scores/RESULTS_ZH.md) 和 [INTERPRETATION.md](scores/INTERPRETATION.md)。

![Prospective results](RESULTS_FIGURE.svg)

选择使用固定公开源、固定哈希排名、28 名历史参与者和 112 条历史 caption/input 的排除记录。新参与者为 P01、P13、P19、P27、P30、P31，各 8 条。模型和标签的读取隔离由明确的执行代码实现：生成器只读取公开输入、固定模型和 manifests；它没有读取 `selection/scoring_only/`。这里没有声称额外 OS mount 隔离。

## 复现原始评分

先按上级 [reproduction/README.md](../reproduction/README.md) 放置原始 checkpoint，确认每个 NPZ 与上级 `CHECKPOINT_ARCHIVE.json` 的 SHA-256 匹配。使用 Python 3、NumPy 2.3.5，从本目录执行：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B score_followup.py \
  --selection selection --run run --models ../run/models --out scores_reproduced
```

输出目录必须不存在。该评分器先核对固定源码、选择清单、全部输入和输出、原始权重、完整顺序与字节身份，然后读取已经封存的评分专用标签。第二套动态规划复核 144 个模型/上下文组合；独立编辑距离核对 1,008 条输出；80 位 decimal 核对所有 CE 分组。原始分数与原件不会被覆盖。

## 重新执行选样和生成

从本目录运行以下命令可独立重建输入和生成过程。源码、种子和 checkpoint 不变；运行时刻、耗时、输出容器 metadata 会与历史回执不同，新的运行不应冒充原始封存字节。

```bash
python3 -B run_followup.py select \
  --source-dir source_cache --out selection_rebuilt \
  --source-freeze-commit f4b6c93304b363ad555e040d57d6f641de2e856a

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B run_followup.py generate \
  --selection selection_rebuilt --models ../run/models --out run_rebuilt
```

下载始终验证原始 Git blob 与长度。若环境使用组织代理，按环境正常配置其可信 CA；不能关闭 TLS 验证。评分器有意绑定历史原件，不能把新时间戳/耗时的运行当成旧 seal 通过；新运行应保存自己的身份并另行登记评价。

绘图从已经保存的 CSV 生成，不重新执行模型或修改评分：

```bash
python3 -B ../plot_results.py --scores scores --split prospective \
  --contexts 48 --output-prefix RESULTS_FIGURE
```

样本是公开 annotation-derived text，原始视频/音频未用于此次模型，单个既有训练初始化和 6 个参与者不足以支持未知总体或全模态优势声明。[DATA_ATTRIBUTION.md](DATA_ATTRIBUTION.md) 保留数据来源、版本、变换与 CC BY-NC 4.0。
