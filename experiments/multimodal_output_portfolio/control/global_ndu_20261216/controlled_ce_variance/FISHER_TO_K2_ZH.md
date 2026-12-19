# 将已有紧参数域内的 Fisher 上界接入 K₂ 方差定理

本稿复用已存在的固定-gap Fisher 证明与精确有理数计算结果，不重新证明或重新执行它们。新增内容是：明确物理参数到神经参数的 Jacobian、有限轨迹的条件 score 累加，以及这些量如何进入 controlled_ce_variance 的二阶矩条件。

## 1. 原证明与适用范围

固定来源为 #8570 的 commit 0258ddd19087b9b55c33b6df80abd253eb3ccf2c：

| 证据 | 路径或 Git blob |
| --- | --- |
| 真实固定-gap law / 五物理坐标 score | reset_gap_law.py，1025ab7e0a86d3debfec16744fbcaca5a9070d0f |
| 任意 compact 内的有限矩命题 | RESET_GAP_TRAINING_ZH.md，3d70671fee1c6aefc014b29cbc80ec9002c26f99 |
| 显式 compact Fisher 证明 | [COMPACT_FISHER_ENVELOPE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md)，80374c311746618651f51b800f58ff17ec0b8046 |
| 原 Fraction 计算程序 | derive_compact_fisher_bound.py，bcf3219acb55fe38ed77e0c6867d1db7d940c66a |
| 已保存的原精确结果 | [compact_fisher_bound.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/neural/gap_law_fisher/analysis/compact_fisher_bound.json)，6085c7d7131605ff59223301c9ce510dad49e2da |
| 时间尺度 gauge 与 encoder 误差合同 | [GAP_FISHER_ENCODER_BOUND_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0258ddd19087b9b55c33b6df80abd253eb3ccf2c/experiments/multimodal_output_portfolio/control/neural/gap_law_fisher/GAP_FISHER_ENCODER_BOUND_ZH.md)，2967fab46ac8d9b1d2f59eb8917ae0ed99caa46d |

原物理坐标为 \(\vartheta=(v,\mu,\sigma,b,t)\)，原证明的紧参数域为

\[
v\in[-.3,.3],\quad\mu\in[-1,1],\quad\sigma\in[.6,.8],\quad
b\in[.8,1],\quad t\in[.7,.9],\quad b-v\ge .5.
\]

固定观测坐标为 \((N,U=b-V)\)。原构造式实际证明了更直接可用的 trace 上界

\[
\sup_{\vartheta\in K}
\operatorname{tr}I_\vartheta
=\sup_{\vartheta\in K}\mathbb E\|S_\vartheta\|^2
\le B_K=\frac{136216256131}{777924}
\approx175102.267227904 .
\]

虽然原 JSON 字段名是 uniform_fisher_spectral_upper，证明的式 (6)–(7) 是把五个坐标二阶矩界求和，故本次可直接沿用 trace 界，不需再乘维度 5。该值是保守的实数概率律界；不能以三个保存样本的经验特征值替换，也不覆盖 F64/GPU/HIA 数值实现误差。

## 2. 物理参数到神经参数：必须保留 Jacobian

令 \(\theta\) 为 encoder、Core、控制器、decoder 的可训练参数，当前条件历史为 \(h\)，物理 map 为
\(\vartheta=\Phi_\theta(h)\)。固定当前样本 \((N,U)\) 与过去的共同观测坐标，记

\[
J_{\vartheta,\theta}=\partial_\theta\Phi_\theta(h),\qquad
S_\theta=J_{\vartheta,\theta}^{\mathsf T}S_\vartheta.
\]

在当前 draw 之前 \(J\) 可测时，

\[
\mathbb E[\|S_\theta\|^2\mid h]
=\operatorname{tr}\!\left(J^{\mathsf T}I_\vartheta J\right)
\le B_K\|J\|_{\mathrm{op}}^2 ,
\quad\text{前提为 }\vartheta\in K.
\]

这不是 \(I_\theta\le B_K I\) 的无条件声明。若只知道 \(J\) 的平方矩，可在外层继续取期望；若有统一 \(\|J\|_{\mathrm{op}}\le L_J\)，则得到 \(L_J^2B_K\)。坐标变换、神经参数量和 recurrent-state 链式导数都可能改变这个常数。

固定整体奖励域 \([L,U]\) 与 eta，沿用前一目录的 \(Z\in[-r,r]\)。令
\(P_2=\|\partial_\theta R\|_{L^2}\)，这里是固定同一完整观测坐标下的全部 payoff 偏导，必须包含 \(V=b-U\) 的 \(dV/db=1\)、decoder、encoder 和确定性状态链。对于正确的 law/path estimator，

\[
G=\partial_\theta Z+ZS_\theta,\qquad
K_2=\|G\|_{L^2}
\le\eta(1+r)P_2+rL_J\sqrt{B_K}.
\]

一个无需开平方的较松表达式为
\(K_2^2\le2\eta^2(1+r)^2P_2^2+2r^2L_J^2B_K\)。
实际模型的 \(L_J,P_2\) 与奖励域仍需证明，不能把它们设置成 1 或用已见样本最大值替代。旧 compact 的大 \(B_K\) 也可能使此界非常保守，有限性不等于有实用样本复杂度。

## 3. 有限轨迹、共享输出与 STOP

给定同一输入，固定有限时域 \(H\)，以完整条件联合 law 生成轨迹。假设其共同支持表示、微分和积分交换均成立，并写每个 active 区间的增量为

\[
\xi_k=J_k^{\mathsf T}S_{\vartheta_k},\qquad
\mathbb E[\xi_k\mid\mathcal F_{k-1}]=0.
\]

\(J_k\) 必须包含在固定先前观测坐标下的整个状态和控制参数链，而非仅局部参数 map。对 \(j<k\)，\(\xi_j\) 已在 \(\mathcal F_{k-1}\) 中可测，因此
\(\mathbb E[\xi_j^{\mathsf T}\xi_k]=0\)。于是

\[
\mathcal I_H
:=\mathbb E\left\|\sum_{k=1}^{H}\xi_k\right\|^2
=\sum_{k=1}^{H}\mathbb E\|\xi_k\|^2
\le B_K\sum_{k=1}^{H}
\mathbb E[1_{\mathrm{active},k}\|J_k\|_{\mathrm{op}}^2].
\]

若各步统一为 \(L_J\)，右侧至多 \(HB_KL_J^2\)，而不是平方级的 \(H^2\) 累加。它是原物理 law 下的 Fisher，不是风险倾斜 law 的 Fisher。

把 STOP 编码为同一固定终时上的吸收状态，后续无新随机 law、score 为零，即可使用 active 指示；这要求 STOP/选择器自身的可微概率合同已正确处理。若有随机 action/STOP policy，还必须加其 score 与对应矩界。不能只写 transition score 而删去 policy 的概率变化。

同一步中多个 cell 若条件独立，可以在一致联合 law 中依次累加其 score；共享 latent/noise 的四个输出头不能把同一个 score 重复四次。任意相关 Brownian innovations 需要相应联合 kernel，不能凭标量边际 Fisher 相加获得联合上界。

因此对一个完整轨迹奖励，

\[
K_{2,H}\le\eta(1+r)P_{2,H}+r\sqrt{\mathcal I_H}
\]

可接入有限二阶矩定理。U-statistic 的 \(M\) 个样本必须是给定分支下彼此独立的完整 trajectory replicas；轨迹中的 \(H\) 个时间步或四个模态不是这些 IID 副本。更深的条件递归仍须遵守独立分支/正确外层 cotangent 合同。

## 4. 原条件不能被 bounded controls 自动替代

- **随机 voltage 不自动留在 K。** Brownian endpoint 有负尾，\(V\) 并不因 drift、sigma 或控制幅值有界就始终属于 \([-.3,.3]\)。原区间 law 只保证 \(V<b_{\mathrm{old}}\)，也不保证改变 barrier 后仍有 \(V<b_{\mathrm{new}}\) 或 gap margin .5。必须为所有 active 条件历史验证相应物理域，或另做退出事件与尾部误差分析。
- **硬切换不能省略边界导数。** 若 feasible mask、clipping、STOP、argmax 或 barrier 选择的切换面依赖参数，须按具体目标使用边界项、平滑概率模型或满足条件的 envelope 论证。仅说几乎处处偏导存在并不够。例如固定 \(X\sim U[0,1]\)、\(R_\theta=1_{\{X<\theta\}}\)：样本偏导几乎处处为零而 \(\partial_\theta\mathbb ER_\theta=1\)。bounded reward 本身不能救回错误的 G。
- **bounded payoff 与 bounded payoff derivative 是不同要求。** \(R\in[L,U]\) 只给变换 Z 的范围；微分/期望交换、完整 \(P_{2,H}\)、物理 map 的 J 矩界仍须独立建立。神经网络的经验梯度范围不是统一上界。
- **域外与实现误差仍独立。** sigma、time、barrier 或 initial gap 接近退化边界时，当前数值 \(B_K\) 不适用；浮点拒绝、重采样、截断和实际采样器误差也不在旧实数 law 证明内。
- **优化与质量不由矩界替代。** 此映射给正确局部估计器的误差条件，不证明控制器始终选到全局最优，也不提供真实多模态语义/OOD 优势。

## 5. 时间尺度 gauge 的沿用方式

原端点 law 在
\((v,\mu,\sigma,b,t)\mapsto(v,\mu/k,\sigma/\sqrt{k},b,kt)\)
下保持不变，并满足
\(tS_t-\mu S_\mu-\sigma S_\sigma/2=0\)。
本次 K2 方差界不对 Fisher 求逆，因此这个零方向不妨碍其使用。若后续使用 natural-gradient 或 portfolio 局部二次步，应固定时间尺度或使用明确的商坐标；变更坐标后必须重新带上 Jacobian。

完整控制约束、payoff、真实 deadline 或模型中的其他时间依赖可能破坏该冗余；端点 law 的 gauge 不意味着缩短模型 time 能减少 GPU 秒、MAC 或 decoder 调用。

## 6. 本次闭合的条件接口

已有证明已在指定紧物理域上解决了有限 Fisher 的实数概率论部分。本稿补上它到神经参数、有限轨迹 score 和新 \(K_2\) 定理的正确链路。真实实现尚需验证的量是完整 joint-law/selector 合同、active 状态域、\(J\) 与 payoff 偏导矩界、整体奖励范围及数值实现误差。

本次仅只读核对上述既有文件和原精确结果，并进行数学接合；未重跑原 Fraction 程序、原 reset-law 网格、原保存 draw 或科学训练。新增随机样本、law-kernel calls、GPU 作业与模型更新均为零。
