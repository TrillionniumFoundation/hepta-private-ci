# Encoder 初态—Hepta phase—双输出：九组真实训练结果

日期：2026-12-23。**三份固定初始化、三种模型、每组四个 epoch 的 Colab 训练已经完成并通过预先冻结的独立分析。可训练 phase 相对固定 phase 的联合质量平均提高 0.001695574，三个初始化方向均为正；相对直接 MLP 的平均差仍为 −0.001288884。** 这验证了 encoder、真实细胞演化和两个生成头之间的联合学习接线，也给出了当前表示与执行成本的实际缺口。

九组完整结果、45 份 epoch checkpoint、九份逐输入测试预测、全部源码和运行回执都已保存。没有根据测试结果重训、剔除初始化、改变终值质量或替换原负结果。原始 ZIP 为 [hcsn_three_arm_results.zip](evidence/three_arm_training/hcsn_three_arm_results.zip)，独立结果为 [AUDIT_SUMMARY.json](evidence/three_arm_training/independent_analysis/AUDIT_SUMMARY.json)。

## 1. 本轮具体检验的问题

用户提出的路线要求输入经过 encoder 后成为 forward output process 的初值，Hepta Neuron 参与实际生成，最终输出的共同价值反过来训练初态和动力学。本轮将其中可单独检验的一段实现为：

\[
h=E_\phi(x)\in\mathbb R^{16},\quad
s_0=-0.2+0.1\,\operatorname{reshape}(h,2,4,2),\quad
s_K=\Psi_\theta^K(s_0),\quad
z_K=\frac{\operatorname{flatten}(s_K)+0.2}{0.1}.
\]

两个生成头从同一个真实终态产生十类数字 token 分布和 64 个图像像素。每层四个双状态细胞、两层共 16 个状态坐标；所有终态坐标都进入 readout。encoder 是已有的 128→32→16 tanh 网络，输入包含带噪像素与观测信息。模型实际演化后再生成，细胞状态会改变输出及梯度。[设计与导数](DESIGN_ZH.md)、[原桥接实现](bridge.py)。

本轮使用固定 K=4、零运行收益、无时间折扣（折扣率为零）、零资源收费的仿射 NDU 特例，训练最大化终端联合质量。动态 portfolio 选择、风险递归、动作反馈和付费停止继续控制有各自的模型与协议，尚未与这次训练组合。原冻结生成器上的 V2 continuation 实验仍保留原动作空间、质量和价格，不能把这里的训练差值接到其净效用曲线上。[完整控制框架](../ndu_continuation_20261223/FRAMEWORK_ZH.md)。

## 2. 执行前已固定的方法

### 2.1 三臂与初始化

| 模型 | Encoder 与两个 heads | Phase body | 参数及比较意义 |
| --- | --- | --- | --- |
| `plain_mlp` | 更新 | 不运行 | 直接共享 latent 的 5914 参数基线 |
| `phase_fixed` | 更新 | 运行，保持初始参数 | 测试固定连续状态变换后的可训练表示 |
| `phase_trainable` | 更新 | 更新 24 个 drive/coupling 参数 | 测试初态、动力学和输出头共同学习 |

三臂按 seed 1103、2207、3301 分别读取同一旧 checkpoint 的八个 encoder/head 数组，以其原 float32 数值精确提升为 float64。固定 phase 与可训练 phase 的初始 body 逐字节相同。直接 MLP 与非零步 phase 的初始输入输出函数不同，因此相同 encoder/head 权重不能被称作三种模型的函数匹配初始化。

首层外部输入权重 U₀ 保持为零。可训练部分是第一层 bias₀ 的四项、层间 U₁ 的十六项和第二层 bias₁ 的四项。每次更新后施加 |U₁|≤1、|bias|≤4 的预定投影；原解析通道与物理参数保持固定。U₁ 的初始化及平衡中心补偿在 [TRAINING_PROTOCOL.json](TRAINING_PROTOCOL.json) 和 [train_three_arm.py](train_three_arm.py) 中固定。

### 2.2 真实动力学与数值映射

单细胞为

\[
\dot x=\mathrm{drive}-d x-C(x)-B P(x)-v,\qquad
\dot v=\epsilon(x-v).
\]

本轮 d=ε=0.1，b=−0.5，H=1.75，B=6.2594850859985565。Call/Risk 场来自固定源码；区间外使用原常数延拓。一个宏步为 0.1，分两个 RK4 子步。每个宏步先推进低层，再把其当前终点 margin x−b 作为高层本宏步保持的输入。这是实际的逐层 sample-and-hold 离散映射，并非声称精确求解一个同时耦合的多层连续 ODE。

原解析场中的 μ=−0.5、D=0.03125、discount=0.5 等是场构造参数；D 是扩散系数。这里的 phase 运行并未触发 first-passage/reset、age 或 renewal 过程。已有 [固定步长状态界](DISCRETE_STATE_BOUND_ZH.md) 和 [实数离散可逆性分析](INVERTIBILITY_AND_REPRESENTATION_ZH.md) 分别说明其数学性质；它们没有把机器浮点映射证明成全域单射，也不意味着实际优化已收敛。

### 2.3 共同终值与反向信用

记正确 token 的概率为 pᵧ，生成图像为 ĩ，干净目标为 i；像素权重为 wⱼ=1+3iⱼ。归一化加权误差和联合质量为

\[
m=\frac{\sum_jw_j(\hat i_j-i_j)^2}{\sum_jw_j},\qquad
G=p_y(1-m),\qquad
L=-\operatorname{mean}G.
\]

G 对本模型的离散 token 抽样作精确期望；本轮没有用一次采样准确率替代训练目标。pᵧ 与图像误差都参与同一终值梯度。终端 cotangent 通过原 PhaseNetwork 的离散 VJP 返回初态、层间 coupling 和 bias，再返回 encoder。实现属于反向微分/离散伴随；它不支持“无需 BP 即获得训练时间优势”的结论。[真实目标方向导数资格](QUALIFICATION_ZH.md)。

推理输入只包含实际可见观测；正确标签和干净图像仅用于训练与评价。当前联合质量是小型数字任务的明确目标，并没有获得自然语言、音频和视频偏好的自动定义。

### 2.4 曝光、优化与选择

| 预定项目 | 实际执行 |
| --- | --- |
| 数据 | 原 1078 训练、359 验证、360 测试图像 |
| 初始化 | 1103、2207、3301，全部三臂 |
| 更新 | 四个 epoch，batch=32；每臂 136 次 Adam 更新、4312 行训练曝光 |
| 优化器 | lr=0.001，β₁=0.9，β₂=0.999，ε=10⁻⁸，无 weight decay |
| 梯度 | 进入 Adam moments 前按全局 L2=1 裁剪；各臂从零优化器状态开始 |
| 验证 | epoch 0、1、2、3、4 均保存与评价 |
| 选择 | 最大验证 G，平手取最早 epoch；全部九组实际选择 epoch 4 |
| 选择后评价 | 所选 checkpoint 的完整训练与测试分区各评价一次 |

每个 seed/epoch 的训练样本顺序相同，臂执行次序按 seed 轮换。相同曝光和相同 Adam 规则不是相同计算预算。原数据划分已用于此前开发，这次仍是开发研究；已经看过结果的官方 3823 行确认分区也不能再次称为新测试来源。

先在原训练样本上执行短成本 pilot，再公开冻结四个 epoch 的正式协议与九组运行入口。主要公开次序如下：

| 材料 | 公开提交 |
| --- | --- |
| Train-only 实测成本与回收 | `6527d02f17acbf99722fdb55ff8ca31f13093527` |
| 正式四 epoch 协议 | `f330c7040ed18d4510ce69c2659a9b07aa3d6868` |
| 预先固定的独立分析器 | `27e60b11b670953bc1308b765dc49e80d9680f54` |
| 真实运行入口、源身份与冻结回执 | `01f878876464eae77b83fbd2906233e6d130452e` |
| 九组完整原始输出 | `4aa9ca1568462644192631f1535cea9e41e4b042` |
| 首次独立分析全部结果 | `8cc2202d888ee2f379463d859424fb5a7a436392` |

## 3. 结果：小幅动力学学习收益与仍在的基线差距

### 3.1 全部 seed 的主比较与次比较

| 固定初始化 | MLP 的 G | 固定 phase 的 G | 可训练 phase 的 G | 可训练−固定 | 可训练−MLP |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1103 | 0.540346321 | 0.532864767 | 0.534875709 | +0.002010942 | −0.005470612 |
| 2207 | 0.562043831 | 0.563986599 | 0.565561408 | +0.001574808 | +0.003517577 |
| 3301 | 0.584598398 | 0.581183809 | 0.582684782 | +0.001500973 | −0.001913616 |
| 三固定初始化均值 | **0.562329516** | **0.559345059** | **0.561040633** | **+0.001695574** | **−0.001288884** |

主比较隔离的是同一个 phase 初始化下允许 body 学习的作用；在这三份固定初始化及预定四 epoch 内，方向均为正。与直接 MLP 的次比较保留两负一正及负平均值。这里没有添加显著性检验或置信区间：三个模型在同一批 360 幅图像上评价，1080 个 seed-image 预测不是 1080 幅独立图像，更不是大模型随机训练的独立重复。

### 3.2 联合目标以外的完整均值

| 测试指标，三固定初始化均值 | MLP | 固定 phase | 可训练 phase |
| --- | ---: | ---: | ---: |
| 联合期望质量 G | 0.562329516 | 0.559345059 | 0.561040633 |
| 正确 token 概率 pᵧ | 0.591248831 | 0.588549820 | 0.589728149 |
| argmax token 准确率 | 0.700925926 | 0.696296296 | 0.700000000 |
| 加权图像 MSE m，越小越好 | 0.053393165 | 0.054051047 | 0.053184383 |

argmax 准确率和正确 token 概率是不同指标；G 也不能由两个边际均值直接相乘。可训练 phase 的图像误差均值最低，但其正确 token 概率仍低于 MLP，这与联合目标仍有负差相容。[逐 seed 指标](evidence/three_arm_training/independent_analysis/selected_metrics.csv)、[配对比较](evidence/three_arm_training/independent_analysis/paired_comparisons.csv)。

![全部验证时点、逐初始化主次比较与实际训练成本](evidence/three_arm_training/figures/three_arm_training.png)

图左带状范围为三个固定初始化的最小值至最大值，非置信区间；中间保留全部逐 seed 比较；右侧使用对数时间轴。全部九组选择最后一个预定 epoch，而且保存的验证曲线仍在上升。当前证据因此只能评价这个预定训练预算，不能宣布已达收敛质量或理论最优值。

### 3.3 已观察结果的代数分解

在所有九组结束后，另对保留的逐图像指标作对称恒等分解：

\[
G_A-G_B=(p_A-p_B)\left(1-\frac{m_A+m_B}{2}\right)
 -(m_A-m_B)\frac{p_A+p_B}{2}.
\]

| 配对，全部固定 seed 平均 | 正确 token 概率项 | 图像重建项 | 总 ΔG |
| --- | ---: | ---: | ---: |
| 可训练 phase−固定 phase | +0.001115403 | +0.000580172 | +0.001695574 |
| 可训练 phase−MLP | −0.001480524 | +0.000191640 | −0.001288884 |
| 固定 phase−MLP | −0.002593765 | −0.000390693 | −0.002984458 |

最大逐行恒等式残差小于 1.81×10⁻¹⁶。这个事后分解描述已保存的输出差值，既没有改变模型，也不是结构参数的因果归因。它提示后续应预先设计表示/分类和重建的诊断，不能用已看过的测试差值来筛选下一版测试样本。[完整分解及所有 seed](evidence/three_arm_training/figures/posthoc_diagnostics.json)、[画图与分解源码](plot_training.py)。

## 4. 参数确实更新，独立核验有明确范围

独立分析器在运行前公开，首次分析通过原有规则。它核对了全部 45 份 checkpoint、九份测试预测、输入 ID、所有保存的验证标量与最早最大值选择规则、136 次更新及 4312 行曝光。逐行重算 pᵧ、argmax 正确性、加权 MSE 和 G，与保存指标的差为零。

固定 phase 的 body 变化为零，两个 phase 臂的初始 body 相同；可训练 phase 的 body 参数变化 L2 分别为 **0.119123861、0.084556403、0.109198793**。encoder 与 heads 的变化也分别非零。U₀ 始终为零，所有可训练参数满足预定 box；九组投影触发计数均为零。它证明这些运行实际发生了学习，而不是只计算解析算子或空训练循环。

保存的评价轨迹汇总包含 775,920 个 endpoint x 和 4,965,888 个 RK4 stage x，常数延拓触发计数为零。可训练 phase 的已记录 endpoint 范围约为 [−0.365878,−0.0314205]。这些是预定评价时点的范围，不代表所有训练 mini-batch 的每一个 stage 均被独立重放，更不构成全域不变区间证明。

独立分析使用保存的验证标量复原选择规则，没有重新执行每一步 Adam；也没有另写第二个 phase 数值内核。状态范围和工作计数是对原运行记录的一致性检查。根节点另核对原 ZIP 的大小、SHA-256、全部 133 个成员的安全路径与 CRC、132 个 manifest 条目、九份执行源码、三份固定物理源码，以及九组/45 checkpoint/九份预测的完整性。[根节点归档核验](evidence/three_arm_training/root_archive_verification.json)。

## 5. 成本：当前逐样本 phase 是必须修复的瓶颈

| 当前实现，三固定 seed 均值 | 每臂四 epoch 训练秒数 | 所选测试前向 ms/图像 |
| --- | ---: | ---: |
| MLP | 0.153074 | 0.004902 |
| 固定 phase | 31.997552 | 5.409629 |
| 可训练 phase | 31.670969 | 5.433803 |

这里的训练时间为各臂登记的训练循环；完整科学任务还包括资格、验证、选择后评价和归档前处理，共 **304.847007 秒**。正式 payload 用时 **307.871346 秒**。训练运行采用 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0 的 Colab CPU 环境；实际观测到两个 OpenBLAS 后端均为一线程。[执行状态](evidence/three_arm_training/execution_status.json)、[成本与更新明细](evidence/three_arm_training/independent_analysis/costs_and_updates.csv)。

一次 K=4 的 phase 前向每图像执行 256 次 cell RHS、288 次 scalar channel、64 个 RK4 cell 子步，完整保存原离散 VJP 需要的 trace。登记 dense MAC 为 5872，直接 MLP 为 5792；这种 MAC 差只覆盖稠密乘加，无法代表解析指数场、Python 对象与循环、stage 保留和伴随的真实费用。固定 phase 为取得 encoder 梯度仍调用完整原伴随，并计算未更新的 body 梯度；该费用保留在计时中。

所选测试计时每 seed 只发生一次，不是配对重复的内核 benchmark。当前 MLP 已向量化，phase 仍逐样本运行并保存完整 trace；因此这个结果是必须处理的实现瓶颈，而不是 Hepta 动力学相对所有 MLP 实现的固有时间下界。

下一步的批量前向资格已在任何候选执行前另行公开冻结 [QUALIFICATION_PROTOCOL.json](../ndu_hcsn_vectorized_20261223/QUALIFICATION_PROTOCOL.json)：保留实际上下层次序、所有 RK4 stages、endpoint、通道和 trace；先检查输出等价，再在相同已冻结参数与输入上比较真实时间。这个工程实验不会改写以上九组结果，也不能先把尚未测得的速度写入本表。训练伴随的批量化有独立的导数和成本验收要求。

## 6. 对原研究目标的增量与下一段工作

这一阶段完成了真实的 encoder 初态→Hepta phase→token/image heads→共同终值→初态及 body 梯度→参数更新→验证选择→完整测试的链路。相对固定 phase 的收益说明允许合法动力学参数学习在此预算内有用；相对 MLP 的结果要求继续改进表示与训练，而不能直接宣布更强模型已成立。

从这里推进用户提出的动态 output portfolio，至少需要将实际动作/反馈/预算/mask 接入受控细胞输入、保留该输入的 VJP、按生成器版本更新 continuation，再让推进/发射/停止决策参与实际联合目标。四模态 worker 已有这些字段，但当前 phase 桥的 U₀ 固定为零。[四模态接口及真实资产状态](FOUR_MODAL_CONNECTION_ZH.md)。

理论上已得到有限风险递归下的 [路径策略费用与精确 softmax/Rényi 关系](../ndu_continuation_20261223/NDU_POLICY_REGULARIZATION_ZH.md)，以及 [critic 动作误差振幅到有限预算路径损失的传播界](../ndu_continuation_20261223/NDU_CRITIC_PROPAGATION_ZH.md)。这些结果提供可检验的接口与误差条件；它们没有为当前非凸训练给出全局最优性，也没有把动作依赖的未来状态或重新训练的数据分布自动固定。

HIA 可承担预算、可行动作和控制核的明确执行语义。已有 HIA 控制核已真实驱动另一组冻结生成路径，其同进程 benchmark 也保留了相对预备 NumPy 的额外时间。本轮 phase/encoder/伴随仍由 Python/NumPy 执行，尚未成为全 HIA 训练系统。[HIA 实际性能与边界](../ndu_continuation_20261223/inference_benchmark/RESULTS_ZH.md)。

## 7. 原件身份和复核入口

| 对象 | SHA-256 |
| --- | --- |
| 正式训练协议 | `91729152650dce04a93568daddd61e5cd0fd258534186042b9d9e546adee8aa9` |
| 正式 trainer | `94ee4b2b25e81097a5e1ab69edc9a2a23ba4f1b0eb6dcbd8bbd5f20946d1009f` |
| 实际入口，70,268 B | `96fef806e86c4024a31e40b678312c1415319b4e1aef4fbd2c5184e517d78371` |
| 完整原始 ZIP，4,002,316 B | `f369c7e1c82fbb8168579fc35c79149ca24704c7b5c7a4d6997004027957f87f` |
| 预先固定的独立分析器 | `6e13f0160047b9bf1b50c84f661db9834c5f78ddd69433f51ae73e7b622fc43f` |
| 独立分析汇总 | `626a7ecf6968422598cde7ac373f02fcbc4733d9cb28f1d653e579a7a70088d4` |

HeptaRuntime 请求为 `hcsn-three-arm-54bd-96fef806-v1`，adapter job 为 `f52c6bff-6a5b-4559-92f6-9ca7de440f5b`，最终 `COLLECTED`；提交一次、运行时提交一次、释放一次，所属云资源已在 2026-12-23 08:48:10 UTC 停止。期间本地环境重连未触发第二份训练任务。[完整公开执行回执](evidence/three_arm_training/public_execution_receipt.json)。

先核对完整 ZIP 的 SHA-256，再解到新的空目录。`training_outputs/FILE_MANIFEST.json` 是 trainer 的内部清单；外层清单还绑定运行包装、日志和资格，两个层级不能混淆。独立分析还读取原确认归档来核对旧数据与模型身份，其 SHA 为 `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`；它不是本次训练输出 ZIP 的 SHA。

从仓库根目录执行，输出路径使用尚不存在的新目录：

```bash
python3 research/ndu_hcsn_bridge_20261223/analyze_training.py \
  --results /path/to/verified_training_archive/training_outputs \
  --original-archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --training-protocol research/ndu_hcsn_bridge_20261223/TRAINING_PROTOCOL.json \
  --output /path/to/new_training_analysis

python3 research/ndu_hcsn_bridge_20261223/plot_training.py \
  --analysis /path/to/new_training_analysis \
  --output /path/to/new_training_figures
```

以上复核不重新训练，也不改变保存的 checkpoint、选择规则或预测。图及事后代数分析的单独来源身份见 [figures/manifest.json](evidence/three_arm_training/figures/manifest.json)。
