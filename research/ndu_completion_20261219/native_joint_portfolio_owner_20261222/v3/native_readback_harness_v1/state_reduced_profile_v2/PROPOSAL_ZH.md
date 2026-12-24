# profile revision 03：固定 Windows 配置来源的精确认可

## 实际失败

controller v1 prepare_owned 原 H 为 1a2a60cdb20-d253-17ad9；root 已核 actual1、完整持久确认、双 EOF，原任务不重放。
已完整核读 RESULT 25795 B / 3bfb9dd928d5219b2cbeb8df73e93c1ec769a60c154b598052e21584474a46f9。
PROFILE_SOURCE_ADMISSION 在 cache_copy 前抛出；原结果没有 native_after、profile_after 或本轮成功记录。Cargo_calls=0、Native_calls=0。
原 controller/source、execution_v1、配置和失败 target 都保留。本修订只做源码/AST/字节核验；未运行新 capture/prepare/Cargo/Native/资格/tests。

## 唯一新增来源识别

原 cwd/.cargo/config.toml 是634 B，SHA256 b8ae1cea341beb2d4a3c8fb81f97a96f4aee1fd53f769c57f140dfe949806a80。
原文含三个 Windows target rustflags 表：MSVC 栈/静态CRT、aarch64 MSVC 栈/arm64hazardfree、GNU Windows 栈；完整原字节不改。
仅在路径恰为 cwd/.cargo/config.toml、bytes/SHA 完全匹配、实际有效 RUSTFLAGS 与 CARGO_ENCODED_RUSTFLAGS 都等于既有空值时记录 frozen_target_config=native_windows_stack_flags_exact_v1。
文件内容、位置或有效 override 有任何差异，就不能走此识别分支；既有 base_overrides 两个显式空值检查保留。
不按 Windows 键名、前缀或部分解析结果泛化认可；不删除配置，不把所有 target flags 改成允许。
所有其它 target rustflags、build.rustflags、非空 profile、相关 [env] 注入、include 和未知相关环境仍拒绝。

## Cargo 依据与范围

Cargo 官方 Configuration 的 build.rustflags 段将额外 flags 来源按互斥优先次序列为 CARGO_ENCODED_RUSTFLAGS、RUSTFLAGS、匹配 target、build.rustflags。
本例仍显式捕获并固定最高优先来源为空，已知634 B配置作为完整记录的较低优先来源；不依赖“当前恰在Linux所以Windows不生效”的假设。
CARGO_INCREMENTAL=0 对应既有固定覆盖；不据此声称已记录每条 rustc 命令或实际 codegen-units。
依据：https://doc.rust-lang.org/cargo/reference/config.html#buildrustflags 及 https://doc.rust-lang.org/cargo/reference/profiles.html 。
官方文档不能反填旧失败构建的有效flags；其未知环境事实仍未知。

## 保留的控制合同

固定 CARGO_PROFILE_DEV_DEBUG=0、CARGO_PROFILE_DEV_INCREMENTAL=false、CARGO_INCREMENTAL=0；manifest/features/Native源码和 --locked --offline/-j2/bin 不改。
先保存全部实际 parent/effective/profile/config 来源的私有快照；公共投影只增加固定识别标签，不公开未知继承值。
全部祖先/CARGO_HOME 的两种配置名、读取异常、64件/单件65536 B/总1 MiB限制不改。前后来源仍须相同，Cargo必须使用同份override。
本模块仍无写入/子进程/控制器import，不是通用Cargo配置解释器。
snapshot private/public schema 升v3；其余成功和失败条件不因标签而消失。

## 新目录及后继准入

后继控制器另行冻结新 source root、work root 和 stable keys；建议 work root 为 ndu-native-state-reduced-profile-282018167c22-v2/execution_v1。
原47 harness、2511 cache件/411184266 B及已准入locks保持固定；不重新跑metadata或更换依赖。
prepare H90s/程序80s/512MiB/CPU100，build H900s/程序890s/Cargo885s/4GiB/CPU200；新根6GiB采样停止/8GiB最终、88000 files/50000 dirs不改。
历史根额外占用保留；这不是历史合计8GiB上界，也不保证新构建一定能容纳。
先发布并完整读回本03源，再独审发布新控制器。真实prepare H0/完整持久确认/双EOF/RESULT才放行build；seal/readback仍分别需根准入。
失败或UNKNOWN停链，不重放/补造后置事实。成功也只涉及实际state/action-ID与owner初态互操作，full graph/backend/数值误差/一般NDU另计。
