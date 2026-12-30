# HIA 有符号感知读出与判决

本轮将 0.1B 干细胞的第一代 PERC 感知读出接到原生 HIA。结果为 **1569 / 1797 正确，87.31%**，与同输入的原有 FP32 读出逐样本相同。这里验证的是读出数值和执行位置。228 个识别错误仍然存在。实验沿用已经看过的 scikit-learn digits 数据，不能据此宣称获得新的泛化增益。

## 从输入到判决

1. 宿主验证父代清单、源码、代次、场和解码器，从磁盘校验并读入 194 个 FP32 张量，跳过已由子代替换的 ink.weight。CPU 先执行输入投影与 24 个 HCSN 层。两个事件解码出 64 维，再拼接由原图提取的 256 维局部边缘。该实验保留边缘旁路，不能证明深层表征相对旁路有增益。
2. 将 320 维输入和 8640×320 模板按最近偶数舍入成 Q24 有符号定点数。实测 70,986 个输入分量和 307,601 个权重为负值。宿主检查有限性及绝对值不超过 1，负责分块、传参、汇集 80 路峰值。HIA 通过借用字节接口读取实际权重。
3. 新增的 hia_readout.hepta 中，path_peak_q24 对每一路 108 个模板逐项计算有符号点积并保留最大值。digit_q48 分别选各类 8 路中的前两名，按 4∶1 合成加权分数，返回十个分数的整型分子和获胜类别。允许同分，按输入类别顺序取首个最大值。最终类别由原生代码写入返回区。
4. 独立的 NumPy int64 矩阵乘法、排序和 argmax 只用于核对。替换成上游 R50 路径时，由 HIA 计算分块点积，宿主累加 3 个块、池化和判决。两条路径使用相同观测和场。均未调用 GPU，未通过标签调整参数。

| 指标 | 新增 HIA Q24 原生读出及判决 | 上游 R50 原生点积与宿主池化 |
|---|---:|---:|
| 原顺序样本数 | 1797 | 前 10 |
| 有效有符号乘加 | 4,968,345,600 | 27,648,000 |
| 原生调用数，剔除控制样例 | 143,760 次取峰和 1,797 次判决 | 255 次矩阵乘法 |
| 独立参考逐值核对 | 143,760 路峰值、17,970 个加权分数和 1,797 次判决全等 | 259,200 个 binary64 局部点积逐位相同 |
| 相对 FP32 的最大绝对类分误差 | 5.398×10⁻⁷ | 2.870×10⁻⁷ |
| 相对 FP64 的最大绝对类分误差 | 1.379×10⁻⁷ | 7.772×10⁻¹⁶ |
| 与任一参考的标签差异 | 0 | 0 |
| 正确识别 | 1569 | 9 |

Q24 控制样例包含全负、最后一行正极值、全负同分、多个最高分并列。R50 另验正负混合。7 个无效调用覆盖两处 Q24 缓冲长度、R50 的 N=0、N=513、输出过短、不可从 FP32 精确提升的有限值与无穷值，全部按约返回错误，返回区保持不变。控制结果不能代替对任意 ABI 输入的形式化验证。

## 有条件的整数证明

记 Q = 2²⁴，X、W 分别为 x、w 乘 Q 后舍入的整数，维度 d = 320。在宿主限制 |xᵢ|、|wᵢ| ≤ 1 时，每个乘积绝对值不超过 Q²，任意累加前缀绝对值不超过 320Q² < 2⁵⁷。权重 4 与 1 合成分子的绝对值不超过 1600Q² < 2⁵⁹。故有符号 i64 足够，初始化哨兵 −2⁶⁰ 严格低于全部有效值。原生函数检查字节长度，整数输入的数值域由调用者保证。不要直接传入任意 i64 缓冲。

对于同一个冻结的 FP32 输入及场，令 L 为全部量化模板的最大整数一范数。展开 x = X/Q + δx 与 w = W/Q + δw，每项舍入误差不超过 1/(2Q)。每个点积相对精确实数点积的误差上界为

    ε(X) = [2(‖X‖₁ + L) + d] / (4Q²)

因为最大值与任意固定次序统计量对无穷范数均为 1-Lipschitz，再按 4/5 与 1/5 凸组合后，每个类分继续满足同一上界。记第一与第二类分的整型分子差为 Δ，则 Δ/(5Q²) > 2ε(X) 足以保持真实数值下的获胜类别。脚本直接在整数域比较 2Δ 与 5[2(‖X‖₁ + L) + d]，避免用浮点近似决定是否通过。全部 1,797 个输入均严格通过，最大 ε 为 6.952×10⁻⁷，最小可见类间隔为 5.167×10⁻⁵。这个证明只覆盖既定读出输入到判决的量化，未覆盖宿主隐藏层误差、观测噪声或未来输入。

## 主线和分支证据

- 本仓库主线的[固定增益线性核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/cell_graph_20261229/build_hia_fixed_gain_linear.py)和[既有 HIA 适配要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_theta_20261229/HIA_INTEGRATION_REQUIREMENTS.md)不足以表达这里任意有符号模板的密集点积。[参数场进展](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md)指向了另一条浮点路线。
- 公开主线 [R50 发射器](https://github.com/TrillionniumFoundation/Hepta/blob/632c7a928a762b2de842fed56f4d658ad07ff675/hepta/hia_binary64_gemm.py)限定[完整 HIA 源码](https://github.com/TrillionniumFoundation/Hepta/blob/632c7a928a762b2de842fed56f4d658ad07ff675/hepta/hia_binary64_gemm2x128_reference.hepta)身份，选择 r50-gemm2x128-f32lifted-rne-v1。输入必须为可由有限 binary32 精确提升的 binary64。每次两行，K=128，1≤N≤512，逐 k 先乘后加，SSE2 不做融合。320 维拆为 128、128、64，末尾补 64 零。8640 个模板分为 16×512 加 448，故每两样本调用 51 次。比较参考逐 k 分开乘加，另与常规矩阵乘法比较最终误差。
- [借用字节 ABI](https://github.com/TrillionniumFoundation/Hepta/blob/632c7a928a762b2de842fed56f4d658ad07ff675/hepta/hia_native_byte_abi.py)每个范围至多 1 MiB。新核每路模板恰占 276480 字节，观测 2560 字节，路输出 8 字节。第二核输入 640 字节，输出 88 字节。调用者持有有效、对齐的连续内存，输出区独立可写。
- 公开研究分支另有 [v10 F64 读出](https://github.com/TrillionniumFoundation/Hepta/blob/da1756d9ee9a7b60e6418c8b63ab43edc07a093d/examples/hia_f64/hcsn_readout_v1.hepta)、[v11 投影子集](https://github.com/TrillionniumFoundation/Hepta/blob/da1756d9ee9a7b60e6418c8b63ab43edc07a093d/docs/hcsn_projection_subset_v1_abi.json)及 [166 参数序列](https://github.com/TrillionniumFoundation/Hepta/blob/da1756d9ee9a7b60e6418c8b63ab43edc07a093d/docs/hcsn_full166_sequence_v1_abi.json)。后两份 ABI 标为源码阶段。将其中 v10 读出送进本次固定主线汇编器，首行被拒绝，支持范围为 v6 至 v9。因此没有将这些分支程序计为本次运行证据。
- [Android ARM64 标量后端](https://github.com/TrillionniumFoundation/Hepta/blob/632c7a928a762b2de842fed56f4d658ad07ff675/hepta/hia_android_arm64_scalar.py)明确拒绝 foreign_buffer_exports。[ARM64 浮点实验](https://github.com/TrillionniumFoundation/Hepta/blob/e6ddf308521209e7f1061a169a38da5963693a83/experiments/hia_arm64_binary64_leaf_20261224/README.md)只覆盖有限数加法的特定接口。这里的原生实测限 Linux x86-64，手机端还需要支持循环和缓冲所有权的后端及真机运行。

## 复现

在本仓库根目录下运行。准备公开 Hepta 的上述固定提交源码目录 HEPTA_SRC、已写入的父代目录 STEM_ROOT、由 field_edit.py 生成的子代目录 FIELD_ROOT。Python 环境需含 NumPy、SciPy、scikit-learn，系统需提供 GNU ld、Linux x86-64 与 SSE2。输出路径必须尚未存在。

```bash
D=tools/hcsn/renewal_organ_20261229
OPENBLAS_NUM_THREADS=1 PYTHONPATH="$HEPTA_SRC:$PWD" \
  python -B "$D/hia_readout.py" --root "$STEM_ROOT" --size 0.1B \
    --field "$FIELD_ROOT/0.1B.field.npz" --samples 1797 --r50-samples 10 \
    --out hia_readout_replay.json
```

运行时在临时目录重新汇编，核对两个机器目标文件的 SHA-256，重建并核验共享库后再执行。无需下载或保留 ELF。hia_readout.json 记录本轮源、Core、目标文件、共享库、输入与输出摘要。hia_readout_audit.json 记录 65 个公开编译器文件的 Git blob 身份、分支材料摘要和跨版本拒绝结果。更换 BLAS、批大小或链接器可能改变观测或共享库摘要，比较时应同时核对本次输入身份及各路径内部的数值断言。
