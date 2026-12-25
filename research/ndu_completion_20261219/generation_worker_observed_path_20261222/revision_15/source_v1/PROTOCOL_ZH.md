# Worker v15：同一真实 crate 的串行 Cargo 后继

状态：SOURCE ONLY。作者没有执行 H、Cargo、模型或候选源码，没有操作宿主和 Git ref。新 H、编译、40 项结果均为 null；Root 审完精确源与 AUTH 后最多派发一次新请求。v14 及更早原始记录不改。

## 1. 已发生的失败及证据边界

正常提交 96f08eb8e41982e34d567b293fdb1e94cecf1549 的 revision_14/actual_oom_v1 固定本次父事实。H 为 1a2aeb55947-d253-29212，digest c9ee7a47842ded3519533807aea6c70b8997de89a4771d15bf8c8c9587a508cc：exit -15、cancelled=true、timed_out=false、complete/durable/terminal 与两路 EOF 为真。程序 stdout/stderr 均为 0 字节。

同一个 user unit、同一个 invocation 的原 journal 五行明确记录 oom-kill、MEMORY_PEAK=4294967296、MEMORY_SWAP_PEAK=0。其原文 7552 B / SHA256 00d06692d02b7aa8509afba9c78462d6dec27516eb19edef51c380d05ec7db9b；invocation eeb7cdaa0d754e69a48503c5587fa489。此处有真实 OOM 记录；具体 signal sender 和编译子组最终 wait/ECHILD/absence 仍没有直接证据，不能由 H 终态补填。

v14 六个 explicit_profile_ 用例及独立命令回执实际通过。后续 Cargo 只保存 1380 条输出：1174 compiler-artifact、104 build-script、102 warning；没有 build-finished。缺失 RESULT.json、OUTPUT_MANIFEST.json 与 compile_real_worker_host.receipt.json。十件原始输出共 3370010 B；树清单与原 v13 相同，10461 文件 / 110392201 B。六个旧 PASS 不进入 v15 passed_cases，部分 artifact 不作为编译完成。

## 2. 唯一构建参数变化

两处 live argv 将 -j2 改为 -j1：

- worker_checks.profile_tests：原 codex-hepta-ndu --lib 的六个 explicit_profile_。
- worker_build.main：原 codex-hepta-infer-worker-host --test generation_execution --lib --no-run。

严格保留 --locked、--offline、ci-test、x86_64-unknown-linux-gnu、默认 features、测试过滤器、原 environment、Cargo.lock 与全部真实源码。worker_inputs 中 v13/v14 保存 argv 的 -j2 是历史事实，逐字保留。十个命令的名称/种类/顺序与四十个用例不变；两条 live argv 的 bytes 发生上述明确变化，所以不声称十条 argv 全部逐字未变。

-j1 限制 Cargo 并行任务；它不证明单个 rustc、linker 或 build-script 的内存低于 4 GiB，也不保证内部线程被串行化。总耗时可能增加；本包仍保留所有原时间和内存帽，不把 OOM 风险改为成功承诺。

## 3. 固定来源与最小历史接线

源码父为 3c6956d6c60504912cb10ead31bc87dd20c4e0d9 / revision_14；完整索引 a16eabfd1d7d9adf3adc75ec7de1486f337c0a29。七个 Python 后继 21 hunks，+139/-22，均已逐字正反重构。除两处 live -j 数字，变化只限新 root/schema、v14 原件首末准入、旧 root/unit 纳入以及准确数量。

retained_v14_oom 按固定十项清单读取原完整 bytes，先保存每个实际 pin/metadata 再比较；严格消费 Root 固定 H 与原 journal 来源投影，单独保留 signal sender 未直接观察。核六个原 profile 名称/完整回执/流摘要，核历史 -j2 argv、全部 1380 原行和原计数。原 v13 helper 不改；本轮 v14 树完整 bytes 与该已验证 v13 manifest pin 相同，因此不再新造一次树映射验证。

三项原缺失路径必须仍缺失。两次观察只能 before/after，后一遍不得重设基线；部分失败保留 active 路径和首错，后续关闭错误不能覆盖首错。每份摘要至多 16 KiB；原 3.37 MB 输出不重复嵌入新 RESULT。没有新增 repair、copy 或替代 owner。

compile_resources.py 保持 v14 原字：它描述从 v13 已安装树读取的既有格式，不是 v15 执行结果。当前 MODULES、6810 B 宏修复和 18646 B 音频 fixture 仍只读；每次实际运行仍完整核全部 10461 个期望成员，不因旧清单存在而省略宿主读取。

## 4. 当前路径、输入与资源

新根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15。source_v1、validation_run_v1 与 transport_v1/BUILD_AUTH.json 全部是新路径；旧 root 与暖 v6 checkout/cargo_home/target 原址保留。freeze、entry、byte_inputs、worker_inputs、AUTH、HOST_RUNTIME_EPOCH.new_root、请求 cwd/argv 显式相接。

仍为 63 payload + SOURCE_FREEZE = 64 native 文件；加原 Owner 为 65 次 bootstrap，4 MiB 门不变。fixed external 由 74 增为 84，首末 source identities 由 138 增为 148。worker_inputs.py 为 65882 B，略大于 64 KiB，但原 bootstrap 对该 source 的既定单件门是 1 MiB，未更改；旧原 Owner 的独立 64 KiB 门不变。此数量不是新的测试覆盖。

新增 v14 历史读取：两次 source_identities 加两次专用准入，40 次整文件打开、13480040 实际返回字节，40 个 EOF 哨兵；正常完整块为 76 次 read_block。短读/失败也计入原 200000 次门。源码/ACTUAL AUTH 的新增字节另按 final map 和真实 AUTH 计费，不用上述局部数代替全任务账。

完整磁盘域由 16 增为 17：原 assets 1，retained 14，active 是暖 v6 与新 v15。retained_v14_oom 原目录完整保留；首次完整当前扫描建立本轮 retained metadata 基线，后续必须相同。aggregate 20 GiB、active 12 GiB、最低 free 12 GiB、完整采样 600 次不变。它仍是采样观察，不是原子配额或全局无写者证明。

原两次 /proc 观察只增加精确 v14 unit 和原根，成为 16 units / 15 roots。每次 10 秒、PID4096、entry8192 不变；同 UID cwd PermissionError 仍是 unknown，相关 cgroup 不可读和已见旧根仍拒绝。不增加全机查询、env/cmdline 读取或任何 kill。

| 项目 | 保留原帽 |
| --- | ---: |
| H / work / final | 1800 / 1680 / 1760 秒 |
| 两次 Cargo 共享 | 1500 秒 |
| RAM / CPU | 4 GiB / 200% |
| Python读 / read_block | 8 GiB / 200000 |
| Python写 | 1 GiB |
| metadata / 总输出 / 文件数 | 8 MiB / 1 GiB / 256 |
| bootstrap bytes / reads | 4 MiB / 65 |
| aggregate / active / free | 20 GiB / 12 GiB / 12 GiB |
| 完整扫描 / 每根目录 / entries | 600 / 30000 / 100000 |

所有原97项 compiler epoch、旧1278 owned、原/暖2268 cache、十组固定链接、source/tree/AUTH/artifact 首末、原受保护证据与 nlink 门保持。旧 r2/r3 修复只消费既有证据，不重新执行。输入身份变化或门失败继续终止，不能借 OOM 后继放宽。

## 5. 实际派发与验收

Root 只在新目录 create-only 物化 final map 的64件，逐件回读；实际 AUTH 仅填 source_freeze_sha256，文件完整 SHA 用于固定新请求。不可重用 v14 key，不恢复旧 H，也不自动重试。

顺序仍是 bootstrap/source/AUTH/全部历史证据 → 原 current epoch/cache/proc/disk → 暖树/current 全树 → 六 profile → 同一真实 worker crate 编译 → 四 borrow、四 runtime、三 memory、23 audio → 所有首末/输出门。原 Original17 与 audio23 分账，六 profile 必须本轮重跑，不能接旧六 PASS 拼四十。

成功须本次整数 exit0、complete/durable/terminal、双EOF、无timeout/cancel，40 个原确切案例和10闭合命令通过，所有原前后门及 RESULT/OUTPUT_MANIFEST 完整回读。OOM 或 deadline 可能使程序无法写最终 RESULT；这种缺失仍是失败/未闭合，原 Owner 行为不变。

encoder8、thin4、Native per-step provider、真实音频权重/decoder、全模态训练及物理 NDU 不在这40项资格中。作者没有运行候选解释器、AST、Cargo、H或任何模型；以上只是可审阅后继，实际结果等待 Root。
