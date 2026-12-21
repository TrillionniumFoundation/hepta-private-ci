# B35：Provider 目录、AuthBus 证据与恢复消费者全文审阅

## 1. 结论与可确认范围

本批固定 50 个未读源码路径、391,075 字节、11,073 行已逐段完整阅读：30 个实现候选文件、20 个测试或测试支持文件，其中 27 个属于 Hepta（15 实现、12 测试）。104 个完整可见段构成阅读信用；b35r031、b35r032 因工具输出超出模型上下文而截断，永久保持零信用，后以 b35r105、b35r106 对相同字节范围一对一补齐。Git 下载、元数据校验和有限上下文复读均不增加全文覆盖。

确认两项新的普通功能问题，都是 **model catalog 元数据缓存** 的身份与重验证合同问题：F35-01 默认文件 cache 未绑定 provider/tenant；F35-02 refresh_ttl 忽略请求 client version，且当前接口未携带所重验证 snapshot 的 ETag。没有运行复现、编写攻击流程、读取真实凭据、研究密码学弱点或执行项目测试。最小功能修复与正常回归需求保存在 MINIMAL_REPAIR_DESIGN_ZH.md；本包没有应用生产 patch。

本批还确认真实代码已实现 provider 目录选择、合法认证恢复、证据投递 lease、重放 checkpoint 握手及监督器恢复 CLI。但这些具体链路尚不能补上用户目标中的 **输入 encoder → 新 forward → 全局 NDU → 数值参数更新 → checkpoint → 冷加载执行**。模型目录 JSON、prompt 模板、replay checkpoint 和历史 qualification receipt 分别承担不同职责，不能统称为“模型已训练/恢复”。

## 2. 固定身份与覆盖账本

固定源码 commit 为 `9b849ab60cb26677831b3fcac409317093e9585e`，tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。50 路径菜单原件来自 B34 NEXT_SCOPE_PLAN：Git `b43baa93e7f08d5e10d28deaf358d73ff1099e67`，10,709 B，SHA256 `78cbe8b145d65a76c81e27cce44d4056dc07da40164ed772715b942a6a0cb104`。

冻结时 ROOT 最后正式接收仍为 B32：固定树 1,593、DD25 1,595。ROOT_REVIEW 为 `5b465e210bd273ab655d62bc52517bf3f19d6785`；DD25 回执为 `e5ffb1514a8fd9971232c5e131388485684988e5`。B33、B34 的 100 个路径作为待 ROOT 接收的精确候选前置，B35 的 50 个新路径与其不重复。因此固定树候选并集为 1,743；DD25 显式同 blob 转移候选为 1,745。两项都不是正式接受数。

CURRENT_COVERAGE 保存完整路径、原 blob 身份和精确并集；DD25_SAME_BLOB_TRANSFER 引用已核四路径变化证明 `290d327d44097f7da1f6ca7942a703872cadd311`，不把 changed prompt 的旧 blob 自动变成新版本信用。继承 B34 候选 coverage Git `3519f3c3aa14c54a4ab94a49bfd65a90627269f7`，保留其待接收状态。全仓仍有未读源码、构建/文档/fixture/vendor 等路径；本批后候选账本中的 Hepta 未读实现为 69、测试或支持为 37，不声明全仓完成。

所有 50 个原 blob 先经正常 Git 全文读取，后有本地纯元数据 receiver 重新逐字节核对 size、SHA256 与 Git blob 身份。新 receiver 正常终态 `380e88` exit 0，共恢复 87 件 3,729,074 B：B34 冻结的 32 payload、DELIVERY、4 个 context 以及本批 50 源。操作只允许 exclusive create 或 existing-identical；旧不同 working 过程件未覆盖。

原 B34 session 49905 的历史终态仍未能取得：恢复后唯一查询返回 Unknown process id 49905。不得用后来的成功字节恢复补造原 session 的 exit 0。LOCAL_SOURCE_RECEPTION 保留原查询、metadata receiver 首次无 payload 的明确关闭 exit 1，以及 raw-mode receiver 正常终态。第一次 receiver 在任何正文输入前因 PTY 传输准备显式关闭，不是源码/科学执行，也没有文件写入。

## 3. F35-01：默认 cache 身份与已声明合同不一致

证据链：

| 文件与固定 Git blob | 原行范围 | 实际行为 |
| --- | --- | --- |
| models-manager/src/cache.rs · 470a9b5b75a4fef3a7a5683b9e089f1b5e4d8ed0 | 14–19、116–140 | trait 要求共享 backend 按 provider/tenant 分隔；内建 FileModelsCache 仅持有 path、TTL。 |
| models-manager/src/manager.rs · 642641eb8eddab36dacc209d96f21d2dc416d741 | 232–247、476–515 | 默认路径恒为 codex_home/models_cache.json；读取时检查 client version，TTL 由 backend；provider eligibility 仍是明确 TODO。 |
| model-provider/src/provider.rs · 571cee4dce8693c56e29ce1c3fe3c147f3788f91 | 497–519 | 实际 provider 工厂把当前 endpoint/auth 与原 codex_home 交给该默认 manager，没有额外 cache identity。 |

这不是从类型名推测的缺口：当前产品构造分支和实际 load 路径都已显示。正常配置切换或同目录中的不同 provider manager 可以共享同名文件；只要 version/TTL 合格，载入代码不要求目录来自当前 provider。当前认证过滤/远端刷新资格仍保留，但它们不补足缓存来源匹配。可能受影响的是可见模型、默认 slug、能力/context/prompt 元数据；本轮没有实际观察用户会话选错模型，也不推断凭据泄露、授权绕过或云资源故障。

显式 StaticModelsManager 和禁用 cache 分支有独立行为，不能把默认文件问题泛化到它们。自定义 ModelsCache 的分区责任由原 trait 明确要求；没有证据说明所有注入 backend 都违反合同。

最小方向是由真实 provider 工厂传递不含 secret 的稳定 lookup identity，并使默认文件 cache 的 load/store/revalidate 使用同一身份。缺少身份的旧 cache 应当成为普通 miss，按原刷新资格获取目录；不能给旧文件猜测补标签，也不能为了提升命中率跨 provider 回退。

## 4. F35-02：续 TTL 不能只依赖内存 ETag

cache.rs 43–53 的合同是延长“该 client_version 的 entry”，并保留 catalog、ETag、version。150–165 的实现却把参数命名为 `_client_version`，直接读取当前文件，再依 age 是否超过半 TTL 修改 fetched_at。manager.rs 355–363 仅比较自己的内存 ETag 与通知 ETag，然后调用该方法。

这能静态确认两层边界：

1. 请求的 client version 根本没有参加文件重验证条件；默认实现与接口注释不一致。
2. 当前磁盘 entry 可能与该 manager 内存中被通知验证的 snapshot 不同。只有 version 相同也不足以证明 ETag 相同；原 trait 调用没有传递 expected ETag。

已有 manager_tests 355–399 明确要求**同一已重验证且已过期**的 entry 可以恢复 freshness；520–557 要求 payload/ETag/version 保持。这两项合同必须保留，不能简单拒绝所有 expired entries。最窄 version 检查可以关闭第一个子问题，但第二个需要身份与 snapshot 条件，不能在报告中合并声称“一行 version 检查已解决竞态”。

回归应使用正常的两个 client 版本、两个目录快照和合法 ETag；不必运行网络、压力或异常输入。TTL=300 秒及半 TTL 节流保持原值，正常 miss/error 继续原非致命处理。实际修复和项目 gate 由 ROOT 决定，本批只提供可审设计。

## 5. 已实现的 Provider 与模型目录链

Bedrock auth.rs（706fb6e2835f3c5246945805d0862891ada62a3c）明确 source 优先级：command、显式 profile、managed bearer/access keys、环境 bearer/成对 keys、SDK。已选择的 managed source 缺失时返回错误，不暗中换身份。准备后的确切 body 交给既有 AWS 库，保持传输格式一致；这只是安全实现/功能兼容性阅读，不涉及签名算法研究或真实环境凭据。

auth_refresh.rs 的 semaphore 与 generation 检查合并并发 refresh；成功才前进 generation。command timeout 包围 command.status，未把 semaphore 排队纳入同一个计时区间。这里仅精确说明已有计时边界，未凭此判定整体 deadline 缺陷，也未把 kill_on_drop 写成已观测 OS 终态。

amazon_bedrock/mod.rs 的 factory 分开 Mantle 与 Runtime。两者显式关闭 image generation 和 provider effect 能力；Runtime 还关闭 web search。catalog/runtime_catalog 是模型元数据清单。区域 allowlist、provider 名称和能力布尔不是当前 Colab/Kaggle/AWS 已可用的证据。

models-manager 中，ChatGPT 且有可见远端模型时可以用 remote-only catalog；empty/hidden-only 或 API 路径保留既有 bundled 合并规则。StaticModelsManager 只有明确允许 fallback 时才改 requested slug。unknown model 返回 used_fallback_model_metadata=true；context window、token/byte 截断与 personality 操作均只修改描述或 prompt。没有 tensor dtype、参数张量、optimizer 或 NDU loss 的实际消费。

## 6. AuthBus 恢复与当前 owner 视图

本批完整读到 evidence 的 enqueue/store/worker/recovery/time/schema 与相应既有测试。关键职责保持：

- enqueue 用一个 BEGIN IMMEDIATE 事务完成既有认证准入、replay sequence 和 queue 插入；retained exact duplicate 与 pruned consumed sequence 语义分开。
- pending_for_issuer 先按可信 issuer/epoch 过滤再 LIMIT，选择新 epoch 不隐式撤销旧 epoch。pending 会执行维护事务，不能被描述为纯数据库只读。
- delivery lease 不授予 external effect authority。attempt > 1 必须在下游 reconcile 先前 outcome，不能据“重新拿到消息”重试 UNKNOWN effect。
- claim/renew/retry/ack 写锁内重查当前 trusted registration 和持久时间 floor。新 fence 使旧 worker token 失效；过期与可信撤销可持久化终态并返回错误，因此不能笼统声称所有 Err 都无状态变化。
- ack digest 是普通投递证据，不证明外部动作已发生。quarantine 终态与 acknowledgement 不混同。
- ReplayCheckpoint 是 external witness 与 replay/tombstone frontier 的握手；pending 未闭合阻止新 replay mutation，已有 in-flight lease 的适当退役分支保持。合法 retirement 要无 active deliveries，永久 tombstone 随下一 frontier 保存。
- 持久 time floor 是 max(观察时间,已存 floor)，回拨不会使 message/lease 重新变年轻。它不是连续时间 NDU 的离散算子。

这些是产品代码中的真实事务与消费者合同；本批未运行这些 API。recovery_tests 中的 source 范围没有直接覆盖两种 restart reconcile 分支，但不能推断全仓其它集成测试也没有覆盖。现有大量合法生命周期、容量、reopen、fixture 子进程测试只是源码阅读证据，未计为本轮 pass。

## 7. 监督器与历史资格验收的边界

intent-recovery CLI 的 abort 写 digest-bound directive，只允许原非终态集合；它本身不是 kill 或已完成 reconcile。两个 diagnose CLI 都接受调用者提供的 release/epoch/frontier/live context，返回 recovery_required 时 exit 2；不能把这些输入标志当自动探测的真实观测。

Unix driver 的既有测试区分 KillRequested 与随后 ProcessState::Exited，区分 drain acknowledgement 与 socket 消失，并要求精确 agent/generation/PID/root。Linux handoff integration 将真实 child 生命周期与手工 WriterHandoffCheckpoint fixture 组合；不能据其名字宣称完整 durable migration 已实测。SIGKILL 测试还受 Unix + qualification feature 限定，其 ignored child 需要父测试显式调用。

operator acceptance 的 V1 roots、candidate 3110、frozen product 2f704、Mac binary、三次 soak 与四语义样本均为固定历史合同。源码要求某些 gate_run=false 和 authority/outbound/promotion 等 false，不能把其中 exact_closure 字段拿来认证当前 9b849/DD25 或本次 NDU 科学结果。冻结历史范围是显式设计，不建议放宽路径或替换 pins。

## 8. 对原全模态目标的直接含义

| 原目标环节 | 本批能确认的实际消费者 | 仍不能据此宣称 |
| --- | --- | --- |
| 输入 encoder 与 latent 初值 | 只有模态/上下文目录字段、prompt 与 provider 装配 | 新 encoder 调用、充分 Markov 状态或真实神经初值 |
| forward generation | 有 provider 工厂/请求认证/端点元数据链 | 本轮已运行任一全模态 forward，或全部输出模态受支持 |
| 全局 NDU / output portfolio | 本批没有新增数值 NDU 消费 | 目录默认选择就是动态最优组合控制 |
| 训练与数值权重 | 没有新增 optimizer/tensor update | ack、receipt 或 prompt personalization 等于训练 |
| checkpoint / 冷恢复 | 有 replay witness、owner lease、历史 qualification恢复 | 数值参数和 optimizer 已冷加载并进入实际 forward |
| 云资源与运行终态 | 这里只审固定接口源码 | Colab/Kaggle 当前 ready、原 UNKNOWN 已解决或任务可重发 |

本批不改变 ROOT 已有科学正负结果。也不把历史 cache、已保存 initial state 或旧模型 checkpoint 的读取写成新训练。HIA 后端能力、数值 profile 与算法实验由各自固定证据包支撑；本批没有进行新的 HIA/native/science 调用。

## 9. 后续固定范围与交付

下一批按 ROOT 新优先级固定 50 未读路径、418,691 B，直接覆盖 native neuron/head、learned/numeric/task bridge、递归数值通道、checkpoint 与 NDU generation gate。只固定菜单，不提前给语义信用。必须逐项区分历史研究 harness、合成 world、实际参数/forward 消费与生产接线；不能把目录名中的 native/production 当已执行或已部署。原 owner-only 下一批草案尚未冻结，保留在冻结前修订记录，剩余全仓队列仍开放。任何密码分析或利用性目标不纳入后继任务。

本包提供完整原源 pins、逐段 ledger、拒绝及补读、每文件语义、固定并集、有限 context、两项修复设计和纯元数据验证器。所有项目/测试/H/科学/ref 操作保持零；Git 写入仅不可变 blob，实际发布和正式接收由 ROOT 负责。
