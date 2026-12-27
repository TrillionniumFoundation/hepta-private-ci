# Soft 数值 profile 迁移：离散路径、像素与 root CE 误差

## 1. 结论、对象与边界

本文件给出固定控制架构、固定同路径费用下的迁移误差链：logits 扰动 → 离散条件律 TV → 完整离散路径 TV；另外控制相同路径的像素误差，再合成 root entropic CE 误差。参考实现为 `numeric_transfer_bound.py`，独立资格为 `qualify_numeric_transfer.py` 与 `QUALIFICATION.json`。本轮只使用合成与有理数概率模型，未读取 train、旧评价集或 MNIST，未运行 F32 或 HIA 后端。

TV 定义为 $\operatorname{TV}(P,Q)=\frac12\sum_\omega|P(\omega)-Q(\omega)|$。这里的 $\omega$ 是相同枚举字母表上的完整离散 trace，包括 token、root/child 动作和停止。**不能把下面的 TV 直接解释为含连续像素的整个输出分布 TV**：两个不同但任意接近的确定图像，其 Dirac 测度 TV 仍为1。正确做法是先耦合离散 trace，再用相同 trace 上的像素连续性控制 payoff。

以下定理针对精确实数概率公式；代码返回 F64 点估计，未经向外舍入，不是每次执行的区间证书。一个有证明的解析公式和一次数值误差核验，不能自动建立 HIA 算子、采样或费用 ABI 已完成的结论。

## 2. Softmax 的 sharp oscillation 模量

给定有限实数 logits $x,y\in\mathbb R^k$，$p=\operatorname{softmax}(x)$、$q=\operatorname{softmax}(y)$。令 $\Delta_i=y_i-x_i$、$s=\max_i\Delta_i-\min_i\Delta_i$，则

$$\boxed{\operatorname{TV}(p,q)\le\tanh(s/4).}$$

**证明。** 在 $p$ 下令随机变量 $W_i=e^{\Delta_i}\in[a,b]$，均值为 $m$。有 $q_i=p_iW_i/m$，故 $\operatorname{TV}(p,q)=\mathbb E_p[(W-m)_+]/m$。凸函数 $(w-m)_+$ 在区间 $[a,b]$ 上不高于端点连线，因而

$$
\operatorname{TV}(p,q)\le
\frac{(b-m)(m-a)}{m(b-a)}
=\frac{a+b-m-ab/m}{b-a}.
$$

右式对 $m\in[a,b]$ 在 $m=\sqrt{ab}$ 达到最大，值为 $(\sqrt b-\sqrt a)/(\sqrt b+\sqrt a)=\tanh(s/4)$。$a=b$ 时两分布相同。

**Sharpness。** 取 $x=(s/4,-s/4)$、$y=(-s/4,s/4)$，此时 $\operatorname{osc}(y-x)=s$ 且 TV 恰为 $\tanh(s/4)$。因此常数4不能一般性提高。共同平移 logits 没有效果，oscillation 比直接用 logit 范数更准确。若仅知道每个分量的 $|y_i-x_i|\le\epsilon$，则 $s\le2\epsilon$，得到 $\operatorname{TV}\le\tanh(\epsilon/2)$；不能误用 $\tanh(\epsilon/4)$。

### Bernoulli 与温度

Bernoulli 概率 $\sigma(\ell)$ 等于二元 softmax 的第二项，其 logits 为 $(0,\ell)$。若 $|\ell'-\ell|\le\epsilon$，则

$$\boxed{|\sigma(\ell')-\sigma(\ell)|\le\tanh(\epsilon/4).}$$

令 $\ell=-\epsilon/2,\ell'=\epsilon/2$ 达到等号。对于温度 $\tau$，这里的误差应是除以 $\tau$ **之后**的 logit 误差。两原 head score 的误差均不超过 $e$、margin 相同，三元 root logits 为 $(0,(s_T-b)/\tau,(s_I-b)/\tau)$，因此 root 条件律的通用界为 $\tanh(e/(2\tau))$；child scalar score 对应 $\tanh(e/(4\tau))$。若 margin 或温度本身改变，必须计入有效 logit 扰动，不能只比较 score。

这些界不适用于 hard 阈值或 argmax。任意小的 $\epsilon>0$，hard scalar logits 从 $-\epsilon/2$ 变为 $+\epsilon/2$ 都可能把 STOP 确定分布变为继续确定分布，其 TV 为1。hard 策略需要独立的 margin 证据。

### 实际浮点 PMF 的额外算术误差

上述模量只比较两个理想 softmax。若实际归一化采样 PMF 为 $\hat p,\hat q$，并有 $r_p\ge\operatorname{TV}(\hat p,\operatorname{softmax}(x))$、$r_q\ge\operatorname{TV}(\hat q,\operatorname{softmax}(y))$，则

$$\operatorname{TV}(\hat p,\hat q)\le\min\{1,r_p+r_q+\tanh(s/4)\}.$$

softmax、exp、归约、下溢和最终归一化的误差不能由 logits 扰动自动吸收。`softmax_logit_pair` 在残差未知时返回 `sampled_pmf_tv_bound=None`；显式给零表示采用理想算术假设。相同 logits 但实际 PMF 为 $(.5,.5)$ 与 $(.51,.49)$，理想模量为零而实际 TV 为 .01，是遗漏残差的反例。

## 3. 完整条件路径律的耦合

设两个序贯模型有同一离散 trace 字母表，最多 $K$ 个随机决策。对所有输入和每个可比较的相同历史前缀，在第 $t$ 步条件律 TV 都不超过 $\delta_t$。已停止轨迹补吸收步骤，后者误差为零。则

$$\boxed{\operatorname{TV}(P_{\rm path},Q_{\rm path})\le1-\prod_{t=1}^K(1-\delta_t).}$$

**证明。** 当历史仍相同时，对当前两个有限条件律作最大耦合，使本步继续相同的条件概率至少为 $1-\delta_t$。归纳得到全部历史相同的概率至少为其乘积。TV 不大于任何耦合的不一致概率，故得结果。无需假设各步骤独立。此证明说明存在这样一个耦合，不说明重置相同 PRNG seed 的实际 rollout 就实现了最大耦合。

**Sharpness。** 一个模型每步必出0，另一个每步以 $1-\delta_t$ 出0、$\delta_t$ 出1；完整 trace 分布的 TV 就是 $1-\prod_t(1-\delta_t)$。

### Hepta 两步 refiner 树

本实例最长四次随机抽取：初始 token、root 动作，以及 T 分支的后继 token/after-T 动作，或 I 分支的 after-I 动作/后继 token。设对应最坏条件误差为 $\delta_0,\delta_R,\delta_T,\delta_{AT},\delta_{AI},\delta_{IT}$。保留分支结构可得

$$
\delta_{\rm path}\le1-(1-\delta_0)(1-\delta_R)
\min\{(1-\delta_T)(1-\delta_{AT}),(1-\delta_{AI})(1-\delta_{IT}),1\}.
$$

STOP 不产生额外随机抽取。这比把不可能共同出现的两种分支最坏条件误差拼在同一路径上更准确，但仍是最坏条件上界，未利用各 root 动作概率。

### 全可达覆盖是前提

每个 $\delta_t$ 必须覆盖相关输入域内**全部可达的相同离散前缀**所对应的两组连续状态；两 profile 的连续 state 不必相同，它们各自由同一离散历史重新计算。不能用平均 conditional TV、抽样 rollout 的最大值或只访问的最常见分支代替该上界。若浮点下溢改变支持，还应明确对零概率/反事实前缀的转移定义和实际可达范围。

独立有理数反例：root 两分支各占 .5，前缀0下两个模型完全相同，前缀1下后继结果完全不同。只观察前缀0会记录零误差，完整路径 TV 实际为 .5。

## 4. 同路径像素与加权质量误差

固定 target $z\in[0,1]^d$，两个同路径图像 $a,b\in[0,1]^d$，$\|a-b\|_\infty\le\epsilon\le1$。固定正权重 $w_j$，质量为 $q=1-\sum_j w_j(a_j-z_j)^2/\sum_jw_j$，也可乘相同 trace 的 token 正确性指标。则

$$\boxed{|q(a)-q(b)|\le2\epsilon-\epsilon^2.}$$

**证明。** 对一个像素，不妨 $b=a+d$，$0\le d\le\epsilon$。在 $a,b,z\in[0,1]$ 条件下，平方误差之差绝对值最多为 $d(2-d)$，由 $z=0,a=1-d,b=1$ 达到。$d(2-d)$ 在 $[0,1]$ 递增，故不超过 $\epsilon(2-\epsilon)$。正归一化权重的平均保留该界，正确性指标为0时差值为零。所有 target 像素为0、图像分别全1与全$(1-\epsilon)$ 时达到等号。

本项目 $w_j=1+3z_j$ 满足前提。比较的是**相同最终 token 和同一 target**；token 不同的事件已经由路径耦合失败处理。若像素越界、target/权重不同或评分算术误差另有来源，应另行计入，不能继续无条件套用此公式。相同离散路径的费用固定时，净效用误差等于质量误差；若费用改变，则至少还须加入 $\lambda\sup_\omega|C_A(\omega)-C_B(\omega)|$。

## 5. 接到已有 entropic TV 模量，并收紧联合误差

令 $\operatorname{CE}(P,R)=-\eta^{-1}\log\sum_\omega P(\omega)e^{-\eta R(\omega)}$，$\eta>0$。两个奖励都在共同区间 $[L,U]$，宽度 $D=U-L$。同一奖励、路径 TV 不超过 $\delta$ 时，已有 sharp 模量为

$$\omega_\eta(D,\delta)=\eta^{-1}\log[1+\delta(e^{\eta D}-1)].$$

独立证明：指数奖励位于 $[a,b]=[e^{-\eta U},e^{-\eta L}]$，两指数矩相差至多 $\delta(b-a)$，较小矩至少为 $a$，因此比值至多 $1+\delta(b/a-1)$。取 log 即得；一个分布全在 $U$，另一个把 $\delta$ 质量移到 $L$ 达到等号。现有实现见固定源码 [joint_entropic_sensitivity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cef464c359e62e6c2ca8cd261a208b352bc2a317/codex-rs/hepta-bellman-operator/src/joint_entropic_sensitivity.rs)。

若还知道同路径 $\|R-S\|_\infty\le\varepsilon\le D$，cash invariance 和单调性先给出 $|\operatorname{CE}(P,R)-\operatorname{CE}(Q,S)|\le\varepsilon+\omega_\eta(D,\delta)$。本轮可进一步得到一般奖励层的联合 sharp 模量：

$$\boxed{\Phi_\eta(D,\delta,\varepsilon)=\eta^{-1}\log[(1-\delta)e^{\eta\varepsilon}+\delta e^{\eta D}].}$$

**证明。** 先令实际 TV 为 $d$，共同测度 $\mu=P\wedge Q$ 质量为 $1-d$，写 $P=\mu+\alpha,Q=\mu+\beta$，余量各为 $d$。令 $A=\int e^{-\eta R}\,d\mu$、$B=\int e^{-\eta R}\,d\alpha$、$k=e^{\eta\varepsilon}$。则 $A\ge(1-d)a$、$B\ge da$，而 $\int e^{-\eta S}\,dQ\le kA+db$。所以两个矩比值的一个方向满足

$$
\frac{\int e^{-\eta S}dQ}{\int e^{-\eta R}dP}
\le\frac{kA+db}{A+da}\le(1-d)k+d\,b/a.
$$

最后一步因为该分式对 $A$ 的导数符号为 $ka-b\le0$，取允许的最小 $A$。交换两模型得到绝对差界；右式对 $d$、$\varepsilon$ 单调，故可代入各自上界。若原奖励误差上界超过 $D$，可先利用共同范围将其截到 $D$。

**Sharpness。** 在两点 $a_*,b_*$ 上令 $P=(1,0),Q=(1-\delta,\delta)$；令 $R(a_*)=U,S(a_*)=U-\varepsilon$，$R(b_*)=S(b_*)=L$，则 CE 差恰为 $\Phi$。这里的 sharp 指所有有界奖励函数这一抽象类别；平方图像质量、相同费用和特定 decoder 可能无法同时达到这些端点，不能把整条误差链称为项目模型的联合最紧界。

当 $\varepsilon=0$，$\Phi$ 恢复旧 TV 模量；当 $\delta=0$，等于 $\varepsilon$；当 $\delta=1$ 或 $\varepsilon=D$，等于 $D$；当 $\eta\to0$，趋于 $(1-\delta)\varepsilon+\delta D$。并且 $\Phi\le\min\{D,\varepsilon+\omega_\eta(D,\delta)\}$。

### 区分两个既有登记范围

本模块默认保留 **R1 旧27候选研究**的保守范围 $[L,U]=[-.09,1]$、$D=1.09$、$\eta=2$。后续 **R2/R3 的冻结聚合协议此前已经**使用 $C_{\min}=5992,C_{\max}=14220$ 和 $\lambda=5\times10^{-6}$ 导出的 $[-.0711,.97004]$、$D=1.04114$ 来计算 moment range；这个更紧范围不是本轮数值迁移研究引入的改变。本模块不修改这两个既有范围、R2/R3联合21项比较族、显著性水平或任何评价门槛。迁移诊断可明确并列两个范围下的界，不能静默互换，也不能把 dense-controller 费用范围直接套给不同费用的 static fallback。

纯合成演示：输入四个条件 TV 上界 `(1e-5,2e-5,3e-5,4e-5)` 与像素误差 `1e-5`，得到路径界 `9.999650005e-5`、质量界 `1.99999e-5`、联合 CE 界 `0.0004121299843`，简单相加界为 `0.0004121476620`。这些数字是函数输入演示，不是实际 F32/HIA 测量。

## 6. 输入域、部署与数值资格

若目标是一个固定有限输入集，应对每行完整枚举全部合法前缀和终端像素，并记录最坏误差。两个模型共享相同输入权重时，也可把输入行 ID 纳入 path 空间；其联合 TV 是逐行 TV 的加权平均，奖励误差仍须覆盖每行每条路径。若要声称对整个输入域都成立，例如像素/visibility 的规定范围，则须有该域上的统一算子误差或区间证书；有限 train 行不能证明未见输入或不同设备也满足相同上界。

真实候选冻结后，可以在原 train 可达状态上做 F64/F32 影子诊断，但必须明确各算子的 dtype、常数、归约、softmax 最终归一化及采样 PMF 合同。仅将权重 cast 为 float32 并不能证明整个前向都用 float32；默认 float64 常数或拼接可能重新提升精度。影子诊断也不能改名为 HIA 实测。HIA 还需要独立的执行 backend、算子与采样语义资格、成本合同以及实际运行回执。

`QUALIFICATION.json` 的七组核验全部通过：400 个随机 softmax 对与 sharp 端点、Bernoulli 端点、160 个有理数完整条件树、100 个缩小 Hepta 16 叶树、500 个64像素质量样本、360 个160位精度的独立 CE 等号样本及500个随机 law/reward 对，另检查非法输入与登记范围。CE 等号样本直接计算两个分布的指数矩及 CE，不调用模量函数构造预期值；有理数路径用独立 trace 枚举，非递归复用被审 bound。最大 CE 模量相对误差 `3.26e-16`，softmax 等号样本最大绝对误差 `1.39e-17`，总耗时约1.42秒。

未建立的事实保留为未建立：这些测试没有给出任意输入的浮点误差包络，没有评价新模型泛化，没有证明采样器的有限位随机数实现与理想 PMF 完全相同，没有 HIA backend 迁移结果，也没有将一般 NDU 或自然四模态生成问题闭合。
