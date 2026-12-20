# Batch 28：自动化恢复测试、Fleet 当前视图与资源账本

## 1. 结论与范围

本批完整审阅固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、固定树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的 50 个此前未计入覆盖的源码文件，共 **683,505 字节、20,069 行**。其中实现文件 16 个，测试或测试支持文件 34 个。完整可见阅读 96 段；3 段显示截断均保留零覆盖，并已有精确补读。

新增两项普通功能问题均位于 `hepta-fleet/src/lease_ledger.rs`：过期租约重新续期时没有重新核算已承诺资源；代数加一失败前会先修改账本字段。两项结论来自具体实现，尚未执行回归，也未证实任何实际云端主机触发了该行为。另一项本批结果是厘清已有测试的覆盖边界，使 Batch 27 的三个恢复修复能对准真正缺失的状态路径。

本批也完整读到了若干真实控制面实现：单 owner 的新鲜注册表读取、追加式 release 状态、可执行程序包的安装与恢复准入、撤销信息的当前收敛状态。这些能力可为训练任务与推理任务提供控制面基础，但它们没有建立原始多模态输入到数值 encoder、NDU 梯度、权重更新、checkpoint 冷加载的训练与推理闭环。

ROOT 已接受 Batch 27：固定树 **1,343**，DD25 树 **1,345**。本批候选并集分别为 **1,393 / 1,395**，仍待 ROOT 独立接收。B27 的 ROOT 接收为 `91ee7a`、1,539 项检查，回执 Git `37b904952082f153e32ce13033632e38f1dd4e06`；DD25 转移为 `c5947e`、218 项检查，回执 Git `bb32ca0ebda091f654427f5d760503ab381df378`。本批不把候选数写成正式接受数，也不把全仓审计写成已经完成。

| 目录 | 本批文件数 | 内容 |
| --- | ---: | --- |
| `hepta-automation` | 22 | 控制执行器、HCSN 协议、持久恢复、TaskFlow、分页与调度的现有测试 |
| `hepta-cognitive-read` | 4 | 当前 cut、分页、tombstone、canonical shadow 的现有测试 |
| `hepta-cognitive-store` | 2 | 内存 store、恢复 image、资源保留和 canonical shadow 的现有测试 |
| `hepta-fleet` | 21 | 16 个实现文件及 5 个独立测试文件，涵盖资源计算、账本、owner 注册与 release |
| `hepta-kg` | 1 | generation、增量投影、查询和工作预算的现有测试 |

所有原源码身份、完整分段、逐文件语义记录见 `SOURCE_IDENTITIES.json`、`READ_SEGMENTS.json`、`SOURCE_READ_NOTES.json`。原文件保持不变；本批没有项目执行、测试执行、H/HIA/远端进程、科学计算或 Git ref 写入。

## 2. F28-01：过期租约的续期没有重新执行容量准入

固定源：`codex-rs/hepta-fleet/src/lease_ledger.rs`，Git `2b70c835242e817fd51ba6eba9d3f1b812483254`。

`issue` 在第 164–198 行检查当前 host 观察、host 代数、期限及容量。其 `committed_resources` 在第 273–282 行只统计未撤销且 `expires_at_ms > now_ms` 的 grant，因此已到期的 grant 会正常释放记账容量。

`renew_or_revoke` 的 Renew 分支在第 241–264 行检查 host 仍在有效期、host 代数匹配、新到期时刻在 host 有效期内，以及原 grant 未撤销。它没有要求原 grant 在 `now_ms` 时仍有效，也没有重新检查承诺资源之和。普通生命周期中，原租约过期、资源被合法重新分配、随后旧租约要求续期，这几个允许的状态变化组合起来就可能使账本承诺超过 host 容量。

这是**可复用账本内部的容量不变量缺口**。本批并未找到一个正在运行的物理资源控制器来证明其实际云端影响。`authority_port.rs` 第 1–83 行提供的具体边界是 `issue_with_witness`，使用 verifier 的时钟并转交 `ledger.issue`；它没有实现 Renew 的实际远端执行链。7 行 `bin/hepta-fleet-leased.rs` 明确表示未配置物理容量观察者和租约 authority，并以状态 64 退出。不能据此把纯账本结论扩展成已经观察到 Colab/Kaggle 超配。

最小修复需先明确租约政策。建议 Renew 仅适用于仍活跃的 grant，过期后要求重新完成正常授权分配；若产品明确允许重新激活，则必须在任何写入前重新核对当前 host 观察、容量与其他活跃承诺。两个选择都必须保留原有 epoch、generation、semantic identity、revoked 与时钟资格，不能把旧 receipt 当作新的执行许可。

现有独立测试 `lease_ledger_tests.rs` 只有 81 行，覆盖 issue 容量、重复或不匹配身份、撤销及拒绝撤销后的 Renew。它没有成功 Renew、过期后的重新分配、再续期这一组普通状态回归。具体待执行回归要求见 `MINIMAL_FUNCTIONAL_FIX_DESIGN_ZH.md`。

## 3. F28-02：代数耗尽时报错之前已修改 grant

同一固定源的 Revoke 分支第 228–238 行先写 `revoked = true`，随后对 `lease_generation` 做 `checked_add(1)`。Renew 分支第 255–264 行先写新 `expires_at_ms`，随后执行相同的代数检查。`validate_grant` 第 309–326 行只要求代数非零，没有排除最大可表示代数。

所以代数加一返回错误时，调用者得到 `Err(ArithmeticOverflow)`，但后续 `get` 已可能观察到新的 revoked 或期限字段。该结论不依赖部署、网络或签名算法；它是有界状态转换应当具备的失败原子性问题。

最小修复是先算出并验证下一代数和所有候选字段，再一次性更新原 grant。保留已撤销的精确重放仍返回 `Unchanged`、原 stale/conflict/revoked 条件以及现有错误类型。是否专门保留终态代数额度是另一项生命周期政策，不能用 wrap、重置或放宽代数边界来替代本次修复。

本批没有执行边界用例。建议正常 typed 账本回归验证：被拒绝的转换前后完整 grant 相等；允许的转换严格增加一代；已有 revoked 的精确重放不改变状态。该问题与此前 federation schema 的终态 revision 容量问题不是同一位置，也未把其已有修复状态继承到这里。

另外，`MAX_ACTIVE_GRANTS = 16_384` 实际由 `grants.len()` 检查，过期与撤销记录不会在此实现中删除。准确含义是所保留 allocation ID 的生命周期总量上限。没有进一步产品保留策略证据，本批不把名称与实现的差异单列为第三个确认缺陷。

## 4. Batch 27 恢复回归：已有覆盖与缺口必须分别记载

### F27-01：已有第一次接管，缺少后续高编码代数

`hepta-automation/tests/durable_causal_chain.rs` 第 767–876 行有 prepared、尚未进入不确定边界的普通恢复与 retirement 用例。其中第 768–824 行覆盖 raw lease generation 1→2，并检查第二次 attempt。因此不能再说现有代码完全没有 prepared-run 恢复测试。

缺口是已经保存过高编码 TaskFlow generation 后继续冷恢复，例如 raw 2→3；以及同一个 raw owner generation 内的新 step attempt。原实现 `automation_taskflow.rs` 第 850–875 行采用 `(lease_generation - 1) * 1_000_000 + step_attempt` 编码，第 131–142 行却在过期 Running 分支比较 raw lease generation 与保存的编码值。第一次 1→2 的测试不能穷尽该表示差异。

### F27-02：调用前失败后的 absence 不等于原 Indeterminate 的 reconciliation

`hepta-automation/tests/authorized_effect.rs` 第 1029–1156 行确实有冷恢复、absence 与下一代 claim，但起点是 `BeforeProviderContact`。第 839–1027 行从 missing/Indeterminate 观察恢复为成功；第 1158–1310 行覆盖撤销与补偿终态。第 672–733 行的异步 NotFound 只覆盖 lookup。

这些用例没有连成待修复的完整路径：原始 observation 已经是 Indeterminate；注册 owner 后来提交不可变 ProvenAbsent reconciliation；旧 step 被合法收束且 run 已 durable Queued；冷开后用严格更新的合法 fence 正常 claim，同时保留原 observation 和 reconciliation 两份历史。

`effect_dispatch_ledger.rs` 第 159–191 行已用 reconciliation 优先的有效 observation，而 `taskflow.rs` 的 claim 查询只读原 observation。新回归必须经过真实普通 owner 恢复入口，不得把手工改 SQL、直接改投影或移除未知状态门当作正常恢复。

### F27-03：qualification 的两项 transition 未有对齐回归

完整 `tests/taskflow_kernel.rs` 读到了 Start、Wait、Resume、Succeed 与 owner/claim 一致性检查，没有从 Indeterminate 出发的 RequeueProvenAbsent 和 CancelProvenAbsent 两项回放。基础 writer 允许这两个 proof-bound 转换；可选结构 replay 的状态集合尚未对齐。

此处只涉及 opt-in qualification 的读取语言，与默认执行许可分开。后续最小补丁需只对齐这两个状态集合与对应诊断，保留所有历史、payload、证据与 UNKNOWN 约束。详见 `REGRESSION_COVERAGE_ADDITIONAL_ZH.md`。

## 5. 真实 owner 当前视图与 artifact 范围

`registry.rs` 第 245–379 行提供单 owner 的当前读取并验证其生命周期历史。`registry_isolation_tests.rs` 表达了本地 owner 不应依赖无关坏 peer 的读取契约；全局 `load` 仍用于集合和 workspace 校验。`open_existing` 第 49–194 行会迁移旧 Matrix private roots，不能当成纯只读打开。需要只读 manifest 时，`manifest_readonly.rs` 第 1–74 行有单 owner、有界读取接口。

`release.rs` 的安装实际复制 agentd 和可选 matrixd 可执行程序，记录精确大小和摘要、有限参数，并建立 closed-world 目录。resolve 需要当前 per-agent allowance、无撤销、catalog 程序内容一致；`resolve_release_binding` 观察 admission frontier 后再准入一次。第 521–610 行的 release-state CAS/重放保存 current/previous ID，**本身只是元数据持久化**。`release_copy_tests.rs` 第 109–129 行明确验证了“ID 能保存并恢复，而对应未封存程序仍不能被 resolve”的区别。这不是遗漏一个已承诺的自动 admission，更不是数值权重恢复。

`revocation_control.rs` 第 1–158 行明确没有网络 transport：它把当前 update 与已配置 node set 转成有界状态机。新 head 清空旧 ack；超过 deadline 的未 ack 节点是 Quarantined；feed 过期后是 FeedStale 且不再 converged。已存的历史收敛结果不能替代当前 readiness。该模块的 inline 测试用手工时钟和已配置节点；本批没有启动网络、测试或密码学研究。

## 6. 与 encoder → forward → NDU → weights → checkpoint 的关系

| 本批看到的对象 | 实际语义 | 不足以证明的后续步骤 |
| --- | --- | --- |
| HCSN Job receipt、候选/交接摘要 | 固定命令身份与终态观察的协议条件；现有测试填入 process 与输出摘要 | HCSN 实际执行、候选张量加载、模型训练 |
| Cognitive generation vector / canonical shadow | supplied encoder/model/NDU 标识与 provenance；shadow 保持 DENY_ALL | 运行原始媒体 encoder、持有 numerical weights 或计算 NDU 梯度 |
| Cognitive store reopen image | 内存 store 导出/重建及 frontier/history 校验 | 物理数据库冷启动与模型 checkpoint 冷加载 |
| Fleet allocation | 对调用者提供的 host 容量做整数加权公平分配，含四类资源轴 | 动态质量效用优化、Merton/HJB 求解、已下发物理计算 |
| Fleet lease ledger | 内存保存 cpu/memory/accelerator 三轴承诺及代数/期限 | 容量观察者、持久授权恢复、跨主机执行闭环 |
| Release catalog | agentd/matrixd 可执行包和当前准入 | 数值模型 checkpoint 解析、encoder/decoder 权重部署 |
| KG generation/query tests | 输入节点/关系/support 的投影与 bounded query 语义 | 学习出的表示、NDU 目标训练或实际科学质量测量 |

`allocation.rs` 的离散加权 max-min 是资源公平算法，`DENY_ALL` 也表明其输出不直接授予执行权限。其资源轴与 lease ledger 采用的三轴表示不同；本批未看到从该四轴结果到三轴 grant、物理观察和最终执行的整条 adapter。不能仅凭都叫 allocation 就认定项目已实现多输出生成过程的最优组合管理。

本批没有否认先前已审的真实研究训练源码或 ROOT 已执行的研究实验；这些证据应继续保留其原身份与范围。本批新发现只说明新增这 50 个文件没有补齐数值模型的产品消费链。`TRAINING_CONSUMER_CHAIN_ZH.md` 给出每一层的具体输入、实际输出与仍待核实的消费者。

## 7. 阅读与元数据验收

三段零信用记录为 b28r003、b28r080、b28r081；补读分别为 b28r004–005、b28r082、b28r083。所有原路径只增加一次覆盖，原始截断记录没有删除。50 个原件保留正常 Git 全文读取证据并逐字写入本地隔离目录。

最终 metadata-only 脚本执行 `6e3eac` 正常 exit 0，完成 **3,507** 项字节、段范围、路径集合与固定树检查。它读取项目源仅作为 UTF-8 数据，没有 import、AST、编译或测试。该检查也没有替代 ROOT 的独立接收。中间一次 metadata 字段类型错误，以及一次 functions runtime 重建均保留说明；已落盘的完整阅读笔记与所有原件经过重新校验，未发生源码或既有冻结交付改写。

全仓固定元数据仍为 12,636 个 blob。扣除本批候选并集后仍有 11,243 个未计入完整语义审阅的路径，其中实现候选 3,463、测试/测试支持 1,581；Hepta 子目录仍有实现候选 202、测试/测试支持 152。目录分类不是质量结论，也不能把所有其余数据、文档或 vendor 文件当作已经审过。

本批另冻结 50 路径、924,994 字节的 successor 元数据队列，覆盖 Matrix protocol/SDK/store 及 matrixd runtime 消费者，**尚未读其语义**。依 ROOT 最新安排，下一项工作先在新隔离目录准备 F27-01/02/03 的普通功能最小补丁与冷恢复回归，再继续后续全文件队列。
