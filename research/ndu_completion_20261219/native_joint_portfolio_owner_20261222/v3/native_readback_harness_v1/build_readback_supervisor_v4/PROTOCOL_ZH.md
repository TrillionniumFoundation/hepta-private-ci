# 独立 Native build / readback 控制源 v4

当前仅源代码、AST 和字节冻结。此包不执行 Cargo、任何 Native、旧 Rust tests、fixture/区间/Bellman/model。所有 REQUESTS 当前 authorized=false。
本包是对已发表外部两 harness 的独立资源/来源控制；原 Native ca4bf 源、原 harness Rust/Python 源、原 v1–v6 admission 监督器与 builder v1/v2/v3 均不改。

## 固定输入与所有权

本包固定借用 v6 admission SOURCE_MANIFEST SHAa567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b。
只在逐文件核 SHA 后导入其 bounded_process/isolate/supervisor/owned_copy；所有模块来源路径也核对。借用的是监督函数，不复制 Native 实现。
源码根与 AUTH 在本新包；实际工作沿用 v6 的独占 execution_v1，在其中新建 build_readback_v4。Cargo 使用同一已准入的 owned cargo_home 和分别固定 core_target/state_id_target。
所有阶段使用同一个 v6 OWNER.lock 排他锁，不与 metadata 或另一 build/readback 并行；只复用本任务已独占的副本，不写原缓存。
沿用 v2 将 build/readback 的锁持有范围延长到最终 RESULT 写入及 fsync、摘要 stdout flush 完成；正常返回或异常通过外层 finally 关闭锁。seal 同样在摘要 flush 后才释放锁。
open_phase 只在本次已成功新建的日志目录中保存 SETUP_FAILURE；记录原异常和 physical_children_started=0，再向外传播异常。若保存失败，另将次生异常与原异常写 stderr。已有阶段目录不补写、不覆盖，也不把 setup failure 伪装成实际编译或 Native 结果。
Landlock 的目录写规则只允许该 v6 execution_v1；继承 v5 唯一额外规则：对 canonical /dev/null、非 symlink、fstat S_ISCHR 且 rdev=1:3 的已持有 O_PATH fd 对象授予 WRITE_FILE。禁止写 /dev 目录或其他外部文件；TCP bind/connect 禁止，ABI/no_new_privs 或设备核验失败即停止。此包不在 v5 规则之外增加权限，但不能把 v5 的设备例外描述成权限从未改变。
原 v6 源、原 Native checkout、原 harness 和本控制源码均在允许写树外。原隔离的 metadata操作界限、采样存储界限仍适用。
没有成功且经外层 H完整终态/双EOF确认的 v6 prepare/core_metadata/state_id_metadata，全部编译和 readback 都拒绝。
旧版本 receipt 不可替代 v6，v5 state 失败不准入。v6 的 prepare/core/state 已实际成功，观察见 V6_METADATA_PREREQUISITES.json；仍需根独立核回执并单独授权本 builder，不能仅凭此文件启动 build。
本包不自动重跑 metadata；AUTH 必须提供三项已实际观察的公共 H投影和 RESULT pin；再次核 RESULT、六项命令集合、原日志SHA/EOF、原件前后、LOCK_ADMISSION与实际外部manifest/lock。

## 授权结构与公共边界

AUTHORIZATION_<phase>.json：schema=hepta.native-build-readback.authorization.v1、parent_authorized=true、phase、
source_manifest_sha256=本包真实manifest SHA、published_source_commits=根实际发布身份、metadata_receipts=[prepare_owned,core_metadata,state_id_metadata]。
每个metadata_receipt含 stage、job_id、request_digest、exit_code=0、output_complete/output_durable/terminal_publication_confirmed=true、
stdout_eof/stderr_eof=true、stdout_bytes/stderr_bytes、result={path,bytes,sha256}。可附state=succeeded、idempotency_key、stdout_sha256/stderr_sha256；其他字段拒绝。
实际 H 内容由根用 H status/read 独立取得并核定；本程序核持久来源和这些观察的绑定，不假称能在自身结束前观察自己的 H终态。
readback阶段额外且仅接受 compile_receipt={path,bytes,sha256}；build_state_id额外且仅接受 core_readback 的成功 H投影及 RESULT pin。
compile_receipt身份必须为本控制器当前来源产生；state编译还要求core六案例已真实读回成功且外层H完整确认。
AUTH和公开结果不接收原始H job回包；nonce/session/账号字段保留私有审阅文件，不写公开receipt。

## 唯一编译及预算

固定 cargo/rustc 为已有 Rust1.96.0绝对二进制，原文件SHA在v6配置里。环境完全复用已发表固定覆盖值。
core固定 cargo build --locked --offline --manifest-path <owned core Cargo.toml> --bin hepta-native-target-readback-reference -j 1。
state_id固定对应state Cargo.toml、bin hepta-native-state-id-readback-reference、-j 2。cwd固定owned harness/prepared_v1。
core外层H总上限300s/2GiB/100%CPU，程序290s、单Cargo命令至多285s；state H900s/4GiB/200%CPU，程序890s、单Cargo至多885s。
程序预算包含前置检查已消耗时间；子命令还受剩余程序预算约束，不能把各时间相加扩张外层预算。
只编译这两个新bin，不执行 cargo test/nextest/原tests。目标binary必须在本次之前不存在，不接受旧binary替代本次构建。
实际Cargo前后核原Native HEAD/clean tracked status、18关键文件/原锁、外部两份lock和原源码；保存每条实际命令、EOF、bytes、SHA和资源。
所有owned产物合计采用原6GiB采样停止/8GiB最终准入、8GiB单文件限制；不是内核目录quota。guard记录实际采样间隙，预算触发即停，不能清理旧失败以重试。

## 完成编译的外层收尾

build RESULT只写 compile_receipt_pending_outer_h；它不等于完成编译的最终receipt。
根取得该build真实H exit0、complete/durable/confirmed、双EOF并核RESULT成功后，才可写 SEAL_AUTHORIZATION_<stage>.json：
schema=hepta.native-build-readback.seal-authorization.v1、parent_authorized=true、stage、source_manifest_sha256、published_source_commits、
actual_outer_h=同一白名单H投影、actual_executable_and_args=[/usr/bin/python3,-B,<本包/source/build.py>,stage]、build_result={path,bytes,sha256}。
唯一seal请求只读回既有日志/二进制/源/锁并写 COMPILE_RECEIPT_<stage>.json，不编译或运行Native。30s/256MiB/100%CPU。
receipt继续符合原 harness v1字段：原harness manifest383987…、原PREPARED e7eb6a…、Native ca4bf…、toolchain1.96.0；另独立绑定本控制器manifest和实际H。

## 固定六输入 readback

源码使用原prepared六个stdin和BINDING原字节，原 bridge_io.py 的 target_readback/state_readback 实际核验函数不改。
本控制器不运行原 run_readback.py；独立流式子进程收集器在读取过程中对stdout/stderr各截到128KiB并立即开始终止，避免事后才限制capture内存。
stdin从已核定的只读普通文件fd提供；每例上限10s，阶段程序90s/H120s/512MiB/100%CPU。全阶段最多6个Native子进程。
子进程新session；异常/超限/时间耗尽后TERM、2秒后KILL、最多5秒排空。未见双EOF或被截断不能接受。与借用 v6 进程函数的相关差异在 SOURCE_BINDINGS记录。
首个案例失败后，后续案例全部not_run_due_prior_failure；部分成功保留，未完成与全部失败不混淆。子命令异常未形成结果时保留requested_outcome_pending，不假称没有启动。
core实际检查constructor/digest/entry words及声明的零reward终端probe；state检查真实state/action ID和初始owner。不运行owner.choose，不重新求解值表。
只有该阶段六例全部匹配、原件/锁/二进制事后不变、阶段RESULT成功且外层H完整确认，才能声称这些固定输入的API互操作通过。
Native一般F64误差、完整图真实model、全局selector、实际多模态backend、一般递归NDU仍保持未验证。

## 不可重放

每个 build、seal、readback都有独立固定key。失败保留原目录与原记录；UNKNOWN只读同一job，不换key/target/版本/缓存重试。
只在根分别审阅发布并授权该阶段后执行；编译成功不会自动发起readback或另一stage。

## v3 命令最终 deadline 门

原 v2 的 selector 循环只在循环头核 deadline；最后一次 EOF/poll/wait 及流收尾可能跨过命令截止点。这是源码契约缺口，本交付没有声称旧阶段实际发生过这种超时。
本版固定借用 v6 bounded_process.final_command_check；普通 build/Git 命令由 v6 command 调用，Native 固定 stdin 控制器由同一 v6 command 主体导出，也调用同一 helper。无另一个较弱的超时实现。
helper 在 child wait 结束、两个流关闭/fsync、流字节身份读取后，以同一最后单调时点核 command 和 program deadline，两个时间差都必须严格小于各自上限，且 guard.check 无异常；等于也拒绝。final_postcondition 记录真实时点/两 deadline/guard_error/判定，实际 returncode 保留。
已有首个 stop_reason 不被新结果覆盖；timed_out 可同时反映最终截止点失败。elapsed_seconds 截至这个最后核验；随后 RESULT 写入属于阶段费用。额外检查 0 子进程、0 扫描，父 CPU/阶段 wall 照实计费。
metadata receipt、Git、Cargo build、seal 与 Native 消费处均显式要求 final_postcondition.passed=true 且 timed_out=false。原 300/900 s 构建、每 Native case 10 s、readback 程序 90 s / H 120 s 均不变；不能以阶段预算掩盖单 case 10 s。
沿用已修 v2 的 OWNER 持有至结果 fsync/summary flush、首个异常和已创建目录失败记录边界；core 六个、state_id 六个现有 prepared case 不改。
唯一新 admission 根是 v6，manifest a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b。继承 88,000 文件 profile，目录 50,000、6/8 GiB 及全部原时间/RAM/CPU界限不变；该 metadata 文件 profile 不证明后续编译必成功。
v5 state metadata 的真实 FILE_COUNT_LIMIT 失败仍保留，不能作为 v6 成功准入。当前 v6 metadata 已实际完成，builder 仍 0 build、0 Native、0 旧 tests；必须根发布本新源、独立审查 v6 三阶段真实回执，再单独授权对应 build/readback。

## v4 阶段最后收尾门

Guard.scan 只在入口 check，因此最后一遍目录扫描本身可能跨过程序截止点。v4 不修改已冻结的 v6 Guard，而在 build/readback 最终 scan 返回后立刻 guard.check；该检查位于现有异常捕获区，失败会写入非成功 RESULT。
随后 RESULT 已写入、flush/fsync 完成，stdout 摘要 flush 完成以后，若原拟返回 0，再调用同一阶段 guard.check。它失败则 RuntimeError 经过现有 OWNER finally 释放锁后向外传播，实际进程/H 非零；此前可能写着 succeeded=true 的 RESULT 和 stdout 均保持原件，不能被当作终态成功。
所有后继已要求实际 H exit0/complete/durable/confirmed/双EOF；因此这种 post-report 失败不会被 seal、readback 或下一 build 准入。没有写回旧 RESULT 为假装另一种历史，也没有提高阶段 90/290/890 秒或外层 120/300/900 秒。
这两个 check 只读同一个单调时间与阶段 guard，额外 child=0、额外 scan=0。首个 scan 后失败用既有 failure/traceback；post-report 失败的真实 traceback 在 stderr，实际 H 是最终完成条件。byte-only seal 的 H30s 合同不变。
原 v6 metadata 三阶段实际耗时分别 8.9678/0.5733/8.7845 秒；没有据静态缺口宣布其实际超时，也没有重跑它们。本版只做 AST 与字节核对，不运行合成超时实验、Cargo、Native 或旧 tests。
