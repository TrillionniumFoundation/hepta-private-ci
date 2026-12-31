# NDU 数学说明的独立阅读复核与两项范围补充

本复核只阅读既有数学说明、检查程序、协议和结果；没有运行模型、checkpoint、优化器、原生内核或检查程序。原文与原结果保持不变。有限有理数检查支持具体反例，普遍结论依赖原文给出的解析证明。

## 固定来源

| 文件 | SHA-256 |
|---|---|
| `NDU_GLOBAL_OPTIMIZATION_ZH.md` | `880c4f3a5d5d2beabc8a595ec02ddec00ae60f308c371d086b85a9b29e70ef27` |
| `verify_ndu_structure.py` | `769298b0b01638f4e0274bd840b2739086575aef7b7e08a2877ef455d8f32438` |
| `PROTOCOL.declared.json` | `b4593dd31740f4d094a2e6a8d979c3dd5d1b4344947cd3da4f0269cf4a94ede7` |
| `RESULT.json` | `5c4c9bd378b5bdecf465411ed852be4aa7fcc2f130d5855c361fb2a11dc7a714` |

这些摘要与实际读取的来源及协议中的源身份一致。

## 解析与程序复核结论

在 p_i>0、总和为 1、ε>0、β≥0 的前提下，全域逐坐标单调性的精确阈值正确。中心化关系给出的 \(d_i^2\le(1-p_i)v/p_i\) 成立；当 β 不超过阈值时，ε>0 使每个有限输入的坐标偏导严格为正。超阈值时，一个坐标为 0、其余为负 M 的序列确实产生负偏导；单样本的例外处理也正确。

安全 β 下，R 是 affine 加范数，对损失向量凸且坐标单调。冻结特征、每类所有 detector 共享同一 affine 增量时，class logits 对编辑参数为 affine，所以 CE 的凸复合与 λ/2 范数正则确实给出 λ 强凸性。原文的梯度范数最优差距界使用了正确的 1/(2λ) 因子；实际有限精度梯度还需误差界的限定也是必要的。

固定 β=binary64(0.1)、λ=2⁻¹² 的负曲率反例正确：R 对第一项损失的一阶导数为 \(p+βpqu/σ\)，二阶导数在 ε=1 时为 \(βpq/σ^3\)。在 θ=0，softplus 一阶导数平方与二阶导数都等于 1/4，故原文 J″ 公式成立。程序对 log 2 的 atanh 级数余项界、平方根整数区间和负 u/σ 的上下界方向均正确；其负上界证明不能被误读为实际 checkpoint 已处在该曲率区域。

非单调性反例的 C>0 与 C²>4AB 可通过有理化平方根差推出严格 NDU 下降。程序对 binary64 β 使用精确 Fraction，没有用十进制近似替代判定。

加权 L2 下的 NDU Lipschitz 界、log-softmax 的 √2 欧氏梯度界，以及通过冻结 affine 特征传播到参数 Frobenius 范数的界均正确。逐样本 margin 条件是充分条件，不能自动覆盖不满足该条件的样本。原文已经说明当前 65×4 数值证据不代表完整 161×10 模型。

## 补充一：epigraph 条件的量词

原文“只有 R 坐标单调时，z≥ℓ(θ) 的 epigraph 松弛才等价”的解释应采用**对任意损失向量的全域通用保证**：

\[
\forall a,\quad\inf_{z\ge a}R(z)=R(a)
\quad\Longleftrightarrow\quad R\text{ 坐标单调不减}.
\]

充分性显然。必要性若有 a≤b 且 R(b)<R(a)，则 b 是 a 的松弛可行点，直接违反等价。

某个受限损失族、约束域或个别实例，即使 R 在其他区域非单调，也仍可能恰好得到精确松弛。因此，不应把上述全域必要条件扩大为“每个特定实例都必须满足全域单调性”。固定 β=0.1 的反例确实排除了无条件通用保证，并没有声称每个实例都会失败。

## 补充二：ridge 目标的归一化因子

原文第 5 节 \(\|r\|_2^2/\mu\) 的目标差距公式，应把目标明确为**归一化二次目标**。若

\[
H=X^TX/m+\lambda I,\quad g=X^TT/m,\quad
A=H/u,\quad b=g/u,\quad \mu\le\lambda_{min}(A),
\]

并以 \(r=A\widehat\delta-b\) 定义残差，则

\[
\|\widehat\delta-\delta_*\|_2\le\|r\|_2/\mu,
\quad [J(\widehat\delta)-J(\delta_*)]/u\le\|r\|_2^2/\mu.
\]

原始 \(J=\operatorname{mean}\|X\delta-T\|^2+\lambda\|\delta\|^2\) 的差距上界因此为 **u·\|r\|²/μ**。若 native 解的是 \(Ax=b/S\)，返回残差 \(r_s=A\widehat x-b/S\)，并反缩放 \(\widehat\delta=S\widehat x\)，则参数误差上界为 S·\|r_s\|/μ，原始目标差距上界为 **u·S²·\|r_s\|²/μ**。

本轮实际桥原始结果把目标明确标为 normalized；独立逐行证书则直接使用原始 \(H\widehat\delta-g\) 和 λ，已包含所需的 u 与 S 因子，没有少乘因子的数值结果需要重跑。

本补充仅澄清声明范围和记号，不修改原冻结实验的 β、正则、评价目标、候选或已记录结果。
