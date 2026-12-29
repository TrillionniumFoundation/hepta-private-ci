# 物化权重的准入复核

[旧版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0feda30e3a71c9f54da1efc1d9b8133558434813/tools/hcsn/renewal_evidence_20261228/plasticity.py)在写入后以 F64 重算实际 F32 差、保护位移和正则化损失。此举能发现候选从高精度转为 F32 时的大部分误差。[历史参数场更正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/NUMERICAL_STATUS.md)促使本轮检查准入本身的舍入误差。

**可重现的边界。** 旧权重为一行两列的零向量，目标行是 $(1,2^{-30})$，输入为二阶单位阵，目标为该行转置，惩罚为 0。编辑幅度的平方为 $1+2^{-60}$。预算为 1 且不保护任何键时，应拒绝完整步长。另一例预算为 2，以同一个目标行作为保护键，容差为 1，保护位移也恰好是 $1+2^{-60}$。两例的 F64 计算均舍入为 1，旧程序接受整步。

**修补。** [新检查器](../../tools/hcsn/renewal_evidence_20261228/exact_admission.py)将已经转换的实际机器值表示成分母为二次幂的整数比。对同一数组先统一分母，以任意精度整数计算乘积、加和、偏差、平方误差。最后检验 $\|W'-W\|_F^2\le B^2$、$\max |P(W'-W)^T|\le\epsilon$ 和 $L(W')+\lambda\|W'-W\|_F^2<L(W)$。原有 F64 筛选通过后，三项都精确成立才允许写入。两例首次候选分别未通过预算与保护检查，折半后通过。

这只认证 [NativeGate.edit](../../tools/hcsn/renewal_evidence_20261228/plasticity.py) 接受的线性头权重，针对传入的有限精度机器数。前置筛选可能保守拒绝，搜索不保证找到所有可行候选。不能推断未列出的保护样本、上游语义及其他写入器也满足这些约束。精确计算比纯浮点成本高，适用于有限头部与给定校验集。

**复算。** 四个新增单元测试含上述两个回归、严格下降相等边界、最小次正规数乘积和 128 组独立逐标量有理数对照。合并原准入和会话测试共 15 项通过。重新编译 HIA 并运行完整资格检查，[新回执](HIA_EXACT_RESULTS.json)有五组新增判断，各项通过，去除新增字段后与[旧回执](HIA_RESULTS.json)逐项一致。精确检查在 Python 宿主执行，HIA 仍负责固定点插值、步长上限和独立点积部分。

~~~bash
M=tools.hcsn.renewal_evidence_20261228
python3 -B -m unittest "$M.test_exact_admission" "$M.test_plasticity" "$M.test_session"
OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/../Hepta" python3 -B -m "$M.qualify_hia"
~~~
