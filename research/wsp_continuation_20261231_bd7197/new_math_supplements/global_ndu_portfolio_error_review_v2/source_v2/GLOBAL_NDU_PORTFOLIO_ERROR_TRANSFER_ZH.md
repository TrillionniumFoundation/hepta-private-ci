# 固定 law 组合规划：矩误差、数值误差与参数编译误差的联合界

## 范围

沿用 GLOBAL_NDU_FIXED_LAW_PORTFOLIO_ZH.md 的同一初始信息、固定联合收益向量 X、真实线性组合 G_w=wᵀX、beta>=0 与 Delta>0。这里所有上界都是需要另行验证的确定性前提，不把有限样本估计自动当成真实 law。

设非空紧凸集合 W 满足 ||w||₂<=R。真实均值和协方差为 mu、Sigma，估计为 mu_hat、Sigma_hat；两协方差均 PSD，并有

$$
\|\widehat\mu-\mu\|_2\le e_\mu,\qquad
\|\widehat\Sigma-\Sigma\|_{\mathrm{op}}\le e_\Sigma .
$$

路径无关费用 c(w) 与估计费用 c_hat(w) 若存在，要求在 W 上一致误差不超过 e_c；费用不进入协方差。使用同一 beta、Delta。需要真实最优点取得时，另要求真实费用在 W 上有限且下半连续（有限连续足够）；紧域和凸费用本身不能替代此条件。下面的上确界差结论不依赖最优点取得。

## 1. 统一目标误差

记 rho(v)=beta Delta(sqrt(1+v/Delta)-1)。在 v>=0 上，

$$
0\le \rho'(v)=\frac{\beta}{2\sqrt{1+v/\Delta}}\le\frac{\beta}{2}.
$$

由均值 Cauchy–Schwarz 与协方差算子范数界，逐 w 有

$$
|\widehat F(w)-F(w)|
\le\|w\|_2 e_\mu+\frac{\beta}{2}\|w\|_2^2 e_\Sigma+e_c.
$$

所以统一误差可取

$$
e=R e_\mu+\frac{\beta R^2}{2}e_\Sigma+e_c.
$$

PSD 前提使真实和估计方差以及它们之间线段都在导数有效域。若先对估计矩阵做 PSD 投影，所需 e_Sigma 必须覆盖投影后的矩阵对真实 Sigma 的总误差，不能沿用未证明适用的投影前界。此界无需对矩阵平方根扰动除以最小特征值，因此允许奇异协方差。

## 2. 从求解差到真实全局差

设实际数学求解器返回 w_hat∈W，且真实算术下

$$
\sup_{w\in W}\widehat F(w)-\widehat F(\widehat w)\le\eta .
$$

则对真实最优值（取上确界），

$$
\sup_{w\in W}F(w)-F(\widehat w)\le\eta+2e.
$$

证明对任意 w∈W 依次插入 F(w)<=F_hat(w)+e、
F_hat(w)<=F_hat(w_hat)+eta、
F_hat(w_hat)<=F(w_hat)+e，再对 w 取上确界。若无费用或真实费用满足上述闭性条件，紧 W 上最大值取得，可写成 F(w_star)。若数值求解器仅对近似目标证明差 eta_num，而其目标统一绝对误差为 e_num，必须先取 eta=eta_num+2e_num 或提供更紧的经过核对的上下界。

这个结论覆盖整个已声明 W，但不覆盖未注册的非线性策略、额外状态、停止或新 law；也不把本来不满足 W 的数值解当成可行。

## 3. F32 参数实现的额外差

设一个可行组合 w_hat 编译为真正被执行的 w_tilde，必须独立证明 w_tilde∈W，且

$$
\|\widetilde w-\widehat w\|_2\le e_w,\qquad
\|\widehat w\|_2\le R.
$$

无费用时，由二次型差与同一 rho 导数界，

$$
|F(\widetilde w)-F(\widehat w)|
\le\|\mu\|_2 e_w+
\frac{\beta}{2}\|\Sigma\|_{\mathrm{op}}(2Re_w+e_w^2)
=:e_{\mathrm{compile}}.
$$

因此真实最优差不超过 eta+2e+e_compile。若费用在两点及其连接路径适用的域内 L_c-Lipschitz，再加 L_c e_w。

这里的 w_tilde 指真实执行组合的实数含义，不是任意权重数组的 Frobenius 差。神经参数 theta 到 w 的映射、原 F32 嵌套运算、mask、预算、溢出和消费者必须先核验。量化可破坏 simplex 总和、仓位或杠杆约束；只有距离小并不能替代可行性。若只能得到参数差 ||theta_tilde-theta_hat||，还需证明对应映射的有效 Lipschitz 界后才能代入。

## 4. 候选与原策略的严格接受

对两个可行候选分别有 E_new、E_old 的目标绝对误差时，

$$
\widehat F_{\mathrm{new}}-E_{\mathrm{new}}>
\widehat F_{\mathrm{old}}+E_{\mathrm{old}}
$$

才给出该同 law 下严格真实改善。E 必须覆盖矩估计、数值、费用与编译中实际存在的误差；不得重复计算同一误差，也不得漏掉环境模型误差。区间相交时返回未确定，不把零点估计差当成已证收益。

若真实 NDU 为 U=g^{-1}(F)，g严格递增则保持上述排序。进一步 g'(u)>=m_g>0 才能把绝对 F 误差换为 U 误差 e_F/m_g。例 g(u)=1.02u+0.005 log cosh(u) 可取 m_g=1.015；不因此断言 g^{-1}保持凹性。

## 5. 强凹性给出的组合稳定性

本节假设真实最优点 w_star 在 W 中取得：无费用时由连续性与紧性保证；有费用时，费用在 W 上有限、下半连续且凸足够。仅紧凸 W 与凸费用不能保证取得。

若 beta>0、Sigma正定，且 W 中每点范数<=R，令

$$
s_{\max}=\sqrt{1+\|\Sigma\|_{\mathrm{op}}R^2/\Delta},\qquad
m_F=\frac{\beta\lambda_{\min}(\Sigma)}{s_{\max}^3}>0.
$$

前稿 Hessian 界给出 -nabla²F>=m_F I。在凸 W 上，最优点的一阶条件和强凹性得到

$$
F(w^\star)-F(w)\ge\frac{m_F}{2}\|w-w^\star\|_2^2.
$$

因此一个真实差上界 B 还给出 ||w-w_star||₂<=sqrt(2B/m_F)。加上凸的路径无关费用不会降低这个强凹常数；不可微凸费用可用强凹函数的次梯度/变分不等式表述同一结论。若 Sigma 奇异，只能在已证明正定的可行差子空间使用对应常数，不能凭空给全空间唯一性或稳定性。

## 用途与当前证据

这把“全局 NDU 组合解”到“真实执行收益”的缺口分成可分别审查的矩误差、求解误差、参数映射误差、可行性和费用。它提供验收公式，不提供这些前提的实际数值。

本稿纯推导；新样本、协方差估计、分解、求解、模型、head、梯度、native 和权重修改均为0。Pocket4 当前没有已绑定的联合金融收益 law 或线性执行组合桥接；不能据本稿宣布其真实 NDU 达到全局最优。

## v2 修订记录

独立审查指出v1在费用存在时使用真实最优点而未显式保证取得。v2保留全部误差界，将全局差改写为上确界，并对距离界另加取得条件；没有数值实验。原v1保留，不回填其审查状态。
