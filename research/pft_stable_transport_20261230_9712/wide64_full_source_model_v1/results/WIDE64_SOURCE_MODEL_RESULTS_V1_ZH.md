# wide64 完整源模型一次实测：关键全输入查询仍未知

结论：唯一冻结任务正常收集完成；完整四 u64 输入乘积比较在 50 秒 SMT 预算后返回 unknown，reason=timeout。没有得到完整源程序等价性通过，也没有返回真实反例。

前五项辅助查询符合预期：正常终态与内存不变 UNSAT；小于、等于、大于三个固定输入见证 SAT；原正确源与故意错误的低 64 位 oracle 不同这一控制 SAT。四项 SAT 都是预期见证，不能解读为四个等价性反例。

| 查询 | 实际结果 | check wall 秒 |
|---|---|---:|
| whole_source_terminal_and_memory | unsat | 0.000243965 |
| return_less | sat | 0.001035716 |
| return_equal | sat | 0.000869986 |
| return_greater | sat | 0.000899829 |
| reject_low64_only_oracle | sat | 0.000820268 |
| full_source_product_comparison | unknown | 50.107217421 |

## 覆盖与身份

原两函数共 34 项静态操作，两次 helper 调用完整展开为 50 项非 call 操作、十次固定 SHR32。实际调用冻结 _scalar_call_profile 和 _Theory.reference；全部原程序进入 Core 模型。四个最终查询输入自由，未把手写中间界或进位等式加入约束。
加载的是冻结 Core 的 14 个完整 AST 节点，不是整份 checker 模块，也不是官方 canonical admission。原源、展开、六份 SMT2、四份固定见证模型和完整进度均保留，16 个原始输出逐 SHA 校验通过。八个源文件前后相同，Z3 4.15.4 的 binding/native library 两摘要匹配。

## 实际资源与计量范围

operator wall = 50.504156416049 秒；child CPU = 50.345320 秒；child 峰值 RSS = 235752 KiB。子进程已回收，所以这些资源值已知；runtime 的外层 timeout=false，退出码 2 表示受控的 source_model_unknown。
实际观察单 CPU affinity、RLIMIT_AS=512 MiB、CPU soft/hard=65/66 秒。没有独立观测 cgroup，不能把请求参数冒充 cgroup 实测。
wall 包含前置源校验、child、必要有界回收与结果核验；不含后置源校验、最终清点、receipt 落盘、远端文件收集或 Library 上传。此摘要脚本的只读整理成本另列，不能并入模型运行或误称训练成本。

## 保留的未闭合项

完整任意输入源模型比较仍未知。原进位数学证明和前五项辅助结果不替代第六项 UNSAT。保持原 job/key，不重跑、不换 tactic、不追加隐藏输入限制。
本次没有新的 HIA admission、ELF 构建、机器模型核验、native 执行、模型 forward、NPZ 解码、权重更新或训练。后续 emitter ABI、Core-to-x86 refinement 与正式 HIA 全链仍须独立处理。
