# Unscaled marked-event NDU 与 native moment NDU：精确映射与实现边界

## 1. 结论与实际来源

无需改变风险偏好、费用或物理 horizon，原 unscaled 单步目标可以严格转入现 native scalar kernel。守恒映射是

\[
\delta'=1,\quad \rho'=h\rho,\quad \lambda'=h\lambda,\quad
\beta'=\beta,\quad r'=-hc. \tag{1}
\]

原 joint net atoms、概率、物理步长 \(h\)、节点数、终端值全部保留。这里把计算单位归一化，不能把 \(\delta'=1\) 解释成物理时长变成一秒。

若保持 utility 单位并坚持 \(\delta'=h\)，一般无法只调一个固定 \(\beta'\) 达到函数等价。完整 graph 还受 per-mark fee、共享 profile、count、tick 网格及区间域限制；数学映射不自动授予这些实现能力或 Cell 执行权。

审计提交：00b776c041b6861273df65d41462869a76b9d17e。完整读过下列原件：

| 仓库路径 | Git blob |
| --- | --- |
| codex-rs/hepta-bellman-operator/src/moment_ndu.rs | c51ff48aa0def707e826a12936906587c948046b |
| codex-rs/hepta-bellman-operator/src/moment_ndu_range_v2.rs | da634423c5ab0fb0b561e68a601175fb361e1d2e |
| codex-rs/hepta-bellman-operator/src/moment_ndu_enclosure.rs | 45011aa280621ab7a6e64a197b502bd4b74398d1 |
| codex-rs/hepta-bellman-operator/src/stochastic_finite_ndu.rs | 756ac191ca8d03a048daecb35cd9c47c01ed12c1 |
| codex-rs/hepta-bellman-operator/src/stochastic_finite_ndu_input.rs | 79d337945705dd569b736a9b5193c7d56e1a8fae |
| experiments/multimodal_output_portfolio/marked_event_ndu_20270101/model.py | c5ad976dfa066dc9718804a5e9471e9fdb06439a |
| research/ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3/frozen_source/implicit_ndu.py | 1dbd1e2f1a2c53b5c91ac08be323028d7bf48dd8 |

本次没有运行这些模块或修改冻结源。伴随检查只用标准 JavaScript 标量与 BigInt 分数。

## 2. 两侧完整方程、mean 和 discount

marked-event 的 \(h=\mathrm{duration}/\mathrm{steps}\)。事件 \(e\) 的概率为 \(hq_e\)，无事件概率为 \(1-h\sum q_e\)；保留每个 mark：

\[
Y_0=V_i,\qquad Y_e=V_{\mathrm{destination}(e)}-\kappa_e.
\]

其 action_value 解

\[
H_h(u)=\mu-\beta(\sqrt{1+v}-1)-hc,\quad
H_h(u)=(1+h\rho)u+h\lambda\log\cosh u, \tag{2}
\]
\[
\mu=EY,\quad v=\operatorname{Var}Y.
\]

Python 的 curvature 对应 \(\lambda\)。\(c\) 是 running-cost rate，\(\kappa_e\) 是事件发生时的费用；mean/variance 都包括随机 fee。原 solve 做 \(N\) 次 backup，物理总 horizon 为 \(Nh\)。这是隐式 step，不是可随意替换的指数折现。逆函数的全局 Lipschitz 上界为
\(K_h=[1+h(\rho-\lambda)]^{-1}\)。

native moment_ndu 与 autograd v3 的真实方程是

\[
H'_{\delta'}(u)=\mu-\beta'\delta'(\sqrt{1+v/\delta'}-1)+\delta' r',
\tag{3}
\]
\[
H'_{\delta'}(u)=(1+\delta'\rho')u+\delta'\lambda'\log\cosh u.
\]

Rust 用稳定形式
\(\beta'v/(\sqrt{1+v/\delta'}+1)\)；autograd forward 用直接的 \(\beta'\delta'(\mathrm{scale}-1)\)。native mean 来自 exact count/sum(count)，autograd 概率来自 softmax(logits)，均不自动等于 Euler law。native reward \(r'\) 是非正 rate，进入 RHS 后再乘 \(\delta'\)。

两个 sqrt 中的固定 1 锁定了不同的方差归一化：原目标按单个 transition variance，native 按 variance/delta 的 innovation energy。即使数值已经无量纲化，这个归一化仍属于目标身份。不能只按参数名称互换 beta。

## 3. 固定 utility 单位下的必要充分条件

考虑对非平凡均值、方差和 running-cost 输入族的函数等价，参数不得依赖某次 law；单个数值点偶然相等不算该等价。保持 \(Y,u\)、utility 原点及概率。

**命题 1。** \(\beta>0\) 时，两式对整个输入族等价，当且仅当

\[
\delta'=1,\quad\beta'=\beta,\quad
\delta'\rho'=h\rho,\quad\delta'\lambda'=h\lambda,\quad
\delta'r'=-hc. \tag{4}
\]

**证明。** 对全部 Dirac law、\(c=0\) 比较，输出随 mean 在一个区间变化，因而两个 H 在该区间相同；解析性和 \(u,\log\cosh u\) 的独立性给 drift 耦合相同。变化 \(c\) 给 reward 耦合。再比较 variance 展开：

\[
\beta(\sqrt{1+v}-1)=\beta v/2-\beta v^2/8+O(v^3),
\]
\[
\beta'\delta'(\sqrt{1+v/\delta'}-1)
=\beta'v/2-\beta'v^2/(8\delta')+O(v^3).
\]

一次系数给 \(\beta'=\beta\)，二次系数给 \(\delta'=1\)。反向代入成立。证毕。

因此 \(h=1\) 时原参数已经匹配；一般 \(h\) 用式 (1)。当 \(\beta=0\)，只需 \(\beta'=0\)，任意正 \(\delta'\) 配合 drift/reward 耦合都可。只允许 \(v=0\) 时风险参数不可识别，不能把这个退化族的一致推广到随机 law。

一个固定 \(v>0\) 可用
\[
\beta'=\beta\frac{\sqrt{1+v/\delta'}+1}{\sqrt{1+v}+1}
\]
匹配该点，但它随 \(v\) 变化，既非共同偏好，也不能自动保留梯度和 profile 身份。本稿不采用这种逐 action 调参。

## 4. 共同缩放 utility 的例外

允许内部 \(u'=su,Y'=sY\)，最终除以 \(s>0\)，同时缩放 fee/bound。native 曲率项除以 \(s\) 后是
\((\delta'\lambda'/s)\log\cosh(su)\)。

若 \(\lambda>0\)，比较 \(u^2,u^4\) 系数给
\(\delta'\lambda's=h\lambda\) 和
\(\delta'\lambda's^3=h\lambda\)，故 \(s=1\)。非零 logcosh 曲率锁定了 utility 尺度。

若 \(\lambda=0,\beta>0\)，另有严格等价族

\[
\lambda'=0,\quad\delta'=s^2,\quad\beta'=\beta/s,\quad
\rho'=h\rho/s^2,\quad r'=-hc/s,\quad Y'=sY. \tag{5}
\]

这是线性 H 的齐次特例，不适用于原非零曲率模型。一般接线宜采用式 (1)，避免额外改变 decoder utility、fee、终端、阈值及梯度单位。

## 5. 数值反例与连续极限

取 \(h=1/4,\rho=0.2,\lambda=0,\beta=0.1,c=0.01\)，两个等 count atoms：

| Y | 原 unscaled 值 | 错用 native delta=h 的值 | 表面提高 | 式 (1) 值 |
| --- | ---: | ---: | ---: | ---: |
| (-1,0) | -0.48981276083332326 | -0.4884336562469784 | 0.0013791045863448814 | -0.48981276083332326 |
| (-2,0) | -0.9942108154641043 | -0.9841920947023758 | 0.010018720761728495 | -0.9942108154641043 |

两个 variance 分别需要约 0.11398370258439579 和 0.1340423245041685 的 beta' 才能局部匹配。这是闭式标量诊断，不是模型实验或向外区间。严格不等也可直接证明：delta<1、v>0、beta>0 时，native 稳定形式的分母更大，风险扣减更小。

若 Euler joint law 的 \(v_h=hA+O(h^2)\)，则

\[
P_{\mathrm{unscaled}}/h\to\beta A/2,\qquad
P_{\mathrm{native},\delta=h}/h\to\beta(\sqrt{1+A}-1). \tag{6}
\]

\(A>0\) 时严格不同，不会因网格变细而消失。检查用 \(q=1,\kappa=1/8,A=1/64\)，两个极限约为 0.00078125 和 0.0007782218537318707。式 (1)仍保留 \(p=hq\)，故保留原 marked-event 的二次增量 generator；不能因 solver_delta=1 就把 law 改成 \(p=q\)。

## 6. Horizon 和事件费用的实际接口限制

### 6.1 一个 step 的归一化不增删图层

native graph 每个 outcome 进入下一 layer；N 次实际 backup 对应 N+1 个 layers（含 terminal）。当前最多 40 layers，而且全图只用一份六-word profile。固定 h 可以共享映射后 profile；不同层或 action 的 h 通常需要不同 rho'/lambda'，现图格式不能直接表达。

不能插入普通 decision node 摊 fee 或转换 clock，因为那会多一次 H^{-1}Phi。setup 若原目标独立有一层，保持一次；不在适配时复制或删除。原物理 horizon 继续单独绑定，而不是从 N*solver_delta 重新解释。

### 6.2 native graph 还缺 per-mark fee

现 Outcome 只有 count 和 next，scalar 直接使用 values[next][endpoint]。单次 moment_ndu::evaluate 可以接受外部组好的 net atoms；完整 stochastic_finite_ndu 图没有自动扣 edge fee 的字段。

把随机 fee 平均到 reward 会漏风险。本轮合法小例：
h=1/4、q=1、kappa=1/8、V=-1/2、c=0.01，counts=(3,1)，net atoms=(-1/2,-5/8)。
正确 joint-fee 值约 -0.508472740231917；只扣平均 fee 得 -0.5083333333333333，虚高约 0.00013940689858371602。

最小代码方向是新版本 OutcomeWithFee，在同一个 scalar backup 对每个 mark 做 net value 减法；区间用向外减法。它不增加层，也不重复放入 reward。另一方案是外部向后驱动现 scalar kernel。旧图仅支持无 fee，或所有 outcome 均收同一确定 fee 的可证子类；后者可由 Phi 平移等变性移到同层 reward。

### 6.3 M、B 和编码域必须分开

原节点域为 [-M,0]，net atom 可以低于 -M。native bound B 必须覆盖所有实际 net atoms；B=M+kappa_max 是统一充分选择，但不是每个特定 law 的最小必要值。保留 M 与 B 两字段，并核 beta*B<=1。不能把 evaluator bracket 扩大误报成目标允许域扩大。

| 接口 | 当前额外限制 |
| --- | --- |
| native point | <=1024 atoms，count 总和<=10^9；delta/bound 在 [10^-8,10^6]；rho>lambda，rho<=10^6，reward_bound<=10^6 |
| native range v2 | exact beta*B<=1；严格向下 capacity 门，数学边界等号不自动可被 constructor 接收 |
| native enclosure | 重过 range v2；B<=4；普通 IEEE/gradual-underflow 与 sqrt/nextUp/nextDown 合同 |
| native graph | 共享 profile，B<=4，<=40 layers；terminal/reward 固定 10^-10 tick 网格及其他状态/动作上限 |
| autograd v3 | <=64 atoms，CPU float64，logits 在 [-32,32]，B<=4，rho'<=1，rho'-lambda'>=10^-6，rate_bound<=(rho'-lambda')B |

native point 的 B>4 支持不能冒充 enclosure/graph 支持。M=4 且 net atoms 真低于 -4 时，现区间接口拒绝；若具体 law 已证明全部 net atoms 仍在 [-4,0]，可以按具体域资格，不必机械扩大 B。

任意 binary64 Euler 概率不一定能由 count 总和<=10^9 精确表示。近似 0.1 的原 F64 word 即使配 q=1，其精确分母也可远超上限。若量化 counts，明确保存 exact TV 误差。finite logits 也不能产生精确零概率；删零 atom、固定支持和相应梯度须独立核实。

h*c 和 arbitrary terminal word 也不一定落在 10^-10 网格。scalar F64 与 TSV tick graph 是不同数据编码。量化误差不因 native enclosure 存在而变成零。marked-event Python 的浮点 Euler 运算、native count law 和 autograd softmax 也不承诺逐字节相同；应先固定理想 law 的语义，再记录各自算术误差。

概率质量须单独处理：独立舍入的 words `p_e=fl(h*q_e)` 与 `p_0=fl(1-sum(p_e))` 作为精确实数未必和为 1。式 (7) 的 TV 只比较两份正规化概率律；它不直接适用于把这些非单位质量 words 原样代入浮点 mean/variance 的程序。可选合同是保留理想实数 Euler 概率与实数 complement，或明确先 normalize 并记录该转换；若坚持原程序的独立舍入语义，则还需单独界定 mass defect、mean/variance 求和及减法的算术误差，加入 E_data，不能把质量亏损冒称 TV。例：一个 F64 0.1 word 与其**实数** complement 组成理想 Bernoulli law，它和 counts=(1,9) 的 TV 为 1/180143985094819840；这个数不描述另一条 independently rounded `1.0-0.1` word 所组成的 pair。

## 7. 最小 typed adapter 的守恒字段

建议新的 kind 为 unscaled_phi_step_v1_to_scaled_moment_unit_step_v1，明确保存：

1. 原 objective/source/profile 身份和 target F64 words，尤其 beta 原 word。
2. physical_step_hex、原物理 horizon/steps/信息次序；solver_delta_hex 固定 1。
3. rho_eff、lambda_eff、rate_eff、rate_bound_eff 的 ideal Fraction 乘积、mapped F64 word 和绝对舍入误差。
4. 原 probabilities/counts、每个 parallel mark、fee/net atom、terminal 来源；量化时的 TV、terminal 和 reward 误差。
5. target_value_bound_M/evaluator_atom_bound_B；实际 constructor、enclosure、law/graph 域验证。
6. real-arithmetic equivalence、binary64 exact products、bounded mapping error、point-only diagnostic 等不同 scope。
7. single_backup、whole_graph、fixed_profile_input_gradient 的独立能力，authority 保持 DENY_ALL。

最小调用顺序为：按原物理 h 形成 p_h 和 Y；构造 delta=1、rho_eff=h*rho、lambda_eff=h*lambda、beta 不变的新 profile；令 rate_eff=-h*c 调现 scalar。N 个原步仍是 N 次 backup。

不能更改旧 digest 后沿用旧 response。负 NDU 值也不能直接填入 Cell 的 activation_q24。Cell owner/receipt/currentness 由独立 typed evidence adapter 验证，本稿不授予执行权。

## 8. 有限精度误差传播

把原 F64 words 视为 exact dyadic 输入。式 (1)的实数乘积不总能被 F64 精确表示。检查中 h=1/4 的四个乘积均精确；h=0.3 时，h*rho 的误差约 3.3306690738754695e-18，h*lambda 的误差约 5.551115123125783e-20，JSON 保存完整分子/分母。

令 alpha=h*rho、ell=h*lambda、r=-h*c，mapped words 误差分别为 epsilon_alpha、epsilon_ell、epsilon_r。共同 net atom 向量误差<=epsilon_y，两份正规化概率律的 TV<=epsilon_p，两个输入均在同一单调域 [-B,0]。未正规化浮点质量及求和算术另按 §6.3 记误差。取

\[
D_B=B+\tfrac32\beta B^2,
\quad E_{\rm data}=\epsilon_y+D_B\epsilon_p+\epsilon_r
+B(\epsilon_\alpha+\epsilon_\ell). \tag{7}
\]

证明使用：均值 TV 界 B*TV，variance TV 界 3B²*TV，sqrt 导数<=1/2；固定概率下 Phi 在 beta*B<=1 时为 1-Lipschitz。H 参数项用 log cosh(B)<=B 控制。因此式 (7)除输入外只需有理运算。

若 u_native 是编码后真实 native 方程的根，u_target 为原方程根，则

\[
|u_{\rm native}-u_{\rm target}|\le K_h E_{\rm data}. \tag{8}
\]

native enclosure 若给编码方程的 [L,U]，目标区间可用

\[
[L-K_hE_{\rm data},\ U+K_hE_{\rm data}]
\cap[-M,0]. \tag{9}
\]

最后的交集须依据原 target 不变域证明。输出区间的运算仍需向外舍入，不能拿近似小数充当上界。native 区间已包括其 point solver 舍入，不应再次重复添加。

多时期 matched-action 问题中，epsilon_y 包含下一层值误差与 fee/subtraction 误差。可写成

\[
e_k\le\epsilon_{{\rm num},k}+K_k[
e_{k+1}+\epsilon_{{\rm fee},k}+D_{B_k}\epsilon_{p,k}
+\epsilon_{r,k}+B_k(\epsilon_{\alpha,k}+\epsilon_{\ell,k})].
\tag{10}
\]

使用整图向外区间时，其 native 数值传播已包含，只再传播额外目标映射/模型误差。若所有策略统一误差为 E_0，native selected-policy gap 上界 g 可变为目标下 g+2E_0；前提是共同可行策略集合。

native point 明示 numerical_error_bound=None，observed residual*contraction 不含全部 roundoff；autograd 的 2e-12 residual 也只是诊断。式 (9)需要真实 enclosure 或独立严格误差。错误把 delta 设为 h 引起的是式 (6)的目标差，不应归类为微小 rounding。

## 9. 训练时不能漏掉 profile/clock 梯度

固定偏好参数和 h 时，delta=1 映射后的 y/logits 导数与原目标一致；rate_eff=-h*c 的链给 cost 导数 -h/D。记
\(D=1+h(\rho+\lambda\tanh u)\)，\(s=\sqrt{1+v}\)，完整微分为

\[
du=\frac{
d\mu-\frac{\beta}{2s}dv-(s-1)d\beta-h\,dc
-hu\,d\rho-h\log\cosh(u)d\lambda
-(\rho u+\lambda\log\cosh u+c)\,dh}{D}. \tag{11}
\]

p_h 或 Y 随参数/h 改变时，dmu/dv 也要包含该链；Y=V_next-kappa 的 fee 导数不能停止。现 autograd v3 对 Profile 返回 None；把 -h*c 做成 Tensor，却让 h*rho/h*lambda 留在无梯度 Python Profile，会漏掉式 (11)的项。

最小安全接线是固定 h/rho/lambda/beta，仅对真实 y/logits/cost 求一阶输入梯度。需要可训练 profile 时另建明确版本实现完整式 (11)。可选的数值改进是在新 autograd forward 用 beta*variance/(scale+1) 代替 beta*delta*(scale-1)；此恒等式对任意正 delta 成立，避免小方差消减，但它不是语义 mismatch 的修复，也不改现冻结源。

## 10. 检查和本轮关闭范围

moment_clock_mapping_checks.js 已在 functions.exec 执行 13 个断言：exact Taylor、dyadic/一般 step 乘积、两种 variance mismatch、完整两时期映射、beta=0、lambda=0 utility scaling、非零曲率障碍、随机 fee 与连续极限。共 17 次 lambda=0 闭式 scalar equation 评价，0 iterative H solves、0 native kernel、0 模型/训练。小数不是向外区间；严格等价/不可等价由命题及 exact Fraction 条件支持。

本轮已经给出可实施的 scalar 映射，不停留在“公式不一样”。仍需实际资格的是 counts/fee/domain/horizon 适配、graph edge-fee 接口、现区间域、可变 profile 梯度以及真实 Cell owner 接线。对应 capability 应独立保留，不能把实数判等扩展成全图或真实条件律已经闭合。

