# Worker v14：取消后的同源原 40 项独立验证

本包只含固定源码。新 H、Cargo 与测试实际结果均为 null。Root 只在完整源、来源和请求审核后派发一次；作者不操作宿主、H、Git ref 或安装。原 v13 输出保持，不覆盖、不重放其 H，也不拼接其六项 PASS。

## 实际父和未知边界

固定正常提交 615c080ffea0aab1d4dbb81cc25e7b15e43f3e95 的 revision_13/actual_cancelled_v1 已完整读取。原 11 件共 3,387,508 B，所有原件及 7 个分片的 offset、完整 bytes/SHA 均核同。原 H 为 1a2ae7d222e-d253-28ba2，digest f968c372ce1de7c99baf1d40ee9ce4c6103877af1e11df4ac7fcda7a43b02f88；保存状态 exit -15、cancelled=true、timeout=false、complete/durable/terminal 与双 EOF 为真。

六个 profile 名称和独立原命令回执全部 PASS；该命令的 wait/ECHILD/group_absent/双 EOF 为真。后续编译 stdout 仅保存 1,380 条 JSONL：1,174 artifact、104 build-script、102 warning，没有 error/build-finished。没有 compile receipt、RESULT 或 OUTPUT_MANIFEST。取消发送者和编译子进程的最终 wait/EOF/group absence 均未获证明，不能用外层 H 终态替代。

完整保存树为 10,461 文件、110,392,201 B，树清单 1,782,434 B/SHA 9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48。与 v12 保存树全量比较只差已安装 fixture 的 274 B。该保存清单不是对下一运行时宿主状态的证明。

## 已安装树的最小接线

compose 继续绑定原 commit 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655、SOURCE_SELECTION、原 v6 全 10460/110331776 基树和原 catalog。构造完整期望 mapping 时只代入三件已安装来源：MODULES、6810 B observed_path_tests.rs、18646 B audio_text_completion_tests.rs。三件当前内容先各完整读取并核 pin，必须得到保存 v13 全树。

warm_state.admit 同父原字；compose 返回后立即执行当前宿主 tree_identities，之后才返回 worker_build。verify_installed 保留原来的第二次全树复读，完整匹配后在新输出保存 PATCHED_TREE_MANIFEST；全字节必须仍等于原保存树。不是只检查总数，也不是因历史安装记录而跳过当前读取。

三件源文件和整个 checkout 不由 v14 改写。不建立 fixture 临时文件或旧备份、不 rename、不重放宏、MODULES 添加或 r2/r3 cache 隔离。历史 AUDIO_OVERLAY 与旧 fixture payload 保持原义；单独 split.rs payload 原字复用，只用于已安装文件身份核验。

## 取消原件首末与失败费用

新增 retained_v13_cancelled 首末各读取全部 11 件原始 bytes，并核固定 pin/metadata。它严格消费 Root 已保存 H 投影以及三条原本缺失的终结路径；若缺失状态改变则拒绝旧前件。每次只保存至多 16 KiB 的文件身份和提取事实，不把 3.39 MB 原件嵌入新 RESULT。

原 v12 与更早失败、原六份 epoch 证据、r2/r3 的只读成功证据和当前六名、全部旧/暖 cache 身份门均保留。旧 group_absent=false、cwd 覆盖不全和未知别名不被本轮重新归类。没有全机无写者证明、自动重试或回滚。

新增十一原件：source_identities 首末各一次，专用取消证据首末各一次，共 44 次整文件读取、13,550,032 返回字节。正常完整块读取为 84 次 read_block，包括 44 次 EOF 检查；短读的额外实际调用仍受原累计门。compose 的一次保存树读取只是以同尺寸 v13 树替代原 v12 树，不另增加一个树 pass。

compile_resources 正常返回字节为 compose 1,954,349、verify 112,174,628、after 85,573，合计 114,214,550；其中含当前完整树 regular bytes 与保存/新树 manifest，7 B symlink readlink 单列。唯一 helper 写入是新输出树 JSON 1,782,434 B。其它原 source、cache、compiler、历史证据、全树末读与命令费用仍实际累计；上述局部数不是整任务完成或资源足够的保证。

## 当前路径、数量与资源

当前根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14；SOURCE 为 source_v1，OUTPUT 为 validation_run_v1，实际 AUTH 为 transport_v1/BUILD_AUTH.json。HOST_RUNTIME_EPOCH.new_root 是本轮新 payload 并等于 RUN_ROOT；旧 runtime 证据与当前完整 97 项 profile 比较不变。freeze/current_paths、AUTH、请求 cwd/argv 都独立逐字段相接，不用复用字节代替路径语义。

63 source payload 加 freeze 为 64 native；原 Owner 另读一次，bootstrap 65 次 / 4 MiB 不变。external 输入从 63 到 74，全 source 首末身份从 127 到 138。源码物化与原依赖物化分开；不复制新的 checkout/cache/target。

磁盘为完整 16 根：原 assets 一根，retained 十三根（v1–v5、v7–v13、共用 repair 根），active 为暖 v6 和新 v14。原 20 GiB aggregate、12 GiB active、12 GiB 最低空闲和 600 完整采样上限保持。首次完整当前采样建立 retained 基线，后续必须相同；采样不是原子配额或全局 writer 排除。

原两次 /proc 观察增加精确 v13 unit 与根，现为 15 units/14 roots；PID4096、entry8192、每次10秒不变。同 UID cwd 权限拒绝仍记 unknown；相关 exact cgroup 或已见旧根 cwd 仍拒绝，不提权、不读 env/cmdline、不 kill 无来源 PID。

| 项目 | 保留上限 |
| --- | ---: |
| H / work / final | 1800 / 1680 / 1760 秒 |
| 原两次 Cargo 共享 | 1500 秒 |
| RAM / CPU | 4 GiB / 200% |
| Python读取 / read_block调用 | 8 GiB / 200000 |
| Python总写 | 1 GiB |
| 累计 JSON / 总输出 / 文件 | 8 MiB / 1 GiB / 256 |
| bootstrap字节 / 次数 | 4 MiB / 65 |
| 全根 / active / 最低free | 20 GiB / 12 GiB / 12 GiB |
| 完整scan / 每根目录 / entries | 600 / 30000 / 100000 |

## 固定顺序和验收

1. Root 完整 create-only 物化 64 源文件并读回；仅填 AUTH 的 source_freeze_sha256，实际 AUTH bytes/SHA 由 Root 绑定请求。
2. 65 次 bootstrap 后 import；138 source 身份和所有当前路径门；完整 v13 取消证据与原失败/r2/r3准入。
3. 原 actual_parent、当前 epoch 两类身份、原 owned cache、有限 proc 和第一次完整 16 根扫描。
4. 暖 v6 原源码/受保护证据/2268 cache；compose 保存的已安装树；两次当前完整树门和新树 manifest。
5. 原六 profile；一次原 locked/offline/default worker Cargo no-run；原四 borrow、四 runtime、三 memory、23 audio。共 10 原 Owner 命令、40 当前例。
6. 原所有 source/runtime/cache/protected/tree/AUTH/artifact 首末门，以及新增 v13 十一原件完整首末和缺失状态比较。任何失败保留部分计数和首错。
7. 原 JSON snapshot、全字节回读、完整 output inventory/MF、最终严格全根扫描。晚期错误不被局部 PASS 覆盖。

原 env/Cargo/40 项执行块 3,382 B/SHA a744364319edd55efc918c7494f2c9ed8dda9794954a305e3226635566e7927f 与父逐字相同。30秒 borrow、60秒 runtime/memory、10秒 audio list、30秒 audio run 均受原剩余期限；integration/lib-test/rlib 身份分别核，23 audio 名称严格匹配。encoder8、thin4、Native per-step provider 不在本轮。

新成功必须是本轮整数 exit0、完整持久终态和双EOF、无timeout/cancel、40精确PASS、10闭合命令、全部原前后门和完整新输出。仍仅是固定 Rust/worker/文件协议资格，不是音频权重运行、physical MAC/decoder 证据或全模态训练完成。
