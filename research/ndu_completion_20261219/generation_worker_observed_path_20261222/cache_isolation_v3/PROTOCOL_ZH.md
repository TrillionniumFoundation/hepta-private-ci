# rules_rust 六名称隔离 r3：固定后继合同

## 1. 当前证据与本次边界

本包只准备源，不执行修复。v10 实际仍是 H1、0 commands、0 cases；不能据 r2 修复成功把 v10 或原 40 项写为通过。新 AUTH、请求、H 及修复结果均由 Root 单独生成。
固定父是已经执行成功的 r2 `isolate_cache.py`，Git blob `a277a941a766cb851db3efc025aaf03d9120388c`，26214 B，SHA256 `cda62d8c45fc6d835643795794f11cbd90182003aed9efd660c8ac0e900267b1`。
正常分支父来源为 `4d9002a997a8c15dd2d6b1506bceedcfc9fd2a2b` 下 `research/ndu_completion_20261219/generation_worker_observed_path_20261222/cache_isolation_v2/isolate_cache.py`。本次已全文重新取得，逐字相同。

| 已完成来源 | 固定 commit | 完整原件 |
|---|---|---|
| r2 crossterm 隔离 | 7f3002bc4ed32df707782f8e9a9bea9319727ce0 | RESULT 38830 B / c45c03ad09c8c71d658bc9f64b448e3ad44f21d67e03db8b173a389a601dedf2 |
| v10 第六 pair 准入失败 | 0d1e29c9360b1033496d270f18572f93ab0ef9d7 | RESULT 252508 B / 9da44320571710efb9bbda99f28a5383c9d3a40877cc0bab37a46ccaf0e75e91 |
| 3 caches × 10 pairs 只读观察 | 4cc060db831df4997b40011fc9c896f05f95623c | OBSERVATION 31505 B / f728d0536cd12b011dc466f04b184a30ff0e2fb63f7c0b842636cf655ba77e4a |

v10 首错为 `exact_two_owned_names_same_regular_inode`，其 cleanup 中的 `cache_first_pass_must_be_complete` 原样保留；5 个此前 pair 通过，第六 rules_rust pack 在读 payload 前拒绝。r2 的 `admitted=true/after_complete=true` 不为其余 pack 作证明。
新只读观察的 60 个名称两次 metadata 相同，27 对满足原 metadata 门，3 对 rules pack 不满足。该观察没有读取全部 pack 内容。另一个完整 SHA 工具原件只覆盖 A 的 rules primary，670 B / `8aa82e66a8397251fd73706cbd7322d176d52f103994bba9c875a2c53e1d9942`；脚本实际执行时仍会独立完整读取原 inode 与三份新副本。
六名称共享 stamp 为 `[66306,57965159,33152,1000,1000,17,41746216,1798190243717268902,1798206266629273483]`。PLAN 把各整数写成十进制字符串，原 OBSERVATION 字节原样保存，运行时 Python 整数比较不经过 binary64 舍入。

## 2. 仅操作这六个已知名称

三个根按原顺序分别为：

- `/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/execution_assets_v1/cargo_home`
- `/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home`
- `/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/dependency_run_v1/cargo_home`

每根中的 primary 为 `git/db/rules_rust-7226a686fb7656c8/objects/pack/pack-731c0e9ba3ffb28fc68a6a7eb741e3c837885b07.pack`；
alias 为 `git/checkouts/rules_rust-7226a686fb7656c8/b56cbaa/.git/objects/pack/pack-731c0e9ba3ffb28fc68a6a7eb741e3c837885b07.pack`。
payload 固定为 41746216 B / SHA256 `e984cecea946c99e347e59f5d105bdf6d9ba1de23e67e97560fdc427ca676558`。新私有阶段目录是每根下的 `.ndu_pack_isolation_282018167c22_v3_rules_rust`。
旧 crossterm 名称没有出现在任何 namespace mutation 参数中；新只读观察的六条 crossterm metadata 还须与 r2 完整 RESULT 的最终记录逐条一致。其它 27 对只用于此次历史输入一致性检查，本脚本不会再次修复或重新验证其全部实时内容。

## 3. 未改变的隔离状态机

先核当前六名称与固定 stamp 完全相同，再以只读、NOFOLLOW、NOATIME 打开原 pack。完整读、精确 EOF、原 metadata 和空 xattr 门成立后，创建三份独立 0600 payload；每份完整 SHA 相同。
原 namespace 顺序保持：journal intent 和 fsync → 原名称 rename 到私有备份 → 新 inode link 到原名称 → 两名称安装完成后删除新 staging link。三组全部安装后才 unlink 六个已知旧备份，最后删除空 stage。
原 inode 内容从不写入。其 nlink 门依次从 17 减至 11；ctime/nlink 的变化是这六次 unlink 的明确共享 metadata 效应。未知的其余 11 个别名不搜索、不重命名、不删除，其原 inode 内容仍逐末完整校验。
每次 mutation 的旧 inode/目录/新名称检查、journal 顺序、fsync、部分失败记录、FD 关闭以及最终 canonical parent 重开均沿父源逐字不变。没有自动 rollback、重试、继续旧半成品或新 Owner。
失败若已产生 stage/备份，则按原 journal 保留现场。新 create-only 输出名和阶段名会拒绝重复运行；Root 必须先核原失败后另定后继，不能以同 key 自动重放。
上述是已知名称上的稳定观测和固定内容快照，不是原子 CAS 或全机无写者证明。即使六名称当前稳定，未知 alias 仍可能被其他主体操作；任一已观测身份/链接变化会触发现有拒绝。AUTH 的 external_writer_exclusion 必须为 null。

## 4. 明确增加的有限 I/O 帽

原 payload 从 30241817 B 增至 41746216 B，直接沿用原 work 96 MiB 写帽或 work 448 次读帽会误拒正常路径。此次只修改必要的有限 I/O 额度及其公开计划。

| 项目 | r2 | r3 |
|---|---:|---:|
| 总读取预约 | 384 MiB | 512 MiB |
| work 读取预约 | 352 MiB | 480 MiB |
| 总写入预约 | 128 MiB | 160 MiB |
| work 写入预约 | 96 MiB | 128 MiB |
| 总 read calls | 512 | 640 |
| work read calls | 448 | 576 |

原 H 120 s、work 90 s、final 110 s、RSS 256 MiB、CPU 100、1 MiB chunk 保持。opens/write calls/metadata/namespace/fsync、journal 1 MiB、RESULT 1 MiB、MANIFEST 64 KiB 也保持原硬帽。
原 pack 的 11 次完整读取分别是 initial old 1、copy old 3、staged new 3、final new 3、final old 1：数据共 459208376 B，另预约 11 个 EOF 字节；按完整 chunk 返回共 451 次 pread。
10 个固定输入各做两遍；含其有限最大尺寸及三个输出完整读回，正常完整返回的总预约上界为 477398666 B / 511 次 read。work 正常上界为 467222181 B / 478 次 read。
三份新物理副本共 125238648 B；所有完整写返回时，加上 journal/RESULT/MANIFEST 上界，总请求写至多 127401336 B。stage/backup 的 7 个 payload 名称峰值合计 292223512 B，但备份仍是原 inode 的硬链接；实际新副本仍仅 3B。
短读或部分写可能使预约次数/重试字节增加，原 charge 在每次 syscall 前计数并拒绝超帽。上面的正常算术不是对任意文件系统进度的完成保证；原时间门和 H 仍可使此次修复失败。
新空间门保持原形式 `3*B+8MiB`，即 133627256 B。全部上界、输入大小和保留尾部余量见 BUDGET.json。

## 5. 源、实际输入及请求

运行源仍为两个固定文件：source_v3/isolate_cache.py、source_v3/PLAN.json；SOURCE_FREEZE 精确绑定它们。新只读 evidence_v3 下仅复制已发表的 OBSERVATION.json 与 RULES_PACK_FULL_SHA_INFO.json 两个完整原件。MATERIALIZATION_MAP 共有 5 个明确新文件，旧结果和 Python 仅读。
AUTH_v3 必须由 Root 填入其当前已知任务完整终态清单、源的正常分支发表身份、SOURCE_FREEZE pin 和共享 metadata 效应确认；至少包括 r2 H0、v10 H1、60-name 观察 H0 的固定 job/digest/exit。它不声称排除了未知外部 writer。
REQUEST_TEMPLATE 只给固定 Python、-I -S -B、cwd、argv、原资源帽与终态门；AUTH 的实际 SHA 和 source_publication 留待 Root。所有新实际 H/result 字段保持 null。
SOURCE_FREEZE SHA256 为 `eb61b1f132e698a26702b87cfbd06d3979291a23d4b715072ca224280311d617`。运行成功须由完整 H0 和三个实际输出共同核收；本次源审、原 r2 成功或只读 H0 均不能替代它。
新源 554 行，支持 patch 为 7 hunks +86/−31；已正反零模糊重构。发表时先复用正常分支的 499 行父文件建立独立新路径，再用该 117 行增删补丁更新；不把完整 554 行当作单次不足 500 行的新建文件。
本轮仅纯 JS 文本/JSON/整数核算、Git 只读及不可变 blob 全文回读；未运行 Python/import/AST、候选 repair、H、模型、Cargo 或写宿主/ref。
