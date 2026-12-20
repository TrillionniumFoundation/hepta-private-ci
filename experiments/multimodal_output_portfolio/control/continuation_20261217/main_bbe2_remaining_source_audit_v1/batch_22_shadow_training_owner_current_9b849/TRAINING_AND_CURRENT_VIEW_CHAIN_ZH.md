# Batch22：训练消费者、冷加载与当前视图的实际接线

所有下述判断均针对 main 固定 commit 9b849ab60cb26677831b3fcac409317093e9585e 的源文本。本批没有运行这些测试或产品。完整原 blob、SHA256、字节、行数与可见范围见 SOURCE_IDENTITIES、RAW_SOURCE_REFERENCES、READ_SEGMENTS；三个旧生产源的交叉引用不增加覆盖。

## 1. 产品协议闭环已经有具体实现，但 provider 是固定响应

runtime.rs 20–80 绑定固定产品二进制，246–323 配置 loopback Responses provider、零重试和独立工作目录。session.rs 31–84 要求实际子进程协议、成功 shutdown 和配置保持，86–179 发 app-server 两 turn 与 MCP 两 call，231–255 每个 surface 要求四次 HTTP exchange。transport.rs 21–73 再要求 app 40/MCP 53 入站、5/4 出站及各四 HTTP 记录的精确库存。

这些实现能支持“真实产品协议/进程证据”这一特定声明；loopback.rs 136–209 与 426–474 返回确定性的工具调用和固定结束文字，usage 为 0。它没有调用神经网络、模态 encoder、可训练 head 或 NDU 优化器。完成这个 trial 不能单独证明真实模型 forward、语义能力或训练收益。当前甚至没有新的 trial 执行回执，只有源码审阅。

文件 pins：runtime 4d95a7653bbe65435dd0195703e7333fcc6b1221；session 1bc3f675ddadfa66bab21e9aa767458743d4456b；transport 85cd81bbdc0ed903729e972ba5149d2ae8553857；loopback 1662217b9f152a28736e872c4f3216f6bd67675c。

## 2. 数据库 checkpoint、样本 token 与 seal 是证据载荷

product_database.rs 27–116 读取有界 DB/WAL，并只在私有副本上 checkpoint；122–235 以 immutable/query-only 快照检查固定 schema/migrations 与 decision、receipt、intent、terminal 数量。importer.rs 44–153 汇总 pre-send、产品、transport 和失败集合，只有无失败且四个样本验证成功才 complete；220–271 对齐原始 request 与不透明 token。sealer.rs 52–111 重新读取 checkpoint 并写 complete/failed seal，不覆盖失败。report.rs 78–115 明确 controlled_short_trial、duration_soak=false；225–359 验证四样本精确绑定，authority/outbound/promotion 等仍为 false。

这类 checkpoint 支持证据一致性与恢复，不包含训练神经网络数值权重。observer.rs 149–205、229–358 的 pre-send 先持久化再出 token，也不证明发送完成或模型已运行。

部分单元测试采用更弱 fixture：test_support.rs 49–105 给 .sqlite 路径写字面文本、四个样本复用同一个测试 receipt；108–120 使用 dummy HTTP 和 cfg(test) capture_tree。transport.rs 110–114 明确该 helper 的测试限定。因此 importer/sealer/report 的这些测试定义不等于真的跑过 SQLite 或完整产品 trial。

Pins：product_database d89c1c4399f603eda8076ccea8cfe737f09baf50；importer 3a8823eda629e78970332d9a56a9f9b804ab5312；sealer c0439ced799cf640e81a6f57948e122ea7bb5609；report 2537bb878a92fb9ac0dc73eb7118118d4b740d53；observer 94b3f91566581ca7f48a31eaba9396fba9f45b91；test_support a6247cafec0ebf94f7364afac09523bf358629f4。

## 3. 产品 NDU、一次真实拟合调用和离线评估仍是三种语义

value_learning_tests.rs 105–215 确实调用 legacy objective 和 NDU candidate Pareto evaluator。其 utility 由 fixture 手填 0/1/100，100 分候选因硬约束不可行而回落 safe；217–269 构造 decision/outcome/credit 并检查重放与撤销。UniqueParetoRecommendation 是该有限候选接口的推荐结果，不能直接解释成研究目录里多阶段随机递归 NDU/Merton 全局最优解。

lane_e_closure_tests.rs 326–423 实际调用 completeness/outcome/credit freeze API；425–440 确实调用 transition-model fit，输入为一个合成 sample。442–459 给 Bellman reference 填入固定有限 cell，461–498 构造 artifact 标识。此前 231–308 则手工构造 1024 个 heldout/OPE 样本及 .75/.25、.25/.75 概率；500–608 的 ProductEvaluationRunner 消费这些手填概率，不是前面的 fitted model 对 heldout 数据生成的预测。182–195 的 EvalSink 只返回 hash，没有持久化写入。

所以可确认的接线是“各实际 API 在同一测试中出现”，以及“存在真实拟合函数的调用”。缺少的证据是：从拟合后的数值模型产生预测，再由该预测驱动评估和选择。将两处并列调用合并成训练收益闭环会跳过关键消费者边。生命周期中的 Trained 标签和正常资格签名不能替代这一边。

lane_e_api_contract.rs 主要保存函数项和 wrapper 类型（1–167），没有运行闭环；本审计也未编译它。不能把可编译意图当已经运行。

Pins：value_learning_tests f64c2404dc86111b7cedc06a337661c6562c0dc8；lane_e_closure_tests b01992c355c8bc4a1c37ce8198b4a0b0ec459f28；lane_e_api_contract d431b321b34f9ce88ab16c0d34da49fb7c93c9df。

## 4. 冷恢复有两条不同的测试实现，其中一条真正消费数值参数

| 实现 | 源码实际构造/加载 | 可以支持的结论 | 本批未证明 |
|---|---|---|---|
| durable_learning_roundtrip + support/durable_process | 根据 fixture success count 选择 title-order/freshness-order 两个字面 policy，文件 ledger/registry reopen，spawn 当前 test binary 并核 PID/config | 文件持久化、独立进程重载、generation/撤销/rollback 流程的测试实现存在 | 神经权重更新、模态 encoder、任务质量收益 |
| support/tabular_reload | 严格 tabular fit 两个 Q32 target，encode 数值 payload；新进程 load_selected_candidate、当前视图校验、from_pinned_payload、predict | 数值参数从拟合、编码、选择、冷加载到推理的具体测试消费者存在 | 新实际运行通过、全模态网络、递归 NDU 训练或全局最优 |

第一条在 durable_learning_roundtrip.rs 1–2 明确不是 production learner/efficacy；75–123 为有限手填事实和固定 holdout，154–263 为 ledger reopen，265–414 为三进程加载与撤销。durable_process.rs 139–193 真实 spawn/current-executable 检查，227–350 的推理仍是字面 policy 分支。

第二条应保留正面证据：tabular_reload.rs 68–93 调严格 fit；325–380 在提取载荷字节前用 fresh current view 复核选择，并绑定 artifact/objective/dataset/sensor/training/generation 后构造 LoadedTabularOperatorV1，再 predict。386–414 检查新 PID；416–524 写编码载荷并执行 baseline/candidate/rollback 三进程测试设计，前驱撤销使加载拒绝。它使用 fixture trust/time，但载荷本身是拟合的数值参数，不能因测试性质而误称“全是字符串占位”。

Pins：durable_learning_roundtrip 7b4ce3c0103ca25d15668cd9cc6dfabefe5e4ad5；durable_process 3d6d49b1405d16426ec227d4f904cb5e9adbc385；tabular_reload 3d44ef849f169679db633160dd195e78226e2cb8。

## 5. ACK、owner current 和最终使用资格必须各自解释

owner_service_tests.rs 468–664 覆盖 registry/witness 的持久恢复与同操作重试；666–703 明确历史 ACK 在 expiry/shutdown 后仍可作为只读恢复证据。owner_service_current_view_tests.rs 81–130 分别检查原 lease 边界和 signer 撤销时间，132–192 校 binding/trust/epoch，194–248 对 advanced head 与 pending recovery 拒绝服务 current。

生产 owner_service.rs 162–205 正是 recovery_required gate 与 last-now/storage/current-head 校验；527–569 的历史 ACK 要求 Acknowledged，但返回的不是可用 candidate。status/readiness 的 lease/signer 正常也不能代替 selection 与 final-use 检查。

独立 current reader 另有明确契约：owner_current_reader.rs 35–100 从调用方已保留的独立 floor 出发，只读 discover→snapshot→rediscover，最多两次尝试；不创建缺失 owner，不持 writer lease。代码明确它是 point-in-time 观察，不能锁住之后的推理或外部 effect，final use 必须再次取得 fresh view。223–358 检查 headchain、当前 signer/expiry 与独立 floor。reader 的 current_registry_receipt 在 111–154 接受匹配当前 head 的 phase >= RegistryDurable，不额外要求 Acknowledged。

因此不能把 service 的“pending ACK 时 current 被挡住”测试机械推广到独立 reader。后者测试当前只展示完成发布后的共存/更新与 stale floor、撤销、过期、缺失拒绝：owner_current_reader_tests.rs 111–304。这里是需要明确并补测的 visibility contract；没有仅凭不同 gate 就宣布实现有缺陷，也不建议放宽 service gate 或将旧 ACK 升格为资格。

selection.rs 260–347 继续要求 independent selector trust、当前 head/witness、完整资格、manifest 元组、producer/selector 分离及正常签名。387–397 的 load_selected_candidate 返回 RevalidatingCandidate，源码要求每次最终使用 fresh current；它不自行授予 activation/effect。

生产交叉 pins：owner_service 09a2c265cc427e41f7957ed1fe193b65c3de6842；owner_current_reader 019ec47d3b0507b11dde9d9fd1f4019c4d17246e；selection 509777a4727fccd7716d7490d0b0cdd6e2d529e2。三个新测试 pins 见 SOURCE_IDENTITIES。

## 6. 对原研究目标的实际推进

本批已找到可复用的数值载荷消费、独立冷恢复、当前资格与 final-use 接口；它们可成为将 NDU 训练产物接入产品的工程落点。仍需用真正的 encoder/forward 输出、同一数值模型生成的 heldout 预测、实际训练更新产物、固定 checkpoint 与这些 loader 绑定，才能建立用户要求的全模态训练/推理链。当前审阅没有新增该绑定，更没有新增科学成绩。

独立 reader 的新鲜性合同与取消后的不确定发送状态应进入后续集成验收，不应因数值实验得到更高 NDU 就自动关闭。完整仓库余量和既有未闭合项继续保留。
