# Joint-law terminal risk edit：最小接口与缺失输入

状态：**接口与推导方案，尚未得到完整输入，未运行新 solver、Actor、价值 DP、风险 DP 或模型 forward。** 此文件不修改旧协议，不把旧发展世界称为新测试，也不声明 NDU 改善。

## 1. 所针对的唯一候选族

来源沿用 Root 已审的 Runtime `c6e41dde28bf828823ee10dca7d09a13af836209` 与 HeptaTrader `2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07` 的 `belief_projection_t6_actual_v1`。原源码的非 terminal tick6 合法动作为 {STOP=0, SUBMIT0=4, SUBMIT1=5}。本接口先限于已证明进入 two-submit 分支的可编辑子集，仅交换该分支的 SUBMIT0/1；其余状态含 STOP 分支保持原决策。没有这个路由/比较证明时，必须扩为包含 STOP 的多动作约束。T6 以前完整策略、随机选择规则、动作概率、费用和状态转移必须保持不变。不存在这个前缀等价证明时，下面以原 occupancy 计算的线性系统不能使用，应直接拒绝 bundle。

原门是四组 primary 均值不下降且至少一组严格增加、全部 64 根 lower-CVaR5 不下降、全部 64 根负收益概率不上升。ES0 仅记录，不事后提升为原门。learned 与 independent 是离线约束索引，不能进入线上特征、网络 selector 或依据未来标签的 gate。

三种旧投影产生相同完整根 outcome，不能当成三项独立成功。Root 的精确重算发现两组 primary、6 根 CVaR、9 根负收益概率违反原门，并排除了统一正采用率；本接口转而允许可实现的状态相关共享终端决策，不重跑该 uniform-mixture family。

## 2. 最小输入 bundle

所有有理数采用整数 numerator/严格正 denominator 字符串，统一约分；禁止先转 F64 再假称 exact。原 F32/F64 参数以原字节与明确 dtype/endianness 绑定，只有为了声明数学代理模型才把它们解释为精确 dyadic。输入文件及语义绑定都要由可信调用方验证，不以非零 hash 代替来源认证。

| 输入 | 最小字段 | 必须验证的关系 |
|---|---|---|
| Binding | parent/checkpoint、encoder/feature、原 Actor/decoder、state schema、objective、clock、fee、risk、law、dataset、数值 profile、allowed tensor mask 的 hashes | 每个原件实际读回；两个 law/64 根/四组成员身份与原合同相同，不准按收益选子集。 |
| RootSpec[i] | root ID、group ID、law ID、完整 incumbent 收益 law、stored primary、原下尾 VaR anchor τ_i | 收益 law 质量为1；原 primary 与报告字段对应；anchor 为 incumbent law 的有效 α=1/20 分位点。 |
| InformationClass[c] | 完成观测的 canonical history、pending/clock/budget/broken/reset/fee 状态、合法动作集、各 occurrence 的已绑定合法 feature words φ_s | 同一合法信息必须共享最终类别 b_c；不能靠 world ID、true-law ID、未完成观测或未来标签拆类。允许 incumbent 在该类内因旧 nuisance 表征而动作不一致，但必须保留真实原动作；不能为方便把它们改写成一致。 |
| TerminalOccurrence[i,s] | class(s)、原 final bit b0_{i,s}、互斥 T6 到达质量 d_i(s)；两终端动作的条件完整收益 law P_i^{s,a}；各自 stored primary reward r_i(s,a) | 每条 occurrence 在同一 root 内互斥；conditional law 归一化；charges/终端成本已在对应 law 中；两个原奖励对象不可未经证明合并。 |
| FixedRemainder[i] | 不进入可编辑终端类的原收益 sub-law，以及原 primary 固定贡献 | P_i^A = P_i^fixed + Σ_s d_i(s) P_i^{s,a0_{i,s}} **逐支持点 exact 相等**；primary 同样按原定义重构。只验证总质量或几个矩不够。 |
| PrefixEquality | 源码/执行规则证明或独立验证结果，覆盖完整被允许输入域或明确枚举域 | edited branch 不改变 T6 前策略、状态/费用/随机性；若改变，必须使用候选 occupancy，原线性公式失效。 |
| Realizability | 共享参数化、冻结 features、bias、decoder/tie 规则、参数域、实际允许编辑 mask、parent/global预算 | 不能先优化自由的状态表再声称已得到神经权重；须同时满足共享参数可实现性与 actual serialized 数值执行。 |

同一 root 的多个终端路径即使对应相同信息类，也不能在 incumbent 动作不同的情况下直接合并成一个 switch bit。只有保留原动作及两种条件 law 对应关系的 exact 合并才合法；否则保留 occurrence 并共享最终 b_c。零占用类不能增加主目标；仍可作为合法表示、预算或未来域保留约束，需明确与当前 empirical objective 的区别。

本轮现有 256 条 root summary 足以证明旧投影 family 的失败，**不足以构造上述系数**。已有 c6 风险接口审查指出 risk.py 保留根分布、全 state 统计和分布 hash，没有把每个 state 的完整原子表全部返回。T6 专用条件分布可依据原 source 的 posterior/charges/terminal 定义重建，但必须先证明实际输入完备，不能从 summary 或 hash 反推原子。本接口尚未恢复/绑定完整 T6 occupancy、每个合法终端替代动作的 conditional return laws/stored rewards、canonical information-class 映射、冻结合法 feature words、原根分布以及 prefix/decoder 原件；这里只列确切数据需求，不宣称原全部细粒度数据不存在。

## 3. 精确线性系数

对每个 occurrence (i,s)，令 z_{i,s}=1 表示从其实际 incumbent a0_{i,s} 切到唯一 alternative a1_{i,s}。不同 occurrence 的 z 由同一信息类的最终标签推导，不作为可独立自由选择的变量。固定前缀下：

```text
primary_delta[i,s] = d_i(s) * (r_i(s,a1_i_s) - r_i(s,a0_i_s))
loss_delta[i,s]    = d_i(s) * (P_i^{s,a1_i_s}(R<0) - P_i^{s,a0_i_s}(R<0))
hinge_delta[i,s]   = d_i(s) * (E[(tau_i-R1)+] - E[(tau_i-R0)+])
```

对每个 root 约束 Σ_s loss_delta[i,s] z_{i,s} ≤ 0 与 Σ_s hinge_delta[i,s] z_{i,s} ≤ 0。对每个原 primary group 按原权重聚合 primary_delta，要求不小于0且至少一组严格增加。最优 anchor 的 exact 检查为 P_A(R<τ_i)≤α≤P_A(R≤τ_i)；不要用未经认证的 F64 quantile。

固定 anchor 条件是原下尾 CVaR 非下降的**充分**条件，因为候选 CVaR 是所有阈值表达式的上确界。它不是必要条件，因而不得将这个内近似的最优值称作原完整策略族全局最优。Root 已提供真实风险改善仍被该内近似拒绝的精确反例。最后仍用候选完整收益 law 重算原 CVaR 门，报告内近似保守性，而非把失效的 anchor 当求解器 bug。

## 4. switch bit 与网络类别必须区分

令 b0_{i,s}∈{0,1} 是每个 occurrence 的实际 incumbent 终端正类 bit。对该 occurrence 所属信息类 c=class(s)，实际最终类别 b_c 共享，switch bit 由它与原动作推导：

```text
b_c     = b0_i_s + (1 - 2*b0_i_s) * z_i_s
z_i_s   = b0_i_s + (1 - 2*b0_i_s) * b_c
```

如果同类内旧 b0 不同，新的 b_c 仍必须相同，而 z_i_s 可以不同。不能把同类共享 z 强加为候选可观察性的定义。

只有当每个 incumbent 都是负类、或明确把优化变量重新定义成最终类别时，才能把 z 直接用作正类 label。一般情况下若直接写 logit>=m 对应 z=1，会把原正类状态的“切换”误成继续预测正类。

对每个 occurrence 的冻结实数仿射差 f_s=uᵀφ_s+b、声明 margin m>0 和经参数域推导的 M_s，可用

```text
f_s >= m - M_s*(1 - b_class(s))
f_s <= -m + M_s*b_class(s)
```

并加入共享 (u,b)、预算与修改 mask。M_s 必须来自已绑定特征范数和参数域；若 f_s 的有效范围为 [L_s,U_s]，同一个 M_s 必须满足 M_s ≥ m + max(U_s,−L_s)，才能使两条约束未激活的一侧真正松弛。只取 sup|f_s| 会漏掉 margin m。也可分别使用下侧 M_s^- ≥ m−L_s 和上侧 M_s^+ ≥ m+U_s。无有效有限界则不能使用此 big-M 编译。原 tie 规则必须被 margin 或明确的等号分支覆盖。

这只描述两终端动作的选择。若 STOP/WAIT/READ 等仍合法且可能赢，必须额外固定或约束它们与 terminal logits 的比较、ties 和所有随机选择规则，或者仅限已证明两动作终端分支的状态。不能把二分类符号条件冒充六动作 Actor 的全部行为。

## 5. 推荐最小程序边界

以下签名是可实现的接口定义；不是已运行的完整实现：

```python
verify_terminal_bundle(raw_artifacts, trusted_binding) -> VerifiedBundle
build_exact_linear_system(VerifiedBundle, incumbent_var_anchors) -> ExactSystem
solve_shared_terminal_edit(ExactSystem, FrozenFeatureHead, Budget) -> Proposal
serialize_and_measure(Proposal, parent_bytes, numeric_profile) -> CandidateReceipt
evaluate_original_gates(CandidateReceipt, VerifiedBundle) -> GateReceipt
apply_if_all_pass(CandidateReceipt, GateReceipt, live_expected_sha) -> TransactionReceipt
```

第一步须验证完整风险/primary 重构与信息类一致性；第二步只进行有理数系数计算，沿用 Root `finite_risk.py` 的 exact law/hinge 基础，不重复另造不同 CVaR 定义。solver 须预先冻结搜索空间、预算、停止条件、候选顺序、tie 和 gap 口径，不能依靠事后 C/F 选优。solver 失败、不可实现、gap 未闭合都保留。

serialize_and_measure 以实际落盘参数重新检查 dtype/header/有限性/坐标权限、configured-parent 全层和 global AND 范数，以及声明的浮点运行图。RowLoRA 的 unmerged A/B gauge 需要额外范围约束或逐算子误差，不能由 merged norm 代替。budget 先过再做 quality，缺少可信质量输入则 fail closed。实际参数的离散舍入可能改变标签/原风险；不能只测连续 solver 点。

evaluate_original_gates 用实际序列化候选的 terminal decisions 重构每根完整 law，核原四组 primary 与全部64根风险门，并逐一绑定同一候选SHA。若 candidate 改变 prefix 或决策依赖未提供的实际隐藏态，该接口拒绝当前 fixed-prefix family，不用旧 occupancy 硬算。完整审计后 native apply/CAS/readback/reverse 仍只证明字节事务，不自动证明质量。

## 6. 两-law 范围与已有更强的 antichain 合同

分别满足 learned 和 independent 原合同，量词仍只是这两个已声明 law 和固定发展世界。posterior hull 跨过1/2应保留原终端选择，但 hull 未跨过也不是完整收益/费用/风险证明。不能取两个区间的交集冒充覆盖两者。

若未来额外声明“整个 root 收益生成机制按未知权重混合这两个 law”的不确定性集，则 primary 和负收益概率的增量对这种**完整 law 混合**线性；各端点线性门能延伸到混合。单一 α 的 CVaR 非下降一般没有这个直接延伸，因为候选与 incumbent 的 CVaR 各自是 law 的凸函数，凸函数之差不保持端点比较。

已有 c6 antichain_risk_contract_v1 已证明并给出精确示例的更强充分合同是全阈值 LPM 保护；这不是本轮新定理。对每个 law、所有相关阈值 t 要求 E_new[(t-R)+]≤E_old[(t-R)+]。有限支持时差是分段线性的，可在冻结的全部候选/原收益 support union 断点验证；这使每个阈值的表达式均不下降，从而保护所有下尾 CVaR，并在完整 law 混合下保留。它比原 CVaR5 门保守，必须作为新候选族另行预注册，不能事后改写原门。已有 antichain 定理还在其完整条件下保护所有起始状态，并给出共享标签松弛上界；本接口只处理原 root-only 门，不声称更弱的 fixed-anchor 条件拥有该 all-state 保障。这个范围不涵盖逐步 transition 参数混合、任意未知物理 law 或分布外市场，不得宣称普遍稳健。

## 来源

- [Root exact-risk 推导与已保留根字段结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61102bd6d645a4c6e3ec9fab36c63bdbb9d5edc6/qualification/wsp_r22_20261217/ndu_terminal_control)。
- [原四臂 source_v1](https://github.com/TrillionniumFoundation/hepta-runtime/tree/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/belief_projection_t6_actual_v1/source_v1)。
- [原 HeptaTrader 保留结果](https://github.com/TrillionniumFoundation/heptatrader/tree/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/wsp_live_audit_20261213_5177/belief_projection_t6_actual_v1)。
- [既有 antichain 全阈值 LPM 定理](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/antichain_risk_contract_v1/THEOREM.zh-CN.md)，Git blob610e248eee02ce24debecad853dd9b8470e5fe64；[原风险数据接口边界](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6e41dde28bf828823ee10dca7d09a13af836209/examples/wsp_observable_head_realization_v1/antichain_risk_contract_v1/HEPTA_RISK_INTERFACE.md)，blob3500c6c747b24c27909f6ca2a158960b8ba34200；本轮均已完整只读。
- 本目录 NATIVE_BELIEF_SCOPE.md：CI main supplied-law 过滤器与 joint-law/value/risk 契约的区别。
