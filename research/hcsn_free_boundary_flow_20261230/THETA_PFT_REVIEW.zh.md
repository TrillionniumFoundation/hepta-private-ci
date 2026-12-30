# HCSN 的 θ 记忆、参数场与直接权重构造：2026-12-30 接续

## 1. 本轮增量

本轮把 theta-theory 最新的非均匀正谱 Q4 构造接入原有 `PositiveMemory`，
并给出可以实际计算的全时间误差后验界。新代码位于
[theta_variable_projection_20261230](../../tools/hcsn/theta_variable_projection_20261230/)。
同模态数的几何网格是明确对照；所有未胜出的结果保留。
这项工作推进的是神经记忆算子的精度、状态数和验收方法。
它没有运行全模态预训练、改写生产模型或独立复演本文引用的外部 LLM 实验。

固定读取来源为 `hepta-private-ci@8de88fd39f823b7707b6906dbe7892b8855b20dd`
和 `theta-theory@e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f`。
前者的完整主树盘点由本轮总报告负责；本文语义审查集中在下列已实际读取的文件。

| 来源 | 直接读取用途 |
|---|---|
| [theta README](https://github.com/TrillionniumFoundation/theta-theory/blob/e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f/README.md) | 当前主线的已证对象和剩余统计输入 |
| [固定合同与 calculus](https://github.com/TrillionniumFoundation/theta-theory/blob/e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f/program/original-goals/contract-and-calculus.zh.md) | 条件评价、积分、费用、机械源与扩散的对象区分 |
| [Q4 非均匀正谱](https://github.com/TrillionniumFoundation/theta-theory/blob/e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f/program/clock-audit-20261228-1173/geometry/reciprocal-variable-step.zh.md) | 本次新构造的公式与证明 |
| [自适应历史编码](https://github.com/TrillionniumFoundation/theta-theory/blob/e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f/program/clock-audit-20261228-1173/geometry/reciprocal-adaptive-history.zh.md) | 离线状态压缩与在线更新的区别 |
| [既有 θ/PFT 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/research/hcsn_rollover_theta_20261229/THETA_PFT_AUDIT_ZH.md) | 复用已完成模块，保留正反实验 |
| [R17 最新进展](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md) | 可辨识性、实际优化方法和独立留出身份 |
| [读出逆解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/README.md) 与 [可合并 QR](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/MERGEABLE_READOUT.md) | 可直接调用的固定特征无 BP 子问题 |
| [顺序保留编辑器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/sequential_preserved_edit_20261227/preserved.py) | 真实状态反解、保留设计、回放与采用 |

## 2. θ 技术应如何接入神经元

### 2.1 已有正面结果与剩余机械输入

最新固定合同第 8 节已记载 FH 固定双曲源从主符号、能量壳、作用钟到二维
非退化增强 Brownian 极限，并在固定有限公开协议后得到特定 θ-HJB。
因此不能把整个 theta 项目概括为只有条件性接口。
但该对象与原 KR 自由有限质量反冲源并不相同。
原 KR 的分量漂移、实际有号长期相关、非零协方差及一级 FCLT、
四时联结界和策略一致性仍需分别完成。FH 的 Hessian 非仿射极限也不能
直接识别为母稿固定梯度时 Hessian 仿射的目标算子。[固定合同 §§5,8]

对 HCSN 有两条明确可执行路线：选择并声明一个随机扩散/renewal 神经模型；
或者将某个已完成的机械源及其全部观察、时钟和尺度条件一同迁移。
不能仅凭“θ”名称把任意 HCSN 噪声称为原机械系统的已导出极限。

### 2.2 换钟、移动边界和二阶信息

若 dX=b dt+σ dW，A_t=∫a(X_s)ds，Y_θ=X_{A^{-1}_θ}，则生成元是 L/a，
扩散系数为 σ/√a，物理折现率变为 r/a。相反，在同一个物理钟上将所有
速度乘 a，对应 aL。选择一个约定后，重置延迟、输入持续时间和折现都应
使用相同单位。若 a 依赖权重，求导不能遗漏该依赖。

移动对数裕度 log(V/B) 包含 -d log B；随机 B 还要求联合协方差。
冻结边界解析核可以作为局部算子，但仍须分析移动边界下的组合误差。
theta 最新面积结果还表明一级扩散相同不必意味着增强面积或路径价值相同。
若网络利用跨通道先后顺序，不能只校准一阶边际和协方差就宣称路径等价。

### 2.3 正谱记忆的本次实现

采用已声明的本构核

\[
r_\rho(t)=e^{\rho^2t}\operatorname{erfc}(\rho\sqrt t)
=\int_0^\infty e^{-\lambda t}
\frac{\rho}{\pi\sqrt\lambda(\lambda+\rho^2)}\,d\lambda.
\]

Q4 给正权重、正速率。它保留每个模态 dq_j=-λ_j q_j dt+u dt+dU 的
精确分段常值推进，兼容不规则输入时刻。原有单位 DC 低通接口属于另一条
动力学，未被混同。这个 t^-1/2 尾核不属于 L1，不能凭权重和为一就宣称
原卷积具有全时域单位增益。

本轮新增的验收证明不依赖 Q4 渐近 O(exp(-A)) 的未知常数。
令 E(z)=r_ρ(e^z)-Σw_j e^{-λ_j e^z}，S=Σw_j。
由单模态的全局导数界得到

\[
|E''(z)|\le M(1+S),\qquad
M=(2+\sqrt5)e^{-(3+\sqrt5)/2}<1/3.
\]

在每个 log-time 网格端点进行区间评估，最大绝对包络为 e、最大间距为 h，
则整段误差不超过 e+M(1+S)h²/8。再接左右两端的显式正性/单调性界，
就控制全部 t≥0。完整证明及实际浮点依赖列于实现 README。
它适用于任意正有限谱，因而也能公平验收几何基线。

这是对存储的 binary64 参数所代表的精确实函数的界。
生产 F64/HIA 前向舍入、学习后有符号读出、改变时钟与在线状态迁移各自
还需对应误差合同。特别是修改谱速率后，旧 q_j 不能按相同数组下标继续使用。

若外部输入是总变差至多 V 的有限有号测度，核误差 ε 立即给卷积误差 εV。
闭环网络若另满足逐步状态 Lipschitz 常数 α、记忆端口常数 β，则递推可得
状态误差 ≤βεV Σ_{j=0}^{n-1}α^j；α<1 时得到相应一致界。
这些是组合条件，不能把平滑场界直接用于具有擦边触发的硬事件时刻。

## 3. PFT 与直接赋权的实际边界

固定隐藏特征 H、完整有限正概率 P 与读出 W 的问题满足
D=(log P)C=H(CW)^T，C 去除词表均值。
已有 SVD API 返回最近先验的最小范数可观察更新，报告秩、条件数和残差。
即使 H 列满秩，softmax 公共行平移仍留下自由度。
有限 token、greedy 或 top-k 输出不满足完整概率的观察条件。
把该问题重写成 FBSDE 不会增加未观察的信息。[读出逆解；R17 §§1–4]

对于 HCSN 的已知状态与可达目标，可以先反解 drive/boundary 控制，
再在冻结特征中求共享参数。令 Q 为保留设计 K 的真零空间正交基，
编辑目标残差 R 的精确可达条件是

\[
R\in\operatorname{range}(XQ),\qquad K\Delta\Theta=0.
\]

零空间耗尽时，不应重复求解同一不可行问题。
有阻尼解或小奇异值截断会改变目标误差与保留条件；真实轨迹的特征变化
还要求重新回放。已有 `AtomicEditor` 实现了这些流程中的显式控制反解、
仿射候选、版本检查和回放采用，本轮没有再添加一个平行编辑算法。

可合并 QR 摘要保留 R/G/e 才保持完整二次目标。
它不能直接替代含全局尾部排序的 CVaR 或完整 NDU。
R17 已记录 119 次手工梯度更新、120 次评估，不能因为没有调用 backward
就归为无梯度算法。其独立 64 篇留出 mean ΔNLL=+0.01101750、
upper-quarter CVaR ΔNLL=+0.07173769，均未通过原定非增门槛；
准入继续为 DENY_ALL。这些是读取到的既有实验，本轮没有重跑。[R17 §§5–8]

可利用助手知识直接编译确定的运算、控制规则、解析算子和结构修复。
对于未知能力，应把任务知识转为可审阅的构造程序，明确输入坐标和可调子空间，
然后在独立任务上验收。闭式线性拟合、结构程序直接赋权、使用训练过的编辑器、
手工梯度迭代是四种不同方法，资源报告须分别列账。

## 4. 本轮核对的一手 WSP/REA 来源

| 来源 | 可借鉴内容 | 本轮证据边界 |
|---|---|---|
| [Sparks of WSP，2026-11-02 作者博文](https://rikiyat.github.io/blog/weight-space-programming/) | 从权重与受限前向定位结构，生成可执行改动 | 作者的 Qwen 循环修复改善；另一个不循环 Gemma 的普通推理错误未获实质提升，不能据此保证普适能力扩展 |
| [WeightCode v2，2026-11-26](https://arxiv.org/html/2611.25476v2) | 保留构造程序并对独立 checkpoint 重算参数改动 | 原文报告指定任务的新增能力与保留；与复制固定 delta 不同，未在本轮复演其完整基准 |
| [WSP Needs a Standard Library，2026-12-14](https://arxiv.org/html/2612.22773v1) | 把代数编辑、参数检查和定位工具作为可复用原语 | 原文同样保留静态定位失败；工具可执行性不自动给出语义正确性 |
| [WeightBench，2026-11-13](https://arxiv.org/abs/2611.18553) | 公开任务、预算和不可能编辑的评价 | 原文报告不同任务的能力差异；本文未重跑排行榜 |
| [AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 保留 key 的零空间投影 | [官方 compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)，本轮读取 blob b204c90be297ed25571e563344eefab9a5f0dd9b，使用 Adam 和 loss.backward；完整原方法不是纯无梯度 |
| [EMMET，Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/) | 等式保持/记忆目标与批量编辑 | 仍需已有表示和目标 value，不能把读出闭式解外推为未知 backbone 的恢复 |
| [REA 作者仓库](https://github.com/morluto/rea) | Agent 与 CLI/MCP 分析原语、证据工具的分工 | REA 是 Reverse Engineer Anything 工具框架，本身不是一项已经验证的神经权重训练算法 |

2026 年的上述新材料按作者博文或预印本身份引用，没有将尚未核实的发表状态
改写为顶会审定结果。其数值均属于外部作者报告。

## 5. HIA 的具体接口

本次正谱参数可以作为版本化只读数组交给 HIA，前向只需指数衰减、乘加、
状态读写和有界规约。部署时应绑定 rho、谱参数、dtype、输入时间单位、
状态布局及版本，保留前一不可变参数工件用于恢复。
候选生成/求解与在线传播是不同成本，不能只比较其中较快的一段。

HIA 的数值和内存语义有助于可复放执行、明确的舍入、原子工件切换与状态迁移。
它不增加模型观察信息、不改变反演的秩，也不能修复独立留出失败。
本轮新增 Python 数学实现没有获得原生 HIA 或端侧 NPU 的完整执行资格。

## 6. 读取与实测的边界

本轮新的实际运行仅对应 Q4 构造、同预算几何对照、原 M5 对照、全时间误差
区间计算、继承状态 API 的不规则脉冲卷积和相应拒绝控制。
原始结果、源摘要、环境与耗时见
[THETA_PROJECTION_RESULTS.json](THETA_PROJECTION_RESULTS.json)。
预先固定的协议和存储谱分别保存在
[PROTOCOL.json](../../tools/hcsn/theta_variable_projection_20261230/qualification/PROTOCOL.json)
和 [SPECTRA.json](../../tools/hcsn/theta_variable_projection_20261230/qualification/SPECTRA.json)。

### 6.1 有限预算结果

计算在 HeptaRuntime 的 `rog` 独占任务目录完成，单线程 CPU，总墙钟
61.3995 秒、进程 CPU 61.3565 秒。环境为 Python 3.14.4、NumPy 2.3.5、
SciPy 1.16.3、mpmath 1.3.0。所有 55 个实际检查通过，包含 44 个高精度
参考点、继承状态 API 的不规则脉冲卷积、3 个 rho 尺度、单模态拒绝控制
和 6 个非法/超预算输入。下面两列采样误差来自与几何间距选择分开的
7,003 点 log-time 网格；它们不是严格最大值或无限候选集合中的最优值。

| A | 相同模态数 N | Q4 采样误差 | 几何对照采样误差 | Q4 全时间误差上界 | 同 N 实测结果 |
|---:|---:|---:|---:|---:|---|
| 8 | 41 | 2.108013e-4 | 3.597291e-5 | 4.606644e-4 | 几何约好 5.86 倍 |
| 12 | 71 | 3.867016e-6 | 1.437558e-6 | 6.367006e-6 | 几何约好 2.69 倍 |
| 16 | 109 | 7.086883e-8 | 5.972559e-8 | 3.208611e-7 | 几何约好 1.19 倍 |
| 24 | 201 | 2.377143e-11 | 1.592744e-10 | 本协议未计算 | Q4 约好 6.70 倍 |

Q4 三档全时间上界均通过预先声明的 1e-3、1e-5、1e-6 门槛。
有限规模并不存在 Q4 逐档占优的证据；前三档实际支持几何对照。
同 A 的旧 M5 使用 79、143、225、537 个模态，四档采样误差分别
3.154865e-4、5.916062e-6、1.104294e-7、3.420531e-11。
同 A 的状态数改善与同 N 的精度比较是不同结论。

| A | Q4 构造毫秒 | 已选间距的几何构造毫秒 | 几何 121 候选选择毫秒 | Q4 全时间验收秒 |
|---:|---:|---:|---:|---:|
| 8 | 2.503 | 0.0220 | 101.657 | 0.616 |
| 12 | 3.908 | 0.0204 | 102.528 | 10.836 |
| 16 | 7.213 | 0.0222 | 159.878 | 48.984 |
| 24 | 15.106 | 0.0608 | 310.531 | 本协议未计算 |

这些时间是一次资格运行中的测量，适合区分构造、候选选择和验收成本，
没有作为稳定硬件性能榜。几何间距可缓存，不能把其选择成本重复算到每次
前向；两种算子的在线推进均复用 N 维正谱状态。A=24 的采样优势不等于
已得到 1e-11 全时间误差界；该精度下本文网格余项方法的验收成本仍是实际限制。

结果 JSON 的 SHA256 为
`1783baecdb0f0c5b50cf20cd108a0d90ebebc7c053ba2721fdf2e98a46992144`，
谱 JSON 为 `d3d54ebfd4af7e6191cc2c58421c9d043ee10acd08e0efde7dc91942e907df63`。
源码摘要和各项布尔验收在结果文件中；代码复用的旧记忆实现摘要也一并记录。

### 6.2 对原目标仍不能外推的部分

总体上不能从一个 kernel 的优劣推断 HCSN 已优于 SNN/Transformer，
也不能把渐近状态维数结果当成已经存在同维在线自适应状态更新器。
theta 自适应历史原文明确保留后一项未完成工作。
