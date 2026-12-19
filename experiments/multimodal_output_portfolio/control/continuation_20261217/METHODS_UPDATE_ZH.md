# 从 Merton 类比到可训练的多模态 NDU 控制器：公开基线与实现更新

本页记录 2026-12-17 的方法更新。公开文献与作者源码只用于确定对照和实现边界；本文推导与 Hepta 实现建议分别标明，没有把作者报告的指标写成本仓复现结果。当前主工作区离线、ROG 写入返回 ENOSPC；本页不增加科学 trial。

## 1. 结论和研究对象

以 encoder 的输出作为生成过程初始条件，再用递归 NDU 控制生成资源和联合输出，在数学上可以形成明确的随机最优控制问题。真正需要优化的是生成过程的行动及其终端联合输出：包括继续哪个通道、推进多久、增加哪个分支、是否共享计算，以及何时支付必要解码费用并结束。

这里的 portfolio 应被定义为生成行动和计算资源的配置，输出是这些行动共同诱导的随机结果。文字、声音、图片、视频各有语义和时序结构；它们不能仅靠把四个质量分数当成可交易资产，就继承金融投资组合的最优性结论。

Merton 的正式原文为 Journal of Economic Theory 3(4), 373–413 (1971)，DOI [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。本次重新核对了出版者的书目信息；MIT 的开放馆藏是其 1970 工作论文版本。我们的 Merton 特例推导仍以仓内既有 THEORY/技术文档为准，不声称本次重新获取了出版者付费全文。

[现有全局 NDU 技术补遗](../global_ndu_20261216/TECHNICAL_NOTE_ZH.md)和[完整轨迹 CE 推导](../global_ndu_20261216/trajectory_ce_flattening/)已给出相关的目标、概率律与梯度条件；新更新不替换它们。

## 2. 2026 年公开方法对当前路线的影响

| 公开方法 | 本次直接核实的范围 | 对 Hepta 下一步的影响 |
| --- | --- | --- |
| MUNI，NeurIPS 2026 | 作者页面标注会议并展示 image/text/audio 的共享 latent 联合生成；官方代码和已固定权重仍是本项目已有组件 | 保留其真实跨模态生成任务作为后续 backbone 对照；当前 image feature 自重建不能替代该任务，也不能替代视频 |
| MPC-Flow，ICML 2026 | PMLR 正式页面、作者仓库的 toy MPC 全文及 FLUX2 MPC 核心函数 | 需要比较滚动控制与摊销策略，不能仅把“最优控制指导 flow”本身列作新贡献 |
| UniDFlow，ICML 2026 | PMLR 正式页面及作者项目页面 | 分离任务 adapter，再对同一条件下的输出做偏好对齐，是可比较的训练设计；作者页面当前仍标注代码/权重即将发布，不能列为已可运行基线 |

来源：[MUNI 作者页面](https://muni-proj.github.io/)、[官方实现](https://github.com/KAIST-Visual-AI-Group/MUNI)、[NeurIPS 2026 官方目录](https://neurips.cc/Downloads/2026)；[MPC-Flow 正式出版页](https://proceedings.mlr.press/v306/webber26a.html)、[作者实现](https://github.com/alexdenker/MPCFlow)；[UniDFlow 正式出版页](https://proceedings.mlr.press/v306/susladkar26a.html)、[作者项目页](https://plan-lab.github.io/projects/unidflow/)。

本文没有重跑这些作者模型或验证作者的榜单数字。MPC-Flow 的正式 PDF 和作者 PDF 获取均失败，OpenReview 返回验证页；下述实现分析只使用已成功读取的正式摘要与固定作者源码，不推断未读的定理假设。

## 3. 对照必须计入真实控制成本

本次直接读取 MPCFlow commit **bf2cfc6a1cabd0b77cb80b8eb21b088960086e6c**：

- 2DHexagon/mpc_receding_horizon.py，blob 7ca4caa1a9f6b4e6aab1bbd45e382dec1c3a9356，全文已读。
- FLUX2/flux2/mpc.py，blob b17f6e8160425807ef68ec89d5387cd8558208dd，MPC 函数及相关调用/梯度位置已读，不宣称对该仓做过全量审计。

FLUX2 的这条 MPC 实现固定当前 flow 预测构造 terminal estimate，再优化一个 latent correction。每个 inner iteration 仍执行 VAE 解码、任务损失反传和 Adam 更新。因此“没有反传整个 flow trajectory”与“完全没有反向计算”含义不同。[固定源码](https://github.com/alexdenker/MPCFlow/blob/bf2cfc6a1cabd0b77cb80b8eb21b088960086e6c/FLUX2/flux2/mpc.py)

从该实现直接推得：一次满足运行条件的 MPC 调用若有 \(m\) 次 inner iteration，其 VAE forward 次数为

\[
N_{\mathrm{VAE}}=m+\mathbf 1_{\{\text{任务损失需要 base image}\}},
\]

有 \(m\) 次损失反传和 \(m\) 次 correction optimizer step。这个计数是函数内控制流的推论，不是 GPU 实测时间，也不外推为整条 pipeline 一定调用多少次 MPC。

Hepta 对照的预算应至少分别记录：backbone forward、decoder forward、decoder backward、scorer/critic 调用、策略调用、分支探索及复制、实际 wall time、峰值内存、输出编码和交付。如果某一方法只算 flow NFE，而把内部重复解码或评分省略，质量/预算比较就改变了约束问题。

我们的 85 参数策略可以在冻结 backbone 的阶段避免其梯度图，但在线输出与外部评分仍有真实成本。离线训练成本需要另记；摊销到很多请求后可能划算，不能直接登记为零。

## 4. 一个可实现的总体形式

下列是本项目的建模建议，而非上述论文的已证明结论。令

\[
S_t=(z_t,h_t,B_t,\mathcal M_{\rm obs},\mathcal M_{\rm req},\tau_t,\mathcal C_t).
\]

其中 \(z_t\) 是生成状态，\(h_t\) 是 Hepta neuron/必要信念状态，\(B_t\) 是剩余资源，\(\mathcal M_{\rm obs}\) 与 \(\mathcal M_{\rm req}\) 分别是已观察和必需输出模态，\(\tau_t\) 是物理/生成时间，\(\mathcal C_t\) 是已实际发生的成本。仅有 encoder latent 通常不足以确定剩余预算、终止费用和已做过的生成工作。

初值为 \(S_0=I(E_\psi(x),\text{任务约束},\text{实际资源})\)。encoder 是否保留任务信息要单独测试；无法辨别的输入不能由后续 portfolio 优化凭空区分。后续动作 \(a_t\in A(S_t)\) 控制 drift、noise、模态推进、候选/细化与 STOP。对允许的扩散子类，可以写成

\[
dS_t=\mu_\psi(t,S_t,a_t)\,dt+\sigma_\psi(t,S_t,a_t)\,dW_t,
\]

并附带真实资源更新与 reset/jump/termination 规则。离散 token、视频时序和 first-hit 更新不需要强行写成同一个连续欧氏坐标；实际部署可以使用具有明确转移核的混合过程。

递归 NDU 需要声明具体 aggregator。其一种 BSDE 表述是

\[
Y_t=G_\omega(S_T,y_{\rm req})
+\int_t^T f(s,S_s,a_s,Y_s,Z_s)\,ds-\int_t^T Z_s\,dW_s.
\]

训练/推理的控制目标是最大化 \(Y_0\)，同时满足逐路径预算和输出完成约束。\(G_\omega\) 的评价依据与训练参数必须分开，避免模型通过修改自己的评分函数抬高目标。一般 \(f\) 的最优控制求解、训练梯度与数值稳定性均要验证；把不同形式都简称 NDU 不能使它们自动等价。

Duffie–Epstein 的 Stochastic Differential Utility, Econometrica 60(2), 353–394 (1992) 是连续时间递归效用的经典来源。本次已读其摘要和作者合作者提供的原文文件入口；没有声称本项目任意神经 aggregator 自动满足其存在唯一性与动态规划条件。[原文入口](https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf)

## 5. 四模态 portfolio 必须保留输出任务

若请求明确需要四种输出，优化器不能通过把昂贵模态的权重置零而把缺失输出登记为最佳组合。可行终止状态必须满足所有必需输出存在，并先为其 decoder/序列化费用预留资源。

这使得 portfolio 权重主要表示后续 refinement/计算的配置；必需输出的存在性由约束保证。只有用户任务本身允许任选模态时，是否输出某一模态才进入动作空间。视频还需要跨帧、跨片段及声画同步状态；把视频拆成独立图片不会自动保留这些任务条件。

当前 147 参数 actor 已具有 decoder reservation、learned STOP 与预算终止的区分。下一真实模型 adapter 应保持这种语义，并用模态名称显式映射顺序；不能把仓内不同数组顺序直接接入动作 bitmask。

## 6. 首个训练闭环：固定环境下的 85 参数策略

先保留原 held-clock count/gap rollout，不改变决策时点或原观测历史：

\[
\phi=\theta_{42:127}\in\mathbb R^{85},\qquad
\psi=(\theta_{:42},\theta_{127:})\in\mathbb R^{62}.
\]

冻结 \(\psi\)，包括 encoder、物理参数及 decoder。在固定共同历史 \(H_k\) 和已选动作 \(a_k\) 后，转移核 \(q_\psi(\cdot\mid H_k,a_k)\) 对 \(\phi\) 的条件 score 为零。轨迹的无条件分布仍随策略变化；在共同历史的合法动作支持固定、并满足交换微分与期望所需的可积性条件下：

\[
\nabla_\phi\log P_\phi(\xi\mid x)
=\sum_k\nabla_\phi\log\pi_\phi(a_k\mid H_k).
\]

因此这阶段的 likelihood-ratio 更新只计策略 score。新 fixed-clock first-hit joint score 已经通过其四组验证，留待联合训练物理/初值参数；它无需被重复加到当前冻结环境的策略梯度里。

对既有证明允许展平成终端 entropic CE 的子类，取 \(\eta\ge0\)，设 \(R\) 包含外部质量、实际折现与全部费用，且基准 \(c\) 固定：

\[
u_\eta(R)=-\frac{\operatorname{expm1}[-\eta(R-c)]}{\eta},\qquad
\nabla_\phi \mathbb E[u_\eta(R)]
=\mathbb E\!\left[u_\eta(R)\sum_k\nabla_\phi\log\pi_\phi(a_k\mid H_k)\right].
\]

上式的商适用于 \(\eta>0\)；\(\eta=0\) 必须使用单独的连续极限与数值合同。固定环境下 \(R\) 对策略参数的条件 pathwise 导数为零；若随后更新 backbone/decoder/评分器，这个简化不再适用。

一个 on-policy batch 产生一次更新候选。先冻结候选与初始策略，再按预声明比较在训练外 heldout 输入/目标和新的环境噪声上评估初始策略、候选策略及真实 static STOP。批次不能在改变 \(\phi\) 后仍被当作新 on-policy 数据无限复用。这里仍会对小策略网络求梯度；没有声称替代所有 BP 或已解析求解 foundation-model 权重。

平均每个 prompt 的 CE 与把所有 prompt 汇总后求一个 CE 是不同目标。前者需要各 prompt 的 partition normalizer；即便从独立样本估计正 normalizer，再取倒数也通常产生有限样本偏差。源码接口必须明确所选目标与估计方式，不能靠一段 pooled loss 隐式替换偏好。

## 7. 下一实验能回答什么

先前已经证明原内部 decoder 评分严格偏向 STOP，且训练自身评分有抬分方向。因此首个 policy-only 闭环应采用预先固定的外部 teacher target 或真实配对目标，记录所有失败和费用。

若首先采用四维 frozen-head feature 与固定 teacher target，它只能验证策略训练、费用和终止接合。它不产生自然文字、声音、图片或视频的性能结论。自然 MUNI 的 identity-copy pilot另有输入可见目标支配边界，也不能作为有效多模态生成优化的替代。

随后应在真正的缺失模态生成/受限逆问题上使用独立冻结评分，比较固定预算 solver、滚动控制和摊销 NDU 策略。所有方法使用相同输入、可输出集合、预算口径与验证/heldout划分；按训练 seed 计算重复单位，并报告跨模态联合正确性、一致性和任务费用。自然数据与最终解码接线是实际前提，不以 toy oracle 的通过数替代。

## 8. HIA 的对应位置

目前已直接验证的 HIA 标量执行适合预算、准入、动作掩码、STOP 判定和有限精度的资源记账。它可以使控制层的边界更明确；尚须分别验证 tensor kernel、浮点超越函数、设备调用和训练反传后端，才可承载相应数值核心。

HIA 不改变上述统计识别、目标定义、转移分布、评分独立性或实验数据要求。新源码中有一个入口、某次 native 测试通过以及当前 HeptaRuntime 真正可调用，是三个需要分别核实的事实。正在对最新 Hepta/runtime main 做该项窄增量核查，不用旧 x230 的失败 describe 推断所有当前版本。
