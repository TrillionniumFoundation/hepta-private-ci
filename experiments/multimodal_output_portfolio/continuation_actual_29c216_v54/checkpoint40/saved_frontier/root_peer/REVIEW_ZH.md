# 四模态保存前沿消费者的根端独立源码审查

## 结论与范围

本审查针对 MF `7727c856953f5a59d6a3a3675a2589bf319578eb8abfbbbeec7754c8cf0b615d`。完整阅读了十件新增活动代码：安装器、正式入口，以及 contract、origin、retained、extract、geometry、words、bound、io。还完整阅读了本包数学说明与独立验证器计划，并将 parent source、saved normal、saved source summary、saved pipeline result 的字段与实际冻结 9e731129 源码逐项对照。

结论为 **有限固定 W、完整历史、离线 rectangular 策略类的条件上界实现，在已读代码中未发现数学关系反例；实际执行准入仍未成立。** 新消费者不应安装或执行，直到新的四模态 producer 和其完整 saved reader 均有成功实际与根端原件准入。它自己的第二个独立算术验证器目前只是计划，不作为已实现能力。

本审查没有运行 consumer、父 producer、模型、概率构造器、codec、native 或 HIA；没有读取新目标、扩大科学预算或改变任何原质量门。全包字节与 AST 清单另由 `VERIFY_SOURCE_ROOT.py` 处理。对继承的 inert 解码代码只确认完整字节来源，不将其计入本次十件新源码的重新语义阅读。

## 1. 全动作树与现金合法性

`frontier_geometry.actions` 独立计算 Stop、Flow、Reset 的现金门；只有重建原已观察图时才启用 sparse mask。完整包络用 `sparse=False`，因此不把 83 节点动作集合错误地当作完整问题。t=0 无 reset；root reset 在现金与 fuel 允许时保留。

满现金结构的递归为 N(0,k)=1、N(t,0)=1+16N(t-1,0)、N(t,1)=1+16N(t-1,1)+N(t,0)。由此 N(1,0)=17、N(1,1)=34、N(2,0)=273、N(2,1)=818。原受限图为 1+14+2×34=83；其 root-reset 缺失子树有 273 节点。代码使用这些数作上限，实际现金不足时允许更小图，未将结构上限冒作已执行数量。

现金与价值扣费分别保留：decision 在当前节点 max 外扣，entry 只在首 Flow 扣且在折扣外，Flow 固定费用在 G 后除以 α，Reset 不折扣，root 公共费用最后扣。后继现金扣足资源预算，保证每个声明后继可 Stop。这与 93b459d4 的非循环值域证明一致。

## 2. 正支持风险算子与向外区间

在 K=[-1/16,1] 上，span=17/16，q_j/p_j=1−β(v_j−μ)/S，S≥1。Flow β=1/2 给 [15/32,49/32]；initial β=1/4 给 [47/64,81/64]。q 非负且和为 1，因此这两个盒内算子单调、现金平移不变、L∞ 非扩张。代码没有把 initial 81/64 用作 Flow 的较小上界。

原 72 位平方记录只作精确有理平方验证，不重新求根。新 96 位端点记录实际有 μ、Var、R、平方上下界与全部 operands；每个 G 下界使用平方上界、G 上界使用平方下界。`intersect` 对空交集报错，不能把互相矛盾的区间强制裁成盒边界。

当某个 Flow 的原 p 可用时，完整 child 最优值区间的下、上端点分别代入该相同 p。p 未观察时，仅用 min child lower 与 max child upper。后者正确保留未知 law 的额外不确定性：例如两个精确但不等的 child，单个 child width 均为零，未知 law 的 G 范围仍可能非零。代码明确不用 child-only 传播公式处理此情况。

已知 law 的 Flow 宽度使用 γ min(max e, (49/32)Σpe)，另加两个平方端点向外误差；Reset 传递宽度不乘 γ；initial 使用 81/64。完整 max 的区间宽度不超过最大动作宽度。各层实际有理不等式都被显式核对。

## 3. 原策略值与最优值分开

`frontier_extract` 重核原 sparse 图、W/row/owner、完整历史、cash/entry/clock、node identities、每个 own-child ACK、hard quality、收费与原 Q。原行动为 Q.lower 最大并按 Stop、Flow、Reset 破同值；重核这一选择不等于证明区间重叠时的真实 argmax。

原策略扩展到未达历史时选 Stop，是完整 rectangular 类中的可行策略。原 16 个事件没有被剪去或重归一化，其已有策略值保持不变。因此原 own lower 可用于 `full_optimal_upper − own_lower` 的保守差距。原 own upper 始终不被当成 restricted83 最优上界；该字段显式 null。

包络同时给完整动作最优值区间，故 `[max(0, full_lower − own_upper), full_upper − own_lower]` 是相应 regret 的条件区间。完整/受限最优差距仅用 `[0, full_upper − own_lower]`，未假装知道受限最优值。

这些结论针对每个固定 W、两输入、固定 head、原 fees 与同一 endpoint 的初始 ν。current/trial 之间的 ν 可以变化；本消费者不解决固定外部任务测度下的训练目标一致性，也不证明全 W 最优。

## 4. 未观察分支和 actor 的解释

未知节点只有完整几何与 H∈[0,1] 等条件模型边界，没有假造 state、payload、kernel 或目标观测。上界成立以这些合法动作对应的扩展模型有定义为条件，不能由符号树替代真实物理分支成功。

原策略是每个已保存输入上的离线 hard-oracle 表。没有实现 shared actor 的状态 mask、参数共享或跨输入泛化证明时，actor lower 和 actor regret 必须保持 null。完整 rectangular upper 可以上界其中任何 actor 子类，但原表的 lower 不自动成为那个 actor 类的可达下界。

所有缺失子树由第一次进入 unknown 的 antichain 分组完整覆盖；Flow 组含全部 16 个 child，Reset 单独成组。排序仅使用已保存 pre-target law、费用、几何、普适未知质量界及正工作量代理。它不保证一次扩展严格缩 gap，不是实测 CPU 价格，也不授权在旧 target fence 后追加生成。

## 5. 原始来源与运行合同

`frontier_origin` 只接受 9e731129 整包身份，拒绝失败 f4 前缀或“兼容”来源替换。两父实际分别要求完整 request/start/status/logs、成功终态、全部 stdout/stderr 原字、receipt、PROCESS、源 before/after、所有 ZIP member CRC/SHA/EOF，以及根端绑定的实际 job ids。其完整 saved reader 仍负责所有物理、codec、四列 law、VJP 与目标 fence 的语义关系，本消费者只重新解码自己的七类选定元数据。

原工具大整数必须从原 text 解析为 Python 整数。未来提供 normal wrappers 时须遵守本包接受的完整包装结构；不能把 JS rounded structuredContent 当成原始正文。原 `unwrap` 兼容 structured-only 形式，并不证明该形式未被上游舍入；根端应提供保全的 text 原件。

每件 archive 在打开后全字散列，再逐 member 全读；使用后核 descriptor/path token 未变。保存输入在关闭时重新核 pin。正式入口只导入本包 source/inert，不导入 producer，最多 4908 符号节点、最多 66 个结构必要的新平方端点（保护帽 256），没有新物理节点。

work/close/normal 分别 3600/300/4200 秒，absolute 3900 秒。硬关闭只能保证此前 fsync 的前缀，不能保证完整结果归档必然存在；receipt 已准确记录这一点。source-only 和条件 gap 达标都不等于完整实际成功。

## 6. 接下来的实质门

1. 9e 四模态 producer 与完整 saved reader 的真实全档成功。
2. 根端新消费者输入、来源与正式 normal 绑定，随后唯一一次执行。
3. 实现并运行真正独立的新算术 reader；不得 import frontier_bound、frontier_geometry、RiskBounds 或调用 isqrt 来重复消费者的同一计算。
4. 对 saved-only 隔离负例核遗漏 root reset、删事件后重归一、跨 owner child、平方上界内移、错误层常数、未知 p 假借、空 cash 交集及伪 actor 下界等拒绝关系。

本审查只闭合已读新源码的条件数学评估，不填任何未来 actual 或把上述门写成完成。
