# 分段 renewal 计数的指数风险算子

本目录为外生分段常 hazard 的两状态 renewal 计数提供 `log MGF`、倾斜 ready 概率及其解析一阶 Jacobian。固定协议的最终本地资格为 **1550 / 1550 通过**，包含 432 个常率输入、72 个 80 位小量参考输入及 5 个分段序列。完整逐项数值见 [RESULTS.local.v1.json](RESULTS.local.v1.json)，推导见 [RENEWAL_RISK_PROPAGATION_ZH.md](../../../research/hcsn_rollover_theta_20261229/RENEWAL_RISK_PROPAGATION_ZH.md)，只读独立审阅见 [INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md](../../../research/hcsn_rollover_theta_20261229/INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md)。这是有限协议的数值结果，不构成全部 F64 输入上的误差证明，也不代表训练或模型性能结果。

## 接口与适用域

生产实现 [model.py](model.py) 只依赖 NumPy 和 Python 标准库，168 行；不调用矩阵指数、SciPy 或有限差分。`_Jet` 按显式乘法、除法和初等函数链式法则同步传播四个一阶导数。

| 接口 | 返回量与顺序 |
| --- | --- |
| `step(h, a0, duration, eta)` | `value = [log_mgf, tilted_ready]`；`jacobian` 形状为 `2 × 4`，列为 `h, a0, T, eta` |
| `sequence(hazards, durations, a0, eta)` | 相同两个输出；Jacobian 列为 `initial_ready, eta, h[0], T[0], h[1], T[1], ...` |
| `risk` | `eta > 0` 时为 `log_mgf / eta`；`eta = 0` 时为实际物理计数均值 |
| `mean_count`, `physical_ready` | 独立的未倾斜物理过程诊断量 |

固定恢复率 `rho = 0.5`；`0 ≤ h ≤ 1`、`0 ≤ a0 ≤ 1`、每段 `0 ≤ T ≤ 1000`、`0 ≤ eta ≤ 8`。输入须为有限实数，序列非空且 hazard 与时长形状相同。概率域端点的参数导数取连续单侧延拓。

当前两个输出的 Jacobian **不包含独立的 risk Jacobian**。固定正 eta 时可将 logMGF 对其余参数的导数除以 eta；若 eta 本身可学习，其风险导数还需商法则。eta 为零时该导数的右极限涉及 `Var(N) / 2`，本接口没有返回该方差或声称已验证该风险导数。

## 常率公式与小时间分支

令 `s = h + rho`、`delta = expm1(eta)`，并定义

\[
D=\sqrt{s^2+4h\rho\delta},\qquad
\lambda=\frac{2h\rho\delta}{D+s},\qquad
q=\frac{h\delta a_0-\lambda}{D},\qquad
w=-\operatorname{expm1}(-DT).
\]

一般分支计算

\[
\ell=\lambda T+\log(1+qw),\qquad
a_{\rm tilt}=\frac{a_0e^{-DT}+(\rho+a_0\lambda)w/D}{1+qw}.
\]

有理化 lambda 避免根式差消减。`expm1` 和 `log1p` 保留小增量；倾斜 ready 的分子为非负项之和。但当 `a0 = 0` 且 T 很小时，logMGF 的两个一阶项相消，真实主项为 `h rho expm1(eta) T² / 2`，仅直接使用上述等价公式仍会损失有效位数。

因此当 `T * (rho + h exp(eta)) ≤ 1/8` 时，生产代码采用 18 项正 uniformization 增量递推。设

\[
A_\eta=\begin{pmatrix}-h&\rho\\he^\eta&-\rho\end{pmatrix},\qquad
B_\eta=A_\eta+sI.
\]

`B_eta` 非负；其列和范数为 `rho + h exp(eta)`。分别递推物理项 `B_0^n p T^n/n!` 和非负差项 `(B_eta^n - B_0^n) p T^n/n!`，直接得到 `M - 1`，再用 `log1p`，避免先求 M 后减 1。倾斜 ready 的分子采用物理 ready 加非负差项。导数随同一递推传播，未用近零值替换真实非零风险。有限级数的截断和浮点误差是不同问题；这里没有宣称全域 F64 或所有导数阶数的误差界。

## 跨段状态与总导数

序列传递的是整个过去计数加权后的 `tilted_ready`，并累加 logMGF。每段均传播上一段倾斜状态对所有既有参数的总导数，同时添加本段 hazard、时长以及共同 eta 的直接导数。物理 ready 仅用于单独报告普通均值。

固定负对照使用 `h = [1, 1]`、`T = [1, 1]`、`a0 = 1`、`eta = 2`。正确分段 logMGF 为 `3.2271871681714406`；故意传递物理 ready 得到 `3.606102476224637`，高估 `0.3789153080531964`，超过事先冻结的 `0.001` 检出门。这说明在该非退化案例中，普通 ready 的错误拼接会改变指数风险。

## 冻结协议与最终数值

[PROTOCOL.json](PROTOCOL.json) 在首次科学执行前写入，其 SHA256 为 `44dd4cc248f3076e97e0064f208de78cb67ccfe92d5f3d86f7b8bf1ef8f68184`。432 个常率输入为：

- `h = [0, .1, .5, 1]`。
- `a0 = [0, .4, 1]`。
- `T = [0, 1e-8, .2, 2, 20, 1000]`。
- `eta = [0, 1e-10, 1e-5, .2, 2, 8]`。

常率和序列参考来自独立的 SciPy 矩阵指数及 Frechet 导数；高精度子集使用 mpmath 80 位未缩放矩阵指数。F64 数值及 Jacobian 的缩放误差定义为逐分量 `abs(actual - reference) / (1 + abs(reference))` 的最大值。高精度 logMGF、risk 和 logMGF 的全部一阶导数使用相对误差，数学零要求实际值严格为零；倾斜概率及完整 Jacobian 另受缩放误差门约束。1550 是同一冻结网格上的门检查数，不是 1550 个独立统计试验。

| 检查组 | 数量 | 最大实际误差或违规量 | 预设上限 |
| --- | ---: | ---: | ---: |
| 常率两个输出 | 432 | 1.4008665549513483e-13 | 5e-10 |
| 常率完整 `2 × 4` Jacobian | 432 | 5.577028179559871e-13 | 1e-8 |
| Jensen、Poisson 及概率界 | 432 | 8.499879872188339e-16 | 2e-10 |
| eta 为零的均值极限 | 72 | 8.499879872188339e-16 | 2e-10 |
| 80 位 logMGF、risk、log 导数相对误差 | 72 | 4.522203301867852e-16 | 5e-12 |
| 80 位倾斜概率及完整 Jacobian 缩放误差 | 72 | 3.570129939981622e-16 | 5e-12 |
| 分段矩阵乘积的两个输出 | 5 | 2.8263457409065044e-15 | 2e-9 |
| 分段全部参数总 Jacobian | 5 | 5.389034705543179e-14 | 2e-9 |
| 分段 Jensen / Poisson 界 | 5 | 0 | 2e-10 |
| 错误物理状态拼接负对照 | 1 | 高估 0.3789153080531964 | 须大于 0.001 |
| 非法输入拒绝 | 20 | 全部按要求拒绝 | 全部 `ValueError` |
| 旧材料及本次源码未改变 | 2 | 全部相等 | SHA256 严格相等 |

最小的正高精度 logMGF 参考约为 `2.5000000001245e-36`，确实受到相对误差门约束；将其错误返回为零不能通过。序列风险满足 `E[N] ≤ logMGF / eta ≤ sum(h_k T_k) expm1(eta) / eta`，eta 为零时使用相应均值极限；这些界在上述有限输入上检查。

最终执行环境为 Python `3.12.16`、NumPy `2.3.5`、SciPy `1.17.0`、mpmath `1.3.0`，单次完整资格耗时 `3.6597171339963097` 秒。耗时仅描述本次执行，不作性能比较。执行前后 39 个旧 lift、证明与云端材料的 SHA256 相等，原实验没有重跑。

## 保留的失败与参考算法修订

第一次执行在 JSON 序列化时遇到 NumPy 整数不能编码的问题；数值结果没有完整写出，不能把该次记为通过。[FIRST_ATTEMPT.json](FIRST_ATTEMPT.json)、[FIRST_ATTEMPT.stderr.log](FIRST_ATTEMPT.stderr.log) 和 [archive_first_attempt/qualify.py](archive_first_attempt/qualify.py) 保留该记录。修正仅将检查布尔值转为 Python `bool`。

第二次完整执行为 **1546 / 1550**，原结果保存在 [archive_second_attempt/RESULTS.failed.json](archive_second_attempt/RESULTS.failed.json)，当时的生产和资格源码也在该目录。四项失败分别为：

1. 三个 `T = 0, a0 = 0` 的数学零导数在 `mp.diff` 中出现约 `1e-90` 的数值噪声，导致相对误差判为 1。修订参考使用该端点的生成元恒等式 `d_T v = A p`，实现原协议已经写明的严格零规则。
2. 一个长段序列的 Jacobian 与原 F64 Frechet 参考相差 `5.328602031982672e-9`，超过原 `2e-9` 门。独立 80 位矩阵诊断确认生产值正确，而原大参数 Frechet 参考精度不足；另一种矩阵块扩大参考也保留了更大的误差。没有因此放宽任何数值门。

两个诊断脚本及其结果在 [archive_second_attempt/](archive_second_attempt/) 中。修订前的具体失败项、旧参考值和高精度值均保留，不以新结果覆盖。随后先冻结 [ORACLE_REVISION_V2.json](ORACLE_REVISION_V2.json)，再执行最终资格：对每个参考矩阵统一作固定二分，使单步矩阵范数不超过 1，调用 SciPy `expm` / `expm_frechet`，再以 `M_new = M M`、`L_new = L M + M L` 递推平方。该算法用于全部输入，不按观察到的误差选择替代参考。长段失败分量的修订参考相对 80 位结果误差为 `2.731188012766274e-16`。

生产模型、原网格、序列、门限及负对照均未改变。生产 SHA256 从初次执行到最终结果一直为 `70c25323f95c5befa5a5ba13ee00797b4e243f27b93f02d61187ca7019c7f4ce`。最终资格源 SHA256 为 `a3aa5c165355d4898ef598bb1a4d964f016139f4e5447bf3920f83e72f3838de`；最终结果 SHA256 为 `87b884726bfe0c5cf079982603f5a821edbc83a0f4f94d9a9fcab9e1f70f6030`。

## 复现与限制

在完整仓库中、已提供上述 NumPy / SciPy / mpmath 依赖的 Python 环境内执行：

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python tools/hcsn/renewal_risk_20261229/qualify.py \
  --output /tmp/renewal-risk-reproduction.json
```

输出必须使用尚不存在的路径，资格程序拒绝覆盖既有结果；任一数值门失败会返回非零退出码。SHA 检查还会读取旧研究材料，应使用完整仓库或 CI 声明的 sparse checkout。格式检查回执见 [FORMAT_RECEIPT.json](FORMAT_RECEIPT.json)，逐文件冻结清单见 [MANIFEST.json](MANIFEST.json)。

本算子的 hazard 和分段边界是外生确定量，eta 在整个序列中共同固定，rho 不可学习。它没有闭合依赖随机发放历史的反馈 hazard、训练中的自适应事件时刻或一般任务损失。当前只返回两个输出的一阶 Jacobian，没有 Hessian、风险在 eta 为零处的 eta 导数、单轨迹事件梯度或全网络权重直接求解。它提供的是可计算的非线性计数风险接口及明确的数值证据。
