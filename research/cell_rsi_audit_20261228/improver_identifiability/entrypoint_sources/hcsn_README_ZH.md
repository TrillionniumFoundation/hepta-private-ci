# HCSN 初态模型的真实路径采样与训练接线

本目录将既有 E2 特征模型扩展到预先声明的 1–128 步有限时域。
每个输入实际执行一条停止路径，保持从输入 adapter、初态、反馈 rates、特征 readout 到 actor 的计算图。
本目录的输出是冻结媒体 encoder 空间的特征；原始媒体 encoder 与自然 decoder 不在当前计算图中。

## 执行语义

四个输入 adapter 使用显式模态编号；只读当前观测模态的输入特征。
条件与联合状态进入五选一 actor：STOP，或 text/audio/image/video 中一个模态的 refinement。
每次 refinement 在当前状态计算 rates 与时长，在该区间内保持它们不变，调用原 HCSN affine map。
只更新被选模态；未选模态保持其状态。选择 STOP 后不再计算该请求的 actor，到达固定 H 时直接终止。

样本保存所选动作的 log probability，以及在 H 之前实际发生的 STOP 的 log probability。
参数梯度经过所有已执行的连续状态链，包括 rates 对联合前态的依赖。
`forced_paths` 仅用于可重放的资格对照，不能交给 on-policy 训练 surrogate。
继承自 E2 的精确枚举和旧 `run()` 只允许 H=2，较长时域明确拒绝它们，防止静默截断。

## 两种训练目标

固定原始输入 law、外部评分、正 eta 与成本 anchor。`train_step()` 当前使用 anchor=0，令 `W=exp(eta*C)`；
单独的 `gradient_surrogate()` 才暴露一般 `cost_anchor` 参数。
完整 root 风险成本是 `L=log(E W)/eta`。路径导数为 D，完整 actor score 为 S。

- `root_ratio` 使用小批量 `sum(W*D+(W-1)*S/eta)/sum(W)`，对应固定 score baseline b=1。
  它是归一化比值估计，有限批量一般有偏。eta=0 使用单独的期望成本公式。
- 默认 `partition` 使用固定 shift，取得 `E[exp(eta*(C-shift))*D + (exp(eta*(C-shift))-exp(-eta*shift))*S/eta]` 的样本均值。
  在新鲜 IID、on-policy 与合法微分交换条件下，这是 `(1/eta)*grad E exp(eta*(C-shift))` 的无偏估计。

固定 eta、输入 law、目标、shift 和同一可行参数集时，指数矩与 root 成本有相同极小点及内点驻点。
优化动态、梯度尺度与步长仍不同；分别添加相同正则或 weight decay 一般不保留该等价。
`train_step()` 要求 optimizer 恰好包含全部可训练参数；某批路径未访问的模块可能没有梯度，返回值明确列出这些参数。
调用方仍负责新鲜输入抽样、更新期间的参数冻结以及完整外部目标；布尔字段和 hash 不能证明这些统计条件。

surrogate 仅用于一阶梯度，其数值不是评价损失。日志单独报告 detached empirical root cost。
实现使用 `expm1` 处理小正 eta，拒绝不可表示的风险缩放和返回值；这不构成机器级精确无偏或有向舍入保证。
完整统计假设、偏差界、随机 reciprocal 与硬截止代价见
[R3 推导](../sampled_root_training_20261228/SAMPLE_TRAINING_ZH.md)。

## 独立资格设计与证据出口

`qualify.py` 使用公开合成特征、CPU/F64 和固定随机种子，保持 E2 及上游 affine 源不变：

1. 四个观测模态各自的 21 条停止路径，与独立 E2 枚举图比较预测、log law 和成本。
2. 四个输入各采样 97 条实际路径，按观察到的频率加权独立 E2 图；比较全部参数梯度向量。
   覆盖 eta=0、1、1e-8 的 root ratio 及固定 shift=.25 的 partition；任何未接图参数使本项失败。
   这是固定 context 配额的计算图对照，不是 IID 统计置信实验。
3. H=32 的 32 步与 7 步强制轨迹，逐请求独立执行并累积完整 log law；检查未选模态与状态盒。
4. 四个观测模态共 128 请求，修改所有隐藏标签后，路径、预测和 log law 必须完全相同。
5. H=4、128 个 IID 合成 context 样本上的一次真实全参数 SGD 更新，检查梯度接线、有限参数与实际参数位移。
6. 风险中性 surrogate 溢出必须显式拒绝，forced path 不得冒充 on-policy，长时域不得调用两步枚举。

实际执行结果以 `QUALIFICATION.json` 及独立 HeptaRuntime 执行回执为准。
这些检查验证代码接线与有限 profile，不是自然学习效果、泛化、大模型性能或全局最优性实验。
参数梯度对照使用独立完整枚举图，不把它写成全部参数的有限差分检查。

## 已执行的 Colab 结果

2026-12-28，HeptaRuntime 的第四个成功 Colab CPU 作业同时运行 R3 v2 与本目录资格。
实际环境为 Python 3.13.18、PyTorch 2.14.1+cpu；两个 child 均 exit 0，产物已 COLLECTED，runtime 已释放。

| 检查 | 实际结果 |
|---|---|
| 四种 observed × 21 条精确路径 | prediction、log law、cost 最大误差均为 0；每个 context 的概率质量误差不超过 2.22045e-16 |
| 四种梯度模式，分别 388 条真实 sampled paths | 全部 29 个参数张量接图；完整参数梯度向量最大误差 2.91434e-16 |
| H32 的独立逐请求对照 | prediction 最大误差 1.11022e-16；完整 log law 误差 0 |
| 局部状态盒 | 两条强制长轨迹的实测范围为 [0.1928763167, 0.8270660863] |
| 隐藏标签不变性 | H32、四种 observed、128 请求的路径/预测/log law 完全一致 |
| H4 真实训练更新 | 128 个 IID 输入；29/29 参数张量有梯度；参数位移范数 0.0005248637896 |
| 明确拒绝的数值与接口错误 | eta=0 非有限 surrogate、forced path 冒充 on-policy、长时域调用两步枚举均按预期拒绝 |

本目录资格内部耗时 7.8382 秒，含 Python 启动与导入的 subprocess 为 13.3822 秒。
R3 与本目录组合包的执行为 24.4477 秒；整个 plan/execute/collect CLI 合计 205.4395 秒。
这些时间分别计量，没有用内核时间替代完整调度成本。

原始数值见 [QUALIFICATION.json](QUALIFICATION.json)；来源与回读核验见
[CLOUD_VERIFICATION.json](CLOUD_VERIFICATION.json)；共享作业执行/释放记录见
[R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json](../../../research/ndu_portfolio_audit_20261228/R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json)。
回读逐字节核验本目录两源和三个上游依赖，以及四个原始归档/回执。
H=1..128 是接口接受的配置范围；本次实际运行的 horizon 为 2、4、32，没有将 128 个请求写成 H128 执行。

## 复现

需要 Python 3 与 PyTorch。从仓库根目录运行：

```bash
python -m experiments.multimodal_output_portfolio.initial_state_hcsn_sampling_20261228.qualify
```

结果文件绑定本目录两个科学源、E2 model 和上游 affine model/config 的 SHA256。
输出中同时记录实际 PyTorch 版本、运行设备和资格耗时。公开交付不包含自然私有 bank 或训练权重。
