# 真实共享 W → 四原子联合 law → initial G+ 的固定集成合同

状态：仅合同和源码映射；没有实现或执行本 profile。父包 W v1r2、d2be、64c 均保持原字。本合同没有可派发 normal；新实际、资源准入和 root review 均为 null / false。

## 1. 本次固定什么

新 profile 为 `ndu.encoder-shared-W.joint-TA.initial-Gplus.max2.v1`。首个连通版本只训练实际共享投影 W，固定所有 tower、input / initial / body / kernel / readout / actuator 参数、94 词 head、动作分配 a=1/2、风险偏好及费用规则。它在同一当前 W 和最多两个候选 W 上同时计算两个目标：

- **J**：原 ordinary hard-codec N2 的 paid J，保留 η=4、实际 state-dependent 固定 ψ、原 Stop、四 H、native C0 和全部原费用位置。
- **U**：本合同新增的双输出、两续步、一次 reset、两输入 initial G+ 值。U 是明确的新 profile，既不是旧 J 的别名，也不是已执行 d2be / 64c 的直接实际资格。

候选只有同时满足原 J 严格改善和 U 严格区间改善才有资格被选择。U 不能抵消 J 的下降；原 J 的通过也不能代替 U 的独立通过。两目标都使用同一次候选 W、同一两输入和原 development targets，但分别保留完整图、费用账和值来源。新 U 的 policy 根据完整已评分的硬图选择，是明确的离线训练 / 资格策略；本合同没有一个不读取未来 hard-quality表的部署策略头，不能把此离线选择当作目标不可见的在线推理。

初始绑定固定为父 W 包使用的 B-after 端点：

| 量 | 精确绑定 |
|---|---|
| W | F32，(768,512)，1,572,864 B；SHA256 `3b564a94559705ba73e4e11808e0d4658b21283893f169d9994446e1849d470b` |
| 固定 head | SHA256 `5eeea514760cff24309f93af68295c206f88c897e8f1cb7cd195df3f9a47aae9`；β97=1/16、β105=-1/16，其余94维偏置为0 |
| 两 packet | `d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90`；`3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406` |
| 两候选步长 | 1/512、1/8192；均先从同一当前 W 和同一新组合方向生成，先于任一候选评分 |
| 原输入漂移门 | 每 endpoint 八个实际 unit 向量，共 6,144 个 F32 坐标，沿父包精确 ≤1/1024 门 |
| 固定控制 | 模式 T=0、A=2；mask=5；a=1/2；gains=(1/16,None,1/8,None)，duration=1 |
| 新 joint flow | h=1/4，β=1/2，ρ=1，λ=0，α=1+ρh=5/4 |
| 新 initial risk | h₀=1/2，β₀=1/4，Φ₀=id，c₀=0，额外物理时间=0 |
| 离散边界 | 最多两次 flow、一次 reset；reset 仅在剩余 flow 次数大于零时可用 |
| 新规范现金 | B=1/16；所有扣费为精确 Fraction，先合法性 / 现金检查，后实际分支生成 |

本表完整绑定直接取自父 `source/ow_contract.py`；装配器须比较完整字段，任何文字抄写差异均阻止装配。源映射和 exact-input JSON 保存唯一规范词，不允许“近似相同”身份。

## 2. W 的真实输入路径及所有权

复用 `source/iw_projection.py:forward` 的实际 F32 路径：每个已准入 H/mask 产生 Linear → masked Pool → normalization，八个返回各有形状 (1,768)，按原序拼为两个 (1,4,768) embedding，并按原算法逐词精确提升为 F64。每个 ticket 绑定同一实际 W、两 packet、原 F hidden/mask、source、normal、row 和 endpoint；不能把旧 W 下的 embedding 或旧 bar 当作新端点。

逻辑endpoint与原projection调用域显式映射如下，不能把`trial0`直接传给只接受`current/trial`的原接口：

| 新逻辑 endpoint | 原 `iteration` | 原 `endpoint` |
|---|---:|---|
| current | 0 | current |
| trial0 | 0 | trial |
| trial1 | 1 | trial |

每个 endpoint 只做一次八 Linear / 八 Pool。由此得到的两个实际 embedding 同时输入：

1. 原 ordinary N2 图：复用父 `ow_endpoint.run` 的数学主体。
2. 新 joint 图：每 row 一次 `modal_execution.prepare_root` 和一次 `common_static`；随后全部 flow / reset 消费实际当前 parent。

两图的 root / common 数值应相同，但使用独立 tape / context 生命周期。必须逐字核 input embedding、初始 root400、四 raw / output 和 cache words 相等；不能把一个 one-use tape 供两图各自消费。joint reset 指回 joint 图自己的首个 root，不指回 old N2 图的已消费 tape。

本版本不反传 tower。W 的梯度边界是八个实际 unit F32；只要 input / initial 的 embedding 返回确实闭合，完整 root400 的反向可回到 W。固定参数也必须传递中间 cotangent，不能以“固定”之名断开输入路径。

## 3. 两 kernel 如何定义真正的共同事件

在每个当前 joint parent，调用原 actor 得到同一组 15 个可见 feature words：8 boundary + 5 encoded + 两个原 reference-clock 字段。`FrozenInnovationKernel.evaluate(features,1)` 给 T 的实际 p⁺，`evaluate(features,2)` 给 A 的实际 p⁺。两次返回保留 owner / action / raw / probability 的完整原件，分别记为 u、v。数值域是原 [1/16,15/16]；不得以旧 root 的 p 替代 depth1 当前 p。

把这两个实际 F64 返回词精确解释为有理数，固定 κ=-1/2，令

\[
D=u(1-u)v(1-v),\qquad c=\kappa D.
\]

四原子的唯一顺序为 (--,-+,+-,++)，其中第一个符号属于 T，第二个属于 A：

\[
\begin{aligned}
p_{--}&=(1-u)(1-v)+c, &p_{-+}&=(1-u)v-c,\\
p_{+-}&=u(1-v)-c, &p_{++}&=uv+c.
\end{aligned}
\]

每个原子必须真实生成自己的共同物理 child。归一化、边际与相关性直接由这张表定义，不能由两个 PRNG 使用同一个 seed 名称推断。第一版完整枚举四原子，不采样、不使用随机词，不对部署采样频率作声明。

对 u,v∈(0,1)，准确可行区间为

\[
-\frac{\min((1-u)(1-v),uv)}D\le\kappa\le
\frac{\min((1-u)v,u(1-v))}D.
\]

闭区间只保证非负；严格内部保证全支持。在本原概率盒中，所有点共用的可行区间为 [-256/225,256/225]。固定 -1/2 在其严格内部；四 p 均至少 1/512，和精确为 1，T / A 的加号边际分别精确为 u / v。Bernoulli 指示量的协方差为 c，Pearson 相关系数为 κ√D，κ 本身不是相关系数。

## 4. 一个 joint flow 的实际 physical / raw / output 路径

对每个符号对 ε=(εT,εA)，从同一当前 parent 的实际 physical state 复制四组 F64 state arrays。以同一当前 encoded 及固定 owner.drive_raw 调用原 `_drive` 两次：

\[
d_T=\operatorname{drive}(encoded,drive\_raw,T,\varepsilon_T),\quad
d_A=\operatorname{drive}(encoded,drive\_raw,A,\varepsilon_A).
\]

新的 held input 明确采用固定 a=1/2，按固定逐坐标算序计算两个乘积后相加：

\[
d=\operatorname{RN}_{64}(\operatorname{RN}_{64}(d_T/2)+\operatorname{RN}_{64}(d_A/2)).
\]

随后对同一当前 state 做原 q.step 16 次；保留全 trace、每一步输入、始末 state、source identity、parent / predecessor 和 kernel 返回。末 state 重新 compose cache；四个旧 raw/output 先按原对象继承，再用原 `ActiveStep.forward(mask=5, gains=(1/16,None,1/8,None), duration=1,...)` 同时更新 T、A。两个候选均从这个同一 cache 生成。I、V 未选数组必须按原 alias 合同继承；selected raw 与 output 是不同语义，不可反解 tanh 或互相替换。

这不是两个旧单分支结果的均值：q.step、candidate 和 readout 非线性，必须对新的 held input 真实生成一个共同 state。既有 `gc_forward.physical_child` 固定 depth0 / 单 mode / root.state，不能把新字段塞进去便宣称支持当前 joint parent。新增 `jw_physics.py` 和 `jw_current.py` 应使用原 primitives，但有新显式联合身份和验算合同。原 `gain_parent.validate` 的 raw/cache/typed StateWords 门继续使用。

三个时钟分开记录：16 个 q.DT=0.0125 的物理步累计 0.2；G+ 的 h=0.25；ActiveStep 的 duration=1。不得互称相同时间。actor 的 reference-clock 继续使用 `core.remaining(depth)/CAP`；真实现金 b 单独入合法动作与费用账，不能替换原 reference-clock。

每次候选 / actor / kernel / physical / reverse 前必须设置真实 row / packet / mode 或显式新 joint context。原 retention `_stencil` 仅接受声明的原 row / mode；不能靠标签包含 T/A 推断上下文。所有 phase 满足原 `[a-z0-9_]{1,64}`；新联合 context 必须作为新增数据域独立审定，不放宽原校验。

## 5. 完整节点、Stop 与 reset

节点最少包含

\[
(row,W\_id,origin\_root,t,k,b,entry\_paid,parent,history).
\]

`parent` 含完整 physical q.State、typed StateWords、四 raw、四 output、composed cache、packet / owner / W / endpoint / predecessor / ACK。t 是剩余 flow 数（初值2），k 是剩余 reset 数（初值1）。depth=2-t。完整 history 不可仅按 state words 合并，因为相同 physical state 可以有不同 raw/output、预算和 predecessor。

每个已生成节点都通过同一固定 94 词 head 和原 ordinary codec 生成四 payload，包括原 root Stop、depth1 Stop、terminal Stop 和 reset 后 Stop。实际质量定义仍为

\[
H=\tfrac12\left(\tfrac{H_T+H_I+H_A+H_V}{4}+
\min(H_T,H_I,H_A,H_V)\right)\in[0,1].
\]

它是新 joint U 的 terminal quality，不能代替原 J 的 CE / 动态 / ψ 聚合。固定 head 不代表 Stop 在 W 变化后不变；新 W 下所有 Stop 必须重新生成和评分。

reset 只在 t>0、k>0 且现金足够时合法：

- physical state 回到**本 endpoint、此 row、此 W 首次 prepare 的实际 root400**，记录完整 root identity 和其输入 / initial tape；
- cache 从该 root400 重新 compose；
- reset 前的完整 raw/output 原样 carry；不得改为初始 root 的 raw/output，也不得重跑 common4；
- t、depth、entry_paid 和已累计物理流时间不恢复，k 减一、现金扣 reset 费；
- reset physical 边的梯度返回 origin root accumulator；不是 detach / zero，不是跨 W 引用旧 root。

flow 令 t 减一，reset 令 k 减一，故 rank=t+k 严格下降。t=0 只允许 Stop。最大 path 长度有限，不需以范数收缩替代此拓扑事实。

**max2/reset1 中的2是 physical flow horizon，不是已有 BB 的 rank-2。** 本合同每条路径最多两次真实flow / 32个q步，并强制t=0时Stop；已有BB的rank-2折扣问题允许同层无限flow。两者的Bellman边界、值和梯度不相同，本新有限树不是那个无限flow问题的等价实现或已资格截断。若后续要逼近BB，必须另给tail / boundary误差和同目标证明；本合同没有此声明。

## 6. 新 U 的费用、现金与值递推

原 J 所有费用公式 / F64 词 / 位置保持不动。以下只定义新 U 的**规范 tariff**；它不是对硬件 wall / CPU / IO 的估价或已标定成本。

P=1/2000 精确。emit / refine 用原 `mm4_fees.per_row` 返回的精确 Fraction，即原 F64 费用词的精确有理解释；不得擅自换成数学上看似相同的 9P / 18P。

每 row root 前缀一次收费

\[
c_{root}=6P+common+4P=static\_total[15]-emit.
\]

进入 joint 决策图前 b=B-croot，先核 b≥P+emit；不够则该 profile 的现金准入 HOLD，不生成越预算树。t>0 的每个决策先扣 d=P，t=0 则 d=0。设 b′=b-d，候选动作值为：

\[
Q_{stop}=H-emit,
\]

\[
Q_{flow}=\frac{G^+(p,F_{child};1/4,1/2)-(refine+2P)}{5/4}-entry,
\]

\[
Q_{reset}=F_{reset}-P,
\qquad F=Q_{chosen}-d,\qquad V=F_{root}-c_{root}.
\]

这里 entry=P 当且仅当 entry_paid=false，否则0；flow child 的现金为 b′-(refine+2P+entry)，entry_paid 置 true。reset child 的现金为 b′-P，entry_paid 不变。Stop 需 b′≥emit。每个 child 还必须保有它的必要 decision + Stop 余量；不合法动作在任何 dispatch 前排除并保留原因。

`ActiveStep` 原 cash(5)=2P 是 flow 的同一 2P，不可再次加收。调用时传入现金 `b_active=b′-refine-entry`，`paid_prefix=B-b_active`；原返回 `cash_after` 必须等于上述 child b，和完整累计费用账一致。normative flow 费用在递推中只出现一次。原 forward/reverse work counters 另按实际 primitive 预留，不拿规范现金冒充 CPU / IO 预算。

controller P 和 reset P 是此新 profile 的固定假设。源码必须保留 tariff 版本、实际调用数与实际资源观测三栏。offline 为评分而展开全部分支的真实成本不等于所选策略的单路径收费，不能只报被选择路径便隐去完整图生成成本。

## 7. 两输入 initial 权重及 U

令 eᵣ 是 row r 的实际 text unit 在 `[0,0,0]` 的 F64 提升词。采用全实数有界函数 s(e)=e/(1+e²)，不假设舍入后的 unit 坐标严格小于1。

\[
\nu_0=\tfrac12+\frac{s(e_0)-s(e_1)}8,\qquad
\nu_1=1-\nu_0.
\]

ν₀、ν₁∈[3/8,5/8]，精确和为1；计算从实际 word 的有理解释开始，公式、两个 e 来源和全部中间有理数都保存。它是固定公式定义、随 W 改变的**两个已观察输入的参考分布**，不是数据总体频率、未来真实分布或固定语义价值锚。

\[
U(W)=G^+(\nu(W),(V_0(W),V_1(W));h_0=1/2,\beta_0=1/4).
\]

没有额外初始物理时间和初始费。initial h₀ 与 flow h 分开。原 d2be `same_probability` / `initial_endpoint` 明确要求四项、特定值盒；本二项实际范围必须有新 `jw_risk.py`，不复制两项来凑四项，也不删除父域断言假装复用。64c 也有固定 h / β / synthetic state 范围；这里只继承已读公式与证明结构，不继承其实际范围资格。

## 8. 两个来源独立的验收门

每 endpoint 的顺序为：

1. 一次 actual shared-W projection；核6144词输入和全票据。
2. joint 图完整无 target 正文生成、所有 Stop payload、完整 typed readback sidecar / ACK / seal。
3. 调用原 ordinary endpoint 生成18节点72payload；原 seal / 完整读回照旧。一个新 `JointTargetFence` 在转发原 `Targets.release` 前，额外核同 endpoint 的 joint seal 已经完整；原调用方读取的 `value_digest` 和最终 `record()` 都转发原 cache，不造第二份 target身份。
4. 原 old J 按原源码评分、native C0 和当前反向；joint 用同一 target cache 的原硬评分规则独立评分及 U。
5. 目标 cache 原请求次数仍最多3；joint 不第二次 release，不解码新 targets。原3 exports / previous exposure声明保留。历史 development exposure 不被新 seal 抹掉。

联合生成没有 target 正文入参；seal之前的可见输入只有原 packet / mask / W / 固定模型 / 已声明控制。current 评分后的训练方向当然可依赖已授权 target 质量，不能额外声称统计盲测。

当前 endpoint 重新复现父 B-after 五词和全部18输出，用于精确起点回归。跨 W 候选不强制这些词不变；必须生成完整新原件再评分。joint 当前没有旧 actual U 可照抄，其 fresh U₀ 为新参考。

候选 τ 的普通 J 使用保存 F64 值的精确有理差 ΔJ。U 使用保守区间：若 [L₀,U₀] 和 [Lτ,Uτ] 是两个 actual joint图的有效值区间，仅 Lτ-U₀>0 才通过严格 U 门。有限精度不分离记 HOLD / unknown；不提高精度重试、换步长或宣称下降。两门同时通过的候选中，按原 ΔJ 最大选择；相等按预注册步长顺序。无候选通过则 current；选择不等于 owner adoption / journal commit。

## 9. 梯度边界和两次真实候选

当前两图完成后，定义两个条件代理：

- 原 J 的真实保存图返回的 `g_J`；保留其 original hard provider derivative=None 和状态 / ψ / C0 的原路径；
- 新 U 在当前 hard-quality 全表和当前已保存离散 policy 固定时的 `g_U`；联合概率、physical state、encoded、reset 指回 origin 和 ν 仍随 W 变，不被冻结。

组合方向固定为 `g_J+g_U`，没有自适应权重或尝试后换权。它是新 schema `ordinary_J_plus_joint_U_conditional`，不能写进旧 `column='J'` 字段蒙混原 projection/proposal 校验。先在 F64 中按固定序把两个完整 embedding bars 相加，再每 unit 一次 RN32，最后对同一 live shared-W projection 做**一次** Torch VJP。两个原始 embedding bars 和组合 bar 都保存；不能把两次独立 RN32 的 W 梯度相加冒作相同算序。

新 proposal 小模块只改变 seed ABI 和相应标签，保留父 normalized dyadic20、两步长、RN64→RN32 词落点、6144输入漂移和精确 saved word dot 结构。代理词点积为正只说明所记录代理方向的机器位移性质，不保证真实 hard J 或 U 改善。所有候选必须做步骤8的完整硬端点评分。

hard codec、离散 policy 选择和 IEEE round 都不被偷偷微分。本具体联合 profile 的 kernel只读state/encoded，held drive只读encoded/固定owner.drive_raw；冻结全部hard quality后，U条件代理对持久raw/output的直接cotangent恒为零。ActiveStep的physical identity边仍要正确传递，实际forward的raw/output仍决定下一次硬端点评分；不能把零栏说成已对codec求导。如果所有访问节点立即Stop，只剩ν的直接路径；两row值相等或该方向的ν切向为零时，连这条路径也为零。必须记录实际退化，不能编造非零 native / state 梯度。实际 trial 仍能因 W 引起的 hard payload / quality改变而改变 U，这只有新端点评分能判定。

## 10. 实现范围与退出条件

最小新增模块、每个原函数的准确 pin / 行位置以及纯类型签名分别在 `IMPLEMENTATION_PLAN.json`、`SOURCE_MAP.json` 和 `INTERFACES.py`。下一实现必须至少闭合：当前 parent 的四 state 域与 cache / carry；两 kernel 边际到四 p；全部112个 joint branch的真实生成；reset 的 origin cotangent；联合目标 release fence；一份 shared-W live projection 的单次 VJP；两个独立硬质量门；完整 saved-only consumer。

新联合风险使用原语推导的 host implementation，当前 Rust C0 是二原子原 J 路径；HIA Q97 selector / 局部8-atom资格也不能替代四原子 full400 反向。新 mixed drive 是否全程满足原 q positivity/CFL、deposition support、finite/domain门，必须由实际返回核验，不能由原单分支成功推定；失败保留而不clip或放宽原门。所有 native proof / root review / actual execution字段在本合同里保持 null。有限计数不是性能保证，新算术与保存资源必须独立冻结后才允许 root 实发。
