# 独立离线 metadata / lock 准入监督器 v6

当前为 source-only：不运行本监督器、Landlock probe、cache copy、Cargo、Rust 或旧 tests。根发布 source manifest 并逐阶段授权后才能执行 REQUESTS.json 中对应唯一请求。

## 已固定来源与工作根

固定 Native commit ca4bf923d0be4ce3679f4a067134b1d0a81513c3。原 harness 根、PREPARED、获取 RESULT 和实际 H receipts 的完整路径、字节与 SHA 全部在 CONFIG.json。
PREPARED SHA e7eb6a9475552bc2a10e1f39531e2b926db9bd560c15858f573fc1ba734313c8；原 source manifest SHA 383987aadba7d26b2745f6de7f79d3fb174b553f0194a68bbcd1389fc2929e2d。
工作根唯一为本目录 execution_v1；原 prepared_v1、Native checkout、原 Cargo.lock、原 Rust tests 和其他 Cargo caches 均只读。
prepare_owned 将原 harness 源码、source manifest、全部 prepared 原件按字节复制到 execution_v1/harness。cache 只复制压缩固定清单列出的 2511 个实际普通文件：1305 archives、对应 sparse index 和 5 个 Git db 的文件；不扫描复制 registry/src 或 git/checkouts。
不复制 CARGO_HOME 顶层 credentials、config、bin、现有全局缓存数据库或包锁；不下载、安装工具链或联网补依赖。已有 archive/Git db 的本地源码恢复只允许由后续获授权的离线 metadata 在独占 root 内完成。每个普通源文件复制前后核 stat 身份，最多 256 MiB；每类复制累计 2 GiB、30000 文件。
缓存输入由实际完整 SHA 固定；仅普通文件，manifest 内 relative path 不得绝对化或包含 ..。每个目标复制后实际重新读回 SHA；源变化、目标不符、特殊文件或预算不足皆保留失败。CACHE_PROGRESS.jsonl 每文件 reserve/complete 都 fsync；失败另保存 completed meter 和 partial target bytes。

v6 唯一 cache 来源是已成功复制且再次全量只读核验的 v2 execution_v1/cargo_home；2511 个文件条目、内容、mode、包版本均不改变。
新的压缩输入清单仅更换 source_root 并记录旧 pin 和实际副本核验依据；不回退到已缺失的共享源，不扫描替代缓存。历史失败见 V4_CHANGE_ZH.md。

## 内容写保护与其界限

监督器先创建自己的排他日志目录和 OWNER flock，再要求 Linux x86_64 Landlock ABI >=4 与 no_new_privs 成功，才可 copy 或调用 Cargo。
目录规则只允许 execution_v1 内写文件、创建、删除、重命名、跨目录引用和 truncate；原 checkout 与共享缓存处于只读内容范围。
延续 v5，仅对实际核验的 /dev/null 字符设备对象增加 LANDLOCK_ACCESS_FS_WRITE_FILE（位 1，数值 2）。该权限在 v5 明确新增，v6 原样保留；不得声称相对 v4 的写权限完全未变。它不允许写 /dev 目录或任何其他路径，不授予额外 truncate/create/remove/refer 权限。
规则同时禁止 TCP connect/bind；Cargo 另外固定 --offline 与 CARGO_NET_OFFLINE=true。ABI、prctl 或 restrict_self 失败立即保留 blocked，不使用无隔离回退。
常数及 packed struct 已只读核对实际 ROG /usr/include/linux/landlock.h、asm/unistd_64.h、linux/prctl.h，身份见 SOURCE_BINDINGS。
Landlock 不处理 chmod/chown/setxattr/utime 等元数据操作；本协议没有对原件执行这些调用。此边界不冒充完整只读 mount。
原 Native 关键文件 SHA/Git blob/mode/mtime 与原锁在前后核对；metadata 前后还有 actual HEAD 与 clean tracked status。没有后验核对的失败阶段不能宣称源未变验证已通过。

## 三个独立且不自动重放的阶段

prepare_owned：程序 80 秒 / H 90 秒 / 512 MiB / 100% CPU，仅独立字节复制与来源核验。首次独占创建 execution_v1。
core_metadata：程序 85 秒 / H 90 秒 / 1 GiB / 100% CPU；要求 prepare_owned 成功及根相应授权。
state_id_metadata：同一 metadata 预算，但额外要求 core_metadata 成功；没有 root 授权不会自动执行。
每个 metadata 命令最多 65 秒，锁准入最多 5 秒；原件与工具核验、Git 前后检查及收尾共用程序总预算，不能把子时限简单相加扩大总预算。
实际 Cargo 使用已固定 SHA 的 Rust 1.96.0 绝对 cargo/rustc 二进制，避免 rustup 安装行为；此为原 BUILD_PROTOCOL 的工具入口具体化，不改变依赖或版本。
命令固定 cargo metadata --offline --format-version=1 --manifest-path <execution_v1/harness/prepared_v1/<stage>/Cargo.toml>。
CARGO_HOME、CARGO_TARGET_DIR、TMPDIR/TMP/TEMP 均进入独占 execution_v1；cwd 为其 harness/prepared_v1，以使用已复制的原 .cargo/config.toml。HOME 不重定义。
禁用继承的 RUSTC_WRAPPER、RUSTC_WORKSPACE_WRAPPER、RUSTFLAGS 与 CARGO_ENCODED_RUSTFLAGS；完整显式覆盖环境与实际 argv/cwd 均落盘。
metadata 可调用编译器版本/target 查询；不执行 cargo build/test，不运行旧 Rust tests、Native harness、模型或 interval 算法。
metadata 退出 0、完整原始双 EOF 且 JSON workspace_root/target_directory 正确后，运行复制且未修改的原 verify_lock.py。
只允许相对原 Native 锁新增对应 0.1.0 harness root；其余 (name,version,source,checksum) 必须属于原锁，LOCK_ADMISSION 与实际外部 manifest/lock 身份绑定。
准入只证明锁描述符一致与 metadata 可离线完成，不证明编译成功、每份 cache 源码的供应链真实性或实际 Native 互操作。

stdin 继续使用父进程已打开的 /dev/null 只读 fd；Popen 返回后关闭父 fd。v4 已真实启动 Git，但 Git 内部 O_RDWR 打开 /dev/null 返回权限错误，具体原件保留在 V5_CHANGE_ZH.md。
新增例外先要求 realpath(strict=True) 正好为 /dev/null，lstat 不是符号链接，再以 O_PATH|O_NOFOLLOW|O_CLOEXEC 打开；fstat 必须 S_ISCHR 且 st_rdev=makedev(1,3)，前后 lstat 的设备、inode、mode、rdev 必须与持有 fd 相同。
Landlock 规则绑定这个已持有 fd 的对象，只授予 WRITE_FILE；fd 保持至 restrict_self 完成或失败后再关闭。任何核验或加规则失败均终止本阶段，绝不扩大到 /dev 或回退至无隔离执行。
新增 device exception 的实际身份与权限将进入 RESULT.evidence.isolation.write_exceptions；source-only 不把这份预设当作已执行结果。v6 的 isolate.py、owned_copy.py、supervisor.py 逐字等于 v5；bounded_process.py 的两项变化见 V6_CHANGE_ZH.md。此修正不保证 Git/Cargo 后续其他操作兼容，新的实际失败仍保留。

## 产物与终态

所有新产物合计最终准入上限 8 GiB；运行中采样到 6 GiB 即停止，保留 2 GiB 余量，继承 RLIMIT_FSIZE 单文件最多 8 GiB。
这是实际采样目录 apparent bytes、单文件限制与最终准入，不是内核总目录 quota；采样间隔实测记录，不虚构严格最大写入速率或零超调。
文件数采样限额由 50,000 改为 88,000；目录数仍为 50,000。依据是 1,305 个固定 archive 的完整成员清单及 RESOURCE_PROFILE.json 明示余量，不能据此保证 metadata 或 build 成功。
stdout+stderr 每命令合计最多保存 64 MiB。超限立即记录截断并终止进程组，不得视为完整输出或成功。
超时/预算/异常时 TERM，2 秒后 KILL，最多再读至 5 秒排空界限；未观察到两个 EOF 时完整标志为 false。每个命令保存 RESERVATION、raw stdout/stderr、actual returncode、seen/stored bytes、SHA、EOF 与费用。
每个命令在 child wait、流关闭/fsync、流身份读取之后、成功判定之前，统一调用 final_command_check；同一最终单调时点必须严格早于命令及程序截止点，并且 guard.check 无异常。等于截止点也拒绝。final_postcondition 保存两 deadline、实测时点、guard_error、passed；timed_out 与原 returncode 分开。原先已有 stop_reason 优先保留，追加超时信息不抹掉首个失败。
命令 elapsed_seconds 覆盖从启动计时至该最终检查；随后 RESULT 写入计入阶段费用，不声称它已在命令内完成。此处不新增子进程、扫描或权限。
每个阶段独占写 RESULT；异常保留首个真实 type/message/traceback。H 层仍须 root 另取真实终态、stdout/stderr 双 EOF，不能以监督器自己的布尔字段替代外部 receipt。
OWNER flock 防并发；各阶段已有日志目录不覆盖。UNKNOWN 保留原 job/key，禁止换 key、换缓存、联网或改依赖重试。

## 授权和后继

AUTHORIZATION_<stage>.json 必须包含 schema=hepta.native-offline-admission.authorization.v1、parent_authorized=true、stage、source_manifest_sha256、published_source_commits。
三份精确 H 请求在 REQUESTS.json，唯一 key 后缀 v6；当前全部 authorized=false。本交付不生成授权文件，也不重放 v1/v2/v3/v4/v5。授权 schema 格式继续使用 v1，实际新源码由本 v6 SOURCE_MANIFEST SHA 绑定。
后续 core 编译上限 300 秒/2 GiB/100% CPU，state_id 编译 900 秒/4 GiB/200% CPU，沿用原已发表预算；当前监督器没有 build/Native 分支，编译需根审阅后续独立控制源码与真实锁准入再授权。
