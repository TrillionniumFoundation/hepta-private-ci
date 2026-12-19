# Natural36 原数组完整性与只读指标复核

## 当前结论与证据范围

固定研究快照 `1623d7d57460810f42101669b00e70ed435f0f16` 的
`desktop_admission_v3/results/desktop_science_20261217_v1/` 已含完整 **11 件、5,469,231 B** 原件。
本次先以 `git archive` 取得该目录，再核 11 个 Git blob、原 manifest 的 10 个 payload 大小/SHA256、四个 NPZ 的 ZIP CRC，并以 `allow_pickle=False` 逐个完整读取数组。`outputs.npz` 为完整 2,945,275 B，符合原 SHA256；不是此前回收的前缀。

因此，旧 `_transport/README.md` 的“仅 5 件”与旧 CURRENT_STATUS 的“outputs 只有前缀”，对该固定快照已经过时。历史下载、上传和 reconciliation 失败仍保留；本次没有重放这些作业。

机器可读结果在 [REVIEW.json](REVIEW.json)，便携程序为 [recompute_original_arrays.py](recompute_original_arrays.py)。原 11 件、原科学源、原 admission、模型权重和旧运行记录均未改动。没有模型执行、训练、随机抽样、远端 H 访问或新科学样本。

| 原 NPZ | 完整读取的数组数 | 本次检查 |
| --- | ---: | --- |
| inputs.npz | 14 | 原标准化统计、特征、后验与条件；预处理图像字节摘要 |
| noises.npz | 12 | 已存 flow noise、posterior epsilon 和原 RNG state 字节；未恢复或运行 RNG |
| outputs.npz | 615 | 41 份已有生成/基线数组作为输入；574 份派生指标数组独立重算 |
| paired_effects.npz | 138 | 每噪声配对差与跨三噪声的逐图像均值全部重算 |

实际 `result.json` 指向的 admission 为 37,193 B、SHA256 `7065e79927b01ec4b8a769d8d17152fdcdf314fd09d9c4415c2fd1ab92052371`。本次核对该 admission 与当前保留的 `run_quality.py`、`quality_metrics.py`、`quality_contract.py`、`quality_components.py`、`PROTOCOL.md`，全部匹配原准入身份；没有拿后改的指标定义冒充原定义。

## 重算定义与结果

MSE 在标准化特征空间计算。余弦先用原 mean/std 逆变换，再与八张图的原 raw CLIP gallery 比较；排序采用原 stable argsort。matched/cyclic 按同一 seed、posterior、步数及图像顺序配对。1,264 次指标/汇总比较的最大绝对误差为 **9.992007221626409e−16**，整数和布尔指标完全相等。浮点指标比较阈值预设为 2e−11。

后验拆分和标准化也作了检查。NumPy 与原 Torch CPU 的 `exp` 可有 float32 舍入差；从已存 epsilon 重算 sampled context 的最大差为 9.5367431640625e−7，低于单独声明的 2e−6 阈值。此近似检查不替代字节身份：36 组实际使用的 context/noise 与 before/after 摘要均精确匹配原保存数组。

下表是三噪声、八固定图像的描述性均值，matched 的 R@1 全部为 1：

| posterior | 完整网格步数 | 标准化 MSE | raw target cosine | 每组 batch NFE |
| --- | ---: | ---: | ---: | ---: |
| mean | 1 | 7.534132143 | 0.819443487 | 2 |
| mean | 7 | 1.050456147 | 0.887361418 | 14 |
| mean | 25 | 0.972216844 | 0.887468003 | 50 |
| sampled | 1 | 7.494113722 | 0.813381714 | 2 |
| sampled | 7 | 1.086306670 | 0.881294592 | 14 |
| sampled | 25 | 1.008880596 | 0.881378570 | 50 |

标准化零基线 MSE 为 1.029228218、raw cosine 为 0.717248036、R@1 为 0.125。两种 posterior 的 7 步 MSE 都高于零基线；25 步低于零基线。identity_copy 的 MSE=0 只作代数校验。

cyclic 的原目标 R@1 在全部组中为 0，移动条件目标的平均 rank 为 1，说明生成特征确实跟随给定条件。7 步 matched 相对 cyclic 的平均 MSE 改善为 mean 2.286082180 / sampled 2.254106180；25 步为 2.207342810 / 2.174414547。完整配对值保留于 JSON。

7→25 的 matched 平均余弦增益很小：mean 约 0.000106585，sampled 约 0.000083978；R@1 没有变化。第三噪声的平均余弦反而分别下降 0.000517503 和 0.000691318；每个噪声也有部分图像下降。所有原 seed 和负比较保留。增加网格步数并未给出逐图像、逐噪声一致改善。

原 ledger 的 792 batch NFE、6,336 sample NFE 与 1,083,095,433,216 counted dense MAC 重新核对通过。这是原实际调用/形状的数学 MAC 计数，不是新硬件性能测量。三次噪声重复共享八个目标，不能当成 24 张独立图像；本检查不增加总体泛化或四模态质量证据。

## 1/7/25 为什么不能当作同一轨迹前缀

真实 `run_quality.py` 对每个步数重新构造 `FlowDecoderAdapter`，并调用 `sample(context, init_noise=initial)`。原 upstream `FlowDecoderAdapter.sample` 克隆同一初噪声，调用 `make_timestep_grid(0.0, 1.0, device)`，积分完整网格后才返回最终特征。

原 upstream `flow.py` blob 为 `1a159225ca2c8322f024a24d00e5d55afc52e662`，该身份在原 admission 中绑定。`make_timestep_schedule` 使用 `linspace(0,1,steps+1)`；`FlowSampler.step` 已有实际一步推进原语。本冻结设置 `noise_scale=1`，因此生成路径时间 u 与其 signal-fraction τ 相等。

本次进一步检查全部 792 个原 trace 事件：每组都从保存的初噪声开始；7 步首次推进到约 1/7，25 步首次推进到约 1/25。12 个 seed/posterior/context 组合的首次更新状态摘要全部不同。原目录没有保存中间状态张量，只有这些调用摘要和最终数组。因此不能从原 7 步终点继续得到原 25 步终点，也不能将其终点质量直接标作在线 STOP action values。

## shared-prefix 适配的准确接口缺口

已有 `FlowSampler.make_timestep_grid` 和 `FlowSampler.step` 可以复用；缺的是持久化 cursor、终止语义和控制器接线，无需把现有一步积分原语重写成新算法。以下是下一阶段接口合同，不是已运行的新作业。

本实验的 encoder 输出 posterior context，flow 初值另取已保存的噪声；二者共同进入生成过程。可以把 context、当前 flow 张量、路径时间和预算组成控制信息态，但这里没有训练“输入直接变成唯一生成初值”的新 encoder，也没有学习同状态 critic。

| 接口 | 必须保留或验证的内容 |
| --- | --- |
| `begin(context, initial_noise, master_grid, bindings) -> cursor` | 固定一次主网格；保存实际 float32 `z_flow`、当前 index/u/τ、grid_pos、context、class/null-class、模型/统计量/源身份、CFG/precision 配置、预算与累计费用。摘要绑定实际张量，不能以摘要代替可恢复状态。 |
| `advance(cursor, target_index) -> cursor, receipt` | 对同一主网格区间逐次调用已有 `FlowSampler.step`；不重新初始化噪声，不重新平均分配剩余网格；逐段记录输入/输出摘要、真实 conditional/unconditional NFE、MAC、wall time 和控制器开销。 |
| `finish(cursor, terminal_rule) -> output, receipt` | 明确提前停止的最终输出规则。若直接输出 τ<1 的状态，它不是原 τ=1 输出分布；若定义一次现有 Euler terminal step 从当前 u 到 1，则要计入其两次 CFG forward，且这是新的混合网格结果。更一般的 decoder/completion kernel 及其费用同样必须真实执行和计费。 |
| `value(cursor, legal_actions) -> conditional joint action values` | 输入同一可观测状态、合法 mask、剩余预算、终止规则和共同度量；原 36 个完整网格终点不能充当这些条件值。真实媒体目标通常不可在在线推理时当作已知质量标签。 |

shared-prefix 的验证应先比较“同一 25 步网格一次执行”与“同一网格分段 1+6+18 推进”的状态/终点与实际费用，再讨论自适应策略。该验证需要新的中间状态捕获和已准入模型执行；本次未启动。若控制器改选 `u_next`，那是另一种明确的自适应网格控制，不能借用旧 1/7/25 结果证明其收益。生成路径时间、决策步和实际墙钟时间也必须分别记账。

## 便携复核

在仓库根目录，使用 Python 3.10+ 与 NumPy，给一个尚不存在的输出路径：

```sh
python -B experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/posthoc_review_20261218/recompute_original_arrays.py --output /tmp/natural36-array-review.json
```

程序不导入 Torch、科学 runner 或模型模块，不调用 RNG，不写原数据目录；输出路径已存在时拒绝覆盖。`REVIEW.json` 记录本次复核脚本 SHA256、原件身份、源绑定、数值误差和完整描述性分组。原 generated arrays 是复核输入，不能把派生指标复算写成独立复现了模型 forward。
