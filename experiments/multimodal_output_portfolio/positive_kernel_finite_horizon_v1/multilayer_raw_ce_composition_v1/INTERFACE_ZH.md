# 输入、返回和层级接线

## 使用入口

`source/raw_ce_composition.py` 提供 `control_node`、`context_node` 与 `compose_finite_graph`。它只导入标准库 Fraction；严格区间和原 Fraction action-error 模块由调用者显式传入。`source/load_frozen_backends.py` 提供一次性的本地原字身份检查与定义加载，返回 `(strict_api, error_api, admission)`；本交付没有调用它。

依赖两件已冻结源码分别为 c5bdcc79… 的严格 CE 和 5c2e8546… 的原 action-error 传播器，完整字节/SHA 在 DEPENDENCIES.json。loader 不重复实现 exp/log，也不执行其数值 API。调用者应先保全该 admission，再把同一 backend 传入组合函数。单独传入任意 Python 对象不是来源认证；组合返回明确 `dependency_identities_verified_here=False`。

## 有限图 schema

输入 `nodes` 必须是 postorder tuple，长度 1 至 64；每个节点为 exact dictionary，键集严格如下。id 为非空字符串，最长 128 字符；所有数字均为 exact Fraction。root_id 必须等于最后节点 id。所有节点都须从 root 可达，引用只能指向已完成节点。

| kind | 公共键以外的键 |
|---|---|
| 所有节点 | 公共键 `kind,id,anchor` |
| terminal | `terminal_error` |
| control | `values,log_masses,allowed,local_action_errors,action_lipschitz,children,common_fee_estimate,common_fee_error,same_true_common_fee` |
| context | `log_masses,children,common_fee_estimate,common_fee_error,same_true_common_fee` |

control 的 values、log_masses、allowed 和两种局部系数都是五元 tuple，Stop 固定在第 0 槽。log_masses 的 None 表示没有策略支持；allowed 与支持不同。`children` 是五元 tuple，每项为 child id 的 tuple；Stop 为空，禁用动作也为空，每个允许 continuation 有 1 至 16 个孩子。冻结 `action_errors` 检查 L∈[0,1] 与 Stop L=0。

context 的 children 有 1 至 7 项，log_masses 等长且每项有限 Fraction。每个列入 context 的质量为正；零质量 context 应在冻结模型定义时明确排除，不能在运行结果出来后筛选。context 的中心值直接取其孩子 anchor，避免另传一套不对应的值。

`same_true_common_fee=True` 是数学模型声明，不是文件身份程序证明出的事实。值不是 True 就拒绝。`common_fee_estimate` 是该节点在 CE/max 之后的同一费用；其不确定性为非负 `common_fee_error`。action 内费用及 C0 前后位置由 local_action_errors 的外部证明负责，不能把它们重复放进这个共同 fee。

## 严格的两种比较类型

一次组合的 `policy_semantics` 必须是 `normalized` 或 `raw_log_words`，没有默认。全图的孩子结果都由同一模式产生，因此不能把一层 raw 误差混入另一份 normalized 参考计算。

normalized 模式在同一问题的归纳前提下返回非负 reference regret 区间。raw 模式返回有符号 `comparator_minus_policy_enclosure`，`normalized_policy_regret_upper=None`。对 raw 区间不作零下界裁切。若需要两种结果，使用同一被冻结输入和同一 backend 分别调用两个模式，保全两个新返回；这不是声称一份 raw 返回自动带有 normalized 运行结果。

每个节点完整返回：

- 两侧真实值的条件区间及相对于 anchor 的误差上界；
- local raw mass offset 区间；control 的 gamma、M；context 的两侧 M；
- 分解式和整盒式 direct 上界，以及最终有符号比较区间；
- 原严格 API 全部返回或 6/7-context 的全部 LSE 叶/端点返回；
- 子误差传播输入、图引用、类型/范围限制及具名 API 账。

不同节点的 b 不统一根扣。每个节点的 raw 值区间已含自己的 b，其误差传给父节点；本层 direct 比较仍保留 b 的符号。当前相同真实共同 fee 在两侧差中抵消，但其不确定性留在绝对值包络中供祖先使用。

## 范围与调用账

control 每次调用严格 action-CE API 一次（其内部四次 LSE），以及图层的原 action_errors 两次。context 在两侧误差相同时复用返回，不同时调用两次：1–5 context 每次走一个严格 action-CE API；6–7 context 每个完整 LSE 用两叶及两个端点父调用，四个表达式最多 16 次冻结 LSE。

这些是实现的有限结构上界。成功返回中的 counts 才是该次组合实际走过的具名 API 账；它们不等于内部所有 Fraction/helper 函数调用数。当前交付没有执行函数，实际调用数为零。

## 失败和实际认证边界

节点失败会抛 `CompositionFailure`，其 `as_record()` 含该节点输入、完整已完成节点前缀及原异常类型/文字。它不声称保存失败 API 内所有尚未返回的局部量，也不保证主机内存耗尽时仍能创建完整归档。未来执行器必须在调用前保全原请求，并在检查任何数值条件前保全完整返回或 failure record。

图与范围检查不证明真实状态覆盖。没有实际 ε、共同单调域、物理/输入/策略/费用身份和适用滤过证据时，输出始终只是 conditional。生产 IEEE 误差通道本版未接入，不能用“精确 Fraction”掩盖输入误差或机器运算偏差。真实 B2/N7 capture 到本 schema 的受信适配器尚未实现；本片不伪造该接线或真实 Qhat。
