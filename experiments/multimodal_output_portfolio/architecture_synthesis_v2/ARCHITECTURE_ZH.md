# 基于 Hepta Neuron 的全模态 NDU 训练与推理：统一问题、已证部分与实施接口

## 1. 研究结论与当前依据

用户提出的方向可以形成明确的研究与工程问题：输入 encoder 给出受控生成系统的初始状态，Hepta 动态核描述生成状态演化，NDU 负责跨时段与跨模态信用分配，控制器决定继续生成、分配计算、调用哪个模态模块以及何时停止。训练需要同时学习生成能力与控制能力；推理需要在固定参数下求有限预算控制。

目前已完成的有限算子、实际向量反传与硬输出有限支持研究，足以支撑实现这条路线。它们尚未给出通用全模态模型、任意输入上的全局最优策略或相对最强同预算基线的普遍优势。这些判断由不同实验出口决定，不能用参数数量、源文件数量或一次算子一致性相互替代。

本文对研究分支的固定引用为 d93e498ff4df653dc4f761618b120945caaeb176；对主分支新增 HCSN/HIA 材料的观察固定为 344e8317b04e63c78678af79519049d8dd2f02b4。它不是将仍在变化的远端称为已永久审完，也不把主分支只读文档审阅说成该新增全部执行路径的独立复验。原始工具时间戳保留；本文不以远端机器日期替换用户客户端日期。

## 2. 必须分清的三个数学对象

### 2.1 初始状态与效用边界

设原始输入为 X，编码器得到 h_0 = E_phi(X)。这可以作为 forward state 的一部分。完整状态建议写成

S_t = (h_t, o_t^text, o_t^audio, o_t^image, o_t^video, b_t, r_t, m_t, clock_t)。

其中 o 是已生成的输出或其可恢复状态，b 是关于未观测内容和任务的 belief，r 是剩余计算与交付预算，m 是输入缺失/观测掩码。first-passage、reset、refractory 等事件变量也必须纳入使转移闭合的状态。

h_0 不是 backward utility Y_0。Y_0 是给定终端评价、动态规律与控制后求出的值；把 encoder 结果直接当作待最大化效用的已知初值，会混淆 forward 初值问题与 backward 边界问题。训练样本的目标输出只用于允许的监督/终端评价，不能在推理时成为初始观测。

压缩 embedding 是否足够 Markov，需要验证或者引入 history/belief；它不是 encoder 的存在自动保证的性质。

### 2.2 输出组合的两种含义

随机动作组合 pi_t(a|S_t) 表示在若干继续动作与 Stop 之间的条件分布。连续资源组合 w_t 表示把算力、时长、带宽或输出细化预算分给多个模块。二者不同：

- pi 的风险来自条件动作和后续生成分布。
- w 会改变 forward 的漂移、扩散、事件率、可达输出与成本。
- 多模态一致性属于联合终端效用/状态约束；不能仅把四个独立分数平均后称为全局最优。
- 如果允许同时执行多个模态，action 应表示实际联合动作或资源向量，不能把互斥动作的 simplex 概率误当作并行资源比例。

Merton 的贡献在这里是动态预算和风险敏感控制的结构类比。输出不是可交易资产，质量也不是自融资财富；原金融模型的闭式比例不能直接移用。经典来源：[Merton 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)。递归效用的连续时间背景可参考 [Duffie–Epstein 1992](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。下面的具体模型是本项目的构造，不声称由这两篇文献直接证明。

### 2.3 固定生成参数与训练参数

推理问题是在 theta 固定时优化可执行策略；训练问题是在同一个外部效用准则下改善 theta、编码器 phi、动作 actor 与价值估计器。联合参数优化一般非凸。可计算的策略评价、梯度与局部改进，不等于整个参数空间的全局最优训练。

NDU aggregator 的偏好、任务评价与费用规则应独立固定或由明确的外层校准问题学习。允许模型任意调大自己的效用输出，会使所谓“全局 NDU 改善”变成分数重标定。价值 critic 近似的是 continuation value；它不能同时自由定义成功的含义。

## 3. 可实施的有限时域模型

先采用可以逐节点检查的有限状态/有限事件近似，而不是先假定无限维 HJB 已可求解。记动作后的事件分布为 p(xi|s,a)，下一状态为 T_theta(s,a,xi)。终端值由固定的联合任务评价 G 产生。

本仓当前的两原子 C0 核可写为

(1 + rho) y + kappa y^3 = m - A tanh(z)^2，

m 为规范化事件值均值，z 为明确事件坐标下的回归斜率。对两个不同事件坐标，z=(v_1-v_0)/(x_1-x_0)。rho、kappa、A、原始权重、事件坐标和子值都必须有清楚的 owner 与导数语义。

若当前费用在该隐式逆外，动作值就是 Q_a=y_a-c_a；费用不能移入隐式方程。C0 不具备一般现金平移不变性，移动费用会改变目标和导数。Stop、terminal、root 和 critic 的费用也应保持各自原位置。

对固定动作概率，使用

CE_eta(pi,Q) = -(1/eta) log(sum_a pi_a exp(-eta Q_a)), eta>0。

从终端到根递归计算，最后再按原定的 context aggregation 评价初始输入分布。当前代码的各层 CE、原始 mass normalization、C0 逆和费用必须全部进入同一个计算图。

### 3.1 反向链为什么可实施

记 D=1+rho+3*kappa*y^2。对独立参数扰动，

D dy = dm - tanh(z)^2 dA - 2 A tanh(z)(1-tanh(z)^2) dz
       - y d rho - y^3 d kappa。

如果 m 或 z 的事件权重、坐标、状态依赖于参数，右侧必须继续传播；“固定 utility mapping”并不意味着删除其状态导数。shared-state 的间接路径与显式参数路径要各计算一次，不能遗漏或重复。

CE 的 value 导数为风险后验 w_a proportional to pi_a exp(-eta Q_a)。如果 pi=softmax(l)，则

partial CE / partial l_a = (pi_a-w_a)/eta。

当 l=alpha Q+b 时，全导数为 w+(alpha/eta)(pi-w)，而不是只取风险后验。alpha=eta 且 b 固定时存在特殊简化；实际 critic 输出 Q_hat 与真实 Q 不一致时，这个简化不能直接套用。

对于参数依赖的硬输出分布，固定有限支持可用概率律导数：

partial CE / partial theta =
sum_o w_o partial G_o/partial theta
- (1/eta) sum_o w_o partial log p_theta(o)/partial theta。

若输出候选 G_o 固定，仍有第二项。确定 argmax 解码的局部路径导数常为零；不能把一个连续代理的梯度称为原硬 argmax 目标的梯度。需要声明新随机硬输出律、离散梯度估计器，或者明确连续训练目标与硬评测的关系。

## 4. “最优组合”需要求哪个优化问题

### 4.1 不带组合惩罚时会退化

固定动作值 Q 和 eta>0，CE_eta(pi,Q) 对 pi 是凸函数。因为 sum pi_a exp(-eta Q_a) 不小于最小 exp(-eta Q_a)，有

CE_eta(pi,Q) <= max_a Q_a。

因此自由 simplex 上的最优值就是最佳动作；多个最佳动作并列时，其混合也达到相同值。希望出现稳定的非退化组合，需要真实资源约束、覆盖约束、探索需求或显式组合惩罚。

### 4.2 明确的 KL 组合目标

一个可单独求解的新目标是

F(pi;Q,pi0) = CE_eta(pi,Q) - tau KL(pi||pi0)，
pi 属于 simplex，pi0_a>0，tau>0。

它与旧 CE 目标有不同的经济/算法含义。不能把加 KL 后的值和旧目标混在同一收益列。tau 是效用单位的正则化强度；它不是免费消失的数值参数。

令 a_i=exp(-eta Q_i)。利用 -log m = sup_{t>0}(log t + 1 - tm)，得到精确的全局降维：

sup_pi F(pi)
= sup_{t in [1/max a, 1/min a]}
  {(1+log t)/eta + tau log sum_i pi0_i exp[-t a_i/(eta tau)]}。

固定 t 的最优 pi_i(t) 与 pi0_i exp[-t a_i/(eta tau)] 成比例。区间可限制到上述范围，因为任意联合最优点的 t=1/(sum pi_i a_i)，且加权平均位于 min a 与 max a 之间。

这里交换的是两个 supremum，未使用不成立的凸凹 minimax 交换。全局最大值在紧区间达到。此一维函数仍可能非凹；找到一个驻点不够，需要全区间上界/下界、branch-and-bound 或等价的完备验证。普通 softmax(Q/tau) 是期望收益加熵问题的解，并非此 CE−KL 问题的一般解。

全局 portfolio 求解器与 actor 网络可分工：求解器给出有限菜单上的目标分布，actor 学习近似；其投影误差要在固定外部效用上重新评价。共享头投影可能使部分终端变差，不能凭每个独立节点的最优改进推出共享网络整体必然改进。

## 5. 连续时间路线及其所需条件

在受控 forward SDE dS=b_theta(t,S,u)dt+sigma_theta(t,S,u)dW 下，可研究

Y_t = G(S_T) + integral_t^T f(s,S_s,Y_s,Z_s,u_s)ds
      - integral_t^T Z_s dW_s。

若 Markov、可容许控制、动态规划与必要的适定性/比较条件成立，值函数满足相应半线性受控 HJB：

0 = partial_t V + sup_u {L^u V + f(t,s,V,sigma_u^T grad V,u)}，
V(T,s)=G(s)。

预算状态属于 L^u；可停止问题需障碍条件；真实跳跃/reset 模型需跳跃生成元与相应 backward jump 项。仅写出 Brownian 方程不能覆盖 first-passage/reset 全部语义。

本仓 cubic 耗散与有界 tanh 风险项可以作为候选 driver 的结构，但 cubic 不是全域 Lipschitz。需要给出有界终端、适当的单调耗散、系数增长、控制紧性和可积性条件，或者声明并维护有界可行域。forward 若再依赖 Y、Z，则成为 fully coupled FBSDE，适定性还需额外条件。

当前 h=1 的离散 C0、特定事件坐标与一个连续 BSDE 的时间细化极限不是同一个已证结论。要证明收敛，应先固定步长缩放、事件矩、Z 的单位与费用缩放，再证明一致性、稳定性和比较原则。有限图精确求导不会自动给出这一极限。

因此近期工程以有限图为可执行核心，同时给连续控制保留明确的方程和条件；任何“全局最优”声明都要写出菜单、状态域、时域和数值误差。

## 6. 已有实际证据怎样支持实现

| 层次 | 固定实际证据 | 可支持的结论 |
| --- | --- | --- |
| C0 / CE 标量与完整反向 | positive_kernel_finite_horizon_v1 中的原始 typed calls、有限差分和严格标量参考 | 已声明标量域与有限图的导数/数值资格 |
| MM4 向量反向 | mm4_native_reverse_20261227_9325，17 个物理图、136 LINEARIZE、8 VJP，四方向两步长 | 实际生成、物理、策略、embedding 反传接线；使用新非零 probe 与固定 tanh 连续终端 |
| 硬输出随机律 | hard_output_gradient_20261227，54 参数、270 目标评价、26 项检查 | 固定有限硬候选支持上的解析信用分配与单步提升 |
| 硬律共享头投影 | recursive_hard_law_control_20261227 及 strict_reference_v1 | 显式规范化字值概率律下的正投影收益下界；保持其严格目标身份 |
| 七窗口准备 | 实际 recovery producer MF ce2abc2d...；七个窗口与 collect normal 均 exit 0 / complete / durable | 原样本选择上的 28 个观测 payload 准备完成；后续 encoder / four-arm / release / score 各需实际记录 |
| HIA phase | main 344e8317... 的 hia_phase 材料 | 有界 Q24 单 cell phase 的真实原生代码路径与有限轨迹比较 |

MM4 README 的“未执行 codec”需要精确更正：源码 load_public 在 codec_hooks 内做了 8 次已有公开输入解码。该资格未做硬输出序列化、未读取私有硬 target、未执行基础 encoder 本体或其权重反向。源码实际调用与费用统计必须分别报告。独立审阅不等于在本地重新下载/复验完整 937 MB 原始 archive。

既有 B2 的 shared recursive NDU 为 0.7401673022938778；相同口径 external CE 为 0.8021760374608686，最强固定静态菜单为 0.8164151459538317，差为 -0.01423910849296306。这个负结果要保留。增加 NDU 或改风险参数不能替代对同一固定外部质量/费用准则的改善。

## 7. 下一次训练与评测的最小闭环

1. 固定监督训练目标的数学定义、原始 development target 对齐、mask、归一化与每模态权重。七样本 prospective target 保持封闭，不能用于调目标或选步长。
2. 继承原 B2 checkpoint；若使用非零 probe，明确其与可部署模型的差异。共同参数、固定参数与允许更新块必须逐一声明。
3. 在同一输入与同一目标上构建完整 finite graph，执行实际 native forward/VJP，完整保留参数/状态导数及实际费用。
4. 固定一次更新步长和投影规则；相同容量 Direct arm 使用同一训练预算和外部评价。若运行多个候选，预先冻结并完整报告。
5. 先独立生成全部四臂输出并回读，再释放目标并评分；实际未完成 encoder、generation 或 score 时保持对应阶段未完成。
6. 评价包括四模态质量、跨模态一致性、延迟、内存、总计算和真实拒绝/停止行为。质量相近时比较成本；成本相近时比较质量。
7. 接受/拒绝按固定准则，拒绝时保留失败并回滚。新增数据或更改方法形成下一版实验，不覆盖旧证据。

七个视频只有两个 participant clusters，不能当作七个独立总体样本，更不能作为 foundation 泛化结论。若费用已经大于可获得的质量增量，Stop 成为最优是合理结果。需要设计具有可测 value-of-compute 的任务来检验动态分配，不能人为删除强静态基线来制造优势。

## 8. HIA 的具体作用

HIA 最适合承载计算密集且接口明确的 kernel 与状态机：Hepta forward/implicit solve、事件状态更新、有限图 VJP、概率/风险归约、预算与 owner 检查、共享参数更新和回滚。Python 参考可以用于独立数值校验与实验编排；语言迁移应逐个对照相同语义。

主分支已有 Q24 插值与 moving-implicit phase 的实际直接机器码材料。后者是 3 blocks / 313 operations、21,912 字节 ELF；记录了 7×256 次原生 phase 调用。它不是 MM4/NDU 整条训练流水线的 HIA 实现，也没有证明全部目标 ISA/GPU 或完整 borrowed-buffer 机器语义。

每个待迁移 kernel 应绑定：状态/参数 ABI、dtype 与舍入、事件律、费用位置、正常/拒绝返回、VJP owner、允许的内存/时间上界，以及相同负载的实际测量。HIA 的机器码性能和可检查接口有工程价值；语言本身不提供缺失的学习信号、语义知识或全局最优证明。

原 MCP hia_describe 一次返回内部错误，仅证明该次发现失败。主分支保存的实际 HIA 编译/执行证据仍需独立对待，不能由一次接口失败推断 HIA 不可用。

## 9. 来源与状态纪律

固定源码与实际输出入口：

- [研究分支 d93e498...](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d93e498ff4df653dc4f761618b120945caaeb176/experiments/multimodal_output_portfolio)
- [实际 MM4 向量资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d93e498ff4df653dc4f761618b120945caaeb176/experiments/multimodal_output_portfolio/mm4_native_reverse_20261227_9325)
- [硬输出有限律](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d93e498ff4df653dc4f761618b120945caaeb176/experiments/multimodal_output_portfolio/hard_output_gradient_20261227)
- [硬律控制及严格投影参考](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d93e498ff4df653dc4f761618b120945caaeb176/experiments/multimodal_output_portfolio/recursive_hard_law_control_20261227)
- [主分支 HIA phase](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/344e8317b04e63c78678af79519049d8dd2f02b4/research/hcsn_foundation_20261227/hia_phase)
- [HCSN 架构审阅及能力范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/344e8317b04e63c78678af79519049d8dd2f02b4/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md)

本轮持续吸收同一分支和远端目录中已经实际完成的并发工作；发现已有执行后停止重复候选。源码审阅、计划、实际执行、完整归档读回与任务效用改善分别记账。未完成的理论、质量和集成问题继续以具体实验或证明出口推进。

