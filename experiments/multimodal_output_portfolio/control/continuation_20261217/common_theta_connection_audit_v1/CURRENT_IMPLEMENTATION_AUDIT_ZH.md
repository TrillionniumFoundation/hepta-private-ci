# 共同 θF 后三臂训练与推理比较：现有实现的接线审计

## 1. 结论与当前真实状态

全局递归 NDU 的同参数链已经有可复用实现；三臂实验尚未形成一个可调度的完整执行器。应继续使用已经冻结的 joint F32-primal/F64-adjoint 核、共同梯度收集器、同列基收缩与目标 LP 有理证书，补齐来源准入、三个目标 LP、九个候选的完整生成/冷验/选择，不需要重写递归公式或再造一套独立 toy objective。

本审计读取的最新正式 partial 接受是 ROOT 记录 5bf03036a6a86e4d75a32eeaecf4202a581f443d：quarter 检查点 129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38，79/96，thetaF=null。full93 是未采用的固定提议来源，不是共同可行起点。R4 原执行在 solver 前发生内部有理数编码错误；其修复、focused 回归、v2 路径与 cold 身份补正属于另一条明确保留历史的工作。本稿不据这些实现修复推断任何新质量通过。

已有 F64 功能与独立接收给出了具体实现证据：独立结果 a876c1aba8fb3a95ab080331bcc183f6196f40c9 完整读取 16 个前向容器、58,365,696 字节，确认原 F32 前向词不变，并接收原 216 方向、960 actor、24 根值检查全部通过，480 个导出词及 72 个 contrast 关系通过。这支持该已声明连续 lift 的数值实现；其他 15 个参数梯度块的完整数组没有被独立重算，不能写成所有 VJP 数学正确性或硬映射可微性的证明，更不能写成已优化 NDU 或取得 θF。

因此要分清三种状态：

1. **已实现且有实际功能证据：** joint 构图、完整共享参数 F64 伴随、下游递归伴随接口及原硬输出评估器。
2. **已冻结静态函数、尚未作为共同 θF 实验执行：** 72 梯度 collector、共同 48 列上的 144 目标收缩、三目标 LP 有理证书。
3. **实际启动仍阻塞：** 没有共同 θF；没有完整三臂 driver、目标 LP numerical adapter、九候选 cold/选择器与具体总预算。现有接口还限定公共别名拓扑，不能宣称适用于任意未来 θF。

本包没有科学 INPUT、H 请求或启动权限。它核定复用边界与最小剩余实现，不改变任何已冻结 R4 对象、原 κ、保护块、训练/评估划分或控制组。

## 2. 原合同究竟比较什么

固定模态编号为 0=text、1=image、2=audio、3=video。每个 terminal 含完整四模态输出；policy 选择 STOP 或下一次 refine 的动作，最大两次 refine，并不是随机只返回一种模态。原终端联合质量是
`g(q)=sum(q)/8+min(q)/2`，
实际净收益采用原 Q32 量化的联合质量减一次 terminal fee。不能把四个独立质量均值、H/S、通过门数，或未扣同一费用的值改名为这个目标。

已有共同计划 7b345ebe6b0d081e8d45991821e17e2fadb02142 的三角色是：

| 角色 | 同一 θF 上的提议目标 | 合法候选中的实际选择 |
|---|---|---|
| mean | 同一联合净收益 surrogate 的均值 | 最大实际 mean |
| ndu | 同一联合净收益上的全局递归 implicit NDU | 最大预先固定 primary NDU |
| resource | mean(19/64−fee) | 最小实际 expected fee |

primary law/profile 已固定为 legacy_hamilton16 / implicit_cubic_q8over9；原核为 F(u)=9u/8+u³/64、α=1/4。全部三 law 和三 profile 仍应完整报告；不能在看到结果后挑最有利的 law/profile。

“公平预算”在这个合同中首先指相同数据、候选数、搜索设置、可变参数、总半径与实际评估工作量。resource 角色是一个明确的资源目标控制组，并不自动证明三组的实际期望费用相等，也不是同时分配多个输出资源份额 w 的已实现算法。若要进一步做相同期望费用的干预或并行资源分配，需要独立定义新语义与约束，不能悄悄插进现有三臂。T 的独立语义干预稿可负责该问题，不应与本次接线审计混为已有实现。

## 3. 真实 producer→consumer 链

| 当前产物/函数 | 消费者与职责 | 已有实现状态 | 仍须调用者闭合 |
|---|---|---|---|
| ROOT 独立质量/参数/cold/接受原件 | collector.bind_common_seed | 已有严格 shape、96 行顺序和不等式检查 | 从真实原件逐字段规范化并绑定原 κ、完整证据与 checkpoint |
| checkpoint、布局、原 θ0、train packets、8 archives | joint.trainable_model / admit_archive_context | 已有全 16 块、同 seed、原字节准入 | 完整来源闭包、当前公共 cohort 拓扑，不能只信布尔 |
| 已计费 quality graph | joint.build_quality_and_capture | 产生质量张量及 detached soft references | 全 cohort canonical alias 准入；references 不额外 forward、不在扰动点重捕 |
| 固定 references | joint.build_objective | 完整 terminal/raw-weight 两通道 | 同 checkpoint、同 references SHA、同实际叶与图索引 |
| terminal/raw-weight tensors | bridge → recursive → joint.objective_vjp | 已有共享参数 F64 伴随 | 每 context 的未平均 VJP 完整保存，外层只平均一次 |
| 48 条 quality VJP | F64 basis/norm 核 | 可复用核函数 | 新 θF 的 radius 适配、投影与所有 2304 新收缩 |
| 同一 B、3 条全局目标梯度 | contract_objectives | 51 条流、144 收缩已有函数 | A、B、seed、scales 与来源矩阵完整绑定 |
| A、signed d、3 个 v | certify_three | exact primal / weak dual 已有函数 | 三次固定 numerical LP、输出准入、cleanup 与原件绑定 |
| 三方向×三 λ | 候选 writer / hard evaluator | 单臂恢复 writer 与硬核可复用 | 新九候选编排、全角色保持、源闭包/预算/失败前缀 |
| 全九份独立 cold receipts | 各角色选择与强 mean 对照 | 只有接口/正文合同 | 实际接收器与选择器，不允许用 warm 布尔替代 |

这张表的“已有”不是端到端运行声明。特别是 certify_three 不是 solver，contract_objectives 不是原生梯度证明，bind_common_seed 不是一份已经存在的 θF 收据。新 driver 必须把表中每一条来源边显式接上。

## 4. 共享参数导数的确切覆盖

recursive_ndu_adjoint.py 的 local_value 对保存 child value x 与未正规化权重 w 计算
R=F^{-1}(μ−αVar)，p=w/Σw。该核返回 child、raw-weight 和 formal logits 的局部导数；DAG evaluate 在同一节点收到多条入边时累加伴随。neural_ndu_bridge.py 把 terminal 与 raw edge 两类输出送入这个核，再把两类输出 cotangent 返回给 joint。

joint_ndu_bundle.py 的 objective_vjp 对全部 16 块共享参数使用同一图：
terminal 通道覆盖四个 head 的联合质量、固定费用和后续 head；raw-weight 通道覆盖 policy；两者通过真正的 state、transition、head→codec 尺度一致的 anchored feedback→flow→后续 head/policy 链相连。text feedback 项可为零，不能由此删掉 text 动作之后自由 flow、policy 与非文字 head 的导数。相同 public key 的物理 occurrences 先共享实际 canonical 张量，再汇总到同一参数链；不能把 aliases 当独立可训练 actor。

若 U_c 是第 c 个 context 的根值，实际收集语义是先保存每个未平均 ∇θ U_c，再固定顺序 F64 求和并除 8 一次：
∇θ J=(1/8)Σ_c[Σ_ℓ a_cℓ ∂φ_cℓ/∂θ + Σ_e b_ce ∂w_ce/∂θ]。
48 条约束梯度不做这个平均。若改为带全 cohort 虚拟均值根的另一 GraphSpec，根 cotangent 会自带 1/8，不能同时保留外层第二次除法；本冻结 collector 当前没有作这种更改。

当前实现是 **F32 primal / F64 adjoint continuous lift**。真实 F32 运算、round、Q32、fine64 与 Hamilton 映射不是被证明可微的光滑函数。primary 概率代理使用 qH(θF)+qC(θ)−qC(θF)，保证锚点值与硬 legacy 一致，但其变化不是整数 quota 的真实导数。终端同样使用 Q32 锚值加连续质量变化。故必须重新生成每个候选的实际 codec、F32 概率、配额、public partition、四模态质量和递归值；CELL_EXIT/partition change 不能只由代理判断。

共同 collector 直接调用原 joint 的六个 quality 输出。不能未经新合同把 R3 的 fixed_mass legacy quality wrapper 或 R4 的 video-null 稀疏 family 接过来；它们定义了不同的约束代理与方向族。此处需要的是同一 θF、同一声明代理、新 48 条约束 VJP 和所有新 A，再让三个目标共用它们。

### 公共结构的现有限制

collector 显式要求 8 个根 literal 不同、无跨 context child alias，且每 context 的 classes 为 ((0,1),(2,),(3,),(4,),(5,),(6,),(7,))。这些是当前 backend 的实现支持范围，不是原科学问题的新质量门。未来一个通过 96 原门的 θF 若有别的合法公共分区，应报告 UNSUPPORTED_PUBLIC_COHORT，或先另审完整 cohort 构图适配；不能把它改判“没有可行 θF”，也不能强行套用旧 d082 的固定七类。

## 5. 已冻结 common 三组件能直接复用到哪一步

### 5.1 collector 99920a3a…

collect_common_objectives.py 已按当前 tuple16/F64 backend 接口实现 8 个 quality graph、8 个 objective graph、48+24 条完整参数 VJP。每个 quality build 完成一次 soft-reference capture，objective build 复用同一 detached references，没有第三次隐藏 reference forward。完整计数是 1216 head、128 advance、144 policy、1616 captured linear、64 initial adapter linear。

函数校验采集前后 checkpoint 原字相同，四保护块按原 θ0 比较，包含 −0。它写出完整 native vectors、三条均值向量、逐 context 的原件引用与 forward 容器。它接受外部 bounded writer/check，没有 CLI、资源执行器、三臂调度或真正 θF normalizer。因此可以直接复用该函数，不能把现有函数调用签名当作完整可启动包。

### 5.2 contraction c183107e…

contract_objectives 从 48 条 quality 原向量与 3 条已平均目标向量，按 202 个块完整读 51 条流、337,466,184 字节，最后块 3827 words。每列重建顺序与共同基底一致：保护投影→同一全局 dyadic normalization→同一 headroom→同一 basis shift。它形成 3×48=144 个 F64 收缩，不再平均目标。

这里已经核对 native 文件、梯度/scales 身份与流的完整 SHA；但函数前置明确要求 caller 已受理原 2304 A、完整 basis/norm/radius 来源。仅把 basis_report 对象传入，不会自动证明它与真实 θF、原质量图或先前矩阵同源。little-endian、torch 版本和源身份也仍由外层准入。

### 5.3 certificate 6cafc941…

固定问题是 max vᵀc，约束 Ac≥d、||c||₁≤1，其中 d=κ−Q(θF)≤0，保留全部 96 行和全部有符号余量，没有 elastic t。对任何 z≥0，
vᵀc≤(v+Aᵀz)ᵀc−zᵀd≤||v+Aᵀz||∞−zᵀd。
因此 UB 正确；这里 **没有 Σz≤1**，不能把 Phase I elastic dual 的条件复制过来。

源代码以原保存 F64 系数做 exact L1、96 原 d 残差、96 least-upper-F64 dbar 残差、候选 gain 和该 weak bound。数值 adapter 若最小化 −v/ω，质量行写成 −A/s≤−dbar/s，其 marginal y≤0 对应 z_i=ω max(0,−y_i)/s_i。它只给任意合法弱证书，不把求解器 optimal 状态当 exact optimal。三角色总 28,368 个显式有理乘项已固定。

在合格 θF 上 c=0 是表示模型的 exact feasible reference。若 full-step 的 Ac≥d、||c||₁≤1 已 exact 成立，则对于 λ∈[0,1]：
A(λc)=λAc≥λd≥d。
这个线性模型内的缩放可行性来自 d≤0；它不同于恢复阶段正 deficit 下“半步可能提议不足”的情形。但该命题没有越过 F64 direction 构造、F32 写回、codec 和路由重建，不能代替三点真实可行性。若目标 gain 负或 solver 没给有限 candidate，仍要按预先声明零参考和完整固定菜单保留结果。

certificate 只检查 seed 字符串形状和数据内容，不自己证明 d 来自那个 seed 的原 96 真质量，不自己把 v 绑定 contraction 报告。最终 driver/独立 receiver 必须消费完整 seed、A、v、系数、solver 原终态与 source pins，闭合这些来源边。

## 6. 最小剩余源码：不重造已有函数

下列是具体尚未闭合的执行连接，不是请求额外搜索或更多候选。应另建独立共同目标版本，复用固定源；不能把 R4 restoration driver 改名就运行。

### A. 合格 seed 的证据适配与通用 radius

需要一个来源适配器，把未来 ROOT 接受、独立参数/96质量/cold原件规范化成 common-theta-qualified-record.v1。每个 source_field 必须指向已绑定原件的准确字段，原32κ与96 law/context/modality映射逐项相同；checkpoint、布局、参数总半径和全部档案来自同一θF。

现有full F64 norm核8f28ac61…的 remaining_radius 第397–454行仍限定历史d082、endpoints[1]、前代0f54，不能无改动接任意θF。最小改法是单独适配通用“已独立接收的θF对原677d的精确距离”，复用原整数上界/余量证明，继续保留最终实际F32范数检验；不要把R4只选video的null family冒充这个共同full-theta 48列族。

合格θF不必有当前保守三角构造所需的正名义余量。若ceil(1024||θF−θ0||₂)≥127，现构造不能给正ρ，应明确METHOD_HAS_NO_POSITIVE_NOMINAL_ALLOWANCE；这不是原问题不可行或θF不合法。若要另做精确球边界方向，应独立冻结新方法，不能临时扩大半径或把零余量隐藏。

### B. 三个目标 LP 的一个新 adapter

restoration子进程含elastic t、195行及恢复阶段假设；共同目标问题没有t。最小目标adapter使用c=c⁺−c⁻，96个非负变量、96原质量行和1条L1行，三个目标各一次调用。保留零行，signed d和dbar分开，全矩阵小项/缩放记录，完整solver状态、warnings、coef/marginals原件。设置、time/iteration/thread限额对三角色相同；不能为失败角色临时增加调用。

从规范化候选回到保存F64 coefficient后，需要exact L1与原Ac≥d检查，再把numerical marginals送入现有certify_three。来源拼接必须同时绑定共同A、三个v、同一seed和同一B，不能混用上一轮恢复A或别的θ的目标梯度。严格parser只消费规范外部pair；内部整数比直接构造Fraction后再编码，保留R4教训。

若无有限coefficient，原失败必须留存，预定零参考不是“solver成功”。零方向写checkpoint时应直接复制θF原字，包括未更新的−0，不能以add-zero改写。原计划是完整九候选，不能看到逻辑重复后减少实际树数。

### C. 共同 driver 与九候选冻结

driver先运行collector、共同full-theta basis/A和144个v收缩，三个LP全部结束后冻结3个方向、9个完整checkpoint。每一臂从同一θF出发，不顺序用前一臂结果训练后一臂。候选步长同为1、1/2、1/4；不根据H/S、holdout或第一次实际分数改变方向/步长。

候选写回保持四保护块原字、box4、完整F32布局和对原θ0的总半径。所有9个实际树族重新生成完整多模态输出，实际统计全部三law、96κ、域、公共actor关系、Q32净收益和递归NDU；未通过原门者保留失败原因并不参与对应目标选择。不能用已可行seed、正目标梯度或exact linear primal预填实际可行。

### D. 九候选冷验与目标选择

恢复cold源能重建3个候选，但其菜单/硬编码/schema不是9候选目标实验。最小新verifier沿原真实decoder/assessor接收全部9个checkpoint，完成72棵冷树，逐字核archive/assessment/目标值与门，再给覆盖全部角色和λ的完整cold receipt。interface v2已经要求cold receipt显式传入select；不可退回只给一个“已cold”布尔。

选择分别依角色原目标，不能使用恢复H/S排序。seed是每个family的共同基线，输出相同时仍保留逻辑角色。NDU区间重叠应报告NOT_SEPARATED/不能证明唯一优者，保持预定有限精度，不事后无界加精度或私换目标。主NDU对照的强断言是：NDU所选的lower大于所有合法mean-family成员连同seed的primary NDU upper的最大值。不能只挑一个在NDU上较弱的mean点来展示胜利，resource点也不能替代强mean对照。

### E. 实际 assessor 的有限计数作用域

actual_ndu_assessment.py保留历史帽：cohort_assessments≤6、exact_quality_rows≤576、local_evaluations≤4032、inverse_calls≤1440，同时snapshot_count≤80、node_laws≤720。九候选的warm或cold单阶段本身就超过6cohort。不能直接装进九候选单计数器，也不能无限重置计数器规避总预算。

可以设计固定9个局部作用域并在外层累加预先核定的完整工作帽，或另审有限计数适配版本；两者必须公开局部/总计数对应关系、全部固定候选及失败前缀。不能因为“复用old assessor”就漏掉调用预算。

## 7. F64 预算已有确定差额

旧v2 interface的NativeGradient.words_f32le与plan.native_VJP_bytes=238,211,424是更早F32约定。collector已明确输出F64，应另附类型/预算勘误，不回写旧记录或改当前R4。

| 固定项 | 字节 |
|---|---:|
| 72×827123个F64 native词 | 476,422,848 |
| 三条F64 objective average | 19,850,952 |
| 16个原格式forward容器 | 58,365,696 |
| 上述三项 | 554,639,496 |
| 再加三个F64 direction | 19,850,952 |
| 再加九份完整F32 checkpoint | 29,776,428 |
| 五项合计 | 604,266,876 |

三项已比旧512MiB帽大17,768,584字节；五项大67,395,964字节。尚未计入新媒体、归档、JSON、solver/certificate、冷验产物和运输副本。若未来选择明确的去重复存储，须另冻结逻辑完整回读合同；不能偷偷丢24条native objective或只留摘要来满足旧帽。

旧common plan的CPU/wall/memory/aggregateoutput是null，本来就不是可执行预算。本审计不借旧恢复180/240当完成保证。新总菜单至少含：72 native VJP、2448收缩、3次LP、72warm树+72cold树，各5472次head/codec；warm864坐标与cold重算864坐标分开计费，960只是含seed的唯一逻辑质量位置数。所有子进程计入同一外层累计CPU/cgroup，三次LP限额不能在总预算外另算。

总体费用还包括模型导入、基础输入受理、目录读取、完整源/输入前后像、有限publication和失败保全。具体载体与秒数需ROOT在完整driver后冻结，部分旧实测不能证明放大菜单必在任意旧时限完成。

## 8. 训练、推理与运行时接线的边界

目标驱动的单步比较与“已有全局最优共享θ训练系统”是不同结论。最小补全至多形成共同可行seed上的固定三方向、九候选、真实目标比较。若无实际目标改善，应如实输出无改善，不能以恢复H/S下降作NDU训练成功。重复训练轮次需要新合同，当前plan没有授权自动循环。

目标无关的完整输出生成并非空白：neural_media_tree.py的build_tree_text_memory使用model、embedding、mask和public共享关系构造完整四输出树；target在后续evaluate_tree/质量计算才进入。“没有decoder/真正四输出”不是准确缺口。数据入口是固定四组768维embedding与mask；本轮没有基础encoder forward或对基础encoder权重求导，不能把827123参数小模型训练扩大为基础模型端到端训练。

现有离线树穷举与原law评估，还不等于部署时单路径在线策略、统一随机数/停止协议、真实延迟/资源测量，以及研究checkpoint到Rust/MP1的模型加载互操作。此前固定Rust接口审阅记载，MP1消费外部ActionValue和预算/latent，另一个Bellman参考只是有限折扣/奖励/费用聚合；这些消费者不能靠相同“NDU”名称自动接收本研究的Q32、α=1/4、cubic1/64、公共DAG与827123布局。HIA标量逆核的正常验证也只证明其明示数值组件，未证明完整neural模型→MP1→多输出链。

最小推理验证应先在研究实现内：对已冻结推荐checkpoint，使用同一target-free generator按固定law生成/评估完整多输出，报告实际行为与资源，target只用于评价。任何在线critic或ActionValue producer都要标明目标/输入接口/输出单位，不得把已存叶值当部署时可免费获得的未来target。跨runtime适配须另有明确接口/字节/数值合同，不塞进三臂训练结论。

## 9. 已有数学闭环足够支持什么

recursive_ndu_adjoint.Profile.validate的实际范围是0≤α≤1/2，β、cubic、dt非负且有限；children在[0,1]、权重非负且总和正。固定p时CE=μ−αVar对children凹且单调；F(u)=a u+b u³在u≥0递增凸，a=1+dtβ≥1，b=dt·cubic≥0，所以R=F⁻¹(CE)凹且单调。child导数和为1/F′(R)≤1/a，有限DAG误差可按伴随或逐层递推。这些条件与结论已在既有源和T的凹性证明835dd910b0140bd307e30f78c38f5333e9753263中覆盖，本稿不重做HJB/Merton。

几个原目标区别必须保留：

- α=0只消除variance项；b>0时implicit inverse仍有曲率。
- β=0只使a=1；variance和cubic可仍存在。
- α=0且b=0才对children为仿射μ/a；再有a=1才等于未折扣均值。
- 固定p的质量凹性不等于对共享θ凹。policy随θ变化、heads/feedback/flow非线性、min的ties、codec、F32/Q32和公共分区变化均不受简单凹性覆盖。
- 可自由选择节点策略的Bellman oracle与同一共享θ可实现的策略类不同。逐节点最优可能无法由同一16块θ实现；跨action取max不一般保持参数凹性。
- min ties下代码选择的广义梯度/超梯度不是每个扰动方向的真方向导数。有限功能对账与真实硬端点评估仍必要。

这些命题支持局部链式计算、有限误差分析与表示模型证书，没有提供原硬系统全局共同可行性、共享θ全局最优或真实收益必增的定理。

## 10. 精确复用与下一交付顺序

当前应复用joint629c3090+lift6072b107、recursive12d44ff1+bridge9ec11c09、collector99920a3a、contractionc183107e、certificate6cafc941与原model/tree/codec/assessment闭包。旧shared_ndu_step的trainable_checkpoint仍硬绑定677d，propose_fixed_pair仍是旧两臂/F32流程，不能作为共同三臂driver直接启动。

最小后继顺序：

1. 取得真实all96+cold+ROOT θF，准备完整来源规范化、public cohort与通用radius适配。
2. 复用collector与basis核，接同seed/A/B/v原件，冻结F64类型和总工作/产物预算。
3. 实现一个三目标adapter与完整系数/来源/原单位证书接口，保留固定单次调用及失败零参考。
4. 冻结九checkpoint，真实全模态warm+完整cold后按三个原目标选择，报告强mean对照及不可分离区间。
5. 若需部署/在线或跨runtime比较，再按独立接口闭合，不能用训练文件存在推断运行时集成。

这套顺序不要求现在重新收集梯度或打开三臂。可继续静态实现缺失连接，但实际启动仍受θF与完整有限资源合同阻塞。

## 11. 证据与阅读范围

本稿配套READSET.json、REUSE_GRAPH.json、REMAINING_LINKS.json和F64_ACCOUNTING_ERRATA.json给出完整不可变Git针、函数边界及证据层。12件核心/接口源码全文已读，MODEL/TREE本次复核范围与既有peer来源另列，不冒充本次重新全读所有工程文件。P对c183107e与6cafc941的窄独立意见只覆盖这两函数，不扩成整包peer。所有源码未import、compile、执行或AST处理；没有新VJP/LP/codec/H/ref调用。普通JS仅用于原文身份、整数菜单字节数和JSON结构。

本文是已有源码与已接收真实证据上的静态接线审计。旧common计划历史d082/half80状态、原13个F32功能失败、R4原失败、各未知作业均不改写；后续结果只能由其自身正常原件与独立接收给出。
