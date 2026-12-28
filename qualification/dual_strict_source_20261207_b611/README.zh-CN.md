# 高维 dual 接入原始 strict ModelUpdate / Memory owner：资格结果

## 已完成的范围

新增独立的高维训练合同，使现有 dual action-only ridge 核心能够经过真实 SharedEncoder 批次、完整行级来源核验、原 Current / Memory owner、原 ModelUpdate registry、原耐久 frame store 和 FileAnchorWitness 运行。最终资格源码的 `codex-rs` tree 是 `f2af92ca7a6f22dcba1d6c22b2dd91280dc8aa35`；格式整理后的交付 tree 和审阅切片另见封存记录。

这次完成的是 **一个实际 Current owner、两个原始 Memory policy/grant、两个声明的 supervision contexts** 的有界接缝。两个 policy 共同约束完整分片，不能解释为两个独立用户。实际集成测试使用作者构造的 65 / 1024 维特征、6 个动作、2 条训练行和 2 条保留行。它们确实经过原 SharedEncoderOwner 的 identity 特征批次；本入口没有生成 Qwen 隐层，不证明跨模型特征对齐、教师质量、泛化或持续学习。

输出和历史记录始终为 `DENY_ALL`。本次没有接通高维 gen4 publication / 谱系继承、ParentUse、Evaluation、ModelUse、FinalUse、adoption、useful-work credit 或结算。

## 为什么需要新的合同

原 CellHead 推理维度上限并不是原训练栈的上限。实际集成发现旧 action binding 固定 5..256 维、非负特征，旧 primal 学习器限制 64 维，旧稀疏 scalar 合同也不能表示最大 `16 × (4096 + 1) = 65552` 个 action 参数。直接放宽一个常量会遗漏 encoder、完整行内容、request、日志、ModelUpdate purpose 和 Memory transport 的其他约束。

因此，旧域保持原样，新建如下显式类型和域：

| 接缝 | 新合同与实际约束 |
|---|---|
| 特征绑定 | `CellHeadDualFeatureSpecV1` / `CellHeadDualFeatureBindingV1`；signed Q24，1..4096 维，完整 canonical 输入值 digest 与实际 batch input digest 相等，原 head / encoder / generation / ordered actions 绑定 |
| 数值材料 | 完整训练行、保留行、source contexts、调用顺序、parent、dense action mask、prior、预算、plan 都进入新 request identity；训练及保留行各 1..256，context 1..16 |
| Identity 限定 | 本版在所有训练 / 保留行之间要求 input digest 唯一；相同输入的重复采样不在本合同内 |
| 原数值 API | 复用已发布的 bounded dual action-only ridge；没有修改 solver、旧 primal 或其他 readout 通道 |
| 训练日志 | 新 `HPTCDS01` 域；`Empty → AdmittedUnknown → OutcomeRecorded`，使用原 locked / fsynced / witnessed frame store |
| ModelUpdate | 新 operation `cell.head.fit.budgeted-strict-dual-source.action-only.v1`、destination `hepta.neuron.cell-head-dual-source-training`；实际原 registry 签发、验证和撤销 |
| Memory | 完整 row payload 与所有实际授权分片逐内容一致；原 SQLite writer 排他、原 Current gate、原 lease clock / frontier 全部保持 |
| Deadline | 从 `HostCurrentCutMemoryV1::with_dual_replay` 公开入口开始同一截止时间，覆盖 Current acquisition、准备、callback；本轮初始预算 10 秒，原 Memory 30 秒上限不变 |

材料 1 MiB、Memory 每条 64 KiB、最多 16 grants 和原总内容预算是独立约束。数值维度可达到 4096 并不表示任意 4096 × 256 数据都可通过原 transport。内部 payload 预算是明确列举的数值缓冲区 / artifact / scratch 上界，不是进程 RSS，也没有把 host 预处理成本当成零。

## 数值计算和权限失效如何同时记账

原始 owner 首先批准完整 admission；真实 ModelUpdate entry 内再次检查所有源和模型，随后实际调用一次数值 fit。fit 后、写 outcome 前、原 frame / witness 持久化后、完成 callback 后，分别重新检查原权利。即使某个源失效，其他源和实际模型检查仍被执行。

`OutcomeRecorded` 只表示已经发生的事实。第二帧不会伪装包含“第二帧写完之后”的观察；该观察存在独立运行结果中。只有原始检查通过时才调用借用的 `CellHeadDualCompletedEntryV1` callback。callback 值仍受之后的原检查及 ModelUpdate wrapper exit 约束。

如果实际 fit 已经发生但任一后验失败，保留真实 attempt、数值结果、fit / solver / freeze 成本以及已经执行的 callback 值，同时拒绝 qualified completion。持久化失败或 ACK 不确定时也保留进程内已经发生的成本；`AdmittedUnknown` 不能重 fit。冷恢复只读取原记录，再取得当下原授权才能使用；旧历史成功不变成新授权。

这个 deadline 是合作式检查，不能中断正在执行的同步数值调用；资格通过不等于一个可抢占的硬实时保证。

## 实际验证

最终 `d34-test-attempt03` 使用原 `just test`、`--locked --offline`、2 个测试线程、0 次重试。

| 资格 | 实际结果 | 测试时间 | 含准备 / 增量构建的 driver 时间 |
|---|---:|---:|---:|
| Neuron 完整单元回归 | 453 / 453，通过，0 skip | 20.082 s | 21.757664542 s |
| 真实 owner 集成 | 8 / 8，通过，0 skip | 21.184 s | 36.711568708 s |

Nextest IDs 分别为 `89a9798d-3ff8-435b-9e1c-fdf62c8a8810` 和 `aaae113b-3421-4099-b80b-f92b4631c20f`。前者同时覆盖新的 D1–D3 单元控制和既有 Neuron 回归。真实 owner 的 8 个测试展开为 15 个隔离实例，发生 7 次实际 fit，provider 调用为 0。

| 真实控制 | 结果 |
|---|---|
| 65 / 1024 维正例 | 真实 ModelUpdate、Memory / Current 和原 witnessed journal 完整通过；1024 × 6 mask 为 6150 个参数，实际改变数超过旧 1024 scalar 上限 |
| 冷读与重复 admission | 原记录相同、journal / witness 字节不变，重复返回 `AttemptAlreadyAdmitted`，没有重 fit |
| 两个 policy 各自独立撤销 | 均在 admission 前拒绝，journal 保持 Empty，没有 fit |
| 旧 ModelUpdate purpose、原 lease 撤销、错 revision | 均拒绝，没有 fit |
| 可 canonical 解码但重标记的 Memory 行、缺 policy、重复 policy | 完整实际行 / grant 核验拒绝；不能凭 summary digest 绕过 |
| 实际 fit 后、outcome 写入前撤销原模型 lease | 真实 fit / 成本和 durable facts 保留，完成 callback 未执行，`ModelUpdateDenied` |
| 原 durable outcome ACK 时撤销模型 / Current | 两者都保留实际 fit 与 outcome，完成 callback 未执行，分别拒绝模型或源资格 |
| 完成 callback 内撤销原模型 lease | 已执行的 callback 值保留，最终资格拒绝 |
| policy A 过期、policy B 仍有效 | 原 A 拒绝，原 B 仍独立现行；最终资格和外层后验拒绝，已执行事实保留 |

每次实际 journal 的两次 witness CAS，都由独立 SQLite 观测连接尝试 `BEGIN IMMEDIATE`，证实原 writer 仍排他；该观测成本包含在集成测试时间内。

D2 另有原 FileAnchorWitness 下的 uncertain ACK、rollback、Unknown 不重 fit、旧域拒绝、失败数值成本、wrapper 调用 callback 后返回错误等控制。D2 的注入源是文件夹具，不冒充原生产 registry；上述 D3 / D4 集成才是实际 owner 资格。

## 成本读数的范围

下面是最终正确性运行中的单次嵌套计时，测试并发为 2，未做独占性能采样；不能据此比较 BP 或宣称通用速度提升。

| 正例 | 公开训练调用 | 实际 fit | 其中 solver | 其中 freeze |
|---|---:|---:|---:|---:|
| 65 × 6，2 条训练行 | 1.558018708 s | 0.312625 ms | 0.008917 ms | 0.259375 ms |
| 1024 × 6，2 条训练行 | 1.127135000 s | 9.649750 ms | 0.061708 ms | 9.289791 ms |

公开调用时间包括原授权、完整行校验、原日志 / fsync / witness、writer 排他探针和 callback；不含更早的特征作者生成、owner 初始化、授予 policy 和 preview。fit 内部子阶段不可与 fit 再相加。

policy 过期负控的公开调用为 8.003289209 s，其中 **6.446017875 s 是夹具为制造过期而显式等待**。该等待单列，不能算成实际授权系统开销。剩余时间也不是纯 solver 或纯磁盘时间。

## 失败历史和源一致性

所有失败原样保留：D1 首次构建的 iterator 类型错误；D1 第二次实际测试揭示旧 binding 维度 / 非负限定；D2 首次构建的测试宏歧义；D34 首次原生产模块已编译但 agentd 测试缺 `pretty_assertions` 依赖；中间 D34 attempt02 临时去掉 import 的 7 / 7 结果；最终恢复规范 import、增加已有 workspace 1.4.1 依赖边后的完整 attempt03。

依赖变更没有增加包或版本。仓库根 `just bazel-lock-update` 实际 exit 0、5.998759542 s，`MODULE.bazel.lock` 前后 SHA256 都是 `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`。

按仓库 AGENTS 在功能测试后执行 scoped `just fix` 和 `just fmt`，分别实际通过，耗时 140.464674750 s 与 1.581707750 s，没有整理后的测试重跑。52 个路径逐字节检查：7 个非 Rust 输入完全不变；45 个 Rust 文件由已测源码重放仓库格式化规则，再应用精确列举的 6 项 Clippy 自动修改，与交付源码完全相等。唯一生产代码额外差异是删除两个 unused import；其余差异是测试 unused import、两处末次使用的 clone 移除和一个保持短路顺序的 if 合并。两个无关既有文件的自动修改完整留档后恢复。

大变更按相互耦合的审阅切片组织，只有完整组合获得上述资格，不能声称每个中间切片都单独可用。所有新增生产 Rust 模块均小于 500 行。

首次提交准备被 `git diff --check` 拒绝，原因是原实施合同末尾多了一个空行；该失败及原文件保留。随后只删除这份 Markdown 的末尾空行，Rust 和依赖输入完全不变，并记录单独的提交前差异。

原 `TYPED_SEAM` 是探索性设计快照；其中较早的完成状态提议已被 `D2_POSTCHECK_CONTRACT` 和最终 `OutcomeRecorded` 实现取代，不能用旧提议解释当前权限。

## 仍然开放的下一层

接下来要把新 typed profile 接入高维后代的原 publication / artifact owner 与所有祖先的重新授权，不能把旧 gen4 的低维 source-statistics 或旧 ParentUse receipt 改名复用。真实 Qwen / 其他模型的 feature-generation source、完整 encoder 绑定与数据质量仍需要自己的原始 authority 和实验证据。这里没有从行级可训练性推导 foundation model、有效工作奖励或多模型长处自动合并。
