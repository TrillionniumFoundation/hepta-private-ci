# 四模态 H36 选择接口增量 V2

状态：SOURCE_ONLY。新增的是现有真实 H36 状态的只读捕获、条件区间选择记录及历史记录重放。没有安装新控制器，没有执行新目标，没有改旧 run/owner、旧二进制计划或任何 Git ref。新包不提供 admit/dispatch/restore/扣款方法；所有结果固定 execution_permission="DENY_ALL"。

## 1. 已核实的最短接点

固定仓库基点 6c0a7d80dd9dc7eb2bf63dc2f84fc27ba5525168。来源沿 Restart 的 1a42da43f3f4b59f995b6de694ec27d0f628533c，另直接读真实被调用源码。逐项真实保存路径、blob、完整字节身份和阅读范围列在 BASIS_AND_HOOKS_V1.json；不是对整个仓库的语义审计。

| 接点 | 已读原件 | 实际语义 |
|---|---|---|
| FourModalNduJoint.step | controller.py 01d44c82 | observe → choose → initialize 才 raw_input → JointForward.execute |
| choose / audit_control | controller_state.py 3cdbecc1 | 原闭字段状态；逐槽按同一完整 plan 重放动作、费用、模型摘要 |
| Five-member transaction | joint_bridge.py 93227e72 | admit_batch；更新控制状态；complete_batch |
| JointOwner | joint_owner.py e6dc8832 | 同事务扣四轴/占 operations；模型、控制器和 outbox 同事务完成；失败不退款 |
| Current retained bytes | durable_owner.py a09a67a2 | storage_receipt 核 snapshots + 未确认 outbox 的实际字节，不是 DB 物理大小 |
| Full legal choices | four_contract.py 2a813196 | T/I/S/V 当前下一原动作，固定顺序，最后永久 TAIL |
| Model composition | four_registry.py 9a0a37ad | 原 NeuralAdapter/VideoAdapter、原输入摘要、原资源报价 |
| Old planner | portfolio.py 2e9f2d58 / codec 014316e3 | 2478 状态、7844 service、2415 TAIL；原 completion + holding 目标、M4 binary64 |

不能只替换 choose 一行，也不能让旧 audit_control 接受一个来历不同的新选择。新目标必须使用明确的新 controller profile、objective Binding、状态和历史重放规则。旧 H36 的原件、原收费、原观察结果全部保留，不原地迁移。

## 2. 已实现的最小代码

命名空间 four_modal_selection_increment_v2：

- capture 要求原确切 FourModalNduJoint / JointOwner，调用既有 observe 完成原计划与五成员审计，前后读取 owner 和 storage_receipt，并核真实 adapter.quote。保存五个历史 pre-frontier、Binding、余额、operations、retained、slot/progress/TAIL、输入/旧计划摘要。pending/failed/stale 按原审计拒绝。
- select 逐项匹配完整原首步合法目录，严格 P256 整数端点，保存每项整条冻结续行策略原字节、续行估值证据摘要及完整 producer_record。稳定 max-lower；TAIL 保持原含义。
- replay 对历史 Decision 的全部字节规范解码，重新得到同一条件选择与全部原字节。它不调用 restore，不把 epoch 换成现在的值。
- require_current 重新捕获当前真实 owner，仅供新决定；必须与之前捕获完全相同。它不替代 admit_batch 内部的最终并发检查。
- 本增量无 model/native/NDU 求值调用；制作本包也未执行任何源码、AST、测试或 provider。

Snapshot / Decision 是不可变字节记录，不是权限或真实性凭证。SHA 只绑定字节。手造 dataclass、摘要或 producer_record，不因此获得校准、可行性、全策略上界或执行权限。

## 3. 首步完整性与续行范围分开

设 A(s) 是同一真实 pre-state、H36、四轴余额和 operation 合同下全部原合法首步，包含 TAIL。每个 ActionValue 对应一条冻结、完整、因果且可行的续行策略 π_a，其第一个动作为 a。两端针对同一策略：

L_a ≤ J_target(π_a | s) ≤ U_a.

所有行使用共同 objective、law、fee/clock、report 定义、H36、条件状态和冻结续行家族。这不是每个首步所有未来策略的 Q* 区间。frozen_continuation_family_digest 固定该范围。

a_hat 为原顺序下最大 L 的第一项，则：

max_a J_target(π_a | s) − J_target(π_a_hat | s)
≤ max_a U_a − L_a_hat.

证明逐项用 J_target(π_a|s)≤U_a、J_target(π_a_hat|s)≥L_a_hat。故输出 selected_policy_lower、frozen_family_upper、conditional_frozen_family_gap。global_policy_gap 固定 None；没有 caller 布尔能把它升级。physical_regret_bound 亦固定 None。

执行中重新选择未来策略，不自动保留原 π_a_hat 下界：必须重放同一完整策略或另证明动态改进关系。这里保留原 policy 字节与摘要，但不解释未建立的计划格式，不冒称已验证其可行性和区间数学。

## 4. Target、真实 owner 与值的表达

Target 固定 objective_digest、law_digest、fee_clock_digest、report_definition_digest、frozen_continuation_family_digest、producer_source_digest 和 horizon_slots=36。共同 pre-state、generation、resource profile、请求支持及当前操作数来自 Snapshot。

select 强制 Target.objective_digest 等于原 owner 的 objective，否则 OBJECTIVE_REBIND_REQUIRED。不能用旧 owner 余额直接评价并执行一个重新命名的新目标；也不能先复制 remaining 再在另一个 owner 重新扣款。即使摘要相同，比较记录仍无执行权限。

当前 capture 仅接受原 H36 确切类，明确不是新 bounded-score controller 的实现。因此它已经可作为同目标估值/选择接口的只读增量；真正的新目标接线还需要下一节列明的 producer 和新版本控制器，不能把本包当作这一整条链已完成。

端点为严格 int / 2^256，−9·2^256≤lower≤upper≤0；bool、float、旧 binary64 TSV 均拒绝。代码不从旧计划制造 P256 外包围。表达式门只能核表示、域、顺序，不能证明向外精度。producer 必须给相同偏好参数、Var/Delta 时标、费用时点、同一完整策略的误差依据。

已实现的新 bounded-score DAG 只对≤257节点完整固定 P0评估，不自动覆盖原 H36 2478 状态，更不是各动作的最优 continuation。原 request 支持明确 independent_requests=true / shared_semantic_context=false；I/S/V 输出分别为连续 tensor，未提供有限标签联合概率 law。不能把这些输出摘要当成联合 report。

## 5. 具体无法跳过的输入义务

1. 真实信息与标签：给定实际四请求/可见历史的配对情景、共同标签轴、观测语义和完整概率 report；缺失模态仍未知。当前独立请求及连续输出不能自动补成已校准 joint law。
2. 同状态估值：绑定完整 owner pre-state，包含 RNG/模型状态摘要和可见信息；不能假设新目标仍由 progress 四元组充分决定。所有行针对同一条件事件和同一冻结 family。
3. 完整续行：每个合法首步恰一行，包含完整 TAIL。每行两端与保留的同一 policy 字节对应；当前代码不验证未实现的 policy grammar 或 evidence 内容。若缺任一行、字节或合法域即拒绝；若数学覆盖未知，只能作为条件比较，不能实际执行或宣称全局保证。
4. 成本和时间：所有候选同一目标/时钟/实际动作费率；含分析、host、storage、失败与 native 工作的费用来源和收费时点必须给出。当前 full_host_cost=None，不能视为0。已有 owner 四轴模型预算与 NDU 偏好费用不同，不能相互代替。
5. 保存可行性：真实序列化后的 controller snapshot/outbox 总字节须满足同一 owner 的限额。当前 storage_receipt 只是已保留字节观察，不是新增 evidence 成功可保留的证明。
6. 原来源：生产者完整运行记录、输入/输出、scope、误差和计划要可取回。producer_record 原字节和摘要被保留，不能用只写一个 digest 的方式假称证据已经验证。

代码没有“proof=true”或“calibrated=true”提升路径。数学区间正确性是明确前提而不是本接口认证的事实。缺少实际 producer 时，可以完成本纯选择记录代码，不能启动新目标闭环。

## 6. 新控制器的最短后续差分规格

保持 FourRegistry、实际 adapters、JointForward.execute 和同一 JointOwner 架构。新 run 使用新 objective/profile；原 run 保留。不要添加镜像钱包或另一套执行器。

- 如果一次 setup 能提供完整固定家族的所有条件续行表，就在原 admitted setup 的 update_control 中调用该明确生产者，保存完整来源及真实工作/费用；setup 失败仍走原 fail_batch，不能免费 retry。然后逐槽只做来源绑定、合法目录核验和选择/计划重放。
- 若必须在线重规划，其计算 admission、费用和增加的 owner operation 必须重定版本及重新证明合法目录。不能一边新增 planning 操作、一边沿用旧80 operations/79上界或把CPU收费默认为0。
- 新控制状态须保存 target/完整估值来源、所选 whole policy、逐槽历史 pre-frontier 和原 physical_records。旧 controller_state.FIELDS/audit_control 不放宽；新独立版本以这些精确字段审计新目标。
- 动作提交仍是原 shared complete_batch；控制状态、模型状态和 outbox 共事务。预算提前扣除不退款；未确认 commit 不以新epoch自动重做。
- 新 audit_control 必须验证历史选择来自当时同一记录/家族，并按实际 action/fee 重放。record.replay 仅是这个审计的一项字节核验，不替代 physical_records 或 owner reconciliation。
- 新目标完整语义未有 producer，故本次不写一个会偷偷回落到旧 native plan 的替代 controller，也不新增 runner/执行协议。

## 7. 恢复、TAIL 和当前性

历史记录保存实际决定前的 epoch/revision/state_digest。restore_portfolio 会原子递增所有成员管理 epoch，不归零余额/operations/revision。历史 replay 使用原 pre-state；不能把它同当前 epoch 强行相等。

恢复后任何新决定必须重新 capture 当前状态并使用其 current frontier。require_current 对旧快照失败是正确的，不意味着可以重新执行旧 batch。是否已提交仍由原 batch/operation/outbox 的持久状态决定。

TAIL 是不可返回服务动作的 WAIT 后缀，之后截止 cleanup/close。它不是 Emit，不需要伪造四个 output digest，也不把未完成模态说成已输出。代码按原合法函数核剩余槽和 progress，原 TAIL 后只有 TAIL 一行。


## 8. 容量、整数和共享工作

严格上限：Snapshot 65536 B；producer_record 65536 B；每条冻结 policy 32768 B；完整 Decision 524288 B；最多5动作。输入已有长度门后才散列/解码。合法端点绝对值≤9·2^256，差值≤9·2^256，最多260位；没有求根、Fraction增宽、浮点转换或 P256 误差重算。

五条 policy 和一个 producer_record 的 Base64 长度不超过 5·4ceil(32768/3)+4ceil(65536/3)=305844 字节；加≤65536字节 canonical Snapshot 和保守8192字节固定字段，共≤379572字节，仍低于512KiB门。这是返回记录上界，不是未来控制器的 retained 上界。

36份记录若直接累计，可能超过原单 snapshot 4MiB 门；还可能与旧 plan/模型/outbox 一起用尽原64MiB总门。故 storage_admission_proven=False。不能以“序列化时超过就失败”代替成功可行证明；未来版本须给真实布局/序列化 majorant 或明确不支持，缺少该证明不得执行。

所有公共方法接 caller-owned work，使用原 take/check 形状，不重置计数。capture 最多11个复合观察 reservation；select 最多8个；replay 最多9个。它们不是全部 Python/JSON/SQL/torch 原语，也不是 native W、MAC或真实host收费。原观察内部仍用既有 SQLite/adapter 验证，本包只在复合调用前后合作检查deadline，不保证任意历史数据库能在指定硬时限内返回。

capture 在既有 observe 返回后限制5进程、≤80 operations、≤4096 events，并要求 canonical owner readback≤512KiB；原 inspect 本身先 materialize 历史事件，因此本增量不宣称有预读SQL行帽。任意长恢复历史需要单独限定或修改只读观察接口，不能偷偷扩大本包实际能力。

trace 先保存输入、逐行结果、最新完整复合结果及 provisional，再做末checkpoint。失败保留同一异常及 traceback；未正常返回时 returned=False。无 cleanup、补收费、重试或自动恢复。Work 耗尽或超时不能靠新建 Work 继续同一次决定。

Decision/producer/policy原件默认是私有证据，不因“仅字节”或摘要校验就自动可公开。本包没有文件写入器或公共发布器。

## 9. 普通测试及制作范围

tests/test_selection.py 有6个普通方法，全部只构造明确标为 synthetic 的记录，不创建 owner，不调用 adapter/模型/native。覆盖：固定家族上界与稳定tie；少行/乱序；float/bool拒绝；TAIL唯一后缀与历史字节replay；末checkpoint失败保留provisional和原异常；新objective拒绝。它们不证明真实capture、存储可行或producer上下界。

制作检查仅文本/身份；测试、源码导入、AST、候选/参考/模型/provider/ref 均为0。没有添加资格runner或新的执行协议。生产源码284+102+6行，普通测试109行，共501行；按文件逻辑组均小于500行。

本包把可完成的读取、范围严格的比较和重放实现了；实际新目标闭环仍缺 finite-label paired producer、同条件冻结continuation witness、真实费用/保存布局及新controller审计。不得据此伪造全局最优、自然校准、完整host成本或持久执行结论。
