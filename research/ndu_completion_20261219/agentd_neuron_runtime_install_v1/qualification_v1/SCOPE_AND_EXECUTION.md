# Agentd neuron owner 安装：独立真实 crate 资格入口

## 交付目的与固定父

本包只验证已经正常发布的 Agentd 安装接线。固定源码提交为 `eed3f9e1e63c775135294da4c539c4361befa3c0`；生产安装、八个行为用例和 fixture 均保持该提交原字。运行目标是原 `codex-hepta-agentd` 的 lib-test，保留默认 `default, production-cognitive-write` features。没有 shim crate，也不把旧 worker/Native35/CLI9 的通过状态计入本轮八例。

三件新 Python 沿原 PEN 资格 runner、prepare、checks 改成这一固定目标，精确父与三份 patch 见 CORE_INDEX。合计 15 hunks，+619/−429，正反逐字重构相等。原 `owned_command.py`、`byte_inputs.py`、`build_profile.py`、`worker_checks.py` 和 `worker_inputs.py` 不改。CLI9 新 subreaper Owner 没有被混入本包。

本次交付只有 immutable 源码、文本字节核对和静态差分。未调用 H、Cargo、Python 候选、模型或测试；未写宿主或 Git ref。AUTH 保持 approved=false，实际 H/artifact/results 都为空。

## 完整真实输入与独立复制

源码选择是上述发布提交的全部 codex-rs 文件、根 .cargo/config.toml 和 docs/modules/MODULES.json，共 **10,492 个文件，110,705,193 B**。四份 SOURCE_MAP 每份 2,623 条，包含路径、mode、Git blob、长度和 SHA256。

旧复制来源是已记录的 unit29_v5 真实 SOURCE_TREE：10,494 文件、110,737,433 B；该原件 1,788,354 B 的四个正常 Git 分片已完整重建并核 SHA。旧 native checkout 只读，新的 workspace 不在旧树内。

11 个新提交文件以 SOURCE_BUNDLE 完整 UTF8 原字提供，剩余 10,481 项从旧 checkout 只读复制。每个新目的文件都必须同时等于保存 SHA256 和发布 Git blob 身份；不能因为旧盘文件存在就接受。旧隔离 audio 六文件在正常新提交中不存在，因此不纳入新 workspace；旧六文件不删除、不改写。该差量是 4 个新增、7 个替换、6 个旧隔离成员不复制。

已完整读取并做 include/env 宏机械检查的 Agentd Rust/TOML 共 179 项，文件表和实际命中保存在 SOURCE_PROVENANCE。该表是闭包检查范围，不能解释为所有依赖的语义审计。已见 include 资源留在所选 codex 树内；docs/modules/MODULES.json 另明确包含，避免此前 worker 的根外资源缺失。运行仍须完整复制并核真实输入，源码证明不能代替 native 准入。

缓存沿固定原 manifest 从实际 v6 cache 复制 **2,268 文件、343,508,292 B、1,087 个 registry archive**。新 private CARGO_HOME 不建硬链接、不 GET、不下载。旧十 pair 规则原样使用：既有指定 pair 的目录项/同 inode/内容及其他普通文件规则均保留；不能要求忽略该例外的两个大对象机械全相等。复制者不修改旧 cache。原 symlink 只允许清单明确的 bubblewrap LICENSE→COPYING；Cargo 生成的 nucleo matcher LICENSE 例外也绑定原定目标和 pin，未泛化为任意链接许可。

固定 11 个外部元数据/运行源输入逐项列在 freeze、plan 和 materialization map。原 complete compiler profile 做 before/after 比较。它认证所列工具和对象；没有把这称为完整 OS hermeticity。任何旧路径缺失、源改动、缓存门拒绝、profile 变化或空间不足都要保留为失败，没有替代输入或自动修复。

## 唯一构建和八个行为用例

一次 Cargo argv 固定为：

```text
cargo test --offline --locked
  --manifest-path <new run_v1/workspace>/codex-rs/Cargo.toml
  -p codex-hepta-agentd --lib --no-run
  --profile ci-test --target x86_64-unknown-linux-gnu
  -j 1 --message-format=json
```

用原 Cargo JSON 的 manifest/lib src/kind/crate_types/profile.test/features 选取唯一真实 lib-test artifact，并要求唯一 build-finished success。新 artifact 保存完整 bytes/SHA；不能套旧 unit29 的 binary pin。

同一 artifact 先完整 --list，再按以下固定顺序各运行一次 --exact。list 必须列出模块内恰好这八个名；每次原 test 输出必须为 1 passed、0 failed、0 ignored，filtered-out 数等于本次真实完整列表数减一。旧测试不重跑。

1. `neuron_owner_config_default_disabled_and_explicit_identity_is_exact`
2. `neuron_owner_config_rejects_duplicate_and_out_of_range_queue`
3. `neuron_owner_installed_tick_crosses_final_use_control_runtime_and_witness`
4. `neuron_owner_readiness_shape_and_fleet_drain_reject_before_model`
5. `neuron_owner_invalid_final_use_reaches_original_rejection_without_a_tick`
6. `neuron_owner_pending_witness_reconciles_exact_input_without_second_dispatch`
7. `neuron_owner_post_execution_drain_keeps_the_completed_fact_and_blocks_next`
8. `neuron_owner_full_queue_has_no_hidden_retry_and_shutdown_joins`

完整前缀都是 `neuron_runtime::task::tests::`。这些用例经过原 AgentdConfig 的 owner 转移、runtime spawn helper/RuntimeTasks、Fleet readiness/drain、真实 DurableInferenceControl、原 microbatch WAL、原 runtime journal/witness。fixture 是明确的 2→5 定值矩阵，静态预期四次成功矩阵调用、五次原 port 调用、每次矩阵十个标量乘积；实际次数仍须由测试断言和原件证明。

AppServer readiness hook 由 fixture 明确调用，不冒充 daemon CLI 握手。该包不验证训练权重、真实 encoder/媒体 decoder、完整 NDU 选择或多模态部署。成功时只能说明当前原 lib 内八个安装/生命周期行为已经过资格。

## 运行目录、权限与证据

固定新根：

```text
/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1
```

Root 材料化 source_v1 的十件固定源（合计 **2,669,263 B**）及 transport_v1/AUTH.json。run_v1 必须不存在；runner 只在这一新输出内创建 workspace、cargo_home、target、tmp 和证据。旧 Native35 checkout、target、cache、结果目录均不是写目的地；不沿用旧 TMPDIR。

总计十条原 Owner 命令：一 compile、一 list、八 exact。每条保留 argv、stdin、stdout、stderr、receipt；正常再有 COMPILER_BEFORE、COMPILER_AFTER、SOURCE_TREE、PREPARATION、RESULT、OUTPUT_MANIFEST，合计 56 个证据成员。失败保留已完成前缀及实际已付费用。晚期序列化/读回失败另保留 FINALIZATION_FAILED；不覆盖原第一错误，不自动删除、回滚或重跑。

Owner 成功门保留 returncode=0、passed=true、first_error/cleanup_error=null、direct wait、ECHILD、process_group_absent 和完整双 EOF。即使 Rust 打印 passed，Owner 未闭合也必须失败。整个 RESULT 先冻结为 JSON 兼容对象，再核完整原字节/回读，不能放宽 tuple/list 或只核摘要字段。

## 固定有限预算

拟议 H 1800 s、工作 1680 s、收尾 1760 s，8 GiB RAM、CPU 200%，Cargo -j1。compile 上限 1500 s，list 10 s，每例 30 s；绝对工作期限仍先到先拒。这是有限拟议合同，不是本新独立 target 已有运行时间或峰值测量。

复用原 read gate **8 GiB / 200,000 calls**；静态正常路径保守读取界 **8,316,149,081 B**、调用界 **154,772**，两者都在原帽内。构建 profile、完整新旧 source/cache、artifact 和输出 readback 均计入。异常短读、输入变化或更大实际产物仍可触帽，不能借预算估计略读。具体项在 BUDGET.json。

复制源和缓存的逻辑 payload 合计 454,213,485 B。Python 总写帽 1 GiB；原 Owner stream 先预留 50 MiB。相对小 PEN 包，受控元数据帽显式为 32 MiB，以覆盖十个 receipt 和完整树，而非暗用旧 8 MiB；单 JSON 12 MiB、artifact 512 MiB、证据 64 件/96 MiB。

新根磁盘通过有界采样限制到 12 GiB，另要求剩余预算加 2 GiB 可用空间；free-space 与目录遍历都有固定频率/次数/entry 帽。这是采样观测门，不是 OS 强制磁盘配额。Root 实际派发前必须确认当前磁盘与固定源，不能把旧 worker target 的成功时间推到新冷 target。

## Root 后续操作与验收范围

Root 先审十件源、11 个外部固定输入、完整 published-source map 和预算。仅批准本固定根/一次 Cargo/八例；AUTH 只填 approved 和 source_publication，固定实际 AUTH 全文 SHA 到请求 argv。随后按唯一 key `ndu-agentd-neuron-install-qualification-282018167c22-v1` 派发。原身份 transport 未决只能做同请求 reconciliation；终态失败不能原 key 重跑。

请求、AUTH 模板与 map 全链已做 V8 静态核同，76 项静态检查通过；这没有执行 Python 语法检查、编译或八个测试。正常发布、宿主准备、实际独立编译、逐例完整收据以及 Root 接受仍全部未发生。本包不预填通过，也不改变任何旧结果。
