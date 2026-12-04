# Q3C：原四次请求的候选交付到实际 Chain CLI

状态为 **SOURCE_ONLY_NOT_FORMATTED_NOT_COMPILED_NOT_RUN**。本片只有开发/测试调用者，不增加生产 issuer、默认 host 安装或训练历史认证。D 的旧完整门仍是 397 run / 393 pass / 4 fail / 0 skip；另一份五维 fixture 修正的 source/format 审不能给 Q3C、C3 或 Q3A/B 赋予 native 资格。

## 精确来源和自然分片

`SOURCE_IDENTITIES.json` 为 afcd5d92d67140ce3a192fc0de79830cb40fde42d810f0c0ecb4f0c3a993307f；8 路径、904 新增、0 删除。`SOURCE_DIFF.patch` 为 49,688 B / 3abb0b411f786d317f6edb2f1506ef10a3dbf9403a6540d01ba65a99f340ace7。全部 patch 已由两份实际 before 在独立目录零 fuzz、零 offset 重构，8 个 after 的字节/SHA/Git blob 完全一致。没有执行 rustfmt、rustc、Cargo、模型或项目测试。

Hepta 自然片是 2 路径、238 新增：原 `native_cell_distinguishability_tests.rs` 仅加记录/最后导出调用，新私有 child `native_cell_actual_handoff_tests.rs` 负责有界数据编码与显式写入。它仍被原 `#[cfg(test)] distinguishability_tests` 包含，生产构建没有新增文件导出入口。

Chain 自然片是 6 路径、666 新增：原 Cargo 只添加一个 `test=true, harness=true` 的显式 example；五个 example 私有模块构成完整可调用目标。旧 TOML 除 example 数组外经过实际解析比较完全相同，没有 dependencies、features、旧 target 或 lock 变更。不能把这些未执行阶段分片当作分别已资格。

Hepta 父为原 Q3A 10 源、manifest 1842ff2c…，其中被改的四请求 helper before 逐字匹配。Chain 父为 Q3B V5 的 18 源完整局部组合、manifest 635556a2…，Cargo before 对固定 7f582fad85d708526a0eb406c35de3378f39e8be 的 blob c8587cf09dc20b7b5b463bbbcade44957d707415。`COMPOSITION_IDENTITIES.json` 逐个核了 Hepta 11 / Chain 24 个局部候选最终实体；它不是两仓完整依赖闭包。

此前原 examples 库存查询因实际远端路由不可用未得到完整结果，GitHub 固定 ref 查询 404 也不证明路径缺席。最终 materializer 必须在真实固定完整基线上核新目录/文件和 target 名无冲突；不得据本地隔离目录不存在来替代该检查。

## Hepta 的真实输入、动作、求值和输出

原完整 transport test 是 `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`。它在原真实 Agentd/App Server/provider mock 回路中产生 AZ、ZA、az、za 四个实际观察；仍保留 actual pre-send input、实际可见 final action、当前 Memory Replay、精确 ModelUpdate lease、原两 fit 行/两 retention 行、原 journal、Candidate、冷证书和撤回控制。

新记录发生在原本就存在的 `parent.evaluate` / `head.evaluate` 循环中。没有再次拟合，也没有复制设计报告中的权重或预计 logits。teacher_action 来自实际 `observed[i].teacher_answer()`；固定小文本先与原 pre-target lexical `text_digest` 逐项核对。四条记录包含实际 cell/head 身份、全部两个 action logits、value、uncertainty、abstain。`az/za` 明确标记为 `retention-used-by-selection`，不能称未参与选择的外部 holdout。

原 helper 的所有成功、拒绝、cold read 和 revoke 断言执行之后才调用新 `write_configured`。外层 test 随后仍继续检查 teacher 请求数及其他既有流程。因此完整 index 或文件出现不代表整个 test 或包通过；必须有同 source / 同 cycle 的原完整 gate 成功回执，才可以执行交付门。

显式环境 `HEPTA_Q24_HANDOFF_DIR` 和 `HEPTA_Q24_HANDOFF_RUN_ID` 必须同时缺失或同时存在。缺失保持原测试无交付写入；这不算 handoff 执行。run ID 固定为 64 个小写十六进制字符，只是本轮关联值，不是 issuer、签名或 grant。

输出目录必须实际存在、absolute/canonical、当前 UID、0700，并通过已打开目录的 device/inode 比较。固定三个名字 create_new/0600，普通文件/single-link/UID/长度实核，写完逐文件 sync，目录最后 sync。任何碰撞、部分文件或重试都拒绝并保留原件，不覆盖、不扫描清理旧材料。文件顺序是原 HQCX packet（最多 2,121,784 B）、observations（序列化前每次写入界 16,384 B）、index（同样有界 4,096 B）。index 最后只是完整性约定，不是权限或 PASS 位。原私有文件合同不承诺抵御同一可信 operator 的任意并发目录替换。

新增两个 self-contained test 定义分别验证显式配置/有界 JSON，以及实际 create-only 冲突不覆盖既有 bytes、不写后续 index。它们不改全局环境变量，不产生模型调用；目前都未执行。

## Chain 的独立父和真实原 owner

example 从源码常量建立独立 approved parent，完全不从 bundle 中选择 parent、recipe、cell 或 action 顺序：原封闭 `CellQ24OrderedBindingV1::new`，cell 为 `finite-ordered64-head`，ordered actions 为 `[read, abstain]`，generation 7，64 输入/2 action，4×64 权重全零，bias `[0,Q,Q/4,Q/8]`，threshold Q。这只是与已读 Hepta 原 fixture 相同的初始父，不是拟合结果。

canonical head 字段顺序和原 SHA256 域/BE 长度布局保持原 Hepta 合同。main 在创建新工作目录前比较独立 parent artifact/head digest 与转移记录。原 `CellModelReleaseRootV1::validate` 允许空 lineage 声明一个 origin，`CellReleaseClosureV1::validate` 要求 generation>0，因此这个显式测试 anchor 的 generation 7 不需要伪造六代历史。本片也不声称存在那六代历史。

测试环境的 Configuration 和 Base 在原 public cache/version API 中实际落库。local policy/execution pins 是原测试 fixture 的明确 operator 环境；不可解释成生产 ModelUpdate issuer。工作目录必须是新建目录，不能把 example 指向既有生产 owner 并自动放权。

所有 adopt/observe/current checks 都走参数传入的实际 `trnm-cell-adoption` 二进制，固定 17 次：init、observe parent、explicit decide parent、4 次 parent numerical read、status、prepare actual HQCX、status、observe actual candidate、explicit decide candidate、4 次 candidate numerical read、final status。每次命令都是新进程，重新打开原 owner/cache；这里的 cold 指进程/owner 重开，不声称 OS page cache 已冷却或完成断电试验。

prepare 保留 actual selection 快照，并明确 false 的 training-history/current-ModelUpdate/adoption/observation/external-effect flags。候选通过原 HQCX parser、actual selected parent 和 immutable binding 检查；其权重从真实 packet 读取，本 example 没有候选权重构造或代填路径。只有随后原 observe 和 explicit local review decide 才改变本测试 owner 的采用状态。

八次读取逐项比较实际 Hepta integer action/value/uncertainty/abstain、artifact/head/cell/generation、固定 binding 与 action 顺序。Chain 原 local UTF-8 input digest 与 Hepta raw-text digest 是不同域：本片分别核对各自定义，不声称完整两个 observation 对象或 feature digest 相同。四条固定 finite 输入的成功也不证明任意自然语言能力、固定表示无碰撞、foundation representation 或真实第三方 agent 策略恢复。

## 原完整测试选择和必需 handoff

Chain 原 CI `scripts/ci/ci_job.sh` 实际 full test 为 `cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features`。本片保留该命令和原 skip 判据，不使用 ignore/required-feature 隐藏互操作失败。

example 使用默认 libtest harness。该原 full gate 会编译 main 及其模块并执行两项无外部 bundle 的小测试；它不执行 main 中的真实交付。这个机制依据已读 Cargo/rustc 原始文档和 sole 对原脚本的实际读回，实际 target 发现与编译仍待新资格周期。

必需额外入口为：

```text
cargo run --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability \
  --example cell_q24_actual_handoff -- \
  --bundle-dir <absolute canonical current-run private directory> \
  --run-id <64 lowercase hex> \
  --adoption-bin <actual same-source executable absolute path> \
  --work-dir <new absolute path with canonical existing parent>
```

四个选项都强制显式给出，未知/重复/缺项拒绝。主程序没有缺包成功或以跳过替代执行的路径。GNU/Linux 和 macOS 与 Q3B V5 一致，其他平台在创建工作目录/缓存前拒绝。实际同源 binary 的路径与 SHA 由 sole 原 receipt 绑定，example 开始/结束也做完整流式 SHA。这个开发 fixture 的必需前提是 sole 冻结当前 bundle 与同源 CLI；两次 SHA 不能证明恶意同 UID 在执行间隙替换再恢复 binary 的 ABA 情况，也不是执行 attestation。ELF 可以是 Cargo 正常产生的 nlink=2；这个可执行输入与 packet/JSON 的私有 single-link 门不同，后者未放宽。

新增 Chain 两个 test 定义只核参数和实际空私有目录/错误 run ID/格式拒绝，无环境依赖、无 CLI 启动。main 只在显式 cargo run 中运行，编译成功或默认 test 成功不算 handoff 成功。

## 失败、取消与资源边界

`--work-dir` 是 create-only/0700，初始 request 和已创建的原 stdout/stderr 留在里面，没有 TempDir Drop 清除机制。仅已等待终态并完成有界日志读回的调用才写本地 `.call.json`；spawn、timeout、capacity 或文件错误可能更早返回，因此不能说每次失败都有完整本地 call receipt。这些情况保留当前原日志/工作目录，由 sole 外层 supervisor 留失败证据。某次命令失败后不自动重发，也不回滚/修复已可见的 cache、owner 或 canonical output。超时或取消可能发生在 observe/decide 已提交之后；失败不能解释成“没有执行”。重新运行需新受控 cycle 和新目录，原失败继续保留。

每个原数值 read/preparation 仍使用 `read-ms=30000`，example 额外在 35 秒监督区间内轮询自身 CLI child，错误路径 kill/reap。该监督不是强制 filesystem/SQLite 原子取消，等待 reap 的硬界仍由 sole 原进程组/外层资源控制承担。每次 stdout/stderr 写独立0600文件；轮询拒绝超1MiB，读回前也限1MiB。轮询间隔不能称硬磁盘 quota，容器/allocator 开销不能冒称 payload 硬 RSS 上界。

Bundle packet 本体最多 2,121,784 B，index/observations 分别4KiB/16KiB；全为有界读后严格 schema/run ID/固定名字/byte SHA 比较。现 cache 原限仍64MiB database/32MiB logical/128 chunk rows/128 manifests。bound 是拒绝与留证合同，不是已测 walltime、收费或吞吐证明。

完整新周期顺序不能改：两侧完整源与原 preflight/初始 format/actual graph → 两侧原完整 test（Hepta 当次显式输出）→ 绑定当前 receipt 和工件的传输 → 本显式 example 必需 gate → 最后原 fix/finalfmt → final freeze。禁止在当前旧 worker 已 finalfmt 后附加本测试并借旧资格；也不能只跑两个新小 test 替代原完整包。

后续仍 OPEN：生产 ModelUpdate 签发、普通默认 host 的自动 bootstrap、跨仓 producer 身份/训练历史认证、独立外部评估、真实 action/FinalUse 权限、奖励/共识和生产端长期采用策略。Q3C 仅把原真实开发 fixture 的实际 Candidate 接到另一个实际本地数值消费者及其原 owner 门。


## 追加说明：必须物化的真实四请求调用点与继承源

原 `COMPOSITION_IDENTITIES.json` 的 Hepta 11 项只覆盖 Q3A 与 Q3C 局部增量。
它没有包含 C3 的原四请求测试调用点，不能用作完整 worker 源包。
本次补充 `REQUIRED_SOURCE_LAYERS.json` 逐字节检查 C2 → D3 V2 → C3 V2 → Q3A → Q3C
的全部选定 worker 前后像，共 22 个最终路径；这仍不是全 workspace。
原八项源码、原清单、原说明保留不变，本文件是新的说明版本。

真正调用点在 C3 V2 `native_app_server_tests.rs`，SHA256
`75631c4896f5bced5405c0ee745c2594a9a575fd79c9815a49f38735f80686b0`，
Git blob `1ce5c410042733a3263d9bd9279b9488e7945068`，70,778 字节。
其原测试 `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`
通过 `super::capture::exercise_ordered_finite_distinguishability` 进入 Q3C producer。
四个真实 mock transport 请求是 AZ→read、ZA→abstain、az→read、za→abstain；
前两行用于拟合，后两行参与 retention gate，不能称为独立外部 holdout。
实际原请求、发送前输入、schema、action、没有重发等断言均在原 caller 内。
只编译新增 helper 或让旧的 138 测试源通过不能证明此调用点被执行。

父模型来源同样是精确继承：`native_cell_sample_tests.rs::parent` 和
`native_ordered_input_tests.rs::profile` 两个完整文件逐字等 C1；前者为 256 个零权重、
四个 bias `[0,Q,Q/4,Q/8]`、uncertainty threshold `Q`；后者显式 generation 7、
`finite-ordered64-head`、原 ordered feature recipe 与 `[read,abstain]` 次序。
新 Chain Approved 父只复述这个独立固定基线，不从 packet 取得授权或任意父参数。

Neuron 需要完整 exact 113391 原包及独立 A/D 最终 23 路径，不能把 C2 所保存的旧 A7
再盖回去。新五维测试修正只有 formatter 字节与源码审，旧 D 393/4 失败仍保留；
当前候选是否通过完整门必须由唯一 runner 的新 receipt 认定。
worker 保留原最终 core/material/Memory/provider 层及规范化锁；实际最新源与上述覆盖
有交叠时必须逐 hunk 核对 finishing fix，不能整件覆盖后宣称这些修正自然保留。
此前 B 的 Tokio sync feature、真正完整 Neuron 包以及新 Chain example 的发现均需
新实际依赖图与原 lock/Bazel 门。没有从本补充清单推导全树或旧资格的归属。

唯一 runner 必须让全新完整源中的上述原测试实际发现并完成，并在显式配置当前 run
的导出目录与 run ID 后核对 index/packet/observations，接着运行真实同源 CLI 的必需
handoff。原完整 suite、四条新自包含测试的发现及 17 次真实 CLI/8 次冷数值读回分别记账。
两侧完整测试和这次 handoff 都在最后 fix/fmt 之前；缺包、旧 run 或未执行原 caller 均不得
计成功。本补充只检查文件身份，没有执行 formatter、Cargo、模型或 handoff。
