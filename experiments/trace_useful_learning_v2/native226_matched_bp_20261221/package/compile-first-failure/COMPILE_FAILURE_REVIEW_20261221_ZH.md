# Native226 / 92 维 BP：第一次编译失败的原始证据

## 结论与执行边界

本轮唯一编译事件 `1a29e6e06d8-d253-b533` 的 H 权威终态为 failed / exit 1；子 rustc exit 101，未取消、未超时。没有合格 ELF，没有运行 Q，没有运行 T，新增模型 forward / VJP / 训练调用均为 0。V2 的 12 个 source/input 文件在编译前后全部保持原字。

编译器输出 41 项 unused/dead-code 警告后，在 LLVM/codegen coordinator 创建工作线程时发生 OS error 11 / WouldBlock：`failed to spawn work thread`，随后 rustc 报 codegen/LLVM panic。原 stderr 完整保留，未观察到源码类型错误；这不构成编译通过或数值正确性资格。尚无证据可把原因唯一归结为地址空间、进程线程配额或其他主机资源。

## 精确事件与资源

原资源合同、命令、源清单与原始结果见 [START.json](build-v2/START.json)、[RESULT.json](build-v2/RESULT.json)、[COMPILE_ONLY_V1.py](COMPILE_ONLY_V1.py) 及 [H_AUTHORITY_RAW.json](H_AUTHORITY_RAW.json)。H 编译身份固定 ROG / x86_64 Linux，Rust 1.95.0，compiler commit 59807616e1fa2540724bfbac14d7976d7e4a3860。没有 Cargo，没有读取或复原 retired target。

- 子编译 wall 0.672425938071683 s；user CPU 0.6248859999999999 s，system CPU 0.037052999999999996 s。来自实际 child rusage 的差值，不是期望预算。
- children peak RSS 193176 KiB，包含前置 metadata 子进程的历史峰值；它不是 compiler-only 地址空间峰值。
- child RLIMIT_AS = 536870912 B 是虚拟地址空间上限；H systemd MemoryMax = 536870912 B 是另一种内存计量/控制，不能与 RSS 或 AS 混用。
- CPU affinity 单个核，H CPUQuota 100%，nice 19；CPU soft/hard 60/60 s、H / launcher wall 90 s。
- 编译 ELF / 临时链接文件单文件上限 8 MiB，stdout / stderr 以及科学 JSON / 日志仍为单文件 4 MiB；新输出总量上限 32 MiB。总量由观测及最终门检查，不是文件系统配额或预留。
- stderr 15778 B，SHA256 fc1a290862da7a9162058589e9aa638d33c4e5972bb7265fa28bff54d4bf9c65；stdout 0 B。原计量不因后续封包改变。

## V2 仅覆盖计数修订

[V1_TO_V2.patch](candidate-v2/V1_TO_V2.patch) 保留完整差异。新增检查只涉及：zero-extension 逐步 zip 前 original trace / retained steps / input 都为 80 且等长；成功 Q 核 763 次 completed226 forward、1 次 original166 forward、3 次有效 VJP、240 个 reverse steps；成功 T 核 800 / 768 / 61440。失败路径记录实际执行前缀。未更改梯度、容差、样本、训练参数。当前 SOURCE_MANIFEST SHA256 为 8681bb5a464107b9f7157d24964dd8690a9cc75bab1aa8470b37213a2cd7c652。

## 合法云端能力观察

[cloud-readiness-v2/](cloud-readiness-v2/) 保存本次 official evaluate 原件：Colab ready/authenticated/profile-binding true，active runtime 0；Kaggle ready/authenticated false，blocker HTTP_ERROR。没有分配实例。当前 dispatcher 身份已变化，不能用旧 dispatcher 的历史报告代替现行合同。

独立 agent 新鲜只读核定 selected scientific release 的 private PROCESS_PROFILE 仍固定 CPU 45/46 s、wall 60 s、AS 1 GiB、FSIZE 4 MiB；本次 60/90 且编译产物允许 8 MiB 的合同不适配该 private profile。该观察的 sanitized 定位原件如可读，附于 cloud-contract-current/；没有修改 profile、创建账号、改变权限或把私有输入改走公共任务。

## 未执行的单项编译修订

[proposed-compile-codegen1/COMPILE_ONLY_CODEGEN1_V1.py](proposed-compile-codegen1/COMPILE_ONLY_CODEGEN1_V1.py) 仅增加 rustc `-C codegen-units=1`，并将独立 create-only 输出目录改为 `build-v3-codegen1` 以保留本轮原件。其它源码、编译器、edition、opt-level=3、target 默认值、限制、校验与输出控制不变，完整差异见 [LAUNCHER_DELTA.patch](proposed-compile-codegen1/LAUNCHER_DELTA.patch)。

这是待 root 审阅的编译准备；没有启动第二次编译，也不保证该开关足以解决 EAGAIN。后续 Q 启动器需要绑定真实成功 ELF、依赖 runtime 与源码清单；目前这些合格运行产物不存在，不能把未绑定模板称为可执行资格。T 仍未授权执行。
