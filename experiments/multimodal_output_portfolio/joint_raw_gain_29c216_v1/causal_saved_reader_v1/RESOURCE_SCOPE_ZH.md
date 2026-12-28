# 新消费者的资源与执行边界

继承完整 reader 已经对每个逻辑图执行 validate 和 materialize。本修订没有新增
第二轮全 ZIP、全 CAS 或全图扫描；它在原循环中仅多保留中心两行所需原值，
末尾在内存中作有限的字节相等检查。完整 ZIP 仍按原代码 streaming 核全成员
CRC/EOF/SHA。原文件/CAS/graph 各自既有上限完全保留。

新增保留对象限于两个中心行的 actual_forward_inputs、probe request/return、
reverse request、readout request/return、directional request/return，加一份
固定 directions。complete_forward/reverse/case 原先已由 reader 留存。
每个原逻辑小投影仍受 32,768 nodes 的原 GraphView 门；每次精确比较有同一
node 上限、depth 128 与 visits 16,000,000 上限，不能从本包 override。
这说明新增工作是有限的，不构成未测的 3 GiB 完成保证。

本包新增两中心行 causal 报告及 reader 自身的 before/after/manifest 原件，
输出文件总数和原字总量仍由原 Writer 的 32 / 8 MiB / 16 MiB 硬门拒绝。
没有为重复参数/数组再存一份大型 artifact。报告边的 bytes 统计是从实际
已保存数组读取的字节数，不是估测、科学乘加次数或速度收益。

新消费者自己有独立 source MF；生产者 9159d14f 全源仍按原 source_inventory
验证。三个纯 I/O/合同/路径配置模块和源码物化器按原字继承。configure 只设置
已认证路径；读回使用既有 RetainedView/GraphView 惰性 inert 恢复，不调用
admitted_classes、restore_live、模型构造、forward/VJP/probe/FD 或目标路径。
NumPy 仅用于原 typed 解码与 ndarray 类型、布局和原字节访问。

一次正式 readback 耗时、峰值内存和实际比较数量均需根后续实际返回。本包
只有 AST/compile-only 和 source/ZIP 身份核对，不提供模拟的 actual PASS。

