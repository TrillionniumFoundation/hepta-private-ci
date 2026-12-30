# G⁺ Gaussian Euler 生成元：独立全文数学审阅

## 1. 结论与唯一受审版本

**最终结论：ADMIT_CONDITIONAL_PAPER_THEOREM。最终版本没有剩余确定 must-fix。**

本结论只绑定作者修订稿 Git blob **6ffb5483ad22530c38685d0c78b59fc26bff75f1**，25,535 B，SHA256 **c127427a16a6a942839740299555ba958e976d8fdcc531250e4be6b440e02c87**。其内容包括有限 h 的概率约束算子、同 τ 正部归一比较、Gaussian 小步长尾界、平方根风险生成元、逐动作有界漂移对偶和条件 Stop/Reset 一致性。这里的接受是对明确假设下纸面命题的审阅，不是数值、控制过程、PDE 收敛、神经训练或 native 实现资格。

初稿 **67e86d7824bddb58d4a5f80c052a2722cd5f595e**，24,786 B，SHA256 **7cbf1d0a4532c007942780de08e575365ac2478698167b5165717ab5ee4db576**，保持原字。初稿 §6 式 (34) 后的份额凹性子命题有一项确定缺失条件，编号 GGE-B01：前文允许 β 随动作变化，不能因此推得该份额目标凹。该初稿在此项上为 HOLD，不能把后继的关闭结论追溯为旧稿无误。作者在新稿只修改这一段，明确固定状态上 β 不随份额 π 变化，并保留完整反例。

独立逐字比较的共同前缀为 10,947 个字符，共同后缀为 5,032 个字符；中间只替换上述段落。式 (1)–(33)、其余 §6、§7–10 均在共同前缀或后缀内，没有数学内容变化。EXACT_REVISION.json 保存完整旧段、新段及比较边界；它不是对原文的覆盖。

## 2. 实际已读范围与来源边界

已全文读初稿及最终完整正文，并核最终全文的精确单段差分；另完整读以下七份固定父正文/README，共 **46,369 B**：

| 父目录/文件 | 字节 | Git blob |
|---|---:|---|
| continuous_ndu_portfolio_v2/CONDITIONAL_NDU_OPERATOR_V1_ZH.md | 4,264 | e608e75cf48b3a3c2fc66b3b4a4b3321d9980c83 |
| continuous_ndu_portfolio_v2/CONTINUOUS_LIMIT_AND_RESET_V1_ZH.md | 5,299 | b089f859b298807aa886803f2c9d9cd735d8262d |
| continuous_ndu_portfolio_v2/LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md | 8,134 | 279e99fdf0ee99c0f82c35753846048b1864eda9 |
| continuous_ndu_portfolio_v2/MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md | 4,897 | d3f4159eaff7d0d9bd7cdd51d7d9109ce5895619 |
| continuous_ndu_portfolio_v2/README_ZH.md | 1,397 | bd5d4d5bac80d48062c40782aa6ce031b1649d1e |
| continuous_ndu_control_v1/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md | 17,828 | 3ba27e8240873d0db00aa8b40b0c69c0878e112f |
| continuous_ndu_control_v1/README_ZH.md | 4,550 | 0fc7190f0047616e22f446a93eca12950ab1d212 |

上述相对路径均位于 research/ndu_portfolio_continuation_20261229/。父读取记录的固定 main 是 f1ed9b4708b50828590ca4a82996b8d679c01470，root tree 是 13a758266ef86ef9027a6783816d816b9a757d0f。

本 peer 通过 immutable Git blob **05b3b90a00edbec3c4f5932934b8db2689cebe24** 取得作者保存的完整原读集，123,761 B，SHA256 **74a417c76ce7a3dfc63a46a82e17fa9c394219d231a8f54337e9c95619748cdd**。其中七个完整文本返回和两个 direct-tree 返回均已读取。两个树分别为 db6fc6c7bf1df020cf00fa9305ce9df68843ab8a（14 entries）及 ca52daea6ad501ad7998daa5ea09ae72d1838233（15 entries），均声明 truncated=false；每份正文的长度和 blob 身份与唯一对应树条目一致。

必须区分来源层次：七份文本及两个树是作者已保存原封套内的完整内容，本 peer 没有再单独请求九次同一对象；另一个用于证明固定 main 祖先关系的全树封套 521f16982ac88115c218bce9b2451ae4f05962b5 未由本 peer 重读。没有将这些目录里其他 basis、历史审阅、运行档案或 HIA snapshot 计作本次语义覆盖。READSET_METADATA.json 保存完整路径、SHA256、固定 commit 链接和这一边界。31 项元数据关系均通过，但此计数不替代下文数学证明。

操作只有 Git 原文读取、文本/字节元数据及 immutable 保存和回读；没有本地、H、项目函数、数学程序、求根或模型执行，也没有 tree/commit/ref 写入。

## 3. 与旧算子的确切连接

父 portfolio V2 使用 scaled-h signed 风险
\[
G^0_{h,\beta}(Y)=EY-\beta h\{\sqrt{1+\operatorname{Var}(Y)/h}-1\}.
\]
它的局部矩一致性和合法值盒内单调性是已有内容。本稿新增的核心桥是：在全局非负密度约束下，G⁺ 与这个 G⁰ 的差是否为 o(h)，从而保留同一个生成元。

父 control V1 则使用
\[
EY-\beta\{\sqrt{1+\operatorname{Var}(Y)}-1\}.
\]
当 Var(Y_h)=hΓ+o(h) 时，其一阶风险为 −βΓ/2。这个结论与本稿的 −β(√(1+Γ)−1) 不相同。两有限步公式只在 h=1 时相同，不能据此把全部时钟或旧实际合并。最终正文 §0 对这一点表述正确。

父 portfolio V2 另有隐式 logcosh 逆算子。新稿式 (27) 明确采用 γ_h=(1+ρh)⁻¹；只有旧 λ=0 且其他输入/费用合同相同的分支才直接对应这个逆。λ>0 不能自动并入本稿的有限步过程。本审阅不更改任何旧 profile 或实际计费。

## 4. L² 概率密度问题、取得与退化边界

对固定概率空间、h>0 和有限 β≥0，作者式 (1) 的可行集满足 q≥0、Eq=1、τ≥0，以及
\[
E(q-1)^2+h\tau^2\le h\beta^2.
\]
这是 L²(P)×R 中非空、有界、弱闭的凸集；q 的正锥和等式约束均闭，球约束弱下半连续。Hilbert 反射性给弱紧。Y∈L² 时，(q,τ)↦E(qY)−hτ 是弱连续线性泛函，所以极小值取得。这里没有使用有限支持，也没有把取得等同某个求解器一定终止。

去掉非负限制，写 m=EY、v=Var(Y)、S=√(1+v/h)。在半空间 Ed=0 与欧氏/L² 球上用 Cauchy–Schwarz，取
\[
q_0=1-\beta(Y-m)/S,\qquad \tau_0=\beta/S.
\]
它满足原风险球等号；τ₀≥0，未借负 τ 放松问题。代回得到 m−βh(S−1)。β=0 必须单列，此时 q=1、τ=0；常数 Y 下两算子均等于该常数。零名义概率集合只按 P-a.s. 定义，不出现 q/p 的人为除零。

有界 Y 上，τ≤β 保证目标不低于 ess inf Y；取 (1,β) 给上界 EY。正密度及 Eq=1 同时给单调、cash translation 和 sup-norm 1-Lipschitz。这些全域性质属于 G⁺，不能移给任意值盒外的 signed 闭式。以上核对正文 §1、式 (1)–(7)，无新增问题。

## 5. 正部归一与系数 1

对 EZ=1，a=EZ₋，W=Z₊/(1+a)，有 EW=1。两者均值相同，直接展开二阶矩：
\[
\operatorname{Var}(Z)-\operatorname{Var}(W)
=EZ_-^2+\{1-(1+a)^{-2}\}EZ_+^2\ge0.
\]
因此 Z=q₀ 时，仅改成 W 而保持 τ₀，仍处于原可行球内。不存在隐藏的风险预算增加。

又
\[
\widetilde q-q_0=(q_0)_--a\widetilde q.
\]
当 a>0，(q₀)₋/a 与 \widetilde q 均为概率密度，故
\[
E[(\widetilde q-q_0)Y]\le a\,\operatorname{osc}(Y).
\]
a=0 直接等于零。signed 的最优值是下界，(\widetilde q,τ₀) 是受约束可行上界，因而
\[
0\le G^+-G^0\le D\,E(q_0)_-,\qquad D=\operatorname{osc}(Y).
\]

这里的常数确为 1。虽然密度差的 L¹ 范数是 2a，但测试的是振幅，适用半个 L¹ 距离；不能无故再乘 2。比较只给可行修正，未证明 \widetilde q 是受约束最优点，不能替代 active-set 解、q 的导数或原 candidate_q 语义。正文 §2 的限定准确。

## 6. Gaussian 尾界及其统一性

固定动作先于 fresh Gaussian 噪声，令
\[
X_h=x+hb+\sqrt h\,\sigma\xi,\quad \xi\sim N(0,I_m),
\]
m 是固定正整数，σ 的算子范数≤Σ，φ 全局 L-Lipschitz 且振幅≤D，0≤β(x,a)≤\bar\beta。

以 z=x+hb 为中心，三角不等式及 E‖ξ‖≤√m 给
\[
|Y_h-EY_h|\le L\Sigma\sqrt h(\|\xi\|+\sqrt m).
\]
这个尾步骤不需要 b 有界；下一节 Taylor 一致性才另用 B。q₀<0 意味着 Y_h−EY_h>S_h/β≥1/\barβ。设 A=\barβ LΣ>0，并取 h≤min(1,(4mA²)⁻¹)，则该事件包含于
\[
\{\|\xi\|>(2A\sqrt h)^{-1}\}.
\]
由 Gaussian 指数矩 E exp(‖ξ‖²/4)=2^{m/2}，
\[
P(q_0<0)\le2^{m/2}\exp[-1/(16A^2h)].
\]
负部又满足 (q₀)₋≤\barβD。因此
\[
0\le G^+_h-G^0_h
\le\bar\beta D^2\,2^{m/2}\exp[-1/(16A^2h)].
\]
阈值 4m、指数分母 16 和 D² 均吻合原推导；常数对有统一界的状态/动作一致。指数项是每个固定幂 h^r 的小 o，故除以 h 后仍消失。

退化情况必须按正文分支处理：\barβ=0 时是期望；L=0 或 Σ=0 时 Y_h 无随机性；某动作 β=0 也直接用该分支。不能向 A⁻² 代入零。结论依赖固定 m 和统一有限的 \barβ、L、Σ、D；β_h 无界增长或先看 ξ 再选动作不在范围内。名义律保持 Gaussian Euler；\widetilde q 只用于比较，并未替换物理 law。

## 7. Taylor 余项与生成元常数

在 φ∈C_b³、导数算子范数≤L₁,L₂,L₃、|b|≤B 下，正文定义
\[
C_\mu=\tfrac12L_2B^2+\tfrac23L_3(B^3+\Sigma^3m_3),
\]
\[
C_\zeta=L_1B+L_2(B^2+\Sigma^2\sqrt{m_4}),\qquad
C_v=2L_1\Sigma C_\zeta+C_\zeta^2,
\]
其中 m₃=E‖ξ‖³、m₄=m(m+2)。

独立核算如下。三阶 Taylor 余项是 L₃|Δ|³/6；|a+b|³≤4(|a|³+|b|³) 产生 2/3 因子。确定性二次漂移项≤L₂B²h²/2。对 h≤1，以 h^{3/2} 统一上界，恰得 Cμ。

令 ℓ=√h∇φᵀσξ，ζ=Y−φ−ℓ。二阶余项与 L² 三角不等式给
\[
\|\zeta\|_2\le hL_1B+\tfrac12L_2\||\Delta|^2\|_2\le C_\zeta h.
\]
‖ℓ‖₂≤√h L₁Σ，不需要再加 √m，因为这个标量 Gaussian 投影的方差是 ‖σᵀ∇φ‖²。于是
\[
|\operatorname{Var}(Y_h)-h\Gamma_\phi|
\le2L_1\Sigma C_\zeta h^{3/2}+C_\zeta^2h^2.
\]
这给式 (23)。u↦√(1+u) 在 u≥0 上是 1/2-Lipschitz，故 signed 误差常数为 Cμ+\barβCv/2，再加上一节的指数项除以 h，即正文式 (25)。

生成元符号正确：
\[
\frac{G^+_{h,\beta}(\phi(X_h))-\phi}{h}
\longrightarrow
b\cdot\nabla\phi+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2\phi)
-\beta\{\sqrt{1+|\sigma^\top\nabla\phi|^2}-1\}.
\]
在非退化分支，余项为明确的 O(√h)+指数/h；β=0、Σ=0 的分支也与直接定义相符。本结论是测试函数一致性，没有隐含对完整离散最优值或解导数的收敛。

## 8. 费用、折扣、动作 sup 和 drift dual

正文新合同把 hc 放在 γ_h 内：
\[
T_h^a\phi=\gamma_h(G^+_{h,\beta}(\phi(X_h))-hc),\qquad
\gamma_h=(1+\rho h)^{-1}.
\]
精确差商恒等式 (28) 保留分母 1+ρh，所以极限为 Lφ−c−ρφ−β(√(1+Γ)−1)。ρ=0 时只有非扩张，不能由这里额外声称严格 contraction 或全局唯一。比较必须使用同一动作集合、名义核、费用和风险参数；它们若依赖被比较值数组，原证明不自动成立。

动作余项一致时，|sup f−sup g|≤sup|f−g| 足够交换一致性与 sup。有限动作或紧动作加连续系数可保证局部动作最大值；过程级可测策略与受控系统适定性另需条件。系数连续包括实际使用的 β；不影响下节对特殊份额凹性的额外要求。

对任意 z、β≥0，
\[
-\beta(\sqrt{1+|z|^2}-1)
=\inf_{|\eta|\le\beta}
\{\eta\cdot z+\beta-\sqrt{\beta^2-|\eta|^2}\}.
\]
向量 (η,−√(β²−|η|²)) 长度为 β，和 (z,1) 做 Cauchy–Schwarz；β>0 时 η*=−βz/√(1+|z|²) 达到下界。β=0 只有 η=0。边界也合法，未加任意 epsilon。

代 z=σᵀ∇φ 后，漂移是 b+ση，Itô 二阶项保持。控制顺序是 sup_a inf_η，作者没有互换次序。这个逐动作精确表示不是完整稳健扩散博弈、Girsanov、BSDE、saddle policy 或其存在验证定理。本稿显式保留这些缺口。

## 9. GGE-B01 的完整反例与最终关闭

初稿 §3 允许 β(x,a)。如果式 (34) 中 β 随 π 任意变化，其他条件不能保证份额目标凹。

取 w=1、φ_w=1、φ_ww=0、C=1、drift=0、费用=0、π∈[0,1]，令 β(π)=1−π。所有控制参数有界、连续且 β 非负，但
\[
F(\pi)=-(1-\pi)(\sqrt{1+\pi^2}-1).
\]
两端 F(0)=F(1)=0，中点
\[
F(1/2)=-(\sqrt5-2)/4<0,
\]
违反凹函数的中点不等式。这是纸面严格反例，不依赖浮点实验。φ 可在 w=1 邻域取线性，再光滑紧支撑延拓，因此可以满足全局 C_b³，反例没有偷离测试类。

最终版 §6 第 417–423 行明确增加“固定状态 β 不随 π”并保存该反例。此时令 B=|wφ_w|C^{1/2}，有
\[
\sqrt{1+w^2\phi_w^2\pi^\top C\pi}=\|(1,B\pi)\|_2,
\]
故根号项凸；其负的固定非负 β 倍凹。φ_ww≤0 时 Itô 二次项凹，drift 仿射，−c 凹，合目标凹。紧凸非空域和所述连续性给最大值取得。退化不保证唯一。闭式 Merton 公式另有旧稿的仿射条件，不能删掉式 (34) 的 Itô 项后套用。

因此 GGE-B01 已在最终版关闭；它不要求把全部 β(x,a) 一致性缩成常 β。式 (26) 仍允许统一有界的动作相关 β，式 (31)–(33) 仍逐动作成立。此次窄修没有扩大任何实际或优化结论。

## 10. 时间 Hessian 桥与条件 QVI

正文 §7 对时间测试族要求统一空间 C³ 界、∂tφ 与 ∇φ 有界且一致连续。用 φ(t+h) 的空间生成元时，确实还要控制 Hessian 的时间变化；这一点可以从现有假设推出，不需添加未经声明的 PDE 光滑性。

令
\[
\delta(h)=\sup_{t,x}\|\nabla\varphi(t+h,x)-\nabla\varphi(t,x)\|\to0,
\quad
f(x)=\nabla\varphi(t+h,x)-\nabla\varphi(t,x).
\]
有 ‖f‖∞≤δ、‖D²f‖≤2L₃。对任一单位方向 u 和 s>0，由带余项的差商
\[
\|Df(x)u\|\le 2\delta/s+L_3s.
\]
若 L₃δ>0，选 s=√(2δ/L₃)，得到
\[
\|D^2\varphi(t+h)-D^2\varphi(t)\|_{\rm op}
\le 2\sqrt{2L_3\delta(h)}\longrightarrow0.
\]
δ=0 直接成立；L₃=0 时在完整 R^d 定义域令 s 增大即可。这一全域差商使用正文的完整测试函数定义域。若后来改成受限域，只能在差商仍留域的内部子域或明确扩展上用它，边界必须另审。

因此扩散 trace 项的时间差≤(mΣ²/2)·2√(2L₃δ)，drift 项≤Bδ；Γ 的变化≤2Σ²L₁δ。再用 ∂tφ 的一致连续性处理时间差商，正好补齐式 (38) 的测试函数一致性。这个桥接是非阻断证明细化，不是把 Hessian_t 当作已直接假设。

有限 fuel Reset 满足严格降层 dζ≥1，因此每条路径至多 K 次即时 Reset。固定非负点费、当前时点的真实映射、无额外 γ 或 G⁺ 都在式 (35) 明定。随机/耗时 Reset 不是这个式子的实例。

离散 max 等价于各差非负且至少一个零；只把 Flow 差除以正 h 不改变零解，得到式 (37)。Flow 的差商极限符号为 −∂tφ−sup_a H^a；Stop 与 Reset 障碍保持原样。min 的 Lipschitz 比较完成局部一致性。这里只证明测试残差，不证明 viscosity 比较、PDE 存在唯一、完整值收敛或反馈策略取得。

终点 Reset 禁用不自动给 V(T−)=g_T：当前 Stop=0、Reset 后 Stop=2、点费=1 的例子正确。固定 startup 费也不能每步收后再改成 h 倍；需要 activation 状态或单独 impulse/耗时合同。原稿对这些边界没有掩盖。

## 11. 稀有大跳变反例的一阶正差

对 P(Y_h=1)=h、P(Y_h=0)=1−h、β=2、0<h≤1/4，有 EY_h=h、Var=h(1−h)，signed 值为
\[
G^0_h/h=3-2\sqrt{2-h}.
\]
令 z 为调整后高值概率质量，则
\[
E(q-1)^2=(z-h)^2/[h(1-h)],
\quad
\tau_{\max}(z)=\sqrt{4-(z-h)^2/[h^2(1-h)]}.
\]
目标 J_h(z)=z+h(2−τ_max(z))；在合法区间与 [0,1] 的交上凸，z=0 可行。右导数
\[
J'_h(0+)=1-\{(1-h)\sqrt{4-1/(1-h)}\}^{-1}
\]
为正：其正分母的平方与 1 的差等于 2−7h+4h²；该多项式在本区间递减，h=1/4 时仍为 1/2。凸性遂给最优 z=0。这不是仅在一个候选点比较目标。

因此
\[
G^+_h/h=2-\sqrt{4-1/(1-h)},\qquad
\lim_{h\downarrow0}(G^+_h-G^0_h)/h=2\sqrt2-\sqrt3-1>0.
\]
严格正性在两边非负后平方等价于 2>√3。符号、h 缩放及 endpoint 可行性均正确。

该例与 Gaussian 定理不冲突：输出幅度不随 h 缩小，稀有事件只有 O(h) 概率；负密度质量是 O(h)，而不是指数小。它也不违反旧 β·osc≤1 的 signed 合法盒，因为此处 β·osc=2。仅凭一阶均值/方差、Γ 或事件频率，不能把 Gaussian G⁺ 生成元移植给跳变/某些 Reset。

## 12. 接入后续工作的条件与不覆盖范围

本 peer 支持以最终稿作为后续设计的数学依据，但有以下明确边界：

1. 真实名义核必须符合声明的 Gaussian Euler/小幅噪声合同，动作在 fresh noise 前确定。encoder 的充分性、条件 law 校准和共同协方差要另有证据；已有 finite-support 数据不是自动证明。
2. 完整函数及系数统一界必须在实际测试域成立。乘法财富模型在无界域通常不满足全局 B、Σ，不能把局部份额例子当完整无界问题。
3. 数值求积、有限采样、G⁺ 求解、动作搜索与舍入若用于检验 h→0，其合计一步误差需 o(h)。固定精度小常数不能替代这一条件。
4. q 是风险密度，不是数据预测概率。可行截断不是精确 q 求解器；逐动作 drift dual 不是已建好的全路径策略。
5. Stop/Reset、一次启动费、物理时间、运行费、折扣位置、初始聚合风险时标都要保持同一合同。它们不由相似公式自动同一化。
6. 局部份额目标凹只在最终修订列出的 β 固定条件下成立；不保证神经参数全局最优，也不把 hard max ties 当普通光滑梯度。
7. 本次没有 HIA/F64/sqrt/native 实现、真实训练、统计频率验证或性能测量。

## 13. 最终判定与保存

最终 6ffb5483… 的已读范围内，未发现剩余确定必修。初稿 GGE-B01、完整反例、作者窄修和精确字节关系分别保全。根对先前 CI 的 artifact ZIP 读取不属于本稿事实，本报告没有改变任何其他实际准入。

本 peer 的条件接受来自上述逐式独立核查；31 项元数据只证明读集/树条目/差分保存关系。所有 actual、root execution approval、实现资格保持未赋值。本次只创建不可变 Git blobs 并完整取回比较；没有产生本地包、伪造 ZIP 或移动 ref。
