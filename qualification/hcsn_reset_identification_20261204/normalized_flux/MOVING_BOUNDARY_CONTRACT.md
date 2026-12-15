# 从固定 margin 壁到可训练动态边界：源码审查与条件命题

日期：2026-12-04（America/New_York）。本报告读取了恢复的原源码并作独立推导，没有训练、数值实验或新 GPU 任务。它区分静态最优违约边界、网络控制的移动阈值、随机边界，以及单纯改变坐标尺度。

## 1. 源码实际实现的边界

固定来源为 TrillionniumFoundation/hepta-private-ci 的 d25883906fbcf511d894ef7bcee8aac2ccb0e236，研究目录 qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/：

| 文件 | bytes | SHA256 |
|---|---:|---|
| contract-edit/contract_edit.py | 6021 | d78b0eb9a20e67d45e4e85728e8e003f3e7bc7b165d0527e68990243101cfc6b |
| theory/he_xiong_reference.py | 8738 | 0a82fa1bd8bd8802a5c351a9b8a2e3223b3a7ca9d50acd8f12cbd1ce9141b78d |

RolloverCell 在构造时依据固定经济参数计算 boundary；没有随时间演化的 B(t) 状态。passage 使用固定 drift=rate−dividend−volatility²/2 与固定 variance。equity_gradient 的合同明确是固定参数下对 log(V/B) 的导数。expected_spikes 也是固定系数、固定 relative reset 与 refractory 的 renewal 表达式。

contract_edit 中的 endogenous wall 指静态参数改变后重新计算的边界。smooth_contract 解 coupon/principal 的线性约束，并检查 boundary≈1；run 中的另一条路径改变 recovery 后重算 boundary。该文件实现局部静态输出控制，没有动态边界传播方程。第二输出实际为 normalized financing-loss expression (amortized+terminal−bond)/face，不能仅凭命名当作一个独立标准 put payoff。

原论文 He–Xiong, *Rollover Risk and Credit Risk*, *Journal of Finance* 67(2):391–430，April 2012，[DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)，在固定 GBM 系数及 stationary debt structure 下得到常数 default boundary。作者[正式论文 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 的 Section I 与 II 是当前解析价公式的适用背景。下面的动态神经元是另行定义的扩展；原金融价格不能自动解释为这个扩展下的准确时变价值。

## 2. 移动 log-boundary 必须进入 drift

设物理状态 V>0，边界 B(t)>0，定义
\[
\ell(t)=\log B(t),\qquad x(t)=\log V(t)-\ell(t).
\]

若 active 段满足
\[
\frac{dV_t}{V_t}=\mu_V(t)\,dt+\sigma_V(t)\,dW_t
\]
且 \(\ell\) 绝对连续，则 Itô 公式给出
\[
dx_t=\left(\mu_V-\frac12\sigma_V^2-\dot\ell\right)dt+\sigma_VdW_t.
\]
额外的 \(-\dot\ell\) 是坐标变换与真实移动阈值之间的必要项。对一般 physical log-state \(Y=\log V\)，若 \(dY=b_Ydt+\sqrt{2D}dW\)，相对状态的 drift 就是 \(b_Y-\dot\ell\)。

因此改变 B(t) 后继续使用原固定漂移的 passage(margin,horizon)，一般计算的是另一个过程。边界是否连续不消除这个差别。

若 B 在某时刻上跳，\(\Delta\ell>0\)，原 relative mass 中 \(0<x\le\Delta\ell\) 的部分立即被阈值扫过；在规则确认为即刻 firing 时，事件原子包含
\[
\int_0^{\Delta\ell}p(t-,x)\,dx.
\]
不能在每个 token 上任意跳改 B，再声称 population flux 仍处处连续。下述具体合同采用 AC filter，避免把这种 jump sweep 隐去。

## 3. 随机边界的 Itô 与 covariance 项

令
\[
dV/V=\mu_Vdt+\sigma_VdW_V,\qquad
dB/B=\mu_Bdt+\sigma_BdW_B,\qquad
d\langle W_V,W_B\rangle_t=\rho\,dt.
\]
则
\[
dx=\left[\mu_V-\mu_B-\frac12\sigma_V^2+
\frac12\sigma_B^2\right]dt+\sigma_VdW_V-\sigma_BdW_B,
\]
有效 relative variance 为
\[
\sigma_x^2=\sigma_V^2+\sigma_B^2-2\rho\sigma_V\sigma_B.
\]

交叉项没有显式出现在 log-difference drift 中，因为 x 是两个 log 的差；但它必须出现在 effective variance。若先对 ratio R=V/B 求导，则
\[
dR/R=(\mu_V-\mu_B+\sigma_B^2-\rho\sigma_V\sigma_B)dt
+\sigma_VdW_V-\sigma_BdW_B.
\]
再取 log，才得到前一式。直接把 \(\mu_V-\mu_B\) 当 ratio drift 并减去 \(\sigma_x^2/2\) 会漏项。

更一般地，若 \(d\ell=a\,dt+\eta\cdot dW\)，\(dV/V=\mu\,dt+\sigma\cdot dW\)，则
\[
dx=(\mu-\|\sigma\|^2/2-a)dt+(\sigma-\eta)\cdot dW.
\]
若还须跟踪 \(\ell\)，联合 generator 包含
\[
(\sigma-\eta)\cdot\eta\,\partial_{x\ell}
\]
这一 mixed derivative，以及各自的二阶项。系数依赖 \(\ell\) 或共同噪声时，一维 marginal x law 通常不闭合；共同随机边界还可能要求 conditional-law/SPDE 模型。

**反例：连续随机边界可以完全抵消相对噪声。** 取 \(B_t=e^{-M/2}V_t\)，则 \(x_t=M/2\) 恒定，relative variance 为零，也不会首达 0。V 与 B 各自均可有连续 Brownian 波动。故“边界连续且有噪声”不保证 nondegenerate relative diffusion 或平滑 threshold response。此前固定正 D 的 Girsanov 论证不能直接覆盖改变 diffusion coefficient 的 boundary 参数。

## 4. 逐时 smooth-pasting 不等于时变价格解

考虑风险中性 continuation 价格 PDE
\[
E_t+\frac12\sigma^2V^2E_{VV}+(r-\delta)VE_V-rE+c(t,V)=0.
\]
令 \(E(t,V)=B(t)e(t,x)\)、\(x=\log(V/B(t))\)，并记
\(\nu=r-\delta-\sigma^2/2\)。在 AC B 下，
\[
e_t+\frac12\sigma^2e_{xx}
+(\nu-\dot\ell)e_x-(r-\dot\ell)e
+\frac{c(t,B(t)e^x)}{B(t)}=0.
\]

除 relative drift 的 \(-\dot\ell\) 外，采用按 B 归一化的价格还产生 \(+\dot\ell e\) 的零阶项。若使用未归一化的 \(E(t,B(t)e^x)\)，则没有这个 amplitude 项，但仍有 drift 和 time derivative。

**精确残差反例。** 设旧 stationary 模板 \(\phi(x)\) 满足
\[
\frac12\sigma^2\phi''+\nu\phi'-r\phi+c_0(x)=0,\qquad
\phi(0)=\phi'(0)=0,
\]
且 \(\phi\not\equiv0\)。即使人为保持新归一化 source 为同一 \(c_0\)，取 \(B(t)=B_0e^{vt}\)、\(e(t,x)=\phi(x)\)，新 PDE 残差仍为
\[
v[\phi(x)-\phi'(x)].
\]
若 v≠0，它不可能在所有 x 恒为零：否则 \(\phi'=\phi\) 加 \(\phi(0)=0\) 会迫使 \(\phi\equiv0\)。这个模板逐时 value-matching 与 smooth-pasting 均成立，PDE 却不成立。

因此当前解析价格可继续作为明确标记的 price-derived feature/force library。若宣称它是网络移动边界下的真实 financial continuation value，则需要同时解决相应时变价格方程及 optimal-stopping/debt 约束；仅在每个时刻代入新 B 不充分。

## 5. 哪些边界变化是 gauge，哪些有真实效应

### 5.1 源码中的精确货币尺度对称性

固定利率、dividend、volatility、maturity、tax、recovery、premium，将 annual_coupon 与 aggregate_face 同时乘 \(s>0\)。源码中 amortized、terminal、overhead、fixed_cash 均乘 s；boundary 的分子乘 s、分母不变，故 boundary 也乘 s。recovery_value、bond、equity 在固定 margin x 下随之乘 s。

因此同时变换
\[
(C,P,B,V)\mapsto(sC,sP,sB,sV)
\]
会保持 margin、passage、equity/B 及 normalized financing loss 全部不变。对固定 relative 输入与 normalized 输出，仅学习这一货币尺度是精确 gauge；它不能创造新的神经表征。

这不意味着固定物理 V 下改变 B 无效。此时 margin 确会改变。若 \(B=B(\theta)\)，\(\phi(x,\theta)=E(B(\theta)e^x;\theta)/B(\theta)\)，固定物理 V 时正确的参数导数是
\[
\partial_\theta\phi(\log V-\log B(\theta),\theta)
=\left.\partial_\theta\phi\right|_x
-\phi_x\,\partial_\theta\log B.
\]
源码的 equity_gradient 只提供其中对 x 的部分，不能替代完整参数链。

### 5.2 相对模型中的 static-B 可辨识性

若 force、reset、reflecting wall、initial law 和 readout 全部仅以 x 定义，且 B 为静态常数，则 relative forward 不含 B。此时 B 完全不影响同一 relative initial law 下的输出。

如果初始 physical V 固定，静态 B 通过初始 margin 影响 transient；但固定 relative reset 后，长期 stationary relative law 仍可能不依赖这个绝对尺度。若要让 boundary level 持续影响 dynamics，必须给出固定的物理 anchor、绝对输入、非同缩放 contract 参数或可观测的 boundary channel。

允许一个任意可训练 input bias 后，static threshold shift 还可能与该 bias 重参数化等价。具有物理解释的 B 与额外表达力是两个问题；可辨识性须由 anchor 或约束明确固定。

## 6. 一个可训练、真正传递 boundary 的具体动态合同

以下给出完整有限网络合同。它是神经元控制阈值模型，内生性来自网络反馈；不把 controller 的 B 冒充金融 optimal-stopping free boundary。

对每个单元 i，固定 \(D_i,M_i,h_i>0\)、内部 relative reset law \(\kappa_i\)、有界 Lipschitz price force \(H_i^{\rm price}(x)\)。固定物理 rest anchor \(y_i^0\)、filter reference \(\ell_i^0\)、leak \(a_i>0\) 和 filter decay \(\gamma_i>0\)。当前 force 可取 \(a_i=1\)，剩余 price 部分为原 A/L 的组合。三个 m 通道仍是固定 \([0,1]\) state functions 的期望。

令边界状态遵循
\[
\dot\ell_i=-\gamma_i(\ell_i-\ell_i^0)+b_i^B(t)+(Km(t))_i,
\qquad B_i(t)=e^{\ell_i(t)}.
\]
层间传递 \(\ell_i=\log B_i\) 与有界 m；在固定基准单位下，传递 logB 与传递正 B 信息等价。下游实际使用这些 boundary signals：
\[
dY_i=\left[
j_i(t)+(Jm)_i+(U\ell)_i
-a_i(Y_i-y_i^0)-H_i^{\rm price}(Y_i-\ell_i)
\right]dt+\sqrt{2D_i}\,dW_i-dK_i^M.
\]

active 域为 \(\ell_i<Y_i<\ell_i+M_i\)。下界命中产生 spike 并进入 hard refractory；上界作法向反射。经过 h_i 后抽 \(R\sim\kappa_i\)，设置 \(Y_i=\ell_i(t)+R\)。filter 在 refractory 期间继续演化；age 自身不因 boundary 移动而清零。初始状态包括完整 active/age law 和 \(\ell(0)\)。

这个相对上反射壁是神经模型新增的合同；原金融 GBM 的 passage 不包含它。固定 \(x_i=Y_i-\ell_i\) 后，
\[
dx_i=[I_i^{\rm eff}(t)-H_i(x_i)]dt+
\sqrt{2D_i}\,dW_i-dK_i^M,
\quad H_i(x)=a_ix+H_i^{\rm price}(x),
\]
\[
I_i^{\rm eff}=j_i+(Jm)_i+(U\ell)_i
-a_i(\ell_i-y_i^0)-\dot\ell_i.
\]

于是第一个动态附录的 fixed-domain active-density/age 系统可直接使用；moving boundary 已正确进入 effective drift，reset 与 reflection 均有物理位置定义。U 显式实现层间 boundary-level 耦合，固定 rest anchor 使静态 boundary level 也能改变相对 drift。

若去掉固定 rest anchor 的作用（a=0）、去掉 U，且边界仅经 \(-\dot\ell\) 影响 drift，则恒定输入平衡下 \(\dot\ell=0\)，boundary filter 只提供 transient/adaptation 效应。它依然可以处理时间信号，但不能宣称此时 boundary level 改变了 stationary firing rate。

### 条件命题：此 AC moving-boundary 合同存在唯一有限时域 law

假设有限单元、有限矩阵 J、K、U，外驱 j、bB 在每个有限区间有界，固定完整初态。给定候选有界 m，从同一 \(\ell(0)\) 解线性 filter，则对两个候选，
\[
\delta\ell_j(t)=\int_0^t e^{-\gamma_j(t-s)}(K\delta m(s))_j\,ds.
\]
定义
\[
c_j(\Delta)=\frac{1-e^{-\gamma_j\Delta}}{\gamma_j},
\qquad C=U+\operatorname{diag}(\gamma_i-a_i).
\]
消去 \(\dot\ell\) 后，
\[
\delta I^{\rm eff}=(J-K)\delta m+C\delta\ell.
\]
故在长度 \(\Delta\) 的区间，
\[
\|\delta I_i^{\rm eff}\|_\infty\le g_i(\Delta)\|\delta m\|_\infty,
\]
\[
g_i(\Delta)=\|(J-K)_{i,:}\|_1+
\sum_j|C_{ij}|\,c_j(\Delta)\|K_{j,:}\|_1.
\]

固定相对 D/reset/reflecting domain 使 Girsanov 与 bounded-observable Pinsker 界适用，于是候选到实际 m 的映射 Lipschitz 常数至多
\[
q_\Delta=\max_i\sqrt{\frac{\Delta}{8D_i}}\,g_i(\Delta).
\]
有限参数下 \(q_\Delta\to0\)，所以取足够短的 \(\Delta\) 即为 contraction。以完整 active/age/filter 状态逐段拼接。filter 由 bounded m 驱动且 \(\gamma_i>0\)，在有限时间保持有限；正 h_i 排除个体 Zeno。由此得到任意有限时域唯一的自洽 expectation/path-law 解。

这是可以明确闭合的 moving-boundary 子问题。它没有证明 raw instantaneous flux 或 dN 奇异耦合的同样性质，也没有给任意 stochastic boundary 的结论。

## 7. 无需 pathwise 首达微分的训练合同

固定参数集合中的 D、h、relative reset、relative wall 和 price-force 模板。对确定性 effective-input perturbation v，固定基准过程的 Gaussian change-of-measure 给
\[
D m_I[v](t)
=\mathbb E_I\left[
f(Z_t)\int_0^t\frac{v(s)}{\sqrt{2D}}\,dW_s
\right].
\]
全时间 Brownian tilt 还保持独立 reset marks 的 law。其指数密度余项在 \(L^2\) 中为 \(O(\|v\|_2^2)\)，所以有界观测可在概率律层面微分，而不要求每条首达时刻可微。

filter 到 effective input 的映射对有限 J、K、U 与正 \(\gamma\) 局部 \(C^1\)。前述 contraction 及相应隐函数论证，给出固定有限时域内 closed-loop m、\(\ell\) 对这些参数的局部可微依赖。完整初始 relative law 应固定，或对参数在 total variation 范数中 \(C^1\)。若物理初态固定而 boundary 参数移动初始 Dirac，不能直接套此 TV 假设；可改用有平滑密度且支撑严格远离所有允许边界的物理初态，并纳入初态导数，或另证较弱正则性。

实际训练可以采用 fixed-domain density/age 离散与 filter ODE 的共同 BP/adjoint，不用对采样路径的首达事件直接求导。对形式 PDE adjoint，需要此前列出的密度和 boundary-trace 条件；对固定有限步、正性保持且系数光滑的离散算法，其 reverse derivative 则是明确定义的。

为展示 boundary credit 不能遗漏，记 active PDE adjoint 的 drift sensitivity
\[
s_i(t)=\int p_i(t,x)\partial_x\phi_i(t,x)\,dx,
\]
filter costate 为 q。消去 filter velocity 后，后向 filter 项为
\[
-\dot q=C^\top s-\operatorname{diag}(\gamma_i)q+
\text{显式 loss 对 }\ell\text{ 的导数}.
\]
m 对 active/age adjoint 的反馈项含
\[
(J-K)^\top s+K^\top q.
\]
因此三组权重的直接梯度项分别为
\[
\frac{\partial L}{\partial J_{i,jc}}=\int s_i m_{jc}\,dt,\qquad
\frac{\partial L}{\partial K_{i,jc}}=\int(q_i-s_i)m_{jc}\,dt,\qquad
\frac{\partial L}{\partial U_{ij}}=\int s_i\ell_j\,dt,
\]
再加显式参数、filter/physical 初态与 terminal 项。K 的 \(-s_i\) 部分正来自移动边界的 \(-\dot\ell\)；省略它就会训练另一套 dynamics。

若仍采用无量纲 u 的旧输入合同，须在 J/K/U 到 physical drift 的定义中加入正确尺度；不能在 generator 已包含尺度后再次重复乘 \(-D/M\)。

## 8. 可以主张什么

当前已给出：

1. 原源码的静态 endogenous boundary 与真正时变边界的精确区分。
2. AC 与随机 B 的必要 Itô/covariance 项，以及两个明确反例：同步尺度 gauge、移动模板满足边界条件却违反价格 PDE。
3. 一套显式传递 log-boundary、保持 relative reset/reflection、具有物理 anchor 的动态神经元合同。
4. 该有限网络在明确条件下的 law-level 存在唯一性，以及不依赖 pathwise hitting-time differentiation 的局部训练通道。

尚未证明此新合同的神经生理保真、有限网格连续误差、任务泛化或总体训练优势。controller-generated boundary 的“内生”来自网络状态；若目标是金融意义的 optimal-stopping free boundary，必须另保留价值方程、最优性和相应约束，不能仅改术语。这里的正面结论足以定义并实现一个可审查的模型，不足以宣布原论文闭式已经给出整个网络的闭式训练算法。
