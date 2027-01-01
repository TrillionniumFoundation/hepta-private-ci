# a968 三条研究接线独立审阅

**结论：新增的是可审阅的研究源码与条件数学接口，不能据此关闭 B09、B10、B12、B28 或 B29。** 原四模态后端、共享持久 owner、真实 forward 记录和失败恢复代码确已存在，不能继续概括为“没有真实后端／没有共同 owner”。但本次四模态选择增量、固定律联合 DAG、新 MP1 有界入口之间仍没有已验证的完整执行接线；其声明 utility、概率律和区间包含关系不等于真实校准。

固定仓库为 TrillionniumFoundation/hepta-private-ci，提交为 a9685740129f2033fb1d9d8764977e6da1605fc0。审阅身份为 /root/confirmation_closure；MP1 另由 /root/confirmation_closure/mp1_static 独立全文复核。根代理已核实该提交相对先前 d6 的核心树没有变化；本审未重复全仓枚举。

本次仅 GitHub 只读、已取文本阅读、JSON 结构与文件身份核对，以及保存本独立私有 Page。候选导入、AST、科学调用、模型、原生程序、Cargo、远端执行、Git ref 写入、Library 写入和主报告修改均为 0。没有因执行环境恢复而派发任务。

## 1. 实施状态与证据层级

| 对象 | 本次完整源码支持的事实 | 不能据此认定 |
| --- | --- | --- |
| 原四模态研究链 | FourRegistry、NeuralAdapter／VideoAdapter、JointForward、JointOwner、DurableOwner／BudgetOwner 已有真实推进和事务实现 | 新普通 Rust／Chain 路径已采用，或自然质量收益已得到验证 |
| four_modal_selection_increment_v2 | capture／require_current、完整合法目录的 P256 max-lower 选择、精确记录重放、旧 plan 只读观察均有完整源码；6 个合成测试定义 | 6 个测试已执行，新增评分已控制实际模型，或 capture 是原子执行准入 |
| 新 MP1 Q32 入口 | 不可变 blob f697a4e3e2e20da2a0fdbcbeddfb7be85fb7c5af 有完整源码；接受外部区间并保留原 MP1 状态机 | 该逻辑路径已落入本次固定提交，或该入口自己产生 NDU 区间 |
| joint_bounded_dag_v1 | 固定完整 P0 图的 value／有符号 ambient gradient 外向区间实现；同一 Work 对象；8 个未执行测试定义 | 策略优化、真实概率律、自然 score producer、训练、普通 owner 执行或 8 项实际通过 |

新 MP1 的声明路径 codex-rs/hepta-agentd/src/research_ndu_portfolio.rs 在子审计的精确 ref 读取返回 404；随后按不可变 blob 完整读取成功。原 modality_portfolio.rs 和 research_joint_portfolio.rs 则确在该提交中存在。两者不可混记。原 research_joint_portfolio.rs 已明确是 opt-in research seam，不装入普通 Agentd dispatch。

原始说明：[四模态 METHOD](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/four_modal_selection_increment_v2/source_v2/METHOD_AND_INTERFACE_V2_ZH.md)、[旧 producer 增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/four_modal_selection_increment_v2/source_v2/LEGACY_PRODUCER_ADDENDUM_V2_ZH.md)、[MP1 接入审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/natural_backend_mp1_increment_v1/NATURAL_BACKEND_MP1_INCREMENT_V1_ZH.md)、[DAG METHOD/API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/source_v1/METHOD_AND_API_V1_ZH.md)。

## 2. 原 owner、真实 receipt 与共享预算：已有的实现

已全文阅读四模态包内 13 份原依赖源码，包括 controller、controller_state、four_contract、four_registry、portfolio、qualified_tail_codec、joint_bridge、joint_owner、budget_types、durable_owner、shared_budget、三模态 adapter 与独立 VideoAdapter。

**唯一持久 owner 与非退款预留。** JointForward.execute 先核本地 frontier／payload、实际 quote 与 initialize 的原输入，再调用 JointOwner.admit_batch。后者在 BEGIN IMMEDIATE 事务内检查全部成员 frontier、status、action、operation 唯一性和 run 余额，统一扣四轴资源并增加 used_operations，然后把整批标为 pending。没有新增平行预算镜像。

**实际 forward 与提交分开。** admission 返回后才调用 adapter.execute_admitted；adapter 使用原模型方法，NN hook 观察 dense MAC／root calls／events，并核 observed_cost == quote。原桥检查 payload、实际 emission 和序列化身份。complete_batch 将 controller、模型 snapshots、outbox、operation outcome 与 batch committed 状态共同写入同一事务。只有完成返回后桥才更新本地 frontier 并交付 CommittedBatch。

**真实失败保留。** 模型或序列化异常使桥 failed，尝试 fail_batch；原预算不退款。提交抛错时保留 commit_unconfirmed 与 automatic_reexecution=false，而非假定未提交后重做。pending／failed 不允许 restore_portfolio；未知提交状态不是新的执行许可。

**恢复的 fencing。** restore_portfolio 要求完整成员集合及 coordinator 在首位，核绑定、snapshot 字节／摘要和状态，然后同一事务增加所有成员 epoch；revision、已花余额与操作数不重置。旧 frontier 再次 admit／complete 会因精确 epoch/revision/state_digest 不同被拒绝。关闭后的 coordinator 也不能当作 active 恢复。

**撤销边界。** 以上实现了恢复后的旧句柄失效、pending／failed／closed 拒绝。已读源码没有给新选择器增加一个能中止已在执行模型的撤销接口；restore 本身拒绝 pending。不能把 epoch fencing 写成任意时点的外部撤销已闭合。历史 outbox 读取是历史结果访问，不授予下一操作权限。

关键函数：JointForward.execute；JointOwner.admit_batch／complete_batch／fail_batch／restore_portfolio；BudgetOwner._process／_transaction；DurableOwner.read_committed／storage_receipt。完整 pins 见本页恢复 JSON。

**资源语义有明确范围。** 四轴是 dense_macs、neural_calls、events、output_bytes；另外有最多 80 owner operations 和保留 payload 上限。dense MAC 明确不含 I/O、sampling、scan、非线性、序列化与数据库；retained bytes 也不是 SQLite 物理文件总大小。外部传输／用户交付 exactly-once 仍为 false。Python Work 的逻辑预留与合作式 deadline 不是该物理四轴预算，也不是 OS 硬时限。

## 3. 旧实际记录应保留，但本次未重验三个大资格原件

MP1 审计的 READ_SCOPE_AND_EVIDENCE 与 ROOT_INDEPENDENT_REVIEW 保留三条不同历史。下表是**固定公开审计及其 root 复核记录所载事实**；本次没有重新打开其三份大型 QUALIFICATION.json、私有张量、权重或历史运行环境，不把这些数值记为本审独立原始结果验收。

| 历史 profile | 固定审计记录的范围 | 必须保留的限制 |
| --- | --- | --- |
| four_modal_joint_v1 | 32 轮、44 模型动作，progress=(32,2,2,8)，78 owner operations；postcommit exit73 后不同 PID 恢复，raw/native 恢复调用为 0 | 每轮可多模态推进，native=0，不是 H36 单动作 NDU |
| four_modal_ndu_joint_v1 | 36 槽，progress=(32,2,2,0)，76 operations；正常 native W=2313211；exit74 后恢复不重读 raw、不重跑 native | video 未启动；coverage_complete=false，TAIL 覆盖缺口保留 |
| four_modal_ndu_tail_calls4_v1 | 另一个 4-call profile，progress=(0,2,2,0)，32 WAIT；exit75 后恢复 31 WAIT、无新增模型/raw/native；45 operations | 不能用此新 profile 覆盖上一条原缺口，仍不是四输出全部完成 |

原失败 native 的 completed work 和 successful utility 为 null，不能改成 0。三条不能拼成一次新的端到端运行。

来源：[MP1 root 独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/natural_backend_mp1_increment_v1/ROOT_INDEPENDENT_REVIEW_V1.json)；证据清单 blob 4bf197ea25b749d1a24489a695a29d0bc1ba9c61。三个大原件分别为 d3eb992686ffcf551e7977dbf0712d63e13e3015、cbafd411c3de7c419626384dbc4456ff31c80bef、c78d3cb6ed72c5ef848b1f55fadb67142bb37636。

原三模态 adapter 的 Video V1 unavailable 注释不应拿来否认当前组合：FourRegistry 明确另接冻结 Video V2 的 VideoAdapter。另一方面 registry 明确 independent_requests=true、shared_semantic_context=false；四个固定输入不是一个共同语义样本。

## 4. 四模态 V2 增量：观察、选择、重放均不等于执行

owner_observation.capture 要求原 FourModalNduJoint／JointOwner，调用 observe 与 storage_receipt，保存全部五成员 Binding／frontier、原余额／操作／存储状态及完整有序合法动作，并复核实际 adapter quote；再次 observe／storage 后要求前后相等。require_current 再做一次同样捕获并逐字比较。它没有调用 setup、step、admit_batch 或 complete_batch。

这是一段有一致性检查的观察，不持有跨“观察—新估值—执行”全程的原数据库事务。返回后状态仍可变化；未来 consumer 必须在原 admit_batch 的互斥事务中重新绑定 current epoch/revision/state、原目录／quote 与余额。单独调用 require_current 后再执行，不能写成无竞态的完整准入。

selection._pick 要求所有合法动作有且仅有一行，顺序与原目录一致；P256 下上端位于 [-9,0]，目标 digest、horizon 与旧 owner objective 精确相符。按最大下界选取，平局保持目录顺序；保存完整 continuation-policy 字节和来源记录。select／replay 返回 execution_permission=DENY_ALL，完整策略 regret、校准、物理费用等保持未知，storage_admission_proven=false。replay 比较完整 Decision，不把历史 epoch 改成当前 epoch。

其目录损失界在对应真值确被每个区间包含时成立：

```math
 a^*=\arg\max_a L_a,\qquad \max_a Q_a-Q_{a^*}\le \max_a U_a-L_{a^*}.
```

这是共同目标、共同状态与明确 continuation 家族下的条件结论。语法合法的零宽区间或 producer digest 不证明 Q_a 真实包含；记录完整政策也不证明该政策是全策略最优。gamma／eta／fees／completion losses 的人工声明都不能替代真实任务偏好或测量。

legacy_observation.observe_legacy_plan 已复用原持久 plan、setup receipt、原 decode／choose 与原 owner 状态；它只输出带明确类型的旧 M4/binary64 完成／holding 证据。进入 TAIL 后只保留历史根区间，当步 current_value 为 None；不能把旧根区间移到已推进状态，更不能改名为新 P256 联合语义评分。

qualified_tail_codec 校验身份、目录、区间顺序、max-lower 选择、gap 与诊断计数关系，但不独立重新计算 ACTION 的 Bellman 递推或终端真实值。因此 codec 通过是保存值的一致性证据，不能单独作数值包含性的独立 oracle。

源包：[完整 31 件容器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/four_modal_selection_increment_v2/source_v2/COMPLETE_SOURCE_PACKET_V2.json)。重点函数：selection._pick／select／replay；owner_observation.capture／require_current；legacy_observation.observe_legacy_plan。六个合成测试定义本次和所读新增 source-only 记录均未执行。

## 5. 确定的 MP1 接线缺口

固定提交中的 modality_portfolio.rs 仍硬钉预算 351232 MAC、初始化 3584、最多两次 refine、每次 refine 8704，以及四输出 Emit。原自然链的完整费用为 (4726272 MAC,28 neural calls,619 events,68688 output bytes)，有 initialize/readout/advance/stop 与 H36 WAIT，坐标为 text/image/speech/video。它们与 MP1 的 Emit/text/audio/image/video 不能只改名互换；speech→Audio 的具名映射和 image/speech 次序也必须明确。

独立新 Q32 blob 的 decide 接收 caller-supplied bounds，未调用 NDU evaluator。Q32 端点范围小于 2^36，转 f64 并除 2^32 可精确表示；2^-32 网格大于原 owner 的 1e-12 排序容差。本次未发现最大下界选择或局部 gap 的数值排序错误。它先在克隆 owner 上 choose、检查选择一致性，最后 checkpoint 后才替换活 owner，拒绝不会提前改活 owner。

两处必须保留的来源边界：

- ResearchPortfolioContextV1.state_id 在新 decide 中没有被读取；这里只比较完整 MP1 snapshot 和 binding_digest。state_id 不能作为已经验证的真实状态映射。
- 六个合同 digest、bounds.source_digest、confirm_* 的 execution_source_digest 都主要是非零声明与 snapshot 绑定；未建立“这个真实 evaluator 在该原 owner 状态产生了这些 bounds／这些真实输出”的可核验关系。source_digest 与 evaluator_source 可以具有不同语义，不能简单要求它们相等；必须定义并验证两者的来源关系。

这不是已声称会自动认证的接口被发现违反了承诺；源注释已限定为声明。它是实际接自然后端时仍然缺少的必需层。不得让文档将这些字段升级为认证 receipt。

原 research_joint_portfolio.rs 有调用 fixed joint entropic evaluator 的另一条 opt-in 路径；这不等于新的 Q32 blob 已调用该 evaluator，也不等于 ordinary Agentd 已采用。

可复核源码：[原 MP1 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-ndu/src/modality_portfolio.rs)、[原研究接入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/codex-rs/hepta-agentd/src/research_joint_portfolio.rs)、[独立新 Q32 blob](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/f697a4e3e2e20da2a0fdbcbeddfb7be85fb7c5af)。

## 6. 原计划、WAIT 家族与目标换版不能略过

four_contract.ndu_legal_actions 要求非 tail 时 sum(progress)==slot；一旦 tail_mode=True，不再列 service。controller_state.choose 此后固定 TAIL→WAIT。因此原冻结策略家族是“没有 WAIT 的服务前缀，随后不可逆全 WAIT 尾段”，不是任意 WAIT 后恢复服务或获得新信息后重规划。

这并不说明旧受限家族计算错误；但“当步目录完整”不能单独证明该家族对更宽策略无损。若要声称更宽最优性，需另给条件与证明。controller_state.audit_control 还逐条按原持久 plan 重放动作、进度、tail 和费用；仅替换 step 的一行 choice 会与原审计合同冲突。

completion losses (0.6,0.3,0.4,0.5) CU 是原声明偏好，不是 NLL、MSE 或语义质量测量。原目标在固定请求／quotes／无新信息／执行成功条件下只依赖完成进度；新联合 report score 对内容有依赖，不能沿用同一个旧 objective 身份。选择入口现有 OBJECTIVE_REBIND_REQUIRED 拒绝应保留，不能为了接线改成宽松通过。

新 Decision 最大 512KiB；旧单 controller snapshot 上限 4MiB、全保留 payload 64MiB。36 次记录不能只凭单条上限认定可持久化。新代码明确未做 storage admission；未来须在原存储合同中先核完整历史增长。当前没有理由把这笔新增求值／记录／失败清理成本视为零。

## 7. 联合有界 DAG：数学条件成立的范围

已完整读六份新增生产文件、七份继承运行源码及测试。admission 先检查整图再评估任何叶：节点≤257、边≤512、每 chance 子节点≤256，children 严格早于父节点且无重复，所有结构节点从末节点可达（包括零质量边）。law 与 fee 为规范精确有理数，分子分母≤32bit，行和精确 1；fee≤1/32，叶 fee=0。叶报告、共同点、paid face、context 与 label 轴逐项固定。

其求值对象是一张**完整固定 P0 的 Chance／ScoreLeaf 图**，不是一个含 max／argmax 的策略搜索器。值递推为：

```math
 \mu=\sum_i p_i v_i,\quad \Phi(v)=\mu-\beta(\sqrt{1+\operatorname{Var}_p(v)}-1),\quad h(u)=(1+\rho)u+\lambda\log\cosh u,\quad u=h^{-1}(\Phi(v)-c).
```

在原精确 binary64 参数解释、M=9、beta*M<1、固定 law 与 fee 的前提下，Phi 的偏导 r_i=p_i[1-beta(v_i-mu)/sqrt(1+Var)] 非负且和为 1；h 的导数正且大于 1。因而端点单调包络、signed gradient 的非负系数组合与 [-1,1] 相交有数学根据。fee 上界低于 9(rho-lambda)，与原 [-9,0] 不变域论证一致。本次未发现这些声明域内的必修算术错误。

源码保留每个概率的外向 P256 区间，不做近似重归一；mean 与子值 hull、variance 与 [0,81/4]、tilt factor 与 [0,2] 相交。叶先用精确 Fraction 计算配对 report 的有界二次 score，再向外转换；它不把 ambient gradient 当作改变概率律、fees 或离散行动的导数。

所有叶使用同一调用者 Work，随后拓扑 backup；没有新建／清零预算，原异常及 traceback、已返回叶与 provisional 保存。逻辑预留上界 51654472 只覆盖声明的计量模型，不能作为 CPU／wall／内存或物理费用保证。inspect、Fraction、SQLite、Torch 验证和原子 elementary 调用仍有合作式检查之间的时间；真实 deadline 超时行为未在此新源码运行。

Evaluation 的 representation_error、calibration_coverage、physical_cost、robust_lower_bound 保持 None，execution_permission 为 DENY_ALL。没有 MP1/Q32、TV104、Gap22 实际调用、robust-law selector、fullface optimizer、自然 producer、neural training 或普通 dispatch 接线。

8 个测试定义计划 10 次 evaluate（4 返回、6 拒绝／注入失败）、6 次原叶调用、4 backup、8 Phi、12 moments、4 inverse；全部仍是未执行计划。手算 -9/16 与 (3/4,-3/4) 的叶 anchor 不是独立根求解器。此前旧叶或旧 arithmetic 的资格不能继承为这张新 DAG 已运行。

来源：[DAG root 源码审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/ROOT_SOURCE_ACCEPTANCE_V1.json)、[独立 peer 全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/independent_peer_v1/INDEPENDENT_SOURCE_PEER_V1_ZH.md)、[完整 32 件容器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/source_v1/COMPLETE_SOURCE_PACKET_V1.json)、[原测试计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/source_v1/TEST_PLAN_V1.json)。

## 8. 最小实质续接建议

这些是后续可审的改动方向，本次未改源码、未添加测试或 runner。

1. **先固定 producer 关系。** 将完整 evaluator 输入／P0／reports／weights／paid face／fees、真实 owner 快照和输出记录形成有明确定义的结果类型；验证每个合法动作所对应的完整 continuation 语义。state_id 与 source_digest 应通过已定义映射与原记录关联，不能只增加非零检查或把外部同意写成证明。
2. **保留原唯一 JointOwner。** 新版 choose 必须与新版持久估值／历史审计一起设计，不覆盖旧 plan 记录。实际 effect 仍经原 quote→admit_batch→execute_admitted→complete_batch；拒绝过期 epoch、被停止状态及余额变化，不复制一份 MP1 余额冒充原资源 owner。
3. **单列当前权限与撤销。** 当前选择记录没有执行权限。需要执行的调用者必须在原准入事务内验证完整前件；恢复后的旧句柄必须拒绝。若要求执行中的取消／撤销，先明确已有 pending 状态与取消窗口，不能靠新快照摘要宣称解决。
4. **补可核的求值和存储费用。** 原 MAC 四轴、求值逻辑 units、native W、wall／I/O／序列化／数据库及新记录保留量分别记账。先证明原 snapshot／retention 预算能容纳新版历史，并保留所有未知费用。
5. **将有限数学资格与产品资格分开。** 最小后续检验应针对完整目录拒绝、明确源／状态映射、fee／law 变化拒绝、stale epoch、pending／failed、提交未知不重做、storage 满和终态禁止再推进；数学值／梯度须独立参考，不能只用同一 codec 自证。自然 heldout、共同语义输入、实际下一请求全成本和多轮退化恢复另需新证据，不重用旧失败面板当新样本。

最短现实方向是复用已有四模态 owner 的明确版本化选择／审计边界。若坚持原 MP1 owner，必须先解决其硬钉 profile 和生命周期与真实服务的冲突；增加一个 ack 调用或 Python→Rust 类型转换不足以闭合。

## 9. 对原五项 blocker 的最小结论

| 原 ID／能力 | 可新增记录 | 本次不能关闭的条件 |
| --- | --- | --- |
| B09 四臂反事实与 NDU 数值语义 | 固定 P0 图／局部区间选择的可审源码与条件数学；旧实际计划观察入口 | 普通下一请求的业务净收益、真实 utility／law 校准、全成本与较广策略最优性 |
| B10 普通 worker 到 durable learner | 原真实 Python 研究 owner／预算／批提交链已存在；新只读选择 seam 明确 | 普通 Rust worker 的实际 HCSN forward／FinalUse／learner／allocator／Credit／持久采用闭环 |
| B12 Credit actor 新生产接线 | 研究资源预算、pending／receipt／outbox／epoch 恢复语义可复用 | 真实业务 allocator／learner、原权限生命周期与 Chain Credit 结算；逻辑花费不是付款 |
| B28 同一双仓普通业务完整循环 | 可明确复用的组件及待接边界，不再把原后端写成不存在 | 同一次输入→评价→发布确认→采用→下一请求→冷重开→结算的完整共同证据 |
| B29 去中心化持续 RSI | 有界条件评分／梯度与原有限恢复记录 | 自然 heldout、独立 operator、多轮稳定净改善、退化恢复与可扩展资源证据 |

原 B08 自然质量失败及 B29 的 dense64／renewal／regime 等失败，不受这些 SOURCE_ONLY 增量改变。本审未复跑它们，也未产生新标签、训练权重或自然样本。

## 10. 可复核读取范围

本页附完整来源 pins 与函数定位。83 条来源记录含重复容器副本：60 条记录标为全文语义阅读，对应 52 个不同 SHA256；另 2 条是完整 JSON 容器解析，1 条仅指定证据／限制字段阅读，20 条只核身份。两个容器的 31+32 个内嵌成员已逐件重算 UTF-8 长度和 SHA256，差异为 0；这不是 63 个科学案例或 63 件语义全审。

原件引用及归属保持：a968 目录中的材料可能冻结更早 6c0a7d80… 原来源；本审没有把 basis/source_readback 当作已经可运行的 import 闭包。旧 Torch、模型 store、native runner、private inputs、三大历史 QUALIFICATION 原件未形成新的可执行资格。

MP1 独立子审阅和本审直接读到相同源文本，结论没有当作额外执行样本。独立 MP1 blob 的声明路径缺失仅限已指定路径和固定 ref，不推出全仓不存在其他 caller。

本 Page 为新增私有审阅交付，不覆盖原源码、主 Page、31 项台账、Git 或 Library。