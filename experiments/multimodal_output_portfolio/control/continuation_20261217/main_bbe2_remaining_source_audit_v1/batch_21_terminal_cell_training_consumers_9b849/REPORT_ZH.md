# Batch21：终端训练、cell 运算与恢复消费者全文审阅

## 1. 结论与覆盖

本批 50 个固定原文件已经全文阅读，共 **677,629 B、19,069 行、122 个完整可见段**。2 个截断段整段零信用，随后补读完成。前置 Batch20 已由 ROOT 正常验收，正式覆盖 **993**；本批与前置原路径、原 blob 的精确并集为 **1043 个候选路径**，仍需 ROOT 独立接收。12,636 个仓库文件枚举数不变，远未等于全仓语义审计完成。

本批新增一处普通功能问题：**CognitiveTestHost 在成功构造 Self 之前启动后台 task，之后多条错误路径没有明确 cleanup owner**。它位于 qualification/test host，不应描述成已观测的 production 进程泄漏。其余主要成果是把实际数值训练/加载、协议 fixture、NDU 名称及运行时 checkpoint 的边界逐一核清。

本批确认已有真实 terminal tabular 参数训练、发布、文件重载和预测实现。cell 侧也有真实 Q24 affine head 与冻结 F32 task head 数值运算。但现有 cell controller 在 mask、校准和预算检查之后选最大正 activation，输出 one-hot policy；NDU 在该调用链中是非零 snapshot digest 的关联字段。**没有由这些代码推出“已实现 encoder 初值驱动的全模态动态 NDU 最优 output portfolio”。**

所有结果是静态源码与测试定义审阅。本批没有运行测试或模型，没有新科学/H/native 操作，也没有改 Git ref。源身份和完整逐段记录是可独立核验的，不以元数据脚本的 PASS 代替源码审阅或实际实验。

## 2. F21-01：启动中间状态的 task owner 缺口

固定文件 codex-rs/hepta-agentd/src/test_support.rs，blob ac7ba596d49ed5fad98f7a33a9066e71a6ffddef。

141–158 行创建 token 后启动 control 与 App Server 两个任务；160–185 行还会因 App Server 提前退出、socket/health 超时或准备步骤失败返回；187–195 行成功路径才将 handles/token 放进 CognitiveTestHost。清理实现在 291–314 行的 shutdown 与 Self::drop，尚未形成 Self 的路径不会经过它。

静态结论是这个区间缺少显式 task ownership/cleanup。后果是任务可能继续留在 runtime，直到其他停止条件或整个 runtime 结束；未复现、未测存活时长，也未推断任何历史远端失败的根因。

最小设计是首次 spawn 前就建立 owner，立即接管每个 handle，正常失败统一 cancel/abort/join，启动 future 被取消时仍由 Drop fallback cancel/abort。必须区分发出终止请求与已 join 观察完成。保留原 timeout、generation、readiness 与权限检查，原错误不能被 cleanup 成功掩盖。详细顺序和窄回归见 F21_MINIMAL_STARTUP_CLEANUP_DESIGN_ZH.md。

这与 F19-02 的 supervisor spawn/lease 错误属于不同对象、不同文件；与 F20-01 的运行中 critical store readiness 也不同。本批 runtime_shutdown_outcomes.rs 检查的是已经登记到 RuntimeTasks 的任务，不覆盖上述构造前区间。

## 3. 实际数值链：已经有什么，缺什么

| 环节 | 已读实现/测试证据 | 当前结论 |
|---|---|---|
| 原始 observation → encoder | cell.rs 58–150 调用 CellInputEncoderV1，校验字节消耗、维度、范围与身份；cell_test_support.rs 159–173 固定返回 [Q,Q/2] | 可用接口存在，本批测试没有具体可训练多模态 encoder |
| shared encoder → 多 cell | shared_encoder.rs 14–33、146–227 调用一次 driver 后 Arc 共享；输入已为 Q24 features | 共享 owner/driver 合同明确，不能由 trait 存在推出 raw 音视频处理已接通 |
| 数值 head forward | cell_head.rs 45–91、143–212 真正存 Q24 weights/bias 并做 i128 affine；task_head_native.rs 98–292 读取 LE f32、计算 gate/GELU/residual/task softmax | 数值运算不是占位；F32 task 当前严格 text+image feature layout、zero-state、SHADOW_ONLY |
| NDU → policy | cell.rs 171–299 将 ndu_digest 传入稀疏 tick，然后以合法 activation 最大者生成 one-hot | 未在此求递归 NDU、HJB 或多输出份额；需另接数学/数值控制器 |
| 参数 proposal | cell_update.rs 全文明确不改变 live weights；plasticity_tests.rs 41–125 验证真实 group_delta 和 trust-region 投影 | 候选数值更新存在，optimizer/安装/新权重冷恢复没有由这些测试证明 |
| terminal baseline 的 fit/publish/load | shared_terminal_cell.rs 203–499；terminal_cell_owner.rs 27–265、570–765 | 有真实冻结 dataset、fit、参数 bytes、owner 发布、文件冷开和预测，但任务是有限 tabular baseline |
| current-use 与历史 receipt | shared terminal/cross-owner 测试、journal/ledger readback 测试 | 历史 ACK 可保留；新使用仍需当前权限、frontier、artifact 状态，不能跨资格复用 |

6 个 production 交叉源的原 blob 分别为 shared_encoder de693d7e60bbee25ce132f63c6c93d643e65f5a7、cell_head 43e2259fd71a000c953cad69b85f024e506de1e3、cell_update 98450a43ac2306f79dfe309628be23108f020094、task_head_native de86c6716dc495f257f16b3f17fea66d13f7b232、cell 2ed26e46ec0628a227982d1a57d6879074138361、shared_terminal_cell cf41ee70b14473f8c590e3b593b0021642268709。它们此前已经接受，本次 17 个补读范围均为零新增覆盖。详细逐环节说明见 ENCODER_NDU_WEIGHT_CHAIN_ZH.md。

终端正面证据不应抹掉：terminal_cell_owner.rs 确实从初始 read/abstain 均为零的 artifact，经过追加合成 reward、重新 freeze/fit，得到 read 高于 abstain 的数值预测；旧 frozen dataset 不随 append 自动变化。后来通过发布 owner 的实际 snapshot/payload 文件冷载，且 current registry 失效会关闭模型 handle。它展示有限 tabular consumer 的实现链，不是全模态 encoder 的训练成果。

## 4. 评估 fixture 与真实产品路径的边界

cross_owner_terminal_test_evaluation.rs 213–275 手工设定 candidate/baseline 的 7/8 与 1/8 概率。独立 holdout owner、time unit、qualification/selection API 在这套 fixture 中是真实调用，预测分数却不是从已训练 artifact 输出生成。报告可称资格/隔离回归，不能称真实训练质量比较。

runtime_codex_product_e2e.rs 68–203 经过 FleetHarness、agentd、AppServerModelDriver、durable control 与 FinalUse issuer，断言一个 terminal turn 和一次 provider send；205–219 的 provider 是固定 mock SSE。MODEL 字符串 gpt-5.2 不意味着真实在线模型训练或评估。

two_agent_turn_recovery.rs 596–947 定义双 agent 实际进程/持久 queue 恢复路径，但 provider 仍为 mock。A 的期望 physical sends 是 3：被中断的原 turn、恢复同一个 logical turn、再执行 queued turn；B 是 2。该测试保持 logical identity 和 queue 的一次性消费，**不是原 turn 物理发送恰一次**。500 ms stable window 也只支持有限观察，不能推出无限期无重复。

runtime_prepared_tests.rs 开头直接标注模型为 protocol fixture；prepare 确实执行其适配器，drop 不发布，commit/witness 对账不重复模型。这里的真实 journal 和固定数值 fixture 要一起陈述。本批没有任何上述测试的实际 PASS 回执。

## 5. 恢复与资源成本的正面合同

本批 journal 系列覆盖真实文件持久化和冷重开：分区状态、原模型请求、host/native 队列成本、策略 receipt、drive/prediction representation、witness 与当前 frame。容量预留明确包括未完成操作的 measurement 和最终 commit，其他 reset 不能占用其终态空间。

单次与 batch 的队列测量回归将 durable admission 的等待计入 dispatch 前成本，而后续记录成本的 fsync 不追溯计入。未测量 pending 保持 UnmeasuredQueueCost，不能补零或自动重新运行原模型；已保存 receipt 通过原身份 readback 恢复。

只读 journal/ledger API 不确认未确认后缀、不修复 torn tail、不返回过时 prefix 伪装当前完整状态。历史 checkpoint 可按精确原 frame 查询，但不能替换 current checkpoint。SparseCheckpoint 数值状态、runtime binding sidecar、参数 artifact 和缓存 representation 分别是不同对象。

ack_only_recovery_tests.rs 全部数据与凭据明确为 qualification fixture。正常库验证和 owner reservation 限制的是“一次确认既有事件”的权限，不产生新 ledger event、新训练许可或真实观察结果。进程间恢复/并发断言仍是源码定义，本批未运行，不扩展为物理断电测试。

## 6. 与前批发现的去重

| 原项 | 本批处理 |
|---|---|
| F19-01 pending restart 的显式取消冷恢复 | 无新实施/运行，不借双 agent 恢复定义宣布关闭 |
| F19-02 supervisor spawn/lease cleanup owner | 与新 F21-01 原则类似但对象独立；不合并生产修复信用 |
| F20-01 critical cognitive handle 失效后的 readiness | runtime_tests.rs 310–368、779–789 是 startup fail-closed；835–917 是 optional automation 失败隔离，均不关闭该运行中缺口 |
| F20-02/03/04 数值 head、plasticity 和 checkpoint 边界 | 通过 6 个旧 production 范围和本批测试补强，保留已存在数值实现，同时指出接口/安装缺口 |
| F20-06/08 数据权限与 E2E | 增加 actual tabular cold-load 正面链及 synthetic provider/评估边界，未新增执行结果 |
| F18 roster 容量项 | 原编号仍为 F18-03；本批未重编号、未重复计缺陷 |

## 7. 后续最小工作与验收

先修 F21-01 的局部 owner 生命周期，再沿已有数据/参数链补一个具体数值集成案例：真实输入和 encoder 版本、当前样本权限、objective/utility 的实际数值、候选参数前后 bytes、加载后复算、独立 outcome。现有 proposal/owner/current-use 控制应继续使用，不能因为增加训练目标而放松 revocation、lease、UNKNOWN 或 FinalUse。

如果 NDU 输出组合策略要接入 cell，需要显式的新 policy law/资源和时间合同，不能简单把当前 masked argmax 改名。所有实验/模型执行及 refs 仍由 ROOT 唯一推进。本批普通回归设计见 REGRESSION_PLAN_ZH.md；只用 just test/just fmt 产生后续实际验证，当前没有执行成功声明。

## 8. 剩余范围

候选 1043 后，原仓库尚有 11,593 个未完成语义覆盖路径。按原分类算法，未读 implementation_candidate 3596、test_or_test_support_source 1796、example_source 44；Hepta 子树相应为 335、367、11。其他文档、构建、数据、外部依赖等继续留在全仓队列，未隐藏或计为完成。

下一固定批 50 路径、385,992 B，沿 shadow-qualification 的 request/import/observer/training/actual reload 与 artifact current-view 继续；只有身份准备，全部零语义信用。冻结文档、原段记录、读取错误和旧不利结果不覆盖，任何后续更正另作附录。
