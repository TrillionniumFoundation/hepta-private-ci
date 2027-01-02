# 有限坐标 MM 轮询控制器：SOURCE_ONLY

状态：新 7 模块完整源码与固定 23 方法资格定义；本包未 import、未运行候选/资格、未调用模型、H、provider、CI、Rust 或普通 Git ref。旧 local30 的通过仅属于原 adapter，不是本控制器已运行。

## 固定来源与范围

定理：a70bfbcf835f1d94d5bf6cd5845e4a5d57b28aa8，research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/MM_POSITIVE_POLL_STATIONARITY_ZH.md。全文 blob caf6a8fea5291483fdc4d72c6e5aeffc06eee398，17,405 B / 965d6701c7b049db4b802821fa440669b548d80269486bf66bedf13c7280a326；已由固定 commit fetch_file 与 blob 原字互核。

直接调用已审 V2 cell_global_mm_adapter.compare_declared_policies。cell_terminal_law、cell_global_mm_adapter、mm_acceptance、joint_moment_state 四源逐字不变；未复制 G、moment reduction、root enclosure 或 MM kernel。原 Work 的 256-bit / 8192 门保持。

这是单一有限轮询状态控制器，不派模型、不自动迭代、不实现真实 owner。数值成功先为 ACCEPT_READY。只有显式实际 Owner port 完成原 CAS 且验证原读回、全部身份对上，才转 ACCEPTED。默认 Boundary/Owner 不提供任何这种能力。资格里的 SyntheticBoundary/MemoryOwner 仅是明确的测试替身；其内存 CAS 结果不得称为物理激活。

快照字段 owner_port_supplied 只报告是否已关联 Owner 端口对象；physical_owner_verified 在所有状态下均为 False。端口非空、COMMITTED 返回或 ACCEPTED 状态都不自动证明物理 owner。真实 owner 的真实性及授权仍由外部实际接合另证；本模块不出具该验证结论，内存 owner 资格也保持同一字段声明。

每个 CoordinatePoll 实例只接受串行调用：上一次公有方法返回或抛出后才可调用下一次。Boundary、Owner 和 sink 外部回调不得重入同一实例，包括只读 snapshot。这是调用前件；实现不提供并发安全保证，本次不新增锁、重入检测或算法范围。

## 冻结与固定菜单

1 <= r <= 8 是新控制器参考 profile；它不是现有 cost-vector 维数或全模型参数维数的推断。菜单固定为 +e0, -e0, +e1, -e1, ...；不允许 caller 跳号、替换方向或略过不可行方向。一次完整失败需 2r 个实际返回。

冻结原 checkpoint 完整声明、坐标映射完整来源、精确坐标、原 FrozenLaw 的 policy/execution/有序输入轴/费用/单位/终值合同/误差声明；beta/delta/eta/scale/root/forcing、alpha/tau/sigma/alpha_min/tolerance 和所有 proof source 也进入完整 preimage。原 Parameters.threshold 必须已经精确等于 tau*alpha^2，控制器不静默替换它。tau>0、alpha>=alpha_min>0、0<sigma<1。

PollRequest.search_cost_scope 只允许 fixed_policy_value_search_costs_separate。每个净终值中的承诺费用仍由原 law 收取；失败试探和 selector 的搜索费用不得暗中计成零，也不能将“失败保持 checkpoint”解释成整个搜索过程净效用不变。

## 两种证据义务

原 adapter 给的是声明 law 的保守单步下界。它缺少真实参数编辑、整段可行性、预算 reservation、currentness、完整二阶精度和 CAS。新接口明确要求：

- Boundary.admit_poll：只读核完整固定 objective/coverage、参数映射、全方向线段可行性和完整菜单预算来源；禁止模型/求解器执行。
- Boundary.admit_direction：将原 attempt bytes、对应方向、实际 checkpoint/坐标、完整候选执行 law、材料化/误差来源、原 adapter result/journal 全部接合。原 attempt 不能替换成另一个操作。净目标未知费用不准许；quality_only 不会获得净目标含义。
- Boundary.close_unsuccessful：全菜单完成后再次只读核旧 currentness、全方向实际证据和当前预算/来源；陈旧不能作为数学失败。
- Owner.commit_once：现有真实 owner 的原 admission/权限/expected predecessor/CAS/持久化/读回合同；最多一次。
- Owner.observe_original：仅协调同一原 operation 的只读状态，绝不补派 CAS。

Admission/CommitReceipt Python 数据类型本身不是认证机制。完整 bytes 与 digest 仅用于身份绑定。真实 verifier/owner 实现仍缺失；本包不包含一个“把 True 当授权”的默认实现，也不从原 adapter 的 false coverage/cost 字段制造物理事实。

## 下界与二阶误差的机械接合

原 core 返回 surrogate_G_difference=(glo,ghi)、old_gap_upper=Abar0，以及
L_core=glo-error_old-error_new-Abar0。
本后继只允许显式非负 extra_debit=q，并使用 L=L_core-q；数值接纳要求严格 L>tau*alpha^2。不重新计算 G 或根。

原 law 点矩给差值区间。真实 G 误差为两侧点误差时，一个合法保守宽度是
W=(ghi-glo)+2*(error_old+error_new)+q。
这里 2 乘的是点误差和，不能漏掉；不伪造原 adapter 未返回的两个绝对 G 区间。

Accuracy 保存非负 a/B/e/L_grad 及两份完整来源。每个方向另给真实新点 gap 的上界与其完整来源。只有这些来源经实际 Boundary 核验，并且
Abar0 <= a*alpha^2，
Anew_upper <= B*alpha^2，
W <= e*alpha^2，
才有该方向所需二阶精度。源码不自行宣布这些来源真实，也不把新 gap 数字当作来源。

正向 sound lower 可先形成 ACCEPT_READY；缺少用于失败证明的二阶来源不会被误记为失败。若全方向无接纳，则任一缺失来源/上界导致 INCOMPLETE，任一宽度或 gap 未达标导致 NUMERIC_LIMIT，均不缩步。

完整失败后只返回该旧点的条件投影梯度界
r*(tau+a+B+e+L_grad/2)*alpha，
使用保守 mu_lower=1/r<=1/sqrt(r)。它仅涉及所声明正交坐标子空间，不是全 NN 梯度，也不是边界 KKT 结论。所有线段需可行；不把不可行方向当负样本。

## 状态与一次性提交

POLLING -> DIRECTION_READY -> AWAITING_OBSERVATION -> PROCESSING。每步先保存 intent/attempt/input，原 adapter 返回及 journal 在后续接合判断之前保存。

- 非接纳合法返回继续固定菜单。
- 正向结果为 ACCEPT_READY；旧 checkpoint 不变。
- 完整合法非接纳菜单，二阶来源和 fresh currentness 通过，才 COMPLETE_UNSUCCESSFUL；输出 alpha_next=sigma*alpha。
- 若下一步低于预先声明 alpha_min，仍保留本次完成失败的旧点界，但 alpha_next=None、continuation=NUMERIC_LIMIT，不声称任意精度渐近。
- UNKNOWN/INCOMPLETE/NUMERIC_LIMIT/BUDGET_LIMIT/INFEASIBLE/STALE/CANCELLED/REFUSED/ERROR 不产生失败缩步。
- CAS intent 必须先留存。调用前置 COMMIT_UNKNOWN；原返回未知、异常或返回留证失败都不能触发第二次 commit。只有原只读 reconciliation 可继续。
- COMMITTED 原 receipt 的 operation、old/candidate checkpoint、candidate policy 和完整读回必须一致，才 ACCEPTED；成功后下轮建议保持 alpha，没有旧失败界迁移到新点。

实际编辑必须精确等于 x+alpha*d；本版本拒绝舍入别名或任意近似编辑。尚未实现定理中的 O(alpha^2) 参数舍入桥。固定 FP32/FP64、固定 u64、lambda [1,64] 与原 bit/op 门仍是实际边界；任何未来放宽需独立版本与证明。

## 留证与资格

poll_trace.py 给逐事件精确有界编码，Fraction、原声明 bytes、binary64、显式 dataclass/enum 都有类型。原 result/journal 在断言和状态提交之前进入 live step，随后要求 caller 的 append_once create-only 持久化。原数学异常重抛，错误留证失败进入 secondary，不覆盖 first。留证失败锁存；pending 原对象和已成功前缀保留，不承诺失败事件已全部落盘。

固定资格为 23 方法、33 次 controller 构造尝试、48 次原 adapter 进入的计划；其中 45 core 完整返回、1 unknown hold、2原 adapter 拒绝。5 次 CAS 与1次只读协调均为明确的内存 owner 测试替身，0物理 CAS。全部仍 UNRUN。测试包含定理的非接触旧锚反例、严格等号、完整 r=8 的16方向、缺失/宽误差、真实 adapter 拒绝、实际坐标别名、原 attempt 绑定、迟发 stale、CAS 后 unknown、留证四处失败与双错首错保留。

## 审阅/落地单元

A：poll_protocol + poll_trace + poll_plan，398新增行。
B：poll_evidence + coordinate_poll，356新增行。
C：poll_fixture_support + test_coordinate_poll，385新增行。
三项均独立小于500行；A依赖原四数学源，B依赖A，C最后给完整有限资格。不得将未执行菜单标 PASS。物理正常 owner/运行资源/实际请求另审；本包不发起执行或修改普通 ref。
