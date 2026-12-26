# 端上 HIA 矩与离线重算完全匹配，逐项扫描较慢

[源程序与方法](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8b896470aa2833246ce72803c86793edfad764cd/qualification/trajectory-useful-learning/hgm.md) · [本线执行入口](native.py) · [模型](native.json) · [纳秒](native_cost.json) · [增量更新对照](STREAM.md)

在[既有语料](README.md)的 00–15 号分片上，使用种子 41。每份的特征和真实标签只传给同机临时进程，聚合传输的可选单位为 13,720 字节的上三角与标签统计。包含 48 个经量化的激活及常数坐标。此程序在 Python 中训练八端基础模型、计算隐层，原生 HIA 做全部二阶矩和类别和，Python 复算并求解头。没有把拟合、授权、消费和撤回全部迁入 HIA。未发送原始对话，派生矩不具备匿名保证。

* 16 段共 190,147 行，逐文件 1,715 个返回值与标准双精度精确矩全等。乘积矩除 2²⁴，标签和除 2¹²。由截距列额外检查记录数和各行标签总和恒等式。按总和做一次岭惩罚。
* 从 8 到 16 个来源的九个合并版本，每版权重与之前的冻结摘要一致。每版在全部 47,470 个测试位置与直接重建的读出比较，合计 427,230 次比较，动作差异 0。重复使用同一面板不增加样本量。去重后最后一版为 1,251/4,700 段全对，调用 9,067/16,950。扣掉 15、11、08 三份矩后的参数摘要和两套计数也一致。
* HIA 原生调用合计 10.307 秒，含隐层计算、装帧、进程往返和回读共 12.435 秒。九次矩相加与解算另需 0.00185 秒。使用相同表示的 NumPy 单文件初始化合计 0.569 秒，还包括逐份求头。两种方法的接口和辅助工作不同，不宜作语言本身的速度归因。上述时间均未含旧表示训练与对照评估。HIA 的朴素实现每个标量重读所有行，成为本次开销的主要部分。
* 在全新工作区重建时，最初只拉取了所选源码，缺失 Hepta 文档内的 HIA_CORE_LOWERING_ABI.json，无法生成种子程序。按固定版本补齐后，自举用时 14.100 秒，独立编译器摘要与原[工具链](../REPRODUCE.md)相同。自举与执行分开计时。

按工具链文档准备 CHAIN、HEPTA、CC_HIA。CHAIN 工作树取上列公开版本，需包含 f11f84e8 的资格对象。按首次评估生成 TMOUT。命令从私库研究目录发出。

~~~sh
(cd "$CHAIN" && bash scripts/project-preflight.sh)
python -B -m ticket.native "$TMOUT" "$CHAIN/qualification/trajectory-useful-learning" "$CHAIN" "$HEPTA" "$CC_HIA" "$TMOUT/ncost.json" | cmp - ticket/native.json
python -B -m unittest ticket.test_native
~~~
