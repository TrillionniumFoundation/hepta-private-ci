# hepta-ndu 数值与决策链审阅及两处修复

日期：2026-12-20。

## 1. 结论、源码范围与验证状态

本轮沿 `codex-rs/hepta-ndu` 的实际数值、候选评分、生成决策及结算调用链进行源码审阅，确认并修复两处功能问题：

1. SNGR 机会节点会递归评价零概率后继，使概率支持之外的无合法续接状态错误地中止整个期望求值。
2. 通用 evaluator 未在聚合前校验风险、资源消耗和不确定性的非负域，负观测可能被正贡献抵消或被 `Maximum` 隐藏。

任务指定的固定运行源码为 [1cf39ef572ec7566698754a333c91690277c19f4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1cf39ef572ec7566698754a333c91690277c19f4)。本次实际读取的本地 HEAD 为 [eba0af15ccf4b5d977919a5a714b824b69b04f09](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/eba0af15ccf4b5d977919a5a714b824b69b04f09)，开始审阅时 `hepta-ndu` 工作区无差异。两项修复限于下文列出的六个源码/既有测试文件，没有修改调用者、模型、云任务或原有实验阈值。

**截至本说明写入，两处补丁尚未完成原生编译、格式化或测试。** 已实际执行的 `git diff --check` 返回 0；本地 `just fmt` 返回 127，原因为 `just: command not found`，且本环境没有 `rustfmt` 或 `cargo`。新增测试的输入与断言已静态核对，但不据此宣称测试通过。发布后的原生验证必须绑定实际提交和运行日志；旧版本的成功或失败均不能替代本补丁的验证。

本说明是有范围的功能审阅记录，不是全仓逐行正确性证明，也不是实际四模态大模型的最优训练证明。总体研究结论仍见[当前研究状态](../CURRENT_RESEARCH_STATUS_20261220_ZH.md)。

## 2. 实际审阅的文件与调用节点

下表记录实际阅读的代码节点。标明“部分”的文件仅审阅所列入口；测试执行和统计校准不包含在“审阅”一词中。

| 文件 | 实际审阅内容 |
| --- | --- |
| [lib.rs](../../../codex-rs/hepta-ndu/src/lib.rs) | 导出入口、数值 profile 与执行 owner 的模块边界 |
| [model.rs](../../../codex-rs/hepta-ndu/src/model.rs) | 贡献、轴方向、上界、聚合规则、候选与回执的数据域 |
| [evaluator.rs](../../../codex-rs/hepta-ndu/src/evaluator.rs) | profile/贡献校验、跨 organ 聚合、硬约束、Pareto 与 scalarization 的调用顺序 |
| [scoring.rs](../../../codex-rs/hepta-ndu/src/scoring.rs) | 不允许任一轴恶化的容差支配关系、Q32 权重与并列选择 |
| [evaluation_digest.rs](../../../codex-rs/hepta-ndu/src/evaluation_digest.rs) | 数值、候选、profile 和建议结果进入回执的字段映射；未研究散列算法本身 |
| [error.rs](../../../codex-rs/hepta-ndu/src/error.rs) | 数值域、聚合与其他输入错误的分类及显示 |
| [generation_control.rs](../../../codex-rs/hepta-ndu/src/generation_control.rs) | 有限核 Bellman、保守 emission 预留、概率归一化和稳定 CE 计算 |
| [generation_completion.rs](../../../codex-rs/hepta-ndu/src/generation_completion.rs) | 不完整状态、逐正概率分支完成可行性、预算/步数反向归纳 |
| [generation_execution.rs](../../../codex-rs/hepta-ndu/src/generation_execution.rs) | plan/begin/observe/stop、动作编号、预算扣除、支持内后继与终态确认 |
| [feedback_generation.rs](../../../codex-rs/hepta-ndu/src/feedback_generation.rs) | 固定成本 owner、完成状态、候选与续接值、执行确认 |
| [feedback_generation_protocol.rs](../../../codex-rs/hepta-ndu/src/feedback_generation_protocol.rs) | 有界 TSV 到 owner 的参数映射、会话顺序和完成要求 |
| [modality_portfolio.rs](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) | MP1 MAC profile、四通道动作、两步上限、decoder 费用与候选快照 |
| [modality_portfolio_protocol.rs](../../../codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs) | text/audio/image/video 顺序、动作和已观察输出到 MP1 会话的映射 |
| [generation_rollout.rs](../../../codex-rs/hepta-ndu/src/generation_rollout.rs) | 模态完成、零效果 abstain、建模工作量与实测纳秒分别转成 evaluator 轴 |
| [conditional_moments.rs](../../../codex-rs/hepta-ndu/src/conditional_moments.rs) | 单一条件层/时长、偏移中心化在线矩、总体分母、微秒转秒 |
| [covariance_profile.rs](../../../codex-rs/hepta-ndu/src/covariance_profile.rs) | 增量/速率约定、维度、样本/系数界、条件数及特征值下界约定 |
| [covariance.rs](../../../codex-rs/hepta-ndu/src/covariance.rs) | `Z Sigma = B`、缩放 Cholesky、速率换算、残差和条件诊断 |
| [z_conversion.rs](../../../codex-rs/hepta-ndu/src/z_conversion.rs) | `Z_m L = Z_xi` 的行向量三角求解、原坐标检查及 Q24 ties-to-even |
| [coefficient_profile.rs](../../../codex-rs/hepta-ndu/src/coefficient_profile.rs) | 回归输出与原坐标转换 profile 的单位、维度、有效期和输出绑定 |
| [fixed.rs](../../../codex-rs/hepta-ndu/src/fixed.rs) | 有符号 Q32 乘法的 i128 中间值与 nearest/ties-to-even |
| [recursive.rs](../../../codex-rs/hepta-ndu/src/recursive.rs) | 有限路径终值、instant/discount、逆序递归、投影与输入顺序 |
| [preference.rs](../../../codex-rs/hepta-ndu/src/preference.rs) | 有界目标、阻尼更新、真实残差、64 步耗尽返回与层级更新关系 |
| [protocol.rs](../../../codex-rs/hepta-ndu/src/protocol.rs) | 本地 preference 求解步到固定上下文回执的适配 |
| [group.rs](../../../codex-rs/hepta-ndu/src/group.rs) | 当前值与续接增量、真实 abstain 基线、已观察费用和独立未来报价 |
| [information_action.rs](../../../codex-rs/hepta-ndu/src/information_action.rs) | Q64 原始权重备份、确定/分支费用位置、跨 law 净优势及收费状态 |
| [shadow_system2.rs](../../../codex-rs/hepta-ndu/src/shadow_system2.rs) | 固定阈值的一步政策、风险/不确定性与预算状态 |
| [sngr_affine_shadow.rs](../../../codex-rs/hepta-ndu/src/sngr_affine_shadow.rs) | 正分母仿射续接、接口/终端残差、明确标注的错误重置负对照 |
| [sngr_graph_shadow.rs](../../../codex-rs/hepta-ndu/src/sngr_graph_shadow.rs) | 全图预检、合法控制最大化、机会边期望、共享子节点缓存及数值轨迹 |
| [owner.rs](../../../codex-rs/hepta-ndu/src/owner.rs) | 固定 policy 到 evaluator 的调用、建议结果与持久化选择入口 |
| [projection_journal.rs](../../../codex-rs/hepta-ndu/src/projection_journal.rs)，部分 | append/select/revoke、幂等查询、选中投影查询与 reopen 的状态转换 |
| [projection_store.rs](../../../codex-rs/hepta-ndu/src/projection_store.rs)，部分 | open/commit/restore、失败后的状态与 selected 查询；未重做全部平台持久化实现审计 |
| [hardening.rs](../../../codex-rs/hepta-ndu/src/hardening.rs)，部分 | 指标、训练数据绑定、filtration 和 promotion 条件；catalog 等入口仅做符号盘点 |
| [ndu-group-control.rs](../../../codex-rs/hepta-ndu/src/bin/ndu-group-control.rs) | 场景概率、费用/折扣、保守 Q32 下界与工作量/时间可行条件 |
| [ndu-group-replay.rs](../../../codex-rs/hepta-ndu/src/bin/ndu-group-replay.rs) | 固定输入上下文、终值和有限事件到递归 evaluator 的映射 |
| [ndu-feedback-generation.rs](../../../codex-rs/hepta-ndu/src/bin/ndu-feedback-generation.rs) | stdin/stdout 到有界 feedback 协议的入口 |
| [ndu-modality-portfolio.rs](../../../codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs) | MP1 研究 executable 的模块及协议入口 |

还定点读取了 [planner_context.rs](../../../codex-rs/hepta-control-plane/src/planner_context.rs) 的观测到贡献映射、[planner_weight.rs](../../../codex-rs/hepta-control-plane/src/planner_weight.rs) 的风险/资源归一化与负下界拒绝，以及 [vertical.rs](../../../codex-rs/hepta-intelligence/src/vertical.rs) 中 `run_read_only_vertical` 转入 evaluator 的贡献映射。本轮没有修改这些调用者。

既有测试仅用于核对被讨论合同和选择必要回归，不表示全部测试已逐行审阅或重新运行。`ndu-named-host-qualification.rs` 本轮仅盘点入口，不计入完整源码审阅或实际数值执行。

## 3. 与原 NDU / Merton 语义的核对结果

生成控制的 `ExpectedValue` 和固定风险 `Entropic` 是明确的有限 profile。它们对给定有限联合核求解，不自动建立真实 decoder 的条件分布，也没有把物理时间折扣从连续 NDU driver 自动装入模型。`recursive.rs` 使用调用者提供的 instant、discount 和终值，并执行有界 Q32 投影。原仿射 NDU、一般递归扩展与 entropic pilot 的区别仍按[仿射连接](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)和[递归复核](../continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md)处理。

源码核对确认以下具体连接，未发现新的确定不一致：

- `generation_completion` 对每个正概率后继要求在剩余预算和步数内可完成，不以期望成本替代逐路径预算。`generation_control` 更保守的随时可 emission 限制已有声明。
- Emit 使用当前候选终态效用，不把缺少合法 Emit 的状态当作零效用成功。execution owner 保存动作编号和建模费用，接收支持内后继或完成证据后才继续。
- 固定 MAC、一般整数工作量、实测墙钟分别处理。rollout 对完整联合输出的总墙钟计一次，将纳秒转换为 Q32 秒，没有把 modeled units 宣称为实测延迟。
- 条件矩使用中心化总体矩。速率 profile 求解 `Z Q = B / dt`，协方差特征值诊断转换回增量单位；白化转换方向和 Q24 量纲相符。
- group、信息动作和 shadow System2 各有保守选择规则。它们不是一般递归控制的同一个全局求解器；评分、预算报价与实际执行仍分别处理。

这些结论只涉及所列函数的可见实现与声明合同，不证明真实收益预测、模型校准、状态充分性或训练收敛。

## 4. 修复 A：零概率边的数值求值与图结构预检分开

`sngr_graph_shadow.rs::validate_shape` 允许机会概率为零，并要求所有声明边的目标存在、概率域合法。`evaluate_sngr_graph_shadow` 在求值前对全图执行形状及循环/深度检查，其注释说明数值求值覆盖可达合法轨迹。

原 `score` 对每条 Chance 边均先递归计算后继，再乘以概率。对于根机会节点 `1 -> good`、`0 -> unavailable`，即使 `good` 的终态效用为 1，零质量后继中的无合法动作仍返回 `NoLegalAction`，使整体求值失败。这是概率支持之外的求值错误，不是 encoder 信息或真实模型数据尚缺的范围限制。

修复仅在 Chance 数值循环中加入 `edge.probability == 0.0` 跳过条件，覆盖正零及负零。所有正概率，包括最小正 subnormal，仍进入求值。全图形状、循环和深度预检未变；声明的零质量边及其节点仍保留在完整输入身份中。

新增三个测试函数，静态覆盖六组输入：

| 回归 | 断言 |
| --- | --- |
| `zero_mass_successor_does_not_enter_values_or_decision_trace` | 正零、负零均得到正确根值；零质量后继不进入节点值、动作选择和求值/缓存计数 |
| `every_positive_mass_successor_still_requires_a_legal_continuation` | 最小正 subnormal 与 0.5 对同一无合法续接后继仍返回 `NoLegalAction` |
| `zero_mass_successors_still_receive_full_graph_preflight` | 零质量后继缺失仍返回 `MissingSuccessor`，零质量分支成环仍返回 `Cycle` |

原有深度预检函数和调用位置保持不变，没有引入近零阈值、概率裁剪或放宽预检。

## 5. 修复 B：在聚合前检查非负观测域

### 合同依据与原行为

[NDU_FBSDE_SPEC.md §2](../../../docs/learning/NDU_FBSDE_SPEC.md) 将资源消耗定义为非负 Q32，风险状态使用非负归一化域。现有 `group.rs` 拒绝负成本、风险及不确定性，`shadow_system2.rs` 拒绝负风险/不确定性，`planner_weight.rs` 也拒绝归一化风险/资源的负下界。这些实现支持本次确认的非负观测合同。

通用 `evaluator.rs` 原先在此阶段只检查维度、轴身份和重复项，然后执行 `Sum`、`Maximum`、`Minimum` 或 `RequireEqual`。`exceeds_any` 只比较聚合值与上界。负资源/风险/不确定性输入因而可能被正贡献抵消或被最大值聚合忽略，形成看似有效的候选。本次没有声称旧实测数据曾出现这些输入或已造成线上损失。

### 实际修复及回归

`accumulate` 在原有重复轴、未知轴检查之后、任何聚合之前，逐条检查 `risk`、`resource` 和 `uncertainty` 是否小于零。非法输入返回新增的 `NegativeContributionValue { candidate, organ, field, axis }`，归入现有 `NDU-E004` 输入/轴域错误，并显示具体来源。`model.rs::UtilityContribution` 同时明确有符号 utility 和三个非负观测字段。

没有新增数值 1 的通用上界；已注册轴的单位、上界和归一化仍由原 profile 决定。没有更改有符号 utility、有效值聚合、Pareto、scalarization，也没有通过修改调用者消除失败输入。

`negative_nonutility_observations_cannot_be_hidden_by_aggregation` 覆盖三类字段、`Sum`/`Maximum` 两个算子及正负贡献的两种顺序，共 12 个输入。负量为 Q32 raw `-1`，检查最小负量也在聚合前被拒绝，并精确检查错误来源及 `NDU-E004`。

`nonnegative_axes_preserve_zero_large_values_and_signed_utility` 分别输入零值与在注册上界内的数值 2；两种情况均保留负 utility，检查候选建议及全部聚合值，同时约束本修复不得误加 `[0,1]` 限制或禁止负 utility。这两个测试目前只有源码与静态审阅，没有本补丁的原生通过结果。

## 6. 补丁文件身份与尚待执行的门

下列 SHA-256 在写入本说明时直接读取自补丁工作树。若后续原生格式化改变字节，发布和执行记录须使用新身份，不能把这些工作树值当作已验证提交。

| 文件 | SHA-256 |
| --- | --- |
| `src/sngr_graph_shadow.rs` | `4262e00bb2054e9d495f993ff883f9e453300594fb7f1f90b8c8e813c0cf1b2d` |
| `src/sngr_graph_shadow_tests.rs` | `87e60f2f63aad507abe7600baca3e84285c044f5a366459cd93674d9eb316dd2` |
| `src/error.rs` | `a847929fdfecea6a848697fda1d3d868d807246ef2e40b13d488c2660a211356` |
| `src/evaluator.rs` | `e041cbf28216e99f945d5cfc8d9f6632cac921c500f025ad53e3b296a14b3782` |
| `src/model.rs` | `79aae7758ced7619b0618c5bf0a985ae5c0696212e1a44163f419f9269ce8646` |
| `src/evaluator_tests.rs` | `452bb469d29fb0fcaf7641fac0028b249bb07ef265068d6a26c2b9d59763f1b3` |

两项修复合计改六个既有文件，新增五个回归测试函数。原生编译、格式化及作用域内 `just test` 仍是必要步骤；`git diff --check` 不替代这些门。

## 7. 旁路 launcher 的独立只读复核

另外只读复核了 [observe_nextest_child.py](native_gate_20261220/observe_nextest_child.py) 与原 [run-nextest.py](../../../scripts/run-nextest.py)、[justfile](../../../justfile) 及 [just-shell.py](../../../scripts/just-shell.py) 的调用关系，没有运行观察器或测试。原 `run-nextest.py` 实核 SHA-256 为 `45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127`。

初稿诊断日志构造和关闭文件时的普通异常可能覆盖原返回/异常，已反馈负责该文件的代理修订。最终复核版本为 4,130 B，SHA-256 `ab3ff2d60217b415151d9054d45da0ac299a38ff118a6e717f3bc6bdfe3aa92b`；普通日志构造/写入与 close 错误已隔离，未捕获 `KeyboardInterrupt` 或 `SystemExit`，并已删除与根 AGENTS 不符的 `__future__` 导入。

固定 launcher 的 `argv[1:]`、`subprocess.call(*args, **kwargs)`、整数返回码、普通异常裸重抛和原 `SystemExit` 链保持。`runpy` 临时改变 `argv[0]` 为绝对路径，但固定原脚本只读取 `argv[1:]`。未发现新增信号 handler、nextest 参数/配置/筛选、watchdog 或重试。这个结论仅是源码语义复核；若进程在返回前终止，没有 `call_returned` 记录不能解释为已经取得原始子进程退出码。

## 8. 审阅限制

除两处已修复问题外，本轮在表列数值和决策节点中没有确认其他新的功能错误。这个判断只表示所读代码与已核对合同没有形成另一处确定反例，不表示不存在缺陷。

本轮没有重跑 Rust 测试、训练模型、调用云 GPU、验证真实联合生成核、测量性能或重新评分媒体输出。没有完整审阅所有平台持久化细节、全部 catalog/授权实现和全部下游调用者，也没有把这些未覆盖项算作已经通过。

已知的有限 mask 与内容状态差别、encoder 充分性、条件核估计误差、真实终态效用校准及四模态装配仍按原研究报告处理。本轮没有将它们重复登记成新代码 bug，也没有用这两项功能修复宣称原始全模态研究目标已经闭合。
