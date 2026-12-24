# 新 state_id profile：按实际输出放行的核对表

状态：SOURCE ONLY 的独立静态复核；不创建新运行 ROOT，不运行 capture、prepare、Cargo、Native 或旧 Rust tests。
本表用于 controller v2 待发布源。其父 controller v1 在 ref 18c1a8316a424462e2d35d9adbd028cc16e5ecf3 的20件源已完整读回；原prepare已失败，不能作为新成功前提。
本表不修改该源，后继授权仍由 root 单独给出。编译 profile revision_03 的 manifest 为 54582f3640f2fbe63105b975a7964a11d0854c3171bff6e1d25820cbab407ca8。

## 1. 所有阶段共有的外部准入

源 REQUESTS 的唯一 key、executable、argv、host 和资源限额逐项相同；AUTH 必须绑定本次源 manifest、已发布身份及本阶段所需真实上游回执。
实际 H 必须 exit_code 为整数 0，output_complete、output_durable、terminal_publication_confirmed 均为 true，stdout/stderr 均已读至 EOF。保存 request digest、job ID、全部原始私有回包及公开白名单投影。
成功 JSON 或中途写出的 receipt 不能单独放行。最终 fsync/stdout 后 guard 若抛错，H 非零即失败；不得用先前 succeeded=true 覆盖实际终态。
任何失败或 UNKNOWN 停止该链，不重放、不换 key；只读同一实际 job。完整源码/输入/日志 identity 必须与所引用原件相符。
ROOT 的 OWNER.lock 需独占；所有输出落在新 ROOT。原 Native 源、已失败 target 与共享 cache 不修改，不运行旧 tests。
新 ROOT 采样停止线 6 GiB、最终扫描 8 GiB、88000 files、50000 dirs；这是采样/最终门，不能称为瞬时磁盘硬配额。历史根占用额外保留。

## 2. prepare_owned 的可核输出

运行限额：H 90 s / 512 MiB / CPU 100%；程序 80 s。
RESULT 路径为新 ROOT/stages/prepare_owned/RESULT.json，schema hepta.native-state-reduced-profile.prepare-result.v1；succeeded=true、failure=null、phase=prepare_owned。
Cargo_calls=0、Native_calls=0、actual_commands=[]；旧 metadata 只作为前置事实，不宣称本 profile 已编译。
harness_copy 应对应固定 47 源件；cache_copy 为固定 2511 件 / 411184266 bytes，不能额外复制旧 registry/src、Git checkouts 或 targets。
adopted_locks 记录新复制 seed Cargo.lock 的旧身份、已实际准入的替换身份及目录 fsync；只替换本轮新拷贝的两个 seed lock。两阶段 Cargo.toml、Cargo.lock、LOCK_ADMISSION 的 bytes/SHA 与 PREREQUISITES.admitted_locks 相等。
profile_before/profile_after：完整私有快照路径、bytes、SHA；公开投影只允许固定字段。两份 admitted=true，实际 parent/effective 环境、来源、override、cwd、manifest、CargoHome、argv、config_candidates 相等。
固定 DEBUG=0、INCREMENTAL=false、CARGO_INCREMENTAL=0；既有控制器固定空 RUSTFLAGS/CARGO_ENCODED_RUSTFLAGS 仍需记录，除固定634 B Windows配置的精确来源识别外，任何未冻结 profile/flag/config 来源拒绝，不凭三个键猜测有效编译参数。
native_before==native_after；sources_after 三项等于本控制器、profile 与 v6 admission 的已冻结 manifest；当前新副本 source/lock 仍匹配。
final_storage_before_report、usage、实际 H 终态全部保留；缺失后置证据不继承历史值。

## 3. build_state_id 的可核输出

运行限额：H 900 s / 4 GiB / CPU 200%；程序 890 s / Cargo 885 s，-j 2；只允许原固定 state_id manifest、features 与公开接口。
AUTH.owned_prepare 需绑定上节真实新 prepare H/key/RESULT；重新读取其私有 profile snapshots、新副本 source 与已准入 locks。
唯一实际命令集按顺序为 git_head_before、git_status_before、cargo_build、git_head_after、git_status_after。
每条命令 returncode=0、succeeded=true、timed_out=false、complete_double_eof=true、final_postcondition.passed=true；stdout/stderr 未截断，seen==stored，原日志 bytes/SHA 相等。
head 为 ca4bf923d0be4ce3679f4a067134b1d0a81513c3，tracked status 为空；Native、两个 lock 集在首末逐字身份相同。
新 binary 必须此前不存在，完成后为普通可执行文件；保存完整 path/bytes/SHA。旧 profile 的 binary 或 core readback 不替代这次构建。
实际 profile_before/profile_after 已准入、私有文件身份相等且 provenance 比较通过；sources_after、最终存储扫描/阶段截止通过。
RESULT.compile_receipt_pending_outer_h 只是待封存内容，必须与 binary、Native commit、prepared/harness SHA、toolchain 1.96.0、本控制器及 profile manifests、两私有 profile SHA 一致。
RESULT.original_rust_tests=0、Native_harness_runs=0、network_downloads=0；native_numeric_error_verified=false、actual_backend_verified=false。
root 必须读实际 H 后才授权 seal_state_id。

## 4. seal_state_id 的可核输出

运行限额：H 30 s / 256 MiB / CPU 100%；程序最终 guard 25 s；只做字节核验，不运行 Cargo/Native。
SEAL_AUTHORIZATION 要求 build 实际 H、固定 key/argv、完整 RESULT identity；仍检查新 prepare 与旧准入前提。
重新核五条 build 命令全日志、Native/locks 当前身份、已保存 profile、binary identity 和 pending receipt。
输出新 ROOT/stages/COMPILE_RECEIPT_state_id.json，schema hepta.native-readback.compile-receipt.v1；完整绑定 actual_outer_h、build_result、actual_executable_and_args、seal authorization SHA 和 sealing_usage。
seal 自身也必须实际 H0/完整持久确认/双 EOF；receipt 文件存在本身不足准入 readback。

## 5. readback_state_id 的可核输出

运行限额：H 120 s / 512 MiB / CPU 100%；程序 90 s；每案 10 s；单案 stdin/stdout/stderr 各 131072 bytes。
AUTH.compile_receipt 与 AUTH.seal_h.result 完全相同；seal 固定 key、真实终态和编译 receipt/result 的新 profile 身份全部通过。
固定顺序六案：v3_adaptive_original、v3_clean_original、v3_committed_text_original、v3_fee_variant、deterministic_gain、tiny_positive_gap。
仅消费原 PREPARED 中已固定 state_id.stdin 与 BINDING.json；不重新求解图或生成 fixture。
十条命令为两条 before Git、六案、两条 after Git；每条适用第 3 节实际命令门，每案 stderr 还须 0 bytes。
bridge_io.py SHA256 100e3e9d00e15d26366d6eb302367b803cf51487a81eff8e533957b6db69ee35 的 state_readback 精确比较整份 stdout：
BIND 的 case/graph/packet/producer 输入绑定；ROOT 原 root_state_id；所有图节点 STATE 的两列 state_id 相同；五个 ACTION；最后 DONE 的节点数。不存在只核一行或容差比较。
每案 checks 必须给 native_ready_state_ids_verified=len(graph.nodes)、native_action_ids_verified=5、owner_initial_state_verified=true；native_policy_executed=false、backend_verified=false。
六案 status 均 readback_verified，Native/locks/binary 首末相等，源后置三 manifest 相等，最终 scan 与截止门通过。
RESULT 保持 native_numeric_error_verified=false、full_graph_model_materialized=false、actual_backend_verified=false、general_recursive_NDU_closed=false；成功范围只是实际原生 state-ID/动作-ID 与 owner 初始状态互操作。
若一案失败，剩余案标 not_run_due_prior_failure；未执行不能写成拒绝或通过。

## 6. 本轮静态结论与限制

已逐字复核控制器 control_common、prerequisites、profile_gate、prepare、build、seal_receipt、readback 与保存 bridge_io.state_readback；暂未发现新的确定路由/截止/预算错误。
旧 v4 state build 的 SAMPLED_STORAGE_STOP 原件、目标目录与费用保留；新减小 debug/incremental profile 只是待验证方案，没有推断它必能在 6 GiB / 900 s 内完成。
public_terminal 是对已观察回执的格式/绑定门，不会自己查询远端 H；真实 job 和双 EOF 仍由 root 独立取回核定。
本表没有执行任何新阶段或替代独立 runtime_hia 静审；后者及 root 的明确阶段授权仍是尚待完成的工作。
