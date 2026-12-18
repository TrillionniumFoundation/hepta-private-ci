# R2：固定表示、同一 ridge 的 stem 消融

**当前状态：冻结后的一次 Kaggle CPU 实验已执行并完整收回；登记后的同源本地复现也已保留。** 36 cases / 108 正式比较：XOR 的 interaction−raw 为 12/12 正下界，线性 raw−uniform 为 12/12，其余为 0。见[实际结果与范围](RESULTS.zh-CN.md)、[云端回执](CLOUD_RUN.json)和[独立复核](RESULTS_REVIEW.md)。

原预运行 MANIFEST/FREEZE 描述 [cfc3613](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cfc3613c71ad22729ae444e0860fa256edb8fb02/research/cell_rsi_20261213/stem_ablation) 的冻结快照；其中 README 哈希属于当时版本。源码与协议未变，当前 README 已补充后运行状态。

本轮只考察固定表示的改变。R1 同时改变目标函数、优化器、策略尺度与正则配置，因此其 IPS/ridge 差异不能单因子归因。R2 的三个训练策略全部调用原封不动的 R1 `fit_ridge`，共同使用同一批 chosen-action reward、相同正则、相同策略尺度与相同拟合维度。

## 研究问题与范围

这个实验检验：在同一个已知合成环境、同一个 ridge 估计器与同一个日志数据集上，手工加入与任务结构相关的可见特征交互，是否改善独立评估中的策略收益；无关交互作为对照。

它是**合成任务上的手工先验正负控制**。交互项不是系统自动发现的 stem；环境、表示和假设族均由研究者预先指定。即使获得正结果，也不构成真实任务、七类细胞、HIA 训练、自动分化或 RSI 的闭合。

## 固定实验配置

| 项目 | 冻结值 |
|---|---|
| Seeds | 1301, 1409, 1511, 1601, 1709, 1801, 1907, 2003, 2111, 2203, 2309, 2411 |
| Regimes | `linear_gap`, `xor_gap`, `unobserved_gap` |
| 每个 case 的行数 | train 1,024；eval 8,192；query 4,096 |
| Ridge | λ = 0.1，intercept 同样惩罚 |
| 策略尺度 | 20.0 |
| Behavior | 两个动作各 0.5，propensity floor = 0.5 |
| 动作成本 | 动作 1 成本 0.03，已计入观测 reward |
| Reward | 与 R1 相同的归一化 bounded reward，范围 `[0,1]` |
| 置信设置 | α = 0.05，108 个预声明比较，minimum gain = 0 |
| Query | 仅报告解析期望收益，不参与拟合、选择、门限或接管 |

这些新 seeds 与 R1 的十二个 seeds 不相交。数据分布、split 编号和 `SeedSequence([seed, regime_index, split_id])` 生成规则沿用固定 R1 helper。R2 不修改 R1 的全局协议；启动前与结束前都核对依赖源码和 R1 协议哈希。

## 三种表示与可见信息边界

原始输入为 `x6 = [1,z0,z1,z2,z3,z4]`。`z` 始终指已观测特征，不是全局 latent 的固定编号。统一 bank 为：

```text
[1,z0,z1,z2,z3,z4,z0*z1,z2*z3]
```

| 策略 | 使用的 bank 列 | 六个 active features |
|---|---|---|
| raw | `[0,1,2,3,4,5]` | `1,z0,z1,z2,z3,z4` |
| interaction | `[0,1,2,3,4,6]` | `1,z0,z1,z2,z3,z0*z1` |
| sham | `[0,1,2,3,4,7]` | `1,z0,z1,z2,z3,z2*z3` |

每个训练策略拟合 `6 × 2 = 12` 个系数。拟合后才把权重放入统一 `8 × 2` 数组，其余两个 feature 行、共四个系数固定为零。这里的“十二个系数”是拟合系数槽位计数，不是 softmax 可识别自由度的声明。

`observed_bank(x)` 只接受已观测的六列矩阵，只计算 `x[:,1]*x[:,2]` 和 `x[:,3]*x[:,4]`。它不接收 regime、latent、reward 或 oracle 值。在 `unobserved_gap` 中，R1 给出的可见输入来自 `latent[:,1:6]`，所以这两个交互项都不会重新引入被隐藏的 `latent[:,0]`。这些表示不会增加超出可见输入的信息。

固定 λ 和策略尺度不会让不同表示的特征分布完全相同。例如乘积特征与单个均匀特征的方差不同。R2 检验的是这三个完整表示在同一拟合规则下的差异，包括其可表示性、尺度与条件数影响；不会把结果误解为只改变抽象“信息量”的纯实验。

## 冻结与正式比较

每个 case 只生成一次训练日志。三个 ridge 拟合都复用其中完全相同的 action、reward、behavior、support 和 row IDs，只更换六列设计矩阵。日志里始终只有被选择动作的观测 reward；未选择动作的 reward 不进入训练。

三个 padded actor 全部构造为 `FrozenActor`，并保存权重和哈希之后，才生成 eval 数据；query 也在此之后生成。三个正式比较使用同一个八维 eval bank、同一批 eval 日志：

1. `raw_vs_uniform`：raw 对均匀策略。
2. `interaction_vs_raw`：interaction 对 raw。
3. `sham_vs_raw`：sham 对 raw。

每个 case 三个比较，`12 × 3 × 3 = 108`。所有 `evaluate_pair` 均使用 `comparisons=108` 与 `alpha=0.05`，保留 R1 的固定样本、冻结策略、正确 propensity 与 iid 合成行假设。比较之间共用 eval 行不会使它们变为独立测试；联合界不要求这些比较相互独立。

没有额外做 interaction 对 uniform 或 interaction 对 sham 的正式检验。“一个比较显著、另一个不显著”不能替代没有声明的直接组间比较。Query 里的四个策略解析期望值只是报告，不产生额外正式接受判定，不用于挑选权重、表示或 seed。

## 存储与计算开销

三者的拟合矩阵都是六列，但统一推理 bank 有八列；padding 并不会让普通 dense matmul 自动变成六维推理。代码记录每个 split 的实际数组 `nbytes`、shape、bank 构造 CPU/wall 时间以及各策略拟合、正式评估和 query 时间。

按 float64 特征数组有效负载计算：

| Split | 原六维矩阵字节数 | 八维 bank 字节数 | 增量 |
|---|---:|---:|---:|
| train | 49,152 | 65,536 | 16,384 |
| eval | 393,216 | 524,288 | 131,072 |
| query | 196,608 | 262,144 | 65,536 |

每行 bank 额外计算两个标量乘积。每个策略拟合十二个系数，但 padded 存储十六个 float64，共 128 字节，相对未 padding 的 96 字节多 32 字节。统一两动作 dense 推理的名义乘法槽位为每行十六个，六维参考为十二个。

这些是数组有效负载与名义运算计数，不是峰值内存、硬件实际指令数或总系统成本。防御性复制、临时数组、标签、allocator、provider 排队等另有开销；其中 bank 日志复制被单独计时。完整计算成本没有进入 utility，不能宣称实际算力或端到端延迟相等。

## 固定依赖与运行方式

依赖是已冻结的两份 R1 源码：

- `decision_credit.py`：`ebc40b0d0ca877f0b23fb22261c84752707f153eb3fdc31c91f6d05d03eda944`
- `decision_experiment.py`：`7919948a7b8b181107b2ce694301b794c20fe745ae1c311769607db16d68bb87`
- R1 canonical protocol：`59a36559d91b3153dd851da7f92d60bf435a8eb54c09db9f9820d80a30bf0205`

把 R2 源码与这两份依赖放在同一执行目录，或者通过 `PYTHONPATH` 指向固定依赖目录。唯一命令行参数是输出路径，不能在执行时改 seeds、表示或科学配置。源码会拒绝覆盖已有结果文件。

本轮已在冻结和审查后按下式执行；复现时使用全新输出目录：

```sh
python stem_experiment.py --output stem_ablation_results.json
```

已交付的 stem_ablation_results.json 包含三十六个 case、全部冻结权重、输入/权重/协议/源码哈希、108 个正式 paired IPS 判定、query 报告以及资源和时序信息。

`PROTOCOL.json` 从源码的字面量协议静态提取；`STATIC_REVIEW.json` 只记录源码解析、非执行编译、静态配置与顺序检查。它不是实验运行报告，也不是运行时测试通过的声明。
