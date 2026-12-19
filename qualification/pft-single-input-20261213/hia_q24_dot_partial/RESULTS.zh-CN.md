# Q24 借用数组原生点积：实际资格结果

在执行前公开冻结 `728d7600971bf1f726c33960dbe7e243834218d9`、独立 ABI/driver 审阅通过后，x230 上的一次新原生资格运行实际完成了全部 1,039 个调用。原任务 `1a273e7255d-10ced-17c6b` 终态 succeeded、返回 0；没有科学任务重投。计划和观察到的调用数分别记录，二者此次均为 1,039。

| 实际调用 | 数量 | 结果 |
|---|---:|---|
| 既有 20 输入、300 行的左右 256 维 partial | 600 | 全部匹配历史两宿主 Python 任意精度 raw partial |
| 新固定边界与随机点积 | 106 | 全部匹配独立整数 oracle，含 ±2^62 |
| 只读区重叠、零长度 NULL 合法控制 | 2 | 正确结果，输入和 canary 不变 |
| Core 域/长度拒绝 | 14 | 指定非零 Core 状态，输出未写 |
| ABI extent/NULL/地址溢出/可变重叠拒绝 | 11 | 指定高 32 位 ABI 状态，调用方内存未写 |
| 既有 partial 合并与一次截断 | 300 | 260 动作分数和 40 辅助零值全部匹配 |
| 新 wide finalizer 边界合并 | 6 | 包含数学和超过 i64 正端点的合法组合，结果正确 |

HIA Core 内执行了实际循环、字节读取、小端 i64 解码、逐项域检查和 checked 乘加。Python 负责准备私有分配、调用 FFI、独立计算 oracle 和保留记录，没有替代 Core 计算 partial。输出只有 8 字节；所有输入和外侧 canary 的实际字节都经过比较。

## 身份与原件

活动冻结文件 SHA-256 为 `222ed8310b7c122be6ff79391c143750c6d6179e59a2d27e649a01f2ea3a54f8`。原 pre_review 冻结 `5476d757…` 和原 driver 未执行、未改写。实际编译器来源为 Hepta `894d2dfce54ff25271b8de2c18c902394484d5cc`；implementation 在执行前后都为 `1fd7feedfd68a0cc4f1aec1ba053d7066505817bfe2366a0ca8db1dfb7617873`。这与本轮标量服务的 `929d12c5…` 实现分开记录。

| 原件 | 身份 |
|---|---|
| canonical Core | `24e6770e170c8d8bf6e436316fd53ede6e2e925b99b772e593cb6ba36f404617` |
| ELF shared library，17,952 字节 | `7757261f0ddaaf2b78c11ec26b3a44c9250436d8878c216e2bc9342f65ae9f2d` |
| direct object | `c2b60b2577d6d1254d128fd2558e17f6b59115a6531273f705700c1e72fda455` |
| 逐例原始 stdout，715,903 字节 | `4f54cff24494d7f7190d082205b728a7e8910a5d99b9864bb7f265583722c221` |
| 14 原件归档，78,500 字节 | `e6d0add53f3e53b2429b79ab4ef461a567763f24efef310aa394f3a292af8c17` |

原件在 `evidence/native_v2/original/`，包含 ELF、object、Core、真实 build receipt、collector intent/started/result/journal/campaign、完整 stdout/stderr 和最终汇总。原件清单逐件哈希已核对。两次尾段读取遇到 SSH 断连，随后从同一归档版本读取成功，完整归档哈希匹配；这不是重新执行科学任务。

build receipt 保留其产生时的 `native_emitted_not_executed` 和 `native_execution_qualified=false`，执行证据在之后的 collector/逐例输出中；没有回写 build receipt 的时间语义。实际构建声明并记录 direct codegen、无 LLVM、无 assembler、无 C/Rust codegen 或 fallback；共享库链接使用已识别 GNU ld。`self_hosted=false` 和通用 backend refinement 未证明的边界继续保留。

## 计时范围

全部 ctypes 调用计时相加为 **24.489 毫秒**，含 FFI 传参与返回开销；验证循环总计 **132.616 毫秒**，包含序列化、Python oracle 和逐例输出。编译器 import/来源核验之后的 verify/emit/link/执行/证据处理为 **471.238 毫秒**；外层实测 driver 进程启动至退出为 **635.008 毫秒**。这些时段有包含关系，不能相加。

以上不含输入包上传和控制面 RPC；本轮没有逐项冻结并测量全部发现/传输调用的 wall time，所以完整 RPC 总耗时记为未知，不能当作零，也没有训练加速或跨机器净收益结论。

## 本次闭合范围

此次得到的是现有显式 borrowed-byte API 下、有界 256 项 checked Q24 MAC 的真实单机原生资格，并完成与既有整数分片及最终分数的一致性对照。源码没有加入外部 owner 转移或生产配置修改。调用方仍承担分配存活、长度真实、同步调用期间只读区不被并发修改、输出区独占等前提；数值 guard 不能认证任意原生指针。

下一独立实验将让同 SHA ELF 在两个实际宿主分别计算左右 partial，并把实际回传的记录交给原生 finalizer。它尚未执行。本报告不把单机回放记成新的两宿主执行，不把同操作者多机计算记成独立运营者联邦训练，也不将有限原生资格扩大为完整大模型反演或语言正确性证明。
