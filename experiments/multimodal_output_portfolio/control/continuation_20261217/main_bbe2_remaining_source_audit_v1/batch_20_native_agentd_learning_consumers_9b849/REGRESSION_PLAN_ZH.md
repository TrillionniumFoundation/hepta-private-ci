# Batch20 最小功能修复与窄回归合同（未执行）

## F20-01：critical cognitive unavailable transition

目标是使本机 required cognitive owner 的真实可用性与缓存 readiness、新工作准入保持一致。现有 source 在 Unavailable/Corrupt 后撤掉 cognitive handle，但 Health、SessionIngress 和弱一些的 run/plasticity helper 并不从 handle 重新推导状态。完整调用链和固定 blob/行号见 CROSS_CHAIN_FINDINGS F20-01。

最小设计先明确一个 owner-local transition，而不是零散改一个 Health bool：

1. 在原 cognitive error handling 已确认本机 critical store Unavailable/Corrupt 时，原子或同一锁顺序地撤销 critical_stores_ready/admission_open，并使 fresh session/run/plasticity entry 使用同一个结果。当前 generation/lease 身份不应被伪造或重置。
2. 对已经 admitted/dispatched/pending 的工作保持真实状态，保留原合法 reconciliation、status/history 和 terminal observation 通路。不能把 critical outage 写成 effect cancelled、proof of absence 或 success；未知态不能自动释放后重跑。
3. 不能让后续 appserver-ready 或 generation refresh 在没有当前 cognitive owner 的情况下重开 admission。恢复必须由明确的 owner 初始化/健康确认或正常重启产生，而非检查某个旧 marker 文件。
4. 可选 automation store outage、远端 federation source unavailable、普通缺少结果，与本机 critical owner failure 的语义不同，不能一起扩大为 agentd critical failure。已有启动资格和 withdrawal/revocation 门不改变。
5. 尽量把状态 transition 集中在既有 owner/lifecycle 层，避免引入新依赖或第二套跨组件权限。若沿用 mark_fenced，必须先证明该状态确实代表已有 fencing 合同；单纯可用性错误不能伪装成 generation mismatch。

## 普通 typed-error 回归

优先用项目已有 test_support 与 trait/fixture，直接提供合法 owner 接口返回的 CognitiveStoreError::Unavailable 和 Corrupt；不破坏真实数据库、构造网络攻击或扩权限。测试定义应固定并可审查，ROOT 按 just test 入口执行。

- Ready 起点：fixture 具有正常 cognitive owner、appserver 和 current generation。正常 context 成功；Health ready 与 SessionIngress 一致。
- 第一次普通 store 错误：返回既有 typed unavailable response；随后 Health ready=false，SessionIngress 不再给新工作路径，fresh run/plasticity 受同一个 critical 状态限制。
- 竞争/重入：一次已经入队的合法 context 与一次 refresh/appserver-ready 回调交错，旧 ready 缓存不能重新打开 admission。锁顺序不得死锁，重复 unavailable transition 幂等。
- Pending 保留：已有 unknown/dispatched 的 run 或 effect 状态不被改成 terminal；保留当前准入允许的只读/对账入口，明确 late terminal observation 的处理。测试不能以“拒绝一切”掩盖需要对账的责任。
- 恢复：只有正常重建 owner 并重新满足完整 readiness 后才可接受新 session/run；同一 generation 不应凭旧缓存恢复。另测进程正常重启后的 fresh prerequisites。
- 降级负对照：optional automation runtime unavailable 和外部 federation source unavailable 仍保留原设计行为；critical owner 启动失败仍在 provider/socket 前拒绝。
- 当前撤销、generation 变化、lease 资格和 access-denied fencing 回归保持原拒绝行为；本修复不提升权限。

以上是功能合同和测试需求，尚未生成或运行测试；不声称已经修复。

## 数值产品闭环的下一步验收要求

已有 native/Q12/pen/ranker consumer 应保留各自真实功能，不把 fixtures 升级为产品质量。若后续声称训练和推理闭环，至少固定一次合法的小范围链：

- 真实输入如何经过具体 encoder，记录输入/encoder/feature shape 和数值来源；若输入是缓存已编码向量，应原样命名。
- trainer 更新前后具体参数 payload；区分 TaskLossBackprop、eligibility modulation 和 NduCredit，不能替换证据类型。
- checkpoint 产物与消费者实际载入对象，冷启动后不由调用方偷偷重建未保存的模型；记录 numerical weights 与 runtime journal 的不同身份。
- 下一次同一消费者的实际 forward、合法质量集合和保持的负排序。NoAdmissibleUpdate 必须保留，不能为了“闭合”把无更新改写成更新。
- 资源/时间测量只归属于真正执行的固定请求，ignored fixture/源码常量不当作新实测。

本批未开启上述实验；该链不改变研究方法的预算、资格或未知操作处理。

## ROOT 执行与兼容性

固定 9b849 用于审计，不等于当前生产分支。ROOT 应先核目标 checkout 与 source preimages，再形成最小 patch，按 AGENTS 使用 just test 和 just fmt。只有更改 Cargo dependencies 时才需执行 just bazel-lock-update 并包含 MODULE.bazel.lock；不要把本批静态建议本身当已通过 gate。若实际构建未可用，应保留 blocked/pending，不写通过。

F19 两个普通恢复问题的独立最小设计见 F19_MINIMAL_RECOVERY_DESIGN_ZH.md，本文件没有覆盖或重写它们的冻结前批发现。
