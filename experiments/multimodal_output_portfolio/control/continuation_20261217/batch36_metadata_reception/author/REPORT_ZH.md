# B36：原生 forward、数值权重与 checkpoint 消费链静态审计

## 结论与范围

本批固定读取 50 个原文件，共 **418,691 字节、11,125 行**。新的可回收阅读证据为 102 个完整段；另有 2 个真实截断显示，原段保持零信用，由新编号 103/104 原字补全。原目录、阈值、模型权重、研究结果和生产代码均未改动。此次没有运行模型、项目代码、测试、H、云任务或 Git ref 操作。

直接结论是：**仓库确实存在数值权重加载、实际 forward 和持久状态恢复的实现**。这些实现的对象并不相同，必须按具体链路描述；本批不能把某个 owner 的存在、某个 NDU 命名字段或一个 QA receipt，合并成“四模态 encoder→全局递归 NDU→训练更新→生产推理已经接通”的结论。固定源版本为 `9b849ab60cb26677831b3fcac409317093e9585e`，树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`；所有源身份和可见行段在本包独立文件中列出。

本批提出两项最小普通正确性修复，已生成独立 postimage 与 patch，**尚未应用、编译或运行回归**。完整新覆盖仍是 ROOT 待验收候选，不能替 ROOT 提前增加正式覆盖数。

## 1. 直接有用的实现证据

| 消费链 | 本批确认的实际行为 | 能力边界 |
|---|---|---|
| learned R19 | LEARNED2 读取完整 Q、编码/发射/通道及 H0W/H0B/H2W/H2B 数值；真实 40→32 tanh→4 FP32 head；owner 持久化信念与分阶段决策 | 是四符号、四地址的有限模型。选择准则为观测后正确概率收益减费用，未在这条链内看到非线性递归 NDU 或 optimizer |
| native task bridge | JSON checkpoint 读取 norm 与 w,b,v,c；执行 residual MLP；FrozenModel 实现原 NeuronModelPort，Owner 调用原 NeuronRuntime | 外部 cell/public state 摘要只绑定证据。receipt 明确 native_physics_executed=false、production_activation=false、DENY_ALL |
| task native loop | 加载 public、policy、content，实际 policy 67→24→4；Value 分支在原 ModelPort 内执行 cell query、forward、action selection，选 READ 后才调用 content.read | Fixed/DirectFixed 不执行 critic。仅有限 task/cell 数值输入，恢复限于已确认同步动作边界，未见全模态训练更新 |
| numeric R19 | 40 状态 full/killed CTMC 与有限时隙 Bellman 递归；owner 消费模型、推进实际信念并读取动作回执 | 目标是期望正确概率减费用/时间成本；工程 FP64 误差合同不等于严格实数区间证明 |
| R13 / Q24 | R13 保存完整 Q、状态、暴露量、计数与随机状态；Q24 保存每地址概率、support 与误差并实际恢复 | 是数值模型与执行状态，不应仅因叫 checkpoint 就认定为神经训练权重或训练 optimizer state |
| R18 durable owner | 从固定 Job 读取帧，校对前状态后保存预给 frame.after_state，provider 持久化计费与回复 | owner 原注释明确 numerical state 是 opaque Python receipt；不是这段 Rust 新执行的数值 forward |
| R22 sensitivities | 固定九物理坐标构造有限生成元及 9×2001 导数；另一程序输出五价值通道与 5×10 导数 | 固定参数箱/continuation-only profile，不是本项目完整 HJB、自由边界或全模态梯度后端 |
| unknown-generator R19 | 六 WRITE 的平滑计数拟合初始/转移概率，在有限补全空间计算 posterior | 确有统计参数学习，但源码明确是普通 transition mixture；24 维合成 token 世界不是自然四模态训练 |

具体源证据：learned [model.rs 65–312](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/learned_native_r19_20261102/model.rs#L65-L312) 与 [learned_owner.rs 299–457](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/learned_native_r19_20261102/learned_owner.rs#L299-L457)；bridge [model.rs 27–161](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_task_bridge_20261031/model.rs#L27-L161) 与 [owner.rs 147–208](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_task_bridge_20261031/owner.rs#L147-L208)；task loop [port.rs 44–117](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/port.rs#L44-L117)、[owner.rs 265–415](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/owner.rs#L265-L415)；R18 [owner.rs 114–201](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_owner_r18_20261101/owner.rs#L114-L201)。完整逐文件解释见 SOURCE_READ_NOTES.json 和 TRAINING_CONSUMER_CHAIN_ZH.md。

## 2. 两项最小普通正确性修复

### F36-01：聚合概率质量需要单独拒绝非有限结果

R13 core 的 probability_mass 已检查每个元素有限且非负，但 compensated_sum 的聚合结果仍须满足有限性。原检查仅为 `(mass - 1.0).abs() > MASS_TOLERANCE`；有了逐元素有限性，不能在逻辑上省略聚合结果的有限性要求。原 NaN 比较本身不构成拒绝条件。

最小 postimage 在原 Normalization 分支加 `!mass.is_finite() ||`。不改 MASS_TOLERANCE、不重归一化、不扩大输入域、不改变传播/工作预算。受益调用包括原 core、prepared apply 及通过 C ABI 暴露的数值路径；此结论来自静态控制流，**没有执行边界构造或声称历史实验已发生错误**。[原 core.rs 25–44](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/identified_content_r13_20261101/native/core.rs#L25-L44)

原 blob `76a39ffd78be92601b9a48af7c375d30133046e4`；独立 postimage `4ac8c43df4ce462f649b429b93201f317b80f71e`，6,194 字节。原文件未覆盖。

### F36-02：空白 tape 记录应走既有 Result 错误通道

learned R19 的 forward CLI 对每行 split_whitespace 后直接访问 p[0]。空白记录没有首字段，当前控制流不会先走正常 ensure/Result。最小 postimage 在首次索引前增加 `ensure(!p.is_empty(), "empty tape record")?;`，保留既有 main 受控错误退出、合法 WORLD/QUERY 处理和 create_new 输出语义。

这项修复不静默跳过空记录，不把空文件等同空白记录，也不改变已经写出的前缀输出或物理/模型条件；这里只解决普通文本入口的错误表示。[原 main.rs 16–44](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/learned_native_r19_20261102/main.rs#L16-L44)

原 blob `0fd880b8e0f5e6f1a891c5131e32a77643a0d129`；独立 postimage `1c8bb3b4185e6f6036f313fcbfb64c0724906670`，2,550 字节。两项合并 patch `ac0f717998739dde40be898b7263f7362a1ae0f3`，1,148 字节。

两处修复的原函数、postimage、消费者范围与原门要求均已列出。源码提案不是测试通过或部署成功；ROOT 决定何时应用、绑定实际构建入口并运行原门。

## 3. 本批纠正的能力表述

**状态恢复有多种不同含义。** R18 owner 直接接受固定帧给定的 after_state；R13 恢复完整 CTMC 数值状态；learned R19 另行读取真实权重；task native loop 则把 policy/content 身份与 task/cell/native frontier 一起核对。这些层次均有用，但不能互相代替。[R18 owner 136–179](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_owner_r18_20261101/owner.rs#L136-L179)、[R13 checkpoint 18–112](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/identified_content_r13_20261101/native/checkpoint.rs#L18-L112)、[task owner 87–262](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/owner.rs#L87-L262)

**传输复用不证明 producer 兼容。** R19 引用了 R18 的 mailbox rpc；本批完整读取的 R18 serve 实现 LEASE/CHECK/CALL，按固定 Job 查找效果。R19 所需 OPEN/ACT/SUBMIT 的动态物理 producer 不能仅从这个 rpc 引用推出。[R18 provider 128–174、265–298](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_owner_r18_20261101/provider.rs#L128-L298)

**NDU 命名字段并不自动执行效用递归。** native bridge 的 ndu_snapshot_digest 来自请求序列化；task native loop 来自 before state 序列化；production bridge 的 ndu_digest 等于 objective。它们提供身份绑定，未在这些赋值处执行本项目的 NDU inverse/聚合/优化。[bridge owner 155–170](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_task_bridge_20261031/owner.rs#L155-L170)、[task owner 318–336](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/owner.rs#L318-L336)、[production bridge 124–137](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/production_bridge_r18_20261101/bridge.rs#L124-L137)

**未知状态不能以恢复名义自动重放。** task owner 在 native tick 前置 poisoned，候选 task/cell/content 保存成功后才解除；打开时拒绝 pending、不匹配 frontier 和未知 genesis journal。源已经明确恢复范围是“已确认同步动作边界”。本报告保留这些边界，也不会把内部 candidate 的可失败修改描述成原 owner 状态已持久化出错。[task owner 107–112、202–240、298–394](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/owner.rs#L107-L394)

**资源声明与实际测量分开。** bridge 的 resident_bytes 是 checkpoint 字节数，task port 是数组大小估计；它们不是 measured RSS。analytic head 的源另有实际 /proc 读取逻辑，也只能证明该调用存在，不能据本批静态阅读填入新的测量结果。原 receipt 成本字段的包含关系同样保留。[bridge model 121–147](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/native_task_bridge_20261031/model.rs#L121-L147)、[task port 90–115](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/port.rs#L90-L115)、[analytic head 105–176](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/experiments/analytic_event_neuron/native_head.rs#L105-L176)

## 4. QA 与既有测试的证据边界

capability_gate 是对固定 v1 原证据的后验 readiness 检查。它从完整 journal 重算质量、费用、coverage、severe 与 CVaR，且明确仍开放因果、独立模态、确认与连续 FBSDE 等条件；不能修改这套旧 gate 的负结论来代表后续研究已通过。cohort_firewall 核的是原两份历史 roster 和可观测图像身份，实际读取 JPEG/RGB/dHash 也不能证明实体或预训练独立。[capability_gate.py 63–292](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qa/ndu-grounded-generation/capability_gate.py#L63-L292)、[cohort_firewall.py 214–584](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qa/ndu-grounded-generation/cohort_firewall.py#L214-L584)

本批读到 12 项 capability fixture、38 项 cohort fixture、10 项 Q24 回归、10 项 native bridge 回归和 7 项 task native-loop 回归。存在这些测试源不等于本轮执行成功；task-loop owner fixture 的 policy 是全零小模型，同测试进程 drop/reopen 不等于新的跨进程恢复实验。unknown-generator 的 audit_reference 允许缺少可选 ARCHIVES 时继续，故 passed 字段必须与 raw_owner_prediction_checks 等实际计数一起解释；本批不声称某次历史运行确实缺档。[task native_tests.rs 177–258](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/task_native_loop_20261031/native/native_tests.rs#L177-L258)、[audit_reference.py 95–123](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/experiments/hcsn_unknown_generator_r19_20261101/audit_reference.py#L95-L123)

## 5. 覆盖、恢复来源与尚未关闭事项

- ROOT 已正式接受到 B33：fixed 1,643、DD25 1,645。原 ROOT_REVIEW blob 为 `d3bbb41017579a7dc47e2f28b9270c63ebb9e86c`。
- B35 冻结候选并集为 1,743；本批新增 50 个不同路径后 fixed 候选为 **1,793**。B34/B35/B36 共 150 路径仍待 ROOT 接收；当前文件不会提前称它们已正式接受。
- DD25 候选为 **1,795**：以已接受 1,645 为底，加 150 个显式同 blob 路径。仅四个 prompt 文件发生变更的完整树迁移证据沿用 `290d327d44097f7da1f6ca7942a703872cadd311`；变更文件不自动获得旧 blob 信用。
- 固定树 12,636 个文件中，候选并集之外仍有 **10,843** 个路径；不是“全仓完成”。这些路径包含实现、测试、配置、数据、文档、外部代码等，不能把总数误称为尚未读实现数。
- 两个非测试 QA 文件 capability_gate/cohort_firewall 已完整阅读，但最初分类合同未恢复。路径并集保留，分类单列未决。48 个可分配新路径为 43 implementation、5 test/support；类别表还需扣除未分配的 2 项，不能伪造精确剩余类别数。
- 第一次缓存丢失前的 50 文件/102 段/4 拒绝只是幸存会话报告，没有重建成原回执。父线程授权后以新身份完成全部阅读并正常 Git 冻结。第二次缓存丢失后，从完整 snapshot `1093d86d8715834d7019dd2f220771013e491edd` 恢复 notes 与 ledger，仅重新传输源字节，新增阅读信用为零。

当前回收 agent 未成功写入本地 Library 路径：一次 bounded metadata 命令在进程创建前失败，未重复探测。本包正常 immutable Git 对象是可回收正文；计划本地路径仅供 ROOT 在恢复后 exclusive-create 或核 identical，不能当作文件已存在的声明。

## 6. 后续固定范围与原门

NEXT_SCOPE_PLAN 已固定下一批 **50 个未读路径 / 378,993 字节**，优先 round9 的实际 cell/content producer、head_learning 合同、RRSNN native/bridge、digital joint/read、unknown-generator 与 planner 消费链。它们尚无本批语义覆盖信用；不会以只抓取 metadata 代替全文审阅。

F36 两项修复适用原根 AGENTS，blob `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`。Rust 用既有 just test 与 just fmt；若未来修改依赖，须按原要求更新 Bazel lock。两目标是 tools 下的独立研究入口，具体原构建/测试 target 仍须在未读的构建/driver 文件中核实，不能编造 cargo 命令或用“metadata 通过”代替测试。GATE_PLAN_ZH.md 明确这一点。本批不改变 deadline、阈值、资格、权限或 UNKNOWN 边界。

完整交付包含 source identities、逐文件语义 notes、完整显示 ledger/零信用拒绝与替代记录、候选覆盖、树迁移候选、静态 postimages、两条最小 patch，以及纯元数据验收合同。ROOT 仍是唯一执行与发布者。
