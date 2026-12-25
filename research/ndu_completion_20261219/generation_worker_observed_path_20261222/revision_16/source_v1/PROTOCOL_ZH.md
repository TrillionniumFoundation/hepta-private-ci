# v16：保留串行编译参数的 8 GiB 原40项后继

## 本次授权与固定父

Root 是唯一宿主、H 与正常 Git ref 写入者。本包仅提供完整源码、精确父差分和一个待 Root 填实际 AUTH 摘要的请求；没有自动重试。新根为 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16，源目录 source_v1、输出 validation_run_v1、实际授权 transport_v1/BUILD_AUTH.json 均 create-only，不能覆盖旧轮。

父源索引 de814a774cc7c1d5dfa3a07e5ee31cdbdfd0e585，正常发布 27a0f4f8856eab4848b2bfb3e16cf75b840c0cf5。v15 实际负结果固定发布 0dd5f6a946e04bcb8c2742ed9db13a82039739cb：H 1a2aed8650a-d253-29549，exit−15/cancelled=true，135625 ms；同 unit/invocation 的五条 journal 记录 oom-kill、4294967296 B 峰值、swap0。串行 Cargo 仍触顶，具体被杀 crate 未知。v14 的独立 4 GiB OOM 及全部更早失败均保留。

v15 十个原始输出总 3370871 B；只有原六 profile 测试有完整成功回执。worker 编译仅有 1380 条 partial JSONL（1174 artifact、104 build-script、102 warning），无 build-finished、编译 receipt、producer RESULT/MF。原 H 终态不证明所有编译进程组不存在。新轮从零统计原40项，不能把旧六项拼入。

## 唯一资源上限变更

| 合同 | v16 |
|---|---:|
| H memory_max_bytes | 8589934592（8 GiB；父为 4294967296） |
| CPU quota | 200% |
| H / work / final | 1800 / 1680 / 1760 s |
| 两 Cargo 共享剩余期限 | 最多 1500 s，仍受 work deadline |
| 完整磁盘 aggregate / active / minimum free | 20 / 12 / 12 GiB |
| Python read / write | 8 / 1 GiB |
| 累计 metadata / output / output count | 8 MiB / 1 GiB / 256 |
| bootstrap | 65 次、4 MiB |
| 完整磁盘采样尝试 | 600 |

除 H 内存外原所有数值上限保持；新增来源读取和保留根均计入原总帽。8 GiB 是显式有限新合同，不是足够内存或成功的证明。Root 的可用内存读数是瞬时快照，不是全机保留。原 ci-test 的 debug=limited、strip=debuginfo、inherits=test、opt-level=0 不变；没有 package override 或新 rustflags。

两条 live Cargo argv 全字节保持 -j1、offline、locked、ci-test、目标和 default features。原40项/10命令及全部 case 名称/过滤不改，worker_checks.py 完整复用；旧 v13/v14 保存 argv 的 -j2 不改写。

## 当前源与运行库绑定

Root 完整核收 64 个源文件（63 payload 加 SOURCE_FREEZE）后，按 BUILD_AUTH.template.json 只填写 source_freeze_sha256，保存实际 AUTH 并把其完整摘要放入请求。实际 AUTH、freeze、SOURCE、RUN_ROOT、output、HOST_RUNTIME_EPOCH.new_root 必须同为 v16。freeze 和 AUTH 的 memory_max_bytes 均由主入口严格核为 8589934592；真正 cgroup 限额来自 Root 的同值 H 请求，源码记录本身不冒充系统实测。

97 项当前 compiler profile、原六件 epoch 证据及历史 actual_parent 都保持；首尾完整 profile 仍须相等。source_identities 总 158 项，其中 64 个当前源/封存件及 94 个外部原件；bootstrap 仍先读65件再导入。未把同字节来源复用当成 current-root 语义一致的替代。

新增 retained_v15_oom 与外部清单读取十件完整原文件。before/after 各一次，保留真实 pin/metadata、partial/first_error；三个未产物必须仍缺省。每份摘要上限仍16384 B，不把3.37 MB日志重复嵌入RESULT。原始整文件已经保存在固定正常发布及原 native 路径。

## Warm checkout 与旧证据保护

活动编译域仍是 v6 的 checkout_v1、dependency_run_v1/cargo_home 和 target_v1；新 v16 只拥有本轮源/日志/结果。原已安装 MODULES、6810 B observed_path_tests 宏、18646 B audio fixture 仅读。保存 manifest 固定 10461 文件、110392201 B；当前宿主完整 tree_identities、源码/缓存首末身份仍须通过。

零依赖下载、零新 checkout/cache/target copy、零宏/fixture/缓存隔离重放。r2/r3 仅复核真实成功前件与当前六名字，不能改修复根或扩大 alias 白名单。原40/10不包含 encoder8、thin4、Native 数值 provider 或模型推理。

完整磁盘计量从17域增至18域：新增保留 v15，活动域 warm_v6 和 new_v16，原资产与其它保留根不删。只读进程观测从16 unit/15 root 增至17/16，加入精确 v15 unit/root；原权限未知、非原子采样和历史 group_absent=false 均保留。匹配到相关活动进程则原门拒绝；不读 env、不给不明 PID 发信号、不声称全机无 writer。

## 原40/10与成功标准

原 Owner 顺序不变：6 profile；真实 worker-host default-feature lib+generation_execution no-run；4 rustc borrow；4 runtime；3 memory；23 audio 的 list/run，共10命令40项。compile/runtime/borrow/memory/audio 的原时间、stdout/stderr、wait、ECHILD、EOF、实际退出码、产物身份和 final readback 门不变。不能以 zero-match/skipped 或其它 artifact 替代完整名称。

只有本轮原40项全部真实通过、10命令完成、全部 source/profile/tree/cache/授权/磁盘/cleanup 收尾合格，才能报告本轮 passed。出现任何拒绝、超帽、OOM、取消或收尾失败都保留真实部分数据和首错；不回写旧结果、不自动第二次 H、不预填成功。即使通过，也只是此固定 Rust/文件资格，不是 physical MAC、decoder 或全策略 law。

## 新增成本与有限性

v15 十件每轮 3370871 B，经两次 source 身份读取和两次 retained helper，共新增13483484 B、40次完整文件读取、正常76次 read_block（含EOF）；短读按原计数、失败保留。没有新增整棵 checkout 扫描。新的 source/AUTH 元数据实际字节由最终 map/request 列出；原单件1 MiB读取与4 MiB bootstrap帽不变，最大既有 payload 845871 B。

本包 actual_H、actual_Cargo、actual_tests 均为 null。内存请求上调不隐含编译成功、优化正确、真实模型已接或任何历史失败被重新分类。
