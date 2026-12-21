# 冻结时间机制实验的科学图

`temporal_generalization_and_first_cue.svg` 为可缩放矢量图，PNG 为 300 dpi、3840 × 1890 像素版本。图由 `plot_temporal_resolution.py` 从既有 `evidence_v1` CSV 读取，不拟合模型、不模拟新序列、不调用 HIA，也不改任何冻结输入。

## 图中范围

| 面板 | 固定任务与条件 | 模型臂 |
| --- | --- | --- |
| A | `exact_oscillator`，测试时长 32；coarse、fine、irregular 三种网格 | `rot_be`、`diag_q_rot_input`、`diag8_shared_input`、`history8` |
| B | `first_cue`，coarse 网格；测试时长 4、8、16、32 | A 的四臂，加 `history7_first` |

`diag_q_rot_input` 与 `rot_be` 具有相同的 q 和输入映射 G_R，因此图例标为 “Matched q, same G_R”。`diag8_shared_input` 是八个标量衰减状态，`history8` 保存最新八个事件，`history7_first` 保存最新七个事件和首事件。状态宽度都为八；这不是总计算量和全部状态操作成本完全相等的声明。臂定义见上级目录冻结协议。

两个面板均取 `float64_reference`。Q24 shadow 的数据仍完整保留在原 CSV，未混入此图。图是本轮请求的事后结果展示；模型臂与任务来自先冻结的实验协议，图本身没有被冒称预注册统计检验。

## 统计口径与读图

每个点是八个固定 seed 的原 NMSE 算术均值；误差条为同一组 seed 的样本标准差，`ddof = 1`，不是标准误或置信区间。脚本逐组核对全部 864 个 aggregate profile 与 6912 条原始 per-seed 指标，绘出指定的 32 个均值。它不重新生成 NMSE。图 B 仅使用对数纵轴显示原均值与标准差；没有在 log 空间求均值、静默设置下界或截短误差条。四种测试时长使用 log2 横轴且明确标示原时长。

图 A 显示本次冻结读出对网格变化的敏感性；在 fine grid 上 rot_be 并未优于所有强基线。图 B 显示显式首事件寄存基线保持在约 `1.1e−8` NMSE，而一般旋转终态和滑动窗口都不能在此任务中替代它。两种 history 在训练时长 4 的指标完全相同，图上用嵌套标记和注释说明重合。虚线 NMSE=1 是此零均值输入的理论零预测参考。这些是特定合成任务结果，不扩展为普适架构胜负或 RSI 结论。

所有读出仅在时长 4 的 coarse grid 上拟合一次，之后冻结。本图展示 host reference 的任务分数；另行存在的原生 probe 或 affine-head 数值资格并不把这批任务分数变成 native 学习实验。

## 来源与复现

| 文件 | 固定 SHA256 |
| --- | --- |
| `evidence_v1/aggregate_metrics.csv` | `188cfc15917320e2f02a7026fa6aa7e15fd774838664243086c0de9c214b2b22` |
| `evidence_v1/per_seed_metrics.csv` | `d2e8b975b341c46c5307014d767dae8b6892eac00e0fb160271913ce7259de40` |
| `SOURCE_FREEZE.json` | `4cbde7cf4b18ec09c4a352518dedcc9882b70024064ed63cabaf7d06d14887e5` |

在本 study 目录执行：

```bash
python3 figures/plot_temporal_resolution.py
```

依赖 Python 标准库及 Matplotlib。输入字节不符合固定 SHA 时脚本立即拒绝；绘图后再次检查所有固定输入未变。`PLOTTED_POINTS.csv` 保留全部绘图点对应的原 aggregate 行；`FIGURE_PROVENANCE.json` 记录精度、筛选、统计规则、工具版本、输入、脚本及图文件的 SHA256。绘图脚本只写本 `figures` 目录，不覆盖冻结证据。
