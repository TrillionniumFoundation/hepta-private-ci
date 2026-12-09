# 持续审计增量：实际状态分化、owner 分支和三项原生失败

本文件接续 [13:37 UTC 的审计快照](../REPORT.zh-CN.md)，保留其当时状态和原件。新增事实来自固定提交、完成的原生执行、Colab 原始产物及本目录记录。GitHub 后续只读快照的时间范围为 **2026-12-09 10:19:34–10:22:56 EST（15:19:34–15:22:56 UTC）**；不能把该时点的 queued 状态当作永久事实。

## 1. 对三个核心问题的进一步结论

**Cell 系统的可学习实现正在补齐，但“真正 RSI”和全面超过普通 agent 的结论仍不成立。** 最新正证据是：原时序核在函数保持的扩宽后，可以通过一次真实 BPTT/Adam 脱离克隆状态。最新限制更具体：当前实验的实际读出矩阵仍精确秩 4，状态分化尚未形成完整可用的新容量。

因此，本轮没有理由因一次机制成功就增加细胞类别。继续采用一个共同 Cell 合同、两个可训练模板和七个职责，分别测量职责数、参数族数、共享组数、实例数。真正需要选择的是每类任务所需的状态、信用时间尺度、读出能力、可迁移性和总成本；生物命名不提供这些量的答案。

框架仍需重整实际数据流与运行装配，但已有 owner 与持久提交能力应复用。对新增 ec884 分支的审计修正了一个关键版本判断：它已有真实 Neuron prepare/commit 消费者，不能继续把 3ade 的缺口称为全仓皆无。仍缺的是生产 producer enrollment、原 Decision/Outcome 与历史输入 trace 的因果关联、独立 CreditAllocator、实时 NDU 调制以及唯一 live ledger 的组合入口。

## 2. 本轮实际完成的工程增量

| 工作 | 实际验证 | 发布状态与限定 |
|---|---|---|
| [独立 head 内宽 #8296](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8296) | 12 个新增与 42 个既有检查，共 54 实际通过；289 项只读检查通过；最后 actual fmt 返回 0 | head 与 recurrent width 分开配置；默认与旧位置参数保持。Rog Python 3.14.4 / NumPy 2.3.5，不冒充仓库 Python 3.12 CI；原 Kaggle 提交 unknown 保留 |
| [SQLite 生命周期 #8298](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8298) | 原 8 项检查中 6 个方法失败、13 个失败事件；修复后 8/8；258 项只读核验；actual fmt 返回 0 | 修正成功连接后初始化异常的关闭、rollback/finally close、fixture transaction/close 顺序；0 次 fit_step/train_candidate |
| [native fixture 可移植性 #8299](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8299) | 第一批 5/9、其余四项在准确 CLI pin 后 4/4；scoped fix 0、最后 actual fmt 0 | 是两个阶段覆盖九个目标，不能写成一次 9/9 或全 49 crates 通过；十个最终源文件与实测源相同 |
| [CellSplit #8290](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8290) | 原报告记录的 journal 身份、目录持久性和组合实测保留 | head 58ec7b3；仍是待合并修复 |
| [population 契约 #8292](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8292) | 原 42/42 实际执行和 168 项只读核验保留 | head 813f003；head-width 与 SQLite 分别基于这条线 |

三个新发布 head 分别是 `dd435cd331e2a70941fdee03967a60eb634f2b7e`、`8feb8a0e732cf088f58d50f15b29475f2bd0ceca`、`3a7065677189570cdebe0d40031106133a54a4fa`。上述 PR 均未因本轮发布就自动合并。下一阶段必须明确组合基线，不能将不同分支的绿色结果相加冒充集成树结果。

原 native fixture 的小进程抽取保留了 7b19 的同一 controlled handler 和断言；不是将一个原本真实的 daemon 覆盖换成虚假模拟。不过这些 controlled fixture 本来就不等于 actual Agentd/Matrixd 完整闭环。独立真实 Synapse 路径及 live adoption 的缺口仍单列。

## 3. CD=0 原核机制实验已经完成

[详细结果与完整原件](../recurrent-state-release/RESULT.zh-CN.md)记录三核、十二臂、十二次真实 Adam，Colab 收集与释放完成；5,816 项只读核验 0 失败。active fresh-state 差约为 10⁻⁴ 至 6×10⁻³，显著大于事前数值 control 界；null 与 balanced 的微小尾数被按原值保留。

这是从前一轮“普通宽化仍保持克隆状态”推进到“存在可执行的状态分化构造”。同时独立审阅从原矩阵找出 U′=[B B]：三个 active 后态均精确 rank 4，固定外生 action 的实数参考读出仍有四维瓶颈。该结论由重复列和非零四阶 Fraction 子式共同支持，不依赖浮点默认 rank 阈值。

短机制实验不支持任务效能或 RSI；confirmation n=0。原 worker NumPy 2.4.6 也与仓库 pin 2.3.5 不同。这不取消原件中的机制观察，但其范围不能写成正式 CI 环境合格。

## 4. 信息容量：把三个不同命题分开

[条件推导](../history-capacity/DERIVATION.zh-CN.md)和[独立数学审阅](../history-capacity/INDEPENDENT_REVIEW.zh-CN.md)区分：两个状态不同、历史映射有更多独立维度、后续输出能够利用这些维度。任意一项都不自动推出其后一项。

对 diagonal SSM，四维输入与两个事件形成八维历史；若原 Wx 可逆、两半 bias 分离、各历史投影满足明确非退化条件，可证明 history→state 的实数参考 Jacobian 为 rank 8。一个四维可微中间编码加可微 decoder 无法在该开邻域精确实现同一八维状态函数。这是对限定连续映射的条件证明，不是对所有离散任务、有限精度编码或普通 agent 的表达能力上界。

小 bias 差会使最小奇异值很小。形式上非零的行列式可能对应无法稳定分辨的方向；后续协议必须在源实际输出上验证有限差分误差与严格条件界。当前 d=3、单短 probe 的 CD 结果没有执行这个八维检验。

原 PRED-1 模拟器的 latent state 只有四种，不能把上述八维历史定理直接用来判定 narrow4 不能完成它。适当的 Bayes/history 对照可能更强，且必须为重滤历史、延迟观测处理和 action 查询支付实际成本。下一任务研究必须将窄体、普通宽体、分化构造和强普通 agent 放入相同总预算；失败尝试、搜索、构造、训练和查询均入账。

## 5. ec884 owner 分支改变了架构接入顺序

[完整 ec884 审计](../neuron-owner-branch/EC884_BRANCH_AUDIT.zh-CN.md)逐树对照 main、043f、checkpoint9、3ade 与 `ec8844c4a4e7ad89dd8b26ecf22407c174db07db`，保留完整差异、源字节、历史归档和失败。四组树都不能互相当成完整包含关系；因此不整树覆盖，也不回退 eval 或本轮 handoff。

实际路径已具备：原 owner 准备不可复制对象，Ready 重验 RunStart/snapshot/deadline，原 owner 消耗同一对象，写 SparseJournal 并对外部 witness CAS；不确定 CAS 保留 pending 并只协调原提交，不再调用模型。这个能力可复用。

生产源码中的默认 `build_neural_plan` 仍产生 Numerical；Owned builder override 与 `into_canonical` 的实际构造目前只在明确 fixture 中。默认启动、真实 worker enrollment 与终态学习连接仍未自动成立。历史 Ready、preapproved、direct 的最后选定结果分别为 10、10、11 项通过，不能相加成 31 个独立实验，也不能覆盖后续整树。

进一步的[固定源码因果接线审阅](../neuron-owner-branch/B_CAUSAL_WIRING.zh-CN.md)确认：本次 `intuition_request` 在 Owned Neuron 计算前已预装，正常 `signals_q24` 没有被用来重新生成本次候选 utility 或 assignment_probability。checkpoint 会参与 trace/envelope/dispatch，拒绝会影响运行，但这些作用不等于正常神经数值改变选择分布。preview abstain 当前返回准备失败的 UnexpectedDecision，commit 后的 CommittedAbstention 则保留已经发生的 publication，两者不能混写。

因此还需要真正的后置 Intuition producer：实际神经 prepare 后产生数值输入，在选择前由原 input/reservation owner 持久化并取得原独立证据，再继续原 Intuition、认证与 commit。封闭 prefix/continuation 应保留同一个准备对象与原总 deadline，不再次调用模型。只加 digest、或先完成选择再补 capture，都不能建立这条因果数据边。未来接线验证应在保持非神经输入与原随机抽样一致时，观察真实概率向量和预声明 crossing case 的选项变化；它仍不替代任务收益评价。

普通 terminal 路径已经记录实际子进程 Outcome，不能笼统称为没有反馈；但它没有生产 `CreditAllocationBatchV1`，也没有把对应历史 trace 与当前 NDU/PlasticityRuntime 拼成一次真实学习提案。现有 resolver 的 modulator 是构造时冻结的向量，eligibility 取当前 checkpoint；旧动作的延迟反馈不能因此乘上当前 trace。

正在推进的历史输入 eligibility 候选使用原 owner 持有的 journal，只读恢复明确 tick 的原 trace，并重新核 tuple/generation/anchor/frontier/current authority。它尚未完成原生验证，也尚未加入 chosen action/Decision 的因果绑定；名称已明确为 InputEligibility，不提前宣称 action-specific 学习闭环完成。

live ledger 是另一个独立接口问题：普通学习路径持有唯一 LedgerWriter，不能再重开同一活跃文件或创建影子 ledger 来绕过独占性。下一适配应借用原 owner、在有界锁内完成 currentness/admission，锁外等候外部计算和独立签名；准备对象、真实终态、信用分配、模型提案与最终采用分别保持原职责。

## 6. Handoff 四项通过之后，全 Agentd 包仍有三项真实失败

两处必要输入交接的 v3 四项回归已通过，但后续实际全 Agentd 包为 **406 executed / 403 passed / 3 failed；Nextest 另外报告 9 skipped**。原 `just test` exit 100；收集 wrapper exit 0 只代表收集完成。[完整归档](../handoff-project-v3/handoff-full-project-v3-originals.tar.gz)及[原 JUnit](../handoff-project-v3/originals/native-agentd-project-v3.junit.xml)已经保存。

| 原失败 | 已能确定的范围 | 尚未确定 |
|---|---|---|
| dense_cell_head_publication_one_fit_current_shadow_and_refusals | `Authority("Unavailable")`；保留根显示 from_registry 初始化尚未完成，原失败实际 0 fit、0 shadow | 哪次时钟／持久 acknowledgment 判据拒绝 |
| five_real_agents_survive_one_automation_store_failure_without_peer_stall | Agentd bounded response frame 检查失败 | EOF、超长还是缺换行；具体 method 和 server 所在阶段 |
| five_real_agents_survive_daemon_restart_and_isolate_one_agent_release_changes | Supervisord bounded response 检查失败 | 容量、处理时限、写入或其他来源 |

前一次短 TMPDIR/CLI 修正不能被重复用作这三项失败的解释。被改动的 handoff 文件与这些失败路径存在共同运行上下文，但没有足够证据直接断言因果回归或无关 flaky。

原 dense 文件含 lease/frontier，却没有 memory-cut 初始化后的存储与训练意图；它约束了失败阶段。最后 clock floor 与测试结束的时间差不是 fsync 实测耗时。原 systemd unit 已回收，读取不到 peak/OOM；默认状态值不能证明无资源问题。[只读诊断与原件](../handoff-project-v3/initial-diagnosis/DENSE_READONLY_ANALYSIS.json)保留这些限制。

下一诊断 overlay 保持原 2 秒 connection timeout、authority clock 采样/CAS 次数、测试断言与 retries=0，仅记录失败 method、frame count/newline、最后阶段、已有时钟采样和本作业资源状态。三案例单独复现即使通过，也只表示该次未复现，原全包失败不会被删除。

## 7. 七类职责的下一步因此发生哪些变化

| 职责 | 现在最有价值的下一项 | 采用门 |
|---|---|---|
| PERC | 在真实输入交接后测必要信息保留；加入不可由标签猜测的模态/时序扰动 | 与普通表示同预算比较；稳定拒绝缺失或越期输入 |
| MEM | 先完成有期限、同模型解释版本的历史 trace 读取，再测使用收益与恢复 | 冷恢复与原 owner 一致；历史不可得时拒绝；不能用最新值补历史 |
| PRED | 在原时序核上分开检验可达维度、条件数、读出，再做真实行动后果任务 | 窄体、普通宽体、强 Bayes/agent 对照；含查询和失败总成本 |
| CTRL | 把分化、学习、查询与不采取变化都作为有成本选择 | 无新增信息时不付费；保留旧能力、预算与延迟边界 |
| ACT | 把真实 Decision、已提交 tick 与原 Outcome 建立持久因果关系 | 重复反馈不重 dispatch；authority、RunStart 和 FinalUse 保持独立 |
| VERIFY | 对状态、读出和任务三个主张分别建立反例；定位真实 runtime 失败 | 独立评价、原失败保留、未选择数据上的确认；不把日志齐全当任务有效 |
| LEARN | 用真实独立 CreditBatch 与 live owner 做新 NDU/Plasticity 接入，再研究改进规则本身 | 同预算多代净收益、共同祖先与强普通对照；无收益可拒绝采用 |

这不是新增七套大型系统。七类共用可版本化状态、有限资源、恢复和学习材料合同，允许多个职责共享一个可训练模板；参数族或实例数只在实际任务需要时增长。[原七类开发计划](../SEVEN_CELL_DEVELOPMENT.zh-CN.md)仍提供各类具体候选和评估方法，本表更新当前优先级。

## 8. 尚未闭合的实质距离

目前仍未具备：可用新历史容量的源数值证明、实际任务净收益、普通 daemon 的完整学习闭环、独立确认样本、多代改进规则的净收益，以及已通过 required CI 的组合树。已修复的工程缺陷、完成的机制实验、历史分支已有能力和未实现的研究目标必须分别记账。

本次 GitHub 快照仍见六个 PR 的 18 条 workflow queued。#8290 的包装接口只返回两条，直接读取第三条 run `48296409009` 确认同样 queued；没有把接口遗漏解释为工作流消失。main 仍是 7b19。快照原响应位于 `ci/`。本轮未取消其他人的作业、反复 rerun 或弱化 required checks。

本检查点没有宣布连续 20 小时已完成，也没有建立每小时两项自动任务。后续持续工作由原始源码变化、推导、真实执行和保留的失败说明；运行时长本身不充当方法论或能力证据。

## 原件压缩说明

[CURATION.json](CURATION.json)逐文件保留来源、原始 bytes/SHA、存储 bytes/SHA。仅两件原 JSON 因单文件 512,000 B 政策采用无损 gzip：完整 CD verifier JSON 与 ec884 全树比较 JSON。历史 Rust/TOML/Cargo.lock/AGENTS 副本增加 `.txt` 后缀，五件历史 `BUILD.bazel` 副本以 `ORIGINAL_BUILD_bazel.txt` 文件名保存，字节不变。这些是审计数据，不能让仓库 formatter 将其当作新 Rust workspace 或当前构建配置。原源副本、历史失败、registration、原测试日志都未改写。[恢复工具](restore_original_layout.py)先逐件核 SHA，再在一个新目录恢复完整原相对路径；它不执行原源码。恢复后可运行各自只读解析器，这些复算不增加训练次数或科学确认样本。
