# Native226 / 92 维 BP：codegen1 编译结果与 Q 执行前绑定

## 已取得的资格

唯一新增 compile-only 事件 `1a29e789ba3-d253-b5fc` 已权威 succeeded / exit 0；rustc exit 0，未取消、未超时。12 个 source/input 的编译前后 SHA 与冻结 SOURCE_MANIFEST 8681bb5a464107b9f7157d24964dd8690a9cc75bab1aa8470b37213a2cd7c652 一致。此次仅编译，模型 forward / VJP / 训练均未执行；Q、T 都未启动。

源码静态 manifest 的 source_only_uncompiled_unexecuted 状态是冻结时的历史原字，未被改写；本报告及实际 compile receipt 记录随后发生的编译。数值资格必须由后续独立 Q 证明。

## 实际二进制与运行库

ELF 原件在 ROG：
`/home/qian-qi/hepta-native226-matched-bp-d01ae8c518bc-v2/build-v3-codegen1/bp226`

- 4,533,264 B；SHA256 2f3624aa4845712bc73cbdd05efbcfda48c83030a7ef2cea588d766dfac81242；device 66306，inode 36734972。
- Rust 1.95.0，commit 59807616e1fa2540724bfbac14d7976d7e4a3860，x86_64-unknown-linux-gnu；edition 2021 / opt-level 3 / codegen-units 1。
- RUNTIME_PIN.json 固定 ELF、实际 ldd 输出与解析到的 loader / libc / libm / libgcc_s 文件大小和 SHA。ldd 仅是编译产物的依赖观察，未运行模型入口；它不是对实际未来进程所有映射的完整证明。
- 本小包不复制 ELF 或系统共享库；它保留真实原件路径、文件身份和全部 SHA，Q 启动器将对这些原件前后逐一复核。

## 计量与第一次失败

子编译 wall 1.1229729319456965 s；user CPU 1.0587550000000001 s，system CPU 0.045297000000000004 s。children peak RSS 171608 KiB，仍明确包含前置 metadata 子进程历史峰值。RLIMIT_AS 512 MiB、H MemoryMax 512 MiB 与 RSS 是不同口径；没有把资源预留写成实测峰值。

stdout 0 B；完整 stderr 12736 B（41 项 unused/dead-code 警告），SHA ec398a640137fe8cc45679466b8bb912fe5f5d541f249950b0e6dedb426738c9。新输出在 RESULT 写入前 4,549,605 B。单 compiler artifact 8 MiB / 日志 4 MiB、总量 32 MiB、CPU 60 / wall 90、1 CPU / nice19 均未扩大。

前一个默认 codegen 编译 EAGAIN / rustc101 的原件保持不动，归档 SHA 9b0db560eab4d13807696530a83240eff9532ec4fe958c7a6a4983025dc49d3b。codegen1 成功是这次配置的实际结果，不足以唯一确定前次 EAGAIN 的系统根因，更不是训练速度结论。

## 绑定后的 Q 启动器：待 root 审阅，尚未执行

`qualification-plan-v1/QUALIFY_ONCE_V1.py` 是独立 create-only runner，仅接受固定 binary 的 `qualify` 模式，不提供训练入口，也不自动重试。它：

1. 核 12 个 source/input、编译 RESULT、RUNTIME_PIN、ELF 大小/SHA/device/inode 及实际依赖文件前后身份。
2. 使用新 `qualification-q-v1` 目录；原失败和编译目录不写；检查任务/build 根的 retirement marker。
3. 子进程固定 1 CPU、AS512MiB、CPU60s、wall90s、FSIZE4MiB，外层拟用 H CPUQuota100% / MemoryMax512MiB / nice19 / timeout90。科学 JSON/日志没有使用编译的 8MiB 例外。
4. 保存真实 START、stdout/stderr、资源计量、所有科学输出的完整 SHA 和实际 native RESULT；异常结束保留已完成前缀，不填预期次数。
5. 只有 child exit0、native Q PASS、failed_checks0、实际 763/1/3/240 计数齐全、输出限制及全部后置身份检查都满足时，managed RESULT 才为 PASS。
6. 任何 launcher 异常负责终止自己仍在运行的 child；不触及其他任务、其他进程或 retired target。

源中的已曝光 position17、两 h、两 model、gain floor、完整80步parity与容差保持冻结，没有添加采样/调参/新目标。未来即使 Q 通过，也只说明这个明确资格合同，不能写成新确认泛化、外部 agent 轨迹学习或全链 BP-free。T 仍需后续独立授权。

准备过程只做 Python AST 解析和文件绑定，没有运行 runner、模型或数值检查。
