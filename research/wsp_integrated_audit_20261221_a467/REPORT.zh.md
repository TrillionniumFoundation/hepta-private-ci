# Hepta Weight-Space Programming：真实权重、复现、消融与 HIA 实现

日期：2026-12-21（America/New_York）。本报告汇总本次实际执行的研究与工程结果。所有来源、失败尝试、模型身份和原始精确结果由相应源码提交及私有工件支持；新旧数据和不同模型体系分别报告。

本报告的CVaR95统一指loss分布中最坏5%尾部的条件平均损失，对应原生风险核的尾质量β=1/20。

## 一、已经可以作出的判断

直接编辑适合可定位、可达、可验证的局部参数问题。当前最有价值的进展是明确哪些修改不值得继续反复求解，以及把候选生成、实际策略评价和失败回滚连起来。

本次官方 WeightCode/SCAN 程序复现确实把新组合任务从0/2568提高到2563/2568，保留旧任务996/1000，且输出文件与作者发布的child完全相同。真实pocket4 checkpoint的结论更克制：旧480行上的所有已评估编辑均保留28个正确答案；在固定scorer3输入和0.5%父权重范数球内，452个错误在理想merged线性模型中全部不可纠正。对有明确条件的F32误差包络，仍有451个可以排除。

Hepta Neuron的解析core与学习读出必须分开诊断。第一次先冻结后采样的64世界上，两个保守READ49编辑的root收益完全为零；完整BP的一个固定checkpoint均值改善，但有25/64负根世界且尾部损失上升。8组参数交叉消融进一步显示：单组、任意两组替换的均值都下降，三组共同替换才出现这次正收益。第二批全新64世界没有复现这项改善，四个BP与八个闭式迁移模型在两种law下的平均任务效用全部低于E6；原305世界也没有支持八个迁移版本的收益。因此，表示与读出协同、训练代理目标与根策略目标错配、泛化，必须分别解决。

这些结果已经产生五项可执行代码：HIA表示冲突预检、真实F64修改/逆向恢复、单步政策优势门、Q32递归值数值核，以及具有向外误差界的混合分布CVaR核。它们是原生执行组件。正式live接口已重新核验可用，但目前发布的v8标量ABI不能直接导出新增v9缓冲区函数；完整生产NDU目标绑定和实际模型采用仍未完成。

## 二、pocket4 实际模型与权重

### 2.1 检查到的资产

| 对象 | 实际规模 | SHA256 |
|---|---:|---|
| 基础模型 | 170 tensors；321,908,995个F16参数及1个含3标量的F32温度buffer张量；643,835,514字节 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 当前adapter | 6 tensors；2379个F32参数；9988字节 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 父adapter | 4 tensors；2313个F32参数；9572字节 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |

基础模型的实际结构包含256000×768词嵌入、2304×768的QKV权重，以及PRICE/ACT相关读出。这里按真实tensor结构描述，不凭尺寸猜测模型品牌。以下为adapter的全部可编辑组：

| 组 | A形状 | B形状 | 因子参数数 | 展开后的坐标数 |
|---|---|---|---:|---:|
| act_head.2 | 1×64 | 2×1 | 66 | 128 |
| scorer.1 | 2×768 | 4×2 | 1544 | 3072 |
| scorer.3 | 1×768 | 1×1 | 769 | 768 |

实际更新采用BA，比例为1，没有另乘alpha/rank。与父adapter共有的四个tensor中有2214个F32字发生变化，另新增66个ACT参数。这些身份来源于真实文件与部署源码，不能用Hepta Neuron研究模型的4324参数MLP代替。

### 2.2 训练状态与数据来源

在UTC 2026-12-22 00:47:13的实际检查中，worker为NO_FORWARD_TRIAL，RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2，正在等待成熟标签。该时刻可用内存约10.09GB、PSI为0且内存准入通过；观察到的主要瓶颈是数据来源。默认collector没有取得可用QUOTE，执行链启动停在B05_ACCEPTED_LIFECYCLE_INCOMPLETE。

随后通过原生只读WATCH和共同collector的明确provider入口获得新行情，并修复了保留来源身份的冻结适配器。训练loader会拒绝evaluation-only cohort。这使新采样与训练保持明确的角色约束。新的真实成熟评价及其固定候选结果在本报告后续追加章节中单列；它们不与旧480行混作独立样本。

结束前于New York 21:27:01再次只读核对，基础模型及六张量adapter的SHA都未变化，trainer服务运行，但RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2。此时状态为`HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，MemAvailable约8.397GB、低于原8GiB准入要求；默认source仍有24个INPUT_UNAVAILABLE，collector当前96个FAILURE、0个QUOTE。独立研究WATCH的成功不能被写成生产collector已恢复。此次跨文件检查没有原子快照保证，完整时间戳与稳定文件描述符身份保留在证据中。

### 2.3 旧480行：改善loss并未改正答案

14个唯一工件、24个比较臂均保留。基准CE为2.337625876913、Brier为0.984123398226、正确28/480。闭式ridge及其多个投影梯度对照产生相同字节，CE为2.326759601903、Brier为0.980677929053。直接CE优化为2.326756039272；打乱标签对照为2.326759847563，数值非常接近。随机修改CE为2.339888869814。

所有这些臂正确数仍是28/480，PRICE答案没有改变。未保护的候选出现311到312行ACT原字漂移，未通过既有行为保护；protect40版本的CE收益约7e-10。PRICE softmax的top1、top1-top2、entropy等会重新构成ACT输入，因此ACT tensor没变，并不意味着ACT行为没变。该结果支持加强功能级保护，而非仅检查未编辑tensor的字节。

### 2.4 停止无效同支持优化的几何依据

固定scorer3输入，记真实目标与当前竞争选项的特征差为v，父行权重为w0，允许修改满足||w−w0||≤ρ。则

\[
\sup_{\|w-w_0\|\le\rho}w^Tv=w_0^Tv+\rho\|v\|.
\]

本次以真实F32存储字的精确二进有理值计算内积，并把平方根向上舍入。即使放松global与protect40约束，452/452错误的上界仍小于0。因此在这个更大的理想可行集合中都不能击败原竞争项。最接近的一行，原margin约0.01452136，最多可恢复约0.000265895；其最优目标减竞争项上界仍为−0.0142553385。

F32扩展额外假设固定输入、scorer1不变、无TF32、无溢出或FTZ扭曲、没有使纯相对舍入误差模型失效的非零subnormal中间量、因子实现条件良好，且每个标量路径不超过4096次舍入。在这些条件下451/452仍不可纠正，row192保留为未决。此结论不覆盖上游表示、scorer1、任意病态因子重参数化或完整NDU。它足以否定在同一支持、同一半径下不断重跑当前优化器能解决主要错误的假设。

## 三、最新文献与本次可复现结论

本次检索覆盖2026年11月至12月18日可获取的原始论文、作者项目与代码。以下多数是新预印本或作者实验，未统一视为同行评审结论。

| 工作 | 核心内容及本任务含义 |
|---|---|
| Sparks of Weight-Space Programming，11月2日 | 作者通过架构、激活、反馈与程序化编辑修复特定模型；编辑阶段不做神经BP，不代表发现、探测和验证没有计算成本。作者报告的长交互和多轮forward必须计入成本。[1] |
| WeightCode / Weight-Intelligence，11月19日，后续修订 | 提供可执行权重程序、多个任务和训练控制。本次实际复现其SCAN程序并核对child身份；这是一个803975参数的组合任务模型。[2][3] |
| WeightLoop，11月 | 包含中心差分方向与ridge拟合。它可以不反传，但仍使用梯度相关的响应信息。[4] |
| HypoLoop，11月 | 结合局部响应估计和非线性优化；部分步骤使用Adam，不能整体归为完全无优化器方法。[5] |
| Diagnosis/Repair，12月9日 | 作者观察到大量收益来自输出层修复，并与受限微调接近；提示必须检查校准、格式与读出故障。[6] |
| HAR，12月17日 | 报告部分任务中很小的数据训练基线仍可胜过WSP，提醒不能省略强训练与完整费用比较。[7] |
| ALTER，12月10日 | 用训练后的更新及闭式投影保护旧能力；不是从零完全免训练。本次完成其线性代数部分的独立核验，没有声称复现机器人任务。[8] |
| ASPIRE，12月18日 | 在固定激活上用协方差重构被移除贡献；完整部署收益还包含蒸馏。这里进一步把局部重构思想用于真实Neuron表示之间的读出传输。[9] |
| NeuralOS，12月7日 | 强调编辑历史和恢复；后续修改依赖前序模型时，恢复前缀并重放后继比简单减去一个delta更合适。[10] |
| WSP与GRPO比较，12月16日 | 对任务格式、终止与内容能力分开比较，避免把接口修补全部解释为推理能力提升。[11] |

REA指Reverse Engineer Anything，其MCP/CLI工作方式可以作为检查与操作工具的参考；它本身不构成神经权重优化定理。[12] GPT在这类系统中的有效位置，是提出可检验的内部机制假设、调用受限工具和解释证据；单独阅读大量浮点数不提供可靠的功能定位。

### 3.1 官方SCAN：实际复现与完整组件消融

固定官方源码提交 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`。父参数SHA为 `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`；实际重放得到作者同一child `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，共修改257个参数。

| 修改组成 | 新组合任务正确率 | 旧任务正确率 |
|---|---:|---:|
| 基准 | 0/2568 = 0% | 996/1000 = 99.6% |
| embedding E | 0% | 99.6% |
| output row W | 0% | 99.6% |
| bias b | 600/2568 = 23.3645% | 99.6% |
| E+W | 0% | 99.6% |
| E+b | 2044/2568 = 79.5950% | 99.6% |
| W+b | 683/2568 = 26.5966% | 99.6% |
| E+W+b | 2563/2568 = 99.8053% | 99.6% |

完整程序145.384秒、heldout读出63.291秒；六消融过程274.916秒。去掉重复计数后，共47372个forward行，完整两个执行过程487.380秒，另保留先前304.145秒的超时尝试及其未知部分计数。这里重放现成程序，没有再调用LLM发现修改，所以不能把该时间当作从零发现方法的总成本。

输入重合审计发现299/2568新任务输入和1000/1000旧任务输入曾出现在可见或枚举输入中。正式测试标签未交给编辑程序，但应称为标签留出、输入有部分暴露的比较。程序具有语法知识和大量探测；不能把它与只接收65个已饱和监督样本的BP当作严格同信息量对照。新增真实BP控制及其完整限制另列。

## 四、Hepta Neuron 的实际结构与缺陷定位

研究checkpoint使用X85=public43+mass33+bank9，经过H48=tanh(W1X+b1)，再由四个raw输出生成六个动作分数。全部MLP共4324参数，其中读出196参数。

| 模块 | 当前实际接口 | 本次证据及意义 |
|---|---|---|
| 状态表示 | W1/b1，85→48 | 六组13状态的精确hidden别名都不可从E6/R3等已核策略root到达，且差别处于极小数值平局；没有据此乱加特征。组件消融则确认表示与读出存在协同。 |
| First-Passage/Reset | 独立解析core与表 | 保持固定，未发现足以解释当前端到端损失的新实现错误。正确算子仍需要正确环境参数与观测模型。 |
| Continuation Q | raw前三行对应WAIT、READ、REPAIR | 旧联合编辑的主要损失集中在首次WAIT→READ分歧所代表的整条后续策略组；局部拟合不保证root收益。 |
| Belief | raw第四行经sigmoid | 必须同时考虑它对停止、提交及风险的影响。 |
| Call/Put | q4=1−2p、q5=2p−1 | 两者是同一二元终点任务的互补读出，不是两组可独立任意修改的金融期权价格。 |
| NDU控制 | typed utility/risk/resource与递归路径 | 明确目标和单位后才能接受候选；均值、逐世界CVaR与混合CVaR不可互换。 |

### 4.1 从错误修补方向得到的实证

对旧bad-joint读出仅修READ bias时，同时保护有益READ和阻止有害READ所需区间为空：下界约+0.0104527，上界约−0.0969668。四个偏置修补臂都被完整305世界评价拒绝。

把支持扩大到READ整行49参数后，450个开发margin约束全部可满足，但完整305世界上independent均值增益约+0.003496、调用增加约1.099；learned均值反而约−0.000888，同时增加调用和尾部风险。证明局部margin可行，不等于端到端目标被修复。

随后回到E6，从两个law的Q^E6构造单步效用优势与调用优势，对所有可能crossing施加保护。原F64目标margin出现8.23e-17短缺时，候选严格拒绝；新协议统一收紧所有RHS 1e-12，再生成可行候选。独立精确二进有理上下界审计的P−D约为1.48e-13与2.03e-13，限定的是这个49维凸问题，不是全部NDU最优。

### 4.2 政策改善条件

有限DAG、同一完整law下，有

\[
\Delta V=(I-P_{\pi_1})^{-1}A_U,\qquad
\Delta N=(I-P_{\pi_1})^{-1}A_N.
\]

逆矩阵由有限非负矩阵幂之和构成。因此所有A_U≥0保证该图所有状态价值非下降；再要求所有A_N≤0，则对任意统一非负调用价格c，V−cN也非下降。严格root提升还要求真正到达正优势修改点。该条件用于开发图，不能无条件推广到新世界，也不能由均值优势直接推出CVaR改善。

### 4.3 同时核对到的最新HCSN研究增量

仓库并行更新的HCSN forward-feedback v4也已查阅固定提交`65ed69159c4044d55adf4f86f782b021069f5242`的源码说明及RESULTS。它沿先前失败的32维effective方向取四个预先列出的负系数，四个均通过256样本fit选择条件，最终fit CE从0.8309538352降到0.8307883246，正确数仍为195/256；随后一次1495 development评价为1133正确、CE 0.8836217731。

这部分是本轮查阅到的另一个已记录仓库执行，不是本次三个agent重新运行的实验。其新阶段2519个free forward、0 body BP/JVP/VJP、0新回归；继承方向使用过输出CE导数且已有前序求解成本，不能整体称为完全无导数。该结果进一步支持“解析轨迹可达、局部CE改善和最终能力提升是三个不同问题”。这里不把HCSN小型checkpoint、E6决策MLP与pocket4大checkpoint混为同一模型，也不在缺少同批raw development基线时宣称development提升。[仓库固定结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65ed69159c4044d55adf4f86f782b021069f5242/tools/hcsn/feedback_edit_20261221/RESULTS.json)

## 五、首轮独立64世界：直接编辑与真实BP

两种直接编辑、四种真实全MLP Adam、E6/R3及失败dual控制共10模型先冻结，再一次取随机tape，排除4368个已曝光历史签名。得到32 IID+32 OOD、29129状态、128个law图；全部图先于模型预测封存，全部动作先于价值计算封存。

真实BP更新全部4324参数，两个学习率各5000步，保留1000/5000步快照；共10000个Adam步、256万训练forward行及256万BP行。对实际网络梯度的独立检查最大误差约4.36e-12。全流程29.765CPU秒、31.182wall秒。

| 候选 | learned平均效用差 | independent平均效用差 | independent调用差 | independent逐世界CVaR差 | independent负根数 |
|---|---:|---:|---:|---:|---:|
| utility READ49 | 0 | 0 | 0 | 0 | 0 |
| cost READ49 | 0 | 0 | 0 | 0 | 0 |
| Adam1e-3/1000 | −0.0101428 | −0.0011744 | −1.4555472 | +0.0003320 | 24 |
| Adam1e-3/5000 | +0.0268624 | +0.0330085 | −0.6116045 | +0.0067093 | 25 |
| Adam3e-4/1000 | −0.0092913 | +0.0029015 | −1.6216092 | +0.0032612 | 25 |
| Adam3e-4/5000 | −0.0069657 | +0.0014786 | −1.0244274 | +0.0122430 | 24 |

两个READ49只改变9或12个状态动作，未改变root可达行为，因此全部root指标为零；它们在若干不可达状态仍有负优势。这是明确的泛化失败。Adam1e-3/5000在原305世界两law均值都为负，不能只展示本批正均值。12个预声明arm-law均值的同时Hoeffding下界没有确认总体改善。

两类方法共享开发数据和E6起点，但参数支持、优化目标和算量不同；本比较没有把49维约束求解包装成与4324参数BP完全等条件的竞赛。

## 六、为什么需要联合定位：完整参数交叉消融与全局风险

### 6.1 八组交叉消融

在首批64世界已经曝光之后，固定E6与Adam1e-3/5000，不再拟合，穷举三个参数组的全部八种组合：R是W1/b1表示，C是前三个Continuation读出，B是第四个Belief读出及其耦合Call/Put。每个模型先保存，再统一评价。这是已曝光场景上的事后机制诊断，不能称作另一轮独立确认。

| 从BP候选替换的参数组 | learned平均效用差 | independent平均效用差 |
|---|---:|---:|
| 无，E6基准 | 0 | 0 |
| R | −0.0498995 | −0.0445031 |
| C | −0.0460538 | −0.0461320 |
| B | −0.0188743 | −0.0189202 |
| R+C | −0.0172674 | −0.0169499 |
| R+B | −0.0175304 | −0.0075312 |
| C+B | −0.0689214 | −0.0696693 |
| R+C+B | +0.0268624 | +0.0330085 |

全部单组和双组替换都降低平均效用。完整三组的正均值必须依赖本次具体参数组合；据此直接复制某个“看起来重要”的读出行会破坏协同。Shapley分配将independent的总增益分为R约+0.0261534、C约−0.0057301、B约+0.0125852。这些值分摊交互作用，不等于每组单独具有相同效果，也不是对真实交易市场的因果识别。

本轮实际执行233032行完整MLP forward；两个端点与原E6/完整BP输出及动作逐字相同。精确评价完成1024个payoff分布等式、932128个状态等式、2048个occupancy等式、768个端点检查和384个Shapley效率等式。首次评价因共享磁盘耗尽而中断，保存的18世界结果与失败终态均保留；修复可用空间后用完全相同源码、参数、动作和64世界重做，没有重新采样或选模型。

### 6.2 NDU不能把不同尾部风险指标混在一起

逐世界CVaR再取平均，与先混合世界分布再算CVaR，是不同目标。对固定64世界等权混合，Adam1e-3/5000的independent逐世界平均CVaR变化约+0.00670935，但混合分布CVaR变化为+0.05249556；learned分别约+0.00669494和+0.05332595。

如果某一研究偏好明确规定

\[
J=\mathbb E[R]-c\mathbb E[N]-\lambda\operatorname{CVaR}_{.95}(-R),\qquad c,\lambda\ge0,
\]

那么该固定候选相对E6的independent差为

\[
\Delta J=0.0330085342+0.61160452c-0.0524955614\lambda.
\]

在c=0时，只有\(\lambda<0.628787145\)才得到这批场景上的正值；learned阈值约0.503739286。这里没有把调用成本同时加入payoff尾部，因此不能当作另一种“成本已进入损失分布”的公式。权重、单位、风险定义、环境law和评价范围必须由同一NDU配置确定。缺少配置时应返回多指标结果和未定状态，不能擅自把缺失偏好当作0。

上述计算重用完整精确payoff分布，检查1280个世界分布与20个混合分布的总质量及均值；新增0.809 CPU秒，没有模型forward。它关闭了“平均CVaR可替代总体尾部风险”的评价口径问题，未证明总体环境或真实交易收益改善。

本节源码和完整聚合：[固定参数交叉消融与风险计算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dcb4aa66377ef6a663d441e0b5606df34f1a5730/research/wsp_factorial_components_20261221_a467)。

## 七、继续推进直接编辑：覆盖优化与表示迁移

### 7.1 扩大有益修改的可达覆盖

首轮READ49的主要问题是改到了新世界根策略不访问的状态。因此下一轮把目标改为开发集上的首次有益分歧覆盖：保持原177世界、两种law、49个READ参数、原半径、原保护规则，以标准HiGHS混合整数求解器最大化两law的等权世界平均first-hit下界。506个压缩流量等式由原DAG独立核对。

这一实验没有产生新的可采用模型。utility首次180秒求解没有incumbent；cost首次在1GiB地址空间上发生内存失败。cost只修订资源额度到2GiB，保留完全相同问题后，180秒仍没有incumbent。额外utility warm start准确提供已存在的775列可行候选，求解器接受并保留旧策略，45秒内没有找到更好策略；最后完整开发DAG重放被累计wall预算终止，因而保持E6 abstention。

所有失败都计入累计预算：utility准备、首次求解及warm start约203.280 CPU秒/359.626 wall秒；cost准备和两次尝试约193.602 CPU秒/271.647 wall秒。旧安全编辑本身仍是具有正first-hit收益的政策例子，所以“求解器在这个预算内没有返回新解”不等于问题无解，更不等于全局最优已证明。当前应把该方法作为有界候选生成路线，不能用一次超时支持理论不可行结论。

完整失败、已知政策与资源变更：[first-hit覆盖实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f/research/wsp_e6_firsthit_coverage_20261221_a467)。

### 7.2 用局部协方差迁移已存在的联合能力

参数交叉消融说明，直接复制BP的读出到E6表示上效果很差。为避免再做同样的BP，下一步利用已有四个BP模型作为固定teacher，将其输出迁移到E6的旧表示上。此处借鉴ASPIRE的局部协方差思想[9]，但并未复现ASPIRE的完整扩展、剪枝和后续蒸馏流程。

令H是E6的48维hidden及bias列，Y是teacher的四维raw logits，D按世界等权、世界内状态均匀加权。以E6原读出\(\Theta_0\)为中心求解

\[
\min_\Delta\;\|D^{1/2}(H(\Theta_0+\Delta)-Y)\|_F^2+\lambda\|\Delta\|_F^2,
\]

其唯一解为

\[
\Delta=(H^TDH+\lambda I)^{-1}H^TD(Y-H\Theta_0).
\]

使用原177开发世界、76984状态，四个既有teacher与事先固定的\(10^{-6},10^{-3}\)两个ridge值，保留全部八个模型。没有用首轮64世界进行拟合或挑选teacher。E6的W1/b1、解析core和Call/Put耦合形式保持固定，编辑支持为196个W2/b2参数。这个实验没有施加READ49的范数上限，实际变化范数约2.308至10.341，不能把它与受限READ49描述成同一预算。

闭式拟合实际消耗8.089 CPU秒/17.342 wall秒，包括76984个parent forward、307936个teacher forward和615872个缓存head计算；新增BP步数为0。已有teacher的10000步BP仍是来源成本，不能因此宣称整个能力生成过程完全没有训练。独立重建检查所有来源身份、固定参数和正规方程，最大stationarity残差约3.89e-16。

拟合残差并不是效用保证。若某状态四个raw logits误差的无穷范数不超过\(\epsilon\)，则六动作Q误差不超过\(\epsilon\)，Belief派生分支的误差实际上不超过\(\epsilon/2\)。只有teacher合法动作间距严格大于\(2\epsilon\)才保留该动作；小平均MSE不能推出这一逐状态条件，teacher本身也可能具有负效用。

八个候选的后续质量评价先于新数据生成冻结：E6/R3、四个BP、两个READ49、八个transport共16模型；同时评价原305世界与第二批全新64世界。全部4432个旧签名均加入排除集，只取一次新tape，得到32 IID+32 OOD、31099状态、128个law图。44个主要arm/law对比和两种CVaR口径事先声明。第二批结果在完成精确计算后单列，绝不根据部分结果重拟合。

拟合源码、协议和八个模型的身份：[表示迁移实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6ab1b872dadb0da644ffa6c24bb622d35572beb0/research/wsp_representation_transport_20261221_a467)。

### 7.3 第二批64世界的完整结论

全部16模型、两law、64世界已完成精确计算。下表U为任务效用，调用及混合CVaR使用independent law；均相对E6，正U较好，负调用/风险较好。A1/A2指Adam1e−3的1000/5000步，B1/B2指Adam3e−4的1000/5000步。

| 模型 | learned ΔU | independent ΔU | Δ调用 | Δ混合CVaR95 |
|---|---:|---:|---:|---:|
| 两个READ49各自 | 0 | 0 | 0 | 0 |
| BP A1 | −0.05418517 | −0.04752842 | −0.37268365 | +0.11778358 |
| BP A2 | −0.02688952 | −0.02133948 | +0.11528174 | +0.12067006 |
| BP B1 | −0.04061610 | −0.03252490 | −1.03727082 | +0.13168087 |
| BP B2 | −0.03266557 | −0.02671654 | −0.11516037 | +0.13688576 |
| A1迁移，ridge1e−3 | −0.03253340 | −0.02734209 | −1.16068391 | +0.10636581 |
| A1迁移，ridge1e−6 | −0.05932107 | −0.05472754 | −2.36918617 | −0.00149798 |
| A2迁移，ridge1e−3 | −0.03602134 | −0.03196233 | −2.01935462 | −0.01488114 |
| A2迁移，ridge1e−6 | −0.07625354 | −0.07263063 | −2.56338500 | −0.03281053 |
| B1迁移，ridge1e−3 | −0.04020556 | −0.03141053 | −0.51176835 | +0.13450784 |
| B1迁移，ridge1e−6 | −0.05887572 | −0.05293675 | −1.60181794 | +0.10768280 |
| B2迁移，ridge1e−3 | −0.03367270 | −0.02865977 | −1.73230779 | +0.04684697 |
| B2迁移，ridge1e−6 | −0.06820036 | −0.06267781 | −2.41648663 | −0.01718101 |

E6本批independent平均效用0.1930389333、调用4.3868856468、混合CVaR1.2229360849。两个READ49各改变4个不可达动作，根指标完全相同，但各law存在7个负条件状态，不能由根零差推出全状态安全。

A1/ridge1e−3和B1/ridge1e−3比各自teacher的两law均值有所改善，independent分别约+0.02018634和+0.00111437；其余六种相对teacher更差。八种全部低于E6。44个预声明主要比较的条件轮次同时Hoeffding界半径约1.84118，没有任何正总体均值获确认。这是本轮条件于过去的界，不是跨所有研究轮次未经校正的95%保证。

原305世界也已全部计算，八个新模型在两种law下相对E6的平均任务效用增益均为负；independent差范围为−0.03015186至−0.05946065，甚至开发177世界相对E6的平均根效用增益均为负。这说明不只是测试域偏移，状态均匀的logit MSE本身就未对准根策略收益。

### 7.4 已定位到的行为变化和有限候选NDU边界

重用封存动作和精确occupancy，E6在64个根有41个WAIT、23个双方向SUBMIT；A2/ridge1e−3变为18个WAIT、4个READ、42个SUBMIT，ridge1e−6则为12/6/46。所有候选根STOP均为0。调用减少主要伴随更早提交，不能解释为更高效地获取了同样证据。这里定位的是Continuation与终端双通道排序；四个读出行同时变化，不能把原因单独归给某一行。

若使用同一\(J=\bar U-c\bar N-\lambda R\)，在λ=0时E6与两个READ49的本批最优区间是independent \(c\le0.0158279915\)、learned \(c\le0.0178368724\)。更高价格先选择A2/ridge1e−3，再依次选择A1/ridge1e−6和A2/ridge1e−6。在c=0并使用混合CVaR时，E6首个风险价格边界分别约2.14784150和2.54906093。全部二维半空间\(\Delta U-c\Delta N-\lambda\Delta R\ge0\)以精确Fraction保留；这只描述16个固定候选在本批数据上的比较，没有设定未经测量的生产价格或宣称全模型全局最优。

新64验证2048个canonical/legacy/完整PMF、1990336个状态策略差等式和4096个occupancy等式；旧305新八模型验证4880个DP/PMF、4831596个状态等式、10980个occupancy等式及610个E6存档值。所有计算一致，但质量未通过。

## 八、pocket4 新行情的真正未来评价

### 8.1 从真实行情到自然成熟标签

先在America/New_York时间2026-12-21 20:19:38声明evaluation-only角色，20:24:14至21:04:12通过原native WATCH采集，21:04:14封存。共同collector取得2026条QUOTE记录，其中含重复时间戳；去重后为1003个真实更新，186个输入样本。等待自然成熟后，300秒horizon得到131行，900秒得到95行，共226行。49个outcome missing、97个未成熟horizon保持缺失，没有前向填充或回填。

这些行的时间窗口重叠，不能当作226个独立市场试验。采集阶段没有模型输出，冻结后没有拟合、候选选择或温度重估。独立观察路线恢复了quote→成熟label→固定模型评价；生产默认collector及B05恢复门仍按原状态处理。

### 8.2 16个固定对象的完整结果

| 对象 | raw CE | Brier | 正确数 | ACT原字变化行 | 原PRICE/ACT保护 |
|---|---:|---:|---:|---:|---|
| Pretrained base | 2.5401126399 | 1.0333511883 | 10/226 | 226 | 未通过 |
| 原父adapter | 2.5400087146 | 1.0333200735 | 10/226 | 226 | 未通过 |
| Current noop | 2.5369640011 | 1.0324427531 | 10/226 | 0 | 通过 |
| 直接ridge | 2.5220983875 | 1.0281795045 | 10/226 | 205 | 未通过 |
| 打乱标签ridge | 2.5220984702 | 1.0281795970 | 10/226 | 205 | 未通过 |
| 等范数随机编辑 | 2.5400376554 | 1.0333278063 | 10/226 | 147 | 未通过 |
| Protect40六个固定工件 | 约2.53696400 | 约1.03244275 | 全部10/226 | 全部0 | 全部通过 |

完整16对象的PRICE答案变化数、研究版v2建议变化数、正确答案增加数、正确答案减少数均为0。current在300秒组为5/131正确，在900秒组为5/95正确。所有v2建议为`ESCALATE_RESEARCH_ONLY`；没有下单或PnL结论。

评价运行了226次完整encoder、3616次PRICE读出和3616次ACT尾部。14个唯一工件只改scorer3，因此复用同一scorer3输入；base与parent则重新计算各自scorer1→GELU→scorer3。ACT尾部使用原DecisionModel.forward的冻结AST和重新计算的PRICE softmax特征。226行current noop重放的PRICE及ACT F32字全部等于完整GPU forward，结束时全部当前adapter字也恢复原状。root独立检查了上述重放路径及trainable_state的clone语义。

实际成功worker消耗162.654 wall秒、237.127 CPU秒，GPU峰值allocated约1.450GB、reserved约1.871GB，RSS约1.876GB。这些共享内存口径不能相加。先前两次失败均发生在forward之前：第一次原trainer持有heavy-worker锁；第二次新caller使用错误HIP proof phase，被原验证器拒绝。第三次仅修正caller枚举，保持原资源锁、verifier和隔离限制，完成唯一一次模型评价。

### 8.3 当前可作出的判断

这一新cohort确认了旧实验中的关键现象：微小loss改善没有转成答案或控制行为改善，打乱标签对照得到近似收益，未保护编辑存在ACT漂移。它不支持采用任何一个候选。旧480几何排除与新226行为结果互相补充：前者针对明确可行域给出上界，后者是实际新观测上的固定候选结果，不能互相替代。

进一步只读复用新226已经保存的scorer3输入，原样应用此前冻结的可达性公式，没有再前向或拟合。新216个错误中，理想merged球排除216/216；带同一条件F32包络时排除215/216，row67保持未解决。该行原margin约0.01216078，理想可恢复上界约0.00038217，最优目标减竞争项仍为−0.01177909。这个诊断是在评价之后进行，仍不允许拿新cohort进行编辑规划或重新拟合。

### 8.4 标签与编码的静态复核：没有发现简单的类别错位

后续对全部226行进行了一次0模型forward、0参数修改的独立语义链检查。通过已经冻结的源报价和outcome receipt，重新计算百分比收益及基点分类；F64原路径与十进制报价的精确有理数分类都与226个冻结标签一致，最接近边界的距离仍有793/106931 bp，约0.007416 bp。300/900秒期限、题干、状态、观察与可用时间均吻合；实际outcome最大延迟4986 ms，在原5000 ms范围内。这次没有逐行重算旧480行，不能把验证数量扩大为706。

部署label的`target_scaled=100*(mid_h/mid_0−1)`采用百分比单位，dataset再乘100得到bp，和题干一致。七个槽位按0到6对应`<−10`、`[−10,−3)`、`[−3,−1)`、`[−1,1)`、`[1,3)`、`[3,10)`、`≥10` bp。`bisect_right`、选项插入顺序、marker排列和logit排列一致，没有发现按表现重新排列标签的理由。

这里有一个重要的模型结构事实：七个选项的表示由各自marker位置gather后，经过同一个共享标量scorer。末层不是七条固定对应“涨/跌区间”的权重行。因此，GPT不能把scorer3的某个权重坐标直接命名为某个价格类别；需要分析选项条件下的隐藏表示及其特征对比。先前末层范数球的几何界正是针对这个共享行。

使用固定tokenizer JSON及部署common.py的纯文本函数，重构得到marker位置49、60、76、91、106、121、137，均为mask ID 4，序列长度403–845，无截断。完整HF wrapper的导入链会请求torch，被本次静态审计的模型导入禁令拒绝；成功路径使用固定Rust tokenizer backend，没有加载权重。原模型评价没有保存token ID原字，因此这些位置是确定性重构，不是当时token trace的回读。v2审计器曾用错source字段`event`，v3修正为实际`kind`，失败记录保留。

配置还存在encoder元数据`cls_token_id=1`与实际tokenizer的`cls_token_id=2`差异；实际输入构造使用后者，forward不会按前者替换输入。这是需追溯训练来源的差异，不能据此直接把首token改成1。静态一致性也不能证明模型已经学会数值行情解析，sequential选项位置偏置尚未测量。该补充检查约1.080 CPU/1.103 wall秒，新增模型调用为0，future226仍保持evaluation-only。

## 九、官方方法与真实BP的对照范围

为了提供真正的训练对照，另外实现了官方SCAN三种支持集：full、embedding+head、new row，以及与固定WSP完全相同的257坐标支持。使用原65条experience标签、两个固定学习率；所有选择只由训练CE作出，包含原base。这与上游完整dev-oracle选模型流程不同。

最初32候选、2400步的完整网格在可用CPU环境中无法按原预算完成；一次forward/backward约5.89秒，在563.768秒中断后没有完整300步轨迹，部分步数因旧日志只存于内存而未知。该失败及未知计数保留。随后独立冻结缩短协议，四个支持各两个学习率各10步，真实完成80个Adam/BP步、90个Torch forward共5850行、八个完整候选文件。训练显式使用CPU denormal flushing，官方NumPy评价关闭该设置。

| 固定方法 | 新组合exact match | 旧任务exact match | 解释 |
|---|---:|---:|---|
| 原base | 0/2568 | 996/1000 | 原身份核对后的缓存结果 |
| 官方WSP程序重放 | 2563/2568 | 996/1000 | 与作者child逐字相同 |
| full短程BP，训练CE选择 | 0/2568 | 996/1000 | 选中逐字相同base |
| embedding+head短程BP | 0/2568 | 996/1000 | 选中逐字相同base |
| new row短程BP | 0/2568 | 996/1000 | 选中逐字相同base |
| 同257坐标短程BP | 0/2568 | 996/1000 | 实际新child完整独立评价 |

前三个训练选择返回base，由参数身份和旧预测文件完整hash确定评价结果，未伪称又做了一次完整forward。同257支持选择lr0.01/10步，训练CE从5.23451e-9降到4.08827e-9，但新组合token accuracy从0.875941降到0.873791。其单独只读评价实际完成15个forward、3568行，42.838 wall秒/42.206 CPU秒，没有额外拟合或选择。

同257坐标只匹配了修改支持，没有匹配修改范数：作者直接程序的L2改变量为9.7396017175，同支持短程BP为0.07427971814，两者delta的方向余弦约−0.1187273661。因此，不能将结果差距单独归因于闭式方法与梯度法。

该结果说明：对这个已在65条经验上饱和的训练目标，继续短程BP没有得到所需组合能力；已经知道规则、可探测内部表示的程序化编辑有效。它没有证明更充分、不同数据或不同目标的训练无效。WSP拥有规则结构及大量内部探测，80步BP拥有原65个标签，两者信息不完全对等；固定程序重放也没有重新支付作者LLM的搜索成本。

优先尝试了HeptaRuntime的Colab计划。现有账户返回`NO_READY_ACCOUNT / EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING`，未分配云训练资源，因而采用有界CPU路径。没有占用未绑定的既有runtime。私有pocket4任务也不能使用仅允许公开输入的profile；另一个私有profile的8MiB输入和60秒CPU限制不足以容纳真实643,835,514字节（614.009MiB）的checkpoint。计算位置是实际资源检查的结果。

## 十、HIA原生Weight-Space Programming子系统已经落地的部分

### 10.1 五个本次新增的原生组件

| 组件 | 本次实际资格 | 作用及范围 |
|---|---|---|
| 表示冲突预检 | 291/291 native检查；4个独立Fraction检查 | 同hidden、同合法动作的兼容最优集合和非负regret下界；本次6个alias组均不可达，不能据此添加新feature。 |
| F64参数事务 | 24个功能用例及实际stage/inverse；共26 native调用 | 实际49个F64修改，完整196字快照比较，质量拒绝后196字完整恢复，147个非READ字始终不变。 |
| 单步政策充分条件门 | 30/30用例，其中17个拒绝；实际50624状态记录 | 从精确两law优势符号检查动作合法性、效用不退化与调用不增加；严格收益需要可达正优势。 |
| Q32递归值核 | 477/477 native用例，其中18个拒绝 | 有界路径的ties-to-even折扣乘法、溢出处理、区间clamp和逆序递推；覆盖完整i64边界。 |
| 混合分布CVaR核 | 275/275 native用例，其中24个拒绝；实际32混合PMF | 整数质量、Q20损失、分数尾部及向外舍入；真实精确值全部被量化误差扩展区间包含。 |

五个ELF分别为42400、21920、26024、26024、26016字节。代码经固定commit `10ffde1cc407f6779fb42a575ddc14edc8a14b95` 的Python前端、HIA直接机器码后端与GNU ld构建。原生函数真实运行并检查只读输入、输出前后canary、返回高字及边界拒绝。模型评价、源文件身份、进程所有权和存储协调仍由外层承担；不能称为全部Runtime已经HIA自举。

事务实验使用真实bad-joint父参数与READ49候选，读取已冻结的完整305世界评价后自动拒绝，调用HIA inverse恢复父代，代际0→1→2。这已经实证了“编辑后失败自动回滚”的隔离研究槽位闭环。它没有把研究候选写入生产模型。

### 10.2 与NDU递归结构的直接连接

Q32核绑定当前`hepta-ndu`的fixed.rs与recursive.rs数值语义，在固定来源`fb62276bd763c49fc44b86c4b835bc2aa2a8bd56`上实现

\[
U_i=\operatorname{clip}_{[L,H]}\bigl(r_i+\operatorname{RNE}_{Q32}(\gamma_iU_{i+1})\bigr),\quad 0\le\gamma_i\le1.
\]

最多512个事件，输入验证全部完成后才写输出。对同一已量化输入，单步舍入误差不超过\(2^{-33}\)，clamp是1-Lipschitz且折扣不超过1，因此n步与对应实数递推的差不超过\(n2^{-33}\)。输入量化误差、错误来源或错误偏好不包含在该界内。

更一般地，若有限DAG上的同一NDU聚合器对后继值单调，那么在旧值处逐状态满足\(F_{\pi_1}(V_{\pi_0})\ge V_{\pi_0}\)，就能用逆拓扑归纳推出\(V_{\pi_1}\ge V_{\pi_0}\)。但clip与舍入可能抹掉严格优势，路径先递归再取期望通常也不等于先取期望再递归。普通期望Q、occupancy恒等式不能不经检查地替代这个非线性NDU条件。

### 10.3 REA式工作台的合理结构

这里REA指ReverseEngineerAnything的工具组织方式[12]：先收集可验证内部事实，形成假设，限定修改，再运行验证与回退。GPT负责生成解释和编辑计划；模型真实身份、可编辑坐标、执行结果和准入条件由工具核查。

一个完整研究事务应包含：checkpoint及父代身份、tensor语义图、实际激活与action-law映射、编辑support与预算、数据角色、固定目标、全部候选、评价规则、forward/训练/搜索账本，以及可恢复的父子版本。只有“下游质量通过且外部状态仍与计划基线一致”才允许提交；失败按依赖顺序回退。两个不重叠tensor编辑也可能经激活产生语义依赖，不能直接叠加或随意减掉中间delta。

本次新增五个原生核可以进入该工具链，但完整生产目标绑定、live MCP导出、真实服务上的多客户端事务及生产采用仍没有被本轮实验验收。早先默认describe复用了缺失venv的已失败旧请求；随后新的有界manifest、language、examples和backend请求已完成，终态exit0。当前正式backend明确支持Core v1–v8、整数/bool标量ABI。新核需要v9固定宽度缓冲区接口，因此存在真实发布版本与ABI接入缺口；没有把v9标签改成v8或修改配置来绕过支持检查。

### 10.4 原生风险核的误差保证

原精确loss分布按固定M=2^32进行largest-remainder概率量化，损失取Q20最近偶数舍入。令逐点损失误差上界为δ、质量总变差为T、量化loss完整支持范围长度为R，则均值误差≤δ+RT，最坏β尾部CVaR误差≤δ+RT/β。证明使用同索引耦合的L∞稳定性，以及\(\inf_t[t+\beta^{-1}E(L-t)_+]\)在质量变化下的统一界。

HIA对有序loss与整数mass计算分数边界尾部，并给出向下/向上Q20界。host加上上述精确Fraction误差，第二批全部32个混合分布的原精确CVaR都落入区间，最大宽度2.85396214e−6；均值最大1.91843969e−6。275次native检查累计9.104毫秒，包含完整准备的wall为10.915秒；新增forward、BP和场景均为0。这是数值包含界，不是统计置信区间。

源码与资格入口：

- [表示预检](https://github.com/TrillionniumFoundation/hepta-runtime/tree/8c85d93bc17ea59197937ffb49807dc5be1a589a/experiments/weight/readout_preflight_20261221_a467)
- [F64事务与实际拒绝回滚](https://github.com/TrillionniumFoundation/hepta-runtime/tree/1e70b7767b1f5ec8343799029160a35767dea5b3/experiments/weight/hia_read49_transaction_20261221_a467)
- [政策充分条件门](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e900acf39e97c835ea9ec9e6f72ccfc21e9565a2/experiments/weight/hia_policy_step_gate_20261221_a467)
- [Q32递归值核及数学界](https://github.com/TrillionniumFoundation/hepta-runtime/tree/f9ebe74069a8df01e9abb61e2be97b8300b18c01/experiments/weight/hia_recursive_value_20261221_a467)
- [混合CVaR原生核与输入误差界](https://github.com/TrillionniumFoundation/hepta-runtime/tree/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/experiments/weight/hia_cvar_reducer_20261221_a467)

## 十一、计算成本、已发布实现与复现路径

### 11.1 实际费用必须包含搜索、失败和验证

下表列出决定主要结论的阶段。不同阶段可能并行，墙钟不能相加充作会话持续时长；共享父结果、缓存前向、正式新前向和不完整失败在各自原始账本中分开。BP与直接编辑使用不同的参数支持和目标，不能将这里的时间差解释为严格等预算的算法加速比。本轮没有可核实的GPT规划逐请求账单，未给出LLM规划的总token费用或美元费用；官方程序重放也没有包含作者最初发现程序的完整成本。

| 阶段 | CPU秒 | 墙钟秒 | 已计入的主要计算 |
|---|---:|---:|---|
| SCAN现成程序重放与6项消融 | 分阶段原始日志 | 487.380 | 47372个forward行；另有先前304.145秒超时，未完成计数保留未知 |
| SCAN同257支持选中child独立评价 | 42.206 | 42.838 | 15次forward、3568行；无新选择、拟合或训练 |
| Neuron两条完整MLP训练轨迹 | 29.765 | 31.182 | 10000 Adam步、2560000 BP行；4个固定checkpoint全部保留 |
| READ49旧bad-joint修改 | 1.429 | 1.462 | 450个开发约束、2250次缓存头调用；不含后续评价 |
| 旧READ49完整305世界评价 | 128.900 | 141.530 | 精确图评价；模型应用另计36.593 CPU/48.270 wall |
| 首批64完整族评价 | 59.021 | 64.338 | 生成、模型应用另计；不是只评胜者 |
| 8组组件消融 | 16.216 | 17.206 | 233032次前向；精确评价另计56.381 CPU/74.579 wall，先前磁盘中断仍保留 |
| 八个表示传输闭式拟合 | 8.089 | 17.342 | 307936个教师前向、615872个缓存头前向；0新增BP，教师已有BP计入因果成本 |
| 表示传输独立复核 | 4.760 | 5.686 | 307936个教师、76984个父代前向；0求解 |
| 第二批64生成 | 51.719 | 92.991 | 128个law图；0 Actor预测 |
| 第二批64全族应用 | 51.335 | 74.930 | 62198次原Actor、466485次完整MLP前向 |
| 第二批64精确评价 | 178.189 | 274.660 | 2048组canonical/legacy/PMF检查、1990336个状态恒等式 |
| 旧305八个新传输应用 | 81.208 | 151.187 | 1073688次新模型前向；0旧比较对象前向 |
| 旧305八个新传输评价 | 369.646 | 598.917 | 4880组图/PMF检查；0旧比较对象DP重算 |
| pocket4新226行、16工件 | 237.127 | 162.654 | 226次encoder、3616次PRICE及3616次ACT重放；0新增训练 |
| HIA混合CVaR数值资格 | 4.928 | 10.915 | 275次native调用、32个已存真实混合PMF；0新模型前向 |

SCAN原CPU执行事件的墙钟预算为1200秒，实际持续1187.798秒。前一563.768秒网格中断后，缩短训练进程完成8个候选和80步BP，但在最终base读出阶段触及限制，exit1，421.961 wall/317.994 CPU秒。另一个并行readout持久记录20次完成forward、4848行，以及21次尝试、5104行；最后在途调用未决，没有完整评分。这些过程与后续成功的42.838秒独立child读出分别保存，不能只计算最后一次成功费用。

覆盖优化失败也有实际费用：效用臂累计203.280 CPU/359.626 wall秒，成本臂193.602 CPU/271.647 wall秒；两臂均包含同一份17.175405 CPU/29.506499 wall秒的准备，不能直接相加为独占总成本。冷启动超时、地址空间不足、warm start无改进和最终复核未完成都没有被删除，最终行为是返回E6。SCAN完整训练网格的中断、缩小后网格的全部8个child、选中相同base的身份判定，以及不完整评价调用，也在训练对照工件中保留。未知的中断计数没有用估计值填成实测值。

### 11.2 GitHub提交与入口

本次增量已按工作单元推送到各仓库main，写入使用预期父提交的比较交换，发生并发推进时重新读取分支并接到新树；没有强制覆盖其他任务。下列固定提交链接使报告不依赖随后变化的main。

| 仓库与实现 | 固定提交 | 入口 |
|---|---|---|
| heptatrader：带来源身份的只读WATCH冻结与训练排除 | `52c2569b9c26e21b479c9370cf93d00db60e3db3` | [研究目录](https://github.com/TrillionniumFoundation/heptatrader/tree/52c2569b9c26e21b479c9370cf93d00db60e3db3/docs/research/wsp_checkpoint_20261221_a467) |
| heptatrader：真实226行、几何界及最终状态 | `2774fcb798a41622b0f460108866a548cda38aac` | [结果与执行源](https://github.com/TrillionniumFoundation/heptatrader/tree/2774fcb798a41622b0f460108866a548cda38aac/docs/research/wsp_checkpoint_20261221_a467) |
| hepta-private-ci：官方WSP复现 | `1d4a54a5edf4e8ffef2e67c0a7ef96e00343f098` | [复现目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1d4a54a5edf4e8ffef2e67c0a7ef96e00343f098/research/wsp_public_method_reproduction_20261221_a467) |
| hepta-private-ci：实际READ49修补 | `c1716e76f8b7e54a3691d9c2b9e7b42ea45c48ed` | [提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c1716e76f8b7e54a3691d9c2b9e7b42ea45c48ed) |
| hepta-private-ci：完整MLP BP | `9c92149f1f42f0960a953d4f2f729e887deb111f` | [提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c92149f1f42f0960a953d4f2f729e887deb111f) |
| hepta-private-ci：E6双law守卫与首批64 | `ee7699fcbf406438c51493b392fb760a90f788cb` | [研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ee7699fcbf406438c51493b392fb760a90f788cb/research/wsp_e6_guard_bp_confirm64_20261221_a467) |
| hepta-private-ci：8组组件消融及混合风险 | `dcb4aa66377ef6a663d441e0b5606df34f1a5730` | [提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dcb4aa66377ef6a663d441e0b5606df34f1a5730) |
| hepta-private-ci：八项闭式表示传输 | `6ab1b872dadb0da644ffa6c24bb622d35572beb0` | [提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6ab1b872dadb0da644ffa6c24bb622d35572beb0) |
| hepta-private-ci：覆盖优化完整失败历史 | `6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f` | [研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f/research/wsp_e6_firsthit_coverage_20261221_a467) |
| hepta-private-ci：第二批64、旧305与全44比较 | `9e86064ce7fa839fe51383535d8a32cc687e4c8e` | [提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9e86064ce7fa839fe51383535d8a32cc687e4c8e) |
| hepta-private-ci：SCAN实际BP对照 | `65fab9cbc89a2c2f62cfc8575caf0287ff106516` | [研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65fab9cbc89a2c2f62cfc8575caf0287ff106516/research/wsp_scan_backprop_comparison_20261221_a467) |

五个Runtime提交见第十节。原始权重、实际行情及逐行私有输入保存在私有证据包，Git提交保存执行源、协议、聚合和输入身份。模型来源和历史依赖不能通过只下载一个最新源码目录重建。

### 11.3 可复现工件的依赖

完整结果以原始来源包、首批64证据、第二批64增量、pocket4证据、SCAN训练对照和本报告原生核增量组合恢复。旧来源包和首批包已经持久保存，本次增量不会重复复制其中全部大文件。

| 必需工件 | 字节数 | SHA256 |
|---|---:|---|
| Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip | 152472944 | `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641` |
| Hepta_E6_Guard_BP_Prospective64_20261221_a467.private.zip | 100157319 | `f7fd96918a2ce8f48629b0d1957065ae6e93aba92fcc87680db9359c346d7884` |
| scan_bp_public_evidence_20261221_a467.tar.gz | 6426603 | `d50619817b9b1cac0188c2f8e6b2160c16a489e5774c351843e2154e0586b711` |
| Hepta_Neuron_Coverage_Transport_Second64_20261221_a467.private.zip | 99920230 | `36fc1cbd4dbf6f4c9dc6be4739ed66cf9be999ff25d2c005763b9fbb5f3e40ad` |
| Hepta_WSP_HIA_And_Weight_Edit_Evidence_20261221_a467.private.zip | 41152104 | `de7265bbef3c12ba2250ed7aa4581ebf20fd989823c266d640f3bbc114623820` |

各增量包的最终身份和保存回执在交付索引列出。原协议保留执行时的绝对路径。迁移到新目录时，要保留原协议并另记路径重绑定，不能改动旧文件后继续沿用旧摘要。重放同一确认批应使用封存图或唯一tape；不能再次调用新随机源生成器，把重抽结果当成同一批次。

### 11.4 剩余问题及由本次证据确定的处理顺序

| 剩余问题 | 当前证据 | 下一项实质工作与验收 |
|---|---|---|
| pocket4模型错误尚未修复 | 旧480、新226均无正确答案增加；末层范数球几乎排除了纠错可能；新226静态单位、类别及期限检查均通过 | 转向开发数据上的状态表示、scorer1及选项位置作用定位，对新的编辑支持建立可达性和保护条件；不使用future226拟合或规划修改 |
| 连续观测与训练来源仍不足 | WATCH取得研究样本，默认source仍未就绪，当前还有内存准入限制 | 使生产来源身份、时间连续性、成熟标签和原资源准入同时满足；不能把evaluation-only行情回填训练来宣称闭合 |
| Neuron端到端目标错配 | 八个传输在开发177也全部降低根效用 | 用同一NDU/law下的根占用或首次分歧目标，显式控制Continuation与提交排序；新的方法应在开发数据冻结后重新确认 |
| 开发状态守卫不保证新域 | READ49根零差，但新域存在负条件状态 | 扩大有依据的覆盖并保留失败；严格收益必须有候选根可达的正优势，而非只把开发约束做得可行 |
| 全局风险与计算价格未绑定 | 逐世界CVaR与混合CVaR可异号；只得到固定候选族的价格半空间 | 把实际成本、偏好、风险定义和量纲绑定到同一NDU再比较，不能事后选有利价格冒充任务能力提升 |
| 完整训练强基线尚不齐全 | 完成真实Neuron BP和SCAN短程BP；云账号未就绪、SCAN大网格中断 | 在真实可用资源上按预先冻结协议完成充分训练基线，保留已发生费用，不把短程失败外推为BP不可能 |
| Runtime正式导出有版本缺口 | 本地v9缓冲区核已实际运行，live正式接口为v1–v8标量 | 正式实现并发布可核验buffer ABI及所有权/并发事务接入，完成同一生产对象的导出与调用验收 |
| 稳定质量收益尚未取得 | 首批BP正均值未在第二批重现，直接编辑没有胜过E6 | 需要新的可检验机制改进和独立确认；该结果不能由更多文档、单元检查或更长运行时长替代 |

上述问题中，已有代码、几何排除、精确评价和失败回滚均是已完成工作；实际模型稳定提升及完整生产接入仍是开放结果。报告只承诺记录中真实执行的工作，不把并行任务墙钟合计、后台空转或计划标记成连续20小时研究已经完成。

## 十二、原始文献与作者代码

检索日期为2026-12-21。文献中的性能、训练时间和交互费用若未在前文另标“本次实测”，属于作者报告。以下使用论文正文、作者项目和代码；本次并未声称已复现全部大型LLM、VLA或人类活动识别任务。

1. [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)，作者原始实验文章，2026-11-02。
2. [WeightCode: Installing New Capabilities into Neural Networks via Weight-Space Programming](https://arxiv.org/abs/2611.25476)，2026-11-19初版，11-26修订。
3. [Gen-Verse / Weight-Intelligence官方代码](https://github.com/Gen-Verse/Weight-Intelligence/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)，本次固定源码提交。
4. [WeightLoop: Weight-Space Programming with Experimental Feedback](https://arxiv.org/abs/2611.07319)，2026-11-05初版，11-14修订。
5. [HypoLoop: Revising Weight-Editing Plans from Scientific Feedback](https://arxiv.org/abs/2611.23718)，2026-11-18。
6. [From Diagnosis to Repair: An Empirical Study of Weight-Space Programming](https://arxiv.org/abs/2612.14947)，2026-12-09。
7. [Beyond Training in Human Activity Recognition: Weight-Space Programming with LLMs](https://arxiv.org/abs/2612.29121)，2026-12-17。
8. [Learn, Then Edit: LLM-Agent Weight-Space Programming for Continual VLA Learning](https://arxiv.org/abs/2612.16706)，ALTER，2026-12-10；[作者项目](https://lzrbit.github.io/ALTER/)。
9. [ASPIRE: A Weight-Space Programming System via Generalized Schur-Complement Absorption](https://arxiv.org/abs/2612.29914)，2026-12-18。
10. [NeuralOS: Exact Removal of Weight Programs by Deterministic Replay](https://arxiv.org/abs/2612.11933)，2026-12-07。
11. [Can Weight-Space Programming Replace GRPO for LLM Post-Training?](https://arxiv.org/abs/2612.25872)，2026-12-16。
12. [ReverseEngineerAnything：REA使用说明](https://github.com/morluto/rea/blob/main/docs/rea-guide.md)，工具组织与可执行检查参考。
