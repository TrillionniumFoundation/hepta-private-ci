# R12 联合 rate/Fano 编辑：事前协议（源稿，尚未科学执行）

## 固定依赖与目标

唯一未来请求拟为 hcsn-joint-rate-fano-edit-r12-20261231-v1。当前仅冻结 editor.py 和理论/协议；尚无已准入的执行包装器，不能把本文件当作科学执行许可。

固定模型、FIELD、R11 核、R11 成功原件和有限逆域原件的完整 SHA 在 SOURCE_MANIFEST.json 与 editor.py 中。有限域原件为 f51ea3a1647c65c5e98db6de00784f14e757a8ac 下 finite_inverse/run_v1/RESULTS.json，SHA256 bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8。

只有一个预定目标：

- r*=21/50；
- C*=(point_C_hi+normalized_target_domain_hi)/2，使用原精确 Fraction 端点；
- F*=C*(1-r*h)²，物理 h=1/5；
- 必须额外验证 C*>point_C_hi 且 r*、C* 严格处于原小域。否则失败，不替换目标。后续更大域不用于本轮。

初始括区间利用已保存 C(c0) 上包：J>0 时取 [c0,c_+]，J<0 时取 [c_-,c0]，因此不重复原中心求值。每个新点取当前中点的实际 F64，须严格在括区间内。

## 固定算法与验收

最多 18 个二分点。只有整个理想 C 包含区间落入 C*±10^-10 才接受提案。不能通过残差门且区间覆盖目标时立即拒绝，不猜符号、不改精度、不追加点。达到点数上限或中点不再严格在区间内时拒绝。

然后固定顺序 F64、F32，各把提案 c 存成该格式并验证仍在已证漂移域，分别进行一次新的 solve/query。由这次理想 m 区间中点计算 s=(1/r*−h)/m_mid，再将 [c,s] 存盘/读回。c 字节必须与这次重新求值的 c 相同，s 严格在 (1,3/2)，并调用该次 query 的 observables 外包实际 r、F。

- F64：rate 和 Fano 的绝对误差上界分别 ≤10^-9。
- F32：rate 和 Fano 的绝对误差上界分别 ≤10^-7。
- 两格式均通过，源/输入身份与所有预算门通过，才写 QUALIFIED 合格副本。runtime_adopted 始终为 false；这不是运行网络采用。最终 accepted=false 时，所有字段只作失败原件保留，全部 eligible_for_use=false。
- 任何失败均不重新选目标、调整误差门、寻找邻近量化值或重跑旧 R11 面板。

## 10 个非 oracle 控制

固定检查：复数 rate、NaN rate、bool rate、序列型 C、rate 上边界、C 上边界、自定义 Real、错误域原件、F32 将候选舍入到窄域外、包含目标却宽度未过门的区间。自定义 Real 的 __float__ 计数必须为 0。所有控制发生在核心导入/金融表示提升前，0 solve/query/financial oracle。

窄域 F32 控制是输入存储合同控制，不声称该人工正数区间属于真实漂移模型。宽重叠控制必须返回 unresolved。

## 预先限定的最大计算量

| 操作 | 上限 |
| --- | ---: |
| 新四状态 solve | 20（18 二分 + 2 格式） |
| 新 steps | 3140=20×157 |
| 保存 FIELD 精确表示提升 | 1 |
| field_transform_terms | 36267 |
| coefficient_rounds | 401920 |
| recurrence_products | 9118560 |
| residual_products | 15543000 |
| 新 reset query | 20 |
| observables | 2 |
| 控制 | 10 |
| 参数文件写入尝试 | 4（2 提案 + 2 合格副本） |
| fsync/读回相等完成 | 至多 4，单独按实际完成累计 |

每次文件尝试先保留路径/用途、预期长度与摘要，逐阶段记录 open/write/flush/fsync/readback；失败保留已写前缀和异常。完成计数不由尝试数推断，qualified_copies_written 单独累计已完成的合格副本前缀。最终失败并不抹除已经发生的文件写入成本。

旧 R11 的全局 LIMITS 不修改。新 EditBudget 实现相同 tick/emit 接口并持有独立计数。实际可提前成功/失败，报告真实次数，不把最大数写成实际数。

新原始 HX 求值、FIELD 重建、随机路径、有限差分、BP、GD 和多目标搜索均为 0。保存 FIELD 的分片提升及每次 ODE 的所有步骤/残差属于本次成本，不能说成零训练成本。

## 资源合同与执行准入

最终沿 R11 的独立进程合同：科学内限 180 s、worker 外限 240 s，单逻辑 CPU；父预算 B 在 256–4096 MiB 范围按现有 VmSize 向上取整，worker=768 MiB，实际总上限为 B+768 MiB，仅 B=256 MiB 时为 1 GiB。详见 RESOURCE_CONTRACT_ZH.md。科学前必须实际设置并读回 CPU affinity、RLIMIT、父身份和 PR_GET_PDEATHSIG；未知创建不得记成已回收。未来运输和 wrapper 须另行冻结并经根节点审阅。外层调度 MemoryMax 单独报告，不当实际峰内存。

优先 HeptaRuntime Colab/Kaggle，先与根节点共享唯一资源身份；两云明确 pre-submit 不可用且科学提交为 0 时，才按根节点准入回退一次 ROG。UNKNOWN 只恢复原身份。不得因等待、运输或归档错误重跑科学。

## 原件、失败与独立检查

每个 point 在调用前建立记录，所有核心 prepared_cell/step_completed/query 事件持久保存。worker 超时或异常须保留部分事件、预算 progress、拟写/实际字段以及失败原因。原始文件不可被摘要覆盖。最终源与输入 SHA 必须与准入身份一致。

未来资格入口与包装器须分别记录实际 UUID、科学/worker/wrapper wall time、CPU、RSS、地址空间限额、创建/回收状态、所有调用数和所有失败。保存字段的独立复核只允许标准库/精确有理算术重建保存区间和最终误差门；不追加科学 solve。

本轮是已知固定金融场及局部可辨识域上的构造目标编辑，不是未见任务或语义知识编辑，不比较一般网络训练性能。当前源稿无实际结果，预算与误差门尚待根节点完整审阅后执行。
