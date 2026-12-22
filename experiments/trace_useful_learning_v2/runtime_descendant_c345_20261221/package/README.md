# §9C.3–5：固定原始锚的真实 readout 候选、发布、采用与恢复

本次已实现并通过正常门槛的范围，是**同一个 Cell 的有界 native readout，从真实服务的 g2 生成、发布并采用 g3**。原始 g1 继续定义累计 ridge 目标；g2 提供实际当前模型及非 action 参数；g3 只有在真实 runtime owner 完成当前性检查和持久采用之后才开始服务。

正常库门槛 **429/429 PASS**，正常 Agentd 集成门槛 **79/79 PASS**。Agentd 中新增 C3 八项、C4 三项、C5 六项，另有原来的 62 项回归；四个 process helper 默认 skipped，由相应 active parent 在测试中明确调用。没有把默认 skip 写成零，也没有把静态审阅或编译成功当成测试通过。逐项清单见 [ACTUAL_QUALIFICATION.json](qualification-summary-v1/ACTUAL_QUALIFICATION.json)。

本包由 source_checkpoint 封存，Git 发布由 root 单独执行。本报告保留生成时状态；只有后续 root 发布 receipt 能证明推送已完成。各原始 overlay README 中的“未编译/未测试”是它们独立生成时的事实，原件没有被回写；当前组合资格以上述门槛和本报告为准。

## 1. 源码身份与组合

共同基线是 C1/C2 whole tree 45caf5b958603099b5e0ed19745fa2d8d1c53647、codex tree 5ee4032550726466e550087f3015dbf110788a8b，13,603 条完整路径。组合使用新的隔离 Git 树导出，local baseline commit 976858abff904fe13605ffbcad548fb699ad7c99 只表示本地导出身份，不冒充远端祖先。C1/C2 已发布事实由 root 报告为 commit f30c1bcddb5184c645f02368e242c5a51bbd174f，本片没有改动其已封存目录或原证据。

| 阶段 | Whole tree | Codex tree | 完整路径 |
| --- | --- | --- | --- |
| 库门槛 / 初次编译输入 | 3b9e031a071f1612e983aa2f88ce56bcfb81a6b8 | eb5b883d1bcd13829b99167ffebad5b4477f3977 | 13,624 |
| 正常 Agentd 门槛 | 6c65ca727165c4e378e69805ed71235c5fc457a7 | 1317167bb3e622ca10b9fa02f6756bd715bf5a18 | 13,630 |
| 最终 fix/fmt 后 | 2d6a8a440bc65764d6386013a894352fbaff4ca1 | 57dd37d2332a8b84b07bc8e54da2ff95d7887ecc | 13,630 |

最终相对 C1/C2 有 41 个源码/测试路径变化，其中 27 个新文件。完整路径、Git mode/blob、字节数和 SHA-256 都在 [最终全源清单](final-source/FULL_SOURCE_MANIFEST.json)。最终唯一代码补丁为 [combined-source.patch](final-source/combined-source.patch)，294,154 B，SHA-256 b37f30a2aa74b456b9e72efe1f6ad7eed6df0422daa5cf7006931b401668cbf0；最终全源清单 SHA-256 d8af1ffa67749e6ab24ba70386674119da2b2b1763e9c7cf82dc20f5ec02acea。

C3 数值 overlay、root slot wrapper v2、C4 18 路径 overlay、C5 12 路径 production overlay 和七路径 tests-v2 均保留原字。共享 lib/readout hooks 按 hunk 组合，没有用旧整文件覆盖其他增量。应用记录、修改前后和各原 patch 见 inputs、c3-slot-v1、c5-production-combination-v1、c5-tests-combination-v2 目录。全源导出不包含 Cargo target，也未改 Cargo/lock、旧 V1 首跳条件或密码学实现。

## 2. C3：固定 g1 目标与实际 g2 分开

[纯数值 adapter](final-source/changed-source/codex-rs/hepta-neuron/src/fixed_anchor_readout.rs) 调用原 fit_cell_head_ridge_v1，继续使用原 g1 prior、contract、累计充分统计和 λ。它仅把新的 action 权重与 bias 放入真实 g2 的副本；value、uncertainty 的全部权重/bias 与 abstain threshold 逐项保持 g2。随后按真实最终参数和 generation 3 构造规范 payload/head digest。

training_fit().head 是原锚空间中的求解诊断，不能作为 g3 payload。head() 才是上述继承和重建后的候选。NoActionChange 只比较 g2 与候选的 action 参数，不能依据 generation 引起的 digest 变化判断，也不能误比较 g1。

[实际 slot wrapper](final-source/changed-source/codex-rs/hepta-agentd/src/shared_ridge_readout_fit.rs) 从真正持有的 owner-loaded parent 取值，要求精确 slot Version、无 pending、同一实际 Memory composition、原 g2 frontier 和显式 descendant target。它在求解前后重新读取旧、新两套来源闭包，并核对实际 snapshot digest/bytes、λ、父模型和当前 writer checkpoint。任何取出 parent 后的错误或异步取消都会关闭消费者，不交出候选；拟合本身不发布、不采用、不修改 readout 历史。

六个数值测试包含独立精确解、保留辅助行、相对 g2 的 NoActionChange、相同参数但不同统计快照、错误代数/身份/维度，以及 moving prior 不能重新命名为原始 anchor。它们已包含在 429 项库门槛中。这仍是固定特征、有界 ridge 的原浮点求解路径；精确整数累计矩不等于跨平台共识求解，也不是通用 BP 替代结论。

### 无参数变化后的真实续累积

新增公开的按值 RidgeReadoutFittedCandidateV1::into_fixed_anchor_state() 只移出原来的 opaque FixedAnchorRidgeStateV1，不从可伪造的 snapshot 构造能力，不自动续发新 scope 授权。关闭的 Prepared 不能回收出可用状态；后续 extend/prepare/fit 仍读取真实 owners。

实际测试走过：

1. 原两行目标，加第三条唯一 Decision；
2. 第三行的未量化残差为零，参数不变，但成员与矩快照被保留；
3. 真实 C4 builder 返回 NoParameterChange(fitted)；
4. 从原 fitted 按值回收状态，添加第四条唯一 Decision；
5. 通过真实 owner extend，重新授予/prepare，再拟合出 action 变化。

同一测试核 slot history/registry 未被拟合过程推进。另一个用例回收后真实撤回原 Memory 来源，空 incoming batch 的 extend 仍重读原闭包并拒绝，不能利用“NoChange”状态越过撤回。测试原字和执行名称见 [C3 owner 测试](final-source/changed-source/codex-rs/hepta-agentd/tests/support/shared_ridge_readout_fit.rs)。

## 3. C4：发布与原文件冷加载

V3 pin/provenance 同时固定原 g1 objective、实际 g2 predecessor、规范 g3 payload、累计统计身份、λ 和全部旧新来源。无 action 变化返回原 fitted，不制造无效 generation/artifact。发布使用真正的 LearningArtifactOwnerService，历史 ACK 与当前可用性分开。

fit capture 必须是同一模型绑定、同 epoch 下真实日志的已验证前缀。普通推理可以在 capture 与后续 publish/adopt 之间追加尾部；发布取得新的完整当前 CAS，并要求无 pending。显式 epoch advance、冷重开 ABA、另一文件对的 capture 或来源失效继续拒绝。

冷入口读取 caller 打开的六个原文件：g2 restore/snapshot/payload 与 g3 restore/snapshot/payload。V3 envelope 保留原请求和签名字节、原 9B canonical 累计状态及全部新 scope 已签 relations。当前真实 owners 重新编译旧状态并要求规范字节完全一致，再重新检查显式后代授权和原 g3 publication。冷路径没有 fit、sign、publish 或 adopt。

Envelope 总长 32 MiB、batch/成员/relation 界、64 项来源联合等已有明确边界保持。staged write/sync、调用方 rename/directory sync 与 publication 是分别完成的步骤，没有跨存储原子事务或敌对 OS 全历史防回退声明。主要代码及原合同见 [C4 原始说明](inputs/c4-v1/README.md)。

## 4. C5：真正服务 g3 的注册 owner

RegisteredRidgeReadoutOwnerV1 持有实际 Memory Arc、同一进程的 LedgerWriter 借用、固定 journal/witness 文件对、既有 selector verifier 与 artifact owner 绑定。字段私有，没有从 installed 布尔、Selection、历史 ACK 或公开 identity 直接构造活跃 owner 的入口。

注册的 namespace 绑定真实文件对和存储/信任坐标。跨进程恢复使用独立可信的 expected registration identity 与原持久文件，重新创建当前 owner；它不要求恢复 A 进程的指针。文件对身份不授权跨 inode 复制/迁移，也不证明任意新文件对之间的全局 slot 唯一性。

原 g2 header 保持不变；新增 Registered/AdoptG3 事件确定当前模型。AdoptG3 要求当前真实 g3 loaded candidate、原父关系、当前 selector 验证、同 epoch 的有效 capture、新鲜模型 CAS 和无 pending。持久 journal/witness 提交后 epoch 增长，才持有并执行新的真实 g3。原 g2 退休；错误、取消或冷重开不能悄悄恢复旧 g2。

Selection 沿用原 verifier，authority 仍为 DENY_ALL；采用由实际 runtime owner 的组合规则和持久提交授权，不扩大工具/执行权限。当前代码没有生产 signer/selection issuer；测试 signer 属于明确的测试输入。

execute_v1 先 durable Begin，随后通过实际 loaded head 执行 forward，来源后验通过后才 durable Complete。readback 重新检查当前 owners，返回原结果而不再次 forward。已提交采用后取消仍保留 adoption receipt；未完成推理保留 pending，冷恢复写 Aborted 并推进 epoch。旧 g2 输出不能冒充当前 g3 输出。完整实现合同见 [C5 原始协议](inputs/c5-production-v1/PROTOCOL_AND_REVIEW_C5_V1_ZH.md)。

## 5. 实际门槛与原失败

| 事件 | 权威 job | 结果 | 事实范围 |
| --- | --- | --- | --- |
| neuron/intelligence 正常库门槛 | 1a29c5ce1ac-d253-82c1 | exit 0；429 PASS，0 skipped | 含六个新 C3 数值用例 |
| --no-run 编译准备尝试 | 1a29c5ffbb5-d253-8318 | exit 2 | repo 自动 --no-fail-fast 与 --no-run 不兼容；没有进入 Rust 编译或执行测试 |
| 实际 Cargo build 编译准备 | 1a29c62603f-d253-835a | exit 101 | 两处测试编译错误；没有测试执行 |
| Agentd 正常门槛 | 1a29c6a70d7-d253-8441 | exit 0；79 PASS，4 skipped | 17 新 active 与 62 原回归；无 retry |
| 三个受影响 crate 的 scoped just fix | 1a29c6d9477-d253-84a1 | exit 0 | 不是功能门槛 |
| just fmt | 1a29c726258-d253-8530 | exit 0 | 41 选定，24 文件实际格式变化 |

正常 Agentd 命令为：

    just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2

正常库命令为：

    just test -p codex-hepta-neuron -p codex-hepta-intelligence --lib --locked --offline --test-threads 2

两处编译问题及原日志完整保留：Agentd 没有 pretty_assertions dev dependency，改用原有内建断言；CognitiveStore::close 消耗 self，测试 A 在唯一 Arc 的 try_unwrap 成功后才关闭实际 store，去掉 moved value 的再次 drop。没有新增依赖、改锁或克隆 owner 绕过关闭。C5 尚未运行的同型测试写法同步修正。见 [compile-repair-v1](compile-repair-v1/APPLIED.json)。

之后 scoped fix 保留的改动仅为两个新测试文件中三个无用导入的删除。旧 compaction 文件两处方法引用建议不属于本片，已还原原字；原 raw diff 仍在包内。fmt 使用 Rust 1.96 中 rustfmt 1.9.0-stable，精确 binary、参数、配置上下文与每文件前后 SHA 在 [fmt RESULT](postprocess/fmt-v1/RESULT.json)。按仓库 AGENTS，fix/fmt 后未再跑功能测试；最终资格由先前冻结测试源、明确机械变换及最终全源身份共同描述。Clippy 仍输出非阻断 warnings，exit 0 不表示零告警。

## 6. 证据与并发边界

C4 与 C5 各执行三种正常 A/B 场景：live、old_revoked、new_revoked；每种有独立 A、B 两次进程调用。用例中对不同 PID、原签名/字节、当前 owner、历史提交及无 B 侧 fit/sign/publish/adopt 路径的断言已经通过。C5 还执行了真实 worker 在 journal append 后的 Future 取消测试。

这些是正常 A 完成后 B 冷恢复、以及异步取消资格，不是机器断电或每个 fsync 时点的崩溃注入。C2 原有的完整未 ACK 帧和 partial-tail 测试继续按原覆盖范围记录，不改称新 C5 断电资格。

正常 Nextest 配置没有保留成功 stdout；本轮保存的成功输出 stream 数为零。测试临时 owners 在父用例结束后清理。因此本包保留源码、429/79 逐项 JUnit、完整 command logs、真实权威退出和固定来源，不声称含有测试结束后仍持久留存的那 12 次新子进程 PID 记录或原数据库。本轮没有为追加 stdout 再运行门槛。

C3 fit 持有 &mut slot 跨 await，C5 wrapper 也保留该约束。已实测的是 **capture 与采用之间的推理尾增长/交错**，没有实测同一 owner 的 fit Future 尚在运行时并发 execute。跨 Cell 并发、后台训练对前台延迟、网络/多机故障和吞吐仍需独立资格。见 [并发边界](PROTOCOL_RUNTIME_CONCURRENCY_BOUNDARY_V1.md)。

Memory 采用其内部当前墙钟；Ledger/artifact 使用调用方显式 now。前后来源读取是顺序观察，不是跨三种存储的原子时间。撤回后当前消费者关闭，已承诺历史不因此删除。

## 7. 环境、成本与未闭合范围

实际验收主机为 Apple M5 / 32 GiB、Rust 1.96 的 macOS；使用新的独立 target、Cargo jobs=2 与 nice=15。旧 C1/C2 target 的退休 marker 原字保留，本片没有恢复它，也没有重启先前被取消的 ROG/Linux 门槛。当前实现的 Mac 验收不能替代 Linux 或 Windows 验收。

下表使用各 runner 的原始记录，CPU 为 driver 所收子进程 user/system CPU；max RSS 是该记录的 child high-water 指标，不是所有进程同时内存之和。Nextest 的 test-only 时间包含在相应 gate wall 内，不能相加。2 MiB 是 fit 的数值 backing-storage reservation，排除了既有输入、allocator 和 RSS；elapsed budget 为同步求解前后检查，不是 OS 抢占。

| 事件 | Wall s | Child user CPU s | Child system CPU s | Child max RSS bytes |
| --- | ---: | ---: | ---: | ---: |
| 正常库门槛 | 43.513321 | 44.049358 | 6.527355 | 571064320 |
| --no-run 准备失败 | 0.251596 | 0.110175 | 0.059199 | 39895040 |
| Cargo build 测试编译失败 | 386.538310 | 554.409232 | 74.488781 | 2925658112 |
| 正常 Agentd 门槛 | 56.108413 | 35.060697 | 7.195863 | 3866476544 |
| scoped just fix | 194.955409 | 257.295281 | 51.749644 | 1895350272 |
| just fmt | 0.482200 | 0.264866 | 0.233675 | 32653312 |

详细原值见 [COSTS.json](COSTS.json)。这些数字是本机编译/正确性验收成本，不是大模型训练加速基准。原浮点 ridge solver 没有被改造成全模型、任意非线性算子或一般权重编辑算法。

本片闭合的是 explicit g1-anchor + actual g2-readout → unique Decision 累积 → g3 candidate → 真实 publication/cold-load → 同 Cell native readout 采用的一跳。仍未提供完整 CellDefinition/canonical CNS 采用、g4 或任意多代合同、生产授权发行与密钥服务、跨所有 stores 原子撤回、全局 slot 迁移/唯一性、durable fit-once、分布式并发性能或 proof-of-useful-work 有用性判据。正确拟合与可恢复采用不自动证明策略收益提高、泛化、foundation model 已形成或能综合所有现有模型长处。

## 8. 复核与封存入口

[根代理完整生产静审](independent-reviews/hepta-root-c345-static-review-d01ae8c518bc-v1.md) 与 [C3 回收独立复核](independent-reviews/hepta-c3-reclaim-static-review-d01ae8c518bc-v1.md) 保留原字。它们的原始状态没有冒充后来的功能结果。完整权威状态是 [AUTHORITATIVE_JOB_STATUS_V1.json](AUTHORITATIVE_JOB_STATUS_V1.json)；各实际命令的 START/RESULT、完整 gate.log 或 command.log、JUnit、request/exit/witness 原件分别封存。

MANIFEST.json 对本包其余每个文件的字节数与 SHA-256 建立单一清单。源码全清单与证据包清单是两类身份，不能互相替代。最终 archive receipt 由打包后逐成员回读计算；root 的独立验收和发布 receipt 另行提供。
