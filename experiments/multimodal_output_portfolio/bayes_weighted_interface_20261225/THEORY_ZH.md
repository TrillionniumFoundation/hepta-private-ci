# 联合目标—反馈律到 weighted cubic 的完整有限 VJP

这是新的有限算子接口。它实现已发布 [动态 NDU 接线说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed5ede486195d9a7411b47143862baf5f7c835d8/experiments/multimodal_output_portfolio/dynamic_ndu_interface_20261225/DYNAMIC_NDU_INTERFACE_ZH.md) 的 Bayes 中心化链，尚未执行本目录资格。没有读取数据、训练目标后验、运行 HCSN 或媒体，也没有修改原实验。

## 1. 固定的信息类与目标

当前可见历史、固定外部偏好与动作已经给定。未知目标 Y 的支持有 1–8 个带身份的原子；真正可见的后续结果 E 只有 `minus/plus` 两类。输入是完整联合律 \(\mu_{ye}=P(Y=y,E=e\mid H,a)\)，不是某例已经实现的隐藏 Y。

对每个正概率 e，输出头提供 2–4 个真实 categorical 输出的 logits \(l_{ea}\)。它只按可见 e 分支，不接受 Y 索引；完整 payoff 表 \(R_{eya}\in[0,1]\) 给出每个潜在目标和输出组合的评分。该有限表可以表达相关目标，不假设目标维度独立，但不冒称已经运行真实 token/image decoder。此 profile 的输出 logits、payoff 表和当前偏好输入是独立输入；若调用方让它们依赖 posterior 或共享参数，必须将返回的各条 VJP 沿那些显式映射继续相加。

令 \(q_e=\sum_y\mu_{ye}\)、\(\beta_e(y)=\mu_{ye}/q_e\)、\(\pi_e=\operatorname{softmax}(l_e)\)。每个 child 先整合完整未知目标和输出律：

\[
Z_e=\sum_y\beta_e(y)\sum_a\pi_e(a)e^{-4R_{eya}},\qquad
v_e=-\tfrac14\log Z_e-c_e.
\tag{1}
\]

其中 \(c_e\in[0,.1]\) 是已经属于该后继的确定费用。父层复用原冻结 driver：

\[
(1+\rho)u+\kappa u^3=q_-v_-+q_+v_+
 -A\tanh^2\!\left(\sqrt{q_-q_+}(v_+-v_-)\right),
\quad V=u-c_{\rm now}.
\tag{2}
\]

当前费 \(c_{\rm now}\in[0,.1]\) 在父核之后扣；不能把未来费移动到父核之外，也不能重复扣总费用。偏好权重和 rho/kappa/A 映射全部固定，只返回其八维可见输入的 cotangent。费用导数用于已有外部成本映射的链式接口，不能把费用当作生成器可自由降低的评分参数。

这不是先固定真实 Y 计算递归、最后再在根平均。\(\mu\) 在每个实际可见结果后先形成合法 conditional law，随后 (1) 的未知目标风险才进入 (2)。没有真正目标信息的独立噪声不会改变 posterior。

## 2. 合成导数

设父核的 child 偏导为 \(a_e=\partial u/\partial v_e\)，概率 simplex 图中可取 \(b_-=0,b_+=u_p\)。child 对 posterior 的偏导为

\[
d_e(y)=-\frac{\sum_a\pi_e(a)e^{-4R_{eya}}}{4Z_e}.
\]

完整联合质量 cotangent 为

\[
\bar\mu_{ye}=b_e+\frac{a_e}{q_e}
       \left[d_e(y)-E_{\beta_e}d_e\right].
\tag{3}
\]

证明：\(d\beta_e=(d\mu_{\cdot e}-\beta_e\,dq_e)/q_e\)，代入父核微分即可。保留概率项而遗漏 posterior 项，会错误地令某些保持 q 不变的目标再分配方向导数为零。

沿用原 driver 的 \(D=1+\rho+3\kappa u^2\)、\(\Delta=v_+-v_-\)、\(z=\sqrt{pq}\Delta\)，以及
\(\chi=2A\Delta(\tanh z/z)\operatorname{sech}^2z\)，有

\[
\frac{a_-}{q}=\frac{1+p\chi}{D},\qquad
\frac{a_+}{p}=\frac{1-q\chi}{D}.
\tag{4}
\]

实现直接使用 (4)，不先除一个稀有 q。当前端口只支持固定概率支持；精确零事件必须 `child=None`，不评估缺失的 posterior，也不返回跨该缺失事件的概率导数。

joint logits 的总导数为
\(\bar s_i=\mu_i(\bar\mu_i-E_\mu\bar\mu)\)。为避免主质量舍入成一后丢失小梯度，代码计算

\[
\bar s_i=\mu_i\sum_j\mu_j(\bar\mu_i-\bar\mu_j),
\tag{5}
\]

并在相减时保持 event 与 posterior 两条 credit 分离，先消去共同偏置。posterior 中心化同样使用成对 payoff 指数差。小指数差用 `expm1`，而不是先求两个相近指数再减。

终端输出 logits 的导数为

\[
\partial_{l_{ea}}v_e=
\frac{\pi_e(a)}{4Z_e}\sum_b\pi_e(b)\sum_y\beta_e(y)
\left(e^{-4R_{eyb}}-e^{-4R_{eya}}\right).
\]

完整 payoff credit 为
\(\partial_{R_{eya}}V=(a_e/q_e)\mu_{ye}\pi_e(a)e^{-4R_{eya}}/Z_e\)。
这条写法也避免先把极小 q 与 posterior 分开相乘。输出、payoff、后继费、当前费和固定 preference 输入的 VJP 全部返回；上游 cotangent 可以有正有负。没有将这些局部 cotangent 误称为某个特定 pooled root CE 的权重。

## 3. 精确概率与可表示范围

直接概率输入用 `Fraction` 表示完整归一化律；传普通 float 时按其实际二进制值解释，所有原子之和必须**精确等于一**。例如 `(1.0, 1e-250)` 不是合法精确二元律，会拒绝，不假装其中的 1 表示 `1-1e-250`。

softmax 入口把正、有限的 represented exponential words 转为 Fraction 后精确归一化。两个边际分别由完整 joint table 求和，直接把 Fraction p 交给未改的 weighted driver；不会先求浮点 `1-p`。声明域中每个正联合质量至少为 \(2^{-900}\)，输出 logits 在 [-4,4]，joint logits 在 [-600,600] 且零指数/超出质量下限均拒绝，偏好输入在 [-2,2]。这个有限范围仍包含相差 550 的 logits 和浮点主边际恰好等于一的严格双边支持。

式 (1) 以支持上的最大 reward 平移，用非负 `expm1` moment 和 `log1p` 求值。因此恒定支持奖励 0 或 1 精确还原，不为通过父值域而夹断 child 值。真实 child 值落在 [-.1,1]，完整包含于原 driver 的 [-.35,1] 声明盒；原 \(2AR<1\) 条件保持。

导数针对声明的实数模型，系数使用实际 F64 常量。Fraction 归一化保留了原有概率支持，不使浮点 exp 或一般实数 softmax 变为精确实数计算。代码拒绝显式非零乘法/除法变成零或非有限的情形；它没有证明所有加减舍入和 libm 运算的完整 IEEE 误差。稀有梯度用独立 400 位参考核对，不声称普通 F64 前向差分能分辨它们。

## 4. 身份、费用与可执行资格

目标 ID 顺序、事件标签、矩阵布局、原子范围和全部缺失分支合同在评估任何 child 前检查。`Cotangents` 绑定生成它的精确 `Evaluation` 对象，另一棵同 profile、甚至共享同一个 law 的计算也不能混用 credit。Python 对象身份不是对任意进程内恶意篡改的安全保证。

固定资格只使用源码中声明的有限表：50 个完整参数或规范化质量方向，每个两步长，共 100 项；四种稀有例、400 位参考的 32 项 joint-logit 差分；32 项拒绝，其中 25 项在 child 计算前；遗漏 Bayes/概率链两项负对照；主质量减均值丢梯度负对照；一致事件换名、joint correlation、两个精确端点及恒定支持奖励。所有 source/fixture/结果和失败前缀保留。完整发布前不运行本资格。

## 5. 与并行已有代码的区分

原 [weighted 隐式核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py) 逐字节随附，SHA `12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd`，没有复制后修改核函数。

随后并行发布的 [真实 HCSN 适配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4ead9cb53ba7e1d31cb8491ae48a94ca1db3579b/experiments/multimodal_output_portfolio/weighted_hcsn_integration_20261225/INTEGRATION_ZH.md) 已有完整 400 状态、原联合终端和物理反向链。其 `physical_chain.py` 的 synthetic sigmoid 信号概率与初始输入目标律没有 Bayes 联合更新，所以本片补的是另一个接缝，不重复执行它的 48 项资格或认领其结果。

本片不是新的 terminal image solver，不替代已发布的 conditional token/image 终端，也不宣称联合律已经从现实数据学到。它提供可独立接入原物理适配器的有限 joint-law/Bayes credit 合同。真正全 QVI 动态 actor、实际目标与反馈联合律估计、跨步骤 belief/偏好状态以及全局训练目标还需要明确接线和各自资格。
