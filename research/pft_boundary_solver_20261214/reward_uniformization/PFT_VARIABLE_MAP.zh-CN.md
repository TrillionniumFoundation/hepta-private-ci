# 原 Parameter Field Theory 的变量与端点含义

日期：2026-12-14。本文是对仓库稿件的源码映射，不把仓库稿件当作已发表论文。原标题 **A Parameter Field Theory of LLMs** 保持原样，没有修改原稿。

## 固定证据

仓库 `TrillionniumFoundation/hepta-papers`，分支观测为 `revision/pft-jmlr-width-20261214-9578`，本次固定 commit：

`05e2d03871cd612af5dfff82461f20d4acd7e1dc`

有效正文是 [papers/LLM_theory/source/JMLR.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/05e2d03871cd612af5dfff82461f20d4acd7e1dc/papers/LLM_theory/source/JMLR.tex)，Git blob `b6ed2ad02a671ad4461af43672a9954e6b474924`，1,738,796 bytes。`main.tex` 是 87 bytes 的兼容入口，加载 `JMLR.tex`；不能只读历史 `sections/02_framework.tex` 就判定最新正文。

以下行号指该 commit 的 `JMLR.tex`。本次聚焦变量、核心公式及直接相关定理，未对其 1.7 MB 全部证明做逐行独立复核。

| 对象 | 原稿定义或公式 | 固定行号 | 对用户问题的含义 |
|---|---|---|---|
| 标题 | `A Parameter Field Theory of LLMs` | 109 | 保持原标题；该稿研究训练过程中的参数场 |
| 离散前向状态 | $X_k=(\mathcal U_k,M_k,\mathcal C_k)$ | 335 | 参数、优化器记忆、训练上下文组成增广状态 |
| 前向更新 | $X_{k+1}=\Psi_k(X_k,\mathcal T_k,\xi_{k+1})$ | 337–340 | 一个训练 update；不是 token 逐步生成的公式 |
| 上下文 | curriculum 和 minibatch law | 341 | 输入数据与抽样规则通过训练数据、梯度、损失及 context 进入 |
| 参数更新 | $M_{k+1}=\rho M_k+(1-\rho)\widehat g(\mathcal U_k;\xi_{k+1},\mathcal C_k)$；$\mathcal U_{k+1}=\mathcal U_k-hM_{k+1}+h\sqrt h B_ka_k$ | 345–353 | $\mathcal U$ 才对应模型可训练参数；$M$ 不能无条件删除 |
| 可观测 field | $Y_k^h=(H_k(X_k)-H_k(\bar x_k))/\sqrt h$ | 362–369 | 这里的 $Y_k^h$ 是训练状态读出波动；正文实验读出含 panel loss 和 optimizer-memory projections |
| backward cost | $\mathcal V_k^\pi=\mathbb E^\pi[\Phi(X_N)+\sum_{j=k}^{N-1}r_j(X_j,\mathcal T_j)\mid\mathcal F_k]$ | 373–377 | 是未来训练成本的条件期望，不是回答文本 |
| tracking target | $J(\pi)=\tfrac12\mathbb E\|EY_N^h-r\|^2+\tfrac h2\sum_{k<N}\mathbb E[\|EY_k^h-r\|^2+\lambda\|B_ka_k\|^2]$ | 378–385 | $r$ 是 loss field 的目标位移；不是用户的最终 token 序列 |
| 连续前向状态 | $dX_t=h_{\mathcal T_t}(t,X_t,Y_t)dt+\sigma^h_{\mathcal T_t}(t,X_t,Y_t)d\mathcal W_t$，$X_0=x_0$ | 419–432 | $x_0$ 是训练增广状态的初值；$X$ 含 $\mathcal U$ 与上下文 |
| 连续 backward utility | $dY_t=-F_{\mathcal T_t}(t,X_t,Y_t)dt+Z_t^Yd\mathcal W_t$，$Y_T=g(X_T)$ | 419–439 | $Y_t$ 为继续训练的标量 utility；终端条件是一整个状态函数的关系 |
| 零终端版本 | $g=0$；$F_a=f_a-\lambda\mathcal L(a)+\mathcal E_\varepsilon$ | 432–439 | 不需要已知目标权重就能设定终端函数，但它不指定唯一权重端点 |
| additive cost 版本 | $g=-\Phi$，$F_a=-r_a-\delta y$，$\mathcal V=-Y$，$\mathcal V_T=\Phi(X_T)$ | 444–452 | 负 utility 对应训练成本；终端函数和模型回答处于不同数学空间 |

原式中同一字母 `Y` 在带不同下标/上标的段落表示 observable field 或 scalar utility。解释时应保留类型与上下文，不能因为符号相同就把它们合并。

## 给定输入和 solution 到底提供了什么

为避免冲突，令用户给定的模型输入为 $x_{\rm in}$，期望模型输出为 $y_{\rm target}$，模型为 $f_\theta$。这个信息可以在已指定模型架构和损失的情况下定义一个训练目标，例如

\[
 \Phi(\theta,M,\mathcal C)
 =\ell(f_\theta(x_{\rm in}),y_{\rm target})+\Omega(\theta).
\]

因此，给定输入输出对可以帮助构造已知的终端函数 $g=-\Phi$。但 **给定 $y_{\rm target}$ 本身不是给定 $Y_T$，也不是给定参数终点 $\theta_T$**。函数值 $g(X_T)$ 仍随未知终端状态而变；目标函数定义已知不等于达到目标的权重已求出。

同样，$x_{\rm in}$ 是模型要处理的数据，不能直接赋值给原稿 $X_0=x_0$。若用户的 “initial value” 真正指完整的初始权重、optimizer memory 和 context，则可以由这些信息构造 $X_0$；这是一项不同且更强的输入条件。

固定前向系数、代价、噪声模型、信息结构、控制规则与初态后，FBSDE 适定性定理研究符合这些关系的状态/utility 过程。它不会自动把“一个输出值”提升为足以唯一恢复全部未知参数的观测，也不会自动求解未知前向系数的逆问题。最优控制中的必要条件、FBSDE 的适定性和逆问题的可识别性需要分别验证。

## 三种时间不能直接互换

训练时间描述权重与优化器状态的更新；网络层/神经元演化描述固定权重下的数据或 hidden state 传播；token 时间描述上下文条件下的自回归生成。原稿 §2 的 $X$ 是第一种时间下的增广训练状态。

把神经元或网络层写成另一套前向动力学、再以输出约束构造控制问题是一条可以研究的建模路线，但必须写出新的状态、控制、观测算子、代价和可识别假设。这种改写不等于原 PFT 已给出单个输入输出的全参数闭式解。

## 正式发表文献的边界参照

Li and Hao, *An Optimal Control Approach to Deep Learning and Applications to Discrete-Weight Neural Networks*, ICML 2018, PMLR 80:2985–2994，[正式论文页](https://proceedings.mlr.press/v80/li18b.html)，把深度学习写成离散最优控制并提出 successive approximations 训练算法。这支持研究最优控制训练路线；它没有把控制表述变成从单对输入输出无条件恢复全部权重的定理。这里仅把已发表方法作为方法论参照，原稿变量的证据来自上面的固定 Git commit。
