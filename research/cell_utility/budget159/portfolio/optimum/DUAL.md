# 用 256 个非负阈值核对任意 k 列的上界

这里独立核对[搜索](README.md)的结果。令第 i 行的增益为非负有理数 xᵢⱼ，任取 tᵢ ≥ 0。对所选集合 S，每行有

$$
\max_{j\in S}x_{ij}\le t_i + \sum_{j\in S}(x_{ij}-t_i)_+.
$$

对行求和再取最好的 k 个列和，得到所有 k 项组合的公共上界。检查者只需重建增益表，按摘要比对，并用分数计算。阈值允许编码为同一行的列编号或有理数文本，省略项等于零。构造阶段用 HiGHS 最小化该界，检查阶段不依赖求解器。[第一次见证](witness.json)的八个上界与对应可行解有正差，介于 3.93e-18 与 2.42e-17。二次独立重算字节相同。没有把浮点接近零视为精确等式。

约束本身也可能有间隙。取四个顶点的完全图，六行对应边，四列对应顶点，关联位置为 1，其余为 0。任意两列只覆盖五条边。最大的两列之和至少是四列总和的一半，因此上述上界总是至少为每条边 t + (1−t)₊ 之和，至少为 6，取全零即到。见[回归](test_cover.py)。

用同一组输入重建并检查。只在主动移开见证时才调用构造器。

~~~bash
python -B -m budget159.portfolio.optimum.check "$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT" "$OUT"
cmp "$OUT/witness.json" budget159/portfolio/optimum/witness.json
python -B -m unittest budget159.portfolio.optimum.test_cover
~~~
