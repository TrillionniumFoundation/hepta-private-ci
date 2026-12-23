# 固定公共历史 DP 候选接口

本目录当前是尚未执行的源码候选。数学设计见已经独立审阅的 DESIGN_ZH.md。旧 posterior、自然科学、完整 reader、comparison 和32步训练源均未修改。

## 已实现的子问题

solver_types.py 定义不可变公开状态、私有终端属性、配对有理核、约束和计数策略。一个动作只取完整条件核；策略的16格不会改变条件核中1/3、1/6等概率。remaining 为2时精修到下一决策，remaining 为1时精修终止；STOP终止且保留未用预算。终端支付一次原 G−fee。

solver_sources.py 只核并加载固定标准库数学源。solver_adapter.py 的 from_posterior(model, modules) 接实际 a237 类型，重建核验全部固定来源，默认只允许固定训练前缀，并从原树完整缓存恢复四模态质量与完成谓词。它不替代59df原件 gate，也不独立重放此前媒体/神经/运行时证明。真实调用前仍须外部完整原件准入；当前没有真实原件 CLI。

典型内存接线如下，所有调用均属于未来冻结后的工作：

~~~python
modules = load_math()
model = from_posterior(admitted_posterior_model, modules)
constraints = Constraints(Fraction(0), (None, None, None, None))
result = solve_floor_count(model, constraints, modules,
                          required_ce_gap=Fraction(1, 2**32))
~~~

solver.py 首先独立前向重构原 actor 的每个来源终端概率。随后用精确有理 DP 求最小完成失败率和各单独模态期望的最大值。违反这些必要条件会返回已证不可行。否则，以固定有理指数区间运行无约束 floor DP，并前向核完整物理终端 law。

返回的策略是每节点一个动作12、其他动作1的自由公开表。没有耦合约束时，这个格式包含连续floor类的最优极点。严格最优动作只在所选上界小于其他所有下界时标记；重叠时按固定动作顺序选上界最小候选，并保留全局CE gap。请求精度达不到时返回固定精度未解决，不更改原区间核。

## 全局约束与 LP

无约束候选若通过全部完成率/模态均值约束，未约束最优上界也界定该约束类的 gap。若候选未通过，而单独必要界不能证不可行，状态是 constrained_solver_required；没有谎称整个约束问题不可解。

solver_lp.py 导出完整 Bv=b、v≥0：物理 flow、每动作 x≥d/16、机会约束和模态均值，附上下有理目标系数。它核验精确 primal、lower dual 与 Farkas 向量，没有内置通用 LP optimizer。count_policy_from_primal 仅当16x/d全部为整数时提取策略，拒绝悄悄舍入。低层 occupation_lp / interval_dp 可用于明确给定系数的代数核验；这些函数本身不认证任意调用者给的系数确实包围指数。公开 solve_floor_count / export_occupation_lp 始终由固定原 interval 源生成系数。

public_actor_table 只导出完整公开 ActorInputs 的原字节与五计数，不含终端奖励或目标。全局 model identity 仅作为兼容性门。该函数仅检验表格式和模型关系，不是部署批准，也不替代调用者要求的可行性/精度门。未知历史和模型不匹配都拒绝，不能调用私有奖励表 fallback。

## 输出与限制

solve_floor_count 的结果完整保留模型身份、约束、必要界见证、策略、每节点Q上下界、物理 occupancy、全部终端质量、各模态均值、joint G、费用、深度和 STOP 份额、CE包围与gap。encode/canonical 将 Fraction 无损存为两项十进制整数；没有依靠 JSON float 报告近似最优。

verify_result 是同源算术复核，明确不是独立实现。新 prospective 18项资格包含手写小图、1365全部计数向量、独立LP行/dual/Farkas，以及已有冻结标准库合成媒体树到a237完整584叶接线。原合成 fixture 的 archive/checkpoint/runtime/audit 外层仍是 mock，不冒称真实自然数据。

这些结果只可能属于固定 generator、固定训练 cohort、完整公开表策略与 terminal entropic CE。它们不证明共享NN能实现该表、一般递归NDU已求解、全模态语义完成、BP-free、HIA全模型接通或部署墙钟加速。
