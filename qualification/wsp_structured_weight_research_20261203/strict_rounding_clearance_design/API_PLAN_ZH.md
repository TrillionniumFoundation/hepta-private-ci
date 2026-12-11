# 原生严格规划的 P / P+ 分离

## 目标与当前结果

当前 native `plan_strict_transact_neuron_charge244_q147` 已从原图、原 H 和原价值自行找到非零严格目标。原两图的 QR 提案在实际原球内，但分别有 1 / 2 条负存储余量，所以均在候选前向前弃用。已有记录证明了非零规划、精确拒绝及原完整模型保留；实际接受分支仍未完成。

本增量解决这个具体数值衔接问题，不改变 BFS 目标、原语义半空间 P、原半径、首索引规则、score49 桥、严格根门和全状态门。原 baseline shipping tree `/tmp/wsp-20a6-runtime/strict_source`（native source binding ed3bd926…）与原资格文件保持不动；新源位于独立 `clearance_source`。

## 内部 API

新私有 `full_network::clearance` 模块从内部生成的完整 P wire 构造 `StrictNumericalProblem`。该类型没有 Deserialize，也不进入 Request enum。构造器必须绑定父模型 SHA、原目标证据 SHA、原行证书 binding 和原 P SHA。

每行保持 147 个系数全部字相同、原行序与行数相同，仅把已经上舍入的 b 替换为 `ceil_F64(b + 2^-30)`。沿用已审 exact Integer + 有序有限词二分上取整函数；先检查原行至多 98 个非零、每项绝对值<=1。原 b+2^-30 超过 ±256 时，给出完整超域行索引与 `UNAVAILABLE`，不截断、不裁剪、不求解别的目标。

构造器返回两个对象：

1. 完整可审的数值约束报告，包括 P/P+ wire SHA、P+ 完整 wire、逐行原 RHS/强化 RHS/行 SHA、精确固定 clearance、源绑定及工作计数。可用报告中的完整 P 只在 generated_summary 保存一次；数值不可用时 certificate 自身保留 P，避免反复输出大 wire。
2. 只在完整可用时存在的私有 token，携带已经 decode/validate 的 P+ 与原 P SHA。该 token 仅沿 strict → prepared composed → internal planner 传递。

旧 `plan_neuron_charge244_q147` 和 caller-facing `plan_with_profile` 继续仅对其调用者提供的同一个问题求解和验收；它们既不接受也不推断 P+，原输入协议与行为不变。

内部 planner 保留 semantic `problem=P`，把 `solve_with_limit` 的实际参数改为 token 内的 P+。旧 solver 算法、上限和 FEASIBILITY_TOL 值不变；把该现有常数的可见性提供给本 crate 检查并绑定实际 F64 word。实际 ISA 仍是一条 Q147 add，实际存储预算仍相对原 anchor，`exact_slacks` 必须继续接 P。最终 `proposal_ready` 与 `exact_stored_candidate_satisfies_supplied_halfspaces` 仍是两个独立条件。

## 身份如何贯通

生成的 semantic summary 仍以 P 的完整 SHA 作为 `problem_sha256`。其 named sources 新增 P+ wire 和完整 clearance certificate 的 SHA/字节数。这样现有 summary binding → composed binding → program SHA → actual candidate SHA 链自动绑定两问题及强化关系，不能把一个 P 的提案包装成另一个 P+ 的求解结果。

planner/solver 报告明确指出所解的 `numerical_problem_sha256`、所验的 `semantic_problem_sha256` 及 `clearance_certificate_sha256`。只在 strict 私有入口附加这些字段。不能把 `numerical_kkt_met` 改写成 P+ 的精确可行或全局最优证明。

strict 外层报告新增完整 `numerical_planning`，将其完整 certificate SHA 加入 strict composition framing。为避免把新输出与旧解释混淆，strict 输出 schema/binding domain 升级 v2；数学 goal profile、operation/request、legacy conditional/composed 输出协议保持原值。完整报告不可用时仍绑定原因与超域行，不虚构 P+ SHA 或优化器调用。

## Owner 验证

新 owner 分支从捕获请求绑定原 anchor/graph/features/目标与已审核的完整 P。对数值报告逐行验证：

- 维度、行数、完整字节、P/P+ SHA 和报告 byte count 一致。
- 每行 147 个系数逐字相同，原 RHS 与已绑定 P 相同，所有行与 membership 没有截断或重排。
- 用 exact Integer 比较 P+ RHS 是否不小于 `b+rho`，并比较其数值前驱是否严格小于该精确和，以独立验证“最小向上 F64”；不是调用 native 构造器作为第二个伪独立执行器。
- +0/-0 的规则与已有 directed RHS 相同；精确和为 0 用 +0，负下溢才允许 -0。P+ 域上限与全部 unavailable 行一致。
- 数值 profile/rho/solver tolerance/不证明全局最优等声明固定；summary sources、内层 planning、solver actual input、外层 certificate 和 composition binding 逐层相同。

Owner 不重算 H、原图安全优势或 DP，也不能因此替 native 承诺物理 law/市场目标/完整后端认证。既有一次 authenticated worker admission、durable intent、UNKNOWN 处理和生产权限不变。

## 有意义的验证

先固定源码并独立静态审阅，再有界编译；尚未启动新 build 或实际图资格。

新增测试围绕新风险：完整 P/P+ 系数字保留与定向最小性、signed zero/边界超域、clearance/系数/行顺序或 SHA 替换拒绝、原 P 精确通过而 P+ 不精确通过的候选必须按 P 判断、旧入口不接收新 token/输出 profile、原 strict 不可用路径保持父模型。避免镜像实现或重复无关大构建。

实际资格仍固定原 IID_000 与 IID_001 两图，没有后选新目标。完整记录从 P 到 P+ 的数值余量、新 QR 点、实际存储 delta、P 余量、原球与最后完整价值门。任何失败仍保留，不为接受更换图、缩小价值门、放宽负余量或改原 tie margin。这两张图属于开发资格，不属于新泛化证据。

## 数学与证据边界

固定 2^-30 是求解数值余量，不是允许的负验收容差。只有在原存储半径通过、有限正常求解及固定 profile 的前提下，证明给出原 P 最低正余量 >895*2^-40。实际 P 的完整精确检查继续执行；最终实际策略与正路径 bound 也继续由原 gate 验证。P+ 可能把原可行充分域缩小，因此不承诺每个原目标均有解。
