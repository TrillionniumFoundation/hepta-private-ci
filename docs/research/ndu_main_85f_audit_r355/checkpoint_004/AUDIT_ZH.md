# 固定 85f：Controller、真实执行与输入留存的正文审阅增量 004

固定主干为 85f378d4738b655294ff3b31647a2817ba87232c，树 eee74624a5298d89daeb1000a3ded54535275ee8。父检查点 003 是 994230ec988964175365724a8d21806d2cd131de。Root 已另行观察主干漂移；本件不追踪新头、不把漂移后的源码当成已经覆盖。

## 本件真实增加的覆盖

本件新增 20 个原先仅身份核验的实现路径，均按完整正文阅读，全部原字随包。当前 93 件本轮完整阅读，加 385 件有明确旧账、相同路径和相同 Git blob 的全文继承，共 478 个唯一文件路径。全树 29,670 路径中 29,192 仍仅身份核验或未读。917 个 hepta/src 实现候选中，185 继承、83 本轮阅读、649 未读。3898 个 Cargo workspace 实现候选是库存分类，不能冒称生产可达代码或已读代码。

plasticity_host.rs 本轮为核实接线再读完整正文，但原已在 28cb_batch03 明确全文审阅且当前同字，因此不增加唯一覆盖。对应记录单独保存。关键词检索只用于找到实际调用，不能把检索命中或未命中升级为全文结论。

## 已有可复用生产链

1. Agentd control.rs 是真实的同 UID 私有 Unix socket 服务。state_control.rs 完整命令分派把实际 Objective、AuthBus、evidence、context、run、automation 和 memory-federation 请求送到明确配置的 owner，包含代际/就绪围栏和异步 IO 后复核。没有把普通 JSON 元数据或缓存摘要当作新授权。
2. Objective ingress 走已选 owner profile、签名消息、durable learning-ledger 和独立 witness，再次验证当前 trust/readiness 后才发布临时运行接纳。objective_input.rs 的私有构造观察保留真实 RunStart 的完整语义/协议字节；objective_input_replay.rs 进一步提供显式私有保存和用途受限 Replay。其作用是历史 Objective 输入和当前分享权限，不是原始媒体编码、teacher 真值或训练许可。
3. hepta-infer-worker 的实际 CLI 明确选择 native-app-server、配置独立 FinalUse authorizer，限长读取 prompt 后走真实 AppServerModelDriver。native_run_control 先保留容量、写 dispatch、实际调用、持久化终态，再可选发布观察。重启时只查原可能已派发请求，不重放模型。
4. native_control、durable_control、native_capture_journal、neuron_feature_journal 把请求、runtime、物理 dispatch、原始输出和恢复预留空间接到同一 durable owner。未知不能被伪装为未执行；native terminal 观察也不能直接替代 learning owner 的签名验收。
5. 当前 Cell worker/cache 有真实的有界队列、同代特征共享、跨 scope 的持久高水位和 model 索引。上一检查点已经确认 1024→512 Q24 pinned projection 算子真实存在，768 维输入属于其尺寸域；不能再把缺投影算子写为 blocker。

## 必须保留的语义区别

cell_batch.rs 的默认 encode 明确通过输入摘要产生 8 个整数特征，是 parity/routing 参考夹具。实际 snapshot/head API 能消费给定特征，但该函数本身不执行自然 text/audio/image/video encoder。投影存在、特征缓存存在、NeuralCell head 存在，与真实媒体 owner 产生特征并被 current source/lease/FinalUse 接纳，是不同证据。

native_turn_capture.rs 留存的是成功且已验证的活跃 App Server turn。它保留实际请求参数、typed terminal 和完整 settled output，但不声明所有 token/tool 轨迹、provider 权重或 teacher 正确性。该成功缓存不能单独拟合包含失败/取消/unknown 的完整条件 law；完整终态与成本必须从对应 durable owner 按原身份加入，且不能筛掉负结果后重新归一化。另一路 native_capture_journal 可保存失败等终态，不能把两路误写成同一成功过滤规则。

容量、requested usage、队列 age、model latency、实际 provider token 观察、固定价格与全 NDU 费用也不是同一个量。当前已读链没有由这批记录自动产生已校准完整条件矩、全局训练 credit 或 model adoption 的依据。NduCredit 拒绝门及已有批准规则保持原样。

## 一个具体 P1：原错误被收口错误覆盖

固定文件 codex-rs/hepta-infer-worker-host/src/native_run_control.rs 的 AppServerModelDriver::run_bound 在 run_once 返回 Err(error) 后，若请求仍为 Reserved，会调用 stop_native_before_dispatch(...)?，然后才返回 Err(error)。如 stop/journal write/sync 也失败，问号会提前返回第二个错误，丢失原 run_once 首因。

最小闭合：仅该错误分支明确保存 primary 和 cleanup，仍尝试原 stop 记录；cleanup 失败不得把请求状态改为成功、不得释放可能已执行的容量、不得制造重试。返回结构应同时携带原错误与 cleanup/未知持久化状态，保持原成功算序及 fences。建议有界 stub 元数据回归覆盖“run_once 首错 + stop 首错”双错，以及 stop 成功仍原样返回首错。未读完整测试文件，故本件不声称原库绝无类似回归；实际补丁和执行由 Root 决定。

## 接口后续核验而非已证缺陷

AdaptiveAnchorJournalV1 的 append 错误传播，但类本身未在不确定写入后置 poison。此事实不足以断言主调用路径会不安全复用，因为 proposal writer/runtime 可能已封锁该实例；下一批须结合具体上层错误分支再定级。它要求 anchor 处于独立 rollback 域，这个物理前件不能由同路径摘要代替。

runtime_codex_attempt 是纯状态词汇，类型可 Clone，输入摘要来自调用者；真正 exactly-once 约束依赖已有 durable owners，不能仅拿 PhantomData 链声称执行唯一性。

## 本件边界与下一批

0 H process、0 import、0 模型/solver/科学参考、0 编译/测试、0 ordinary ref。文件归档和身份/覆盖计算只处理保存文本。源目录仍固定只读；新审计件 create-only 写在 /dev/shm 本任务根，原 /tmp ENOSPC 包装失败保留。

下一批继续 actual worker 的 quarantine/thread 生命周期、learning-artifacts owner/adoption 与尚未覆盖的 canonical 入口。Root 单独处理 evaluator admission 顺序修复，本件不重复作者该补丁。不把本 checkpoint 或历史 647 文件清单称为整仓语义审计完成。
