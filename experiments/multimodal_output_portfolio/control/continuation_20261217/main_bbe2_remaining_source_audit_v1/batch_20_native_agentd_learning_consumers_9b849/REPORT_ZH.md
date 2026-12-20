# Batch20：native head、agentd、learning/objective/credit 消费链全文静态审阅

## 1. 结论与覆盖

本批完成固定 9b849 快照的 50 个未读源码文件：749,409 字节、20,529 行、119 个完整可见片段。1 个截断片段整段零信用并补读。源码分类为 4 个 example、7 个 implementation、39 个 test/test-support。正式前置覆盖为 ROOT 已独立接受的 943 个路径；本批精确并集为待验收 993。原全树 12,636 文件尚未全部语义审完。全部身份和逐段证据见 SOURCE_IDENTITIES、READ_SEGMENTS、SOURCE_READ_NOTES、CURRENT_COVERAGE；不能以本报告替代这些账本。

本批新确认 1 个普通功能缺陷：运行中关键 cognitive owner 被移除后，readiness/admission 缓存没有同步失效。另有 7 组实现能力与证据范围结论，没有把 fixture、默认忽略的真实 provider smoke、source 中保存的数值期望或静态回归设计写成执行成功。没有运行项目、模型、测试、H 或任何科学任务，没有改生产源或 ref。

对研究主线的实际意义是：仓内已有受限数值 head 加载与 forward，也有部分人工数据拟合→registry→ranker 消费链；当前所读 agentd/H7/plasticity 产品测试仍没有把跨模态 encoder、NDU 学习、参数更新、checkpoint 冷加载和下次真实 forward 连成一次已运行的产品闭环。应该保留已有实现的正面证据，同时逐个补齐缺口。

## 2. F20-01：required cognitive owner 运行时退出后的就绪状态

state_control.rs 明确 cognitive store 是 critical owner，可选 automation store 则允许降级。Health 和 SessionIngress 在 148–204 行根据 lifecycle、appserver、critical_stores_ready、revocation、ports、admission_open 和 fenced 计算就绪；cognitive_error_response 在 1037–1058 行遇到 Unavailable/Corrupt 时执行 self.cognitive.take，再返回 cognitive_control_unavailable。该分支没有把 critical_stores_ready 或 admission_open 改为 false。原 blob 为 d66cd28af2febb3dffd8ccdfba71bc607fce3ab8。

为排除仅凭局部代码误判，补读已接受的 state.rs 与 runtime.rs。state.rs 的 refresh_generation（378–464）刷新 registry/roots/budget 与代际，没有根据缺失的 cognitive handle 重新计算 critical readiness；mark_runtime_prerequisites_ready（490–500）在启动时读取 handle，后续 appserver ready（502–519）仍使用缓存。runtime.rs 的启动（190–211、240–307）只做一次 prerequisite 标记，generation monitor（441–485）检查 fencing、generation、过期 run 和首次 appserver probe，没有同步上述运行时 handle 撤除。两旧文件的范围引用均为零新增覆盖，身份分别为 3f95e32841ce326f80be77dac9e0279d1602351b、03c44e6e8dab34632e9a85ecbbf8be2d2ed4b0d3。

因此可确认一个静态普通错误链：原 ready 的 generation 进入该 store error 分支后，cognitive owner 已缺失，Health 仍可能使用旧 critical=true 返回 ready，SessionIngress 也可能继续交付 appserver path。run admission helper（state_control.rs 1224–1236）只检查 Running、appserver 和非 fenced，plasticity helper（state.rs 629–635）同样弱于完整 readiness；只修 Health 文案不能闭合新工作的实际准入状态。此结论没有执行故障注入，不声称线上已发生或已观察后续工作启动。

现有 cognitive_product_e2e.rs 的 1372–1445 行只验证 critical owner 启动失败时，所有 profile 在 provider/socket 之前拒绝启动；1447–1732 行则故意验证 optional automation runtime outage 不损坏 required readiness。1293–1313 行的外部 federation source 不可用也不等同于本机 critical owner 失效。这些正常降级语义必须保留。

建议的最小功能修复是 owner-local critical unavailable transition：统一关闭 critical readiness、新 SessionIngress 与相应 fresh run/plasticity admission，保留当前代际和租约真实状态，保持已有 pending/UNKNOWN 的对账路径。不要无条件套用代际 fencing，也不要把 optional automation 或远程 source 不可用升级为整机 critical outage。REGRESSION_PLAN 给出普通 typed-error fixture 和冷恢复验证要求；本批未生成或应用生产 patch。

## 3. 实际数值 consumer 已在哪里，encoder 还在哪里缺失

native_task_head.rs 的 108 行 example 是真实的 native f32 head 路径：从 manifest/weights 加载、读取已经编码的 feature row、执行数值 forward、输出结果。它没有重新实现文字、声音、图像或视频 encoder，也没有训练参数的更新。memory_cell_read.rs 则从实际 Q12 artifact 加载，既做每行 diagnostic predict，也驱动 runtime owner tick；不能把两者合计称为一次 forward，更不能把 calibration/abstention 误读为高质量生成。head_contract_merge.rs 计算并合并 Q48 Gram/RHS 充分统计量，没有求解参数、安装模型或赋予训练权限。

hcsn_pen_runtime_tests.rs 及 support/rejection 文件进一步提供实际固定 head 消费链的测试定义：固定 16 维 pen state → LoadPenPhase → logits/spikes，与保存的参考做误差/排序断言，同时保留 source 撤销、资格和 shape 拒绝。这是受限 pen 模型；fixture 中人工设 appserver ready 不等于实际 App Server 资格。源码中的数值误差期望不是本批新测量。

cognitive_context_budget_tests.rs 提供另一种真实数值路径：对人工评分样本调用 fit_tabular_operator_strict_v2，编码参数 payload，经 registry 和 PinnedCognitiveRanker 冷载入，再用于 retrieval 排序。它证明 numeric payload consumer 不是只有摘要文字，但数据是 fixture，不能代表真实用户反馈训练、NDU 优化、跨模态 encoder 或泛化质量。其他 cognitive_context/HNMF/retrieval_learning 测试主要检查 context budget、选中模型、permit、retrieval 与 assignment sink 的一致性，需分别理解。

native_task_head_pool.rs 为同一 frozen head 创建独立副本，固定 cell 数 1/32/256/4096、地址空间限制、proc 统计与 dispatch loop。它定义容量/读取观测方法，不证明有 4096 个独立训练模型，也不是本批实测的 RSS、吞吐或质量结果。详细范围见 F20-02/F20-07 及每件完整语义笔记。

## 4. H7、plasticity、objective 到数值更新之间的边界

plasticity_runtime_lifetime_tests.rs 的长期 owner/restart 场景并未产生学习参数更新：其明确断言 Update 数为 0，结果为 NoAdmissibleUpdate；可恢复的是 proposal/receipt/topology 身份和 owner 生命周期。plasticity_process_e2e.rs 的实际子进程测试定义检查 ready 与四个持久文件非空，没有证明 trainer 跑过、candidate 改善或权重被安装。

intelligence_product_tests.rs 使用多个 owner 的小维 sparse tick 与合成质量。真实 append outcome 的分支另受 qualification-legacy-learning-write 控制，不能把默认准备/context 路径表述成生产 learning 写入已经开放。neuron_runtime_tests.rs 仅 42 行，检查类型和 stub backend 拒绝；文件名本身不是运行真实神经模型的证据。

cognitive_product_e2e.rs 的 H7 断言只要求 start/terminal 观察轨迹，并明确没有 production、KG-write 或 external-effect authority。这里没有 H7 outcome→因果样本→梯度/参数 group update→candidate checkpoint→实际下一次 head forward 的数值闭环。这与前批发现的反馈接线边界一致，不重复把同一缺口登记为新的独立缺陷；本批补足了消费者测试的证据。

objective_input_tests.rs 的正常 control/AuthBus/durable ObjectiveStart 链确有实现：capture queue 暂满时保留 durable admission，释放容量后 exact retry 可重捕获。objective_input_replay_tests.rs 对 MemoryReplay 的当前 grant、workspace、purpose、revision 和 scope 做核验；撤销只阻止未来 export，不抹掉此前已发生事实。decision_replay_binding.rs 又将冻结决策证据与独立 source commitment 绑定。它们保证样本 provenance/许可语义，不能单独证明样本足以训练或模型质量变好。引用到声明的 sibling 模块没有附带新全文信用。

objective_frozen_credit_tests.rs 的两个 Q24 delta 是合成 preview，不是参数安装。temporal/real-time credit tests 对固定输入做严格因果、单位、clip 和 deny-authority receipt 断言；它们为后续接线提供清楚接口，而不是已经自动执行数值更新。

## 5. 四种“恢复”不能混写

第一种是持久语义记忆。cognitive_store_product_writer.rs 使用真实 DurableCognitiveStore，配合明确 synthetic live authority，验证同一个 active lease、generation 1 的重开、exact cut、remember/correct/forget、rollback 与撤销保留。它的 checkpoint recovery 返回 None；不能据此声称非空 checkpoint 已发布/冷载入。该同代恢复也不能关闭前批 F15 的跨代责任集合问题。

第二种是 compaction checkpoint。compaction_checkpoint_host.rs 有串行 semaphore、当前 writer 资格复核、verified publication/selection、outbox/metric 边界。它服务 cognitive store 状态，不是 neural weights、optimizer 或 encoder 参数的 checkpoint。

第三种是 NeuronRuntime journal/witness/eligibility。runtime_tests.rs 的 929 行覆盖了实际 sparse journal、calibration、sequence/clock preflight、postcommit witness、rollover、chain 和冷恢复。但调用方在恢复后重新提供 FakeModel，固定 drive 和 weights/tokenizer 身份只是 fixture 输入；journal 恢复不自动证明 learned parameter payload 已恢复。

第四种才是可数值重放的 weights。前批 native/Q12 artifact 与本批 head examples 确有加载支持；后续产品闭环还必须把一次训练输出的具体参数、保存、冷载入和消费者 forward 绑定到同一结果链。ROOT 对旧 checkpoint 的完整字节接收只能证明旧文件接收与完整性，不是新训练。

continuous_time_tests.rs 的 clock checkpoint 又属于时间规划：整数微秒差先算后转换，grid 与 age model、generation/writer identity、步长和重启 anchor 有测试。所谓 actual-worker-final-tensors 在该文件是提供的 digest 字面量，没有在此运行 tensor backend。不能用这些测试证明研究中的 NDU utility/hazard 连续归一化或 HJB 求解已被产品实现。

## 6. 普通资源/生命周期合同与未知态

runtime_service_generations.rs 与 generation/retirement/writer_rotation 测试明确要求旧 generation 的 exact acknowledgement 后才接替；timeout、quarantine 或 abort 不是 acknowledgment。128 名称容量、长期替换和 ABI fixture 说明数据结构/生命周期合同，不能当成实测生产 SLO。writer rotation 场景确有 SQLite AutomationStore 与 idempotent task，但并未因此执行真实 provider effects 或安装训练权重。

OperationsHost 将 durable intent 与独立 grant、有限队列和 reconciliation 分开，unknown observation 保持 dispatched。该文件可见 tokio::spawn worker，单独这一局部事实不足以登记新的 lifecycle 缺陷，本批没有把未完成 composition 的疑问当成已确认发现。EvidenceHost/Frontier 做证据 append/验证和恢复边界，不赋予 selection/promotion/release 权限，更不进行模型运算。

control.rs 的 32 个 connection permits、2 秒整段 serve timeout 和短 overload write 定义传输边界；timeout 不是 effects 已取消或进程已终止的证明。cell_inference_tests.rs 把各种 backend error、lost result、late usage、readback 与 pending 保持分别覆盖：缺失、Failed、Cancelled、Indeterminate receipt 都不能自动释放 admission；不能为“继续任务”而直接重跑已未决工作。

durable_control_tests.rs 使用真实 file journal 保存 Assigned、cancellation-await-observation 和 Indeterminate；这属于控制状态。durable_history_tests.rs 的 32/256/1024 history 测量默认 ignored，输出还明确 compaction_implemented=false、concurrent_writers_implemented=false。本批没有运行这些测量，也没有新资源结论。

## 7. 产品 E2E 的正面证据与默认忽略范围

cognitive_product_e2e.rs 确有 supervisor/agentd/App Server 的真实进程接线、SQLite memory/KG 重启保留以及物理 provider request 的 context attachment 断言。这些不是纯字符串占位；但大多数模型回复由本地 mock SSE 产生。remember/correct/forget 写入场景受 qualification-cognitive-write feature 控制；默认只读场景消费 host-seeded memory 并检查 tombstone/currentness。

真实 local-provider smoke 与 external-provider smoke 都默认 ignored。external 场景固定 provider/model 并检查 persisted read-only result，local 场景仅等 Completed，不附加真实文字质量断言。本批只读源码，没有执行这两种 smoke。故报告同时保留真实进程/持久化接线的实现事实和实际模型执行证据不足的范围。

## 8. 前批恢复修复设计、勘误与后续范围

按 ROOT 指示，本批另存 F19_MINIMAL_RECOVERY_DESIGN_ZH.md，保留 F19-01 durable restart cancellation 与 F19-02 spawn-before-lease cleanup ownership 的最小设计和正常冷恢复回归。没有修改共享生产候选，不把静态设计说成已部署，也不借修复放松现行 admission、lease、generation 或 unknown 边界。

Batch19 报告第 6 节把高基数 roster 容量编号误写为 F18-02，正确为 F18-03。旧报告/DEL 保持原字节，独立勘误 ERRATUM_F18_ROSTER_ID_ZH.md 已有正常不可变 Git 5d2f67bf5ff0c72a216ab262811fe8c35f78e301，877 B，SHA256 f9436962033fe24f552d766393e9ee06185baac4d2553cab827f204cd7e24a01。本批不再次编号或掩盖该历史。

下一固定菜单是 50 个未读路径、677,629 B，优先 runtime/readiness fixture、native terminal capture、shared terminal consumers、cell journal/batch/runtime export、learning ledger 与真实 product recovery。NEXT_SCOPE_PLAN 只有身份准备，没有阅读信用。新增文件仍以完整可见逐段方式核验；已接受的 943 原 blob 原样继承，本批后续正式覆盖以 ROOT 独立回执为准。
