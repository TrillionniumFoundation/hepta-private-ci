# 下一步解析 producer 资格：最小忠实调用集

**状态：仅静态方案，没有执行。** Root 已完成离散/公开标量层：16 个原开发世界、8688 状态、9449 条已有边和373584个 public43 F64 字匹配。已读结果 SHA 为 `2e5c9c51a10048b911fca56fbc2001621f9f73686cef7cf060bf25e0e43e16d9`。其保护边界明确排除 mass、bank、posterior 和两条观察概率的重新生产；这一阴影区域不能因离散层通过而省略。

## 1. 复用的实际输入与原 AST

继续使用已绑定的 cce6 完整父模型、原16个 archive、原 public、原完整 state 顺序、完整 X85 和 GRAPH 字节。`09_IID_000.zip` 的 schema 已只读核对：成员确有 `X.f64le`、`GRAPH.json`、`BINDINGS.json`；GRAPH 包含 `posterior`、`terminal`、`edges`、`states`、`keys` 和 `order`。本建议没有读取 fresh 或生成新图。

| 最小用途 | 复用原件 | 允许实际调用 | 不需要调用 |
|---|---|---|---|
| 算术与 AST | `checked_replay.checked_mm/MM`、`own_context.selected` | 只 AST 选出定义与 AUDIT；用原 MM 转换选中的 `@` | 禁止整体执行 `checked_replay.py`：它的顶层会启动历史实验 |
| 部署表示 | `joint_deploy.prior_mass/NumpyPolicy` | `NumpyPolicy(base)`；renewal 分支 `represent(public,state)` | `predict`、任何 neural linear/readout、GRU 分支 |
| 表示所需公开特征 | `legacy_task.public_features`；`joint_task.public_features` | 供原 `represent` 调用；已完成离散层结果作为独立先前证据 | 无需重跑 DFS、全部公开特征审计或旧 source49 前向 |
| 评价 law | `planning.OwnTableLaw` | `initial_mass/transition/emission`，固定父表与 confusion | raw/physical 编译、expm、原外部 truth-table 入口 |
| 解析 posterior | 完整原 `joint_task.Oracle` | constructor、`belief/_uncached_mass`、`future_mass/posterior` | `q/_value/_uncached_value`；这些会进入价值递推，必须不调用 |
| 完成观察概率 | `run_head_edit.outcomes` 与原 `due_request` | 每个原合法延续动作的 `outcomes`，或对完全相同参数做预声明 memoization | 不用 learned B、bank[7] 或新 posterior 代替原概率生产路径 |

完整原 Oracle 类可以 AST 装载，而不调用 DP 方法。其 constructor 建立 `_value` 的 lru 包装本身不求任何价值；报告必须区分“定义/构造存在”和“价值递推调用”。若静态白名单或审计 guard 用来阻止 q/_value，须在新协议说明，不能暗改原公式。整个 `run_head_edit.py` 同样不能顶层执行，因为它会读取历史协议/truth tables 并启动旧实验。

## 2. 必须保留 checked_mm 的真实算术与费用

原 `checked_mm` 对1D×2D和2D×1D采用显式乘法后 `np.sum`；对2D×2D采用 `np.einsum('ij,jk->ik', ..., optimize=False)`。**它还实际执行 `np.matmul` 作为比较项**，检查 finite 和固定的 `2e-12*(1+max|ref|)` 差异界，最后返回 ref。

因此忠实复用既要保留返回 ref 的运算顺序，也要保留 BLAS 比较项的实际成本和失败。不能为了方便换成普通 `@`、不同 reduction、跳过审计或放宽差异界。当前原 producer 为 Python3.14.4；本地NumPy2.3.5的相同版本号不证明后端一般等价。逐存储字比较只认证这批实际样本上的一致性。

## 3. 一次 producer 回放应比较哪些现有字节

1. **mass33 与 bank9：**按原 `semantic_inputs` 的每世界 key：`(tick, tuple(observation_tick, observation, reliability))` 缓存。原完整 state 仍用于公开特征；不得把 charges、pending、broken 从 X85 中删掉。比较所有8688行的 X列 `[43:76]` 与 `[76:85]`，合计364896个 F64 字。缓存输出保持不可变，以免下游就地更新污染。
2. **posterior：**用同一原 OwnTableLaw/Oracle 路径重新生产 deadline-six posterior，与 GRAPH 的8688个原字比较。可以在新协议冻结相同参数的 memoization，但不能用 `bank[7]` 偷换原调用。二者实数定义一致不自动保证其浮点执行字节相同。
3. **终端 payoff：**按原构造 `0`、`1−2*posterior`、`2*posterior−1`，与 GRAPH 的完整终端行比较；这不调用 learned B，也不求策略值。
4. **两条观察分支概率：**原 `outcomes` 用 `oracle.belief(state) @ transitions[tick] @ emissions[due−1]`，再分别乘 `(1−f)`。按原 action、failure/y0/y1 顺序与原边概率字比较；no-due 的1和 failure 的 f 也可一并保留。原标量层已验证目标节点/费用，本轮不需要再枚举新图或跑 Bellman DP。
5. **数组和源身份：**完整 X/GRAPH/member manifest、模型、SOURCES、数值 profile、原16顺序都核 SHA。输出逐世界完整 mismatch 计数/首位置及聚合 SHA；失败不换容差、不换后端后覆盖本轮。

这应称为**新的解析表示与概率 producer 回放**，不能称为0模型计算。可以准确记录0神经/隐藏/读出前向、0RN神经回放、0DP、0候选；另完整记录 actual represent、mass-cache miss、posterior、emission、future propagation 和 checked_mm 次数与成本。所有 setup/import、输入校验、失败前缀、输出压缩和 owner 核验归入预算。本文没有替 root 选择预算或启动计算。

## 4. 最小 NDU 桥：先接一个明确的算子

最小可实现桥是把已存在的 finite additive profile 接成一个**登记且范围明确的价值计算适配器**，不是新增通用 FBSDE 求解器：

- objective 引用固定终端 payoff/fee 定义、单位、合法动作和原图 law 身份；候选不得改写评价目标或环境表。
- 数值引用明确的 stored-F64-dyadic 六 tick profile，绑定 state order、完整图、基准模型、候选、资源预算与全部成本。
- 复用 `Graph::evaluate/compile_gpi/compile_bump_floor` 计算实际下界和动作余量；共享权重可实现性、实际 RN 动作及最终接受/回滚仍由另外的候选门负责。
- 对 ratio、风险分布、循环 reset、未知状态闭合或不同 Q32 profile 返回不适用；不能复用当前 wire 名称隐式改变语义。

存储图概率只有声明的质量误差界，精确 dyadic 行和不必等于1。因此当前代数算子不能直接改名为严格条件概率 `Law(U_next|F)`。要进入该 NDU 概率语义，需另有数值误差桥或一个单独版本的精确概率 profile；重新归一化会改变基准问题，不得悄悄进行。NDU_SPEC 已要求单位/归一化/转换和独立结果的登记，这个缺口应留在适配器的可用性条件中。

## 5. 真实 Call/Put 和物理 Reset 目前缺的是哪些绑定

当前二元任务的 submission 数据足够认证该任务，不足以认证金融产品。真实 Call/Put 桥至少需要实际工具动作与合约/标的、时间与到期、支付函数、成交/保费/费用单位和独立结算结果的对应关系。不能从 `SUBMIT_0/1` 的名称或 ±1 标签补造这些字段。

物理 First-Passage/Reset 桥至少需要坐标与时间单位、边界/首次到达事件、重置触发与再注入分布、相关费用/holding time、raw→physical→generator 编译器与外部 law 的绑定。传感器 REPAIR 和 GRU gate 都不能提供这些证据。改真实重置规则还可能把 DAG 变为循环；有限逆拓扑证明随之失效，需要适用的收缩、transience 或长期平均回报条件。

这些是具体数据与数学接口缺口，不是权重编辑器可通过多跑训练自行补全的信息。解析 producer 的逐字一致性可以先闭合内部执行链，同时保留外部规律、业务收益和泛化边界。
