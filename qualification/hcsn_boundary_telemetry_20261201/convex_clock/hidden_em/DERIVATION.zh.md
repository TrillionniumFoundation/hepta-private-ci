# 隐藏中间状态下的价格耦合首达模型：闭式 M 步与其边界

本节把全观测漂移回归推进到一个确实不向训练提供中间状态的两阶段模型。结论是：**精确后验 E 步后，六个漂移系数的 M 步仍是两个岭线性系统，精确 EM 单调改善带惩罚的观测目标。** 观测似然已经可以非凸；E 步仍要积分；闭式 M 步不推出一次全局解或训练时间优势。

EM 是已有的统计方法，单调性的一般来源是 Dempster、Laird、Rubin（1977）。这里推导的是该连续吸收、固定原价格算子模型的充分统计与下降量，不把 EM 本身称为新算法。文末列出原始来源。

## 1. 模型、固定量与实际观测

每条记录的已知输入为正初始裕度 u 与外源输入 s。第一段长度 h1、第二段观测窗口 h2、两段正噪声 σ1、σ2 都已知。以零为吸收边界，第一段漂移为

\[
z_1(s)=(1,s)^T,\qquad \mu_1=\alpha^Tz_1(s),\qquad\alpha\in\mathbb R^2.
\]

若第一段存活，其末状态 Y>0 是潜变量。调用仓库固定 He–Xiong 原模型价格函数 `native_graph.prices(Y)`，得到归一化 equity A(Y) 与 debt-shortfall L(Y)，定义

\[
g_s(Y)=\left(1,s,\frac{A(Y)}{1+A(Y)},\frac{L(Y)}{L_0}\right)^T,
\quad L_0=\mathrm{BASE\_LOSS}>0,
\quad\mu_2(Y)=\beta^Tg_s(Y),\quad\beta\in\mathbb R^4.
\]

价格参数和自由边界固定。给定 Y 后，第二段漂移在整段内冻结；本模型没有把它替换为随第二段状态实时变化的 μ2(X(t))。两段 Brownian 增量独立，连续路径首次到零即吸收。本节没有隐藏复位或未建模的反复脉冲。

训练记录仅为 `(u,s,kind,time)`：

- E1：第一段首次吸收，观测时间 τ1∈(0,h1]；
- E2：第一段存活、第二段首次吸收，观测段内时间 τ2∈(0,h2]；
- C：直到固定行政截止时间仍存活，仅知道该右删失事件。

训练看不到 Y，也看不到删失时的终态 V。初始裕度 u 是声明的已知实验条件，并未把它作为另一个待训练隐藏头。六个待估参数为 θ=(α,β)。

## 2. 连续吸收的观测似然

对已知正噪声 σ，吸收转移核与首达密度分别为

\[
K_h(x,y;\mu,\sigma)=\frac{e^{-(y-x-\mu h)^2/(2\sigma^2h)}}{\sqrt{2\pi\sigma^2h}}
\left(1-e^{-2xy/(\sigma^2h)}\right),\qquad x,y>0,
\]

\[
f_h(x;\mu,\sigma)=\frac{x}{\sigma\sqrt{2\pi h^3}}
 e^{-(x+\mu h)^2/(2\sigma^2h)},
\qquad
S_h(x;\mu,\sigma)=\int_0^\infty K_h(x,v;\mu,\sigma)\,dv.
\]

这些因子已经包含整段连续存活或首次吸收；没有仅检查采样端点。设 K1 为第一段核，f2、S2 为第二段函数，则三种观测的边际似然为

\[
p_\theta(O)=
\begin{cases}
f_{\tau_1}(u;\alpha^Tz_1,\sigma_1),&O\in E1,\\
\int_0^\infty K_1(u,y;\alpha^Tz_1)f_{\tau_2}(y;\beta^Tg_s(y),\sigma_2)dy,&O\in E2,\\
\int_0^\infty K_1(u,y;\alpha^Tz_1)S_{h_2}(y;\beta^Tg_s(y),\sigma_2)dy,&O\in C.
\end{cases}
\]

E2 的第一段存活概率已经在 K1 中；不能再乘一个 S1。C 的终态未观测，所以使用 S2；若后来额外提供终态，则相应因子应改为 K2，而不是 K2×S2。

所有样本共同优化

\[
J(\theta)=-\frac1n\sum_{i=1}^n\log p_\theta(O_i)+\frac\lambda2\|\theta\|^2.
\]

以下单调性针对这个同一个带惩罚目标。λ>0 时，未经惩罚的原始 NLL 不保证每一步也下降。

## 3. E 步只使用当前模型后验

固定第 k 步旧参数 θk。对于 E2 和 C，用上述相应积分项除以观测似然，得到一维后验密度

\[
q_i^k(y)=p_{\theta^k}(Y_i=y\mid O_i,u_i,s_i).
\]

E1 没有需要补出的第二阶段状态。对于 C，数学上再引入未观测终态 V，其条件后验为

\[
r_i^k(v\mid y)=
\frac{K_{h_2}(y,v;\mu_2^k(y),\sigma_2)}{S_{h_2}(y;\mu_2^k(y),\sigma_2)},\quad v>0.
\]

这不增加任何观测信息。它只是让完整数据似然成为 K1×K2，便于识别其二次参数结构。实际实现无需二维积分，也无需采样或读取真实 V。

对第二段核求漂移导数：

\[
\partial_\mu K_{h_2}(y,v;\mu,\sigma_2)
=\frac{v-y-\mu h_2}{\sigma_2^2}K_{h_2}(y,v;\mu,\sigma_2).
\]

对 v 积分后得到删失所需的唯一终态矩

\[
\delta_i^k(y):=E[V-y\mid y,C,\theta^k]
=\mu_2^k(y)h_2+\sigma_2^2\partial_\mu\log S_{h_2}(y;\mu_2^k(y),\sigma_2).
\]

其中

\[
\partial_\mu S_h(y;\mu,\sigma)
=\frac{2y}{\sigma^2}e^{-2\mu y/\sigma^2}
\Phi\left(\frac{\mu h-y}{\sigma\sqrt h}\right).
\]

因此删失 β 右端项可直接按正权重的一维积分计算，无须先形成条件比值再做大数相消。这里的 μ2 **必须是旧参数**；把候选新 β 放进右端项会改变 EM 的辅助函数。

## 4. 为什么 M 步没有遗漏价格导数或反射项

给定完整数据状态时，每段漂移的参数依赖都形如

\[
\frac{(\Delta-h\mu)^2}{2\sigma^2h}.
\]

命中段取 Δ=-x，存活并观测末状态的段取 Δ=y-x。K 中的反射因子及 f 中的首达 prefactor 不含漂移参数。u、噪声、边界固定时，它们对候选 α、β 都是常数。

虽然 g_s(Y) 非线性依赖潜变量 Y，但价格映射本身不含待优化的 α、β。E 步固定 qk 后，M 步中的 y 是积分自变量，不能按一条确定性前向网络把 y 当作 α 的函数求导。它的参数依赖由后验重算进入下一次 E 步。

这也要求保留完整后验矩：E[g(Y)g(Y)^T] 一般不等于 g(E[Y])g(E[Y])^T，E[Yg(Y)] 也不能替换为 E[Y]g(E[Y])。把一个后验均值作为伪标签送入普通回归，并非这里证明的 EM。

## 5. 两个闭式岭系统

以下 E_i 都针对旧后验 qi^k。第一块为

\[
G_\alpha=
\sum_{i\in E1}\frac{\tau_{1i}}{\sigma_1^2}z_{1i}z_{1i}^T+
\sum_{i\in E2\cup C}\frac{h_1}{\sigma_1^2}z_{1i}z_{1i}^T+n\lambda I_2,
\]

\[
b_\alpha=
-\sum_{i\in E1}\frac{u_i}{\sigma_1^2}z_{1i}+
\sum_{i\in E2\cup C}\frac{E_i[Y]-u_i}{\sigma_1^2}z_{1i}.
\]

第二块为

\[
G_\beta=
\sum_{i\in E2}\frac{\tau_{2i}}{\sigma_2^2}E_i[g_i g_i^T]+
\sum_{i\in C}\frac{h_2}{\sigma_2^2}E_i[g_i g_i^T]+n\lambda I_4,
\]

\[
b_\beta=
-\sum_{i\in E2}\frac{E_i[Yg_i]}{\sigma_2^2}+
\sum_{i\in C}\frac{E_i[g_i\delta_i^k(Y)]}{\sigma_2^2}.
\]

于是

\[
\boxed{\alpha^{k+1}=G_\alpha^{-1}b_\alpha,\qquad
\beta^{k+1}=G_\beta^{-1}b_\beta.}
\]

λ>0 保证两块正定、M 步唯一；λ=0 则需要相应特征矩阵满秩，或明示使用伪逆及非唯一性。这里 n 是全部观测数，包括没有第二段的 E1；因为目标采用全样本平均 NLL，两块岭项均为 nλ，不能对第二块擅自改成第二段样本数乘 λ。

代码等价地先把 G、b 除以 n，再加 λI；闭式解不变。E[V²] 不影响这些线性系统，因为它只进入与新参数无关的 Q 常数。

## 6. 精确下降量、score 与数值条件

令 G=diag(Gα,Gβ)、b=(bα,bβ)，d=θk+1-θk。完整数据的带惩罚负 Q 函数为

\[
\mathcal C(\theta\mid\theta^k)=\tfrac12\theta^TG\theta-b^T\theta+\text{常数}.
\]

在精确后验积分与精确 M 步下，EM 分解给出

\[
n\{J(\theta^{k+1})-J(\theta^k)\}
=\mathcal C(\theta^{k+1}\mid\theta^k)-\mathcal C(\theta^k\mid\theta^k)
-\sum_iD_{KL}(q_i^k\Vert q_i^{k+1}),
\]

这里删失记录的 q 是包含 Y,V 的完整后验。因为岭系统精确最小化二次函数，

\[
\boxed{J(\theta^k)-J(\theta^{k+1})\ge\frac1{2n}d^TGd\ge0.}
\]

这给出比仅检查目标不增更明确的逐步验证量。代码的 G 已除以 n，因此直接记录 `observed_drop - .5*d@gram@d`。

对边际积分直接求导，也得到 Fisher score 恒等式

\[
\nabla J(\theta^k)=\frac{G\theta^k-b}{n}.
\]

可用独立有限差分检查它：E1 的 log-likelihood score 为 z1(-u-μ1τ1)/σ1²；E2、C 的 α score 为 E[z1(Y-u-μ1h1)/σ1²]；E2 的 β score 为 E[-g(Y)(Y+μ2(Y)τ2)/σ2²]；C 的 β score 为 E[g(Y)∂μ log S2]。再取平均负号并加 λθ，就是目标梯度。

精确 EM 的固定点满足这个一阶驻点条件，但没有由此得到全局最优性或整个迭代序列的无条件收敛定理。实现使用自适应数值求积，误差估计并非外向舍入界；所以理论下降式必须与实际目标、求积诊断及固定容差一起报告。

## 7. 原价格特征下的观测非凸反例

完整数据二次不等于观测似然凸。令 sc 是完整数据 log-likelihood score，Hc 是其负 Hessian，对边际积分再求导即得 Louis 恒等式

\[
\nabla^2[-\log p_\theta(O)]=E[H_c\mid O]-\operatorname{Cov}(s_c\mid O).
\]

后验 score 协方差可以使观测 Hessian 出现负方向。`nonconvexity_check.py` 使用原 `native_graph.prices` 和独立正核积分给出一个具体数值反例：

\[
u=.6,\ s=.2,\ h_1=.35,\ \tau_2=.5,\ (\sigma_1,\sigma_2)=(.7,.6),
\]

\[
\theta=(-.25,.35,1.101024520157332,-1.8141398852129078,
-2.187610405559024,1.7700884294577834).
\]

该单记录观测 NLL 的最小 Hessian 特征值为 **-0.04829413563**；独立对 score 作中心差分，Hessian 最大逐项差为 1.40e-11。沿记录的单位负曲率方向取 ±0.05 两点，中点 NLL 高于两端平均 **6.03645e-5**。加入实验的 λ=.001 后，负特征值仍为 -0.04729413563，中点违反量仍为 **5.91145e-5**。全部参数、方向、矩阵和求积误差保存在 `nonconvexity_results.json`。

这是可重复的数值反例，不是外向舍入区间证明；其负曲率量级远大于所观察的独立数值差异。它直接阻止把前一“每段漂移对训练参数和状态联合仿射”的凸性论证套用到当前隐藏非线性价格特征模型。

## 8. 没有引入隐藏监督；没有推出任意网络免训练

`study.py` 的模拟器只返回四列观测。真实 Y 仅在生成器内部用于生成第二段观测，然后被丢弃；训练的 Evaluator 只接收四列数组、固定价格函数和候选参数。删失 V 从未作为训练输入。训练时出现的 y 是正核积分节点，不是保存的真实隐态或 oracle 标签。三种观测全部参与同一似然，没有只选择第二段已命中者。

因此本例确实训练了隐藏中间状态前后的两组漂移权重，而不是先获得隐藏目标再做监督回归。代价是每次权重更新前都要根据完整观测似然重算后验充分统计。这个成本、缺失信息引起的迭代次数，以及同目标直接优化的成本，都必须实际测量。

条件性扩展也需分清：更多层或 recurrent 网络在给定完整潜在状态与固定段输入时，漂移块仍可能保持上述二次结构；但其 E 步会变成多维后验推断，本节没有给出低成本精确算法。若同时学习原价格参数、噪声、边界或非线性状态编码器，反射因子或特征本身会依赖候选参数，本文这两个岭 M 步不再覆盖全部待训练参数。若添加并训练 softmax 等终态标签发射层，还需要其额外的数值 M 步；不能把这里的事件时间监督结果当作全模态语言模型训练结论。

## 原始方法来源与复算

- Dempster, A. P., Laird, N. M., Rubin, D. B. (1977). *Maximum Likelihood from Incomplete Data via the EM Algorithm*. JRSS B 39(1). DOI: https://doi.org/10.1111/j.2517-6161.1977.tb01600.x 。原文扫描：https://web.mit.edu/6.435/www/Dempster77.pdf 。本文使用其 EM/MAP 单调性框架，专门给出当前模型的二次下降量。
- Louis, T. A. (1982). *Finding the Observed Information Matrix When Using the EM Algorithm*. JRSS B 44(2), 226–233. DOI: https://doi.org/10.1111/j.2517-6161.1982.tb01203.x 。出版社：https://academic.oup.com/jrsssb/article/44/2/226/7027638 。本文独立由边际积分求导得到上述 Hessian 分解。

```sh
OPENBLAS_NUM_THREADS=1 python nonconvexity_check.py
OPENBLAS_NUM_THREADS=1 python study.py
```

实验设计、预算、质量门与原始实际结果分别由 `PROTOCOL.zh.md` 和 `results.json` 保存；本推导不改变事先固定的种子、样本量、初始化或迭代限制。
