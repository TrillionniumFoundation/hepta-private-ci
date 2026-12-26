# 输入预约 Stage B：原签名 writer 与当次新 ACK

本阶段完成了原 Learning Ledger 生产 writer 的签名输入预约接口，在有界原生环境**实际执行的 146 项测试全部通过**，包含新增的 8 个行为回归；包内另有 1 项既有 ignored 增长曲线未执行。最终 `just fix` 与 `just fmt` 均成功，7 个修改的 Rust 文件与通过测试的输入逐字一致；最终检查之后没有重跑测试。

资格范围是：原当前 Generator 签名、完整输入预约内容、原 Ledger 文件、原 witness、当次新 append 的 ACK，以及只能查询事实的精确历史重放。它尚不证明实际 agent / worker 已消费预约，不证明真实 RunStart 或 capture 的持有者事实，也不提供训练来源授权、Decision V3 completion 或 PoUW 奖励资格。

## 精确输入与发布映射

| 身份 | 值 |
|---|---|
| 实际 Stage A 合格源树 | `9577917474c3d44a5591179a6d7c59c1d636f11f` |
| B 原生 formatter 基线 commit | `7f89a26a1fb7cb0e943b8121248efa1ade770c9c` |
| B 通过并最终封存的完整输入树 | `bb551b4f8de8564be7fbe8a465c59d816df00cce`，11,793 个 Git 路径 |
| 本次发布父候选 | `ee439e57bb9aa376ad3e324e099953be1571c5a5` |
| 发布父树 | `464ab93867d39eda4ca40537e54f52b305763407` |
| 发布父分支 | `fix/learning-causal-reservation-audit-20261204-5362` |
| 本次隔离分支 | `fix/learning-reservation-writer-audit-20261204-5362` |

发布父候选在本报告封存时尚未获得远端发布确认；发布器必须先逐字确认父分支实际指向该 commit。这里的合格声明来自已经执行的原生任务，不能用本地分支存在或 GitHub 分支存在代替 CI 成功。

从实际原生输入到发布父候选加 B 七源的完整树，所有 Rust 及其他非报告文件相同。差异只有继承父版本的 38 个后置报告 / 证据文件，以及 Stage A README 在发布时删除一个额外 EOF 换行。原生 B 使用的冻结 README 保持在原输入树中；本阶段没有更改任何已测 Rust 字节。其后添加的本目录报告与证据均属于测试后附件。完整逐路径映射见 `SOURCE_PUBLICATION_MAPPING.json`。

## 新接口实际保证什么

`ProductionInputReservationV1` 的独立签名域覆盖 reservation ID、episode、完整 `InputReservationContextV1`，以及预期 root trust distribution digest / generation。实际 writer 比对原 backend binding、Learning objective 与当前 root 分发，再由原 verifier 核验 Generator 角色和签名。Generator、controller、key、scope、epoch 及 authentication digest 从真实验证结果和原 evidence 得出，调用方不能通过填写一个 raw authenticated record 跳过验证。

`FreshAcknowledgedInputReservationV1` 的字段私有，没有公开 constructor、Clone、Copy 或序列化入口。只有原 `LedgerWriter::commit` 返回 `Appended`，且同一次原 witness 已确认完整后置状态，才构造 Fresh。原同一请求的幂等重放、丢 ACK 后的精确修复均返回 Historical。这一区分为后续实际 worker 提供必要的输入事实，但此对象本身没有运行 worker 的接口。

原 `LedgerWriter::commit` 的函数体没有改变。没有另建一个绕过 witness 的 raw append 通道。preflight 复用现有 topology-aware witness 校验，因此接受原本合法的空 segmented segment 0 / pristine witness None；真实 lag 仍按原规则拒绝新请求。补回原 ACK 不会重新产生 Fresh。

新历史查询复用原历史模块的私有读取、witness 与 replay 检查，绑定原 request、完整 evidence 摘要、原身份与 trust 元数据。当前 signer 过期或撤销不抹除原事实；查询也不重新授予当前权限，不写文件、不推进 witness。使用新的签名或新头部，不能把另一份 evidence 冒称为原来未知响应的那一次尝试。

context 的 RunStart / capture 摘要仍是 Generator 认证的声明，不是对相应真实 owner 的替代验证。`context.authority_epoch` 与 Learning Generator epoch 属于不同权限域；本阶段没有要求两者相等，回归刻意使用 19 与 7。

## 已执行的鉴别性测试

新增测试使用既有私有 Fixture、实际 Ed25519 root / Generator 签名、原 durable ledger、文件 witness、冷重开与 readonly witness 故障。没有新增生产 test-only API。以下 8 项均在原 JUnit 中逐名确认，未用筛选到零项的 exit 0 充当通过。

| 测试后缀 | 实际区分的错误行为 |
|---|---|
| `signed_reservation_is_fresh_only_on_original_acknowledged_append` | 新 append 才 Fresh；精确重放只 Historical；冷查询和重放不改原文件。 |
| `reservation_witness_failure_and_exact_recovery_never_mint_fresh_ack` | 真实 readonly witness 写失败后保留 poison / 未确认事实；lag 拒绝另一请求；精确补 ACK 仍 Historical；过期 evidence 不能借恢复重新消费。此文件故障场景限定 Unix。 |
| `every_reservation_request_field_is_bound_before_any_write` | 逐一改变 27 个 request / context 字段，旧签名不能继续使用，原链与 witness 字节不变。 |
| `reservation_requires_current_generator_signature_and_original_evidence` | Observer、损坏签名及过期证据被拒绝；新的有效签名仍不能替换原历史 evidence。 |
| `root_distribution_rotation_and_revocation_preserve_only_original_history` | 即使 signer 集合不变、verifier digest 相同，新的真实 root generation 仍拒绝旧 request；实际撤销后历史只读可见。 |
| `reservation_withdrawal_and_new_identity_cannot_release_the_episode` | 撤销事实、更换 reservation ID 或 generation 均不能释放原 episode；旧 V2 也不能竞争。 |
| `original_authenticated_decision_rejects_signed_reservation` | 原同 episode 已有真实 signed V2 Decision 时，新签名预约被原 core 拒绝。 |
| `fresh_reservation_accepts_original_empty_segmented_witness_topology` | 真实空 segmented store 的首次新 append 获得原 segment 0 ACK，避免错误拒绝既有合法拓扑。 |

## 原生运行记录与资源

唯一 Cargo / nextest owner 使用既有明确交接的依赖缓存。每个运行阶段均受 **1 CPU、4 GiB 内存、0 swap、128 tasks、600 秒**上限约束；没有 GPU 或长模型作业。`CARGO_BUILD_JOBS=1`，测试显式 `--retries 0`，没有借默认重试隐藏重新执行。

| 阶段 | 原任务 ID / 原命令 | 结果 |
|---|---|---|
| 初始 fix 与 ready fmt | `1a2440dafc3-e37d-ce1f`；`just fix -p codex-hepta-learning-ledger --locked --offline`，随后 `just fmt --base HEAD` | 原任务 succeeded / exit 0；命令分别 24.121 秒、1.114 秒；7 源无变化。 |
| 原包默认测试选择 | `1a2440fe7c0-e37d-ce50`；`just test -p codex-hepta-learning-ledger --locked --offline --test-threads 1 --retries 0` | 原任务 succeeded / exit 0；命令 372.176 秒；146 项实际执行全部通过、无 failure / error；1 项既有 ignored 测试未执行；7 源无变化。 |
| 最终 fix 与 fmt | `1a244173705-e37d-cefa`；同一 scoped fix、同一 fmt | 原任务 succeeded / exit 0；命令分别 8.790 秒、0.912 秒；完整输入树与通过时相同，后续没有测试。 |

原始 nextest stderr 明确报告 `Starting 146 tests ... (1 test skipped)` 与 `146 tests run: 146 passed ... 1 skipped`。未执行的是既有 `production_growth_tests.rs` 中的 `signed_product_history_curve_append_lookup_reopen_and_exact_retry`；它的原 `#[ignore]` 要求在目标主机显式使用 `--ignored` 执行签名写入增长曲线。本次没有运行该独立曲线。JUnit 只包含 146 条实际执行记录，没有 skipped 节点；该字段不能推出整个包没有 ignored 项。发布前发现并纠正了早期汇总的“0 skip”措辞，原命令、源码、回执、stderr、JUnit 与测试选择均未改变。

这些时间是原 wrapper 记录的命令 wall time，包含相关构建 / 包测试开销；它们不是训练吞吐基准，也不是 model-edit 相对 BP 的速度优势。默认执行的 suite 包含其他真实历史增长场景；新增 8 项并非独占这些总时间，资格不包含上述未执行手动曲线的性能结论。

Clippy 对 Fresh / Historical enum 的大小差异给出建议，命令仍成功。未为消除该建议改动已审接口；本阶段也没有把这些资源上限描述为所有线上消费路径的 RSS 证明。

最终关键证据：

- `final.json` SHA-256：`9010f33f0c85c1a30c4bfac315948aedd2b43cf31b386905d4469b1e48ecd947`。
- `ledger.gate.json` SHA-256：`2f1de387aa2d2ce6d7ca11501ef07aae34ffa4753799e04094344fdccff5b4bd`。
- 原 JUnit SHA-256：`0d8ba55f91e42af9cc768a5630fd0f17bb2b17f7370d0910e22c2e964ff925ba`。
- 最终七源 SHA、完整命令、原 stderr/stdout、JUnit、完整 Git 路径清单及格式后 / 最终导出，均在封存材料中。

测试全部结束、最终原任务终态和精确字节均确认后，shared target 已以独立 handoff 转交下一 C 阶段。本阶段后续封存只读取自身源与证据，不再访问或占用该 target。

## 原失败与恢复没有被删去

第一次准备任务 `1a243ed7f90-e37d-cc29` 在 overlay / formatter / Cargo 之前失败：新 checkout 的 stat cache 未刷新，使完整树检查报告虚假的工作树差异，同时 13 个已知父文件的普通文件模式为 0664。原失败状态与日志均保留。

经完整父树与已知文件确认后的唯一恢复任务 `1a243efdff2-e37d-cc3b` 执行索引 refresh，并仅将这些已知源模式规范为 0644；随后应用同一七源并完成首次格式化。恢复任务 succeeded / exit 0，没有接触 Cargo target。三个文件的 formatter 差异经完整只读审查确认是排版 / 导入格式，具体原 diff、源清单和恢复脚本一并保留。

Stage A 父资格本身有一项已经公开的收尾差异：它的实际 fix / fmt 命令均为 exit 0、源码等于通过输入，但原 wrapper 因冻结 README 的额外 EOF 空行而 exit 1；内部 `git diff --cached --check` 是 exit 2。B 在启动时逐 SHA 核验 A 的五份实际通过 / final-source 回执，而没有把父 wrapper 错称为成功。父版本随后只在发布文档里移除该额外换行。

## 证据重建

原生证据压缩包共 483,212 bytes，SHA-256 `d9105e61896d3d48c76f49e052c94a7b4a29b6044324cb0a032f971637f20520`。它包含 53 个成员，已逐字解压复核。发布使用两个不超过 256 KiB 的分片，不修改原 512,000-byte blob gate 或 allowlist。

按 `native-evidence/native-evidence-seal.json` 的顺序拼接 `native-evidence.tar.xz.part000` 与 `part001`，先校验完整 archive SHA，再 xz 解压。`native-evidence-members.json` 给出每一个原文件的长度与 SHA；tar 元数据统一为普通 0644、uid / gid / mtime 为 0，成员内容不变。不要直接执行归档中的脚本来“重现”已完成的运行。

`control-evidence.tar.xz` 另存原启动请求、原 runtime 身份和终态、首次失败 / 恢复、独审与格式差异、完整父源映射、runner / config 及缓存交接。它是控制与审查旁证，不是第二轮测试。归档保留较早、从未发布的父候选 `348dd2f3…` 与 B 候选 `c1954a15…` 的准备记录；当前发布父映射以本目录顶层 `SOURCE_PUBLICATION_MAPPING.json` 为准。两个原生 / 控制归档未因 ignored 措辞修正重新生成。`EVIDENCE_MANIFEST.json` 给出两个归档、成员清单、分片、运行身份与此次报告纠正的对应关系。

## 后续仍需完成的真实接线

后续必须把实际 capture ACK、原 fresh RunStart、当前生命周期 / deadline 与这一次 Fresh 预约 ACK 绑定到真实 worker 的私有入口；一次已开始或 UNKNOWN 的执行不能通过重新签名、换头部或换 attempt ID 再跑。当前接口没有用公开 callback 伪装这些事实。

worker 完成之后还需要独立 V3 Decision 签名域、完整 reservation ancestor、原 owner 与相应 dataset / replay profile。原 V2 pipeline 不能在 episode 已预约后照旧追加，并丢掉预约来源。本阶段明确保留这些 guard；V3 core 与签名 writer 的后续切片不继承本阶段资格。

如果原 evidence 已过期且预约仍未被原 witness 确认，当前普通验证重试仍会拒绝；原 ACK-only protocol 尚不支持 tag 10。要增加只修复原 ACK、永不重跑 worker 的恢复通道，需要另一项明确的当前授权协议，不能放宽已有 guard 来冒充闭合。
