# 概率律、风险参数与递归策略的完整导数

真实 full-generator VJP 固定了 posterior、生成硬币分布、费用和历史动作表，只对生成器前向参数求导。它不能自动变成所有 belief、采样概率、风险偏好和控制器均已正确可训的结论。本文补齐有限已知概率律的解析导数，给出独立高精度参考和反例；没有训练新的生成器、改变旧策略或打开 heldout。

## 1. 单个 CE 节点

设有限支持固定，\(p_j(\theta)>0,\sum_jp_j=1\)，\(U_j(\theta)\) 与 \(\eta(\theta)\ge0\) 可微。对 \(\eta>0\) 记
\[
C=-\eta^{-1}\log Z,\quad Z=\sum_jp_je^{-\eta U_j},
\quad w_j=p_je^{-\eta U_j}/Z.
\]
对 payoff、law 和 eta 同时微分：
\[
\boxed{
dC=\sum_jw_j\,dU_j-\eta^{-1}\sum_jw_j\,d\log p_j
+\frac{\mathbb E_wU-C}{\eta}\,d\eta.
}
\]
证明是直接将
\[
dZ=\sum_je^{-\eta U_j}dp_j
-\sum_jp_je^{-\eta U_j}(\eta\,dU_j+U_j\,d\eta)
\]
代入 \(d(-\eta^{-1}\log Z)\)。随机费用须先进入对应 \(U_j\)，不能未经证明移成 CE 外的期望费用。

若 \(p=\mathrm{softmax}(z)\)，则
\[
\boxed{\partial_{U_j}C=w_j,\qquad
\partial_{z_j}C=(p_j-w_j)/\eta.}
\]
这是因为 \(d\log p_j=dz_j-\sum_kp_kdz_k\)。logit 梯度总和为零，符合公共 logit 平移不改变概率。

这些只是 primitive cotangents，网络梯度仍需 VJP：
\[
\nabla_\theta C=\sum_jw_j\nabla_\theta U_j+
\sum_j(p_j-w_j)\nabla_\theta z_j/\eta+
a_\eta\nabla_\theta\eta.
\]
共享参数、可变状态和所有使用同一参数的节点都必须累加。只求显式参数偏导再冻结状态，仍会漏掉状态链。

## 2. eta 导数与风险中性极限

由 \(\log(w_j/p_j)=\eta(C-U_j)\)，
\[
D_{\rm KL}(w\Vert p)=\eta(C-\mathbb E_wU),
\]
因此
\[
\boxed{a_\eta=\partial_\eta C
=(\mathbb E_wU-C)/\eta
=-D_{\rm KL}(w\Vert p)/\eta^2\le0.}
\]
若只为最大化当前 CE 而自由学习非负 eta，目标本身会推动 eta 向 0。改变风险偏好不是改善生成过程；eta 需有明确的外部偏好、约束或其他学习合同。

令 \(\mu=\mathbb E_pU\)。有限支持给出
\[
C_\eta=\mu-\eta\,\mathrm{Var}_p(U)/2+O(\eta^2),\quad
w_j=p_j[1-\eta(U_j-\mu)+O(\eta^2)].
\]
所以
\[
\left.\partial_{z_j}C\right|_{\eta=0}=p_j(U_j-\mu),\qquad
\left.\partial_\eta C\right|_{\eta=0}=-\mathrm{Var}_p(U)/2,\qquad
\left.\partial_{U_j}C\right|_{\eta=0}=p_j.
\]
eta 约束为非负时，在零点按右侧/可行方向解释。一般参数下恢复
\(d\mathbb E_pU=\mathbb E_p[dU]+\mathbb E_p[U\,d\log p]\)。
物理 law 下 score 的均值为零，但这不允许把随机 STOP baseline 从 entropic CE 中随意提出。

还可用变分式理解：对任意同支持 \(q\)，
\[
D_{\rm KL}(q\Vert w)=D_{\rm KL}(q\Vert p)+
\eta(\mathbb E_qU-C)\ge0.
\]
从而
\[
C=\min_q\{\mathbb E_qU+\eta^{-1}D_{\rm KL}(q\Vert p)\},
\]
最小点是 \(w\)。在此点使用 envelope 也得到 law/eta 导数。风险倾斜 \(w\) 是偏好权重，不自动是真实 posterior 或校准生成概率。

## 3. 递归树上的 probability、eta 与 continuation adjoints

先考虑动作固定、每层都是 CE 的有限树：
\[
X_{nj}=r_{nj}+\beta_{nj}V_{c(n,j)},\quad
V_n=\mathcal C_{\eta_n,p_n}(X_{nj}).
\]
设根 adjoint \(\lambda_0=1\)。局部 cotangents 为
\[
\bar r_{nj}=\lambda_nw_{nj},\quad
\bar z_{nj}=\lambda_n(p_{nj}-w_{nj})/\eta_n,\quad
\bar\eta_n=-\lambda_nD_{\rm KL}(w_n\Vert p_n)/\eta_n^2.
\]
后继及 continuation 系数收到
\[
\lambda_{c(n,j)}\mathrel{+}=\lambda_nw_{nj}\beta_{nj},
\qquad
\bar\beta_{nj}=\lambda_nw_{nj}V_{c(n,j)}.
\]
共享节点和参数须累加，eta=0 用连续极限。无折现时 \(\beta=1\)；有随机 duration 时不能删掉 \(\beta\) 或其导数。

上游原子返回量为
\[
X=e^{-\rho t_R}R-e^{-\rho t_C}C+e^{-\rho\Delta}V(s').
\]
它必须作为联合原子进入 CE。固定 \(\rho\)，时间可微时还出现
\[
-\rho e^{-\rho t_R}R\,dt_R+
\rho e^{-\rho t_C}C\,dt_C-
\rho e^{-\rho\Delta}V\,d\Delta,
\]
并保留 \(dR,dC,dV\)。若 rho 也可学习，还需它的导数。不能先分别平均奖励、费用、duration 和后继再代入。

risk/discount occupancy 不等于物理访问概率。物理期望算力与实际路径预算仍须按真实生成 law 计账，不用风险权重替代费用账本。

## 4. 控制器：CE 外和 CE 内随机化必须分开

上游 [NDU-RL SEMANTICS](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SEMANTICS.md) 规定
\[
Q_{na}=\mathcal C_{\eta_n,p_{na}}(X_{naj}),\qquad
V_n=\sum_a\pi_{na}Q_{na}.
\]
动作随机化位于每动作条件 CE **外面**。令 actor logits 为 \(\ell_{na}\)，则
\[
\bar\ell_{na}=\lambda_n\pi_{na}(Q_{na}-V_n),
\]
\[
\bar z_{naj}=\lambda_n\pi_{na}(p_{naj}-w_{naj})/\eta_n,
\quad
\lambda_{c(n,a,j)}\mathrel{+}=
\lambda_n\pi_{na}w_{naj}\beta_{naj}.
\]
同一个 actor 在不同状态被调用时，需要对所有状态的 logits 做共享参数 VJP。当前动作 score 乘之前累积的 \(\lambda_n\)；当前 transition 的风险权重影响后继 occupancy，不把它重复塞到当前动作 score。该口径与 [SHARED_ACTOR](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SHARED_ACTOR.md) 一致。

若 eta 被各动作共用，当前 eta cotangent 还需把各动作相加：
\[
\bar\eta_n=-\lambda_n\sum_a\pi_{na}
D_{\rm KL}(w_{na}\Vert p_{na})/\eta_n^2.
\]
所有 primitive 偏导在网络参数共享时再共同反传。

如果另定义 **CE 内** 随机化，
\[
\widetilde V_n=\mathcal C_{\eta_n,\pi_{na}p_{naj}}(X_{naj}),
\]
记联合倾斜权重 \(W_{naj}\)，则当前 actor logit cotangent 是
\[
\lambda_n\left(\pi_{na}-\sum_jW_{naj}\right)/\eta_n.
\]
这与上式不是可直接替换的写法。例：两个确定动作值 0、1，等概率，eta=4。CE 外值 .5，第二 logit 导数 .25；CE 内值约 .16874931316，第二 logit 导数约 .12050344751。eta→0 才恢复相同的风险中性形式。

所有层都是同 eta 的 CE 时可以按正确 joint law flatten；交替使用 CE 外动作平均后，一般不能把整个过程换成物理轨迹上的单一 CE。这也是策略概率 score 与 transition 风险 score 必须分别推导的原因。

## 5. 新观察 law 与 posterior 必须由同一个 Bayes 模型耦合

令 hidden prior 为 \(q_\theta(h)\)，观察 likelihood 为
\(L_\theta(o\mid h,a)\)。有
\[
p_\theta(o\mid a)=\sum_hq_\theta(h)L_\theta(o\mid h,a),
\quad
q_\theta(h\mid o,a)=
q_\theta(h)L_\theta(o\mid h,a)/p_\theta(o\mid a).
\]
不能一边让 posterior 随 likelihood 改变，一边无理由冻结相应观察 marginal。

common-eta 且固定每个 observation 后的决策时，
\[
\sum_op_\theta(o)\sum_hq_\theta(h\mid o)e^{-\eta U_\theta(h,o)}
=\sum_{h,o}q_\theta(h)L_\theta(o\mid h)e^{-\eta U_\theta(h,o)}.
\]
对整个等式求导，posterior 的 normalization 与观察 marginal 项相互抵消，留下正确 joint score。只保留 posterior 导数会破坏这个恒等式。变化 eta 时通常不能 flatten，但 Bayes 参数耦合仍然必须保留。

### 一个闭式反例

取 \(P(H=0)=P(H=1)=1/2\)，二元观察 \(O\)，
\[
P_\theta(O=1\mid H=0)=a_\theta=
\sigma(\log(1/3)+\theta),\quad
P(O=1\mid H=1)=1/2.
\]
固定策略猜 \(H=O\)，猜对 payoff=1，否则0。基线 \(\theta=0\) 时 \(a=1/4,a'=3/16\)。观察 marginal 是 \((5/8,3/8)\)，两观察下的正确率为 \((3/5,2/3)\)。

真实总正确率 \(s=(1-a+1/2)/2=5/8\)，
\[
s'=-3/32.
\]
若改 posterior 却冻结观察 marginal，则伪目标的正确率导数为
\[
(5/8)(-8/25)(3/16)+(3/8)(-8/9)(3/16)=-1/10.
\]
两者比值为 \(16/15\)。在风险中性时这已是错目标；common eta=4 时相同基线 Bernoulli CE 的导数比例仍为 \(16/15\)。真实嵌套值与 joint CE 的导数约为 -.05953781730，而冻结 marginal 的不同目标约为 -.06350700512。

此例假设 likelihood 参数描述可变的真实观察机制。如果 theta 只是对不可控真实世界的模型估计，直接用估计 law 替换外部真 law 又是另一问题，不能把模型 belief 的自我改变视为实际传感器改善。

## 6. 学习 belief、控制生成分布与路径重参数化

当 \(U=(0,1)\) 固定时，增加模型 \(p\) 对好结果的概率就会提高 CE。如果 p 只是对固定未知世界的预测，最大化这个内部 CE 可把 belief 推向“好结果必然发生”，而外部生成质量完全没变。正确的概率预测仍需校准/统计目标或已验证的模型误差约束；不能因 logit 导数存在就宣布 belief 已被有效学习。风险倾斜 \(w\) 也不是自动校准的预测分布。相关打分规则问题见 [RISK_CALIBRATION_ZH.md](RISK_CALIBRATION_ZH.md)。

若 p 是真正受控的采样 law，上述 law score 可以用于该控制目标，但必须对实际 sampler 概率求导，并包含相应真实成本、支持和外部收益。已知有限 law 的精确导数不等于从少量样本得到无偏、低方差梯度的保证；自归一化风险权重估计还有有限样本偏差与费用。

若生成过程已写成 \(Y_\theta=T_\theta(\epsilon)\)，且 \(\epsilon\) 的 law 固定，则可对 \(U_\theta(T_\theta(\epsilon))\) 做完整 pathwise derivative。不能对同一分布变化既完整重参数化又再重复加 score。离散/不可微部分可用合适的 law score，连续部分可走 pathwise，前提是分解一致。

当前真实 H2 的外部正负噪声 law 固定，Hepta passage 在被审计 core 中是确定 mean-reset 计算，不是实际抽样 spike。因此此前固定-law 全前向 AD 合同一致。若以后改成随机 spike、可学习 sampler、受控 sensing 或 state-dependent eta，必须重新加入相应项。

上述公式假设固定支持且正概率。固定为零的分支可从支持删除；若训练会改变 top-k、动作可行集合或零概率支持，不能直接在跨边界处使用 log-score 光滑公式。

## 7. 高精度参考与实际核验

[law_gradient_reference.py](law_gradient_reference.py) 以 90 位 Decimal 实现有限 CE 的独立标量 evaluator、解析 payoff/logit/eta 导数、共享一参数的两层递归例子，以及 Bayes-coupled observation 例子。[verify_law_gradient.py](verify_law_gradient.py) 用独立 value-only 路线做中心差分；这不是对旧生成器执行 probability/eta 训练。

源码先冻结，随后在既有 ROG CPU 运行。job `1a275c62f05-10ced-1a945` 经正常 H status 读回 succeeded、exit 0、output_complete=true、output_durable=true。主函数耗时 0.02881114708725363 秒，不含解释器与传输；未安装依赖、使用 GPU 或读新数据。

检查包含：

- 四个预定有限配置，覆盖 eta=0、4、1、\(10^{-8}\)，共 23 个 payoff/logit/eta 坐标中心差分。
- 零点 eta 的单侧差分，以及 eta=\(10^{-24}\) 对风险中性 logit/eta 极限的接近。
- 两个预定参数点的完整两层共享参数例子，同时改变各层 logits、payoff、eta 和公共费用，独立检查完整链。
- 公共 logits 平移、确定 payoff 平移、梯度归一/零和及 eta 非增性。
- common eta=0/4 的 observation-law 与 joint-law 等价，以及错误冻结 marginal 的 16/15 反例。
- CE 内/外 actor 梯度差别、确定单分支 payoff 和四个非法输入。

中心步长固定 \(10^{-18}\)，预定中心差分阈值 \(10^{-30}\)。23 个坐标与 2 个共享递归方向全部通过；最大中心误差
\(2.57448879471910760599552833835733228764894585094284186\times10^{-37}\)。
零点 eta 单侧检查有独立的 \(10^{-16}\) 阈值，没有把边界单侧差分混报成中心差分。

该高精度小例只是公式/实现核验，不能推成机器精度全域稳定证书、未知 law 估计器性能或真实模型训练成功。生产 F64 小 eta 实现应注意 \((p-w)/eta\) 和 KL/eta² 的消去误差，可以使用 expm1/log1p 或带明确误差控制的展开；本参考不靠放大 F64 容差掩盖该问题。

原始 `law_gradient_witness.json`：15838 bytes，SHA256
`8f60e5020fb37eb673b5169b1af9c2bbb47d3c55f533fcf1bc39497853f63d1d`。
source/witness manifest：569 bytes，SHA256
`5cc41367670d15f088305624d8d5b15ab61c66fd7c2f2bcb3415b858824f970d`。
全部源码、逐项误差、反例数值和执行终态保留在对应收据。

## 8. 下一训练合同必须明确什么

应先声明哪些分布是外部真 law、哪些是待校准 belief、哪些是真正可控 sampler；eta 是外部偏好还是目标的一部分；actor 使用 CE 内还是 CE 外混合；费用/duration 的联合 law 如何进入目标；参数共享和状态链如何反传。然后冻结训练/选择/评估与费用协议。

现有生成器的固定-law 参数审计、本文的有限概率导数参考、以及未来实际学习成功，是三个不同层次的证据。当前没有通过把 posterior 或 eta 改得更乐观，替代真实多模态任务改善。
