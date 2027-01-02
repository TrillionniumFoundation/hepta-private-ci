# Guard48 字节恢复包装独立源审

**结论：PASS，仅允许这份固定请求进入源码物化阶段；科学准入仍为 false。**

已完整读取 tree `5530a24eefac45906d35d966041ad7412ae91cdf` 的五件文件，并对四个内容件核 bytes/SHA。请求中的 `-I -B -c` 源码与 10,554 B 包装全文相等。包装里的 base64 只在审查时按字节解码；所得 5,840 B materializer 与上一轮已审原件逐字相等，SHA 为 `9fb9b05da46160f65b1e51fb3a468e4071c7a2b707200c3e74219bcdb3ed783a`。没有执行包装、原 materializer、author、参考函数或 SDK。

## 输入与解压边界

输入只允许固定 canonical 路径；以 O_RDONLY/O_NOFOLLOW 打开，核 regular、137,664 B、读取前后 dev/ino/size/mtime/ctime，并核固定压缩 SHA。解压调用最多返回 745,109 B，随后要求实际恰为 745,108 B、eof 为真、unused_data 和 unconsumed_tail 都为空，再核原 transport SHA。没有无限制 flush，也不接受后接 zlib frame 或尾随字节。输入身份发生并发变化时拒绝；这不是敌对文件系统下的原子快照证明。

`TextIOWrapper(BytesIO(raw)).buffer` 向原 materializer 提供完整二进制输入，不经文本重排；原 argv 仍绑定同一个 source freeze 与 transport SHA。包装不改变原 31 个源码成员、路径规则、AST 检查、逐原字读回或 receipt 语义。

## 输出与旧 UNKNOWN 的关系

原 materializer 先要求目标根不存在，再以不带 exist_ok 的 mkdir 独占建立根；每个文件用 O_EXCL/O_NOFOLLOW 写入和 fsync，并逐字读回。即使旧 UNKNOWN 曾经建立了根，新请求也会拒绝，不能覆盖或“修好”旧来源。若两个创建竞争，同一路径的独占 mkdir 只能有一个成功；本文不据此推断旧进程已经退出。

提供的 retirement 原样写明：原 job 历史执行结果 unknown，future original launch 已 fenced，当前 quiescence 未核实、历史效果未回滚。PLAN 内 retirement 与单独 public retirement 文件逐字语义一致。此次是新 key `wsp-bd719729-guard48-finite-byte-recovery-v1` 的固定字节发布，绝不重放旧 key，也不把 UNKNOWN 改写为“未运行”。审查没有重新调用 retirement 或 H。

## 资源与阶段

包装在原 materializer 前检查已耗时小于 5 秒；原 materializer 保持自己的 20 秒闹钟和 due 检查。完整进程靠请求的 H 25 秒限制覆盖解释器启动、解压、源码 compile 与物化。两个内部计时段不能合称一个已实测的 20 秒总硬界；receipt 的 elapsed 仍只是原 stage 起点到 receipt fsync 前的前缀。

CPU soft/hard 为 15/16 秒，AS 和 H memory 都是 256 MiB，单 CPU、nice 15。包装不启动子进程。任何异常、超时、现有根冲突都须保留原始输出/已有前缀，不能自动重试。成功还要与真实外部 exit 0、原 materialization receipt 和完整源读回合取。

## 准入范围

本审查只覆盖 137,664 B 压缩载体的有界解码和原源码 materializer。远端压缩文件由 Root 已预置的声明与运行时固定 hash 门约束，审查者没有另读远端文件。Python compile 在未来执行时只执行这份已审 metadata 源；不存在 author 调用、HIA 编译、VM、native、模型或参考数学执行。后续 Core 派生、metadata 环境和 SDK 有限资格仍是独立阶段。

完整机械核对见 `MECHANICAL_BYTE_CHECKS.json`，主结论与各 SHA 见 `INDEPENDENT_SOURCE_REVIEW.json`。refs 由 Root 统一管理。
