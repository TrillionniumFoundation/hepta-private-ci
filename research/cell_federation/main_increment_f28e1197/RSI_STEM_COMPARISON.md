# RSI HCSNStem 与三状态数值组件：固定版本独立补审

日期：2026-12-27，America/New_York。审阅者：`/root/learning_literature`。

**结论：支持把原 RSI 分支的两状态事件／完整 latent HCSNStem 作为共享 Cell 骨干的结构主线；现有证据不支持“已经找到全局最优骨干”“三档容量都必要”或“foundation 能力已经成立”。** 三状态参数场／compact 实现继续适合作为有明确物理语义的控制、数值算子及对照。两者的状态方程、输入信息和验收任务不同，不能用同一个 HCSN 名称互借质量或稳定性结论。

本次仅审阅固定源码与原始聚合记录，做参数算术、来源字节哈希和指标方向核对；没有重建大模型、下载 GB 权重、重跑训练或原评测，没有修改根工作树或推送。以下历史实测均来自固定对象的作者执行记录，不能记为本次新实验。

## 1. 固定对象与来源核对

- main：`f28e1197b52d6351b4fd90cd3e5409912c761b93`，核查 [BRANCH_FOLLOWUP][M1]、[ARCHITECTURE 第 0 节][M2]，以及实际三状态参数场／compact／adapter 源码。
- RSI：`143a05e75e0c2bc3bb2b7d23196316dff5968eb0`，分支名 `research/hcsn-rsi-stem-20261227-49878`。未追踪新 HEAD。
- 独立重算 config/model/trainer 下载文本的 SHA-256 与 Git blob，三项均与 GitHub 对象及历史训练协议绑定的源码 SHA-256 一致。这排除了仅凭后来的报告描述猜测训练器的情况；不代替远端 checkpoint 再哈希。
- 配套 JSON 保存 32 个精确 commit/path/blob、实际阅读范围、参数算式、原始聚合指标和 6 个重新计算的比例核对。

main 的修订方向与实际源码一致：旧事件骨干确实存在，不能把后来的四标量数值参数场称作首次三档共享 stem。

## 2. 实际三档结构：不是三状态格点表

真实 campaign 配置为 input_dim=8，drive/prediction/value 三个 raw head 的维度为 4/4/1。每层包含四个独立稠密矩阵 drive/time/gate/out，各为 D×D 并带 D 个 bias；输入投影、各层、读出全部参与前向。没有用不参与计算的 padding 凑参数数。[配置][S1]、[模型][S2]、[运行原件][S4]

| 档位 | 层数 L × 宽度 D | 重算参数 | 每会话动态状态标量 | 仅稠密矩阵每事件前向 FLOPs |
|---|---:|---:|---:|---:|
| 0.1B | 24 × 1024 | 100,780,041 | 49,152 | 201,361,408 |
| 0.5B | 30 × 2048 | 503,599,113 | 122,880 | 1,006,702,592 |
| 1B | 38 × 2560 | 996,582,409 | 194,560 | 1,992,381,440 |

参数式为
\[
P=4L(D^2+D)+9D+9(D+1)=4L(D^2+D)+18D+9.
\]
动态状态是每层两个 [B,D] 数组，boundary b 与 ready a；FP32 时单会话状态字节数分别为 196,608、491,520、778,240。FLOPs 是按矩阵乘加各计一次的公式估计，未包含 RMS、指数、scan、角色导出、回放或编辑，并非实测吞吐。

输入 [B,T,input_dim] 经投影与各层后产生完整 [B,T,D] hidden。层内先做无可学习参数的 RMS normalization，再由 drive/time 构造 renewal 流，boundary 经 sigmoid gate 与 out 矩阵混回残差 hidden。可选语言 wrapper 使用另外的 embedding/readout 和不同深度 preset；不能把这三份报价域权重直接称作语言 foundation checkpoint。[模型][S2]

### 方程和精确流的条件

冻结当前层输入后，Call/Put/hit 记为 c/p/f，状态满足：
\[
\dot a=0.5-(0.5+f)a,\qquad
\dot b=-0.75b+0.1875fa+\frac{0.75}{16}(3c+9p).
\]
原方程的区间更新是三角仿射映射，可结合扫描；源码在近共振处以截断级数稳定求值，因此这里的解析精确性不表示浮点执行逐位精确。源码为此**移除了同层旧 boundary 对当前 rate 的反馈**。这是新的受限架构族，不是原 QVI、Brownian first-passage 或三状态移动边界系统的等价展开。[模型][S2]

实际内部持有时间为 \(dt=0.05+0.95\,\mathrm{sigmoid}(time\_pre)\)。它由输入条件化，不自动等于物理事件间隔。顺序 scan 为 O(T) 工作；现有便携 parallel scan 为 O(T log T) 工作、O(log T) 深度。不得称作已实现融合、线性工作的 GPU scan。

从实际状态方程可得到一项窄的解析判断：在同样的层内输入、rate、duration 下，两条状态轨迹之差的生成矩阵为
\[
G=\begin{pmatrix}-0.75&0.1875f\\0&-(0.5+f)\end{pmatrix},\quad 0\le f\le1.
\]
其无穷范数矩阵测度不超过 −0.5，故精确实数流满足
\[
\|\delta s_N\|_\infty\le e^{-0.5\sum_tdt_t}\|\delta s_0\|_\infty.
\]
这是本次从源码方程作的解析推论；**不覆盖输入敏感度、多层 residual 混合、Cell 反馈、量化误差或切换／reset**。它也说明单个局部状态会遗忘初态，不能用“持续状态”代替带检索、撤销和来源的长期记忆。

### 完整 latent 与现有数值组件的具体区别

| 项目 | RSI 两状态事件骨干 | main 三状态数值组件 |
|---|---|---|
| 输入与表征 | 领域前端；完整 1024/2048/2560 latent | 四个已定义标量 signal/target/uncertainty/budget |
| 动态核心 | 每层每通道 b/a，冻结率仿射流 | x/v/b，端点隐式 Euler 和实际根残差检查 |
| 当前作用 | 事件表示、独立任务读出、共享权重与私有状态 | 14 通道声明规则、物理状态控制、有限目标编辑 |
| 参数扩容 | 实际加深／加宽 dense 表示 | 大格点场提高相同数值规则的分辨率／存储；compact 为 1438 参数 |
| 可复用点 | 完整 latent、输入适配、typed heads、状态／generation 接口 | 可达控制反解、Call/Risk 物理含义、有限数值误差和回放 |
| 尚不能推出 | 通用语义、正迁移、最优规模 | 通用输入 encoder、共享语义或 foundation 训练成功 |

实际 `StructuredStem.step` 只把 14 通道中的前两个作为 drive/boundary 控制传入 HCSNCell。compact 每次家族事件最多读 232 个存储系数。固定 main 还已有 `AnalyticHCSNBank` 的批量 64 次二分及残差检查，应承认这项数值工程进展；它仍未把四维规则变成完整事件表征。[参数场源码][M3]、[compact 源码][M4]、[adapter 源码][M5]

## 3. BP、finite-difference 与 ridge 必须按阶段分开

| 阶段 | 源码实际做法 | 能支持的结论 |
|---|---|---|
| 三档首轮主体编辑 | 显式 CE/MSE 局部导数；head 权重反馈；drive/time 固定入射状态的一步中心差分；gate 局部导数；轮换列 ridge；完整前向缩步／接受和回放门 | 未调用训练 autograd、跨层 BP 或 BPTT；仍是有标签的局部目标学习 |
| Prediction residual | 冻结主体，流式中心化 FP64 矩；标准化特征 ridge/eigensolve；截距不正则；新头落为 FP32 | 固定特征读出可不用 BP；没有新增主体表征学习 |
| worker cost/exit | 冻结主体与 seed 固定的 16→D 前端；cost 为加权 SVD ridge；exit 为 FP64 Newton IRLS、预条件 CG 与 line search | 不是两个头都一次闭式解决；logistic 迭代显式使用梯度／曲率，但无端到端 BP |
| 独立信用方向审阅 | FP32 shadow 上用全目标 autograd 与局部 proposal 比较，再恢复临时参数 | 确有 BP 诊断；没有把诊断梯度写入历史训练权重 |

首轮 ridge 解对 bias 使用权重正则的 0.01 倍，不同于 residual 阶段的不正则截距。其有限差分固定上一 b/a，默认步长 0.002，不是整条序列的导数；局部出层矩阵的归一化转置反馈也是启发式。每次候选还需重新跑完整模型，可能多次缩步。因此“没有全局 BP”不能直接换成“无导数”“无训练”或“总耗时优于 BP”。[训练器][S3]、[首轮解释][S24]、[residual fit][S7]、[中心矩][S8]、[worker fit][S12]

历史 100M 方向诊断 12/12 对总训练目标下降，但 drive/Value 各只有 11/12；源代码明确调用 `torch.autograd.grad` 并恢复参数。它没有关闭角色冲突、泛化或同任务同墙钟 BP 对照问题。[诊断说明][S17]、[实际源码][S18]

## 4. 真正的质量证据与负结果

### 4.1 三档首轮冻结 TEST 均没有击败强基线

TEST 为 1261 窗口、116,012 个预测 scalar、只有 9 个 Value 终值。全部为固定历史数据、单 seed；各模型按 DEV 选择 step64，不能把更晚 last128/192 的改变量归给 best64。[完整 JSON][S5]

| 方法 | 预测标准化 MSE | 预测原单位 MSE，bp² | Value MSE，USD² |
|---|---:|---:|---:|
| 100M all | 0.812991218 | 2.635283754 | 213.164810 |
| 500M all | 0.668074726 | 2.096499928 | 295.988982 |
| 1B all | 0.721504038 | 2.288152829 | 154.761869 |
| 100M head-only | 0.738596790 | 2.382725395 | 159.433530 |
| persistence／训练 Value 均值 | 0.134104873 | 0.439024988 | 133.143102 |

500M/1B drive 分别有 32/15 个 Q24 范围违例；persistence 预测也有 169 个范围违例。范围合法性与数值误差分别报告，不能用某个 baseline 越界抹掉全部误差劣势。

最后累计尝试／接受为 64/46、128/110、192/156；last 相对初值净变化为 42,867,251、314,457,142、500,835,016 元素。它们证明有真实数据驱动修改，不是主体收益证明。所记训练循环 76.843/239.445/610.086 秒不包含全部准备和项目开销，也没有同预算 BP 比较。[运行索引][S4]

### 4.2 读出改进真实，但主体贡献很小

100M residual 对 persistence 的标准化 MSE 改善 6.2540%，原单位 MSE 只改善 0.6279%，MAE 反而变差 6.1484%。已编辑主体与同初始化主体相比，标准化 MSE 仅改善 0.0666%、原单位 MSE 仅改善 0.0404%；内部 CV 反而略偏向初始主体。小 ridge 候选明显过拟合，失败项仍在候选表中。[100M 原始比较][S9]、[解释][S26]

| residual DEV 方法 | 标准化 MSE | 原单位 MSE，bp² | 标准化 MAE |
|---|---:|---:|---:|
| persistence | 0.014598458050 | 0.034267031024 | 0.069185809612 |
| 100M initial | 0.013694584571 | 0.034065622232 | 0.073460572912 |
| 100M edited | 0.013685464579 | 0.034051865640 | 0.073439624446 |
| 500M initial | 0.014058635498 | 0.034022384315 | 0.070903538715 |
| 500M edited | 0.014059841716 | 0.034022210496 | 0.070903779834 |

500M 编辑主体的标准化 MSE 反而高 0.00858%，原单位 MSE低约 0.00051%；指标次序混合，不支持稳定主体或尺度优势。[500M 原件][S10]

还必须保留强历史输入对照：72 个系数的 current8+lag1，DEV 原单位 MSE=0.03389755072、MAE=0.07082298782，两项优于 100M residual。其标准化 MSE=0.01371492452 略逊。这个对照是在看到早期 DEV 后提出的探索诊断，不能当新的盲测，但足以说明不能只和弱绝对水平头比较后宣称昂贵主体必要。[lag 对照][S11]

全 TRAIN 为 121,187 次转移呈现、56,417 个唯一时间戳对；DEV 为 3105 次呈现、1629 个唯一对。窗口重复不能变成独立样本。父模型及归一化跨折固定并有历史曝光，所以仍是条件式回顾性读出实验。旁路、增量目标、FP32 头和训练覆盖同时改变，不能把全部改善归于 HCSN 主体。[100M 协议说明][S26]、[500M 说明][S27]

100M/500M 成对完整 135 窗口 GPU 数值重载有记录；分别只改 4100/8196 个 Prediction 元素。1B all 仅确认完整物化及 8 窗口重载，all/init 完整成对验收未完成，initial 第二采集段终态未知。[制品索引][S6]

### 4.3 Worker 是真实角色分化，尚无明确正迁移

DEV 6682 条执行中，log-MSE：metadata 1.480105852、100M initial 1.472041948、100M transfer 1.477938430；Brier：0.062108509、0.069527403、0.069526997。编辑主体迁移在耗时目标上不及初始主体，退出概率上 metadata 明显更好。[metadata 原件][S13]、[initial 原件][S14]、[transfer 原件][S15]

未来采集后的离线 replay 主 cohort 为 207 条、72 种输入。100M 对 metadata 的 log-MSE 为 2.195096990 对 2.234800495，Brier 为 0.062968969 对 0.063025467，但 binary log loss 为 0.246830830 对 0.243126336，较差；新 request group 次群的 Brier 也较差。报告明确 online_prediction、prelaunch_decision、calibration_claim、semantic_task_success_or_utility_claim 均为 false。[未来报告][S16]

这些输入是 16 维执行元数据，T=1 冷状态，不读取任务文本；退出码不是语义成功。六臂完整 26,712 条历史 TEST 尚未评分，56 项合成资格通过不能代替真实评价；1B worker 原 fit 有 PCG 残差门失败，修订的 TRAIN-only 资格不等于新 fit 已执行。[总报告][S22]、[预测试审阅][S23]

## 5. 对下一代骨干的具体选择依据

**优先复用两状态骨干的工程合同，不转移未经证明的质量。** 完整 latent、领域前端、小角色头、每 scope 私有状态、source／generation 绑定、候选编辑与恢复比四标量规则场更贴合用户要的 agent 轨迹接入和 Cell 分工。建议从可承担的最小实例做固定任务比较，尚无证据默认选 0.5B/1B。

实现时保留四条边界：

1. **表示与内存分开。** 同时保留真实当前输入旁路；长期 MemoryRead 另设带来源、版本、撤销的可寻址机制。短期 renewal 状态不是通用记忆。
2. **数值 profile 分开。** 完整 latent 可走 shared_encoder 的 4096 宽度端口，但不取消 legacy 256 端口或其他精确学习后端的 feature 上限。已记录 BF16 streaming／batch hidden 最大差 0.013671875；raw/tanh 导出要各自训练与验收头，不能静默切换。[runtime 源码][S19]、[资格说明][S20]
3. **控制算子保留独立角色。** 三状态 x/v/b 的可达控制、相位和 Risk/Call 可作为专用 Cell，使用独立状态和时钟。若需要重置、first-passage 或自主振荡，应采用相应合同和证明，不能由两状态仿射扫描代替。[架构族说明][S21]
4. **速度按完整任务成本判定。** 固定 raw/lag、metadata、初始主体、head-only、同位置 BP 等强对照；同步测量特征 forward、ridge/IRLS、回放、缩步、存储和推理。已有 HIA 的个别算子资格不能自动变成两状态 dense/gate/scan 的原生执行资格。

物理共享 bundle 已有 100M/500M 原始回执，证明多个领域视图可共享同一份 blocks；不同领域仍各自前向、状态隔离。18 个完整容器含 best/last、角色变体、对照和 bundle，不能说成 18 个独立成功 foundation。[制品索引][S6]

## 6. 本次能结束的审阅与仍需实证的项目

此次结束的是：固定分支三档架构真实性、训练路径分类、历史质量／负结果和相对数值组件用途的独立来源审阅。没有发现需要撤销 main 第 0 节结构选择修订的证据。

仍未证明的是：主体学习超越廉价强基线的稳定收益、十一角色的跨任务表示、独立未来用户效益、长期信用分配、改进器自身 RSI、生产 owner/admission/journal/CAS 接线，以及 BP 替代的同质量总成本优势。用户数、参数量、容器数、训练目标下降或本地数值资格都不能独立关闭这些项。

## 精确源码与证据身份

以下给出主要对象的 Git blob；配套 `RSI_STEM_COMPARISON.json` 的 `source_manifest` 包含全部 32 项路径、完整 commit、URL 和阅读范围。

| ID | 路径 | Git blob |
|---|---|---|
| S1 | `tools/hcsn/rsi_stem_20261227/config.py` | `2d8cece354840fc1aa952d3d54ea67e97fe9d892` |
| S2 | `tools/hcsn/rsi_stem_20261227/model.py` | `978240b3aeb21d5bc2149ae051bc70ab84251bb5` |
| S3 | `tools/hcsn/rsi_stem_20261227/weight_edit_train.py` | `bb517b7988de6d936f041c6185d78f4cea284abd` |
| S4 | `research/hcsn_rsi_stem_20261227/RUN_INDEX_stage64_128_192.json` | `b30d89f0d7bcc2f405ad05822b5fb72506d0b45e` |
| S5 | `research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json` | `a73af4a73ca249006b05ec9f95c4d941fbb08bfa` |
| S6 | `research/hcsn_rsi_stem_20261227/MODEL_ARTIFACT_INDEX.json` | `e2db6db6f2fbf5856479f9d9de4d89718395f0ee` |
| S9 | `research/hcsn_rsi_stem_20261227/prediction_residual_phase/COMPARISON.json` | `079b8d6215b2c70d701729b0342e60d3175e7cde` |
| S10 | `research/hcsn_rsi_stem_20261227/prediction_residual_scale_extension/stage_500m_v1/STAGE_REPORT.json` | `136feffd3b96f9a921cf190824d60b6d267eb2a8` |
| S12 | `tools/hcsn/rsi_stem_20261227/worker_cost_phase/fit.py` | `92a9a31634f4980dede6d52b3528987a884d2deb` |
| S16 | `research/hcsn_rsi_stem_20261227/worker_prospective_evaluation/REPORT_V1.json` | `7e09078e5ad2f1f35eca110ce8c0fc9f92c121fb` |
| S19 | `tools/hcsn/rsi_stem_20261227/shared_latent_runtime.py` | `87071bfe653c87a6952c547d37aae97857dfd017` |
| M3 | `tools/hcsn/foundation_20261227/model.py` | `9d322a0bc27388fe8adb9066a7665277905bdbb1` |
| M4 | `tools/hcsn/foundation_20261227/compact.py` | `486db31d4b9b7c753c06802f3dc7102e22dada55` |
| M5 | `tools/hcsn/foundation_20261227/hcsn_adapter.py` | `122ac77a0a66aa5a1f8846166b8e11b1110d8518` |

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/config.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/weight_edit_train.py
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/RUN_INDEX_stage64_128_192.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/MODEL_ARTIFACT_INDEX.json
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/prediction_residual_phase/fit.py
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/prediction_residual_phase/common.py
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_phase/COMPARISON.json
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_scale_extension/stage_500m_v1/STAGE_REPORT.json
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/lag_history_phase/README_ZH.md
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/worker_cost_phase/fit.py
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/worker_cost_phase/results/metadata_report.json
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/worker_cost_phase/results/0p1b_initial_report.json
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/worker_cost_phase/results/0p1b_transfer_report.json
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/worker_prospective_evaluation/REPORT_V1.json
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/credit_direction_review/README_ZH.md
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/credit_assignment_review.py
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/shared_latent_runtime.py
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/SHARED_LATENT_RUNTIME_ZH.md
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/ARCHITECTURE_FAMILIES_ZH.md
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/HCSN_Stem_Architecture_Audit_20261227_ZH.md
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/worker_retrospective_evaluation/ROOT_PRETEST_REVIEW_ZH.md
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/WEIGHT_EDIT_REVIEW_ZH.md
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/train_stem_campaign.py
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_phase/README_ZH.md
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_scale_extension/stage_500m_v1/README_ZH.md
[M1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md
[M2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/research/hcsn_foundation_20261227/ARCHITECTURE.md
[M3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/model.py
[M4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/compact.py
[M5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f28e1197b52d6351b4fd90cd3e5409912c761b93/tools/hcsn/foundation_20261227/hcsn_adapter.py
