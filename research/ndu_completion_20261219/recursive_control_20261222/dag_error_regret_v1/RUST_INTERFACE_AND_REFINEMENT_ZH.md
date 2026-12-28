# Rust 接线接口与 refinement 停止合同

这是与已冻结 Q48 数值核相容的接口提案和纯数学参考源码，不是已提交或已编译的 Rust owner 修改。现有 owner 继续负责合法菜单、预算、pending、confirm 和 commit 原子性；本提案不复制这些状态机。

## 1. 核心输入身份

一次 evaluation 绑定以下不可变内容：

- 原完整条件 DAG 与 root，终值中的全部费用口径，以及注册 profile。
- 节点的真实公开条件状态、clock/deadline、held P、累计费用 C、资源/paid masks；共享 child 必须是同一完整状态。
- 每条正质量 child 的完整 count/总质量；当前原核总质量不超过 64。
- 每个候选 action 的同一个合法性快照与语义 slot 映射。
- 完整兼容 incumbent bindings；不得将 gid、audit world 或隐藏 label 当成策略输入。
- 数值后端与版本、E 包围及 endpoint grid、输入不确定性和 law-TV 半径。

服务必须遵守完成时才更新 filtration 的既有事件时钟。服务中若有新公开信息、可干预动作、随机时长揭示，则旧 F_E(mean) 的适用前件已改变，需要正确拆图；不能仅提高精度。

本参考图的 context 是明确声明的 toy 字段，不是 owner 完整状态的替代实现。真正接入时使用已有 owner snapshot 的精确身份和校验路径。

## 2. 建议返回结构

以下是字段语义草案，不冒充仓库现有类型：

~~~rust
enum IntervalDecision<Action, Value, Snapshot> {
    StrictLocalChoice {
        snapshot: Snapshot,
        action: Action,
        action_bounds: Vec<(Action, Value, Value)>,
        minimum_strict_gap: Value,
        refinement_prefix: Vec<PrecisionReceipt>,
        scope: BellmanScope,
    },
    Ambiguous {
        snapshot: Snapshot,
        contenders: Vec<Action>,
        action_bounds: Vec<(Action, Value, Value)>,
        uncertainty: UncertaintyBreakdown,
        refinement_prefix: Vec<PrecisionReceipt>,
        incumbent: Option<CompatiblePolicyWitness>,
        root_upper: Option<Value>,
        reason: AmbiguityReason,
    },
    BudgetExhausted {
        snapshot: Snapshot,
        last_complete: Option<CompleteBounds>,
        returned_numeric_prefix: Vec<ReturnedNumeric>,
        completed_node_prefix: Vec<CompletedNode>,
        incumbent: Option<CompatiblePolicyWitness>,
        root_upper: Option<Value>,
        limit: LimitKind,
    },
    InvalidInput {
        reason: InputFailure,
    },
}
~~~

这里的 BellmanScope 区分 relaxed 全菜单上界与实际 shared-policy witness。即使 StrictLocalChoice 成立，也不得自动创建全局可实现参数或将 relaxed lower 当作受限类可行 lower。

生产 MP1 是 Emit 加四个 Refine，共五个动作。理论是一般有限 K；当前 JS 固定原型最大 8。不能继承旧数学测试中四槽 chooseStrict 的上限。新原型没有调用那个旧函数。

StrictLocalChoice 的充分且唯一门为某 lower 严格大于其它所有 upper。Ambiguous 不调用新的任务 choose/commit，不扣除未执行任务的名义 MAC，也不伪造 confirmed；已经发生的求解、检查、细化和传输开销必须保留计费，不能退款或视为免费。继续沿现有 owner 的错误与 pending 语义返回。调用者若另有已注册的安全 fallback，应将其身份及效用/风险单独记录，不能把 fallback 叫作 interval argmax。

## 3. 区间和策略账本

每个服务记录 numerical_interval、law_radius、E_Q48、未舍入 mean、local_width_defect，以及完整条件 child count。终端区间宽度单独记录。固定策略的根预算来自

\[
B_n=\beta_n+\kappa_n\sum p_{nc}B_c,\qquad
B_{\rm root}=\sum_n\omega_n\beta_n.
\]

shared child 的所有 incoming 权重相加。缓存一份 child 值不代表只收一次到达权重，也不代表在多个父节点重复收费。

Bellman 节点取各 child 值区间的 max；其宽度预算取各 child 预算 max。固定策略则只沿 selected child。把这两种视图分开保存，避免把一个不可拼接的局部最优表当作可执行策略。

同 exact law 的 regret 可用两项合法上界的较小者：

1. relaxed root upper 减实际兼容策略 root lower。
2. 沿该策略占据、带 same-pair secant 安全上界的 local regret 运输。

law 不确定时，参考模块保留第一项 robust 包围，不冒用 exact same-law 恒等式。物理风险仍沿普通条件概率，不乘 utility κ。

## 4. 数值 refinement 与停止

每轮先验证同一 immutable identity，再决定是否有一个已准入的更精确后端。重复完全相同的 Q48 结果只能作为 cache hit；不能记为新的数值返回或缩小不确定性。

原 Rust 的 Q48/u128 位宽证明不能自动支持 Q96。此包的精确 Taylor/Q96 后端只是此前已接受的数学 BigInt 参考，标记 production_admitted=false。若只有 Q48 被准入，则 Q48 overlap 必须直接 Ambiguous；不能后台换算后隐式提交。

固定验证最多两个后端层级，记录每个真实完整结果及其 endpoint。有效新旧包围可以交集；无任何 new input/child/law/cost 变化。fixture 要求 fine action 区间嵌套在 coarse 内。若嵌套断言失败，保存原返回并失败，不选择中点。

停止原因必须可区别：

- strict winner：有严格的 lower/upper 分离。
- precision exhausted：声明的数值后端/轮数耗尽。
- intrinsic uncertainty：已知 law 或 terminal 区间本身仍容许不同最优动作。
- exact tie：即使 singleton 相等也没有 strict winner。
- budget exhausted：数值/算术/输出资源未能完成，保留已有前缀。
- invalid：输入不属于注册域，不能称策略 infeasible 或模型不可学。

只有 strict winner 的结果才能进入已有 owner choose 的原子提交路径；提交前仍要核 snapshot 没变。

## 5. 小型参考入口

本包有 5 个固定图、共 31 个节点和 31 条结构边，最多 8 菜单槽、深度 16。每图四视图：Q48/Q96 × relaxed/fixed-policy，共 20 视图。五菜单案例均保留全部五个合法动作。

数值计划：

| 项目 | 固定计划或硬帽 |
| --- | --- |
| Q48 指数真实调用 | 2；其中 d=0 无 Taylor 项 |
| Q48 Taylor term | 40 |
| Q48 conditional mean/flow | 12 |
| 旧四槽 chooseStrict | 0 |
| Q96 参考 flow 调用 | 13，其中 1 是独立链 semigroup 对照 |
| Q96 conditional mean atoms | 16 |
| service cache entries / hits | 24 / 24 |
| refinement requests | 6，原型硬帽 10 |
| checker tables / transports | 20 / 10 |
| checker semantic assertions | 最多 20,000 |
| BigInt rational / GCD | 沿原 500,000 / 20,000,000 帽 |
| reduced / intermediate bits | 沿原 8,192 / 16,386 位 |
| Q48 整数域 | 原 checked u128/i128，不放宽 |
| 输出序列化 | 固定结果原件至多 2 MiB，超出保留原缓存并明确交付失败 |

上述“真实调用”是待入口完成后必须核对的预先计划，不是预填实际。旧核 caps 保持原字；实际 counters 和 first_error 一并返回。所有新增 JS 源各少于 500 行。无 H、Reader、模型、Rust 或 owner 调用。

fixed driver 在每个完整 numerical return 后先保留 last_returned_numerical，再核后续断言；每个完整节点和完整图结果逐项保留。异常返回 complete=false/status=incomplete 和 exact stage/name/message。这个数学原型的统一 incomplete 不冒称已实现上面 Rust 枚举的全部细分类。

## 6. provenance 与去重

Q48 原核来自 898abbfd779af5b4d34a38006689528d0cb3c239；精确分数/Taylor 原核来自已接受 finite-law/adjoint 源。两件保持原字。

一般 Lipschitz、law-TV、风险与 secant 证明已在 ENCODER_CONTROL_SUFFICIENCY_ZH.md 第 7/8/10/12 节。新内容是具体 Q48 缺陷、全图账本、共享 child 测试及五菜单停止接口。完整 cost-state 继承已接受费用迁移证明。原科学 task、数据、actor、主仓 API 和费用口径均未改变。
