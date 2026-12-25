# Worker v11：已完成 rules_rust 隔离的最小消费接线

状态：仅源码。r3 的真实 H0 已读取；v11 的 Cargo、40 项资格与终态尚未执行。作者无 H、宿主写入或 Git ref 修改。

## 固定父与实际缺口

父索引为 21e6112cbde015857c776367132d001a4d5ad1b8，完整 freeze 为 23,046 B / ea27793e722cb94ca9de8e99e0b28c35846adbd9619dc58337b0e7e955d7c19d。
v10 实际 H 1a2add19e00-d253-27838 在 admission 的第六 rules_rust pack 对触发 exact_two_owned_names_same_regular_inode；0 命令、0 案例，宏尚未应用。完整 RESULT/MF 发布于 0d1e29c9360b1033496d270f18572f93ab0ef9d7，原失败不改写。

r3 实际 H 1a2adec04af-d253-27b47 / fae9a065696ca5871a1e61e19608dff1588a26e7cd2b302ac538533f5e281eee 为整数退出 0、完整/持久/终态确认、427/0 双 EOF。
三输出发布于 fc08f47f50ba53a861d96fb34e7895c53059ad01。AUTH 内 source_publication 为 6fb484173dd9c149f4b3ee0ac120551622605b51；AUTH 自身发表提交 b0067dfdea3b2b49fb2368a8ab37467aaa8215a3 单独保留。
作者完整读取三输出与 AUTH，逐项核 62 journal 与 30 intent/done、10 输入首末 pin/metadata、三新 inode 34019637/58636583/40783680 各两个链接、旧 inode 57965159 的 17→11 变化。
这不是 worker40 资格，也不证明其它 11 个未知别名或全局无 writer。

## 八源精确差分

- cache_repair_epoch.py 增加独立 retained_v10 与 rules_repair 消费；原 r2/v9 消费保留。
- current_six 仅增加默认 payload 参数。原 r2 仍使用原 crossterm payload；r3 显式传 rules payload，逐六名字记录当前 metadata/xattrs，再判断全部匹配。
- worker_build.py 在原 admission 中接 r3，原收尾重新读取；首次首错与后续 cleanup 分开保留。
- byte_inputs/run_stage/worker_inputs 仅切新源码或输出根至 v11。warm checkout/cache/target 仍为原 v6。
- compile_resources.py 额外要求 r3 已准入，并使用 v11 私有暂存名；MODULES 仍仅只读核验。
- worker_disk.py 只增加 retained_failed_v10，修正当前域标签；r2/r3 共同顶层 repair 根仍只计一次。
- worker_proc_observation.py 增加 v10 与 r3 两个精确 unit，以及 v10 根；其 PID/读取/时间帽及 unknown cwd 语义不改。

完整 8 文件 21 hunks，+207/−21。原 actual_parent 函数、原 40 用例调用块、10 命令及默认 features/lock 全字节相同。
原 native observed_path_tests.rs 仍为 6,776 B / e2ea5a4f9d9de3b6414240b12478db81bc8f73ff75cbff2d4efdbaa1e29a8fa2。
源码候选为 6,810 B / e59078f53ce239d8d9ad4ea12f1fbca636ce3584c3c94ac2685bd9a07fdfea87；v11 才执行原唯一 +34 字节备份、暂存、替换、目录同步与全读回。
全树仍从 10,461 / 110,391,893 B 变为 10,461 / 110,391,927 B；不能把已物化 wrapper 源件误称 warm 原生文件已修。

## 证据与边界

新准入固定读 v10 的 RESULT/MF、此前完整 60 名观察及唯一 primary 的完整 SHA 记录，合计 284,802 B/次。
另读 r3 的 RESULT/JOURNAL/MF、AUTH、SOURCE_FREEZE、两原源码，合计 110,730 B/次。
两轮共 22 次整文件读取、791,064 返回字节，另有每次 EOF 预约，全部计入原 bio.IO。r3 的 10 个 producer 输入精确 pin/metadata 首末链与 v10/r2/观察接线完整核验。
r2 两轮原消费、全部原 owned-cache/full-cache/nlink 门照常执行；新代码不制造新缓存、不重复隔离、不新增 whitelist。
首末 current 六名字检查分别对 r2 与 r3 做两轮；即便全部通过也只陈述这些当前观察，不重写历史 group_absent=false。

原 62 payload、freeze、原 Owner 共 64 bootstrap 读，原静态 source identities 121。新增 r3/v10 原件由上述专属两轮读取，不冒称已进入旧 121 清单。
新磁盘范围是 13 根：原 assets 1、保留 10（包括一次 repair 顶层与新 v10）、活动 2（warm v6 与新 v11）。
20 GiB aggregate / 12 GiB active / 12 GiB free、600 扫描、H 1800 s / work 1680 s / final 1760 s / shared Cargo 1500 s、4 GiB / CPU200 全部保持。
metadata 8 MiB、读取 8 GiB/200000 次、写入与输出各 1 GiB、输出 256 文件等原帽保持；超帽或首末变化仍失败。
结果输出根准确为新 v11/validation_run_v1。父索引旧 build_run_v1 描述错误作为历史保留，不被用于新请求。

## 剩余实际准入

最终 freeze/map/BUILD_AUTH 必须精确接这八源及全部复用文件；本首片不能单独派发。
v11 的 40 项必须全部本次实际完成，所有命令、流、wait/ECHILD/group_absent 与完整收尾门仍独立验收。
不纳入 encoder8、thin4、真实模型权重或物理 MAC/decoder/full law；不复跑历史 repair、cadence、finish 等资格。
