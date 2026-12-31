# 冻结读出的目标错配与受保护分类边际编辑

这是对已曝光 PenDigits 冻结读出退化的自适应后续研究，不是新优化算法，也不是一般 BP 替代证明。原始 encoder、256条拟合记录、1495条历史开发记录、90个读出参数和 prior 都固定。新增官方 test 仅用于预指定主候选的单次确认/采用门，不用于构造候选或九臂间选优；通过该门后选中模型的 test 数字不能解释为无选择偏差的总体效用估计。

## 1. 原问题没有把 logits 当作概率的权利

本轮执行的是 reflected operator：固定归档 network.rs 的 step() 调用 reflected_law_step，PROFILE 为 hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1。166 个起始数值则来自已训练的 absorbing-profile 模型；source_refs/INITIALIZER_SOURCE.json 明确声明它不是新的兼容 checkpoint。前 608 bytes 是该来源的 76 个 body 数值参数，进入原实验的 reflected 执行语义；本轮九臂之间这些数值与 reflected 函数同时冻结，但不能把它称为与来源 absorbing 模型完全相同的 body 函数。本轮研究的是这一数值迁移初始化下的冻结 reflected 表示，不能据此宣称修复或保留了原 absorbing checkpoint，也不是两个 profile 的同等训练比较。

令 X∈R^(n×d)，d=9（8个原生特征及bias），K=10，Y为one-hot，W0为原9×10读出。原目标是

$$
J(W)=\|XW-Y\|_F^2+\lambda\|W-W_0\|_F^2,\quad\lambda=1.
$$

原始标签与固定fixture逐行一致，W0对保留logits的复现最大误差为3.55e−15。没有发现支持“标签错位”“读出坐标错位”或“忘记既有归一化”的证据。原工具明确使用sum loss，λ=1也并非代码意外采用mean loss。

平方损失在不受限制的函数空间中以条件类概率为最优解；这不意味着受限线性表示、有限样本及特定prior下的平方最优点保持argmax准确率。未限制在概率单纯形中的原logits也不能直接解释为校准概率。这里不是宣称所有平方分类目标有缺陷，而是检验这个具体编辑合同。

设P=I−11ᵀ/K为类别中心化矩阵。原训练logit差分能量||XW0P||²约37021.63，one-hot差分能量||YP||²为230.4，RMS比为12.676。此量只提示明显尺度差异，不能单独识别退化原因。

## 2. 两个可证伪的机制控制

**正温度。** 对任意T>0，argmax(z/T)=argmax(z)。温度可以改变CE与置信度，不能修复类别排序错误。本轮温度只用同一训练集拟合，不称作独立校准集。

**共同分数偏移。** 对H=XᵀX+λI，

$$
W(Y)P=H^{-1}(X^\top YP+\lambda W_0P).
$$

若Y改成Y−a1ᵀ，类别差分YP不变，所以所有拟合类别差分保持不变。在相同isotropic ridge/prior下，单纯中心化不能修复argmax。这个结论不依赖某个seed或开发集。

原解也可分解为H⁻¹XᵀY+λH⁻¹W0。λH⁻¹对不同特征特征向量的保留率为λ/(σ_j²+λ)，一般不是统一温度缩放。把one-hot乘α还会改变数据项与prior项的相对贡献；不能把该消融的结果全归因于“校准”。λ=256只是一个预先固定的mean-vs-sum先验强度控制，不是事后调参搜索。

## 3. 最小 logit 改动目标

对每个训练样本先计算z0_i=x_iᵀW0，再投影到真实类别具有单位边际的集合：

$$
t_i=\arg\min_z\frac12\|z-z_i^0\|_2^2
\quad\text{s.t.}\quad z_{y_i}-z_k\ge m,\ k\ne y_i,\quad m=1.
$$

这是一组闭凸多面体约束，不是凸锥。若原logits已经满足全部边际约束，目标完全不改。

令A为需要截断的竞争类，投影水位为

$$
t_y=\frac{z_y^0+\sum_{k\in A}(z_k^0+m)}{1+|A|},\qquad
t_k=\min(z_k^0,t_y-m).
$$

将竞争类按原分数排序即可确定A。乘子μ_k=z_k^0−t_k≥0，满足

$$
t_y-z_y^0-\sum_k\mu_k=0,\quad
t_k-z_k^0+\mu_k=0,\quad
\mu_k(t_y-t_k-m)=0.
$$

因此解唯一且最小改动，行分数之和保持不变。这是有限维凸投影，不是大模型内部新能力生成的证明。投影只给出逐样本理想目标；共享的9维线性读出未必能同时实现全部目标。

## 4. 共享读出与硬保护

令R=T−XW0，先解

$$
\min_\Delta f(\Delta)=
\tfrac12\|X\Delta-R\|_F^2+\tfrac{\lambda}{2}\|\Delta\|_F^2.
$$

无约束解满足HΔ=XᵀR，H=XᵀX+λI≻0。实现使用增广最小二乘，不显式求逆。

预指定主候选在相同目标上增加约束。保护集合只取原训练顺序前128行中原来正确的样本，不是独立retention。对每个保护样本a、每个竞争类k，记原margin

$$
g^0_{ak}=x_a^\top(w^0_{y_a}-w^0_k)>0.
$$

要求保留ρ=1/2的原margin：

$$
x_a^\top(\delta_{y_a}-\delta_k)
\ge -(1-\rho)g^0_{ak}.
$$

Δ=0可行，λ>0使整个QP严格凸、最优解唯一。约束保证的是这些已声明样本的正确argmax；允许CE改变，也不保证其他样本或新writer的准确率。实际程序另外核验每个保护样本的argmax与严格正的实际边际，不能只依赖1e−7可行性容差。

有限保护集的全部原边际严格为正，ρ<1，且每条特征非零时，Δ=0还是严格可行点。由Cauchy–Schwarz，半径

$$
r=(1-\rho)\min_{a,k\ne y_a}\frac{g^0_{ak}}{\sqrt2\|x_a\|_2}>0
$$

的Frobenius球都满足约束。该半径是充分条件，不是最大可行编辑量；求解出的Δ可以在球外仍满足所有线性约束。即使保护特征满列秩，保留正边际也不必像精确保持全部旧logits那样强迫Δ=0。这个结论仍只覆盖声明的有限保护样本。

将Δ按列展开为v，目标Hessian为I_K⊗H。线性约束Av≥b，拉格朗日函数为f(v)−μᵀ(Av−b)。KKT需要同时检查：

$$
Av-b\ge0,\quad\mu\ge0,\quad
\nabla f(v)-A^\top\mu=0,\quad
\mu\odot(Av-b)=0.
$$

本轮使用SciPy SLSQP、解析二次目标梯度及常数约束Jacobian。这不需要对神经body反向传播，但仍是有迭代的数值优化；不称为“完全无优化”。所有目标构造、求解和验证时间均计入。

## 5. 与经典方法及去中心化合并的关系

保持参数接近原解、同时要求分类边际的思想已有成熟研究，例如[Crammer等，Online Passive-Aggressive Algorithms，JMLR 2006](https://jmlr.org/papers/v7/crammer06a.html)。本轮只是把明确的margin合同用于已有冻结工件，并做原因消融；不声称发明解析学习或margin编辑。温度控制参照[Guo等，ICML 2017](https://proceedings.mlr.press/v70/guo17a.html)，这里也不把训练集温度拟合冒充独立校准。

共享encoder、W0、m、单位与动作坐标时，客户端可相加XᵀX、XᵀR及残差能量，prior只加一次。保护约束还需要各锚点的x、类别和原margin，不能只靠Gram/RHS恢复，也不能声称整个摘要与锚点数量无关。约束集增大可压缩允许的编辑空间；用户数增加本身不保证收益。

本轮是原始166数值研究initializer的float64读出实验，不是CellHeadV1/Q24 wire模型。投影目标继承原logit尺度，不能默认满足原生V1每个目标绝对值不超过8的输入上界；这不是对输出logits施加上界。直接接入还需要明确的单位、目标范围、定点舍入与版本合同；不能把这里的候选字节直接当成原生CellHead。

## 6. 确认与推断范围

新确认来源是[UCI Pen-Based Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits)，DOI 10.24432/C5MG6K，Alpaydin与Alimoglu，CC BY 4.0。官方元数据区分30名训练writer和14名test writer。本轮只在全部候选和规则封存后读取全3498条官方test，没有选seed或筛行。

原归档声明official test未打开，但全仓历史曝光未知。缺少逐行writer ID，故不对3498行作无条件IID显著性或PoUW收益推断。test用于固定主候选的单次确认门，其他臂一并报告而不换主候选；旧开发集仅诊断。

这些结论最多支持此PenDigits表示、此prior、此90参数读出和此确认集。它们不能推出通用BP替代、全面训练优势、foundation-model能力融合或生产奖励资格。
