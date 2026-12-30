# 随机初态编码、有限记忆与全局 NDU 的信息损失

状态：SOURCE ONLY。本文补足既有确定性 encoder 抽象结果中的随机通道问题。给出有限诊断任务中的精确值、有限存储下界、纯 forward 处理限制和有限时域递归下界；不将这些数学量当成现有图像、语音模型已经测得的误差。没有调用模型、求解器或训练。

## 1. 信息合同与固定 NDU

令 X 是决定正确输出的任务状态，Z 按已冻结的随机编码通道 Q(dz|X) 生成。控制器只能使用 Z 及独立辅助随机数选择最终输出 A。任何实际可读取的输入标识、保留的随机种子、历史、缓存、原始输入指针和外部观测，都必须包含在这里的观察量 Z 中。不能只统计一个神经 latent，同时让另一路信息悄悄进入控制器。

先研究一次输出选择。正确输出的终端值为 0，错误为 -d，其中 0<d≤M。所有候选输出具有相同可行性与相同费用；本节费用先取 0。固定
\[
\Delta>0,\quad \rho>\lambda\ge0,\quad\beta\ge0,\quad\beta M\le1,
\]
\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\qquad g=H^{-1},
\]
\[
\Phi(Y)=\mathbb EY-\beta\Delta
 \left(\sqrt{1+\operatorname{Var}(Y)/\Delta}-1\right).
\]
从编码前的同一概率空间计算
\[
U_Q(\pi)=g\bigl(\Phi(-d\,1_{\{A\ne X\}})\bigr),\qquad A\sim\pi(\cdot|Z).
\tag{1}
\]
编码随机性和输出随机性均进入这个联合 law。这里不是“先对每个 Z 求一个条件 NDU，再对这些值求第二层 NDU”；后一种递归在第 7 节单独处理。

写
\[
a=1+\Delta(\rho-\lambda),\qquad b=1+\Delta(\rho+\lambda).
\]
有 0<a≤H'(u)≤b，故 g 全局严格递增，且其导数在 [1/b,1/a] 中。所有无费用的值落在 [-d,0]：后文证明 \(\Phi\in[-d,0]\)，而 \(H(-d)\le-d\)。

## 2. 错误率与 NDU 的严格排序

若 \(e=\mathbb P(A\ne X)\)，则
\[
F_d(e)=-de-\beta\Delta
 \left(\sqrt{1+d^2e(1-e)/\Delta}-1\right),\quad
U_Q(\pi)=g(F_d(e)).
\tag{2}
\]
令 \(s_e=\sqrt{1+d^2e(1-e)/\Delta}\)。直接求导得
\[
F_d'(e)=-d-\frac{\beta d^2(1-2e)}{2s_e}
 \le-d+\frac{\beta d^2}{2}\le-\frac d2<0
 \quad(0\le e\le1).
\tag{3}
\]
因此在本任务和本 profile 下，最大化全局 NDU 精确等价于最小化分类错误率。随机化输出不能通过降低二值损失方差来抵消更多错误。这个结论使用了 \(\beta d\le1\)；不推广到任意无界收益或任意风险强度。

记 \(e_Q^*\) 为观察 Z 后的最小可达错误率。正确输出可由完整 X 直接选出，其值为 0。因此编码的最优值和信息损失分别是
\[
V(Q)=g(F_d(e_Q^*)),\qquad
L(Q)=-g(F_d(e_Q^*)) .
\tag{4}
\]
由 g 的导数界和 g(0)=0，
\[
\frac{-F_d(e_Q^*)}{b}\le L(Q)
 \le\frac{-F_d(e_Q^*)}{a},\qquad
L(Q)\ge\frac{d\,e_Q^*}{b}.
\tag{5}
\]
只要 \(e_Q^*>0\)，损失就严格为正；把后续求解精度提高到任意程度，也不能在同一观察合同下消掉它。

## 3. 二元随机 encoder 的精确公式

设 X 在 {0,1} 上均匀，\(Q_i\) 是 \(Z|X=i\) 的 law，观察空间为标准 Borel 空间。取共同支配测度 \(\mu=Q_0+Q_1\)，密度 \(q_i=dQ_i/d\mu\)。给定 z，随机输出 0 的概率记为 p(z)，则
\[
e(\pi)=\frac12\int
 [q_0(z)(1-p(z))+q_1(z)p(z)]\,d\mu(z).
\]
该被积式对 p 是仿射的，逐点最小值为 \(\min(q_0,q_1)\)，由可测的较大后验选择取得。因此
\[
e_Q^*=\frac12\int\min(q_0,q_1)d\mu
      =\frac{1-d_{\rm TV}(Q_0,Q_1)}2 .
\tag{6}
\]
将式 (6) 代入 (4)，得到随机 encoder 的精确 NDU 最优值。两个通道仅有一点重叠，并不产生一个与重叠量无关的统一正下界；其损失随实际 TV 距离连续变化。若两 law 相同则 \(e_Q^*=1/2\)；若互相奇异则 \(e_Q^*=0\)。

还可把同一结论写成条件熵约束。令
\[
h(p)=-p\log p-(1-p)\log(1-p),\quad 0\log0=0.
\]
在 [0,1/2] 上 h 严格递增。若后验 \(p_Z=\mathbb P(X=1|Z)\)，则
\[
H(X|Z)=\mathbb E h(p_Z)
      =\mathbb E h(\min(p_Z,1-p_Z))
      \le h(e_Q^*),
\]
其中最后一步是凹函数 h 的 Jensen 不等式。由于
\(I(X;Z)=\log2-H(X|Z)\)，得到
\[
I(X;Z)\le R\le\log2
\quad\Longrightarrow\quad
e_Q^*\ge h^{-1}(\log2-R).
\tag{7}
\]
所有 log 均为自然对数。式 (7) 是有明确前提的容量损失界，不把某个经验 mutual-information 估计器的训练数值当成已证明的上界 R。

## 4. 有限码字和实际可访问存储

令 X 在 K≥2 个语义状态上均匀，正确输出也有 K 种。若观察 Z 最多取 L≥1 个码字，则
\[
e_Q^*=1-\frac1K\sum_z\max_x Q(z|x)
 \ge \max\{0,1-L/K\}.
\tag{8}
\]
证明：同样逐个 z 选择最大后验；每项 \(\max_xQ(z|x)\le1\)，成功概率也至多 1。随机 encoder 和随机输出都不能突破该界。若 L≤K，把 K 个状态分成 L 个非空类并为每类保留一个代表，即取得成功率 L/K；若 L≥K，可逐状态编码并取得零错误。

于是任何这样的编码在式 (1) 的诊断任务上都满足
\[
V(Q)\le g\!\left(F_d(\max\{0,1-L/K\})\right).
\tag{9}
\]
若完整可访问观察只有 B 个二进制存储位，可取 \(L\le2^B\)。这要求计入全部能携带 X 信息的可读状态，而不是仅数神经参数或 C 的一个 Tensor。独立但被保留的随机种子可能与编码结果联合携带信息，因此也不能未经核对就从观察合同中删除。

有限维实数向量在无限精度数学模型中并不等于有限码字；不能把维数 D 直接代入 L。对 HIA/原生实现，应依据实际 dtype、有效数值域、所有缓存和可读取元数据确定状态空间上界。对当前 32 维 FP64 C，本文没有据此估计自然任务的有效 K，也没有声称它发生了式 (8) 的非零下界。

对一般 K，信息界也能直接证明。MAP 判决的错误指示 E 满足：给定 Z 且 E=0，X 已确定；给定 Z 且 E=1，X 至多有 K-1 种可能。因此
\[
\log K-I(X;Z)=H(X|Z)
 \le h(e_Q^*)+e_Q^*\log(K-1).
\tag{10}
\]
右侧在 \([0,1-1/K]\) 上严格递增，端点值为 0 和 \(\log K\)；而 MAP 错误率属于该区间。故有明确的反函数下界。有限码字的式 (8) 与式 (10) 都是理论界，不是仅凭现有训练重建误差即可得到的工程估计。

## 5. 后续 forward 处理能做什么

若较粗的观察由较细观察经过一个与 X 条件独立的通道 K 生成，即
\(Q^{\rm coarse}=Q^{\rm fine}K\)，则细观察控制器可以先按 K 产生粗观察，再执行原粗观察策略。这复现相同的 \((X,A)\) 联合 law。因此在相同合法输出及相同费用下，
\[
V(Q^{\rm fine})\ge V(Q^{\rm coarse}).
\tag{11}
\]
证明只使用可执行策略的模拟；没有把某个单一 NDU 任务的值排序反推成全部统计实验的比较定理。

二元情形也可直接检查：对每个可测集合 B，\(K(B|z)\in[0,1]\)，故
\[
|(Q_0K)(B)-(Q_1K)(B)|
 \le d_{\rm TV}(Q_0,Q_1).
\]
取上确界给出 TV 收缩，再代入 (6)。如果从编码以后只有
\[
X\longrightarrow Z\longrightarrow W_t
\]
这一 Markov 信息关系，任何 fast-state 迭代、内部搜索、状态重放和独立随机化都不能使最小输出错误率低于 \(e_Q^*\)。若过程重新读取原输入或获得新外部观测，该关系需要重新核对；不能把新获得的信息归功于旧初值本身。

**持久 C 的准确含义。** 若 \(C=Z\) 被精确保存，完整可读状态为 \((C,S_t)\)，且 S_t 仅由 C 与独立随机性生成，则 C 是完整状态的投影，完整状态也是 C 的随机后处理。两方向的模拟都成立，因而最优统计决策能力与 C 相同。持续保存 C 可以防止继续处理额外丢失已经编码的信息，但不能恢复编码前已经丢失的信息。

这要求控制/读出实际能够使用 C。若具体 decoder 只看到某个 fast-state readout R_t，且它不充分保留 C，评价该固定 decoder 时应使用 \(X\to C\to R_t\) 的真实通道。仅在缓存里存有 C，并不证明这个 decoder 或当前训练权重实现了理论上最优的决策。

**梯度小与信息丢失不同。** 取两个可区分初值
\(Z=1/2\pm r\)，其中 \(0<r<1/2\)，并作精确实数迭代
\[
S_t=1/2+q^t(Z-1/2),\qquad 0<q<1.
\]
导数 \(q^t\) 可以任意小，但对每个有限 t，阈值 1/2 仍精确区分这两个状态，Bayes 错误率仍为 0。若最终观察经过宽度 η、以 1/2 为同一格中心的量化，且 \(rq^t<\eta/2\)，两个输出都落入该格，此时错误率才变为 1/2。

因此初态资格中的 WEAK_SIGNAL_UNRESOLVED 说明固定有限差分的终端分辨门未通过；它本身不是状态信息彻底消失的证明。反之，数学上还保留信息也不等于 FP64 实现或一个固定神经 decoder 能可靠读出。量化、噪声、实际读出与计算费用需要分别评价。

## 6. 把信息获取放进组合成本

为每个候选编码通道 Q 加入确定的同一步 preimage 费用 \(c_Q\ge0\)，并检查值仍在声明的共同范围。费用包含实际执行的编码、缓存和该步其他已声明服务，不能与后续已计费用重复扣除。这时
\[
V_c(Q)=g(F_d(e_Q^*)-c_Q).
\tag{12}
\]
因 g 严格递增，升级编码从 Q_old 到 Q_new 有严格正净价值，当且仅当
\[
c_{\rm new}-c_{\rm old}
 < F_d(e_{\rm new}^*)-F_d(e_{\rm old}^*).
\tag{13}
\]
即使新通道信息更多，新增成本也可能超过其效用收益。费用在这里必须已经按同一任务标度进入 preimage；不能直接把毫秒或 MAC 当成 c，也不能把 c 直接从非线性的 U 中扣除。

对于固定费用 c 的“完整信息”参照，值为 g(-c)，而非 0。此时信息差
\[
g(-c)-g(F_d(e_Q^*)-c)
\]
仍在 \([-F_d(e_Q^*)/b,-F_d(e_Q^*)/a]\) 内。若比较对象的费用或可行输出集不同，必须分别使用其原定义。

式 (12) 给出一个可实现的有限通道选择问题：在真实资源准入允许的编码方案中，选择 \(F_d(e_Q^*)-c_Q\) 最大的方案。但 \(e_Q^*\) 通常未知；固定训练集上的 decoder 错误率只是某个可实现策略的误差，不自动等于 Bayes 最优误差，更不自动给它上面的信息论下界。通道选择、实际可达策略和误差估计必须分别绑定证据。

若新增观察需要占用多个时间槽，或其费用/失败依赖后继状态，则它是原动态模型中的实际动作，应沿完整 NDU 递归评价。式 (13) 只适用于本节声明的同一步确定费用语义。

## 7. 有限时域递归中的信息下界

给出与式 (1) 区别清楚的递归版本。设 H≥2，\(\mathcal F_0\) 平凡，编码 Z 在第一个观察阶段可用；最终输出在终端评分揭示之前选择。终端前的全部可用决策信息都是 Z 的随机后处理，没有额外携带 X 的观察。终端评分
\[
V_H^\pi=-d\,1_{\{A^\pi\ne X\}}
\]
可在作出输出以后揭示。它不作为此前 encoder 或控制器的输入。

各阶段使用共同且与动作无关的确定 profile，并假设所有相关值位于已建立的不变负值域。无中间费用时
\[
V_t^\pi=g_t\!\left(
 \mathbb E[V_{t+1}^\pi|\mathcal F_t]
 -\beta_t\Delta_t
 \left(\sqrt{1+\operatorname{Var}(V_{t+1}^\pi|\mathcal F_t)/\Delta_t}-1\right)
\right).
\tag{14}
\]
记 \(b_t=1+\Delta_t(\rho_t+\lambda_t)\)。对 F≤0，有
\(g_t(F)\le F/b_t\)：由 H_t(0)=0 和 H_t'≤b_t，
\(H_t(u)\ge b_tu\) 对 u≤0 成立。再使用非负风险罚项，
\[
V_t^\pi\le \frac{\mathbb E[V_{t+1}^\pi|\mathcal F_t]}{b_t}.
\]
逐层取期望、使用 tower property，得到
\[
V_0^\pi\le
 -\frac{d\,\mathbb P(A^\pi\ne X)}{\prod_{t=0}^{H-1}b_t}
 \le-\frac{d\,e_Q^*}{\prod_{t=0}^{H-1}b_t}.
\tag{15}
\]
该界对每一个允许策略成立，因而对它们的上确界也成立。完整信息、相同可行输出和同样零费用时可以总选正确输出，值为 0，所以
\[
V_0^{\rm full}-V_0^{Q,*}
 \ge\frac{d\,e_Q^*}{\prod_{t=0}^{H-1}b_t}.
\tag{16}
\]
把二元 TV、熵或有限码字下界代入，可得相应的递归信息损失界。

式 (15) 是一般有限层递归下界，并没有声称其等于 (4)。后验条件误差的分布、每层条件风险和 H_t 的非线性通常使精确值依赖更多信息。该下界也没有给出与 H 无关的正数；时间折现进入了乘积。若加入实际费用、可行性变化或新观测，应回到对应动态问题，不沿用“完整信息值为 0”的参照。

## 8. 对当前 Hepta 实现的约束

| 对象 | 本文能够支持的判断 | 需要读取的实际证据 |
|---|---|---|
| 随机 encoder 初值 | 编码后的最优值受整个观察通道约束 | 全部可读输入、随机状态及语义任务定义 |
| initial_only | 在确无原输入回流时，可使用纯后处理关系 | adapter 的真实参数和原输入访问路径 |
| initial_and_stream | 初始化 latent 之外还有输入流信息 | 每步实际读取的 stream 与初态共同 law |
| 持久 C | 完整可读 C 保留已编码的信息 | 缓存身份、读权限、量化与真实 decoder 路由 |
| 终端弱梯度 | 是固定数值诊断，不能单独推出信息丢失 | 原始状态、读出、FD 两端和量化/噪声条件 |
| 多模态共同任务 | 所有模态必须服务同一个明确定义的 X | 实例级或类别级对应关系及联合后继，而非边际拼接 |
| HIA/原生执行 | 有限存储与真实读取合同可被明确核对 | dtype、完整可读状态、资源计价和实际运行回执 |

两个模态分别有好重建分数，不足以给出共同 X 的 \(Q(dz|X)\)。同一类别的图像与语音也只能先声明类别级对应，不能标成同一自然事件或实例同步。本文所有下界都针对已明确的任务、观察与评分；当前独立 image/speech batch4 的资格不提供这些共同通道的统计估计。

## 9. 与已有理论的关系和审阅范围

既有确定性抽象给出了精确/近似 Markov 状态保持、TV/W2 传播以及丢失决策信息的确定性反例。本稿新增随机通道的精确二元公式、容量与有限码字下界、观察后处理与持久 C 的比较，以及明确递归语义下的有限时域下界。所有证明均在正文给出，不运行新的合成实验来代替真实数据验证。

现有固定提交：
- [Encoder NDU abstraction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0994c51b266e705eb1a9a6b07e2168c19358c9ea8/research/ndu_portfolio_continuation_20261229/encoder_ndu_abstraction_v1/THEORY_SOURCE_ONLY_V1_ZH.md)。
- [Deployment information addendum](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0994c51b266e705eb1a9a6b07e2168c19358c9ea8/research/ndu_portfolio_continuation_20261229/encoder_ndu_abstraction_v1/DEPLOYMENT_INFORMATION_ADDENDUM_V1_ZH.md)。
- [Controlled distribution abstraction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0994c51b266e705eb1a9a6b07e2168c19358c9ea8/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/THEORY_ZH.md)。

实验比较的经典背景为 Blackwell (1953), “Equivalent Comparisons of Experiments,” The Annals of Mathematical Statistics 24(2), 265–272, [DOI](https://doi.org/10.1214/aoms/1177729032)。本文只使用第 5 节直接给出的通道模拟方向；不依赖该文一般逆向刻画来证明任何 NDU 公式。
