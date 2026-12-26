# 两台设备都从公开原文开始

[重建程序](talk_machine.py) · [x86](talk_machine_x86.json) · [ARM](talk_machine_arm.json) · [同编码实验](TALK_WIRE.md) · [Chain 分组价格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d9579b6fdc74983d963a594329bf7bc88fcf2369/qualification/trajectory-useful-learning/circuit_transfer/RELAY_GAME.md)

[先前复算](TALK_PEER.md)从共享矩阵开始。随后补齐 Mac 缺失的公开数据文件，在两端各自新建空临时目录，从相同版本的 20 个公开 Git 对象开始重建。逐个验证大小、Git 对象身份、固定编码器和第一轮投影摘要。两个训练和验证稀疏矩阵分别按行界、列和值的有符号 64 位小端整数计算摘要。另核对训练标签、来源和验证标签。两端所有这些摘要一致，Mac 此前从原文得到的两张矩阵和三个向量与传输投影的逐项比较也都无差异。

**两机的全部 42 种方案的有序决定摘要、两项正确数、每份统计负载长度与 80 个撤回长度都相同。** x86 上的 zlib 版本为 1.3.1，ARM 为 1.2.12。两份报告的 report 对象除版本字符串外相等，没有比较每个压缩包的逐字节内容。ARM 这条程序仍有 5,589 次浮点警告，相关稀疏乘法核对见上文先前复算。数据版本、代码和操作者相同，此处提供复现性证据，未产生两个独立来源或新的泛化样本。

在相同的业务目标下，Chain 另按 31 个对齐的区间计算 677 种分区。已知链路和撤回分布时，成本最低的只有直接上传和合成一组。未知时，最小化最坏额外成本的固定分法会混合大小。该结论以汇集者可合法保留原始统计、不会随贡献撤回而离线为前提。

环境与 [固定来源](TALK_SET.md) 相同。两边各自重建时只使用可本地读取固定提交的工作副本，程序在结束时清理本次新建的投影目录。四项跨设备记录检查通过。

~~~sh
python3 -B talk_machine.py "$TM_REPO" "$ENCODER" clock.json > observed.json
python3 -B -m unittest test_talk_machine test_talk_peer
~~~
