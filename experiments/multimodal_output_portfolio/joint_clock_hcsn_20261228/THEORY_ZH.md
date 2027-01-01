# 同时多输出的共享服务时钟：状态、预算与联合目标

日期：2026-12-28（America/New_York）。

本原型把每一步控制定义为四个输出过程的同时服务分配。五维 simplex 的前四个坐标是 text/audio/image/video 的服务份额，第五个坐标是 idle。它们不是“随机选一个模态”的概率：本步四个模态都用共同前态计算自己的 rates，再以相应非负局部时钟推进，最后一起提交联合后态。

这里的预算单位是声明的逻辑服务量。实现每一步仍计算四组 rates；服务预算不等于实际 MAC、显存或 wall clock。本文证明所声明实数模型的不变量，推导一个同服务量下均分严格优于 one-hot 的解析对照，并给出直接训练的目标含义。数值执行及自然媒体质量需由相应产物另行记录。

## 1. 状态和同时更新的精确定义

设四模态特征为 \(x=(x_1,\ldots,x_4)\)，观测 mask 为
\(o\in\{0,1\}^4\)，至少一项可观测。共享条件 \(c_\theta(x,o)\) 只读取 \(o_m=1\) 的输入及 mask。目标特征可以作为外部训练标签，不能因此进入在线 controller 的条件。

每个模态有 \(d\) 个 HCSN 状态通道，
\[
s_{k,m,j}=(b_{k,m,j},a_{k,m,j})\in[0,1]^2,
\quad m=1,\ldots,4,\quad j=1,\ldots,d .
\]
共享初始化器从条件产生全部四模态初态；使用 sigmoid 初始化时，其实数输出位于该状态盒中。所有待生成的模态共用条件与联合前态，但各有自己的 readout。

固定整数时域 \(H\ge1\)、总服务额度 \(B\ge0\)，定义
\[
\mathrm{cap}=B/H,\qquad R_0=B .
\]
在步骤 \(k=0,\ldots,H-1\)，令 \(z_k\) 包含共同前态、条件、剩余服务和已声明的步数特征。controller 给出
\[
q_k=(q_{k,1},\ldots,q_{k,4},q_{k,\mathrm{idle}})
\in\Delta_5,\qquad
q_{k,m}\ge0,\quad \sum_{m=1}^4q_{k,m}+q_{k,\mathrm{idle}}=1 .
\tag{1}
\]
本步分给模态 \(m\) 的服务为
\[
v_{k,m}=\mathrm{cap}\,q_{k,m}.
\tag{2}
\]

四组 rates/time heads 都先读取同一个 \(z_k\)，产生 drive
\(d_{k,m,j}\) 与 time preactivation \(t_{k,m,j}\)。沿用现有
[affine_coefficients](../../../tools/hcsn/direct_stem_20261227/upstream/model.py)，向第 \(m\) 模态传入
\[
dt_{\min}=0.05\,v_{k,m},\qquad
dt_{\max}=0.8\,v_{k,m}.
\]
实际局部时钟为
\[
\tau_{k,m,j}
=v_{k,m}\rho_{k,m,j},\qquad
\rho_{k,m,j}=0.05+0.75\,\operatorname{sigmoid}(t_{k,m,j}),
\tag{3}
\]
所以
\[
0\le\tau_{k,m,j}\le0.8\,v_{k,m},
\]
且 \(v_{k,m}>0\)、preactivation 有限时严格位于对应端点之间。
服务份额是模态级标量；不同通道的 \(\rho\) 可以不同。不能把各通道局部时钟之和直接当成已经计量的物理运行时间。

对本步冻结的 channels \(\chi_{k,m,j}\)，联合更新为
\[
s_{k+1,m,j}
=\Phi_{\chi_{k,m,j}}(\tau_{k,m,j};s_{k,m,j}),
\qquad
R_{k+1}=R_k-\sum_{m=1}^4v_{k,m}.
\tag{4}
\]
只有全部局部更新完成后，才形成 \(z_{k+1}\) 并重新计算反馈。

“同时”指这个状态转移语义，而不是 GPU 必须物理并行执行四个 kernel。实现可以循环计算，但后一个模态的 rates 不得读取已经更新的前一个模态状态；那会成为另一种顺序反馈模型。对同一步局部计算重排顺序应得到相同的联合后态，除非实现有明确记录的数值归约差异。

## 2. 现有 affine map 对应的局部方程

固定一个模态和通道，令 \((c,p,h)\in[0,1]^3\) 分别是 call、put、hit channels。冻结这些系数后，现有解析流对应
\[
\begin{aligned}
\frac{da}{d\tau}
 &=\tfrac12-(\tfrac12+h)a,\\
\frac{db}{d\tau}
 &=\tfrac34\left(\frac{3c+9p}{16}+\frac h4a-b\right).
\end{aligned}
\tag{5}
\]
记
\[
\lambda=\tfrac12+h,\quad r=\tfrac34,\quad
a_\infty=\frac{1/2}{\lambda},\quad
b_\infty=\frac{3c+9p+4ha_\infty}{16}.
\]
则
\[
\begin{aligned}
a(\tau)&=e^{-\lambda\tau}a_0+
 (1-e^{-\lambda\tau})a_\infty,\\
b(\tau)&=e^{-r\tau}b_0+
 (1-e^{-r\tau})b_\infty+
 \frac{rh}{4}\,I(\tau)(a_0-a_\infty),
\end{aligned}
\tag{6}
\]
其中非负积分
\[
I(\tau)=\int_0^\tau e^{-r(\tau-u)}e^{-\lambda u}\,du
=\begin{cases}
\dfrac{e^{-r\tau}-e^{-\lambda\tau}}{\lambda-r},
 &\lambda\ne r,\\
\tau e^{-r\tau},&\lambda=r.
\end{cases}
\tag{7}
\]
因此重根不是模型奇点。零份额给出 \(\tau=0\)，式 (6) 是恒等映射。

上游数值实现对
\(\varphi(g)=(1-e^{-g})/g\)、\(g=(\lambda-r)\tau\)
的近零分支使用三阶展开。解析截断差满足
\[
\left|\varphi(g)-\left(1-\frac g2+\frac{g^2}{6}-\frac{g^3}{24}\right)\right|
\le \frac{e^{|g|}|g|^4}{120}.
\tag{8}
\]
这只界定该展开的实数截断误差，不是整个浮点实现的有向舍入包络。后文不变量针对解析流；softmax、指数函数、预算乘除和扣减的机器误差须在实际数值资格中单列。

## 3. 联合状态盒不变量

**命题 1。** 若本步所有初态位于 \([0,1]^2\)，channels 位于 \([0,1]^3\)，且所有局部时钟非负，则式 (4) 的全部后态仍位于同一乘积状态盒。该结论允许 channels、份额和时间 head 依赖任意合法的共同前态。

**证明。** 先固定一组本步系数。因为
\[
\lambda\in[1/2,3/2],\qquad a_\infty\in[1/3,1],
\]
式 (6) 的 \(a(\tau)\) 是 \(a_0\) 与 \(a_\infty\) 的凸组合，所以
\(0\le a(\tau)\le1\)。

再把第二个方程写成
\[
b(\tau)
=e^{-r\tau}b_0+
r\int_0^\tau e^{-r(\tau-u)}
\left(\frac{3c+9p}{16}+\frac h4a(u)\right)du .
\tag{9}
\]
括号内位于 \([0,1]\)，因为其最大值不超过
\((3+9)/16+1/4=1\)。
两部分的非负权重之和为
\(e^{-r\tau}+r\int_0^\tau e^{-r(\tau-u)}du=1\)，故 \(b(\tau)\in[0,1]\)。
该推导也覆盖 \(\tau=0\)。

本步每个通道都从原先盒内的状态出发，只用已经冻结的合法系数和非负时钟，因此全部模态同时更新后的笛卡尔积仍在盒中。下一步重新选择任何合法反馈系数，重复同一结论；对固定有限 \(H\) 归纳即证。□

这不是全反馈映射的收缩证明。rates、time 和份额依赖前态时，Jacobian 包含这些依赖的导数；局部衰减指数不能代替它们。该盒也不约束外部 context、readout 特征或任意额外 cell 记忆。

## 4. 共享服务账本不变量

**命题 2。** 在式 (1) 的合法 simplex 约束与固定 \(\mathrm{cap}=B/H\) 下，
\[
R_k=B-\mathrm{cap}\sum_{\ell=0}^{k-1}
(1-q_{\ell,\mathrm{idle}})
\ge B-k\,\mathrm{cap}\ge0,\qquad 0\le k\le H .
\tag{10}
\]
特别地，每个尚未完成的步骤 \(k<H\) 都有
\(R_k\ge\mathrm{cap}\)，故本步最大分配不会超过剩余账面服务。

**证明。** 每步消耗
\[
v_k=\sum_{m=1}^4v_{k,m}
=\mathrm{cap}(1-q_{k,\mathrm{idle}})
\in[0,\mathrm{cap}].
\]
将式 (4) 逐步相加，并使用每项上界 \(\mathrm{cap}\)，即得式 (10)。
同时
\[
R_H=\mathrm{cap}\sum_{k=0}^{H-1}q_{k,\mathrm{idle}},
\qquad
\sum_{k,m}v_{k,m}=B-R_H\le B.
\tag{11}
\]
□

因此本版本的 idle 保留在剩余账本中，但固定的后续 cap 不会因之前 idle 而升高。任何已经 idle 的额度都不能在后续步骤超额补花；式 (11) 正是最终未使用服务。若要实现可跨时重新分配的服务池，必须另外修改每步上限规则及其控制语义，不能把当前固定 cap 描述成已有该能力。

服务价格只能对登记的实际逻辑服务 \(B-R_H\) 计一次。局部时钟 \(\tau\)、完整 cap、actor/rates 的真实计算成本不能在没有新单位合同的情况下相互替代。本原型每步计算四组 rates 的物理工作不会因某一 \(q_m=0\) 或 idle 较大而自动消失。

当前 [model.py](model.py) 用等价正式
\(R_k=\mathrm{cap}(H-k+\sum_{\ell<k}q_{\ell,\mathrm{idle}})\)
计算剩余账本，同时独立保存
\(\mathrm{spent}=\mathrm{cap}\sum_{k,m\le4}q_{k,m}\)。
实数下二者严格互补；实现接受带浮点容差的 simplex，因而还单独检查二者与 \(B\) 的残差。当前 API 要求正 \(B\)；上述证明中的 \(B=0\) 只是一项数学退化情形，不扩展接口允许范围。

## 5. 固定有限输入上的训练目标

预先固定有限输入集合 \(x_i\)、概率 \(\mu_i>0\) 且
\(\sum_i\mu_i=1\)，固定观测 mask、外部目标标签以及 \(B,H\)。
联合终端特征输出为
\[
\widehat y_\theta(x_i)
=(\widehat y_{\theta,1}(s_{H,1}),\ldots,
  \widehat y_{\theta,4}(s_{H,4})) .
\]
它是四模态输出元组，不是把不同媒体直接相加。
外部目标 mask \(r_i\) 与观测 mask 分开声明，至少选择一个被评分的模态；它可以选择全部四模态，而不必等于观测 mask 的补集。
当前实现的联合误差为
\[
\ell_J(\widehat y,y,r)
=\frac{1}{\sum_mr_m}
  \sum_{m=1}^4r_m\frac{\|\widehat y_m-y_m\|^2}{D},
\]
其中 \(D\) 是每模态特征维数。
固定非负服务价格 \(\lambda\)，定义
\[
C_{\theta,i}
=\ell_J(\widehat y_\theta(x_i),y_i,r_i)
 +\lambda(B-R_{\theta,H,i}).
\tag{12}
\]
机器实现按独立记录的 spent 计费，并核对第 4 节残差。“联合”意味着同一外部目标评价整个输出元组；这个误差和本身没有额外加入跨模态交叉项。

正风险参数 \(\eta>0\) 下的有限输入 entropic 风险成本是
\[
\mathcal L_\eta(\theta)
=\frac1\eta\log\sum_i\mu_i e^{\eta C_{\theta,i}}.
\tag{13}
\]
当前 finite_input_root_cost 接口明确使用均匀 law \(\mu_i=1/N\)，并没有任意输入权重参数。式 (13) 写出一般固定有限权重的数学形式，用于区分目标与抽样。
在计算图可微处，总梯度为
\[
\nabla_\theta\mathcal L_\eta
=\sum_i \widetilde\mu_{\theta,i}\,\nabla_\theta C_{\theta,i},
\qquad
\widetilde\mu_{\theta,i}
=\frac{\mu_i e^{\eta C_{\theta,i}}}
       {\sum_j\mu_j e^{\eta C_{\theta,j}}}.
\tag{14}
\]
\(\nabla C\) 包含共享 encoder adapter、四初态、每步 rates/time、份额、剩余服务和 readout 的全部依赖。这里没有随机选择模态的离散 law，也不应加入 categorical log-probability score。把已产生的份额 detach 后重放，虽可能保持本次前向结果，却会删掉 actor 的总梯度。

若声明 \(\eta=0\) 的期望 profile，则单独使用
\(\mathcal L_0=\sum_i\mu_i C_i\) 及其梯度。完整有限输入上的精确聚合不等于对未知总体随机 minibatch 的无偏 root 梯度；后者仍有归一化比值偏差等问题。
非光滑操作、数值稳定性、真实 encoder/decoder 图和训练效果按实际模型范围判断。

本目录选择一个明确的 entropic 训练目标，并不因此实现所有一般 NDU。一般标量 BSDE 的参数敏感度和 pre-input 聚合条件见
[GENERAL_NDU_SENSITIVITY_ZH.md](../../../research/ndu_portfolio_audit_20261228/GENERAL_NDU_SENSITIVITY_ZH.md)。

## 6. 与其他 portfolio 语义的区别

| 语义 | \(q\) 决定什么 | 一步实际发生什么 |
|---|---|---|
| 本原型的同时服务 | 四模态局部时钟的份额 | 从共同前态推进四个过程，再一起提交 |
| Categorical 选择 | 一个完整动作的抽样概率 | 只执行被抽中的动作，其余不执行该动作 |
| 同空间输出线性组合 | 已有输出的混合系数 | 形成 \(\sum_mq_my_m\)，须有可比较表示与另行成本 |
| 独立随机时钟模型 | 漂移与 Brownian 时钟的速率 | 例如 \(dY_m=b_mq_mdt+\sigma_m\sqrt{q_m}\,dW_m\)，需真实噪声及联合 law |

Categorical 控制的分支概率平均不等于
\(\Phi_m(\rho_m\mathrm{cap}\,q_m;s_m)\)。
先求分支期望状态再评分也不等于先评分再聚合。固定若干动作值时的“随机混合不超过最佳动作”命题，不排除本模型的内点份额有优势，因为 \(q\) 在这里改变实际转移和四个输出，不只是重新分配固定分支的概率。

本原型没有引入 \(\sqrt q\) Brownian 项。即使另建独立随机时钟模型，对于相同常数 \(\sigma\) 和 \(\sum q_m=1\)，标量和的瞬时方差也是
\(\sum_m\sigma^2q_m=\sigma^2\)，不能仅凭 \(\sqrt q\) 宣称均分降低了风险。
若改成同一个 Brownian 噪声下的线性和
\(\sum_m q_m\sigma_m\,dW\)，方差系数为
\((\sum_mq_m\sigma_m)^2\)；若混合多个相关噪声，还需要相应交叉协方差。这些是不同动力学，不是当前服务时钟的隐含模型。

下一节在完全确定的环境中构造内点分配优势。该优势来自终端四输出目标及可行控制的几何形状，不需要噪声分散解释。

## 7. 使用真实 pinned channels 的解析校准

### 7.1 相同 renewal 单元与严格单调终态

取 \(H=1\)、\(B>0\)、四个相同单通道单元，常数
\[
\mathrm{drive\_pre}=0.825,\qquad
\mathrm{time\_pre}=0 .
\]
这使上游 channels 的输入恰为零，得到
\[
c=0,\qquad p=1,\qquad h=5/8,\qquad
\rho=0.05+0.75/2=17/40 .
\]
取全部初态
\[
a_0=4/9,\qquad b_0=1/4 .
\]
这些值可由有限 sigmoid bias 给出，且 \(a_0=a_\infty\)。式 (6) 简化为
\[
a(\tau)=4/9,\qquad
b(\tau)=\frac{91}{144}-\frac{55}{144}e^{-3\tau/4}.
\tag{15}
\]
它对 \(\tau\ge0\) 严格递增；没有使用无法从 pinned channels 得到的任意系数组合。

令 readout 读取 \(b\)，记
\[
K=\frac{55}{144},\qquad
\alpha=\frac{51B}{160},\qquad
\zeta=e^{-\alpha/4}.
\]
分配 \(q_m\) 后的终端为
\[
b_m(q_m)=\frac{91}{144}-K e^{-\alpha q_m}.
\tag{16}
\]
四个目标均取
\[
b^\star=b_m(1/4)
=\frac{91}{144}-K\zeta,
\]
并先用误差和表达联合目标：
\[
E(q)=\sum_{m=1}^4(b_m(q_m)-b^\star)^2
=K^2\sum_{m=1}^4(e^{-\alpha q_m}-\zeta)^2.
\tag{17}
\]
当前代码对四目标使用均值，等于 \(E(q)/4\)；下述零点、相对大小和比值不受此统一缩放影响。

### 7.2 同服务量下严格优于 one-hot 与 random-one-hot

先比较全部使用 \(B\) 服务的控制，即
\(q_{\mathrm{idle}}=0\)、\(\sum_{m=1}^4q_m=1\)。
由式 (16) 严格单调，
\[
E(q)=0
\quad\Longleftrightarrow\quad
q_1=q_2=q_3=q_4=1/4 .
\tag{18}
\]
因此均分是该四模态 simplex 面中的唯一最优分配。
任一 one-hot \(e_j\) 的误差都是同一个严格正数
\[
E_{\rm onehot}
=K^2\left[
 (e^{-\alpha}-\zeta)^2+3(1-\zeta)^2
\right]>0.
\tag{19}
\]
随机抽取一个 one-hot 时，无论抽样概率如何，每个实现的误差仍为式 (19)，因此期望误差和正 \(\eta\) 的 entropic 风险成本都等于该值。均分误差为零。
两种控制使用同一 \(B\)，加入共同服务价格 \(\lambda B\) 不改变严格比较。

这里的“内点”指四模态活跃面的相对内点；它位于五维 simplex 的零 idle 边界。有限 logits 的五维 softmax 不能精确产生该零 idle 点。
但它可以精确表示全部坐标为正的
\[
q_m=(1-\varepsilon)/4,\qquad
q_{\mathrm{idle}}=\varepsilon,\qquad 0<\varepsilon<1 .
\]
由 \(u\mapsto e^{-\alpha u}\) 的凸性，
\[
0<e^{-\alpha(1-\varepsilon)/4}-\zeta
\le\varepsilon(1-\zeta),
\]
所以
\[
\frac{E(q)}{E_{\rm onehot}}
\le\frac{4\varepsilon^2}{3}.
\tag{20}
\]

特别地，实际资格设计中的有限 actor
\[
q=(0.2475,0.2475,0.2475,0.2475,0.01)
\]
对应 \(\varepsilon=0.01\)。只要 actor bias 取上述五个数的对数、actor 权重取零，就能在实数图中表示该份额；式 (20) 给出误差不超过 one-hot 的 \(1/7500\)，因而严格更小。其使用服务为 \(0.99B\)，加入非负服务价格也不会逆转它对 full-service one-hot 的优势。

这同时区分了两个资格对象：强制均分用于核验解析边界零点；有限五维 softmax 的正常 forward 用于验证模型参数化确能取得严格更小误差。它们都不是自然媒体质量结论。

### 7.3 正服务价格可以产生真正五坐标内点

允许 idle，并继续按误差和的尺度考虑
\[
J_\lambda(q)
=\sum_{m=1}^4\ell(q_m)+\lambda B\sum_{m=1}^4q_m,
\quad
\ell(u)=K^2(e^{-\alpha u}-\zeta)^2,
\quad \sum_mq_m\le1 .
\tag{21}
\]
有
\[
\begin{aligned}
\ell'(u)&=-2K^2\alpha e^{-\alpha u}(e^{-\alpha u}-\zeta),\\
\ell''(u)&=2K^2\alpha^2e^{-\alpha u}(2e^{-\alpha u}-\zeta).
\end{aligned}
\tag{22}
\]
若
\[
0<\alpha<\frac43\log2 ,
\tag{23}
\]
则 \(\ell''(u)>0\) 对全部 \(u\in[0,1]\) 成立；例如 \(B=1\) 满足此条件。再取
\[
0<\lambda B<2K^2\alpha(1-\zeta).
\tag{24}
\]
每个一维目标在 \(u=0\) 的导数为负，在 \(u=1/4\) 的导数为正，因此存在唯一
\(u^\star\in(0,1/4)\)：
\[
u^\star
=-\frac1\alpha
\log\left(
\frac{\zeta+\sqrt{\zeta^2+2\lambda B/(K^2\alpha)}}{2}
\right).
\tag{25}
\]
四坐标都取 \(u^\star\)，得到
\[
q^\star=(u^\star,u^\star,u^\star,u^\star,1-4u^\star).
\tag{26}
\]
它的五个坐标均严格为正，且四个未约束的一阶导数同时为零。
可行域凸、式 (21) 严格凸，故它是唯一全局最小点，并可由有限 softmax logits 表示。

这是一项明确条件下的解析存在例子，不是任意参数和目标都会产生内点最优的结论。终端误差的曲率与服务价格的平衡，足以产生同时多输出的内点分配，不需要假设 \(\sqrt q\) 风险收益。
若使用当前代码的四模态均值误差，把本节 \(\lambda\) 换成代码价格的四倍，即得同一个等价最优化问题；价格阈值也须相应缩放。

### 7.4 对照的时域与计算范围

式 (19) 的严格比较固定 \(H=1\) 和同一控制时刻。在常系数单元中，flow 具有半群性质；若允许更多步骤且 \(H\) 是四的倍数，轮流 one-hot、让每个模态获得 \(H/4\) 次服务，也能使各自累计局部时钟达到均分的终态。不能把一步的严格比较扩大为所有顺序策略都不可能实现该终态。

该比较对齐逻辑服务，而非 MAC 或 wall clock。同时计算四组 rates 的成本，需要与顺序执行、固定 schedule 和其他控制器分别实测；解析例子不预告哪个实现具有更好的物理效率或自然生成质量。

## 8. 本原型补足的范围

它把 output portfolio 从选择一个完整输出动作扩展为同一步对四个生成过程分配可分服务，并把共同前态、联合后态、剩余服务与完整终端目标置于同一可微图中。状态盒与服务账本在上述实数条件下有明确不变量，内点资源分配的可能性也有可复核解析例子。

当前输出仍为四模态特征，预算仍为逻辑服务；真实媒体 decoder、全部计算计账、跨请求资源池、随机噪声与事件模型、自然任务效果和全局策略最优性没有由这些定理自动得到。它们分别需要匹配真实执行的模型与证据。
