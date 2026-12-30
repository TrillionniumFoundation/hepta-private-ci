# NDU 保存输出与匹配目标的曲率符号诊断

2026-12-30，America/New_York；完成于 03:30:59。此检查独立扩展既有目标无关区间诊断，原三个冻结文件不变。

## 结论

将 16 件原 validation/test 重建与冻结 targets 配对后，图像的目标依赖曲率因子有 **95.0036%–95.7908% 坐标严格为正**、**4.2092%–4.9964% 严格为负**，没有跨零未决项。original 分支每组 64/64 样本含负坐标；context 分支 validation 有 2/64 样本全正，test 有 1/64。语音有效坐标全部严格为正，八组均 64/64 样本全有效坐标为正。

因此，[统一区间](NDU_DECODER_DOMAIN_DIAGNOSTIC.zh.md) 仅覆盖图像约 34%–36% 坐标，不能推出目标依赖条件也只覆盖这么多；实际后者约为 95%。但这也**没有证明整个末层、训练域或权重编辑预算已经凸**。

严格包络对象是**已保存 binary64 输出与原运行归一化 targets 所定义的标量多项式**。它不是精确实数网络激活证明，也不是共享参数 Hessian 的谱证明。[完整结果](NDU_DECODER_TARGET_CURVATURE_RESULT.json)

## 数学对象、算术与分类

对逐坐标 MSE，取精确函数关系时有

\[
\ell''(z)=2s(1-s)k_\sigma(s,t),\qquad
k_\sigma=-3s^2+2(1+t)s-t,\qquad s=\sigma(z),
\]
\[
\ell''(z)=2(1-v^2)k_{\tanh}(v,t),\qquad
k_{\tanh}=1-3v^2+2tv,\qquad v=\tanh(z).
\]

本次把 s/v/t 取为保存输出和匹配 targets 的存储浮点数。正的平均或有效 mask 归一化不改变逐坐标符号；没有从 rounded output 反推原 preactivation 并忽略误差。

每个加、减、乘都用独立 NumPy binary64 基本运算，随即对两端作朝负/正无穷的 nextafter；乘法取四个端点积的最小/最大值后向外扩。常数 1、2、3 可精确表示，初始点区间退化到存储数。因此在 IEEE-754 基本运算/nextafter 语义成立且无溢出的前提下，可逐步归纳得到实数多项式值的包含区间。脚本检查 binary64 精度、nextafter 正 subnormal 保留、有限输入和中间区间；没有融合多项式求值。

主分类是下界 > 0 为正、上界 < 0 为负，其余未决（含可能精确零）；没有容差放宽。样本互斥分类为：全有效坐标正；否则含至少一个已证负坐标；否则未决。语音只计算有效 mask 坐标，padding 排除。

每组另取 64 个确定性等距坐标及区间极值坐标，用 Fraction 精确有理运算交叉核对，共 **1,056 点**全部通过。全体包络的依据是逐运算包含性，不是抽样。最大区间宽度约 **4.9961e-15**，此次所有坐标均已分成正/负，没有未决。

## 图像结果

每组 50,176 坐标、64 样本。样本列依次为“全正 / 含负 / 未决”。

| 分支 | split | 正坐标 | 负坐标 | 未决 | 样本分类 |
|---|---|---:|---:|---:|---:|
| original_mean | validation | 47821 (95.306521%) | 2355 (4.693479%) | 0 | 0 / 64 / 0 |
| original_mean | test | 48064 (95.790816%) | 2112 (4.209184%) | 0 | 0 / 64 / 0 |
| original_ndu | validation | 47822 (95.308514%) | 2354 (4.691486%) | 0 | 0 / 64 / 0 |
| original_ndu | test | 48064 (95.790816%) | 2112 (4.209184%) | 0 | 0 / 64 / 0 |
| context_mean | validation | 47790 (95.244739%) | 2386 (4.755261%) | 0 | 2 / 62 / 0 |
| context_mean | test | 47669 (95.003587%) | 2507 (4.996413%) | 0 | 1 / 63 / 0 |
| context_ndu | validation | 47794 (95.252710%) | 2382 (4.747290%) | 0 | 2 / 62 / 0 |
| context_ndu | test | 47672 (95.009566%) | 2504 (4.990434%) | 0 | 1 / 63 / 0 |

单坐标负曲率不单独推出共享权重的汇总 MSE Hessian 存在负特征值；不同样本项与隐藏设计矩阵都影响参数曲率。本轮没有该设计矩阵或总体 Hessian。准确结论是这些分支未在全部保存样本上满足“每坐标正”的易验证充分条件。

## 语音有效 mask 结果

validation 有 190,330 个有效坐标、71,814 个 padding；test 有 180,493 个有效坐标、81,651 个 padding。padding 不参与本次曲率。全部有效坐标严格正；最小下界约 **0.817235080138** 是 k 因子的界，不是损失 Hessian 最小特征值。

| 分支 | split | 坐标：正/负/未决 | 样本：全正/含负/未决 | 全组 k 下界 | 全组 k 上界 |
|---|---|---:|---:|---:|---:|
| original_mean | validation | 190330 / 0 / 0 | 64 / 0 / 0 | 0.962172600274 | 1.016912848470 |
| original_mean | test | 180493 / 0 / 0 | 64 / 0 / 0 | 0.976873841280 | 1.006847946595 |
| original_ndu | validation | 190330 / 0 / 0 | 64 / 0 / 0 | 0.962174705265 | 1.016913099819 |
| original_ndu | test | 180493 / 0 / 0 | 64 / 0 / 0 | 0.976874610648 | 1.006847912257 |
| context_mean | validation | 190330 / 0 / 0 | 64 / 0 / 0 | 0.817235080138 | 1.027513554072 |
| context_mean | test | 180493 / 0 / 0 | 64 / 0 / 0 | 0.922858246706 | 1.005169611800 |
| context_ndu | validation | 190330 / 0 / 0 | 64 / 0 / 0 | 0.817280950031 | 1.027513088731 |
| context_ndu | test | 180493 / 0 / 0 | 64 / 0 / 0 | 0.922859773943 | 1.005169555145 |

## 输入身份、执行与范围

来源 commit 固定为 `82655405824dbd8bd56d55fd86ae0d11ae35d849`。沿用原 RESULT、NORMALIZED_INPUT_IDENTITIES、SOURCE_FREEZE 与 [冻结 provenance](NDU_DECODER_DOMAIN_PROVENANCE.json)，逐文件 generation 见结果 JSON。四分支复用同一批**已暴露开发集**，没有新增 pristine test。[原 RESULT][result]

只读既有 CHILD_COMMAND 明示 inputs root 的 manifest 与六件 validation/test 原始字节文件。manifest 为 90,792 B，SHA256 `c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b`。六件原输入合计 **1,149,440 B**，各 bytes/SHA 在结果 JSON；没有读取训练原数据。

归一化逐步复现 `u8 -> Torch float32 /255 -> float64` 与 `s16le -> Torch float32 /32768 -> float64`，然后验证 target 的完整 shape/dtype/device/SHA 等于原 normalized target 和 source；lengths SHA 同样匹配，原输入 padding 为零。不能用另一种精度归一化后仍声称身份相同。[原 loader][data] [归一化身份][normalized]

16 件原预测共 20,055,024 B，全部先验证 bytes/SHA，再使用 `torch.load(..., weights_only=True, map_location="cpu")`；generation、rows、shape、原 MSE/continuation 与 mask 全部核对。没有放宽安全加载限制，也没有改变原 MSE。

ROG job `1a2c612e9dc-49c7-1f622` 已 succeeded / exit 0，stdout 完整 32,721 B、stderr 0，无自动重试/超时。Python 3.12.3、NumPy 2.3.5、Torch 2.9.1+cpu；单线程，CPU 0.850045 s、wall 1.003324 s，CPU 上限 30 s、外层超时 60 s。[执行回执](NDU_DECODER_TARGET_CURVATURE_RECEIPT.json)

**0 模型前向、0 训练、0 编辑、0 求解器、0 HIA/native 调用。** 没有加载模型权重、扩展数据集或发布 targets/重建/逐坐标曲率。私有路径仅以结果/输入根别名表达。这段诊断耗时不是训练速度证据。

## 剩余证据

训练 reconstruction/hidden/preactivation 不在原保留清单中；CURRENT 权重可定位，但不能代替给定训练输入上的隐藏缓存。原 Predictor.forward 只返回 reconstruction，checkpoint 是 model/head state_dict。[保存实现][models]

进入冻结特征末层编辑仍需同一 checkpoint 与训练输入的设计矩阵、preactivation、显式预算及其全域激活/曲率界。本次单点筛查不构成该证书，也没有执行这一后续前向。

## 冻结交付

| 文件 | bytes | SHA256 |
|---|---:|---|
| NDU_DECODER_TARGET_CURVATURE.py | 15,171 | `ae4e1452973c9e1ce43e5ebdd627d904c1a78b1deb92b11a39c36f9f75c5b9a5` |
| NDU_DECODER_TARGET_CURVATURE_RESULT.json | 32,721 | `d20c4631d9824469becd5c4a0495da143010551b54685f2e285f2f362e21acbf` |

脚本接受 `--results-root` / `--inputs-root` 指向操作员已有的固定来源，身份不匹配会退出。原目标无关诊断三个文件已再次核对 SHA 未变。

[result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json
[normalized]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/NORMALIZED_INPUT_IDENTITIES.json
[data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_data.py
[models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py
