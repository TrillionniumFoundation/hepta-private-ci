# HIA 原生稀疏计数全部一致，耗时仍高于稀疏数值库

[公开程序与证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d8af4230a6d7871bcbb036a3162e13f42acb22e2/qualification/trajectory-useful-learning/hsc.md) · [回放](hsc_replay.py) · [各批摘要](hsc.json) · [计时](hsc_cost.json) · [词典选择与最终权重](SELECT.md)

[前一版原生程序](BLOCKED.md)用于 49 维有符号密集行。这里输入输出均改变，不对二者的总时间直接求加速比。用 08–13 六份公开对话训练两个阶段，各有 512 个二元词位和 143 个结构位。只传严格升序的非零位置与一个工具标签。共 12 批，71,350 行，1,665,888 个置位，编码 3,617,272 字节。每批输出 442,780 字节。聚合前扩展至可精确容纳计数的浮点数。

每批的 655×655 共现矩阵与 655×10 标签矩阵均与独立矩阵乘法完全相同。校验常数列、对角及分组总数。最后按原有系数解两个带截距的岭头，组合词典与权重摘要均和冻结模型完全相同，两个最大元素残差为 4.37×10⁻¹¹ 与 4.09×10⁻¹² 以内。独立重新编译并重跑整套流程，非计时结果逐字节匹配。

|同一端单次运行|毫秒|
|---|---:|
|从选定输入得到两个阶段的稀疏矩阵|58.8|
|数值库从这些矩阵直接求统计量|271.3|
|HIA 帧编码|10.2|
|隔离进程往返，含全部原生调用|1455.9|
|其中原生调用合计|1190.1|
|输出解码与检查|147.4|
|编码至解码|1613.6|
|后续归并和线性求解|66.9|

HIA 端原生调用本身已慢于稀疏库。原生计算与往返不可重复相加。计时还单列编译、数据加载、筛选和最终线性求解。往返走一个子进程和十六进制 JSON，计算段使用锁定的编译器，父进程 CPU 时间不含子进程。这里只替换构造矩阵的一步，未把旧 BP、选词、校准或动态路由搬进 HIA。原生程序没有启动服务或接收支付。

复算需要先按[数据准备](SPARSE.md)生成缓存，并提供公开端源码、工具链及编译器。

~~~sh
(cd "$CHAIN" && bash scripts/project-preflight.sh)
python -B -m ticket.hsc_replay "$TMOUT" "$CHAIN/qualification/trajectory-useful-learning" "$CHAIN" "$HEPTA" "$COMPILER" "$TMOUT/hsc_call.json" | cmp - ticket/hsc.json
python -B -m unittest ticket.test_hsc_replay ticket.test_selection_records
~~~
