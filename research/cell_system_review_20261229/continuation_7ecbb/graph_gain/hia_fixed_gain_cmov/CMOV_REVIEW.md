# CMOV fixed-gain：完整独立审阅

## 结论与范围

**通过本轮固定 scalar Core→native 精化、完整冻结 workload 和保留成本记录的独立审阅。**
这是对已完成执行的只读审阅；没有重新 emit、verify、evaluate、执行 native 或 VM，也没有 Git 操作。
全部必需材料已经到齐，没有把分页中的部分结果当作完整证据。

本结论仅覆盖六个 u64 参数的固定 gain ABI 与指定 caller/loader/model 假设。
生产 TemporalV2 borrowed-buffer、七类细胞的真实网络增益、整图 native 执行、learner、路由采用和 RSI 收益仍不由本结果建立。

## 原字节与绑定

两份完整 JSON 均按原始字节核 SHA256，没有经 JavaScript 大整数重序列化：

| 文件 | 原字节数 | SHA256 |
|---|---:|---|
| measurements.json | 2,020,651 | 14055f94c62f6140a6fc69e13dd9d55cb70a15fca8165474882fe1aaac8f5250 |
| full_cost_ledger.json | 1,481,701 | 60dd630b33d979e24bcd78a6a01499c72192faea634982161a9b5816610cea86 |

两者精确匹配原 evaluation receipt 引用及 context。
已重新核对原 Core/object/ELF/build/evaluation、workflow、plan/native evidence 与 retained-byte manifest 全部未变化。
Core 为 `1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83`。
最终 ELF 为 `525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31`，13,728 bytes。
Object 为 `a39c26e64006ac432e18f3f4277bb21c0aafaeff35b711711cb07be0b9f0fe95`，2,536 bytes。
原 plan 为 `841dcfb1552b773928ee4c3a49ed50cd368108af1d8ea1e5f877b11d3454027f`；规范化 plan SHA 为 `0ceba94852688f5a4c10f6e55d320fa8134e34895658a949553fefae46041550`。
Plan 绑定同一 Core、保留空 value_registers，并使用正式 `scalar_select=cmov_scalar`。

## 证明的不同作用

| 原 required claim | 实际 subject | status / method |
|---|---|---|
| core_admission | core | proved / core_admission |
| behavior_equivalence | core | proved / canonical_core_identity |
| encoding_check | native_artifact | proved / complete_native_rederivation |
| lowering_refinement | native_artifact | proved / independent_safe_core_machine_validation |

Core identity 是同一规范化 Core 的一致性；plan preservation 是相对于 canonical lowering 的显式机器选择保持。
最终 native 精化另由 independent checker 完成，没有用 plan 检查或 producer re-emission 替代。
独立检查 elapsed 为 **13.828255714848638 秒**：11 Core terminal paths、11 machine terminal paths、283 decoded instructions、291 symbolic machine steps。
五项 obligation 均达到期望结果：caller 非空性 SAT，其余四项 UNSAT；最后的 Core→最终 ELF return/abort/caller-bytes 查询也完成。
模型、Z3、运行时、SysV caller、16 KiB 活跃栈、loader 与 abort 绑定等原有信任前提继续保留。
这不是完整硬件 ISA、全部 HIA 语言、任意 caller、时序或并发的机器核证明。

## 512 个冻结输入的逐例结果

独立按数学 ABI 重算：合法域为 u32 x/y，qx/qy≤2^29−1，mode≤1，noise≤2^30−1，且 x−8qx、y−8qy 均在[0,7]。
合法输出为 `ceil(((4+mode)*x+(2-mode)*y)/8)+noise`；其余输入应 abort。
按固定顺序核对了每条 workload、总 observations、两个 native run 和两个 VM run 的索引、六词参数、返回值和终态。
512 个六词 tuple 互不重复。输入中有 19 个 word 大于2^53，最大为18446744073709551615；Python 任意精度整数读取保持这些值。

| 计数 | baseline arm | candidate arm | 合计 |
|---|---:|---:|---:|
| 正常返回的 measured calls | 399 | 399 | 798 |
| 独立 abort probes | 113 | 113 | 226 |
| native case exercises | 512 | 512 | 1,024 |
| VM case executions | 512 | 512 | 1,024 |

每个 arm 为 repetitions=1、warmup=0。正常批次退出码0；所有 abort 子进程均 started、termination_confirmed、返回码−6。
两个 arm 的全部正常返回值与独立公式一致；全部预期 abort 都出现。每个 arm 由1个正常批次子进程与113个独立 abort 子进程承载。
**唯一输入数是512，而不是1,024。** VM 回执明确 native_code_executed=false；本次 Python 读回审阅新增 native/VM 执行均为0。
Native ABI 观察的是 return/abort，不把−6解释成逐一保持所有 HIA trap code。Abort probes 没有正常返回调用的逐次计时报告。
有限 measurements 自身的 universal-proof 标志仍为false；它与前述独立全域精化证据承担不同作用。

## 成本与收益判断

成本表包含6,680条选定记录，sequence唯一递增但不连续；entries_truncated=false描述这份选定记录，不代表完整连续的全局日志。
8条属于当前 context，6,672条未带可唯一归属的context；后者不能全部归为当前候选或本轮研究的成本。

| 保留的成本口径 | 秒 |
|---|---:|
| 当前 context 在本次评估前的8条工具请求 | 81.430416269 |
| 未唯一归属的 discovery/artifact/read 等观察前缀 | 2,338.720249816 |
| 当前 evaluation 至报告形成 | 54.019744487 |
| 评估内 native 子进程 wall 合计 | 45.935218548 |

当前 context 保留了此前被 E_HIA_CLAIM_REQUIRED 拒绝的 evaluate；failed_attempts_retained=true，没有覆盖旧失败。
Native child wall 与两个正常子进程及226个 abort 子进程的 wall 逐项和完全一致；它属于 evaluation 内部成本，不应再叠加一次。
Reference 报告总 wall 为7.097090306秒，两子进程 wall 和为7.082276744秒；两个不同记录范围保留各自原值，没有强行视为同一量或重复累计。
模型tokens、模型wall和外部discovery wall均为null；external_costs_complete=false、full_search_cost_complete=false。Unknown没有变成0。

评价目标为 artifact_bytes。Baseline与candidate是同一 ELF，值均13,728，outcome=unchanged，adopted=false。
future_execution_count="0"、adoption_wall_ns=null、net_optimization_benefit_proved=false。
正常返回调用的微小计时差不能被当作不同方案的加速或净收益：本次是self-baseline资格执行。

## 可复核材料

完整机器可读结论见同目录 `CMOV_REVIEW.json`。
只读重算与交叉核验过程保存在 `CMOV_MEASUREMENTS_REVIEW.py`、`CMOV_FINALIZE_REVIEW.py`；两脚本不调用执行器或 native。
本报告不改动 main 上已冻结的 Core、plan、证明字节、方法或执行回执。
