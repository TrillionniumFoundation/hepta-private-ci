# Hepta 细胞体系：神经科学依据、分化收益命题与精确机制实验

日期：2027-01-02  
适用范围：本轮主审计确认的 Perception、Memory、Prediction、Control、Action、Verification、Learning 七类运行时功能族。  
证据等级：已发表研究的定向综述 + 本文有限情境命题 + 精确有理数机制实验。本文实验不含模型训练、HIA 执行、独立未来任务能力测试或 RSI 改进证明。

## 1. 主要结论

七类运行时功能族可以继续作为工程组织方式。最新计算神经科学支持研究分舱计算、不同时间尺度的状态与可塑性、细胞特异的教学信号、活动依赖的稳态和选择性再生。这些机制适合成为现有细胞的可组合属性，而不是再平行建立一套按生物名称划分的功能族。

干细胞宜定义为具有继承、分化和状态迁移能力的计算契约：状态、输入输出、时间更新、参数更新、成本、版本与谱系具有统一语义。HCSN 的连续动力学、事件与 reset 可以成为算子来源；感知、记忆、预测仍应允许选择适合其任务的内部结构。统一契约不要求所有细胞采用同一个低维解析式。

要判断分化是否值得，必须测量不同算子在不同情境中的互补收益，并扣除路由错误、通信、状态管理、生成、编译、验证与迁移成本。下面的命题与实验给出这一问题的可检验形式。它们没有证明某种细胞化架构优于所有可实现相同功能的通用模型。

## 2. 已发表研究及其工程含义

检索截至 2027-01-02；下表链接均指向正式期刊或会议版本。部分出版商网页直接读取失败时，使用检索工具返回的出版商摘要、正文或方法段落核实，没有把未取得的全文细节作为结论。

| 来源 | 经核实的发现与范围 | 对现有框架的含义 |
|---|---|---|
| [R1] Yao et al., Nature, 2023-12-13 | 鼠脑转录组与空间图谱分为 34 classes、338 subclasses、1,201 supertypes、5,322 clusters；分类具有层级性。 | 生物分类数不能转换成 AI 必需类型数。功能族、参数亚型、位置和连接模式应分开表示。 |
| [R2] Ding et al., Nature, 2025-04-09 | MICrONS 中功能特征相似的神经元具有偏好连接，存在高阶结构；训练 RNN 的相关连接消融影响任务性能。 | 检验功能相似连接与同节点数、同度数、同通信预算随机图的差异。拓扑应由任务证据支持。 |
| [R3] Francioni et al., Nature, 2026-02-25 | 小鼠 BCI 实验发现细胞特异、带符号的树突教学信号；信号来源和跨层传播形式仍有未决问题。 | Learning 增加带来源、目标和时刻的向量调制端口。不要只依赖无类型的全局 reward 广播。 |
| [R4] Yaeger et al., Nature, 2026-12-23 | 成年小鼠视觉皮层 layer 5 树突平台电位支持快速、甚至单次表征变化；范围是具体细胞与任务。 | 研究事件触发的可塑性窗口与 eligibility trace。单次拟合与未来任务泛化分别验证。 |
| [R5] Jang et al., Nature Neuroscience, 2026-03-25 | 大鼠任务中，多巴胺与乙酰胆碱动态的相位关系分别关联随后学习或当下动作强度。 | Control/Action 的执行强度与 Learning 的参数更新使用不同作用域和时间语义。 |
| [R6] Dewa et al., Nature, 2025-10-15 | 星形胶质细胞集合将慢状态、重复经历和神经调制结合，参与记忆稳定；不能等同于全部经历内容的存储。 | Memory 研究快写入、慢巩固和重复访问触发稳定化，并与廉价时间平滑比较。 |
| [R7] Dohare et al., Nature, 2024-08-21 | 长期学习中存在可塑性丧失；选择性重置低效用单元等方法改善实验中的持续学习。可塑性与遗忘不同。 | 细胞替换分别测新任务学习能力、旧知识保留、休眠单元比例及替换成本。 |
| [R8] Hafner et al., Nature, 2025-04-02 | DreamerV3 在超过 150 个任务中使用统一配置，通过世界模型和想象轨迹改进行为。 | Prediction 的预测质量和 Control 的真实任务收益必须分别接受评价。解析算子正确不能代替端到端任务有效。 |
| [R9] Behrouz et al., NeurIPS 2025 | Nested Learning 研究不同 context flow、更新层级和频率，提出 self-modifying Titans 与连续记忆体系。 | 区分状态、参数及学习规则的更新时间；论文中的自修改机制不是无限 RSI 的证明。 |
| [R10] Zhang et al., ICLR 2026 | DGM 修改代理代码并以编码任务评价，保留多样化谱系；其正式定义使用冻结的预训练基础模型。 | 与冻结底模但工具/流程可修改的强代理比较。区分执行器改进和改进算法本身的改进。 |
| [R11] Moreno et al., Nature Communications, 2026-07-13 | 相同 NCA 局部规则支持数百实体模块的形态分类和故障定位；实体任务与形状范围有限且有通信/收敛成本。 | 分别验证局部通信、失效恢复、自组织和能力改进，不把其中一个结果替代其他验收。 |
| [R12] Yao et al., Nature Communications, 2026-10-15 | 简化树突状态更新与线性注意力建立数学类比，研究稀疏写入和混合注意力；不追求完整离子通道模拟。 | HIA 可编译分舱状态、稀疏写入、衰减和重置的组合，不必复现每个生物细节。 |

DGM 应引用 ICLR 2026 正式版本，而不是继续标为未发表的 2025 预印本。[R4] 的快速可塑性结果发表于 2026-12-23。[R12] 的出版商页面列出 2026-11-13 的 version of record 更新；其初次在线发表日期为 2026-10-15。

## 3. 分化收益命题

### 3.1 定义与前提

任务情境集合为有限集合 $\mathcal C$，概率为 $p_c$。执行前允许使用的情境信号对所有比较对象相同。有限算子集合为 $\mathcal K$，在情境 $c$ 使用算子 $k$ 的期望净效用为

$$
u_{c,k}=\mathbb E[\text{任务收益}-\lambda\,\text{执行成本}\mid c,k].
$$

所有方案必须满足共同资源可行性要求。若额外路由改变了算子的可用执行预算，必须在改变后的预算下重测 $u_{c,k}$，不能只扣除一个未反映预算缩水的常数。

这里先假定各固定算子采用共同的一次性成本 $F_0$，分化系统的一次性成本为 $F_1$。任务期限 $H$ 为评价前声明的正整数，额外运行成本为 $d\ge0$。定义

$$
h_H=d+\frac{F_1-F_0}{H}.
$$

$F_1-F_0$ 是差额；本实验的值为正。系统从零启动时两边各自的完整成本仍分别计入效用。

### 3.2 命题一：精确情境路由的收益

最佳固定算子与最佳情境路由的效用差为

$$
\boxed{
\Delta_{\rm exact}
=\min_k\sum_c p_c\bigl(\max_j u_{c,j}-u_{c,k}\bigr)-h_H.
}
$$

**证明。** 最佳固定算子效用中的任务部分为 $\max_k\sum_c p_cu_{c,k}$，精确情境路由的任务部分为 $\sum_cp_c\max_ju_{c,j}$。两者之差等于
$\min_k\sum_cp_c(\max_ju_{c,j}-u_{c,k})$；再扣除差额成本 $h_H$ 即得结论。

因此，保留分化的条件是可测的情境互补性超过差额成本。若一个算子在所有正概率情境都最优，则互补项为零；在正差额成本下，分化方案严格劣于该固定算子。

### 3.3 命题二：有误路由时的收益

对每个情境，令 $\pi(k\mid c)$ 为实际路由至算子 $k$ 的概率。其相对于精确路由的损失为

$$
L_{\rm route}
=\sum_c p_c\sum_k\pi(k\mid c)\bigl(\max_j u_{c,j}-u_{c,k}\bigr).
$$

于是

$$
\boxed{\Delta_{\rm noisy}=\Delta_{\rm exact}-L_{\rm route}.}
$$

**证明。** 在每个情境中，用 $\sum_k\pi(k\mid c)u_{c,k}$ 替换最大效用；两者的差恰好是该情境的路由损失，加权相加即得结论。

两个情境的概率为 $p,1-p$；$A$ 在情境 0 优于 $B$ 的净效用差为 $a>0$，$B$ 在情境 1 优于 $A$ 的差为 $b>0$。两类误路由率分别为 $\varepsilon_0,\varepsilon_1$，则

$$
\boxed{
\Delta_{\rm noisy}
=\min\{pa,(1-p)b\}
-p\varepsilon_0a-(1-p)\varepsilon_1b
-d-\frac{F_1-F_0}{H}.
}
$$

最佳固定算子的不可避免损失为 $\min\{pa,(1-p)b\}$，错误路由分别损失 $a$、$b$，这同时给出上述公式的直接证明。

若运行阶段剩余收益
$g=\min\{pa,(1-p)b\}-p\varepsilon_0a-(1-p)\varepsilon_1b-d>0$
且 $F_1>F_0$，严格正净收益所需的最小整数任务期限为

$$
H_{\min}=\left\lfloor\frac{F_1-F_0}{g}\right\rfloor+1.
$$

若 $g\le0$，增加任务期限不能使该方案获得严格正净收益。

### 3.4 不能从命题推出的结论

固定算子是一个受限比较类。能使用相同情境信号、实现相同条件映射且具有相同成本的通用模型，与分化实现的效用完全相同。这由两者相同的任务结果及成本直接得到。分化本身没有赋予额外可计算函数。

因此，比较必须包括强条件模型。共同预算上限也不表示某个基线已经充分利用预算或在预算内最优。是否存在训练效率、部署效率或在线适应优势，需要在实际模型与任务上独立测量。

## 4. 精确有理数实验

### 4.1 可重跑范围和冻结设置

全部输入在 [specialization_exact/settings.json](specialization_exact/settings.json) 声明；命名反例同时固定在脚本源文件中。源码和设置的 SHA-256 被记录于结果 JSON。设置摘要：

- 四个收益表：互补、完全冗余、单个算子全面占优、不对称互补。
- 情境 0 概率：$1/5,1/2,4/5$。
- 两类路由错误率分别取：$0,1/10,1/2$。
- 每任务额外路由成本：$1/50,1/20$。
- 未来任务期限：$1,5,10,100$。
- 共 $4\times3\times3\times3\times2\times4=864$ 个组合。
- 每个算子的基础执行成本为 $1/20$；共同每任务运行成本上限为 $3/20$，共同一次性成本上限为 $6/5$。
- 固定算子的一次性成本为 $1/5$；分化系统为 $6/5$，拆为设计、编译、验证、迁移四项。两者差额为 $1$。
- 所有计算使用 Python 标准库 fractions.Fraction；仅绘图转为浮点数。没有采样或随机种子。
- 此处成本是明确假设的效用等价单位，不是硬件耗电、执行时间或真实开发成本测量。

四个比较对象为弱通用算子、最佳固定算子、同映射且同成本的条件路由单体，以及同映射但假设成本更低的条件路由单体。最后一个用于展示成本条件的反例，不是在声称实际单体实现已达到这些成本。

重跑命令（仓库根目录）：

~~~sh
python3 research/cell_system_review_20261231/vision_20270102/specialization_exact/run_specialization.py
~~~

该脚本使用 Python 3 标准库生成 CSV/JSON；matplotlib 存在时另外生成 SVG。本次使用 Python 3.12.16、matplotlib 3.10.8。两次执行的 results.csv、phase_grid.csv、results.json、specialization_phase.svg 字节完全一致。

### 4.2 实际枚举结果

| 收益结构 | 设置数 | 分化优于最佳固定算子 | 持平 | 分化较差 |
|---|---:|---:|---:|---:|
| 互补 | 216 | 38 | 0 | 178 |
| 冗余 | 216 | 0 | 0 | 216 |
| 单算子全面占优 | 216 | 0 | 0 | 216 |
| 不对称互补 | 216 | 20 | 2 | 194 |

这个网格是预先列出的机制设置，不代表真实任务分布；38/216 等比例不能解释成真实系统成功概率。

864 个直接积分结果全部等于一般收益恒等式；其中 432 个适用严格互补条件的设置还与两情境闭式公式完全一致。这是精确代数模型的一致性验证。

所有 864 个设置都与同映射、同信息、同成本的条件单体持平；假设运行及一次性成本更低的同映射单体在所有设置中更优。这两个结果来自明确构造的比较条件，不是新的模型实验发现。

另有 **303 个设置**同时满足“优于弱通用算子”和“劣于最佳固定算子”。这说明仅使用弱基线会产生错误的架构解释。

### 4.3 有代表性的反例

| 设置 | 相对弱通用算子 | 相对最佳固定算子 | 含义 |
|---|---:|---:|---|
| 互补；$p=1/2$；两类错误率 $1/10$；$d=1/50$；$H=100$ | $9/50$ | $13/100$ | 互补性超过误路由及完整成本；严格正收益的最小整数期限为 8。 |
| 同上，$H=5$ | $-1/100$ | $-3/50$ | 若漏掉一次性差额成本，会误报运行阶段 $7/50$ 的优势；完整摊销后退化。 |
| 互补；两类错误率 $1/2$；$H=100$，其他同上 | $1/50$ | $-3/100$ | 弱基线仍显示改善，最佳固定算子显示退化。 |
| 冗余；零错误率；$d=1/50$；$H=10$ | $3/100$ | $-3/25$ | 增加无互补性的专家不能创造收益，但弱基线会掩盖额外成本。 |
| 不对称互补；$p=1/5$；两类错误率 $1/10$；$d=1/50$；$H=100$ | $151/1000$ | $-9/1000$ | 稀有情境的互补收益很小；严格正收益须至 $H=1001$。 |
| 互补；$p=1/2$；两类错误率 $17/40$；$d=1/50$；$H=100$ | $1/20$ | $0$ | 精确零收益边界，不以浮点误差决定符号。 |

在上述所有反例中，同映射且同成本的条件单体差值都为零。

### 4.4 相图

![精确机制相图](specialization_exact/specialization_phase.svg)

相图取 $p=1/2$、$d=1/50$，扫描对称路由错误率和未来任务期限。左图是互补算子，右图是冗余算子。数据包含 1,122 个坐标，每个坐标均有两种结构的精确有理数结果；绘图使用离散网格和对数任务期限轴。图中虚线为解析零收益边界。低于 $-1/4$ 的值共用最低颜色，原始 CSV 保留完整数值。

## 5. 七类功能族的机制研究与 HIA 开发顺序

| 现有功能族 | 候选机制 | 核心验收量 |
|---|---|---|
| Perception | 分舱输入、局部非线性、上下文调制、不确定性输出 | 相同信息与预算下的跨情境表征和少样本适应 |
| Memory | 快状态、慢巩固、稀疏写入、来源及内容绑定 | 未来检索、抗干扰、旧任务保留、真实存储与写入成本 |
| Prediction | 局部世界模型、误差与置信度、事件时间预测 | 新轨迹预测与校准；预测改善对实际控制收益的贡献 |
| Control | 情境路由、抑制门控、活动与资源稳态 | 互补收益、误路由损失、稳定性、探索能力和路由成本 |
| Action | 有时间与效果语义的执行、反馈返回、重复请求处理 | 正确外部效果、延迟与错误归因 |
| Verification | 独立结果来源、固定接口、明确异常与超时 | 真实任务成功与代理评分的一致性，评价路径独立性 |
| Learning | 向量调制、eligibility traces、事件更新、选择性再生 | 延迟信用分配、长期可塑性，以及后续学习效率 |

HIA 计划按接口语义递进，不预设尚未验证的 opcode：

1. 在共同 cell 契约中声明状态布局、输入/反馈/教学端口、更新作用域、时间语义和资源计量。序列化必须能识别版本并支持状态迁移。
2. 先实现可单独复核的算子：分舱聚合、trace 衰减、触发事件、稀疏写入、稳态控制和选择性重置。使用确定性参考实现与 native 输出对照，真实记录目标平台和编译成本。
3. 将算子接入现有七类 family 的 adapter，保留满足同一接口的基线替代实现，以支持有效消融。
4. 在有延迟反馈和任务切换的组合任务中评价真实收益。Prediction 预测改善、Learning 更新正确、Action 外部效果正确分别记录。
5. 只有在独立未来任务和完整成本条件下确认收益后，才将候选纳入持久谱系。无需为每项机制建立新的顶层 cell family。

## 6. 机制消融与后续研究判据

### 分舱与信用分配

比较现有 cell、同预算普通 RNN/MLP、分舱 cell、分舱加向量教学信号，以及在细胞之间打乱教学信号但保留数值分布的对照。额外监督信息必须一致，避免把更多监督的收益误归因于树突结构。

### 快速更新与延迟信用

比较即时更新、长 trace、事件触发更新及常规优化器。独立改变奖励延迟与任务干扰，测未来适应速度及保留。已见轨迹上快速拟合不等于未来任务学习能力。

### 慢巩固与稳态

比较快状态、快慢双状态和具有相同状态量的简单 EMA。分别报告新任务学习、旧任务保留、写入次数、状态大小和恢复成本，判断复杂机制是否优于廉价平滑。

### 再生与功能连接

细胞替换比较不替换、随机替换、低活动替换、低任务效用替换。图结构比较功能连接、同度数随机图和现有图，并匹配消息与计算预算。节点失效与消息异常测试用于评价容错，不能单独作为能力提升证据。

### 功能族的贡献

定义某类细胞的贡献为 $D_j=J(S)-J(S_{-j}^{\rm matched})$，替代实现须满足原接口并尽量匹配资源。直接删除必要接口使系统无法运行，只说明程序依赖。必要时对关键两类计算交互项
$I_{ij}=J(S)-J(S_{-i})-J(S_{-j})+J(S_{-i,-j})$，同时记录替换导致的成本变化。

未来任务评价直接复用仓库的独立验收机制；本文没有新增 fixed-n 或 anytime gate。候选与消融配置必须在确认评估前冻结；反复用于选择候选的诊断任务不能继续被当成独立未来证据。

执行器改进是新系统更会完成任务；学习器改进是将新旧学习器应用于相同起始系统和搜索预算后，新学习器产生的后继系统具有更好的独立未来表现。后一种实验才直接检验改进能力本身是否提高。本文机制实验尚未进行该项验证。

## 7. 原始文献链接

- **[R1]** Yao et al. A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain. Nature 624, 317–332 (2023). https://doi.org/10.1038/s41586-023-06812-z
- **[R2]** Ding et al. Functional connectomics reveals general wiring rule in mouse visual cortex. Nature 640, 459–469 (2025). https://doi.org/10.1038/s41586-025-08840-3
- **[R3]** Francioni et al. Vectorized instructive signals in cortical dendrites. Nature 652, 1254–1263 (2026). https://doi.org/10.1038/s41586-026-10190-7
- **[R4]** Yaeger et al. Dendritic plateau potentials drive rapid plasticity and learning in the neocortex. Nature (2026). https://doi.org/10.1038/s41586-026-11327-4
- **[R5]** Jang et al. Acetylcholine demixes heterogeneous dopamine signals for learning and moving. Nature Neuroscience 29, 840–850 (2026). https://doi.org/10.1038/s41593-026-02227-x
- **[R6]** Dewa et al. The astrocytic ensemble acts as a multiday trace to stabilize memory. Nature 648, 146–156 (2025). https://doi.org/10.1038/s41586-025-09619-2
- **[R7]** Dohare et al. Loss of plasticity in deep continual learning. Nature 632, 768–774 (2024). https://doi.org/10.1038/s41586-024-07711-7
- **[R8]** Hafner et al. Mastering diverse control tasks through world models. Nature 640, 647–653 (2025). https://doi.org/10.1038/s41586-025-08744-2
- **[R9]** Behrouz et al. Nested Learning: The Illusion of Deep Learning Architectures. NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html
- **[R10]** Zhang et al. Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents. ICLR 2026. https://openreview.net/forum?id=pUpzQZTvGY ; formal paper: https://openreview.net/pdf?id=pUpzQZTvGY
- **[R11]** Moreno et al. Smart cellular bricks for decentralized shape classification and damage recovery. Nature Communications 17, 5932 (2026). https://doi.org/10.1038/s41467-026-75166-7
- **[R12]** Yao et al. Dendritic computation bridges neuroscience and foundation models. Nature Communications 17, 11654 (2026). https://doi.org/10.1038/s41467-026-77929-8

## 8. 文件与可重复性

- [run_specialization.py](specialization_exact/run_specialization.py)：精确计算和绘图脚本。
- [settings.json](specialization_exact/settings.json)：冻结的网格、收益、成本和范围声明。
- [results.csv](specialization_exact/results.csv)：864 个组合的逐项有理数结果。
- [phase_grid.csv](specialization_exact/phase_grid.csv)：1,122 个相图坐标的两种结构结果。
- [results.json](specialization_exact/results.json)：命名反例、汇总、运行版本和文件 SHA-256。
- [specialization_phase.svg](specialization_exact/specialization_phase.svg)：可独立使用的标准矢量相图。

设置文件 SHA-256：a2558473a981b8d2f236078db1cadf114617a03e9c2238e4ffe8d2501e996b3f。

这些文件构成一个完整、可重跑的有限机制研究单元。其结论适用于明确列出的效用、成本和路由假设；真实 Hepta 细胞的收益表、路由误差及完整成本仍需由独立任务测量得到。

