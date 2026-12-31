# 固定主干增量：未知非线性 NDU 有限控制

核对提交：`cd7b07de328be75f9cf33b5c9ad877f31026e529`。范围限于 `experiments/multimodal_output_portfolio/general_ndu_control_20261229/` 的下列四份原文，未重做全仓扫描、未重复运行实验。已重算四份读取内容的 Git blob 身份；其中 THEORY 和 SUMMARY 的 SHA256 也与 SOURCE_FREEZE 一致。运行结果属于该固定提交保存的作者记录，本轮是只读核对。

| 完整读取的固定来源 | Git blob SHA |
|---|---|
| [README_ZH.md][readme] | `1133b7e36a28f5a9a9db74cd22b8aa773762822c` |
| [THEORY_ZH.md][theory] | `87db6816b51cc34c629b030ede09177f9a77fe88` |
| [SUMMARY_ROG_V2.json][summary] | `45eb5c6ce2c54d02df97d85a516f8f8d69215130` |
| [SOURCE_FREEZE.json][freeze] | `13c7fe95c0689c3389b24b23e3a924f36a99452b` |

## 1. 新增的实际能力与证明

这个增量确实求解未知的价值 \(U\)、噪声系数 \(Z\) 和反馈表，超出了已知解析 \(U/Z\) 的敏感度演示。问题固定在一维周期状态、有限时间网格和三个动作 \(\{-1,0,1\}\) 上；driver 为

\[
f_a(t,x,u,z)=r_a(t,x)+\alpha u+\kappa\tanh u+\beta\tanh z,
\]

非线性实例固定 \((\alpha,\kappa,\beta)=(-0.2,0.35,0.45)\)、\(\sigma=0.8\)。动作改变状态漂移和运行收益，终值、收益及 driver 系数事先指定。它采用逐节点隐式求根与向后动态规划，不能称为全模型权重的解析直接解；“一般”也不表示任意 driver、任意维数或任意神经网络。[THEORY_ZH.md][theory]

新增有限模型证明包含四个关键环节：

- **正确的噪声投影。** 三点创新的实际协方差是 \(\Sigma=\Delta-b^2\Delta^2/\sigma^2\)，通常不是 \(\Delta\)。保留满足 \(E[R]=E[R\xi]=0\) 的正交残差；三个分支一般不能仅用一个 \(Z\xi\) 重构。
- **根的唯一性。** 在 \(\Delta L_u<1\) 下，隐式标量方程严格递增且具有显式根区间。实现使用受区间保护的 Newton／二分迭代，不以固定迭代次数代替残差验收。
- **单调门与有限反馈最优性。** 逐坐标导数为 \(p_j(1+\Delta f_z\xi_j/\Sigma)/(1-\Delta f_u)\)。概率、正协方差、隐式唯一性和 z 单调门同时成立时，向后归纳证明所得反馈表支配指定有限模型中的非预见历史策略。门之外保留了单调性反例。
- **根残差传播。** \(E_n=C_\Delta(E_{n+1}+r_n)\) 给出计算值的根误差预算，计算反馈相对有限模型最优值的差距至多 \(2E_n\)。前提是精确转移与条件聚合；完整浮点舍入和连续离散化不在这个预算里。[THEORY_ZH.md][theory]

连续 HJB 的价值收敛仅在比较原则、正则性、网格门持续成立及近似根误差相对步长消失等条件下讨论；这不自动给出 Z 强收敛、策略收敛或有限网格的连续误差率。tanh 的曲率改变符号，文稿也没有把该实例定义成全局风险厌恶模型。[THEORY_ZH.md][theory]

## 2. 数值记录的范围

[SUMMARY_ROG_V2.json][summary] 记录 `all_passed=true`，环境为 Python 3.14.4／NumPy 2.3.5／SciPy 1.16.3，资格执行约 1.12 秒。这里没有新增本轮复测或训练速度比较。

| 保存的核验 | 固定结果 |
|---|---:|
| 256 个独立 Brent 根 | 最大差 \(9.2815\times10^{-14}\) |
| 432 个坐标导数与中心差分 | 最大差 \(2.2058\times10^{-11}\) |
| 独立完整树：8 状态、3 步、3 动作，6560 节点／2184 根 | 最大价值差 \(2.5535\times10^{-15}\) |
| 9 个线性配置、每项 4 个网格 | 作者记录全部通过 |
| 所得反馈的固定策略回放 | 最大差 0；属于同算子一致性检查 |
| 故意使用错误协方差分母 \(\Delta\) | 动作价值差 0.0156351 |

非线性细化使用 N16、32、64、128、256，对照同一算法的 N512。N128 的 U／Z 最大差为 \(3.19879\times10^{-4}\)、\(1.33784\times10^{-3}\)；N256 为 \(6.40250\times10^{-5}\)、\(2.69424\times10^{-4}\)。N512 是较细数值参考，不是解析解或独立求解器。N128 的 \(1.71212\times10^{-11}\) 策略差距预算只覆盖上述根残差，不能与这些细化误差混为一项。[SUMMARY_ROG_V2.json][summary]

三点正交残差的最大方差为 1.131219，二点退化对照约 \(1.97\times10^{-32}\)，支持“不能省略 R”的数值限定。反馈优于三个常动作的结果描述固定 sin/cos 终值与收益的效用，不是文本、图像、音频或视频质量。[README_ZH.md][readme]

## 3. 与 PFT／HCSN 的接口意义和未连接项

**已给出的接口**是“固定 terminal／driver／状态转移／有限动作，求未知 U、Z 和反馈表”。它可成为限定问题中后续神经 NDU 控制器的监督目标和数值参照；PFT 可以据此组织场、控制与保留合同。求解器没有训练神经网络，也没有把固定 driver 的控制问题转换成未知大模型权重的直接求解。[THEORY_ZH.md][theory]

下列连接在本固定提交中仍未实现：

1. **HCSN 状态与噪声。** 需要定义边界、renewal 状态、正记忆模态及资源预算组成的状态，证明其充分性，再导出各动作下的真实转移和协方差。当前一维圆周三点转移没有替代这些步骤；高维增广也不能直接继承一维表格求解的成本。
2. **任务效用与资源动作。** 真实 encoder／decoder、文本或媒体质量终值、动作成本、预算结转和随机截止尚未接入。现有 sin/cos 奖励与固定三动作只能用于这一明确数值问题。
3. **神经近似与权重写入。** 若将表格 U／Z／策略压缩成神经网络，仍需另外评估表示误差、分布外误差、学习 driver 的偏差及保留集。该增量不能替代本任务的权重可识别性、可达性或独立留出门。
4. **HIA 的执行合同。** HIA 可携带状态、动作、效用与准入字段，拒绝概率／协方差／隐式唯一性／z 单调门不合格的配置。语法接入本身不补上真实任务效用、高维 Bellman 求解或神经近似保证。

以上接口判断与原文第 9 节一致；本次没有声称这些连接已经完成。SOURCE_FREEZE 固定了五件科学源和 ROG 结果的身份，但冻结文件并不会扩大定理适用范围。[THEORY_ZH.md][theory] [SOURCE_FREEZE.json][freeze]

[readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/README_ZH.md
[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/SUMMARY_ROG_V2.json
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/SOURCE_FREEZE.json
