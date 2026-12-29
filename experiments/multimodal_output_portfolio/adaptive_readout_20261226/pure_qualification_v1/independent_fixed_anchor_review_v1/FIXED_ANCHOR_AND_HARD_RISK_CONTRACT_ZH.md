# Learned8：固定锚点连续终端与真实硬风险的最小合同

## 0. 适用源与状态

本说明是下一包可复用的数学／数据合同，不修改已冻结实现，也不是新的执行许可。当前源为 442 的 learned8 十模块，以及 427／428 的 Walsh native C0 及固定叶扩展接口；对应精确路径和 SHA 随 `SOURCE_AND_EVIDENCE_PINS.json` 保存。Pure8 现在已有实际局部 PASS；6 dynamic＋1 static、完整 native NDU 资格仍是另一个待冻结／执行的 profile。

把三个对象严格区分：

- `J_cont`：同一个固定 anchor 上的连续叶扩展，经当前 native C0、动作 CE 和 context CE 得到的资格目标。
- `CE_saved_M`：旧完整保存 M、候选实际路由律和声明 extra fee 产生的独立诊断；通常不是候选新的硬输出 CE。
- `J_hard, CE_hard`：候选真实生成的整数 payload，经规定目标律评分，再在同一成本／状态偏好合同下计算的指标。当前资格源显式拒绝直接建立这两项。

## 1. 冻结的 anchor 数据

一个合法 anchor 记录至少绑定：

1. source/profile/环境；原输入、packet 和可见 mask；原 owner 与新 learned owner 的完整参数字；固定 21 条 tuple-path；kernel 与 C0 worker 身份。
2. 新非零 mix 基树 `theta_star` 的四个 head 输出 `H_star[n,path,m]`，每项 dtype/shape/完整词与 capture；不能以另一个 owner 的数组或只保存摘要代替。
3. 旧保存 `G0[n,path]` 与 `M0[n,path]` 的原来源、完整值和费用解释。`G0∈[0,1]`、`M0>0`。如果它们来自旧 owner，明确注明；将 G0 放在新 theta_star 上只定义一个连续资格函数，不使它变成 theta_star 的真实硬质量。
4. 固定系数 `C[n,path,m]` 的完整 F64 词和生成规则。旧 `make_extension` 的名义总 L1 强度为 `2^-6`、四模态各占四分之一；保存 F64 系数才是执行输入，不宣称其精确有理 L1 必然恰等于名义数。
5. root base/setup/copy、emit、每层 refine、extra-initial／readout 成本的独立字段；费用单位、F64 转换位置和固定偏好映射 ψ。不得用 endpoint 结果调这些值。

单次建立并封存后，对所有候选 θ 使用

\[
G^{\rm cont}_{n\gamma}(\theta)=G^0_{n\gamma}
 +\sum_m\langle C_{n\gamma m},
 H_{n\gamma m}(\theta)-H^\star_{n\gamma m}\rangle.
\]

anchor 处差为零；若每次重取 `H_star=H(theta)`，函数会变成常数 G0，原反向则仍非零，FD 与目标不再是同一个对象。禁止这种重新锚定。候选全部21叶必须继续通过 `[0,1]` 准入，失败保留而不裁剪 G 或重缩 C。

原 helper 依赖 N=2 和全部21路径；一节点 static 不能直接交给它。static 分支须显式取同 owner 的根 anchor／根 G，且本轮不借此添加未计划的 static VJP。

## 2. 当前递归目标的精确定义与费用

以下是执行算术的实数模型。实际 F64 运算、原词和容差仍单独保存；不把这里自动当作整 IEEE 图外包。

令 `CE_l(q)=-(1/4) log Σ_a exp(l_a-4q_a)`。这里 l 是当前实际保存的 log-policy；除非另有归一化证明，不把这些舍入词自动称为精确总质量 1。两点 C0 则使用 worker 自己明确的 raw-weight population 归一化：

\[
p_s=w_s/(w_-+w_+),\quad
\nu=p_-V_-+p_+V_+,\quad
Z=\frac{V_+-V_-}{x_+-x_-}.
\]

要求两 raw mass 正、增量不同、实际 covariance/factor 有效，以及已有盒与单调性门。不能把实际保存增量直接替换为理想单位方差常数。对固定节点状态映射得到的 ρ、κ、A，

\[
(1+\rho)y+\kappa y^3=\nu-A\tanh^2 Z,
\qquad Q_{\rm refine}=y-c_R.
\]

动作费 cR 在反解后扣；不能移到右端再反解。Emit 为 `Q_emit=G_cont-cE`；非终止 `V=CE_logpolicy(Q)`，depth2/static 强制 Emit。root 行值为

\[
v_n=V_{n,()}-c^{\rm base/setup/copy}_n-d_n,
\qquad J_{\rm cont}=\operatorname{ContextCE}(v).
\]

原动态 base 为7、静态为6，另加 emit9；refine18每层；P=1/2000。执行的 `9*PRICE`、`18*PRICE` 是对应 F64 字，不与实数 9/2000、18/2000 偷换。extra d 在 root **恰一次**。新的 learned readout 工作量及新的初值费用若采用规范 MAC 惩罚或显式预算，需单独说明；不能假定沿用旧墙钟 tariff，尤其 mix0 仍计算 learned 端点和 exact-L1 门。

固定 ψ 的含义是同一 `state→(ρ,κ,A)` 代码、域和外生偏好合同。θ 改 state 时系数仍可变；该控制目标的改善不等价于固定系数下的感知质量改善。若要求固定偏好数值比较，应另立共同参考求值，保留原 Jψ，不替换原菜单。

## 3. 正向／反向必须匹配的条

对于任意有限 l 和 q，令

\[
T_a=\frac{e^{l_a-4q_a}}{\sum_b e^{l_b-4q_b}}.
\]

则对输入 value bar c，`bar_q=c*T`、`bar_l=−c*T/4`。后者经实际 floor-softmax 链进入 actor，不能把物理路径概率当作递归信用。强制 Emit 的两个零概率动作保持原特殊分支，不作 `0*log(0)` 运算。

native C0 pullback 对同一个 primal 的 child／raw mass／increments／state 系数／current fee 反传。当前 5 个内部节点×2动作×2行产生20个 scalar full400-state bar，它们映射到 **5个内部节点的两动作贡献**，不是20个新节点。`pulled.features` 已包括在对应 full-state boundary 条时，禁止再加一次。

完整链的唯一正确汇总次序是：

1. 计算 recursive NDU 的全部 terminal-quality credit、actor-logit bar、innovation-probability bar、四状态 local bar、fee bars。
2. 固定叶扩展注入一次：`head_bar[n,path,m]=terminal_quality_bar[n,path]*C[n,path,m]`。当前独立叶 FIXTURE 返回的零 head bars 不可直接用于这条资格；也不得在 objective 和 study 各注入一次。
3. 每个 node 的 head pullback 再经 learned readout pullback；把后者四状态 bar、actor/kernel boundary 条、native C0 full-state 条相加一次。两个 readout 参数块在所有21节点／所有行求和。
4. 20条物理边逆序汇总 carry 到 root。root initial pullback 一次、input bridge pullback 一次；embedding 的 direct 和 encoded 两条最后相加一次。discrete mask 不作伪连续 whole-tree FD；返回 missing bar 的代数来源可以保留。
5. 所有22参数块都在最终梯度内。原节点、owner、参数和控制域门继续有效；一个联合方向的 FD 不证明每块每方向，也不提供 Hessian 或有限步质量增益界。

费用检查不能仅反加一次 extra 再看值域。须从保存 `obj.values[()]` 独立减原 base/setup/copy，再减 d 一次，对照 context_values、重算 context root／tilt，并核 `fee_bars.extra_initial=-context_tilt`。`current_fee` 在 cubic 外，故其 bar 是对应 refine action credit 的负值。若未来费用依赖参数，调用方还必须加 `bar_fee * dfee/dtheta`，不能只保留一个报告字段。

## 4. 保存 M 诊断与真实风险的分界

原条件矩已经含完整旧路径成本。令 logL 是候选的 reach＋Emit log-policy：

\[
c_n^{M}(\theta)=-\tfrac14\log\sum_\gamma
 e^{\log L_{n\gamma}(\theta)}M^0_{n\gamma}-d_n.
\]

再做相同 ContextCE。这里不能重复减 base/setup/copy/emit/refine。若只改变 learned readout 或 heads，而 actor/kernel/physicalstate 不变，则 logL 不变，这个固定 M 诊断对它们的形式导数就是0；它并不说明硬输出风险不变。

目前 native entry 对 `which='external_ce'` 明确拒绝。因此下一资格不得把仅 recursive NDU 的 VJP 标成双目标反传。将来若独立批准 M 的可微模型，正确 moment bar 是 `−global_path_tilt/(4*M)`，还须接该 M 的真实依赖；不能复用 NDU terminal-quality credit。

同 owner 动态根的 nominal16改为静态15，理论矩转换为
`M_static = M_dynamic_root * exp(-4/2000)`。已有计划显式保存一次新的 F64 exp、两行乘法和原 Fraction 费用差；这是**新诊断转换**。它不恢复未记录的旧静态硬评分，也不建立实数 exp 外包。extra d 不在此转换中，仍由 root 单扣。

## 5. 真正硬风险与 NDU 采纳的独立阶段

本节是后续 profile 的要求，不解除当前 `evaluate_actual`／旧 tariff 的保护，也不授权新增生成。

### 5.1 生成与评分的输入时序

候选 owner 必须先由公开输入、已冻结训练资料、明确提案预算得到。每个被比较 mode 使用同一信息集和预定动作／资源合同。先完成完整 cohort 的全部规定生成，保留全部整数 bytes、可见 mask 保持性、来源／owner／路径／费用及失败前缀；只有该集合封存后才能释放相应评分 targets。不能只生成被选像素／文本或只读取获益行。

固定目标律 τ 后，每个终端按原硬评分返回 exact Fraction 联合质量 r；同一 emission 和同一费用下

\[
G^{\rm hard}_{n\gamma}=\sum_z\tau_{nz}r_{n\gamma z},\qquad
M^{\rm hard}_{n\gamma}=\sum_z\tau_{nz}
 e^{-4(r_{n\gamma z}-c^{\rm path}_{n\gamma})}.
\]

四模态是同一个联合 target 律，不拆成四个不相容边缘。单 target 时是这一定义的退化特例。必须使用候选实际质量重新得到 G/M；旧 M 或连续 G 的新值不能代替它们。

`CE_hard` 使用真实已声明的路由／事件 law 和这些新矩；`J_hard` 使用同一候选状态、ψ、C0、递归费用与 G。完整候选树的低成本 shortcut、未访问分支和有限 target-law 处理必须预先定义，不能采样后改分母或消掉拒绝成本。若将保存 log 词直接作为非归一测度求值，结果只称该原词函数；若要真实概率风险断言，须另有归一化／误差合同，不可静默重归一旧结果。

### 5.2 接受门

基线 B、incumbent、候选列表、mode 集合、固定 δ、源和成本合同必须先固定。训练 checkpoint 与可部署候选分开；任何低于硬风险 B 的恢复进展都不得偷列为部署可行。

一个可直接实施的保守门为：

- 所有生成／评分／原件封口／owner／资源门通过；当前 profile 已明确包含候选的真实额外成本。
- `L(CE_hard(candidate)) >= U(B)`。若 B 被定义为固定保存字阈值，U(B) 就是该精确字；若 B 是历史真实风险函数，使用其有效上界，不把近似 F64 返回当它的精确值。
- 若本轮要求 NDU 严格改进，`L(J_hard(candidate)) >= U(J_hard(incumbent))+delta_N`；若还要求 CE 不降，另检 `L(CE_hard(candidate)) >= U(CE_hard(incumbent))`。
- 区间相交、缺值、失败或超预算均保留 incumbent 并报告“未证”，不能判原优化问题不可行。使用普通 F64 完成原门时，可准确称数值接受；不得把它升级为实数风险证书。

所有同 owner 的 static／dynamic 强对照必须以同信息、同成本语义实际评估后才比较。免费离线固定 mode 与付费 input router 是不同合同。只有经过原 mode 门且 CE 可行的有限菜单可按预定目标和 tie 顺序选；通过读出导数不使任何新增 mode 自动可用。原 fee 变化时，旧 B 也不自动迁移。

### 5.3 连续资格何时能够帮助硬采纳

没有误差合同，`J_cont` 增加对硬质量／风险不提供任何保证。最小反例是单一量化输出在同一个 round 格内部改变 soft 值：连续仿射 G 增加，整数输出和真实质量完全不变；越过另一侧边界也可能使真实质量下降。

如果以后对每个候选 θ 的**同一实际树**，能由完整已生成硬结果证明所有终端
`|G_cont(theta)-G_hard(theta)|<=epsilon`，且两次递归使用相同状态／law／ψ／费用、共同 C0 单调盒与 `L<=20/21`，则

\[
|J_{\rm cont}(\theta)-J_{\rm hard}(\theta)|\le\epsilon.
\]

证明：depth2误差至多 ε；每个 refine 条误差至多 L 乘子误差，而同节点 Emit 仍有 ε，因此节点误差递推是 `max(epsilon,L*child_error)`；动作／context CE 对 sup 范数1-Lipschitz。故各层上界 ε。**不能误写成 L²ε**，因为根可立即 Emit。若两 endpoint 的误差上界为 ε0、ε1，则连续增益严格大于 ε0+ε1+δ 才推出硬 NDU 增益大于 δ；root fee 的独立差额误差须另加。现有 Pure8／5树资格没有提供这样的 ε。

同理，只有由当前终端净收益构造的真实同 law 指数矩才能用 CE 的1-Lipschitz性建立风险界。固定旧 M 与新 G 没有这种一致关系。硬风险接受因此保持独立，不能从该连续资格或未来有偏 Gaussian proposal 省略。

## 6. 可复用最小接口与禁止的隐式动作

建议下一包的接口是数据／引用分层，复用现有函数而不再造 driver：

| 接口角色 | 输入与返回 | 最小强制条件 |
|---|---|---|
| anchor admission | 来源绑定、theta_star基树、原G/M、固定C、费用合同 → immutable anchor record | 完整词／path／N2／owner 校验；生成一次，无 target 或新模型隐式调用。 |
| continuous leaf inputs | 实际候选tree＋anchor → `gross_cont`, `M0` | 21叶、同layout、G盒、M正；不修改 anchor。对应原 `extension`。 |
| continuous objective | 上述 inputs＋已核nativeadapter → 原 `Objective` | 原 `_evaluate`，只 `FIXTURE`／`native_profile=True`；完整 actual request/return。 |
| continuous bars | 原 `cotangents(recursive_ndu)`＋固定C → head/state/actor/kernel/fee bars | 原 `attach_leaf_bars`恰一次，再原 learned adjoint恰一次。 |
| diagnostic report | obj.values、logmass、M、原费用＋extra → 独立 root／tilt／fee checks | 不调新C0；不将 M 诊断标 hard。 |
| later hard adoption | 新成功生成与评分原件、source/owner/完整cohort、预算、B／incumbent、有限菜单 → accepted/rejected/unproven | 另批准硬 profile；不从当前 continuous object 推造真实输出或评分。 |

实现不需要改 Pure8 数值源或重新跑局部资格；需要完整图的实际来源绑定、唯一 anchor 与 22块链检查，以及将“连续资格成功”和“硬风险可采纳”保持为两个不同返回类型。
