# H36 初始完整图 P256 包络：最小接线合同 V1

状态：SOURCE_ONLY，待 ROOT 独立审阅；本包 0 AST、0 import、0 fixture、0 ordinary、0模型/逆函数/native/设备调用。原 source96 完整保留，新实现独立命名空间 `h36_p256_full_graph_v1`。

## 1. 唯一公开入口与原类型

```python
from h36_p256_full_graph_v1 import FullGraphEvidence, evaluate_graph
result = evaluate_graph(controller,
    expected_source_generation="976f80d30bbcec7e7c803e2a39b7925ad0f02d7cc33128416d44613075885124",
    work=controller.work, trace=fresh_empty_dict)
```

此处只是调用合同，不是已经执行。原 `controller` 必须由现有受审 `OfflineContentController.create/restore` 正常构造，原 `capture` 仍检查 exact 类、exact JointOwner、同一 Work、READY 和实际前沿。没有从字典、布尔声明或假 owner 构造公开入口。
新代码只读原 owner/输入/费用；原 observe 自身追加观察 trace、累计 Work，这些有限内存变化照实保留。没有注册 run、重绑、native setup、step、dispatch、ack 或 cleanup。
原 family generation 为 `dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567`。新 generation 只标识九件新源和该原 generation；文件摘要不等于来源认证、模型校准或原子快照。

## 2. 全图准入与同一个目标

原 `read_inputs` 先按原控制器审计完整 graph、quality、历史收费、保存的 native plan 与原 scope。新 `freeze` 复制全部 2,478 节点和 7,844 服务边，随后重新编码，必须逐字等于原 graph 输入。
每个 raw terminal 都先检查为严格 int、位于 [-4*10^10,0]；全部 WAIT/服务收费先检查为严格 int、非负，且 ticks*2^256 <= 10^10*RATE.lo。全部原始行通过后才转换这些数据。再检查转换后的整个 P256 terminal/fee 区间，不用盒相交隐藏非法真实输入。
原 graph 的完整服务轴、原序、下一状态、实际 slot 和 TAIL 规则保留；原 terminal 是 I/S recorded quality 版本的整数 ticks。原 10^10 费用单位、原参数 IEEE words、原 terminal rounding 都不改。
保存的 binary64 plan 仍用于旧 READY 合同、历史审计和 codec 准入；其端点与 choice 不进入新 P256 图递推。新下界政策从新 lower 值选取，未把旧 native 结果重标为 P256。

## 3. 数值与政策输出

两组表各含 n=0..36 的 P/S 外包围；服务边对完整 child optimum 的包围做仿射上下传播。所有非末状态另含真实剩余 WAIT 的 TAIL 候选。末层直接返回真实 G，不增加风险步。
每个节点保存所有 action 的 fee、原始上下仿射区间、截入已证明不变盒后的区间、最大 lower 的原序第一项以及 child policy version。共享子节点只计算一次；两个父节点引用同一 child version。
每个 lower 都有一条在声明成功图中可取得的完整政策。完整政策文件保存全部节点 choice/child version 和统一的吸收 WAIT 规则。当前完整路径重新经过原 FrozenPolicy.validate 的每槽费用/动作/quote 检查。
当前已处于 TAIL 时，使用当前 snapshot.slot，另存 current_policy_version.json；不会用 sum(progress) 冒充当前时间，也不会恢复服务动作。current_path 含全部 36-current_slot 个真实 WAIT/服务槽。
`result.value` 是当前完整声明图的 P256 optimum 包络；当前每个动作的 value 则包含后续完整图最优续行上界和对应所保存 lower 政策。两者均不是单 stage 价值。
`declared_graph_policy_gap = U-L` 的单位是 P256 raw units；其条件意义见方法稿。不另加已包含的数值宽度，也不当作真实在线全策略 regret。
新下界始终标为声明图政策。真实 owner 可能还有限流、余额、存储、操作数、未确认输出或失败约束；整条政策通过这些原 owner 条件前，`actual_owner_policy_feasibility_proved=False`。没有授权 token。

## 4. 费用与信息边界

过去 setup/slot/terminal 收费原样保留在 history 原件，不再从当前值扣一次。每条未来服务/WAIT 边只扣原 slot_fee 一次，terminal 只出现一次；无免费后续或额外 TAIL 风险步。
quality 是已有实际 I/S 输出与原可见 reconstruction 输入构成的离线监督记录。新包只重核其有限 F32 数据与整数损失，没有免费前移一个在线 decoder 结果。
logical Work 是计算预留账；原物理四轴 quote、ticks 效用收费和 host 实际时间属于不同账。这里新增的逻辑预留不是宣称零 CPU 或零收费，更未改原物理价格。
本版不调用 inverse、sqrt、log、cosh 或原 tree.solve；也没有并入旧 family lower，没有 w 覆盖或多点搜索。旧库计数原样 before/after 检查，不重置。

## 5. 留存和晚失败

fresh trace 保留原输入引用、逐类实际尝试/返回计数、有限 partial primitive 前缀、每个已完成 node/action/policy、当前完整值与原异常对象/traceback。
每次 primitive/阶段在同一个 Work 取额并检查，返回值先进入记录再做末检查。最后 numeric 与整体结果都先留 provisional，再过同一绝对 deadline；失败不交付成功。
成功返回的 originals 是完整原字 bytes，不仅摘要。结果 JSON 的 Work snapshot 明示是在 record_bytes 内取得，随后 finish 的实际 Work snapshot 在返回对象中；不把前者当作最终全部费用。
完整原件容量、固定最多 50 件及失败 scope 见 WORK_AND_CAPACITY。此模块不写文件、不承诺外部持久化已经完成，也未定义新 runner。调用者须用原留存机制保全实际 prefix、primary/secondary 与最终结果。

## 6. 无 Torch 能否运行完整入口

**不能仅凭现有公开 saved JSON/graph 在无 Torch 环境运行这个完整公开入口。**
具体依赖一：旧 source_basis.verify_sources 调用 quality_basis.verify_basis，它必须导入并核对 `four_modal_joint_v1.four_registry` 等 26 个原模块；four_registry.py blob `9a0a37ad226ed153bc03d7cb0ae30e12bb890e8e` 顶层真实 `import torch`。
具体依赖二：旧 owner_observation.capture 必须收到真实 OfflineContentController 与 JointOwner；quality_controller.py blob `71bbe986d2bff0aae986513ef9d80653464c619e` 导入 FourRegistry、JointForward 及实际 adapters。observe 会重核已加载参数 digest、当前前沿、持久历史和 owner 状态。
因此全入口实际至少需要：(a) 原 pin 的可导入依赖和兼容 Torch；(b) 已正常建立、保存合格 native setup 的新离线 I/S READY run；(c) 同一 caller Work 的剩余额度与绝对 deadline；(d) 原完整 graph/plan/objective/quality 与当前 owner、members、参数身份可读且一致。
旧 H36 公开历史 JSON 不是私有 outbox/targets、SQLite/anchor 或已创建的 I/S 离线 owner 替代物。source96 及本包没有凭空创建这些实际输入。缺少它们时，全入口 actual 仍未闭合，不运行替身 controller 或伪造旧 profile。
纯 stdlib 的八个 ordinary 方法只调用本包低层函数及原标量/合同模块，检查公式、共享 DAG、政策和失败留存；它们不调用 sources.verify/capture/evaluate_graph，不证明真实完整入口已执行。
已保存的已准入纯标量图可以供内部 sweep 使用，但该行为自身不完成公开入口的 source/owner/quality 准入。本版不为它另开绕过接口。

## 7. 继承与限定

原 source96、四件原 independent peer、ROOT 原接受、初始完整图 theorem 及其三件 independent peer 全文随包保留；本包作者检查不标为独审。
理论只覆盖固定声明成功模型、固定参数/费用/终值和完整图政策。真实未来条件律、自然质量、失败分布、共同语义、真实 owner 政策可行性与实际净收益都还需要对应证据。
单线程同一 Work/库状态是既有合同。两次 source/owner 观察能拒绝所见变化，不能声称对恶意并发修改获得原子快照。
