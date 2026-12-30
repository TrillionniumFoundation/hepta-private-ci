# Campaign 撤回与量化误差：独立数学复核

固定有限样本集 S、非负权重 a_i、同一个 λ>0 和同一个 anchor W0，令
\[
J_S(W)=\sum_{i\in S}a_i\|W^\top z_i-y_i\|^2+\lambda\|W-W_0\|_F^2,
\quad A_S=G_S+\lambda I,\quad C_S=B_S+\lambda W_0.
\]
这里 λI 作用于所有参数方向；若偏置或其他方向不受正则化，必须另证矩阵的实际最小特征值下界。分母、样本权重与原始/平均损失 convention 都固定。

## 1. 精确撤回恒等式

令 R 为撤回样本集合，T=S\R。由于 \(A_T=A_S-G_R\)、\(C_T=C_S-B_R\)，精确最优解满足
\[
W_T^\star-W_S^\star=A_T^{-1}(G_R W_S^\star-B_R).
\]
\(G_T\succeq0\) 给出 \(A_T\succeq\lambda I\)，从而
\[
\|W_T^\star-W_S^\star\|_F
\le \|G_R W_S^\star-B_R\|_F/\lambda.
\]
非负权重、固定 λ/W0 与同一个参数坐标都是结论的条件；撤回后重新按剩余样本数归一化，通常改变了权重与有效正则化目标。

## 2. 实际量化头必须带上旧/新残差

对量化旧头和新头，分别定义
\[
r_S=A_S\widehat W_S-C_S,\qquad r_T=A_T\widehat W_T-C_T.
\]
严格成立的是
\[
W_T^\star-\widehat W_S
=A_T^{-1}(G_R\widehat W_S-B_R-r_S),
\]
\[
\widehat W_T-\widehat W_S
=A_T^{-1}(G_R\widehat W_S-B_R+r_T-r_S).
\]
省略旧残差不是精确恒等式。附带的具体 Q24 反例实际验证了错误套用精确解公式会得到不同的撤回增量。上述残差是绝对正规方程残差；若接口输出相对残差，须先乘回其分母。整数定点实现也须先统一 A、W、C 和残差的尺度。

## 3. 残差、参数误差与目标差

对任意近似头 \(\widehat W\)，令 \(r=A\widehat W-C\)。由 \(\widehat W-W^\star=A^{-1}r\)，
\[
\|\widehat W-W^\star\|_F\le\|r\|_F/\lambda,
\]
\[
J(\widehat W)-J(W^\star)
=\operatorname{tr}(r^\top A^{-1}r)
\le\|r\|_F^2/\lambda.
\]
本目标没有额外 1/2 因子，故 \(\nabla J=2r\)。若以完整梯度表示，上界为 \(\|\nabla J\|_F^2/(4\lambda)\)。

## 4. 全部撤回的一步恢复

空保留集合的严格目标是 \(\lambda\|W-W_0\|_F^2\)，唯一最优解是 W0。若每个已接受头满足 \(\|W-W_0\|\le a\)，且同一范数、同一单位的 step 预算满足 \(s\ge a\)，则回到 W0 的候选距离必不超过 s。对一个实际头，更弱条件 \(\|W-W_0\|\le s\) 已足够；s≥a 是整个许可球上的统一充分条件。

实现仍须处理：W0 在目标量化格式可精确表示；generation 能递增而不溢出；当前头与比较版本一致；宿主授权、owner、存储与发布条件满足。该几何证明不会产生这些权限，也不保证持久化事务或整模型遗忘。空数据分支应明确恢复固定 prior，不能把“无样本求解失败”当作完整撤回实现。

## 5. 独立实际核验

check_fraction.py 使用标准库 Fraction 和独立二维逆矩阵，执行 3 个 λ × 16 个撤回子集共 48 个矩阵情形。包含非均匀非负样本权重、零权重行、双输出、全撤回和无撤回。验证精确与实际 Q24 ties-to-even 后的两个撤回恒等式，以及参数误差界、目标差恒等式和上界；另外验证正负半步的 ties-to-even。

两项反例同时通过：删除样本后重新归一化的真实增量为 −1/4，错误套式得到 −5/16；未正则化方向的误差和目标差可以超过以 λ 代替真实最小特征值所得的界。48 项为代数控制，不是 48 个独立用户或模型质量实验。没有覆盖原生整数溢出、并发发布或运行时授权。

实际运行耗时 0.254548 秒，完整结果保存在 FRACTION_RESULTS.json；具体量化漏项反例在 QUANTIZATION_COUNTEREXAMPLE.json。
