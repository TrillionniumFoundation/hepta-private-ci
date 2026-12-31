# 第六段的局部写入与物理回读

从 [五段版](lang.py) 的 1B 逻辑像开始，在第 34 层的平铺读出位 [60184,61464) 写入 [160 字节后算子页](../quantity_chain/page.py)。区间以零为起点，字节内低位在先。保持前五段并要求剩余 10,216 位全零，防止静默覆盖其他载荷。

在固定基底上只重算 640 列。新旧相比恰好 1,638,400 个 F32 值不同，局部写与整层重编的字节相同。全部 71,680 位符号匹配，最小绝对分数 0.94414。旧区分数最大漂移 0.04688，不能用位一致推断连续值一致。换回原列逐字节还原。见 [SIX.json](SIX.json)。

在已满足 [原准备流程](README_ZH.md) 的目录内执行。输出供 [后算子验证](../quantity_chain/README_ZH.md) 和 [Rust 编码器](../joint_rust/README_ZH.md) 使用。本步只检查目标层投影，完整顺序网络另行检验。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB six.py "$W/binding"
```
