# 同一个 HCSN readout：543.970843 与 7.227203 的坐标含义

**使用既有导出文件固定的scale和anchor，同一个folded readout的90参数范数可从543.9708430379变为7.2272032220，而其理想实数函数对任意特征完全相同。**这不是一次模型改进，不是第三个checkpoint，也不声称逐字恢复了原Torch参数；它量化了为什么不能直接把folded范数543.97与另一个raw模型的29.52比较风险。

输入仍固定到hepta-private-ci@8e49e8b6的 `trained_anchored_folded.hcsnq` 和 [TRAINED_EXPORT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json)。scale和phi_anchor没有搜索、调整或从新数据估计。模型F64字与manifest中JSON数经binary64解析后的字，全部先转成精确Fraction；所有代数关系和平方范数均在有理数上计算。

## 1. 对任意特征成立的恒等式

令h为任意1×8行向量，a为固定anchor，D=diag(s₁,…,s₈)，每个sᵢ来自原manifest且严格大于零。原有效readout为

\[
q(h)=hW+b,\qquad W\in\mathbb R^{8\times10},\ b\in\mathbb R^{1\times10}.
\]

定义同一函数的标准化坐标：

\[
x=(h-a)D^{-1},\qquad W'=DW,\qquad b'=b+aW.
\]

则对每个h∈ℝ⁸，

\[
xW'+b'=(h-a)D^{-1}DW+b+aW=hW+b.
\]

检查程序没有采样h或调用模型来证明该式，而是精确核对80个斜率系数 `W'ᵢⱼ/sᵢ−Wᵢⱼ` 和10个常数项 `b'ⱼ−Σᵢ aᵢW'ᵢⱼ/sᵢ−bⱼ`，共90项残差均为零。[完整结果](coordinate_audit_output/RESULT.json)

## 2. 实际范数变化

| 部分 | 原有效坐标 | 固定标准化坐标 |
|---|---:|---:|
| 80个readout权重 L2 | 540.2047962011 | 6.6467202494 |
| 10个bias L2 | 63.8987968330 | 2.8378823687 |
| 完整90参数 L2 | 543.9708430379 | 7.2272032220 |

平方范数之比为约0.0001765181184658051。开平方只使用60位Decimal作显示，不以显示小数授予门限。

原有效90参数平方范数是

\[
750206471424795064394750309958023219\,/\,
2535301200456458802993406410752.
\]

固定标准化坐标的平方范数是

\[
85948761520832908065867828165348090665229573054450958268162823977\,/\,
1645504557321206042154969182557350504982735865633579863348609024.
\]

新计算的原有效平方范数与此前已封存的原字统计完全相同。没有重写旧结果。[原字统计](word_audit_output/RESULT.json)

这并不说明标准化坐标中的7.227优于raw模型的29.519。raw与anchored模型分别训练，前76个body参数也全部不同；两者不共享相同特征函数。即使body相同，单纯改变特征坐标也足以改变参数范数，而不改变函数。

## 3. 对保留约束和QP目标的影响

令增广原特征为H=[h,1]，新特征为X=[x,1]，并定义可逆9×9矩阵

\[
A=\begin{bmatrix}D&0\\a&1\end{bmatrix},\quad H=XA,
\quad\Theta=\begin{bmatrix}W\\b\end{bmatrix},\quad\Theta'=A\Theta.
\]

对固定body的一组锚点，精确保留原logit的条件

\[
H_p\Delta\Theta=0
\quad\Longleftrightarrow\quad
X_p\Delta\Theta'=0
\]

在实数下完全等价。类别差的线性margin约束也同理，只要同时变换特征、参数和基准预测。可逆变换不改变增广特征的秩，不能解除满秩锚点导致的不可编辑限制。

如果原目标是 `½||ΔΘ||²_F`，同一个优化问题在新坐标下必须写成

\[
\tfrac12\|A^{-1}\Delta\Theta'\|_F^2.
\]

直接改成 `½||ΔΘ'||²_F` 是更换修改度量，并非免费改善了同一个QP。其在原坐标下实际惩罚

\[
\sum_{ij}s_i^2\Delta W_{ij}^2+
\sum_j\left(\Delta b_j+\sum_i a_i\Delta W_{ij}\right)^2.
\]

因此下一阶段应先冻结要优化的度量、保留样本和margin，再编译坐标变换，不能事后选择使候选范数更小的坐标。

若采用固定行为探针上的函数改变量，令G=HᵀMH，其中M是预先固定的非负样本权重，则

\[
\operatorname{tr}(\Delta\Theta^TG\Delta\Theta)
=\operatorname{tr}(\Delta\Theta'^TG'\Delta\Theta'),
\qquad G'=A^{-T}GA^{-1}.
\]

这给出坐标一致的函数度量。它仍只度量声明探针上的logit变化；G可半正定，未覆盖方向可能不受约束。它不自动成为真实任务NDU、未知世界风险或类别正确率的度量。本次没有读取探针、计算Gram/秩、求解QP或选择任何修改。

## 4. F64重写还有独立误差

上述W'和b'是精确有理数。原导出中的除法/折叠已发生过舍入，故逆向代数不能证明回到原Torch参数字；若再把这些坐标系数存为F64，也会再次舍入。

本次仅在分析内假设90个坐标系数被就近舍入到F64，没有写checkpoint。其最大系数舍入误差约9.5430×10^-17。令Eᵢⱼ和eⱼ为对应误差，在保持特征变换为精确实数运算时，回到原特征坐标的误差为

\[
\delta W_{ij}=E_{ij}/s_i,\qquad
\delta b_j=e_j-\sum_i a_i\delta W_{ij}.
\]

对理想特征域h∈[-1,1]⁸，每个输出的精确盒域最坏误差为

\[
\sup_h|h\delta W_j+\delta b_j|
=|\delta b_j|+\sum_i|\delta W_{ij}|.
\]

十个输出中的最大值约 **2.672695223234098×10^-14**，完整有理数端点已保存。该界只覆盖假设的坐标系数F64存储舍入；不覆盖特征生成、减anchor、除scale、矩阵乘加、libm或实际任务质量。一般域|hᵢ|≤B时应相应改为 `|δb|+BΣ|δW|`；本次没有把任何未执行的native特征断言为严格落在盒域内。

## 5. 执行与封存

唯一代数检查耗时约0.004519秒。读取的仍是固定checkpoint、固定manifest及之前的原字统计结果；新增forward、训练、solver、尺度搜索、候选checkpoint、质量样本、熵均为零。

- 方案 COORDINATE_AUDIT_PROTOCOL.json：SHA 6ee551436fe6b9e871006fd64620469620df4b89a765888025458f78988448ae。
- 实现 source/inspect_fixed_coordinates.py：SHA 6576df6f7e7c9048f744b494b88f0ad7cef283ce4bab129dd6c43432c7c89287。
- 结果 coordinate_audit_output/RESULT.json：SHA acbf8093b4cf96c7a87de35ecc38613efad9ccbd6c880d92c4c4a824fe7e4834。
- 输出manifest：SHA ce24519a91362274054cf0a2327698f469f6c4569de15a17e1733538ad57cedb。

本补充沿原当前166 Library项追加版本；原两模型、原统计、原审核和旧版本ZIP均保留，不改写既有质量证据。
