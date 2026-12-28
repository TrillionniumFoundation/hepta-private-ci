# 保持全域 Belief 时的共享 tanh 表示限制：独立条件审查

结论：根代理提出的条件性推论成立。必须把“固定实数浅tanh架构、同宽、开集精确保留logit”写进结论；实际可达状态与F64程序仍需独立证书。本审查0 checkpoint、0 Actor、0新world、0 fit，未执行模型或人工资格。

## 1. 适用定理与来源

Sussmann(1992)给出单输出浅tanh不可约网络的有限对称唯一性。NeurIPS2023论文附录Lemma A.1/A.2将最小性和同宽等价参数的置换/符号变换关系写明。2026-11-23 arXiv2611.30553v1 的Lemma2.4/Corollary2.6覆盖非空开集上的相等，Lemma4.2给出不可约点实现映射的注入微分。[1–3]

这里的不可约条件为：每个输入权重行非零；任意两个输入行与bias的拼接不相等或互为相反；每个对应输出系数非零。它们是这个指定架构中的完整条件，不能作为任意深层网络的一般“无冗余”判定。

## 2. 单输出 Belief 的推论

令 ell_theta(x)=Σ_j u_j tanh(w_j·x+b_j)+d，j=1,…,48，x∈R^85。假设原参数满足上述条件，新网络保持同一输入坐标、同一tanh形式、最多48个隐藏单元，并在非空开集上满足 ell_theta'=ell_theta。

若新网络可约，删去零读出/常量单元、合并相同或相反的单元，可得到更窄的等价网络，与原网络最小性冲突。因此新网络也有48个有效单元。识别定理给出一个带符号置换矩阵 T，使

W'=TW，b'=Tb，u'=Tu，d'=d。

于是 W[:,3]=0 推出 W'[:,3]=0。即使允许Belief读出补偿，全域精确保留Belief的同宽手术也不能新接入费用列。

已有静态参数回执若确实以精确数值验证48个非零读出、48个非恒定隐藏行及1128对非±重复，便满足此实数子网络的结构前提。本文没有重新读取模型，也不把这些前提转写为物理状态域上的结论。

## 3. 4177与147的正确分界

该单输出子网络的参数维数为48×85+48+48+1=4177。其余3个continuation读出共有3×(48+1)=147个参数，不进入Belief函数。

2026论文的注入微分作用于前述4177维参数到全函数的映射。不能把它称为完整4324维Actor的Belief导数注入：147个continuation方向本来就在该映射核中。

在全域实数保护合同下，隐藏特征只变成 T h。任意新continuation读出A'都可写成旧特征上的A'T，因此允许这个置换轨道不会创造新特征或新状态区分。固定表示的宽松全策略上界可据此覆盖该轨道；具体权重球是否经变换保持则是另一问题，不能把参数预算也自动等同。

微分注入还意味着在指定函数范数和该点存在局部下界常数，但没有给实际数值。有限状态Jacobian的秩或奇异值必须独立核验；不能从函数空间结论直接推得既有有限见证集满秩。

## 4. 必须保留的例外

- 有限可达状态、one-hot/归一化约束下的特征流形通常不是R^85中的开集。函数在这些点相等，不能套用开集唯一性。
- 若仅在有限F64输入上得到相同舍入输出，解析函数仍可能不同；小改动也可能被保存或前向舍入吸收。
- 保护sigmoid概率须处理clipping。未clip的精确sigmoid严格单调，可还原logit相等；clip或机器饱和可破坏这一步。
- 输入编码、架构、宽度或激活改变都超出合同。增加一个Belief读出为零的新单元，就可以为其他头增加特征而保持Belief。
- 只要求近似Belief保留或仅保护策略根值，不是本命题的精确函数条件。
- 置换/符号对称是实数函数对称；机器tanh、规约次序及参数字身份不自动保持。

因此该推论能解释一种“为什么该编辑空间没有出口”的机制，却不能宣布实际E6所有表示修复无效。实际出口仍是明确放宽保护合同、增加结构，或对固定有限物理域求独立可验的保护与质量证书。

## 来源

[1] Sussmann, Uniqueness of the weights for minimal feedforward nets with a given input-output map, Neural Networks 5(4),1992：https://doi.org/10.1016/S0893-6080(05)80037-1
[2] Farrugia-Roberts, Functional Equivalence and Path Connectivity of Reducible Hyperbolic Tangent Networks, NeurIPS2023，附录A：https://proceedings.neurips.cc/paper_files/paper/2023/file/fb64a43508e0cfe53ee6179ff31ea900-Paper-Conference.pdf
[3] Bioli et al., Irreducible shallow tanh neural networks are a manifold, v1：https://arxiv.org/html/2611.30553v1
