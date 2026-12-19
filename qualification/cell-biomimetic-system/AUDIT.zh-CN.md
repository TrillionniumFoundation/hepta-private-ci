# Hepta Cell 系统：全仓清单、七类进度、机制审计与 HIA 开发路线

研究截点：2026-12-14。固定 main 基线：7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6。
本文是研究和工程证据的综合判断；完整源码清单、原始实验、数学边界及后续工作分别保留。

## 1. 对三个核心问题的回答

**可以继续建设以 Cell 为计算、状态和局部可塑性单位的系统；当前证据没有证明持续 RSI，也没有证明全面超越现有 agent。**
系统的组织形式可以改变状态复用、局部学习、资源分配和恢复方式；是否优越仍取决于相同信息和资源下的实际效用。
普通任务成绩提高、代码能够自修改、候选被采用，均不足以单独证明改进器越来越会产生后续改进。

**基础干细胞宜采用一个共同契约、两个可训练 family、七个宏观职责。**
这延续此前审计的方案，不是本次新提出的分类。
语义 family 共享冻结表示及私有 adapter/head；时序 family 承载动作条件状态演化。
七个职责是 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN，实际实例数和可塑槽位数另行配置。
七不是生物学最优数量，也不是七个独立完整大模型的要求。

**现有 framework 的主要承载方式仍适用，应补齐接口和状态闭环。**
保留既有 typed ports、owner、artifact、持久 TaskFlow、权限和 EVAL 所有权。
需要重构的是具体模型接线、不同更新时标、局部信用、联合版本采用和真实 successor 消费。
当前证据不支持先新建另一套全局调度器、状态所有者或每个 Cell 一个进程的体系。

本次已完成新数值分支的 25 项测试重跑、原闭环读出消融、两组真实 HIA native 资格以及冻结的候选信用实验。
完整证据已提交研究分支；这些完成项与生产部署、全系统学习、RSI 的未关闭项分别记账。

## 2. 覆盖范围与仓库整体进度

[清单与范围](SOURCE_SCOPE.zh-CN.md)及[机器可读清单](SOURCE_INVENTORY.json)固定于同一 main tree：
12,550 个受跟踪路径，40 个模块声明、40 份实现映射、40 份 source binding 和40份模块技术文档。
51 个 Cargo binding 覆盖37个模块；376条操作映射引用205个不同源码路径，均在该 tree 内。
全树做了枚举与全部模块登记/实现映射交叉检查，Cell、Neuron、共享 encoder、更新、路由、owner、记忆和研究闭环做了重点源码审查。

development 文档检查实际返回 PASS_HEPTA_DEVELOPMENT_DOCS_V8，涉及40模块、205 contracts、58 protocols、67 data domains、91 work packages和24 CNS organs。
这与 foundation protocol registry 的8条登记属于不同统计口径。
检查也保留54个 readiness documentation gaps、22个 CNS reference gaps和18个 HNMF reference gaps；
这些是静态文档指标，不能直接计算运行能力完成率。[验证范围](VALIDATION.json)

三份模块登记表的 production_implementation 是38 false、2 true；两个 true 为 objective.compiler 和 cognitive.store。
40份实现映射的顶层及 claimBoundary.productionImplementation 则全部 false。
这是一项真实的声明口径差异，未擅自替 owner 改写。
false 不证明没有实现，true 不证明产品已经部署；STATUS 中的 N0、SI0 等静态基线也不能抹去后来存在的实际代码和实验。

此前保存的远端清单包含5,807个分支引用。它是引用清单，不是所有分支均已逐行审查的证据。
本次深审固定 main 与下列相关研究版本，并明确隔离历史证据和新执行：

| 来源 | 固定提交 | 用途 |
| --- | --- | --- |
| 七类原 owner | 962e8614fc5e94861a31db8925b08f995adb5cf6 | 生命周期、provider、训练、采用与恢复 |
| 七类数值修正 | b98332e42a15986c576b7adbdaf6bd53a10c4d65 | 精确提取51个Python文件、25项测试和新消融 |
| 前次 Cell/RSI 审计 | f46cd6015255cde27bed9e180dd14b46dc6f1b09 | EVOLVE、既有云计算及负结果 |
| 既有 HIA Cell 研究 | 14b02a5e9d65289e72355922381f9acd878b9716 | 已有 vector plasticity、head与信用失败分析 |
| 本次 HIA 编译器 | 1f42d962952a9ab76ac9d09be453d074e587b7fb | 干净固定 Hepta checkout 的 hosted direct native backend |

研究分支与 main 的较大历史分叉不适合通过盲目整支合并解决。
应移植已经核对的语义与接口，保留来源身份，再完成当前 owner 的接线和验收。

## 3. Cell 系统的远景应该如何具体化

Cell 应同时拥有逻辑身份、明确输入输出、实例状态、有效参数束、可用资源和更新历史。
一次推理可以只激活少量相关 Cell，多个 Cell 可以读取同一份只读表示，快状态可以跨调用延续。
这能支持比反复构造整段上下文更细粒度的记忆、计算和学习管理，但收益必须测量。

应分别验证五种能力：

1. 持久状态是否在重启、重复消息和版本变更后保持正确含义。
2. 局部学习是否改善未见任务，并保持旧能力。
3. 专门化是否形成可辨识的互补，而不是同一函数的多个副本。
4. 路由、分裂、合并和重连是否带来足以抵偿成本的收益。
5. 新改进器是否在相同未见目标、信息和预算下比旧改进器更会改进。

前四项属于有状态、自适应或结构学习系统。第五项才直接针对 RSI 的反馈增益。
足够一般的软件实现可以相互模拟，因此“完全超越所有 agent 范式”不能由 Cell 命名或计算图形式证明。
研发应比较真实工作负载上的任务效用、成本、保持、恢复和后续改进效率。

## 4. 基础干细胞及分化数量

详见[具体选型](STEM_SELECTION.zh-CN.md)。

| 层次 | 当前建议 | 需要保持的区别 |
| --- | --- | --- |
| 共同契约 | typed ports、有界状态、参数束、谱系、资源、宿主能力与独立采用 | 共同生命周期不要求所有核具有相同归纳偏置 |
| 语义 family | 共享冻结 encoder，器官 adapter，私有 head | 表示、任务答案生成和记忆真值是不同能力 |
| 时序 family | GRU 作可微参考，对角递归作简单对照 | 观察推进、反事实预测、训练和采用分开 |
| 确定性组件 | exact 检索、规则、工具、事务与回执 | 这些是有效系统组件，不因没有神经参数而失去价值 |
| 可塑性 | 初始集中在少量 MEM/PRED 参数 | 运行状态改变、参数改变、拓扑改变分别验收 |

当前研究计划允许7–128个逻辑实例，默认两个可塑 Cell，塑性上限配置为0–3。
这是现有受限计划的参数，不是推荐每个任务都使用128个实例，也不是开放式自动分化已经完成。

共享语义底座的首批新增对照可纳入 EmbeddingGemma 2。
其2026-11-09技术报告v2及官方模型卡描述统一多模态表示、按模态加载和可截短 embedding；
模型卡给出270M文本/代码核心、全模态740M参数和768维共享表示。[M1]、[M2]
本次未运行其权重，作者 benchmark 不能代替 Hepta 的中文、代码、跨模态事件和工具任务验收。
它提供 embedding，答案、语音、图像或工具参数生成仍需对应 decoder 或服务。

类型身份、表型配置、任务角色、实例状态和谱系需要分开。
改变 hidden state 不等于学习，学习 head 不等于形成新的功能类型，增加 Cell 名称也不增加输入信息。
新增亚型应由负迁移、不同状态寿命、通信结构、资源或故障隔离的实证需要驱动。
稳态和调制可先由既有控制平面承载，不必先增加“胶质”第八种模型。

## 5. 七类 Cell 的实际研究与开发状态

下表主要描述 b98332e 的实际闭环实例；它不把单个小任务概括成全项目能力。
更完整的源码和调用方矩阵见[七类证据说明](../cell-role-identifiability/README.md)及其 notes_cells.md。

| 职责 | 已有实现与本次实际执行 | 学习证据 | 尚未成立的结论 |
| --- | --- | --- | --- |
| PERC | 二维 identity provider，固定2×2 head及两个bias | 此实例6个固定参数 | 原始文本、图像、音频感知及跨模态语义有效性 |
| MEM | 语义 family 的私有六参数head，读取已提交观察并产候选 | 8个cue、64步SGD；NLL约0.69315降至0.16407 | 长期事实记忆、检索压缩或跨来源优越性 |
| PRED | 输入2、动作1、输出2、hidden4的118参数GRU；observe推进，predict不推进状态 | 8个两步episode、64次更新；NLL约0.76331降至0.0002754 | 当前训练/评价action全为0，未验证有用的动作条件预测 |
| CTRL | 将MEM/PRED的logit margin按固定权重相加 | 此闭环无controller训练 | NDU价值、风险、信息价值和计算预算的已学习权衡 |
| VERIFY | 二元动作与操作绑定的有限规则检查 | 实际执行规则 | 通用语义critic、校准风险模型或独立采用authority |
| ACT | HostToolPort和SQLite action ledger，执行一次ACT并重放回执 | 有限invoke/readback与幂等证据，external_effects=0 | 外部环境行动、可迁移技能和任意杀进程恢复 |
| LEARN | 调用真实MEM/PRED producer的宿主工作流，候选交owner采用 | 两次LEARN，丢ACK后readback避免重复训练 | 多代改进器能力提升或真正RSI |

owner 具有实际的版本、预算、intent、pending/readback、采用和已消费观察检查。
本次闭环消费24条观察，执行2次LEARN和1次ACT，重放3张回执时没有新增工具调用。
这些事实具有工程价值；逐Cell顺序采用仍不证明联合候选的原子采用或终局效用。
另起评价进程也不自动证明评价凭据和数据独立。

必须区分三套分类：
研究七职责是上述 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN；
main 的 CellRoleV1 有11个细粒度语义角色；
HNMF 的七个 population 是 Sensory Trace、Episodic Binding、Semantic Concept、Procedural Skill、Predictive World、Utility/Salience、Meta-Memory。
HNMF 的七个 population 是记忆内部功能组织，并非同一份七类执行清单。

## 6. Framework 要改哪些地方

main 已有 prepare → infer → decide → commit，包含snapshot/cohort、deadline、mask、预算、generation/frontier和CAS；
共享encoder使用真实 Arc 特征存储及成员检查；
cell_update 已检查参数mask、来源frontier、预算和successor代际。[S1]、[S2]、[S3]
这些不能等同于默认产品的七类学习闭环。

在已检查的固定 main 中，CellInputEncoderV1 的具体实现位于测试/测试支持，
CellUpdatePortV1 的具体 Learner 也只发现测试实现；
CellCircuitRoutePolicyV1 有类型、维度和路由机制，却没有发现默认生产调用。
cell_split_owner 明确尚未在 Agentd startup 安装真实独立端口。
同时，agentd/runtime 已能按配置启动 plasticity/shared-terminal owners，不能据上述局部缺口说全项目没有实际学习代码。

| 工程边界 | 应补齐的工作 | 完成证据 |
| --- | --- | --- |
| 表示和模型绑定 | 把真实encoder/decoder、processor、artifact、费用接到现有typed ports | 原输入到下游决策可追踪，版本和维度/语义兼容 |
| 状态连续性 | 分开hidden、episode/cursor、资格迹、参数及优化器状态 | 重启和重放读回同一含义，迁移无隐式重置 |
| 信用与学习 | 将来源、候选、动作、结果和局部credit绑定 | 有效信用对照优于打乱/错误信用，预算与观察计数真实 |
| 联合版本采用 | 评估并切换相互依赖的参数束和图版本 | 联合EVAL、owner fencing、CAS与回滚一致 |
| 后继消费 | 将被接纳版本接入实际下一次服务 | 记录精确consumer版本和实际结果，冷启动恢复后仍成立 |
| 更新时标 | 快状态、中速私有参数、慢base/拓扑分别管理 | 对三种适应分别消融，保持与成本可归因 |

不能把几个独立“改进”直接拼成联合安全性。
说明性反例是 U(x,y)=x+y-3xy：从(0,0)分别改为(1,0)或(0,1)都提高效用，
同时改为(1,1)却把效用降为-1。这是数学反例，不是 Hepta 的实测数据。
因此MEM、PRED和CTRL等互相消费的版本，需要按联合候选评价和采用。

TaskFlow 外层保留 durable operation、outbox和恢复语义；
有界 recurrent subcircuit 可以在明确版本和执行界内加入，不能静默删除旧DAG profile的约束。
新增Cell不应创建第二个真值存储或自行获得宿主执行权。

## 7. NDU、局部信用与稳定性

Cell 在现有开发契约中是器官内优化单位；System、Domain、Agent、Episode才是NDU主体。
局部更新应服从系统目标及实际结果，不能通过重定义评价标准制造内部效用上升。[S0]

标量全局回报并非天然无法学习。若参数只进入相应条件策略因子、采样模型成立、baseline不依赖该次抽样动作，可有：

$$
\nabla_{\theta_i}J
=\mathbb E[(R-b_i)\sum_t\nabla_{\theta_i}\log\pi_i(a_{i,t}\mid h_t)].
$$

共享参数和跨Cell依赖应按真实计算图处理。
当前HIA的衰减相关性痕迹不自动等于这个score derivative；
例如Bernoulli logistic策略的score是(a-p)x，一般pre×post并不包含预测项。
因此本次资格迹算术通过，仍不能宣称信用无偏或已经替代BP。

推荐区分NDU目标、credit estimator、更新算子和采用gate；
比较广播标量、标量乘正确局部资格迹、个体信用乘资格迹、稀疏扩散，并保留打乱信用和BPTT参照。
2026树突教学研究支持按神经元因果角色分析教学信息；2026扩散研究的收益集中在所测稀疏反馈条件。[N1]、[N2]
这提供实验假说，没有给出通用无梯度训练保证。

对于一个连续子回路，若所有允许模式具有共同非负Lipschitz上界L，且谱半径rho(L)<1，
取w=(I-L)^(-1)1，可得共同加权最大范数收缩。量化扰动通常只保证有界误差邻域。
每个模式各自稳定不足以保证任意切换稳定：两个矩阵分别只有上、下非对角元素2时，各自谱半径为0，交替乘积却可有谱半径4。
严格收缩也会遗忘初态，不能作为全部持久记忆的统一要求；离散事实、长期参数和快状态应分别设计。
这些条件既不证明任务效用提高，也不证明无界RSI。

## 8. 本次新增实验与开发成果

### 8.1 数值修正后的完整重跑及角色辨识

精确提取b98332e的51个Python文件后，实际完成25/25数值、模型和依赖测试。
此前审计留下的“最新数值修正尚未完整重跑”缺口因此闭合。
随后对固定候选、原六个cue做回顾性读出消融：

| 干预 | 正确率 | 相对完整读出的决策变化 | 平均NLL |
| --- | ---: | ---: | ---: |
| 完整MEM+PRED | 6/6 | 0 | 0.00007566 |
| MEM输出清零 | 6/6 | 0 | 0.00027537 |
| PRED输出清零 | 6/6 | 0 | 0.16406898 |
| 两者均清零 | 3/6 | 3 | 0.69314718 |

两支都学同一cue符号，单支在这六点上已足够决定动作。
原fixture适合验生命周期，却不足以证明专门化互补。
这是一个固定配置、单种子、已使用cue的诊断，不是新holdout，也不证明MEM/PRED在其他任务中没有价值。

### 8.2 HIA状态到塑性链

既有14b02a5已实现vector plasticity；本次新增资格迹生成/衰减和homeostasis阈值，并让实际HIA输出进入已有更新。
真实Linux x86-64执行得到7,236个有效scalar、40个scalar拒绝、2,054个有效vector、10个vector拒绝，共18,680次native调用。
覆盖16×128连续步、精确Fraction参考、重复确定性和有限数值边界。
[源码、说明及原始证据](../cell_biomimetic_kernel/README.md)

### 8.3 HIA多坐标资格迹

进一步按固定sparse.rs实现：

$$
r_i=\mathrm{RNE}(\lambda e_i/Q)+\mathrm{RNE}(drive_i\,activation_i/Q),\quad Q=2^{24},
$$
$$
e'_i=
\begin{cases}
\operatorname{trunc}_0(r_i\,4Q/\sum_j|r_j|), & \sum_j|r_j|>4Q,\\
r_i, & \text{其他情况}.
\end{cases}
$$

这里没有逐坐标先裁剪；是径向L1缩放，不是欧氏L1球投影。
实际通过1,435个有效帧和29个拒绝帧，触发1,102次全局缩放，共2,928次native调用；
覆盖所有1–256宽度、16×64步由实际输出接续的历史，最大整数误差为零。
1–4维是隔离算术资格域，生产SparseConfig仍为5–256。
[向量语义、源码和完整证据](../cell_biomimetic_kernel/VECTOR_STATE.md)

两组都采用固定干净Hepta的Python-hosted direct native backend生成ELF，再由GNU ld链接；
FFI调用的是实际机器码。它们不是selfhost、live RX byte identity、完整Rust sparse tick、持久owner或学习收益的证明。
21,608次调用也不是21,608个独立科学实验。

### 8.4 冻结候选信用实验

先将协议和源码推送95e88e40，再执行本地确认。
全部36条件完成，共18,432条chosen-action训练观察、294,912条六策略共享的确认行。
唯一正式比较是shared-contextual减symmetrized-positional，36条件家族alpha=.05的Hoeffding半径为4.007820个百分点。

| 环境 | 对称化位置评分器 | 共享情境评分器 | 同假设单体评分器 | 正下界条件 |
| --- | ---: | ---: | ---: | ---: |
| aligned | 66.8915% | 66.8915% | 66.8915% | 0/12 |
| context_reversal | 51.7924% | 63.5722% | 63.5722% | 12/12 |
| hidden | 50.1170% | 50.0956% | 50.0956% | 0/12 |

反转环境描述性平均差为+11.779785个百分点，每条件下界为+6.563469至+12.276359个百分点。
严格同假设monolithic与shared在全部294,912行作出同一物理选择，最大系数差约6.99e-15。
这是context×risk表达能力修复的证据，不能计为Cell拆分优势或RSI。

对称化位置评分器的差值精确为k(l-r)，加性的context项抵消；
因此排列对称修复不能补出上下文反转能力。
hidden中独立公平latent flip使每个候选在可见信息下的失败概率都为0.5；
更复杂的组织或优化器不能恢复未观测的信息。

本地运行wall约6.029秒、CPU约5.973秒；完整成本和参数预算未在所有arm间匹配。
全部147个原始文件按36条件归档，保留模型、训练日志、确认数组和逐条件结果。
[完整结果、推导与证据](../cell-credit-assignment/RESULTS.md)

## 9. 历史负结果应继续约束研发选择

以下来自前次固定审计，不是本轮新跑出的独立科学结果。[R1]、[R2]

| 方向 | 已有证据 | 应保留的解释 |
| --- | --- | --- |
| EVOLVE-1 | 3条lineage、12个run、72次attempt，0个qualified | editor对固定目标的改进没有获得所需资格 |
| 适应/保持 | 新editor平均gain差-85/1536，retention-loss差-103/1536 | 学得少也忘得少；事后改lambda不能把旧确认改成RSI阳性 |
| MEM v6 | 语言128/192；false accept13/96；15个gate case全部未通过 | 结构或召回改善不等于可靠事实记忆 |
| PRED-1 | 平均gain约0.01913，低于既定0.02实用门槛 | 显著性不能替代事先约定的实用阈值 |
| CTRL | fixed hybrid仍是重要强基线；96对joint/mean结果相同 | fixture可能没有区分相关性或控制机制 |
| VERIFY | 108轨迹、652 forward、3 seeds、7 arms均4/12 accept、0 wrong | 小样本零错和相同输出不构成校准优势 |
| 旧Kaggle比较 | 24确认case选同一模型/MSE；任务节省718,744 MAC，搜索与验证82,173,168 MAC | 测得净额为-81,454,424 MAC，不能忽略前期成本 |
| 旧信用修正 | raw MSE改善而错误选择增加 | 拟合目标和决策效用必须分别验收 |

对于效用gain-lambda×retention_loss，历史差值为(-85+103lambda)/1536。
lambda=2的加权值可以转正，但它是事后敏感度分析，单位不是准确率，也不是原协议的RSI资格。

## 10. 七类下一步研究与HIA实施计划

完整的生物实证、计算模型、预印本日期和可否定实验见[神经科学报告](NEUROSCIENCE.zh-CN.md)。
2026-11的Fezf2研究启发身份与活动接线分层；2026-07的程序性回放支持检验MEM/ACT两种回放；
2026-12-02的多巴胺研究支持将快速行动倾向与慢学习分开。[N3]、[N4]、[N5]
Titans及Nested Learning可提供不同更新时标的人工模型对照，不能代替Hepta的自身验证。[M3]、[M4]

| 职责 | 先做的具体工程与HIA算子 | 研究对照与验收 |
| --- | --- | --- |
| PERC | 接真实encoder，来源/时间/missing mask，投影、归一化与短时反馈 | 无反馈/正确/打乱反馈；中文、代码、缺模态及未见组合的终局收益 |
| MEM | exact事件真值与语义残差分开，检索、失效、压缩及巩固选择 | exact/RAG、embedding、概念+残差；事实、删除、冲突、曝光和字节成本 |
| PRED | transition/readout、episode/cursor与动作条件状态；资格迹已有有限HIA算术 | 不同动作的未来区分，稀疏/稠密/打乱信用，BPTT、NLL和控制regret |
| CTRL | 分别计算任务价值、风险、信息价值和费用；快阈值与慢策略分开 | fixed hybrid、learned router，同预算比较，排除只增加行动频率 |
| VERIFY | 类型、范围、来源和前后条件，另配分域校准/弃权 | 相同coverage的误报/漏报、Brier/log loss、补查费用及外部终局损失 |
| ACT | typed技能状态、动作参数、结果反馈与宿主幂等边界 | 固定脚本、planner、技能回放；环境变化、中断、重复消息和实际效果 |
| LEARN | 正确credit来源、参数mask、更新约束、联合候选及真实后继使用 | 冻结/MEM-only/PRED-only/联合；固定图/关键期/低频重连与多代editor |

先闭合真实输入和owner接线，再用两个塑性点做可归因比较，随后验证七职责互补和结构选择。
这些是依赖顺序，不是把没有执行的阶段列成已完成。特定神经科学机制若不能胜过简单基线，应保留为候选或移除。

## 11. RSI下一阶段的明确验收

继续沿用前次editor×target交叉设计，并加强真实异质任务和信息匹配。
新旧editor应修改同一个冻结target，获得相同日志、工具、历史信息和预算；另做memory/controller交换对照。
使用独立来源家族和outer lineage作为统计单位，冻结主终点、保持底线、实际风险、完整成本与停止规则。
候选被接纳后必须实际进入后继服务，并完成冷启动和恢复。
随后在新的未见target上继续检验后代editor，不能将同一个小分类器换seed解释为广泛递归能力。

2026-12-03的Waiting for Gödel直接比较对相同target的编辑能力，发现任务成绩提高并不保证editor产生更好的编辑。[A1]
这与仓库已有EVOLVE-1的评价逻辑一致；不是本次首次提出的新概念。
有限阳性最多支持规定任务分布、版本和资源条件下的反馈效益，不能证明无限递归或所有任务上全面优越。

## 12. 已关闭与仍未关闭的事项

| 事项 | 本次状态 |
| --- | --- |
| 全树与全部40模块登记/实现映射核对 | 完成，固定来源和标志差异保留 |
| 最新七类数值分支完整25项重跑 | 完成 |
| 原闭环MEM/PRED作用是否可辨识 | 诊断完成；原fixture不足，能力证明仍未成立 |
| scalar状态到旧plasticity链 | 有限native资格完成 |
| 多坐标eligibility全局L1语义 | 有限native资格完成 |
| 候选排列性质与情境表达确认 | 本地冻结研究完成；不是生产适配或七类优势 |
| 真实encoder/learner/route/consumer接线 | 尚未全闭合 |
| 全状态持久化、联合采用和真实环境ACT | 尚未全闭合 |
| 因果有效信用与完整成本下收益 | 尚未证明 |
| 独立真实来源、多代editor改进 | 尚未证明 |
| 原Kaggle提交的接受、版本与执行结果 | 未确认，保留原请求对账状态 |

云计算按用户偏好先经HeptaRuntime检查并规划Kaggle私有、关闭网络的CPU任务。
临时目录配额失败发生在provider plan之前；写入任务独立home目录后规划成功。
原submit随后返回429 RESOURCE_EXHAUSTED，ledger保留UNKNOWN/MAY_HAVE_BEEN_SENT；
原请求GetKernel返回403 PERMISSION_DENIED，缺少kernels.get权限，未取得可校验kernel/version/session。
因此没有把它报为云端完成，也没有用本地结果替代原provider身份。
[原请求证据](../cell-credit-assignment/cloud/RECONCILIATION.json)保留继续核对所需身份和阻塞；未重提或轮换账号。

总体研发判断是：保留现有框架的所有权与持久化骨架，以真实接线、互补机制、完整成本和独立改进器效应推动Cell系统。
本次证据将若干数值与实验方法缺口闭合；全系统RSI与生产能力仍需上述明确的工程和科学验收。

## 固定源码与一手研究入口

[S0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6/docs/DEVELOPMENT.md
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6/codex-rs/hepta-neuron/src/cell.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6/codex-rs/hepta-neuron/src/shared_encoder.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6/codex-rs/hepta-neuron/src/cell_update.rs
[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f46cd6015255cde27bed9e180dd14b46dc6f1b09/qualification/cell-rsi-evaluation/AUDIT_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14b02a5e9d65289e72355922381f9acd878b9716/research/cell_rsi_20261213/SOURCE_SPECIFIC_CREDIT_FAILURE.md
[N1]: https://www.nature.com/articles/s41586-026-10190-7
[N2]: https://pmc.ncbi.nlm.nih.gov/articles/PMC13598169/
[N3]: https://www.nature.com/articles/s41593-026-02515-6
[N4]: https://www.nature.com/articles/s41593-026-02362-5
[N5]: https://www.nature.com/articles/s41586-026-11286-w
[M1]: https://arxiv.org/abs/2610.37364v2
[M2]: https://huggingface.co/google/embeddinggemma-2/blob/main/README.md
[M3]: https://arxiv.org/abs/2501.00663
[M4]: https://arxiv.org/abs/2512.24695
[A1]: https://arxiv.org/abs/2612.06167
