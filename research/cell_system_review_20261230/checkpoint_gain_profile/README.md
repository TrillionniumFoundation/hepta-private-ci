# 原资格 checkpoint 的精确有理增益 profile

日期：2026-12-30。本目录读取原 main Direct Stem V2 smoke 资格运行保存的实际 checkpoint，从不可变 F32 字节计算矩阵范数，并将其接入 [完整 block 参数增益推导](../HCSN_PARAMETER_GAIN_DERIVATION.md) 的 P3–P12。它没有加载或执行模型，没有训练，没有调用 HIA 小增益核，也没有重新执行原资格任务。

**唯一一次分析 `run_001` 通过：32 个 tensor、37,212 个 F32 标量全部通过身份、形状和有限性检查。** 由观测范数定义的共同研究参数域给出理想实数状态推进上界：

\[
E^+\le\gamma E+\alpha d_\theta,\qquad
\gamma\approx0.9878046255836508,\quad\alpha\approx8.8875.
\]

普通状态最大范数的单步比较增益约为 **590.0388231**，没有小于 1；加权范数换回普通范数的常数约为 **48,304.18349**。因此这里既有可证明的条件初态遗忘，也有很大的保守瞬态常数。真实学习器 G 的 β、p 仍为 `null`，没有闭合学习反馈或生产采用资格。

文中十进制数只用于阅读。全部作决定的数值使用精确 `Fraction` 或整数比较；分子和分母保存在 [PROFILE.json](run_001/PROFILE.json)。

## 1. 输入身份及公开范围

固定源码 commit 为 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`，source profile 为 `direct-renewal-stable-gap-3e9df1af-v2`。原资格记录是该 commit 下的 `research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/actual/results/QUALIFICATION.json`，其身份由 [INPUT_IDENTITIES.json](INPUT_IDENTITIES.json) 固定。

| 输入 | 字节数 | SHA256 |
| --- | ---: | --- |
| 私有 `initial_loader_parameters.npz` | 157442 | `d59e434f008efeb3db4d28a8e9049cebb817fb79a74fb01b3782960aba3d58f8` |
| 私有 `manifest.json` | 45004 | `07b07c831f4990e2ce0875298184f79524eb4803f5a239b62b9516ffd728d6ee` |
| 公开 `INPUT_IDENTITIES.json` | 11407 | `91dc5abc2d10c6db408ff040e22e2f1e1bf2f4d90e55d233af76b57519776c5f` |

原件由 root 从既有 ROG 文件按固定版本读取并核对，临时副本位于 `/tmp/hepta-cell-rsi-0a2c/checkpoint_gain_private/`。本脚本以只读方式读取它们；运行后两个整文件 SHA 再次核对一致。原始 tensor、私有 manifest 及 NPZ 均未写入本目录，不加入 Git 或 Library。公开内容限于已有 identity、聚合范数、条件界、脚本和运行记录。

原 manifest 将这些参数标为解析构造的 smoke 初始化。37,212 是实际物化标量数，不是知识规模、训练获得的能力或泛化能力的测量。

## 2. 严格解码与验证

[derive_checkpoint_gain.py](derive_checkpoint_gain.py) 只使用 Python 标准库：`zipfile` 读取 NPZ，`ast.literal_eval` 解析 NPY header，`struct.iter_unpack('<f', ...)` 解码原始 F32。它不导入 NumPy、Torch 或其他模型框架。

程序先固定整文件 SHA，再要求成员集合恰好等于公开 inventory 的 32 个名字，不允许重复成员或额外成员。每个成员必须是已知的 ZIP_STORED、NPY v1.0、`<f4`、C-order；header、shape、payload 长度和所有数值有限性均经过检查。每个原始 payload SHA 同时与公开 inventory 和私有 manifest 对照；总标量数、非零标量数和 NPY 总字节数也进行核对。

通过后的结果是 32 个 tensor、37,212 个有限标量，其中 36,992 个非零。完整逐 tensor 身份与聚合记录保存在 [TENSOR_VALIDATION.json](run_001/TENSOR_VALIDATION.json)。二进制 F32 可精确嵌入 Python 二进制 float，再由 `Fraction.from_float` 精确表示；矩阵绝对行和的加法及取最大值均在有理数上完成，没有使用浮点求和近似。

原 manifest 中的 chunk 文件并不是此次 NPZ 内的同名 tensor-shaped NPY 成员。本次核对两份整文件与原始 tensor payload，不声称重新读取或重新计算原 chunk 文件 SHA。原资格 inventory 总摘要也仅保留为引用身份；没有在不知其历史序列化合同的情况下冒称重算。逐个原始 tensor 的 32 项 SHA 已全部实际核对。

## 3. 观测范数与研究参数域

两个 block 的观测最大绝对行和相同，但原始 tensor 的不同身份仍分别保存，未据范数相同把它们当作相同权重。

| 参数种类 | block 0 矩阵 ∞ 范数 | block 1 矩阵 ∞ 范数 | 两层各自 bias ∞ 范数 |
| --- | ---: | ---: | ---: |
| drive | 1.809695145930164 | 1.809695145930164 | 0.2496988624334335 |
| time | 0.9048475729650818 | 0.9048475729650818 | 3.552182435989380 |
| gate | 0.9048475729650818 | 0.9048475729650818 | 2.5 |
| out | 0.008000000379979610 | 0.008000000379979610 | 0 |

本次直接使用这些精确观测范数作为各层的矩阵与 bias 上限，定义以零为中心的共同研究参数域 Θ。没有在查看结果后缩小、放大或调优 caps。input projection、配置与层数/宽度固定，heads 不属于本次 recurrent state 映射的反馈输入。

这是一个数学分析域，**不是现有生产 mutation policy，也没有证明真实 G 的每一步留在域内**。例如 out bias 的观测上限为零，因此本次 Θ 将其限制为零；若未来允许它变为非零，必须事先声明并重新计算对应域。P6 保留一般 bias 扰动项是有效的保守界，不意味着零上限允许非零更新。

参数距离沿用原稿 P1：各层矩阵差的最大绝对行和及 bias 差最大绝对坐标的共同最大值。它不是逐元素最大权重差。合法状态盒为每层 `[0,1]^(2*64)`，两条轨迹需接收相同有限外部输入，并在每次 token 状态推进中使用确定的参数快照。

## 4. P12 精确包络及 RMS 的 8001

配置是 2 层、宽度 64，`rms_eps=1e-6`、`dt_min=0.05`、`dt_max=1.0`。脚本使用 JSON 解码后这些 Python float 的精确二进制有理值，不将它们替换成理想十进制分数。

RMS 需要的整数常数是

\[
N_{\rm RMS}=\left\lceil\sqrt{64/\epsilon}\right\rceil=8001.
\]

不能盲取 8000，因为对实际配置值，精确计算给出

\[
8000^2\epsilon-64=-\frac{3339}{1152921504606846976}<0.
\]

8001 的平方通过上界检查，8000 通过不足检查，因而 8001 是此定义下的最小整数。`B=ceil(sqrt(64))+1=9`。

源配置的默认残差尺度为 `2**(-.5)`。分析采用其保守有理上界 `rho_bar=1`；这没有修改模型配置，也没有把实际残差尺度替换为 1 执行模型。其它 P12 常数为

\[
q_l=\frac1{1+\Delta_{\min}/2}\approx0.975609756097561,
\quad L_d=\frac34,
\quad L_t=\frac{\Delta_{\max}-\Delta_{\min}}4\approx0.2375,
\]
\[
r=\frac{1+q_l}{2}\approx0.9878048780487805.
\]

P3–P6 的逐层 K、U、G、V、R、S、J 及全部精确分数保存在 PROFILE。两层相同的观测范数给出相同的逐层界；例如 `K≈12578.95344`、`S≈0.04682927052`、`J≈5.244100023`。

## 5. 普通范数、加权范数与最小包络步数

P7 的参数传播系数为 `D₁=0`、`D₂≈5.244100023`。最终 hidden 的参数系数还可递推到 `D₃≈3461.564544`，但状态参数列只需要各层自身输入对应的 D。

由 P8 得到以下显示近似：

\[
T\approx\begin{pmatrix}
0.9756097561&0\\
589.0632133155&0.9756097561
\end{pmatrix},\qquad
A^{\rm par}\approx\begin{pmatrix}8.8875\\65974.177513513\end{pmatrix}.
\]

普通最大范数下的比较式是

\[
\|\delta S^+\|_\infty
\le\|T\|_\infty\|\delta S\|_\infty+
\|A^{\rm par}\|_\infty d_\theta,
\]

其中 `||T||∞≈590.0388230716`，`||A^par||∞≈65974.177513513`。这些是保守解析上界，没有测得实际全模型 Jacobian 等于这些数。

按原稿递归构造共同权重，得到

\[
v\approx(1,48304.1834918690),\quad
\gamma\approx0.9878046255836508,\quad
\alpha\approx8.8875,\quad C=v_{\max}/v_{\min}\approx48304.1834918690.
\]

这里 α 使用 `E=max_l e_l/v_l` 的单位。实际 G 若采用普通状态范数，β 必须相应换算；不能把较小的加权 α 与未经换算的 β 组合。

在相同外生参数路径、相同输入且无学习/环境反馈的条件下，普通范数初态误差满足

\[
\|\delta S_n\|_\infty\le C r^n\|\delta S_0\|_\infty.
\]

脚本以精确整数比较 `C_num*r_num**N < C_den*r_den**N`，先倍增定位区间，再二分并核对相邻两个整数。**最小非负整数 N 为 879**：

| 指数 | 几何包络的显示近似 | 已实际完成的精确判断 |
| --- | ---: | --- |
| 878 | 1.0122060481331974 | `C*r**878 >= 1` |
| 879 | 0.9998620719364511 | `C*r**879 < 1` |

共执行 23 次精确整数比较。结果保存于 [MINIMUM_HORIZON.json](run_001/MINIMUM_HORIZON.json)，只保存可重算的 C、r、指数及判定，没有序列化约 5.1 万 bit 的幂分子/分母。879 是这一个保守包络首次低于 1 的位置，不是实际模型达到稳定、学习成功或任务改善的实测时间。

## 6. 向上 Q24 量化与尚缺的 G

对每个精确非负分数 x，脚本使用 `ceil(x*2**24)`，并精确检查 `x≤raw/2**24<x+2**(-24)`。本次没有截断超限值。

| 量 | 向上量化 raw | 用途 |
| --- | ---: | --- |
| 局部 q_l | 16368016 | 局部 renewal 信息，不能充当整个堆栈的 q |
| 加权 γ | 16572612 | 与本次 weighted α 同单位的候选 F 状态增益 |
| 更保守的 r | 16572616 | 可以替代 γ 的更松共同上界 |
| 加权 α | 149107508 | 本次参数距离到 E 的共同上界 |

这些数分别满足 HIA guard 相应字段的 raw 范围，但 **字段可表示不等于联合小增益资格**。β、p 保持 `null`，小增益判定没有求值，guard 调用次数为零。尚需真实 G 的完整慢状态、执行顺序、域保持、同单位 β/p，以及相应机器误差资格；本目录没有模型采用动作。

## 7. 运行成本、失败保留与复现

[RESULT.json](run_001/RESULT.json) 保存运行环境、输入和输出 SHA、成本及零调用计数。此次分析只有一次实际运行，首轮通过，没有失败尝试，也没有为改善数字重复运行。运行前仅做了源码语法读取检查；运行后只读结果、核对原件 SHA，并进行独立源码/数学审阅。

| 成本项 | 记录值 |
| --- | ---: |
| 脚本墙钟，最终 receipt 写入前 | 0.4811421669946867 秒 |
| 进程 CPU，最终 receipt 写入前 | 0.448755672 秒 |
| Linux 最大 RSS | 15872 KiB |
| 本次模型 forward / 训练 / optimizer 调用 | 0 / 0 / 0 |
| 本次 HIA native kernel 调用 | 0 |

成本只覆盖本次标准库解码、验证和有理分析，不包含原资格运行或 root 获取原文件的成本；它不是模型性能 benchmark。

具备同一私有原件的授权环境可从仓库根目录运行以下命令，必须指定尚不存在的输出目录：

```sh
python3 -I -B research/cell_system_review_20261230/checkpoint_gain_profile/derive_checkpoint_gain.py \
  --identities research/cell_system_review_20261230/checkpoint_gain_profile/INPUT_IDENTITIES.json \
  --private-directory /tmp/hepta-cell-rsi-0a2c/checkpoint_gain_private \
  --output-directory research/cell_system_review_20261230/checkpoint_gain_profile/run_reproduction_001
```

以上复现命令未在本轮另行执行。脚本通过 exclusive create 拒绝复用输出目录；如遇失败，它会保存 `FAILURE.json` 及已经产生的公开文件，且不删除前次记录。当前成功运行的脚本与公开 identity 原字节快照均保存在 run_001 中。脚本 SHA256 为 `4e2ca36c56ffe71dbe0af868b727be742b8ef0708a86ef61d8d34049823a752b`。

## 8. 这一步推进了什么

此前的 α 推导需要一个真实、带身份的参数域输入。本目录已经从原资格 checkpoint 取得该输入，给出可重算的实际矩阵范数、逐层参数传播列、统一 T、加权 γ/α 和普通范数常数。它比任意标量图或人为有理矩阵更接近真实模型的参数结构。

这一进展仍然是 **真实权重支撑的条件理论 profile**。它没有量测实际模型轨迹差或全模型导数，没有证明未来更新保持当前 caps，没有提供 β/p，也没有把理想实数状态盒、舍入或恢复语义视为已经通过的机器执行资格。完整证明范围及 F/G 顺序要求见 [独立参数增益审阅](../HCSN_PARAMETER_GAIN_REVIEW.md)。
