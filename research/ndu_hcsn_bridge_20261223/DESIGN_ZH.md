# Encoder 初态与连续细胞联合输出训练

本阶段让真实 encoder 产生 Hepta 细胞初态，连续细胞状态演化后生成数字 token 分布和图像，联合质量梯度再返回 encoder 与动力学参数。它接续冻结生成器外部的 V2 continuation 实验；新模型、目标和评价独立登记，不替换此前结果。

## 固定实现与初态

参考三源固定在 main 17568f4011b1947a3731dbc764689244b6ef0ac5，身份见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。FixedUpperModel 提供解析 Call/Risk 场，PhaseCell 提供两状态连续场，PhaseNetwork 提供按层 sample-and-hold RK4 和准确离散 VJP。它不是同时多层连续 ODE，也不执行 first-passage/reset 或 refractory-age renewal。

原 encoder 为双 tanh，128→32→16。令 h 为 16 维输出，按固定顺序映射到两层、每层四个细胞的两个坐标：

$$
s_0=-0.2+0.1\,\operatorname{reshape}(h),\qquad
s_0^\ell\in\mathbb R^{4\times2}.
$$

tanh 保证初态在 [−0.3,−0.1]，处于通道内部 b=−0.5、H=1.75。三个 checkpoint 的全部训练输入实测 x 在 [−0.29998032,−0.10002171]，25872 个初态 x 均未落入常数延拓区。该结论只涉及初态；后续轨迹另行检查。

外部输入为零，首层 U₀ 固定为零。动力学训练只更新 bias₀、U₁、bias₁，共24参数，研究域为 |U₁|≤1、|bias|≤4；物理参数、边界和风险权重固定。平衡中心用于初始化，不保证训练后仍在同一 Hopf 区域。

## 演化和真实 readout

每个宏步先更新低层，再将其当前终点 margin 作为高层本宏步保持的输入。K 步后：

$$
s_K=F_\theta^K(s_0),\quad
z_K=(\operatorname{flatten}(s_K)+0.2)/0.1,
$$

$$
p=\operatorname{softmax}(W_Tz_K+b_T),\qquad
\widehat y=\operatorname{sigmoid}(W_Iz_K+b_I).
$$

两个 heads 来自原真实 checkpoint。零步恢复原 draft 函数，但浮点舍入需实测；非零步输出必须读取实际细胞状态。当前任务仍为 digits 双输出，不代表自然文字/声音/图像/视频模型已完成。

## 联合目标与完整梯度

对标签 l 和干净图像 y，采用原任务的联合质量：

$$
G=p_l(1-E),\qquad
E=\frac{\sum_k(1+3y_k)(\widehat y_k-y_k)^2}{\sum_k(1+3y_k)}.
$$

这个量精确积分 token 抽样的正确性。推理仅接收带噪声输入；标签与干净图像只进入训练和评分。固定宏步预算下最大化 E[G] 属于零运行收益、零价值折扣的仿射 NDU 特例。

令 a、q 为两个 heads 的 logits，则

$$
\partial_{a_j}G=(1-E)p_l(\mathbf1_{j=l}-p_j),\qquad
\partial_{q_k}G=-2p_l\frac{(1+3y_k)(\widehat y_k-y_k)}
{\sum_r(1+3y_r)}\widehat y_k(1-\widehat y_k).
$$

两个 heads 给出终端 latent cotangent g_z。终端状态 cotangent 为 reshape(g_z/0.1)，经 PhaseNetwork.pullback 得到初态与动力学参数 cotangent；encoder latent 的 cotangent 为 0.1·flatten(g_initial)，再通过两个 tanh 回传。

代码最小化负的 batch 平均 G，因此使用上述梯度的负号并除以 batch 大小。这是完整离散伴随/反向链，不是已经替代反向传播。物理参数、随机 first-passage 和 reset 的导数未因本资格而自动完成。

## 已执行的无训练资格

协议在执行前固定，原结果见 [qualification.json](evidence/qualification.json)。

| 检查 | 结果 |
| --- | --- |
| 全16初态坐标、24个body参数 VJP | 最大 scaled 误差约1.011×10⁻¹⁰ |
| 联合G对8个权重块、3个body块及输入的方向导数 | 最大 scaled 误差约5.855×10⁻¹¹ |
| 2+2宏步与完整4步前向 | 位级相同 |
| 分段参数伴随拼接 | 最大差约5.56×10⁻¹⁷ |
| 零步与新binary64 draft | 最大差≤5.56×10⁻¹⁶ |
| 零步与旧float32 draft | 最大差≤5.94×10⁻⁷ |

encoder、body、heads 和输入梯度均非零。该资格验证接线和导数，不预测训练后质量一定改善。K=4每样本执行256次cell RHS、288次scalar channel、64个RK4 cell子步，登记dense forward MAC为5872。指数函数、stage保存和伴随不能视为零费用。

## 三臂训练的比较意义

| 臂 | Encoder与heads | 连续细胞body | 检验内容 |
| --- | --- | --- | --- |
| 原MLP draft微调 | 更新 | 不使用 | 原共享latent基线 |
| 固定细胞body | 更新 | 运行但固定 | 固定连续表示的作用 |
| 联合细胞body | 更新 | 更新24参数 | 初态与动力学共同学习 |

三臂从相同原checkpoint的encoder/head出发，使用相同训练样本曝光与更新规则。非零细胞演化使初始函数不同，额外参数和零更新质量都需明列。MLP使用直接向量化前向与梯度，不加入零步PhaseNetwork的逐样本trace开销。

相同样本曝光不等于相同计算预算。应报告训练/推理墙钟、NFE、channel evaluations和预定评价时点的质量。原静态T、V2及带refiners的完整生成器仍是原研究对照；少了refiner的新MLP draft不能被称为原任务最强静态对照。旧dense MAC价格也不能覆盖新细胞全成本。

训练规模先由原训练数据上的前反向 pilot 估计，再公开冻结四个 epoch、batch=32、三个种子及五个验证时点。HeptaRuntime 的真实 Colab 九组运行已经全部完成并独立核验，保存全部45份 epoch checkpoint。可训练 phase 相对固定 phase 的 G 平均差为 +0.001695574，相对直接 MLP 为 −0.001288884；逐样本 phase 的实际时间仍远高于向量化 MLP。[完整结果、成本与复核](TRAINING_RESULTS_ZH.md)。原1078/359/360划分已经用于开发；这仍属开发实验。已观察过的3823行不能重新标为新确认。

## 自然四模态连接点

既有typed worker提供initial/advance/head和真实codec，其中advance目前为MLP。已保存的first12不等于完整EPIC64 bank或四模态训练完成。完整资产、自然输入和目标原件核验后，可接入同样的初态、演化、readout、VJP接口。

加入动态继续选择时，每次实际细胞推进、head发射、控制调用及必需解码都须进入预算。生成器更新会改变continuation，应绑定新版本、重新产生训练响应并重新评价；旧V2价值头不能直接用来宣布新细胞模型最优。
