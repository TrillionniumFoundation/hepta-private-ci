# Worker v5 限定独立静态复审

## 结论与范围

本次未发现新的确定源码阻断。v5 将已独立审阅的完整 receipt 字节比较修复接入新运行根，并加入 v4 失败谱系、第五个历史磁盘根与第四个当前进程单元。原 14 个 Rust 源、17 项固定验证、8 个命令、owned_command/finish 及缓存复制算法保持原字节。

这是源码审阅结论，不是 v5 的实际编译、17 项验证或执行成功。实际 H、宿主物化和 Git ref 均由 Root 负责。本次没有 H、程序导入、AST、Cargo、fixture、模型或候选执行。

本次完整读取并首末核对 40 个不可变文本，共 333886 B：27 个 v5 源/差分/清单、11 个已审 v4 直接父文本、v5 总索引，以及已发表的 v4 实际失败 ROOT_REVIEW。完整清单见 READ_IDENTITIES.json。没有将未重读的整个旧库或 v4 的 3969682 B RESULT 计入本次全文范围。

## 1. 精确差分与闭包

总索引：5618cc8e8eb59dbb818755fe82e5035ca739595f，14092 B，SHA256 8afd2952b18e7f0f1fec39247075f7cc0c9b688792531ece35806f49c20cb1d6。

运行清单的 45 个 payload 中，35 个 byte/SHA pin 与 v4 相同，10 个显式变更；加 SOURCE_FREEZE 共 46 个目标。最终映射、请求与固定 case plan 对应新 v5 根。没有用新源身份冒充历史实际运行身份。

十个目标的差分均正向及反向逐字重构相等，共 25 hunks、增加 247 行、删除 75 行：

| 目标 | hunks | 增/删 |
|---|---:|---:|
| BUILD_AUTH.template.json | 3 | 22/2 |
| PROTOCOL_ZH.md | 1 | 50/44 |
| SOURCE_BINDINGS.json | 6 | 92/14 |
| byte_inputs.py | 1 | 1/1 |
| run_stage.py | 1 | 1/1 |
| worker_build.py | 4 | 10/3 |
| worker_checks.py | 1 | 4/1 |
| worker_disk.py | 5 | 7/6 |
| worker_inputs.py | 2 | 56/1 |
| worker_proc_observation.py | 1 | 4/2 |

其中生产 receipt 修复与此前独审候选 fca2d32e0b264b71f1071b77a99364df30c78016 相同。35 个继承 payload 的“相同”是与已审 v4 固定 pin 的精确比对；本报告不扩大为本次重新全文审阅全部 35 件。

## 2. Receipt 完整字节比较

worker_checks 以原 writer 的 sort_keys、紧凑分隔符和末尾换行重建 report 的完整 JSON 字节，并显式 allow_nan=False；先保留原 size 帽，再与实际保存 receipt_raw 比较。原 stdout 对应关系仍单独检查。

因此 tuple 经 JSON 转换成 list 的表示差异不会误拒合法同一 receipt；字段删除、值改动、额外字段、非规范空白及非有限值仍不能由此通过。修复不删除任何 receipt 字段，不把语义部分相等替代完整字节相等。

原 owner 的进程组、等待、ECHILD、EOF、首错与 cleanup 字段没有变更。此前单独的八个真实短子进程回归仅在其独立实际结果闭合后才可称通过；本次静审没有运行这些回归，也没有把它们算入 v5 的 17 项。

## 3. v4 H1 谱系没有变为成功

新增 retained_v4_failure 在运行前后分别读取绑定的原件，要求 v4 外层 exit=1、完整终态/双 EOF；框架 passed=false、passed_cases=0，且 admission/copy 已完成、profile 未完成，后续 compile/borrow/runtime/memory 保持 not_run。

内部 six_explicit_profile_tests 的 receipt 则独立要求原实际 exit=0、六项 native 成功、等待/进程组/双 EOF 闭合。原外层 first_error 必须是 returned_and_persisted_command_same。这正确区分“六项 native 已通过”与“外层框架未完成”。v1 历史 group_absent=false 与此 v4 receipt 的 true 分列，不互相覆盖。

本次核对的已发表 v4 ROOT_REVIEW 为 blob b2c90e63ecb3eb48d50aa4a2a6f953d17d9dc212，11830 B，SHA256 88477eca3d5d70bd66d3b080930f24df3a64fffc55ae066c59b48b3167c13498。它记录：
- H 1a2ac7d69b3-d253-25131，digest 00b58dd820a9a647639ff4b19d739b27572cd4be2dab3adab4908be160ae12b1；
- 原 RESULT 3969682 B / 2f0fe412d6b4dbdf1f514a155cebb79870a2a79b6ef849326aaa72169dd271ec；
- 原外层 H1、六 native PASS、框架 0 项，后续 11 项未运行。

本报告消费的是该完整 Root 复核记录与源码中的原件 pins，没有声称本轮再次读取原 3.97 MB RESULT。v5 实际运行会按其合同完整读取该原件及指定流，并再次核 pin。

## 4. 控制路径与费用边界

worker_build 只在原既定阶段加入新的失败谱系前后检查和 v5 标签。其关闭检查仍经原 close_check 处理，原 primary 不被迟到检查覆盖。retained_v4_failure 返回有界摘要，完整失败 RESULT 不嵌套复制到新结果中。

新增六个外部身份对象每遍 3990179 B；其中五个失败语义原件每遍 3979771 B。外层身份和语义各前后两遍的新增显式读取为 15939900 B，仍在原 8 GiB 读取帽内。源码没有把第二遍变成缓存免计，也没有把历史运行费用混入本次编译工作。

worker_disk 增加 retained_failed_v4，完整磁盘根共六个；旧 2 GiB、新 6 GiB、总 8 GiB 上限不变。历史根以本次首个完整观察锁定，随后必须相同；该采样检查不是硬件原子快照或内核磁盘配额，不保证两个采样之间从未短暂越界。

worker_proc_observation 增加第四个固定单元与 v4 根，仍仅作原两个预定观察。UID、PID/目录项/路径/未知项帽和 10 秒观察窗口保持。权限拒绝或未知状态不被解释为“没有进程”；当前 /proc 观察不证明整个时间段无其他写入者，也不改写历史失败状态。

原 2268 个缓存文件、343508292 B 只读复制及 384 MiB 复制帽保持；本次没有修改共享个人缓存，也不重新取得依赖。原固定树 10453 项到 10454 项的实际生产 overlay、真实 crate/lock、编译器、14 Rust 源和八命令没有变更。

## 5. 不扩大有限合同

原 H/work/final 600/540/580 秒、4 GiB 内存、CPU 200、Cargo 共享 450 秒等帽不变。结果 metadata 累计 8 MiB、输出 256 件/1 GiB 与其他固定 I/O 门继续有效。新增记录是紧凑摘要；本次未发现由新增固定内容必然造成的 metadata 超帽。

这不构成任意未来 inventory 大小均能装入 metadata 的证明；实际超帽、迟到 I/O、目录变化或超时必须保留失败，不能为了完成 17 项而放宽。共享 proc/disk 观察的性质与实际编译能力分别记录。

新实际 H、AUTH 填值、源物化、实际编译、17 项结果及全部终态仍未在本报告中预填。上述静态结论只表示该最小整合未见新增确定阻断。
