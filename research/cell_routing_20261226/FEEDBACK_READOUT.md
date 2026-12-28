# HIA 直接读出八维反馈模型

从 [#8823 的三份传输分片](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/37c0f226bf80182f47ebef9dff6f50e055f579da/research/cell_federation/memory_router_adapter/evidence/feedback-kernel-v1)独立读回原测试证据。新 HIA 程序接收原 HMCELL3 字节和 8 个状态字，直接完成外层编码、隐藏层、所有输出头、前四个驱动和单位耦合下的增益检查。**原始 8 个 Rust 结果逐项相同，严格入口放行 6 个数值案例，拒绝 2 个高增益案例。**

本次没有重跑旧 Rust 合格实验，也没有修改其记录。旧证据的 HIA 调用数仍为零。新增调用是独立研究。原输入都没有获得细胞派发权限。此算子不访问原持有人的状态、权限或发布接口，不调用真实宿主或消费者。

## 数据和语义

[来源读回](feedback_source.py)核对完整压缩包、清单、226 项载荷、模型和查询摘要、Rust 返回及原始调用计数。只把[八组数值](feedback_source.json)带入新实验。原始执行的源为 90d738c7cf4bbf9f4f8fb8d4f0aa1100e1597ebd，原始内层 API 为 02690b6b74aa445ff540759b8cbbbbdf504adf5b。保留原始计算公式和[反馈界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/37c0f226bf80182f47ebef9dff6f50e055f579da/research/cell_federation/memory_router_adapter/feedback/DERIVATION_V1.md)的耦合 1，不推广到任意输入或合同身份。

令 S=4096，Q=S²。每个状态字 X 属于 [0,Q]，编码为 floor((2X+2048)/S)−S。把 signed i16 权重扩展到 64 位。每个隐藏激活以 S 乘偏置加八个乘积得到 a，计算 floor((a+2048)/S) 并裁剪到 ±S。HIA 为避免负数右移含义不同，在分子另加 2³¹，移位后扣除 2¹⁹。因 |a|≤9×S×32768，小于 2³¹，平移后的分子非负。每个输出头以 S 乘偏置加隐藏向量的带符号内积得到原始分数，零也置位。前四个头另裁剪到 ±Q。未把裁剪后的值作为原始分数。

记 Rⱼ 为第 j 个隐藏单元八个输入权重的绝对值和。每个选中头计算 G=Σ|wⱼ|Rⱼ 和 J=Σ|wⱼ|(Rⱼ+S)。严格模式在求激活之前要求 G≤Q 且 J≤2Q。偏置不贡献增益，权重 −32768 先扩展再取绝对值。极限 h=1024 时 G≤2⁴³，J≤2⁴³+2³⁷，输出绝对值至多 1025×S×32768。乘加均在有符号 64 位范围内。两个界都是充分条件，不等价于量化状态有唯一不动点。

## 协议和证据

[原生 HIA](feedback_readout.hepta) · [双构建记录](feedback_build.json) · [任意精度整数参考和入口](feedback_readout.py) · [对照测试](feedback_checks.py) · [结果](feedback_checks.json)

输入为 8 字节标签、8 个小端 u64 状态、完整 HMCELL3 模型。头部版本 1，维度 8，隐藏宽度 h 在 1 至 1024，输出宽度 k 在 4 至 32，刻度 S，权重数 9h+(h+1)k。只接受长度恰好匹配的输入。标签 HMFDR001 仅作诊断，HMFDA001 先核验增益。状态码 1、2、3 分别表示容量长度、非法头部或状态、反馈界拒绝。成功输出 22+k 个小端 64 位字，依次为八个编码、k 个原始分数、四个裁剪驱动、四个 G、四个 J、位掩码和数值合格位。私有缓冲区至少 16+2h 个字。三块内存不能重叠。拒绝时不写输出，工作区可能有中间数据。

- F01 的相邻状态让第一个原始分数从 0 变成 4096。F03 的 G=402653184、J=503316480，诊断保留两份真实答案，严格调用都拒绝。F05 的四个非线性例子都通过。
- 另做 160 组模型和输入，每组执行诊断与严格入口，80 组满足数值界，80 组超界。覆盖最大形状、−32768、32 位全开、两类半格取整、增益或扰动单独超限、恰好等号、输入截断和多余尾字节、输出和工作区短缺。含原始八组及全部边界共 864 次本地原生调用。271 次成功，484 次形状容量拒绝，25 次非法头部或状态拒绝，84 次增益拒绝。每次与独立整数计算比较状态码、有效输出和缓冲区哨兵。
- 仍缺真实的三组输入时钟、持久化的完整权重版本、独立任务消费和语义收益。本次只核验底层数值操作，没有授予调度或结算资格。

## 复算

目录变量指向原分片所在位置。构建工具版本沿用[固定原生工具链](SIGNED_MATH.md)，仅执行原生库。

~~~sh
python3 -B feedback_source.py "$FEEDBACK_EVIDENCE" | cmp - feedback_source.json
python3 -B signed_build.py "$TOOL" "$COMPILER" "$PROBE" "$BINARY64" hm-feedback feedback_readout.hepta
python3 -B feedback_checks.py hm-feedback/kernel.so feedback_source.json | cmp - feedback_checks.json
~~~
