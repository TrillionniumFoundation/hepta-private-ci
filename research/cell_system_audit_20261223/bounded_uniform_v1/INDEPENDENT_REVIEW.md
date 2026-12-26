# 固定 nuisance bins 的八假设联合矩过滤器：理论审查

本审查读取 uniform_filter_v1、uniform_mixture_v1 的代码／推导及现有 MEM 条件风险定义。没有运行候选，也没有读取 E。以下是新候选的条件性分析，不是已完成的 D 结果、512 步精确后验或生产集成。

## 1. 充分状态的准确范围

**每个 `(hypothesis, bin)` 保存七个联合质量／矩，足以精确闭合一个有限 bin 代理模型，并计算现有两槽二次损失的条件风险。对原连续 shared-nuisance 模型，它通常只是近似充分状态。** 七量也不恢复完整 first/latest 联合分布。

需要沿用精确参考的条件：假设 h 在序列内固定；给定 h 与 nuisance，事件服从声明的 mixed / hold-suffix 法则；传感器只依赖当前事件与 nuisance；合法可见 payload 不携带模型遗漏的事件信息；目标遵循 H/W/R 原语；策略动作不改变该外生生成过程。事件若有额外记忆、regime 会切换、传感器依赖旧目标，或动作影响观测，必须增加相应条件状态，不能自动沿用七量证明。

时间计数也是状态：hold_suffix 在第 1 步采用 mixed 先验，第 2 步起事件为 H。这是潜在模型假设，不能由 evaluator 告知真实 family。

## 2. 无歧义的质量表示与递推

假设 h 的 nuisance 支持为 `[-a_h,a_h]`，固定 bins `B_hb` 完整覆盖支持且互不重叠，宽度 `Δ_hb>0`。建议保存联合质量

\[
u_{hb}=(p,v_f,m_f,s_f,v_l,m_l,s_l)_{hb},
\]

其中 `p=P(h,z∈B|history)`，例如 `m_f=E[1_{h,z∈B} I_f V_f|history]`，`s_f=E[1_{h,z∈B}(I_fV_f)^2|history]`。若保存密度，积分必须乘 bin 宽度；不同 profile 的支持宽度不同，混淆密度与质量会改变模型后验。

真实 Uniform/Q24 emission 为 `L_he(z;y)`，bin emission 必须是

\[
\bar L_{hbe}(y)=\Delta_{hb}^{-1}\int_{B_{hb}}L_{he}(z;y)dz.
\]

应先把各坐标条件于同一 z 的概率相乘，再积分；`E[∏ L_j]` 一般不等于 `∏ E[L_j]`。不能以中点连续密度替代完整 Q24 观测 bin 的概率。按全部 kink 分段后，各段次数不超过 d；d≤4 时三点 Gauss 在实数算术下可精确积分，但 float64 节点、分段端点和算术仍有数值误差，不能称 Fraction 精确积分。

令 `H=π_H L̄_H,W=π_W L̄_W,R=π_R L̄_R`，当前 payload 为 `x∈[-1,1]`。未归一化更新为

\[
\tilde p=(H+W+R)p,\quad
\tilde v_f=Hv_f+Wp,\quad\tilde v_l=Hv_l+Wp,
\]

\[
\tilde m_f=(H+W)m_f+Wx(p-v_f),\quad
\tilde s_f=(H+W)s_f+Wx^2(p-v_f),
\]

\[
\tilde m_l=Hm_l+Wxp,\quad\tilde s_l=Hs_l+Wx^2p.
\]

联合表示用 `Z=Σ_hb p̃_hb>0` 统一归一化七通道。假设后验是 `Σ_b p_hb`，六个全局矩是相应通道之和。**等价实现**可以先在每个假设内归一化，再以其条件 evidence 更新 log 假设权重；必须保留每个假设自己的目标矩与证据。不能先跨假设合并矩，再更新模型权重。

### 三种时间结构

- **Shared：** 保留各 bin 的七个联合量，固定 bin 标签沿时间保留。
- **IID：** emission 前，对每个 h 重铺 `u_hb^-=[Δ_hb/(2a_h)]Σ_c u_hc`；七通道都重铺，只重置 nuisance，保留该假设的目标边际与质量。
- **HOLD 后缀：** 第 2 步起取 `H=L̄_H,W=R=0`。shared 观测仍可重估旧目标；IID 在该假设内的条件目标矩保持不变，但模型权重变化仍可改变全局矩。

对**单个 IID 假设内部**，完整分区的精确积分求和等于每步完整 Uniform 积分，故条件 evidence 与条件目标矩不受常数投影误差影响。混合中若含 shared 分量，总体模型后验仍受 shared evidence 近似影响。只使用 IID 假设的短测试可以隔离验证这一特例。

## 3. Shared 投影丢失的内容

投影 Π 可以解释为：保留 h、bin 与目标状态的联合分布，再把 nuisance 在自己的 bin 内重新均匀化，并使它在给定 `(h,bin)` 后与目标条件独立。七量递推是这个有限 bin 代理模型的精确矩递推。

原连续 shared 模型不会逐步重新抽取 bin 内 nuisance。初始在 bin 内均匀、固定一条事件分支时，两步真实证据含 `E_B[L1(z)L2(z)]`，投影候选含 `E_B[L1(z)]E_B[L2(z)]`；差是 bin 内协方差。即使每步 emission 积分精确，差也不会自动消失。Uniform emission 的截断支持还可能使投影重新向真实 posterior 已为零的 bin 内子区间分配质量。

七量足够处理现有 separable 二次风险及 H/W/R 递推。若引入 first/latest 交叉损失、分位数／尾风险、依赖完整数值分布的目标或额外隐状态，需要相应交叉矩或更丰富后验。有限时域策略是否闭合还须连同未来观测模型、own-state 与成本证明。

## 4. 必须保持的不变量与失败语义

每个 bin、每个槽 j 必须满足

\[
p\ge0,\quad 0\le v_j\le p,\quad
0\le s_j\le v_j,\quad |m_j|\le v_j,\quad m_j^2\le v_js_j.
\]

`p=0` 时六矩均为零；联合总质量为 1，或各假设条件质量为 1 且外层权重和为 1。由相同空态开始、两槽同步 WRITE/RESET，另有 `v_f=v_l`，应逐 bin 保持。合法分布的混合、精确投影与 H/W/R 转移保持这些矩锥约束；任意逐通道裁剪不保证保持它们。

`m` 允许负值，`p/v/s` 不允许；有效零值不是空槽。全部候选与基线应使用同一声明先验、假设集合及信息权限。

必要的数值与接口要求：

1. emission 非负，支持外为零；全部模型零证据时原子拒绝，旧状态不变。
2. 资源上限、非有限数和积分错误不能被吞作零证据。
3. 正常化误差、负数容差、矩锥偏离须显式记录。任何修复应明确规则并计算新增误差，不能修复后仍称原算法精确。
4. emission 的共同正缩放可约去；若不同假设使用不同缩放，必须在 log evidence 中恢复。区分真实零和下溢。
5. 固定 bin 数只证明固定标量数量；Fraction 位数仍可增长。float64 候选须声明实际数组成本、舍入／求和、溢出／下溢行为和 512 步操作账本。
6. 入口只使用当前观测、当前 payload、旧 belief 和合法 own memory；family、真实事件、nuisance、理想记忆和未来观测不进入策略。

## 5. 条件 Bayes 误差传播界

下面是可以成立的条件定理，不表示已为任意 512 步前缀取得有用数值界。

令 `P_t` 为连续模型在完整扩充隐状态 `(h,z,理想 first/latest)` 上的精确后验，`Q_t` 为 bin 内重铺代理模型的概念后验；实现只保存它的七个矩通道。把合法转移、事件与观测更新合并为 Bayes 算子 B_t：

\[
P_t=B_t(P_{t-1}),\qquad Q_t=\Pi B_t(Q_{t-1}).
\]

采用概率 TV 距离 `d_TV(P,Q)=sup_A|P(A)-Q(A)|`。预测 Markov 核与 Π 不增加 TV。若 emission 上界为 `L_t`，精确与代理证据均至少为已证正数 `ζ_t`，Bayes 更新有保守 Lipschitz 常数 `C_t=2L_t/ζ_t`。令 `η_t=d_TV(P_t,ΠP_t)`，数值实现相对理想代理更新的额外 TV 扰动上界为 `ε_t`，则

\[
\delta_t\le\min\{1,C_t\delta_{t-1}+\eta_t+\varepsilon_t\}.
\]

去掉 min 并展开：

\[
\delta_t\le
\Bigl(\prod_{i=1}^t C_i\Bigr)\delta_0+
\sum_{s=1}^t(\eta_s+\varepsilon_s)\prod_{i=s+1}^tC_i.
\]

证明是在 `P_t−ΠB_t(Q_{t-1})` 中插入 `ΠP_t`，使用投影非扩张和 Bayes 归一化界。这些 δ/η 是**目标与 nuisance 联合误差**；nuisance 边缘 TV 或六个边缘矩误差不能替代联合 TV。数值状态还必须能解释为合法分布，才能使用这个完整后验论证。

Uniform likelihood 可以为零，没有一般的正下界；shared 模型也没有自动遗忘的 mixing 保证。C_t 可大于 1，乘积可能很快失去信息。因此不能宣称不随时长增长的误差或“Bayes 会自动纠正投影”。

## 6. 对实际七通道的误差界

不保存完整目标分布时，可直接比较七个联合矩密度。定义

\[
e_t=\sum_{h,k=0}^6\int|u_{h,k,t}-\hat u_{h,k,t}|dz,\qquad
\eta_t^{(7)}=\sum_{h,k}\int|u_{h,k,t}-\Pi u_{h,k,t}|dz.
\]

这里 bin 质量须先除以宽度；每假设归一化的实现还须乘回其外层权重，才是共同的联合表示。令本步线性未归一化矩阵为 `M_h(z,x)`，取

\[
a_t=\sup_{h,z}\|M_h(z,x)\|_1,\qquad b_t=\sup_{h,z}(H+W+R).
\]

按第 2 节逐列取绝对值和，在 `|x|≤1` 时有 `a_t≤7b_t`；合法七通道归一化状态的总 L1 范数不超过 7。若两个证据均至少为 `ζ_t>0`，则有保守递推

\[
e_t\le\eta_t^{(7)}+\frac{a_t+7b_t}{\zeta_t}e_{t-1}+\epsilon_t^{(7)}
\le\eta_t^{(7)}+\frac{14b_t}{\zeta_t}e_{t-1}+\epsilon_t^{(7)}.
\]

归一化部分使用 `|Z−Ẑ|≤b_t e_{t-1}`；IID 重铺和 Π 在通道 L1 范数下也非扩张。此界约束六个全局矩误差，但十分保守。float64 实现的 `ε_t^(7)` 要另证，不能直接填为一个机器 epsilon。

若真实通道在 bin 上有界变差，常数均值投影满足

\[
\int_B|f-\bar f_B|\le |B|\operatorname{Var}_B(f),
\]

故 `η_t^(7)≤Δ_max Σ_hk Var(u_hk,t)`。这支持对固定有限正证据历史、受控数值误差做网格细化一致性研究；不提供无正则性常数的统一 512 步速率。真实 posterior 可能随时间集中于很窄区域。

Q24 单坐标 likelihood 的边缘斜坡宽度约为 `1/Q`；按通常峰值缩放后斜率可随 Q 增长。精确积分解决斜坡积分值，不能恢复已被删除的 posterior 与斜坡相关性。固定粗 bins 的“所有前缀小误差”必须有额外条件／证据。

## 7. 当前风险、动作间隔与条件 regret

固定相同的当前 own memory、payload 与三个合法动作。若每槽真实／近似后验矩差分别有界为 `d_vj,d_mj,d_sj`，现有风险公式给出

\[
|R(a)-\hat R(a)|\le\epsilon_R=
\frac1{10}\sum_{j=f,l}(d_{v_j}+2d_{m_j}+d_{s_j}),
\]

再加实际风险算术与成本实现误差。成本相同且精确时，不另加过滤误差。

所有动作共享 `(s_f+s_l)/10`，故动作排序可用更小的

\[
\epsilon_{\mathrm{rank}}=\frac1{10}\sum_{j=f,l}(d_{v_j}+2d_{m_j})
\]

加动作相关算术误差。若近似最优与次优风险 gap **严格大于** `2ε_rank`，近似选择也是精确后验的唯一最优动作；否则只是“此界无法认证”，既不代表动作错误，也不代表一致。

若 `â=argmin R̂`，相同 visited own state 下的当前条件 Bayes regret 满足

\[
R(\hat a)-\min_aR(a)\le2\epsilon_{\mathrm{rank}}.
\]

过去动作可能让两策略 own memory 分叉；不能直接相加这些界就声称得到最优有限时域策略 regret。长期控制还需处理 own-state 转移和 continuation value；当前风险最小不证明总损失最小。

## 8. 8 步精确参考与 512 步开发 D 的比较边界

**短前缀资格：** 相同先验、假设、观测、payload 与时钟，逐前缀比较 evidence、profile 后验、事件概率、六矩、三动作风险及 gap。覆盖 shared 模糊观测、合法零、重置、Q24 支持边缘、HOLD 后缀、零证据拒绝和仅 IID 假设特例；保存全部失败、守恒偏差与成本，不能只选动作一致的例子。

**长序列 D：** 完整运行 512 步，评估实际任务损失、own-state 路径、失败率、资源和同信息强基线。隐藏标签只由 evaluator 在策略完成后使用。强基线应得到相同声明分布、模型集合、own memory 与 payload；同预算上限之外，另报实际成本。

8 步 exact 只能认证原历史的前 8 步。将 512 步切成从先验重启的 64 个 8 步窗口不构成原序列 exact posterior。以 bounded state 初始化精确短窗口，可检查局部更新，却继承了初始近似。两个粗细网格相近也只是诊断，不能单独替代真误差界。

若用 D 决定 bin 数、精度、门槛或模型集合，那属于开发选择；之后固定候选与预算才可能使用新的 E。本审查与下一步对照均应标开发 D，不触及既有或未来 E。

## 9. 允许的成果表述

可以报告固定状态规模的八假设联合矩候选、代理模型内精确闭合、指定损失风险公式、以上条件定理，以及实际完成后的短前缀数值误差和长 D 结果。

不能据此报告原 continuous shared 模型的 512 步精确后验、所有 Q24 历史的统一小误差、完整 memory posterior、全时域 Bayes 最优、自动优于强基线、原生 HIA 性能、独立 E 泛化、RSI 或生产接入完成。

## 来源与审查范围

本地前缀为 `/workspace/scratch/fcf2ff80ef6d/cell-latest/research/cell_system_audit_20261222/state_risk_v1/`。读取 `uniform_filter_v1/{quantized_filter.py,DERIVATION_ZH.md}`、`uniform_mixture_v1/{mixture_filter.py,DERIVATION_ZH.md}`、`DERIVATION_ZH.md`、`belief_kernel.py` 的当前风险定义。没有读取 E，也没有运行任何实验。

## 10. bounded_filter.py 只读一致性复核

读取文件：`/workspace/scratch/fcf2ff80ef6d/cell-latest/research/cell_system_audit_20261223/bounded_uniform_v1/bounded_filter.py`。

本次读取 SHA-256：`259ef2458ad444236c79cc23670a8c437ee5ba324b6fc170a54df344e739ab0b`。未运行脚本或测试；结论仅绑定该文件身份。

**静态结论：未发现阻断开发 D 的递推／积分公式错误。** 以下对应关系正确：

- `_emission` 合并所有事件、坐标的真实 kink 与 bin 边界，在分段上对联合乘积做三点 Gauss；没有把各坐标先积分再相乘。
- 在 word 坐标中积分，并把单坐标 overlap 除以物理 `2b`，得到的是 `Q·L_j`；联合结果为 `Q^d` 倍 bin emission。所有假设共享 Q 与 d，因此该缩放不改变后验；返回 log evidence 减去 `d log Q` 正确。
- 每个 h 的质量在内部归一化；条件 evidence 加入 log weight，再做跨模型 log-sum-exp，等价于一次全局归一化。
- 七通道与第 2 节公式一致，IID 重铺保留该假设六矩，hold_suffix 的时间判断正确。输出的目标矩使用更新后的模型权重。
- state_bytes 的公式正确计数 float64 mass、log_weight 数组与一个八字节步数；文档明确不含 Python 对象、模型常数及临时 workspace，因此不能把它当总峰值内存。

需要在资格／结果解释中保留的三项边界：

1. **输入 State 校验只覆盖 shape、finite 与时间，没有检查矩锥、非负质量、归一化、`v_f=v_l`，也没有绑定模型／bin 配置身份。** 自己从 initial_state 连续生成状态的 D 路径可以继续；不能称任意传入状态已获合法性或冷恢复／跨配置兼容资格。若测试或存储层接收外部 State，应补明确校验。
2. **log 权重保持的是假设级可恢复性，bin 内质量仍是 float64。** 小 bin 质量可不可逆下溢；报告中的 `weights=exp(log_weight)` 也可显示零而内部 log weight 仍有限。当前“零 evidence”异常无法区分模型真正不支持与数值质量丢失，不能据异常文字断言真实连续模型的支持为零。
3. **没有运行时 posterior 误差证书。** 三点 Gauss 的实数多项式精确性不消除 roundoff 或 shared 投影误差；代码没有返回第 5–7 节的 ζ、η、数值 ε 或 certified action gap。外部短前缀对照可以测到误差，不能自动将测到的最大值升级为全 512 步统一界。

这三项是范围／校验完善项，不改变上面在受控状态来源下的公式一致性结论。

## 11. State admission 修复复核与固定 D 准入

根代理提供的新 source SHA-256 为 `76ac65c8929a83cafa2a5a579690a521450d6a863cabfb1c9c397e04234f3470`。本次仅读取该版本新增的 State／初始化／`_validate_state` 逻辑及 step 接入处，没有运行测试、读取 E 或修改候选源码。第 10 节关于原 `259ef...` 的发现保留为历史，不应当作新版本仍缺少这些检查。

**结论：GO——本观察器的数学与 State admission 修复不再阻断按既定 PROTOCOL 执行固定开发 D。** 这是观察器层的执行前结论，不是对尚未审阅的 development.py、云环境、实验结果或生产接口的批准／证明。

修复已静态确认：

- State 带有 `(version, bins, max_steps, hypotheses)` 结构化 contract，step 先检查匹配。固定 declared hypotheses 使用不可变 tuple 和冻结模型内容，能区分同 shape 的不同 profile／参数配置。
- 输入必须为 State，步数在预算内；质量与 log_weight 必须是正确 shape 的 float64 数组；质量 finite，log 权重不得 NaN 或正无穷。
- 要求至少一个 live 分量，指数化权重和接近 1；各 live 假设质量和接近 1，非 live 假设质量接近零；新增 `v_f=v_l` 与两槽矩锥检查。绝对容差明确为 `3e-12`，没有静默 clamp。
- 初始零先验假设不再带非零条件质量，与 non-live 检查一致。step 输出绑定相同 contract，继续以新数组返回。
- 全部数值 evidence 归零时，异常改为 `no representable evidence under declared approximation`，不再把它解释为真实连续模型支持为零。

因此，第 10 节第 1 项所述“缺失配置绑定与完整输入不变量检查”，对本轮受控 D 的用途已闭合。容差 admission 不是严格精确概率证明，也不证明任意外部状态来自合法历史；代码已经明确它不是 persistence codec 或授权前驱证明。第 10 节第 2 项中的 bin 下溢风险及第 3 项中的 posterior 误差证书缺失仍是算法边界，不因 admission 修复而消失。

根代理报告 qualification v3 已完成 128 个 prefix 比较与 12 项拒绝并 PASS，原源及 v1/v2 产物保留；本次未重新执行或独立复核该结果文件。候选 log_evidence 的显式 exact 数值对照正在由根代理补充，**本记录不预先声称其通过**。

development.py 尚由另一代理完成；本审查没有读取它。启动时仍须使用已冻结种子／模型／预算，保持动作完成后再评分的标签边界，并将 NumPy payload 标量显式转成 Python `int`。所有近似误差、失败与实际成本按开发协议保留，scientific E 与 native 调用仍为零。

