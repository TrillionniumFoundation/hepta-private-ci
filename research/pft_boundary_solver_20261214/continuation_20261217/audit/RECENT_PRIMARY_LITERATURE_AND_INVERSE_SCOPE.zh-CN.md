# 近期正式文献与 FBSDE 参数反演的适用范围

## 正式文献核查

| 正式来源 | 本次实际读取范围 | 与本仓任务的关系 |
|---|---|---|
| Wang, *Backward SDEs-based Diffusion for Physics-Constrained Generation*, ICML 2026，PMLR 306 | 正式出版页；作者23页正文中的Definition 3.1、Assumption 3.2、Theorem 3.3、Algorithm 1及Appendix B.4/B.5/F.2/F.3 | 固定score系数和终端规格后求适应过程及初始状态；神经BSDE求解器仍以终端损失优化其参数。它没有给出任意未知大模型权重的唯一逆解。 |
| George and Macris, *Sampling in High-Dimensions using Stochastic Interpolants and Forward-Backward Stochastic Differential Equations*, AISTATS 2025，PMLR 258 | 正式出版摘要、作者代码仓README | 从已知未归一化目标密度构造HJB/FBSDE采样过程；代码包含训练阶段。目标密度构造和方程求解成本仍需计入。 |
| Martinelli et al., *Expand-and-Cluster: Parameter Recovery of Neural Networks*, ICML 2024，PMLR 235 | 正式出版摘要 | 从函数响应研究参数恢复，包含多学生网络拟合及聚类，并处理神经元对称性；不能据此推得单个输入输出对恢复任意历史权重。 |
| Usevich et al., *Identifiability of Deep Polynomial Neural Networks*, NeurIPS 2025 | 正式出版页及正文Definitions 6/8、Theorem 11、Proposition 12 | 特定多项式架构在宽度、激活次数及一般位置等条件下识别参数等价类；完整函数识别与有限样本识别须分别证明。 |
| Gupta et al., *A Unified Framework for Model Editing*, Findings of EMNLP 2024 | 正式ACL出版页面 | preservation–memorization目标联系ROME/MEMIT及等式约束批量编辑；局部层目标的闭式解不自动成为整网最优或历史参数恢复。 |

来源：

- [Wang正式页面](https://proceedings.mlr.press/v306/wang26c.html)、[作者正文](https://laplacelab.github.io/BSDEDiffusion/paper.pdf)、[作者项目](https://laplacelab.github.io/BSDEDiffusion/)。
- [George and Macris正式页面](https://proceedings.mlr.press/v258/george25a.html)、[作者代码](https://github.com/anandjez/sis)。
- [Martinelli et al.正式页面](https://proceedings.mlr.press/v235/martinelli24a.html)。
- [Usevich et al.正式页面](https://proceedings.nips.cc/paper_files/paper/2025/hash/7575b05ab751712f950029fb96f2f999-Abstract-Conference.html)、[正文](https://proceedings.nips.cc/paper_files/paper/2025/file/7575b05ab751712f950029fb96f2f999-Paper-Conference.pdf)。
- [Gupta et al.正式页面](https://aclanthology.org/2024.findings-emnlp.903/)。

Wang的PMLR PDF直链本次读取失败，随后成功读取作者项目链接的正文；未逐字节核对两份PDF。没有把摘要检索称为全篇证明审计，也没有用第三方评论作为技术结论依据。

## 本次推导：已知两端不识别未知FBSDE系数场

取T>0和确定性终端值b，考虑标量BSDE：

\[
Y_t=b+\int_t^T\theta(s)\,ds-\int_t^T Z_s\,dW_s.
\]

对任意确定性平方可积theta，唯一适应解是Y_t=b+integral_t^T theta(s)ds、Z_t=0。给定Y_0=a与Y_T=b，只约束integral_0^T theta(s)ds=a-b。因此任意c和正整数k对应的

\[
\theta_{c,k}(s)=\frac{a-b}{T}+c\sin(2\pi ks/T)
\]

拥有相同初值、终值，甚至相同系数端点theta(0)=theta(T)=(a-b)/T。每个已知系数场对应的driver在(Y,Z)上的Lipschitz常数都为零。已知系数后的状态适定性没有消除逆系数问题中的零积分自由度。

证明只需正弦整周期积分为零及确定性过程的鞅表示。该例可嵌入具有退化前向过程的FBSDE，足以否定任意模型仅凭两端唯一反推全部参数场的无条件断言。它不排除特殊参数化、增加观测或加入选择原则后的构造性解法。

若另选最小能量场，Cauchy–Schwarz给出

\[
\frac12\int_0^T\theta(s)^2\,ds\geq\frac{(a-b)^2}{2T},
\]

等号当且仅当theta(s)=(a-b)/T几乎处处。此时得到唯一正则化选择，唯一性来自新增目标；原始两端数据仍没有识别实际历史场。本仓有限Cell的最小KL提升、共享矩阵最小能量场及读出层正则化都应如此区分观测约束与选择原则。

## 本次推导：适应解唯一性的能量估计

对同一个已知driver、相同终端值的两组S²×H²解，假设差满足|Delta f|<=L_y|Delta Y|+L_z|Delta Z|。Ito能量等式配合

\[
2\langle\Delta Y,\Delta f\rangle
\leq(2L_y+2L_z^2)|\Delta Y|^2+\tfrac12|\Delta Z|^2
\]

先吸收右侧Z项，再对Y使用反向Gronwall，得到唯一适应解。若待求对象是driver中的未知权重，差分中还包含系数差项，不能丢弃该项后沿用状态唯一性证明。

仓内相关证明应明确写出Z项的吸收系数，不能删去左侧非负项时同时忽略右侧仍存在的Z项。标准Lipschitz BSDE适定性仍成立；上述短证明用于确保本仓的引用和推导完整。

## 对实现的影响

固定特征读出层的目标、已知有限Cell参考过程的边界提升、已知连续算子的最小能量控制，是三种已经给出明确前提的选择问题。当前N求解器的九组真实缓存解已达到原交叉熵梯度门；其FP32安装、校准和最终泛化必须按独立冻结流程验收，缓存优化计时不代表整模训练收益。

HIA可承载这些明确的算子、边界、数值范围与验证接口。它不会增加观测中原本没有的信息，也不能自动消除一般稠密耦合精确推断的复杂性。本补充没有新增实验次数，没有运行其他作者的模型，没有改变当前校准或最终测试规则。
