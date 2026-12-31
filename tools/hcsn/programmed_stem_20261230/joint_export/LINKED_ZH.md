# 反馈子版的顺序执行

读取 [linked 版本](MODEL.json)。一次 CPU 前向应用 38 个双状态块与所有 320 个真实张量。完整覆盖第 34 层的 2,560 个字，以及其余每个标签中 20 个不同位置。测试共 3,820 个地址，各 28 个分数。有效地址 3,300 个，共 92,400 位零误判，最小绝对分数 0.942810。无效地址 520 个，最大绝对分数 0.002747。读出的第 34 层 71,680 字节与 [物理反馈实验](../joint_clock_write/README_ZH.md) 的 learned34.u8 逐字节一致。[完整记录](LINKED.json)保留探针、权重、分数和时序位流的摘要。

本次前向使用与导出相同的逐块重建和 [run.py](../joint_distribution/run.py) 的 dense 函数。随后把相同计算提取到 [arithmetic.py](arithmetic.py) 以便隔离重建。[磁盘两版对照](README_ZH.md)另从 NPY 文件独立执行 284 个地址。二者都没有重测本版本的全部 163,840 个地址或在外部用户流中部署。

```sh
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=1
python3 -IB model.py linked dense --output "$W/binding/linked_dense34.u8"
cmp "$W/binding/linked_dense34.u8" ../joint_clock_write/.local/learned34.u8
```
