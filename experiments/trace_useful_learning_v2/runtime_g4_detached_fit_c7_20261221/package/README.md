# C7.3：实际 g3 → g4 detached fitting 与完整组合资格

本轮把固定 g1 正则锚点、已采用的真实 g3 readout、完整累计样本矩和三层当前来源授权，接入可释放 owner 借用的后台数值拟合。**一次正常 Agentd 门槛执行 102 个 active 用例，102 PASS；4 个默认忽略的子进程 helper 保留。** 返回值是私有 fitted g4 candidate；当前 readout 仍为 g3。g4 发布、采用和冷恢复不属于本包已经实现的终点。

## 一、源身份与直接安装

| 阶段 | whole tree | codex-rs tree |
|---|---|---|
| C6 原始最终基线 | `978a4f1e6a9b3b2cfeb49ce4326472493fb66f04` | `41ad1330a70f779c4076d122af4e04ab439872fb` |
| C7.1a 最终基线 | `185e8a7bfa6df822e00f41c2338d381555f12823` | `6a33972c6bcad2250344a647c4befb8ca50063d7` |
| C7B candidate + C7.2 final 合成基线 | `936a9aebf152a54a2fcc7d14a65d25daee70c4f4` | `77c5100199c6d380b0667195f31b9f6e1c2353ea` |
| 本轮实际测试源码 | `78df3b5822e940f13915b94207893fc962990307` | `5e9c14e4d69af3fada3145310e8d8f8656501aec` |
| fix/fmt 后最终交付 | `ce11cfc0fa46c9d997969c9e2a14ae081cfb6aa1` | `586a6dcace5e36fe877adb8c8a649fb1c49b9364` |

最终全树为 **13,645 个源路径、216,411,840 字节**。这些 whole tree 是独立验证工作树身份，不冒充远端提交祖先。最终完整映射及逐文件 Git mode/type/blob、长度和 SHA256 在 [FULL_SOURCE_MANIFEST.json](final-source-v2/FULL_SOURCE_MANIFEST.json)。最终 manifest SHA256 为 `d9d095b2526cc5a7dcc1339966179ac2aae8bc6b4d08ffa83a7de3e013f5d7f9`。

主安装件 [INSTALL.patch](final-source-v2/INSTALL.patch) 从真实 C6 tree 直接生成，包含 C7.1a、C7B、C7.2、C7.3 合成后的 **21 个实际最终路径**，138,215 字节，SHA256 `be89454dcaffef5b3e90919bcf05e3bd8171628128e462691b816c554bf5b9a3`。对该准确父树执行独立 Git index 的 apply-check、apply、write-tree，三项均成功并得到最终 tree；不是将阶段补丁串接后假定正确。另附从 C7.1a、合成基线以及测试原字出发的三份直接补丁，每份同样独立重建到相同最终 tree。证据在 [FREEZE.json](final-source-v2/FREEZE.json)。

源码只在本任务独立工作树更改；未修改 publisher、C7.4 活动树、旧 C6/C7B 冻结源或已退役 target。当前依赖图包含此前维护的 gix / Cargo / Bazel / pnpm 五路径，C1 tracing-subscriber dev edge 保留；本次没有依赖改动。

## 二、真实接口与运行边界

新增生产模块位于 [shared_ridge_readout_g4_detached.rs](final-source-v2/after/codex-rs/hepta-agentd/src/shared_ridge_readout_g4_detached.rs)。其最终长度 16,000 字节，SHA256 `d90f800f03e1b908becb0c5edc0c8bacca76400f149fb944c1553653e142575c`。

| 阶段 | 实际行为 | 保留的约束 |
|---|---|---|
| prepare | 真实 registered owner 捕获 g3、固定 g1 anchor、完整 snapshot、来源证据和实际日志前缀，随后归还 owner 借用 | 准备阶段短暂独占；当前模型、epoch、native namespace、无 pending 和三层来源仍必须匹配 |
| compute | 只对不可变真实数值副本求解，进入 blocking worker 后持有原 C6 namespace permit | 与旧 g2→g3 API 共用同一个进程内配额；释放 owner 后普通 execute 可以运行 |
| complete | 当前 owner 再读实际模型和来源，核原 capture 的已验证历史前缀与当前模型 CAS，返回 opaque fitted candidate | 普通推理日志尾增长被允许；epoch、模型、native owner、来源或完整 snapshot 变化被拒绝 |
| 回收 | candidate 可消费并取回完整 fixed-anchor 数值状态 | 新增唯一成员不会因 NoActionChange 丢失；回收不保留后代采用资格，重试必须重新授权并读真实 owners |

正则项始终相对原 g1，数值 adapter 接收 actual deployed g3 并产生 generation 4 候选。g3 的非 action 参数与 abstain 阈值保留；NoActionChange 相对 actual g3 判断。g3 数值、generation 字段、快照或历史 ACK 单独均不授予运行能力。

来源检查包含继承的 g1 原始来源、g3 的后代授权和新 g4 scope。prepare 与 complete 前后均重验，完整 snapshot 的 digest、字节数、内容与原 λ 不被调用方的新时间参数替代。outer guard 覆盖 inner 检查已成功归还 g3 之后的后续 await；晚期错误或取消仍关闭消费者。

原始 Instant 在此 prepare 创建，跨准备、排队、计算、结果持有和 complete 连续计时。此前独立 C7B preparation 不计入这个计时区间，但本接口会重新检验其当前来源。该 fit budget 不声称覆盖未来 publication/adoption，也不允许后续阶段悄然重置其已用时间。

取消 compute Future 不等于停止 CPU 工作：不可抢占的 blocking closure 仍持 permit，直到实际结束。已完成的计算结果释放 CPU 配额，之后仍受 deadline/CAS/来源检查；这不是整个 prepare→complete 生命周期的单对象上限，也不是多进程限流。数值预算中的 2 MiB backing reservation 不是整个输入的 RSS 上限。

## 三、本轮唯一完整功能门槛

实际命令、环境、源码清单见 [START.json](gate-attempt1/START.json)：

```text
nice -n 19 just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 1
```

- Durable job：`1a29d360915-d253-95e2`；权威终态 succeeded / exit 0，未取消、未超时。
- 原生 macOS aarch64，Rust 1.96.0、just 1.58.0、**实际启动 nextest 0.9.146**。较早 readiness 曾观察 0.9.143，未以旧观察替代实际启动值。
- 独立新 target，jobs 1 / nice 19 / test-threads 1。启动时内存 free percentage 63%、磁盘可用 321,273,171,968 字节、未发现运行中的 Rust 编译进程。未复原用户已经退役的 C6 或 C7B target。
- 总命令 wall 950.021557875 秒，包含编译和测试；Nextest 测试段 136.233 秒。这些是本次功能门槛成本，不是算法吞吐或相对 BP 加速测量。
- 原始 [gate.log](gate-attempt1/gate.log) 为 112,052 字节，SHA256 `7b3ff838d3a24afdd95d26da0a7ee88e10853a09dd058d3acec69d7aafc2025a`。
- 原始 [NATIVE_JUNIT.xml](gate-attempt1/NATIVE_JUNIT.xml) 为 27,249 字节，SHA256 `9069ed5a9e21483ad96c6bad2ce404d0517b512f41bb7d394c74eb3885f7de08`，UUID `48b2816a-4b43-4801-820f-0d5f2fffbae9`。它在命令结束后立即复制，未由日志重造。
- XML 记录 102 个执行用例、0 failure/error、XML skipped=0；Nextest Summary 另报 4 个默认 helper skipped。两种统计口径明确分开。
- [TEST_CASES.json](gate-attempt1/TEST_CASES.json) 保存完整用例名、原生 XML 属性和日志逐项对应：102 个唯一 PASS 名称集合相等，其中 C7B 六项和 C7.3 七项在同一新运行中通过。没有把旧运行次数相加。

七项新 C7.3 测试的范围：

| 用例 | 实际验证 |
|---|---|
| entered worker + inference | worker 已真实进入且 pending 时，同一个 owner 完成实际推理；之后完整来源复验与计算完成成功，owner 仍是 g3 |
| 旧 API worker 跨实际采用 | 旧 C6 g2 worker 已进入，真实 adopt g3 后，新 g4 API 仍 Busy；旧 worker 结束后才释放同 namespace 配额 |
| 取消与真实重开 | 取消已进入的 g4 compute Future，真实同 namespace owner 重开后仍 Busy，直到原 worker 退出 |
| 八种 complete 拒绝 | 原始来源、新累计来源、继承 g3 scope、新 g4 scope、祖先到期、epoch、冷重开和确实不同的 artifact storage binding |
| 原 deadline | late prepare 检查与持有 computed result 的受控超时均不被刷新 now 绕过 |
| outer cancellation | inner 已成功归还 g3 后，在真实 Memory/SQLx worker 执行 outer current 检查时取消，消费者关闭 |
| NoActionChange 续训 | 新第四个唯一成员参数不变但状态保留；回收后加入第五个签名成员、重新授权/prepare/fit 后 action 发生变化，仍不安装 g4 |

worker 测试在真实进入的 blocking closure 上做可控暂停，再释放执行求解。它们证明生命周期交错、取消与配额，不证明 CPU 正在做数值乘加时的同时吞吐。测试使用真实 Memory/Ledger/artifact/readout owners；本轮新增 g4 用例是同进程运行或真实 owner 重开，不宣称新增 g4 双进程或多机证明。旧 helper 与原 A/B 用例保持原来范围。

## 四、fix / fmt 与原始失败保留

scoped `just fix -p codex-hepta-agentd --locked --offline` 的 job 为 `1a29d4b56d8-d253-97d6`，exit 0，wall 344.291890917 秒。它仅把无关 `compaction_checkpoint_host.rs` 的两个 PoisonError 闭包改为方法引用；原 before/after、[fix.patch](postprocess-v1/fix.patch) 和完整日志保留，并在格式化前恢复原字。**没有保留来自 fix 的语义或源码变化。**

正常 `just fmt --base f7162525989ee215fa4ba4c62c38a6691bef83f8` 的 job 为 `1a29d529997-d253-9866`，exit 0。该本地 commit 解析到真实 C7.1a tree，故覆盖此前未格式的 C7B；并非声称该 commit 是远端祖先。20 个已变 Rust 路径被纳入选择，**10 个路径实际发生 rustfmt 修改**；C7.2 三路径未变。逐文件 SHA/长度在 [FORMAT_RESULT.json](postprocess-v1/FORMAT_RESULT.json)，原 before/after 与完整差分一并保存。分类为 crate 导出项排序，以及标准 rustfmt 的缩进、换行、列表/参数布局；没有后续手工生产修改。最终 raw→final 对应 [RAW_TO_FINAL.patch](final-source-v2/RAW_TO_FINAL.patch)，102,303 字节，SHA256 `0bd64088cb6a818fd2c026270806870d24721209ca9fe6dec76d54bedee834c0`。

依仓库 AGENTS，fix/fmt 后没有重复功能测试。102 PASS 指准确的测试原字，最终源码通过保留的确定性工具转换与逐文件映射关联。

历史边界保留：C7.1a 曾有真实 foreign-owner fixture 失败及后续 targeted 修正；C7B 原 job `1a29d0a8499-d253-9241` 因用户磁盘清理取消，仅 47 PASS，缺 Summary / runner RESULT，新六项没有当时完成资格。其已退役 target 未恢复。本轮是独立新源码组合事件，其完整 102 PASS 取代的是资格缺口，不篡改历史事件。

封包器 V1 在已计算最终 source tree 后，因 C6 Git object 未在当时 alternate 可见而退出 1；没有 Rust 或测试失败。V2 只增加原 C7.1a object store 的临时只读可见性，四份直接补丁均独立重建成功。原失败回执和部分产物保存在 packaging-repair-v1，未覆盖或伪装第一次成功。

## 五、仍然开放的工程边界

本包闭合 actual g3→g4 的数值候选、compute-pending 推理交错、跨旧/新 API 配额、取消、当前性与 NoActionChange 状态保留。**没有 g4 publication/adoption、没有 g4 cold no-sign A/B、没有当前精确 g4 树的 Linux/Windows 门槛、没有多机调度或 foundation-model 形成证明。** 这些不由旧 C6 Linux 资格、数值 candidate、Selection 或历史 ACK 自动取得。

C7.4 从本轮固定原字另建隔离树，需显式吸收上述十个机械变化，完成其自身真实 owner 发布/采用/恢复门槛。它不改变本包已封存的源码或证据。
