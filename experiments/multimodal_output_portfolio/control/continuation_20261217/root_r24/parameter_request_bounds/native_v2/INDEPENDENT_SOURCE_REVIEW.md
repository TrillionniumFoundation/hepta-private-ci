# PARAMETER-REQUEST-BOUNDS：host linker v2 独立源码审阅

审阅者：controller_bounds_r20。结论：**最终 DEL fb25e14370304aa28f51af33bfeb8aa4386437fc 的本次源码增量无阻塞缺陷，可由 ROOT 按原授权与原资源执行唯一 fresh-v2 REQUEST。** 本结论是源码门通过；没有在本审阅中执行 Python、Rust、Cargo、原生调度或 refs 变更，没有宣称 v2 已编译成功或产品测试已通过。

## 1. 唯一候选与精确复验

| 原件 | 普通 Git blob |
|---|---|
| 最终 DEL | fb25e14370304aa28f51af33bfeb8aa4386437fc |
| carrier（48,962 B） | 2e416a56931a026f6f95891852271523ef6b418c |
| 依赖 helper（15,565 B） | a88a3e036339cb8d7b1dd7e118a05ac8b00aa2f4 |
| 私有 wrapper（2,611 B） | b7616074848650037d980742f5b3694dc7f2c28b |
| 原始 INPUT（877,059 B） | 7e0eaf583be18ef930e1d88b710c90095282ee7e |
| 原始 REQUEST（965,856 B） | 4ab1a13270c22ac6438e1d4d1af82a1aa8dfd70f |
| 作者可重放 checker | 5cccdc5acfe9b96dc4180460aa830423da1023d4 |
| 作者 385 项结果 | 394561afb3fbe9d2d07f722279bc478c137203a7 |
| 本次独立 receipt | 1bd5db0121930b216b3793547c50c17d9080d66d |

23 份原始输入均从普通 Git 全文取得并核验身份。我实际执行作者的纯 JavaScript checker，282 个既有门加 103 个本次增量门共 385 项完成，**整个返回对象与已封作者结果逐字段、逐顺序完全一致**；不是只比总数。原始 INPUT 与 REQUEST.stdin 全字节相同，未 parse/stringify 重生请求正文。

此外，我独立逆转新 carrier 的三个具体改动：fresh root、整份 helper 替换、末尾 wrapper/trace 守恒门。逆转结果逐字恢复整个旧 carrier。源码阅读覆盖本次 wrapper、完整新 helper、carrier 相关调用与末尾，结合先前已完整审查的同源继承部分；不能据此扩张为新增全仓语义覆盖。

唯一 fresh root 为：
`/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v2`

唯一 idempotency key 为：
`ndu-r24-parameter-request-bounds-v2-1e79c997daec-74d2d436cb61`

## 2. 真实旧失败与修订目的

旧任务 `1a29d7eda59-d253-9cc5` 已终止且完整保留：RESULT 516727a5204d0dd754c724bf504f4aebead53f5e，MANIFEST f81363ca649798aebe521195513bb5da92818c0a；完整构建 stdout ee6c014424f656402ddc5163672d7dc99637356f，stderr 36b8162aebbf079e6ce53de10d3b3a97a777c719。

该轮 metadata 返回 0，offline 依赖构建返回 101。generic-array 的宿主 build.rs 在链接时报告线程资源不可用，lld/ld 以 signal 6 终止；没有到达旧正例、旧语义负例、修复后三测试或 formatter。因而该轮不能计作政策函数失败，也不能计作任何已通过的产品方法。

原始诊断中的 linker 命令**明确省略了部分参数与对象文件**。可以说它显示了 lld、未显示 --threads=1，且完整错误文本被保存；不能把显示行说成观测到的完整 exec argv，或仅凭该省略行证明全部未显示参数都不存在。

缺口的更直接依据来自旧源码与 Cargo 的官方契约：保留显式 --target 时，CARGO_ENCODED_RUSTFLAGS 中的目标附加参数不会传给宿主 build script/proc macro。新 wrapper 对实际编译 argv 同时补入已有单线程链接要求，因而覆盖这条宿主路径。它没有扩大编译资源或改产品逻辑。此结论不把所有目标代码生成选项宣称为先前已自动传给宿主。

官方依据（本次独立打开阅读）：
- https://doc.rust-lang.org/cargo/reference/config.html ：build.rustflags 与显式目标的传递规则。
- https://doc.rust-lang.org/cargo/reference/environment-variables.html ：RUSTC_WRAPPER 的首个参数为实际 compiler 路径，以及 workspace wrapper 的独立语义。

## 3. wrapper 的实际安全与功能边界

wrapper 固定接受原已 pin 的 rustc 1.96 绝对路径作为第一个参数；受限识别 --crate-name 编译调用并保留探测调用。它检查已有相关 -C 参数，只补缺少的 `linker=/usr/bin/cc` 和 `link-arg=-Wl,--threads=1`。对目标原有相同选项不重复追加；冲突的相关字面选项拒绝。它不是任意 rustc 参数语言的通用安全防火墙，本审阅也不提出这种更宽的保证。

实际转发使用 os.execv 替换 wrapper 当前进程，继承原 CPU、AS、文件、时间与 allocator 环境；没有另起一个长期 compiler 子进程。版本探测不伪装成编译证据。

记录包含完整转发 argv、compiler、cwd 与从实际 --target 参数推导的 host 标志；不记录任意环境或秘密。单次参数、记录长度和整体 trace 均有界，文件使用私有权限、拒绝符号链接、单链接普通文件约束，以 append 写全并 fsync。每条编译 trace 是 exec 前记录，**不是该编译的成功退出凭据**；成功仍要由实际 Cargo 返回、build-finished、完整 compiler-artifact 和后续真实模块测试成立。

append 前长度检查并不提供任意并发写者场景下的原子额度证明。这里保留 Cargo jobs=1、有限记录数、完整有界读取及原文件大小上限；本修订没有声称解决任意并发外部 writer 的问题。

## 4. 接入真实依赖，而非替代模块

新 helper 仅给实际依赖 Cargo 构建环境设置该固定私有 wrapper，并停用额外 workspace wrapper 嵌套。显式 --target、offline/locked、固定版本、实际 registry archive 和展开目录逐字准入、原两库构建及真实 ProposalWindowV2 导入全部保留。

helper 在 private root 以新文件语义落盘 wrapper 与空 trace，核验 wrapper 身份；构建结束后先完整读取和保存 trace，再执行成功门。完整 gate 要求：

1. trace 条目、各字段、完整 argv、固定 compiler 与链接选项一致；
2. generic-array 的实际宿主 custom-build 源在 trace 中有宿主编译记录；
3. 所有实际 Cargo compiler-artifact 所指源都有对应实际转发记录；
4. 原 build-finished、返回码、库身份、锁文件、源闭包与实际 rlib 搜索目录门继续通过；
5. wrapper 与 trace 在测试及 formatter 之后保持原字节。

这些门没有把旧失败时的预期 source 名写成已发生的新成功。缺失 trace、失败 Cargo、错误实际库、旧语义不符或格式后字节变化，仍会拒绝。

## 5. 保持不变的验收和资源

工作、发布、H 超时仍为 180 / 200 / 210 秒；1 CPU，512 MiB；子命令 wall 30 秒、CPU soft/hard 60/61 秒；文件上限 16 MiB、NOFILE 256。未增加 AS/NPROC，未安装依赖，没有绕过缓存或原件验证。

原 63 份产品依赖源、目标模块前后像、测试方法与语义门不变：旧 1 正例、旧 2 个指定 Ok-vs-InvertedBounds 语义失败、after 3 通过；完整真实模块包含 5 个测试，各指定方法运行时其余 4 个 filtered。outside 旧测试在第一对 101/-101 即应 panic，不能另计 i64 极值为已发生的旧原生失败；after 才遍历该后续断言。实际 formatter、源前后身份及全日志门保持。没有追加模型实验或后格式重测。

## 6. 待实际执行闭合的事项

ROOT 必须在唯一新 root/key 上获得实际 allocator 确认、宿主/目标 trace、offline Cargo 成功、真实模块测试与原 formatter/字节门，并完整收取原件后做独立实际验收。此源码 peer 不保证 512 MiB 下依赖编译必然成功，不宣称已经运行新 wrapper，也没有把真实旧失败覆盖为成功。

本次修订聚焦确证的宿主链接参数传递缺口。旧资源失败原件、旧 REQUEST 和原源码包均保留，新的 source-only 门通过与将来的原生结果应分别记录。

