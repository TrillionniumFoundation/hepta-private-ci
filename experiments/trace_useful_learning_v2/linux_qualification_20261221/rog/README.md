# 固定组合源码的 Linux 第二次验收：ROG 取消证据

**整体状态：未通过完整 Linux 验收。** 本次只启动一个新的 ROG worker just test。它完成冷构建并选中 57 项，实际 49 项 PASS；第 50 项执行中收到 signal 15，7 项尚未启动。native route、Agentd restore/Circuit、§9A+§9B Linux 门槛均未启动。49/57 和 Mac 平台结果都不能充当完整 Linux PASS。

## 实际运行与局部成功

唯一 Rust gate 为 1a29be4cebb-d253-7a46。原命令见 GATE_PLAN_V1.json：just test -p codex-hepta-infer-worker-host --lib -E 'test(/(neuron_microbatch|sequence_reader|final_use)/)' --locked --offline --test-threads 2 -- --nocapture。它遵循仓库 AGENTS 与原 justfile，没有使用 cargo test，没有改生产检查、重试预算或源码。

Nextest 明确警告 --nocapture 忽略请求的 test-threads；实际测试串行执行。原 local profile 与 retries=1 保持不变。本次终止是 TRY 1 TERM，未完成重试。121 项是选集之外的 filtered/skipped，另外 8 项因 signal 未完成。

原完整日志 logs/worker-linux-attempt1.log 为 122,176 B，SHA256 fca79b5c9de6a32eb419fecc155fc3d22e884555b915ce0aac95c6a39db16680。实际 JUnit 位于 source/codex-rs/target/nextest/local/junit.xml，非 dedicated CARGO_TARGET_DIR；12,992 B，SHA256 c73b76d087e4b734f1ebdd8668f20b7f974f91843c7332ece78cae56981a16b6。其恰好 49 个通过 testcase 与原 PASS 日志名称逐项相同，未包含被终止项或未启动项，不能据此宣告全部通过。

| 要求的 Linux 成功路径函数后缀 | 实际结果 |
| --- | --- |
| actual_executable_selection_is_stable_and_source_fingerprint_is_not_an_executable_claim | PASS，17.738 s |
| actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals | PASS，18.426 s |
| actual_host_executes_once_and_cold_readback_has_no_issuer_or_wal_write | PASS，18.066 s |
| real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts | 未启动，无 PASS |

真实 provider 日志含 Q24 输出 10,485,760 与 5,592,405；异步 host 标记为 acquired=1、executed=1、recovered=1、cold_socket_contacts=0。它们来自 Linux 实际测试进程、真实载入工件及进程映像校验。fixture 签发权、owner、lease 是受控测试输入；同一测试 drop/reopen 不是新进程恢复。这里不声称部署生产模型、真实 Fleet 资源预留或训练速度提升。

完整 57 项见 SELECTION_57.tsv 和 diagnostics/cancelled-v3/SELECTION_57.json。49 PASS 与 1 TERM 来自真实日志；7 个未启动名称由冻结源码的 Linux cfg、完整 module path、17 个 host test 声明及不变 selector 推导，标为 SOURCE_RECONSTRUCTED。这不是退休二进制的重新 --list，也没有重新运行。

## 源码、依赖与 CLI

原 source tree：ee850c3f8d29da5bac7260d9399b173acfb3f6f8；codex tree：0040786aab89b22d17cdd5331437fe5abdd838ad；manifest SHA256：c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3。安装前、运行前、取消后均实际核验全部 13,585 个原始成员的路径、类型、Git 模式、字节、SHA256、Git blob 和重建树。Cargo.lock SHA256 6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c 未变。

取消后 source 目录有且仅有上述一个新增生成 JUnit。审计明确 full_filesystem_identical_to_export=false，同时原 manifest 成员全部一致；没有删除生成物来伪装完全相同。完整 manifest、依赖清单原字纳入，90 MB 源码 archive 以实际大小/SHA 引用。

Rust 1.96.0、just 1.51.0、cargo-nextest 0.9.137 实际探测并固定；private Cargo home 核过 1,305 个 registry 包 SHA 和 6 个 git revision，正常 offline metadata 成功。三份缺失 serde 1.0.230 从既有 desktop 锁定缓存复制，没有改全局 cache、凭据、source 或 lock。

真实 Codex CLI 在 desktop 同源构建，job 1a29b89855f-d253-73d2、exit 0。ROG 仅复用经 ABI/动态库和 SHA 校验的 ELF，不声称 ROG 重建。CLI 1,456,902,288 B、SHA256 eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a，取消后仍相同。worker 单测映像 SHA fadb4b7ea7d05ea07377c938e050c7853c7599ffd942dcb02ef3316929ec8294 来自实际日志，是另一个对象；退休后没有对缺失 test ELF 重哈希。两者都不包含后来 §9A/§9B 的 CLI 构建资格。

## 取消、清理与归因

权威 H 终态 cancelled=true、exit_code=-15、timed_out=false；7200 s 预算未用尽。supervisor 开始 1797911796363 ms，cancel-request 为 1797912438834 ms，退出 1797912438919 ms，wall 642.556 s。request/started/cancel/exit 的 nonce 一致，exit.witness 核验通过。原 supervisor/child PID 均已不存在，之后 unit 默认属性不能覆盖原终态。

该 job 的 systemd journal 报告 CPU 1056.481390 s，MemoryPeak 10,642,923,520 B，swap peak 0。wrapper service exit 1 与 runtime 子任务 signal -15 分层保留，不改写为成功。包装器 final receipt 缺失，未人为补成通过。

target/debug 后被外部生命周期流程退休。实际 marker GENERATED_BUILD_RETIRED_795c.json 为 667 B，SHA256 490e5cd01d11cb1a338e7cc9cc2f2794f7b29bfb19bc2800e6934166df16ff7f；时间 1797912467.586523 s，约在退出后 28.668 s。marker 声明 user-directed disk cleanup，并链接 terminal ledger 与 retirement manifest。仅抽取同一 job/target 条目，保留原两文件 SHA/大小，未复制无关任务记录。

terminal ledger 的 $.jobs[3] 匹配本 job/nonce/-15；retirement manifest 的 $[3] 匹配本 target/debug，记有 32,146 files 和 15,602,499,584 allocated bytes。这些支持“原任务已终止，随后生成构建产物被退休”的观察。现有文件没有经认证的取消发起人或实际取消 API 调用，因此只陈述时间顺序与原记录声明，不声称取消因果或 OOM 已被证实。

尊重已发生的清理：没有重建 target，没有用第三目录重跑同一被取消门槛，没有修锁或绕过取消、权限。完整 Linux 验收仍未闭合。

## 成本与所有辅助失败

COSTS.json 分列 desktop CLI build 1623.742238 s、desktop 首次 worker 取消 908.335 s、ROG worker 取消 642.556 s；三段 wall 合计 3174.633238 s（约 52.91 min）。ROG 冷构建 7m40s 和 Nextest 178.701s 已包含在该 642.556s 内，不重复相加。三段已观察 CPU 合计 5318.318550 s；CLI child rusage 与 worker unit CPU 口径不同，不当作严格性能 benchmark。

这不是模型训练耗时、会话总时长或 20 小时持续运行声明。工具复制、source 核验、cache provisioning、只读诊断成本另列。desktop 首次取消完整包已封存，root 独立核完其全部 81 成员；本包引用其 SHA，不改原历史。

辅助失败原样保留：只读诊断 v1 因新增 JUnit 被当成额外 source 路径而 exit 1；v2 记录了该生成物，但 regex 漏掉空格补齐的前 9 个序号，输出的显式计数检查为 false。v3 仅修诊断计数的空白解析，并断言 49 个 JUnit/PASS 名称相同、PASS 序号 1..49、START 序号 1..50、57 名称集合成立。v1/v2 脚本、输出、终态均保留，不能使用 v2 的 40/48 派生计数。辅助修复没有改变或重跑 Rust。

## 资源发现与后续范围

RESOURCE_DISCOVERY_ADDENDUM_V1.md 补入固定最新 main 的历史官方 hepta-colab-account/compute-router v17 路线：曾有真实 Colab CPU metadata 任务成功，但 fixed runtime release/collection cleanup 未闭合，那个 metadata runtime 没装 Rust。早期 PATH 负观察范围有限，不能写“Colab 全不可用”。历史材料不证明当前可运行同源大内存 Rust test，也未用于重启本取消门槛。

§9A+§9B portable overlay 仅完成输入交付；ROG archive SHA 8c4320681a241ae7dbf856e23d25dfb695ecca48f9fd3ebefe9614001e68ebc2。main 上三阶段源码组装另行核对，ROG assembly、15 owner+2 codec gate 均未执行。输入已到达不等于 Linux 验收。

## 复核入口

STATUS.json、COSTS.json、SELECTION_57.tsv 是当前摘要；diagnostics/cancelled-v3/ 是通过自洽检查的最终只读诊断。logs、原 JUnit、原 H job records、unit journal 是第一手执行证据。diagnostics/RETIREMENT_METADATA_EXTRACT_V2.json 仅含本 job/target 外部关联记录。auxiliary-job-records 保留准备和诊断终态，source-references 保存重建测试名的固定源。MANIFEST.json 给每个包内文件的大小/SHA，排除自身。
