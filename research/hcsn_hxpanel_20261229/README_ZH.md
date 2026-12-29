# 两级更新器与三档 PRED 物理读出

**只封存了前瞻预测，未对未来结果作判断。** 2026-12-29 07:32:00 UTC 至 2026-12-30 13:54:14 UTC 是第二组的独立计分窗口。它与第一组时间部分重合。两组不能合并当作独立重复。

- [协议提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1545bbdd521bfd538a914b56ce8f5ee64a4fd856)固定 11 个对照、四种开关组合、先预测后更新顺序和失败判据。
- [预测提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3c8883177243ef80fe3a89fde5e668ad485ae7ad)于 07:31:00 UTC 生成。按[历史面板](../hcsn_forward_panel_20261229/CONTEXT.json)计算 31 仓、67 个工作流、最多四步、每流 15 个可能历史前缀。将 1,005 个预测位置压缩为 297 种最后 16 步的不同序列，未按后续结果挑选。
- [事前记录](PREDICTIONS.json) SHA-256 为 `2c3ca5c17408c098b0ce7f9e32cf87fe25cf914cea1598bc66c1db6c240e3295`。三个规模均对各自 297 个输入做完整 CPU 前向并验整件字节摘要。0.1B 的 297 份 Q24 隐层向量与更早的预测承诺逐个吻合。各档各有 881 个不同的物理行文件，计入四格重复前共 3,564 次写入内容的生成和读回。重用同一摘要的文件。
- 主臂与仅内层相比，每档均有 287 种输入的 Q24 预测值改变。尚不能由此认定改进。主臂与只读混合的最大差仅 6.035×10⁻⁷，写入本身增加信息的说法没有依据。仅外层与两层都关的负对照逐一相同。
- HIA 执行有界整数权重更新和读出行的 F32 位级改写。HX 状态、151 维 θ 低通、前向矩阵、调度和计分仍由 Python、NumPy 与 SciPy 驱动。采用的是逐窗的有限代更新，不验证长期开放学习或生产身份。

## 复现

MAIN 指向固定 58ec5767 主仓检出，KIT 指向 HCSN_Stem_CPU_20261229.zip 解压根，HIA 编译器包必须可导入。生成目录应新建。完整运行需三档权重解码与前向。

```bash
export OPENBLAS_NUM_THREADS=4
M=tools.hcsn.hxpanel_20261229
R=research/hcsn_hxpanel_20261229
HX_ROOT="$MAIN" python -B -m unittest "$M.test_hx" "$M.test_judge"
python -B -m "$M.encode" "$KIT" work/hidden
python -B -m "$M.forecast" "$MAIN" work/hidden work/rows work/local.json
cmp work/local.json "$R/PREDICTIONS.json"
```

相同输入下更换 BLAS、HIA 编译器或批次形状，仍需重新验证摘要。验证器单测使用构造的结果检查分组、覆盖、时序以及重复 ID 拒绝，未把这些结果写进试验。

## 计分

窗口闭合后，在本研究分支根目录对完整的公开运行记录执行以下命令。

```bash
python -B -m tools.hcsn.hxpanel_20261229.judge capture.json
```

每仓分片需连续覆盖全部区间。分片有精确起止、公开检索总数、页数和已冻结工作流的记录，每项按运行 ID、工作流 ID、创建 UTC、更新 UTC、结论、尝试次数排序存放。每个时段分页收齐后才保留目标工作流。缺少数据的仓保留为空，不给出稳定收益通过结论。分层计分先按流，再按仓，最后跨仓等权。每个对照保留最差退化的仓。任一预定差值上界非负，均不得晋级。
