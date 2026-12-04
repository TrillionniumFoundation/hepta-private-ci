# Hepta 去中心化轨迹学习、Neural Circuit 与有效工作审计

审计日期：2026-12-04。本文区分默认分支、未合并候选、既有实验和本轮新增结果。结论针对下列冻结源码及实际保留证据，不把不同分支的通过记录拼成同一条已运行通路。

## 1. 核心判断

**这个方向可以做出有价值的系统，但当前证据支持的是“授权轨迹采集、局部学习、专家路由与独立效用验证”的组合路线。当前没有证据支持用户数增加就必然形成更强的神经组织，也没有证据支持完全以权重编辑替代 BP 后自然得到综合所有模型长处的新 foundation model。**

最重要的工程发现是：现有生产 Worker 入口尚未调用 native learning capture helper；现有 Cell statistics、history 和 source-set 工作又在另一些候选分支上。源码中存在某个 owner、算子或测试，不能代替真实 binary 已经装配它。最重要的研究发现是：即使使用真实模型、真实来源分组，总体指标改善也能掩盖部分来源退化；坐标语义的变化还会反转候选之间的排序。

本轮已交付 Chain 归档路由独立重算修复、Cell 多来源统计原语和当前主线的 Circuit 恢复组合；同一源码 Cell 组合通过375项原生包测试并发布为 #8000；其后的持久训练 owner 通过385项原生包测试并发布为独立分支。真实 Agentd/Worker 捕获入口已有受控双进程通过记录；进一步审查发现的实际 run snapshot/同名重建缺口正在最终组合源码中验证，不能用较早版本的通过记录覆盖。普通 dense artifact 冷加载已实现并经过独立源审查，最终同源原生资格仍在进行。没有将服务费当成学习收益，没有降低原有保留/确认门，也没有把小时任务或机器运行时长当成研究成果。

## 2. 全仓清点、审计范围与版本

| 仓库/候选 | 冻结身份 | 本次覆盖 |
| --- | --- | --- |
| Hepta 默认分支 | `494689d10dde0883f9140b9ed6c42f1c97833fac` | 完整树清点：11,575 个跟踪条目、6,567 个 Rust 文件、190 个 workspace member 条目；沿 Neuron/Cell、共享 encoder、learning、Memory、Worker、Agentd、Circuit、artifact/FinalUse 路径审查 |
| Chain 默认分支 | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 完整树清点：41,834 个条目、1,829 个 Rust 文件；审查 26 个原 workspace package 的工作、来源、任务、采用、支付和共识边界 |
| Cell 最新相关候选 #7994 | `5af865af1a06c86159de3e5573f68dc0c78bedd7` | 历史 witness、action-only moments/update、来源上下文；本轮 source-set 补丁基于此 head |
| Chain 最新相关评估候选 #1062 | `efe83d0bc7b0d75c222760a248e23dec3e00f2b2` | 冻结模型、输入、生成上限、路由和成本的留存读回；本轮修复基于此 head |
| HIA 原生重写候选 #949 | `58ef2419415e1d301a5eac6d4a22c67afb6db55c` | 阅读当前 audit 和原生残差组件证据，未重跑全量 HIA/Node CI |

[SOURCE_INVENTORIES.json](SOURCE_INVENTORIES.json) 与两个压缩清单保留每个路径、mode、type 和 Git object 身份。清点不是逐行安全证明，也不是全 workspace 执行。正文涉及的路径有实际阅读；没有声称对全部历史归档和每个 Rust 文件都完成了逐行审计。

### 不同 head 之间确实缺少组合

下表的“有”只说明该源码中存在实现，不代表生产入口已调用。

| Head | Native terminal capture | Agentd Cell evidence owner | Cell 历史查询 | Action-only statistics/update |
| --- | --- | --- | --- | --- |
| main `494689d` | 有 | 无 | 无 | 无 |
| #7985 `94f09203c5bb84f33733f4f58433d4dfd186b266` | 有 | 无 | 无 | 无 |
| #7972 `976a066054d7ced46319d8a3d60373b250a46859` | 无 | 有 | 无 | 无 |
| #7991 `2e535d4a4f8f46bafb801bc3afd242787ed711c0` | 无 | 有 | 无 | 有 |
| #7994 `5af865a` | 无 | 有 | 有 | 有 |

这不是按 sparse checkout 的文件缺失猜测：检查使用各冻结 head 的 Git tree 和完整 caller 搜索。

## 3. 本轮已经实际修复和验证什么

### 3.1 Chain：归档必须符合冻结 router 的真实决策

[PR #1064](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1064)，提交 `0952922ecb156c402fcbe12b502f814e95596b95`。

原 `scripts/dev_circuit_evaluation.py` 会核对 router digest 和 graph ID，但没有独立证明保留的 prompt features、scores、argmax/tie 以及操作计数来自冻结 router。现在从原 visible prompt 重建 signed SHA-256 lexical features，用精确有理数点积和明确 binary64 舍入界核对 score；不同点积的赢家必须在完整误差区间内仍然胜出，无法判定的近 tie 拒绝。真正相同的点积保留原 graph-ID 字典序 tie break。这个 reader 不导入归档执行代码、不加载模型，也不声称认证了真实 host 执行。

新增 10 个方法在未修改父代码上产生 22 个预期断言失败、零异常错误。修复后 Circuit/intake/payment/loop 共 80 项通过；根审阅者另行复跑 53 项 Circuit 测试通过。与原始 SHA-pinned NumPy producer 的 256 个固定数值对照全部接受，约 0.612 wall 秒、0.830 process CPU 秒；零模型调用、零训练步。50 个原始 capture JSON 字节不变。首轮 synthetic disconnected fixture 的失败与修正理由完整保留。

完整证明、原始日志和限制见 [Chain 修复报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0952922ecb156c402fcbe12b502f814e95596b95/evidence/circuit-router-readback-20261204/README.md)。此修复关闭的是一个归档一致性缺口；它不新增奖励、采用或共识权限。

### 3.2 Cell：保留多个来源，不再要求把用户改成同一 scope

[PR #7997](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7997)，提交 `8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22`。

原严格 `merge` 比较完整 source scope，其中包含 run/principal。因此不同用户或运行无法直接合并。新 `CellHeadActionOnlySourceSetV1` 使用独立 profile，保留每个原始私有统计对象；共同 parent、feature/action binding、consumer scope、route/action/target 解释必须相同。最多 16 个来源上下文、256 行，跨来源拒绝重复 row ID。同来源 shard 先用原严格 merge 规范化，再按来源排序；顺序和等价重新分片不改变结果。行归属或 run 改变会改变上下文承诺，即使数值矩恰好相同。

原生 package 执行 **345 passed、0 failed、0 skipped**。其中七个新增测试覆盖数值 pooled equivalence、cold artifact load/prediction、全部来源留出集排除、解释冲突、重复事件、双重容量界限、错误 parent、精确求解预算和少数来源退化。构建加测试约 61.819 wall 秒，单核 CPU 配额、4 GiB 上限；没有 teacher/GPU 调用。之后 scoped Clippy 和 formatter 成功；测试源和最终格式化/私有标识改名源的 hash 分别保留。

这是固定 feature law 下的 unit-weight SUM-ridge 原语；该冻结版本本身没有跨来源身份认证、持久 rows/statistics owner、撤销传播或 ordinary adoption。后续持久训练切片见3.6节；它未自动解决多来源授权聚合。原严格 merge 和 `DENY_ALL` 不变。见 [源码、边界和原生证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22/qualification/cell_source_set_20261204_cdaf/README.md)。

### 3.3 Circuit：崩溃后核对原操作，不能重新派发未知效果

本轮把 #7992 的 lease-only reconciliation 组合到当前 main 的 terminal replay 语义，发布为 [PR #7998](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7998)，提交 `da959a4f229bf042310cef10e2827edfb453464a`。已 claimed activation 保持 claimed，恢复只换有界 lease/fence，不产生 ready activation；新旧 lease 都不得超过 Fleet expiry。新 owner 必须向原执行 owner 查原结果，不能把缺少 receipt 当成可重试许可。

原始完整 package 首轮 127 项中 126 通过、1 失败：原 main 长 lease 的精确错误预期是 `Invalid`，加入 Fleet cap 后先由 run lease 返回 `StaleFence`。修正精确预期并增加持久 lease cap 断言，没有放宽成任意错误。新增恢复后新 fence 完成、关闭重开数据库、过期后精确 replay、旧 fence/冲突结果拒绝的组合回归后，完整 package **128/128 通过、零跳过**。最终代码与通过测试的代码逐字节相同；随后 required fix/fmt 未改变源码。失败、完整日志、11,579 个源条目的前后清单与运行器均保留于 [原生资格证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da959a4f229bf042310cef10e2827edfb453464a/qualification/circuit_main_reconciliation_20261204/README.md)。该证据证明窄包原生结果，未代替发布后的 GitHub CI。

剩余边界具体而非抽象：activation 自身未保存原 dispatch owner/request 映射，host 仍须在 dispatch 前持久化它；Fleet authority 已过期时不能凭恢复 API 首次写入新完成结果。已持久化的 exact replay 与重新取得执行权是不同操作。

### 3.4 把 Cell 完整依赖与当前主线放进同一个源码版本

三方树比较显示，#7997 与 main 的共同基点是 `66fc246b774c2caf1c120c1f5757eb42b1274b32`，GitHub compare 的300文件页不足以代表完整变化。实际完整树比较发现 Cell 侧相对共同基点变化345个路径，主线变化546个路径；真正文本冲突是 Neuron 的 `lib.rs` 和 `shared_encoder.rs`。只拿 source-set 的八个文件无法在缺少其 Cell 依赖的 main 上工作。

本轮以已发布 #7998 为父，发布 [PR #8000](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8000)，提交 `3a001eaa79bdfc149d42afbd3120a327c80a1939`、tree `f0d4b5c78263793decb0d66acf9c562afc70679b`。移植完整 Neuron 依赖闭包与必要 examples；保留18个 main 独有 Neuron 文件和全部七个已验证恢复文件。20个旧 driver 构造器按真实请求补齐 `request_id/generation`，共享 encoder 同时保持主线的请求/代际拒绝与 Cell 的 feature-space/driver 区分。新增两个组合测试覆盖正确映射和错误 request、generation、artifact、width 的拒绝。完整主线和组合后的全源 caller 搜索均未发现 Neuron 之外的相关构造器。

同源运行原命令 `just test -p codex-hepta-neuron --locked --offline --test-threads 2` 得到 **375/375通过、零跳过**；runner45.488秒，测试10.234秒，单核配额/4GiB。随后 scoped fix20.366秒、fmt3.856秒均成功且未改变11,669个源条目。最终91个覆盖文件与测试输入一致。这闭合了所述 Cell/主线接口组合的窄包验证；真实 Worker/Agentd 接入还需在最终组合版本上独立验证，不能由这375项代替。

### 3.5 发布后的 CI 与完整告警审查

#7998 的 GitHub blocking-ci 已结束为失败，不能用128项本地 package 测试替代。逐个读取全部九个失败 job 的完整日志后，八项的失败位置是远程执行器拉固定 OCI 镜像时收到401；另一项 Intel macOS 在依赖获取时无法解析远程执行服务域名。原 Windows 四个测试 shard、release、Clippy，三平台 native paths 和其他基础检查成功。这里记录的是确切故障位置，不推断恢复环境后所有 Rust/Bazel 目标必然通过。完整失败日志与hash见 [原CI读回](ci_observations/hepta_recovery_7998/README.md)。

Chain #1064 已增加提交 `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94`：在原时限内重试 Darwin 尚未确认退出的非回收观察，仍要求原严格进程组核验；96项本地控制通过。仅刷新实际审查过的源码映射，四个原冻结输入逐字节保留；18项原负控通过，2,650个声明路径检查为HOLD。原失败和新证据见 [CI修复](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/evidence/circuit-router-readback-20261204/ci_followup/README.md)。该head实际Linux x86/ARM的head与merge控制通过；两个macOS job均为cancelled、无steps、日志返回404，原因未知，不能计为原生Darwin通过或同一缺陷复发。

新的真实PQ CI通过上述路径映射后，发现partition runner内层仍固定旧process-owner blob，因此在执行131项控制之前拒绝。已发布精确绑定修复 `ce8fa71391c91eaaddaaaff2c5944003d4864e43` 到独立 `fix/chain-pq-source-owner-pin-20261204-cdaf` 分支：两层loader分别核对新owner与runner，旧pin仍拒绝，当前映射增加两个实际launcher至2,652条。实际loader链、原131项完整名册、一个原bounded child及全映射检查通过；总wall2.109秒、parent CPU1.612秒、child CPU0.069秒。原131项、(66,65)分区、600/540秒上限、四个冻结输入不变。见 [本次源码和原拒绝](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ce8fa71391c91eaaddaaaff2c5944003d4864e43/evidence/circuit-router-readback-20261204/ci_followup/owner_pin_followup/README.md)。此分支尚未触发又一轮完整PR矩阵，不能称新head的实际PQ工作流已通过。

#8000 的新blocking-ci也实际结束为失败：全部九个失败job均记录固定OCI镜像拉取401，其中ARM与x86执行器使用两个不同固定digest；不是将#7998的结果抄到新head。日志未观察到Rust错误代码，但不能据此认定恢复镜像服务后全量编译必过。[新head全部失败日志](ci_observations/hepta_integration_8000/README.md)单独保留。Chain另一完整P2P包运行942/943通过，唯一失败是已准备好的rendezvous在原200ms请求内未返回header，实际204.370ms时WouldBlock；原因仍在诊断，未放宽时限。见 [74f各项实际CI读回](ci_observations/chain_followup_74f/README.md)。

同一原 Chain tree 的六份 CodeQL本地SARIF中，每份Rust扫描有979条、Python有2条、Actions有0条。已逐条审查981个独立结果及121个相关文件，另查60个门控上下文文件。Rust规则实际severity为9.8，Python为7.5，不能把result里未直接写level解释为无严重度。现有Rust条目归因于实际测试门控、研究/错误对照和使用前完整覆盖的缓冲区，没有在这些具体位置确认新的生产固定密钥漏洞；两个历史Python工具仍保留未修复的正则复杂度缺陷。未找到指定现行入口的字面调用，不排除手动/动态调用。完整逐条表、原始流、源码和根审阅者的独立离线核验见 [告警审查](ci_observations/codeql_095/README.md)。这既不证明全仓无漏洞，也没有dismiss、过滤或降低门槛。

独立的CodeQL API导出因未取得exact-source analysis/check而失败；配置读取403不能证明default setup被关闭。SARIF已成功生成与API安全门已通过是两个事实。原priority历史导入在1800秒服务寿命内完成3221/4105次单页成功返回，余884次未完成；之后的冷重开/腐坏索引门未到达。原四秒压力确认只独立导入前两页，第三页在work阶段到期，六层确认未完成。这些真实性能失败的原trace、同源19个调用链文件和独立离线核验见 [priority诊断](ci_observations/priority_095/README.md)；不通过延长寿命、减少工作量或放宽确认门追认资格。

### 3.6 原输入、许可和训练结果跨真实进程退出保持一致

以#8000为父发布持久训练切片，提交 [`113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc)，tree `1d135473c81fadf42ea8617b2fc6ce8c7de28783`，分支 `feat/cell-training-owner-20261204-cdaf`。原请求、parent bytes、绑定/来源/动作/target law、训练与成对保留行、预算和两类授权观察，在发出不可Clone的单次permit之前写入原journal和独立witness。run再次读取source-use与model-update owner，只有完全相符时才调用一次原learner；保存原receipt和候选bytes，NoUpdate与错误同样留痕。

冷恢复只读回事实，不能从AdmittedUnknown重造permit或learner，也不能凭lost ACK重做fit。完整未确认frame可以与原witness协调恢复；已确认前缀被截短则拒绝。真实child分别在准入和完成后直接exit42，没有依靠Drop清理；父进程重开原文件，验证未知状态不重做、已完成状态保留完全相同的receipt/artifact与冷数值结果。测试材料经过六次实际Cell prepare/infer/decide/commit和原history/ActivationIdentityEncoder链；授权owner与任务标签是明确fixture，没有把它当真实外部用户迁移。

原生package最终**385/385通过、零跳过**，测试13.457秒、完整命令32.572秒，单CPU/4GiB。此前编译错误、384/385首轮以及NoUpdate fixture错误都保留；修正的是错误fixture预期。385为测试运行器计数，包含一个在普通调用时不执行工作的child入口；真实两个子进程由父测试启动，不能把385解释成独立学习实验。完整失败、成功和source hash见 [发布资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/qualification/cell_head_training_20261204/README.md)。另有 [独立只读复核](cell_training_owner_review/REVIEW.zh-CN.md)，14/14最终源码文件hash一致。

它仍是可接入的持久owner边界。生产model-update授权adapter尚缺；原文件+witness唯一对象路由及目录持久性由Host负责；两个顺序读取不构成跨owner原子撤权。严格source frontier/revision等值会拒绝部分合法增量进展；fitter CPU计数不覆盖外围序列化、owner查询和sync。普通候选仍为DENY_ALL，训练记录本身不授予publication、adoption、FinalUse或utility credit。

## 4. 真正“边使用别的 agent，边在线训练”缺的调用链

main 的 [Worker binary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) 实际调用 `run_intelligence` 或 `run`，没有调用 `run_intelligence_with_learning` / `run_intelligence_with_durable_learning`。这些 helper 的 caller 在 native terminal capture integration fixtures 中。Agentd 的真实 main 也没有 shared-terminal/intuition learning bootstrap；config 默认置空。测试可以运行真实 driver，但这仍不等于普通 binary 已自动采集用户轨迹。

已有 FinalUse 配置不能直接变成 learning grant。`NativeDurableTerminalLearningV1` 另外要求原 learning owner、Memory Replay policy、已见证的 Generator Decision、独立 Observer endpoint/identity 和期限。`SharedTerminalRuntimeHandleV1` 是进程内 sender，prepared handle 含 `Arc` owner identity；当前 Agentd public method 没有对应的跨进程 prepare/commit。把这些字段填成同一个 digest 会破坏原权限设计。

本轮实现的真实切片是：显式capture-only daemon bootstrap，复用sole ledger/witness和原source grant；受保护Unix IPC；prepared owner identity留服务端；Worker明确opt-in后走真实durable capture路径。dispatch前检查配置、当前grant、原签名Decision与活跃run；真实terminal后仍执行原prepare/commit全部验证。断线、超时和lost reply只能恢复原journal/历史结果，不能再次执行未知provider操作。阶段tree `e650077080dd8bf19a489bb395c1c520261fdb49` 的真实Agentd+Worker进程测试8.202秒通过；另有10项capture lib与两项原local durability控制通过。

进一步审查发现该阶段还缺实际Decision snapshot匹配及同名run释放/重建的ABA隔离，不能据前次通过宣布完整安全闭合。新源码将原完整RunSnapshot和服务端私有Arc incarnation一起固定，检查后持有原owner guard到append；相同ID、相同snapshot的重建也不能复用旧prepared许可。新增显式`capture-decision --operation admit|history`，接收原Generator签名和原predecessor，经当前run/Memory/ledger owner准入；持久intent后才发送，不生成Generator身份。它解决只消费预种Decision的有限fixture问题；Linux实际binary、丢回包和新run路径需在最终同源版本上验证，目前进行中。

这条真实capture路径记录的是原签名Decision和与native terminal/run/source绑定的Outcome；Observation包含prompt/request/output摘要及token/状态等，并没有完整逐工具轨迹、原始训练文本或可训练feature batch。Censored Observer的value/observed_at仍为None。因此即使最终进程资格通过，也不能把它记作“真实外部用户已经在在线训练”。下一source adapter必须找到原始内容的真实持久owner及当前用途许可，并验证内容和摘要相符；仅有hash不能补出训练材料或有用性标签。

### capture 后仍需一个真正的训练 owner

#7972的`cell_evidence_runtime.rs`只持有已有Cell journal并读取`witnessed_checkpoint`；没有训练写入口。#7994的`witnessed_history`能核对原frame、完整后缀和独立witness，但历史activation数值本身不是训练用途许可。它们的原统计对象和update attempt主要在内存中；3.6节的新持久owner关闭了原文件上的单次训练/恢复切片，尚未提供生产权限adapter。

后续真实接线仍须从原Decision/Observer与内容地址取得明确target recipe，持久化Cell历史anchor、当前Replay/consumer/parameter scope、parent/encoder generation、完整action顺序、row ID、retention split、attempt和预算。新owner持久化已准入raw rows，但冷Unknown只供历史核对；重新训练必须由上层明确授权一个新attempt，不能自动重建permit。

`ProductionDecisionV2.selected_candidate_id`未必是外部agent的tool action；physical terminal success也不是任务有用性标签。二者都要通过明确target recipe对齐。现有`LearningArtifactOwnerService`的shared-terminal adapter只接受TabularOperator。新dense ordinary loader复用真实签名CURRENT、registry chain和immutable bytes，检查parent/candidate的family、相邻generation、Cell/encoder/action shape和冻结参数，继承dataset withdrawal集合，每次预测重读Replay与CURRENT；任何失败丢弃cache。独立审查发现并修复“CURRENT I/O后仍沿用旧时间”的缺口，修订版在最终同步使用前以真实时钟重验全部时间窗。它严格要求父/候选为同一个current Replay use，因此未声称跨来源权限聚合；training_use_digest也只是历史承诺。当前源级复核完成，真实ordinary owner冷加载测试正在最终组合版本执行；没有添加自动publisher或伪造model-update grant。

## 5. 可行的系统结构与 Neural Circuit 形成条件

应先把工作单元定义为“带类型、用途、版本、输入分布和预算的学习模块”。用户提供的是获准访问的可见 prompt、回复、tool call/result 和可验证 outcome；不可见的隐藏推理、logits、KV 或内部权重不能由轨迹自动恢复。不同 teacher 的好答案、动作风格、任务奖励也不是一个无冲突标签空间。

```mermaid
flowchart TD
  A["授权的可见交互"] --> B["采集与来源 owner"]
  B --> C["可撤销训练行"]
  C --> D["共享 encoder 与类型接口"]
  D --> E["局部 Cell 更新"]
  E --> F["新任务收益与旧任务保留"]
  E <--> G["有预算和版本的 Circuit"]
  G --> F
  F --> H["持久 artifact 与实际采用"]
  F --> I["保留失败与拒绝推广"]
  H --> J["执行核验与效用结算"]
```

### 5.1 高效连接应先减少重复工作

现有 `SharedEncoderOwnerV1` 每次请求实际只调用一次 driver，并通过 `Arc` 把同一个 immutable feature slice 交给多个 Cell，这是可利用的效率原语。若有 m 个 head，共享路径成本近似为一次 encoder 加 m 个局部 head，而不是 m 次 encoder。这个收益要求输入、encoder law/generation 和 feature coordinate 确实相同；相同维度不够。

紧耦合数值 Circuit 宜放在同机或低延迟资源组内；跨用户网络优先传有界、压缩、内容绑定的事件、专家更新或低频同步结果。每个 token 都跨不稳定公网调用多层 Cell，会将网络往返、序列化和排队加入关键路径。候选边的收益需要扣除 sender/receiver 计算与通信成本，不能只看一个 head 的调用时间。

统计量也并不天然节省内存或带宽。按本轮真实实现，64个非bias特征、10个action、256行、16个来源时，每份完整 Q48 Gram/RHS 内容为78,000字节；保留16份原来源和一份aggregate，再加两份行身份，逻辑内容下界已有1,375,152字节，尚不含parent、scope、solver副本和分配开销。因此应让小型活跃表示与不可变数据共享发挥作用，不能把每个来源的密集训练状态复制到每个Cell。完整公式、不同维度对照和时延边界见 [资源推导](RESOURCE_SCALING.md)；它是源码数组大小推导，不是实际网络或RSS测量。

在共同固定坐标下，连续两个 affine head 可折叠为一个 affine map；连接数量增长不会自行增加这种函数类的表达力。非线性、独有信息、任务分解、可学习路由或新表示才可能带来额外价值。必须与共享同一 Sparse/encoder 的强 flat 对照、固定图和单模型对照比较。

已有 [#7654](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7654) 确实观察到 native Cell 消息因果作用，但 same-Sparse flat 的 MSE 约 `9.319e-11`，优于 chain 的 `1.186e-9`。已有 [#7737](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7737) 两个独立执行均为 56 个候选、零个通过原“零旧回归且新任务至少 48/60”门。这里没有重跑或重新包装这些历史结果。

最新 [LatentCommBench](https://arxiv.org/abs/2612.03355) 比较七种 latent communication 方法，在其两种受控设置下平均分都未超过单模型或文本参照；最强 learned interface 落后相同 agent 的文本通信 11.81 分，payload 约为 12,700 倍。这是有限 benchmark 的反证压力，不是 latent 通道永远无用的证明。它要求 Hepta 的消息通道先证明接收者实际利用了样本特定信息。

### 5.2 拓扑需要选择机制，不会因并发自然出现

当前 Circuit V2 每个非 terminal completion 只选择一条 edge 并创建一个 successor；Join 验证的是有界 opaque receipt IDs。Neuron population 内部的稀疏 recurrent projections 与这个任务路由状态机是两个层次。现有代码不能据此宣称已经学出了跨 Cell 神经拓扑。

合理的增边条件是：在冻结输入类型、版本、工作预算和独立任务上，该边带来的额外效用超过成本；用切断、同大小错配、文本/typed message 和同预算 flat 控制排除重复输入、额外计算或泄漏。router 应有稀疏 top-k、负载与超时界、abstain 和 fallback；边没有收益就剪枝。新 Cell 可以按残差任务分布产生，合并/拆分则依靠可检验的互补性，不能按注册用户数直接增发“神经元价值”。

跨站点训练还要保持共同表示与 expert 更新的版本关系。[MoE/DiLoCo 的近期实验](https://arxiv.org/abs/2612.01273) 在小模型、2/4 worker 范围内表明，shared layers 与 experts 同步节律失配比简单降低全模型同步频率更危险。它不是无许可、拜占庭网络或任意 Cell 互联的保证。

### 5.3 反馈回路的组合安全要单独证明

本轮给出一个精确反例：两个 disjoint edge 更新各自稳定，合起来却失稳。

\[
A_0=\begin{pmatrix}0&2\\2/5&0\end{pmatrix},\quad
2\to12/5,\qquad2/5\to12/25.
\]

原系统两步增益 `4/5`，单独更新为 `24/25`，共同更新为 `144/125>1`。从 `(1,1)` 出发 40 步，原系统每分量约 0.01153，任一单独更新约 0.4420，共同更新约 16.9453。不能靠每个 Cell 各自通过保留集就批准共同回路。

在明确的不变域、固定输入/调度/路线下，若非负误差满足 `e_(t+1) <= L e_t + delta`，比较矩阵逐元素非负 `L>=0`，并有正向量 `w>0` 与 `Lw<=qw, 0<=q<1`，令 `||v||_w=max_i |v_i|/w_i`、`d=||delta||_w`，则 `||e_t||_w <= q^t||e_0||_w + d(1-q^t)/(1-q)`。分别验证各 Cell 不等于获得组合系统的共同比较矩阵。异步版本需要同一消息历史和相应界；路由跳变、reset 与 timeout 不能直接假定 Lipschitz。强连通分量可作为局部共同验证与版本提交单元，无需让全网每次更新都拿全局锁。完整证明及精确检查见 [研究附录](FEEDBACK_AND_ADAPTIVE_EVALUATION.md)。

## 6. 权重编辑能替代哪些训练，不能推出什么

对固定表示 `z=phi(x)` 和平方损失 readout，目标

\[
\sum_i\|Wz_i-y_i\|^2+\lambda\|W-W_0\|_F^2
\]

在 `lambda>0` 时有唯一解 `W=(T+lambda W0)(S+lambda I)^(-1)`，其中 `S=sum zz^T`、`T=sum yz^T`；更一般地需要 `S+lambda I` 正定。无正则且奇异时，不能使用这里的逆矩阵表达式。实现中应解线性系统，而不是显式求逆。相同 feature/target 和权重定义下，不同来源的 S/T 可以相加；代数等价本身不需要来源统计独立，泛化判断则另有条件。固定 parent 下撤销完整匹配贡献可以减 S/T；父先验只能加一次。这是有监督统计学习，有数据、目标和求解成本，确实可以不运行 BP。

但 frozen features 不会自动获得原表示不存在的信息。若要求所有旧 affine logits 严格不变，旧 augmented features 满列秩时 `X_old DeltaW^T=0` 强制 `DeltaW=0`；放宽到分类保留、阈值约束或扩展表示后，问题才不同。非线性算子有解析前向，不意味着其参数最优解也有解析式。Jacobian/pseudoinverse 编辑通常只处理局部线性化；真实 reset、门控和回路需要重新验证。

[WeightCode](https://arxiv.org/abs/2611.25476) 给出了积极证据：冻结 LLM 写可执行权重程序，在受限任务/示例/检查与保留条件下安装新能力；程序在多个独立训练网络上重新计算编辑可转移，直接复制 fixed delta 则几乎没有收益。[WeightLoop](https://arxiv.org/abs/2611.07319) 则用真实科学反馈拟合持久修正，部分任务只改少量输出 bias。它们说明“可复用编辑程序 + 明确结构/反馈”值得研究，不能推出任意模型、任意轨迹、任意新能力都能代替梯度训练。

公平比较的成本应为：轨迹准入 + encoder + 统计构建 + 编辑器生成/搜索 + 求解/优化 + 全部候选验证 + 保留集 + 序列化/冷加载 + 通信/证明。单次编辑快不等于整个系统快；如果 encoder/验证占主导，省掉 head BP 的 Amdahl 收益很有限。编辑程序的生成费只能在真正复用它的独立后续工作中摊销，不能每次复用都按“节省的名义 BP 算力”重复领奖。

### 6.1 既有真实 PEN 结果：局部编辑有收益，梯度参照不能删

[既有 #7996](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7996) 的 24-cell、10,664-byte F32 模型和冻结 48 维表示给出了以下历史官方 test 结果，样本数 3,498：

| 方法 | 正确数 | 准确率 |
| --- | ---: | ---: |
| 原 checkpoint | 2,880 | 82.3328% |
| closed-form ridge | 2,985 | 85.3345% |
| 同平方目标 MSE L-BFGS | 2,986 | 85.3631% |
| cross-entropy L-BFGS | 3,247 | 92.8245% |
| 后继固定 LDA | 3,012 | 86.1063% |

这些是此前执行，非本轮新训练。历史 test 已经暴露；head-only 梯度也不是全网 BP。它们支持先优化小 head，但不支持“无梯度方法质量更高”的结论。LDA 的 top-1 改善同时伴随 NLL 退化，也表明指标不能互相替代。

### 6.2 本轮新增：真实来源退化与外部作者迁移

本轮从原始 UNIPEN 轨迹恢复 `(split, raw source-group token)`，以逐行标签和坐标重采样唯一匹配核对 7,494 train / 3,498 test 行。原 `.names` 说明 30/14 位作者，但不直接定义 `.COMMENT` 每个整数；因此把 token 解释为 writer 是有依据的推断，不是认证身份。首次错误的跨文件 token 唯一假设被断言拒绝，原失败保留；随后仅修正作用域，未改候选、预处理、指标或样本。

四个 checkpoint 不再拟合。历史 test 的 14 组中，ridge 总体提高 3.0017 个百分点，却有 5 组净退化；最差组修正 1 个原错样本、破坏 14 个原对样本，净下降 5.2209 点。LDA 有 1 组退化；CE 各组净改善，但仍有旧正确样本被破坏。将 ridge 最差组的既有预测权重复制十倍，总体收益变为 -0.2091 点；这只是权重敏感性，不是新增用户或训练。

随后在下载/观察前冻结候选、代码、预处理、指标和双方向敏感性方案，使用 [UJI 的官方外部数据](https://archive.ics.uci.edu/dataset/160/uji+pen+characters)：11 个明确 writer 文件、220 个数字，每人20例，全部用于评估，零拟合。UJI 明确 Y 向下，PEN 的方向没有被一手元数据认证，因此两种方向完整报告，不能事后选高分方向作为主结果。

| 固定输入方向 | 原模型 | ridge | CE | LDA |
| --- | ---: | ---: | ---: | ---: |
| `as_stored`，正确数/220 | 34 | 36 | 26 | 32 |
| `y_reflected`，正确数/220 | 185 | 197 | 202 | 195 |

八次完整 F32 scalar forward 与下载/解析/写出过程共约 0.278 process CPU 秒、7.67 wall 秒，无 teacher/GPU/训练。两个方向都存在 writer 退化。高分方向的 CE 修复 24 个原错、破坏 7 个原对；它没有满足严格逐例保留。仅看跨两个方向均成立的准确率结论，ridge 对原模型有净提升，但仍不能推导每位用户受益。

这次是固定候选在外部公开数据上的迁移评估，非真实 agent 用户、非秘密未来测试，也没有被事后转换为正式采用资格。更直接的工程启示是：16维数组匹配不等于 feature ABI 语义匹配；坐标映射的影响可以超过编辑器之间的差别。完整计划锁、逐组统计、UJI 逐行输出、源码/模型 provenance、失败与许可证见 [研究证据索引](research_evidence/README.md)、[PEN 来源诊断](research_evidence/pen_source_group_probe/README.md) 与 [UJI 固定外部迁移](research_evidence/uji_fixed_transfer/README.md)。主封存 ZIP 有32个 manifest 数据项和两个封装文件，共34个成员。

可复现性审计发现，封存脚本仍引用旧绝对目录，且主包未包含四个 checkpoint、PEN 原归档和原标量库。因此本轮另补 [独立输入包与显式路径重定位 adapter](research_replay/REPRODUCIBILITY.md)，不改写原协议、脚本或结果。在全新目录、断网和20秒 CPU 上限下，一次重放用了约3.3945秒进程 CPU、0.03524秒子进程 CPU、3.46765秒 wall：UJI 的12个保留数组（标签、作者、两输入、八 logits）逐比特一致；PEN 完整来源映射、统计和 original 全测试输出摘要一致。历史 PEN 三个编辑头未保留逐行 logits，所以没有声称对不存在的旧数组做了逐比特比较。这是结果暴露后的可复现性验证，不是新增盲测。

之后的 [坐标元数据补查](research_evidence/metadata_followup/POST_EVALUATION_METADATA.md) 找到通常 UNIPEN 左下原点的惯例证据，但 PEN 引用的 `dene.doc` 未随官方归档分发，也缺少明确实例轴声明；UJI 同样称 UNIPEN 却明确 Y 向下。故仍保留实例方向未认证、两个方向全部报告的原结论，没有追认高分方向为事前主要结果，也没有再次训练或选择模型。

## 7. “用户越多越强”需要额外的统计和信息条件

本轮精确 one-hot 反例取共同 `z=1`，A 有100条目标 `(1,0)`，B 有1条目标 `(0,1)`，父权重0、ridge1。pooled optimum 是 `(100/102,1/102)`，总目标从101降为301/102，但 B 的预测损失从1升为20201/10404。正确来源承诺、精确矩加法和 pooled equivalence 都不等于正迁移。用户等权会改变目标，不能默默替换；更不能将同一用户的重复轨迹当独立信息。

被动轨迹也存在可识别性限制：两个环境可以在所有 teacher 选择过的动作上完全相同，却在未观察动作上给相反奖励。再复制多少既有轨迹也无法区分。需要获准的探索、student 自身访问状态上的有效反馈或可信结构知识。[DAgger](https://proceedings.mlr.press/v15/ross11a.html) 针对的正是 sequential imitation 中状态分布随策略改变的问题；[TrustMOPD](https://arxiv.org/abs/2609.23697) 的多 teacher 方法也依赖在 student prefix 上获得相应 teacher/reference 信息，不能仅凭外部黑盒文本日志照搬其保证。

持久模型应逐步形成任务条件化专家和可复用表示，再经明确目标蒸馏/训练形成独立 student。若关掉外部 teacher 后仍依赖外部 LLM 完成每次推理，它属于有价值的路由/服务组合，但尚未证明一个独立 foundation model。最终验收需要冻结独立模型 artifact、断开 teacher 后运行、跨未见任务和模态能力、持续学习保留以及端到端成本。

### 撤销还必须处理父模型和encoder的历史影响

从本代S/T减去来源，只保证同一个parent下的当代重建关系。若parent已吸收该来源，后续ridge仍以parent为先验，它的影响可以继续传播；即使本代训练行完全不含该来源也一样。固定后续数据、正lambda和精确实数下，父差异经可逆矩阵传播，有限次这种更新不能保证恰好为零。已完成一个1/2→1/4的最小反例和五步精确传播检查；这不声称机器遗忘普遍不可能。真实系统应继承来源闭包、撤回后先拒绝继续使用，再在干净起点按明确目标重建。[推导、实现关系与三项精确检查](WITHDRAWAL_AND_LINEAGE.md)区分了停用工件、统计减法和反事实遗忘。

### 统计量不是天然的隐私边界

这一点可直接由本方案的代数推出。对含 bias 的单行 `z=(x,1)`，其 `S=zz^T` 最后一列直接含 x，`T=yz^T` 最后一列直接含 y。若公开的前后 aggregate 只差一行，同样可由差分取回该行。没有上传原始文本，不意味着局部 feature/target 统计可以无条件公开。

当前 source-set 类型没有网络导入/导出接口，因此这里不是一个已发生的数据泄露报告。它是将来跨用户传输或链上验证必须面对的设计约束：优先在授权本地 owner 内保留敏感来源，公开有界承诺与所需证明；若使用 threshold secure aggregation、噪声或其他保护，必须明确串谋/差分查询假设、受保护对象和效用代价。不能把精确可撤销统计量直接称为匿名数据，也不能认为 provenance hash 自动实现保密。

### 持续试验不能反复消耗同一个“独立”测试集

若允许任意指定 n 个已知输入的二元预测，查询精确正确数，只需 n+1 次 aggregate query 就能恢复所有标签。本轮穷举8位标签的全部256种配置验证此例；这不是对现有 Hepta endpoint 的漏洞指控，而是反复 score feedback 的统计边界。

一个明确的充分规则是：第 k 次候选只能依赖此前历史，先冻结候选/parent/runtime/指标及该块样本数 `n_k`，再采与目标条件均值一致、给定此前历史后独立的新任务块；配对收益 D 在[-1,1]，使用 `alpha_k=alpha/[k(k+1)]`，下界

\[
L_k=\bar D_k-\sqrt{2\log(1/\alpha_k)/n_k}.
\]

仅在 `L_k>0` 时宣布条件期望收益为正；要求至少 `epsilon` 的收益时使用 `L_k>epsilon`。在所述条件下，单次错误声明概率最多 `alpha_k`，整个声明族的错误概率最多 `sum alpha_k=alpha`。这条固定块公式没有授权块内反复偷看或数据依赖停止。提前停止须用 time-uniform 规则或正确的多重预算；所有 worker、用户、分支、重试、指标和模型代际不能任意重置 alpha。本轮另给非负 supermartingale/e-process 构造和精确有限验证，允许有足够证据、无望或预算耗尽时停止，而非必须把机器跑满20小时。十四项数学检查通过；它们不等于十四个真实用户实验。

## 8. HIA 有用的位置与不能替代的证据

HIA 最有价值的方向是把 Cell 的输入/输出、数值域、范围、状态所有权、借用、版本、预算和拒绝行为做成明确的机器执行契约。对去中心化环境，稳定的确定性 kernel、可重放 operator 和成本上界，有助于降低执行核验/争议成本。语言本身不能产生独立任务、真实用户、正确标签或泛化收益。

已有 [Chain #1061](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1061) 实际验证了四系数、单 residual 坐标的 signed Q24/i128 HIA 核：971 个合法数值、218 个拒绝、8 个 ABI 控制，共1,197次 native call；与 Python 任意精度和原 Rust residual 块做对照。它没有求解参数，不覆盖最大65系数/全坐标，不认证 Gram/RHS，也不构成完整 gap/adoption/共识证明。保留这些界限比把核的运行次数称为训练收益更有意义。

在最新读取的 #949 head，当前 audit 记录438 kernels、114 foundations、761 HIA sources，全部26原 package 仍保留、零退役、九项全项目门仍 OPEN；原 W1 四秒压力门仍失败。这些是该候选审计记录，不是本轮重跑的全链资格。不要用源文件数或组件 PASS 推断 whole-chain replacement。

本轮对原priority确认trace补齐同源调用链后，确认九个成功页的W1 work及Host checkpoint确在同一线程的嵌套时钟内。Host占该work线程CPU的93.4718%–93.8313%；若Host CPU固定，即使把其余所有工作降为零，该子区间最大加速仅1.06984134倍。此条件上界不适用于整个job、wall time、其他worker或另一4105页场景。失败第三页只完成373次检查，首次transcript tile前至少需385次，故尚未到该页矩阵tile、M06或SQL持久化。HIA/数学kernel不能被预设为这里的主要优化答案。[同线程推导与原始整数](ci_observations/priority_095/HOTPATH_SUPPLEMENT.zh-CN.md)保留完整前提。

等价Host优化也不能凭syscall数宣称成立。一次新`OPENAT2_REGULAR` feature probe在执行主机Linux6.18.64返回EINVAL；该主机不支持候选，没有接着跑无意义A/B，更不能据此推断实际CI kernel。全部新执行仅毫秒级probe及只读证据投影，未重跑53分钟历史矩阵。原1800秒、4105页、四秒/六层确认与CPU配额保持。

[Verde](https://arxiv.org/abs/2502.19405) 展示了在至少一个诚实提供者等明确前提下验证 ML 执行的路线。即使执行完全正确，“这次学习是否改善未见任务”仍是不同命题。HIA 可以承载前者的部分数值/状态契约，不能自动解决后者。

## 9. Proof of Useful Work 应分开核验哪些命题

| 层 | 需要证明的事实 | 现有代码的实际边界 |
| --- | --- | --- |
| 来源与用途 | 轨迹/参数用途获准，source/consumer/撤销状态真实 | Memory/签名 owner 有相关原语；普通生产入口和 dense training owner 尚未连通 |
| 执行 | 按冻结程序和输入计算，候选 bytes 与 receipt 一致 | PoN transcript、确定 kernel、归档读回可核验有限关系；普通 hash 不是 host attestation |
| 新增性 | 没有复制同一事件/旧成功/旧测试重复领奖 | exact duplicate 与 known-source partition 只是部分条件，隐藏共同控制仍未解决 |
| 学习效用 | 冻结候选在独立新任务上胜过 parent，旧任务保留 | 当前真实组别诊断揭示负迁移；没有全系统独立用户通过证据 |
| 实际采用 | 同一 accepted artifact 经 ordinary cold-load/adopt/FinalUse 消费 | 现有 tabular owner 可复用，dense adapter 和真实后续用户消费仍缺 |
| 完整成本 | editor、失败候选、验证、通信、存储均计入 | 局部 MAC/CPU/服务账单不能替代全成本；本轮仅修路由一致性 |
| 经济/共识 | 奖励不能被廉价复制/Sybil/联盟策略放大，安全与资源预算成立 | known-source map 不是 anonymous identity oracle；production/independence flags 仍 false |

`pon_work.rs` 的 challenge/transcript 重算不单独证明独立需求和模型收益。`model_source_composition_v6.rs` 明确假定已知来源/收款者，不探测隐藏共同控制。`model_task_windows_v1.rs` 的 owner signature 不能证明标签真实或任务未泄露。`adoption_boundary.rs` 的 pins 明确不是 host attestation。`cell_learning_business_economics.py` 保留 external budget origin 和 cost completeness 未验证。应保留这些正确的拒绝边界。

服务费可支付一项按合同完成的服务；有用学习 bonus 应依赖另外的增量效用证据。网络安全还需对手成本/收益模型，不能让“我声明做了很多训练”直接获得共识权重。高效的编辑复制本来应节省资源，不应因计算更省而被迫烧算力来领取名义工作量奖励。

## 10. 剩余门与下一项可验证工作

| 门 | 当前状态 | 真正闭合所需证据 |
| --- | --- | --- |
| 冻结路由归档一致性 | 本轮局部修复、80项测试与256数值对照通过 | 上游 review/CI/正常集成；不得扩展成执行认证 |
| 多来源统计代数 | 本轮原语345项package测试通过 | 多来源准入与durable owner、撤销、实际update/adopt接线 |
| Cell与main同源组合 | 已发布#8000，375项package测试通过；全CI有真实镜像401失败 | capture/Decision/dense loader最终同源资格及原外部CI |
| Circuit 安全恢复组合 | 本轮128项package测试通过 | host原dispatch映射、实际原结果认证、跨Fleet续约/权限的liveness协议 |
| 真实Worker capture入口 | 阶段双binary通过；随后snapshot/ABA修复待最终组合资格 | 新Decision准入、同一head真实双binary成功/拒绝/lost-reply/cold-recovery |
| dense持久训练owner | 已发布113391，385项package通过；生产权限adapter未闭合 | 真实source-use/model-update授权、唯一原对象路由、增量frontier协议 |
| dense普通工件消费 | loader源级审查完成，同源原生资格进行中 | 实际ordinary冷载/撤权/代际拒绝结果；真实publication/adoption/FinalUse仍另需授权 |
| 跨用户净收益与保留 | OPEN，已有明确退化 | 预冻结、多独立新用户/来源、匹配成本和保留门；不得用复制样本凑人数 |
| 学得Circuit优于强flat | OPEN，旧对照未支持 | 有因果消息内容、同预算单模型/flat/text、独立任务上的真实优势 |
| 权重编辑训练时间优势 | 局部可行，全系统UNKNOWN | 同反馈/参数/质量/保留条件的全生命周期比较，含编辑器生成与失败搜索 |
| PoUW经济和生产共识 | OPEN | 对手策略/来源控制、成本与效用验证、真实采用和原压力门同时通过 |
| 独立foundation model | OPEN | 断开teacher的同一独立artifact，多任务迁移、容量/表示成长与持续保留证据 |

已完成的局部门不能代替科学和部署输入。真实授权来源、原Generator/Observer身份、当前Replay grant、独立未来任务和结果，需要真实系统提供；继续写代码可以完成可达接线和受控进程验证，但不能在缺少这些事实时宣称全部 blocker 闭合。

已有续研定时任务经只读核对均为暂停；本轮没有新增或恢复定时任务。机器预算用于有明确问题和停止条件的验证，没有启动按20/24小时占满资源的训练。持续推进应由新反例、失败定位、实现和下一项有区分力的实验驱动，不能由计时器或时长证明代替。
