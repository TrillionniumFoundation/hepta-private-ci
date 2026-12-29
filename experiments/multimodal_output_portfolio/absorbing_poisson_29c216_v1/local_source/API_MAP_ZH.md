# 精确接口映射与缺口

| 已有源码/返回 | 本包实际读取 | 新接口用途 | 明确不推断 |
|---|---|---|---|
| `core/modal_execution.py:paid_branch`，保存 Frame 身份 | B2 shared row 的8 paid frame/output/payload identities | 一个活节点到8吸收节点的真实原映射标签 | 没有重建全部400维 child arrays；没有连续 σ |
| `modal_finite_table.py`、`mm4_result.py:compact_full` | Stop15及8 paid 的完整4项 exact hard-quality、joint、原receipt和4payload pins | Ggross 的固定 exact-real输入；不新执行 hard评分 | 保存质量不等于可微生成质量 |
| `modal_finite_objective.py:evaluate_row` | 9个 `actual_external_net_fractions`、完整fees与fee identity | 逐路径费用恒等式，原价不变 | 路径现金相等不证明非线性C0层间等价 |
| 原 `native_primal.input_words` | 4模态×6原binary64字；前2字作为raw质量 | 正两原子law精确归一化，保留原字 | 不假定旧F64 normalized字段是精确实数law |
| 原 `scalar_steps.coefficients` | 同root四记录3个公开JSON数值重新编码 | 固定rho/kappa/A新模型参数 | 不是本次重读原typed F64 capture；不训练utility偏好 |
| `modal_path_budget`、`modal_recording` | 逐字stdlib源与保存budget_prefix_identity | 18轴原账本到保守新rate容量 | 不是硬件耗时/并发调度或全部枚举只算一条路径 |
| 已通过的 strict risk 与 exact QP | 3源原字：risk_bounds、allocator、kl_portfolio_once | 固定33节点全域局部证书；完整子返回 | 不调用旧KL optimizer、原native或生成网络 |
| 原critic与离散QVI VJP | 仅来源边界分析；新运行不import | 说明原接口没有真实σ/Hessian；选择Poisson模型避开假设 | 旧action Q/critic值不冒充真实V导数或资源边际a |

## 可执行调用链

`run_once.py` 先逐字核SOURCE_MANIFEST及固定B2原JSON；完整写入输出原件后，
调用 `jump_input.admit(raw)`。其返回为两个固定来源行和完整选择端点/费用/law
的解析数据。随后 `resource_port.budget(4)` 使用两份原账本源，
`jump_model.build(row,resource,trace)` 形成新a/v/费用坐标及比较门，
`rate_solve.solve(model,trace)` 给出真实定义模型在固定anchor处的rate证书。

`jump_experiment.evaluate` 是唯一科学body；输入只有已封原字，不接受新增行、
新target、不同owner或自由search参数。`run_once` 严格保全请求、完整typed返回、
例外、8个已形成moment块、最多66个完整energy节点和全部strict risk子返回。
最终逐记录完整typed读回及逐ZIP成员SHA/CRC/EOF，normal成功与receipt才封成功。

## 下一阶段才需要的实现

若要原离散生成器上真正在线执行时钟，需要受控事件执行器、可核的机会时间/
walltime契约、随状态变化的payoff估计器及未知目标的评估协议。若要全时域最优，
还需有严格误差和共同盒的ODE/反馈求解器。若要Brownian profile，需额外定义
σ和真实值导数/Hessian来源及逼近余项。上述都不是本次源码中的已实现函数，
不会在本次两个固定开发行中隐式调用。
