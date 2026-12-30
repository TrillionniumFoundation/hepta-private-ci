# Hepta 七族 Cell：研究依据、实际交付与下一项验收

日期：2026-12-29（America/New_York）。本稿 v5 综合已经读取的固定源码、原始执行记录及当前 [PR #8841](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8841)。本次更新纳入新冻结云 trace 的严格区间核验、canonical decoder、全盒 head 输出差界及真实统计驱动的单坐标候选；本稿复核原执行，并继续纳入 main 036e737c 的真实内容梯度资格、精确证据拼写边界和 HCSNPenPhaseV1 的基底归约及八步阈值反例。报告更新没有重跑原科学实验，也不另设计划 owner。

**结论：以 Cell 为基本单位继续发展是可行的工程方向；现有 framework 的类型、状态、所有权与恢复基础应保留，重点补齐真实任务、学习和后继采用的连接。当前证据尚未建立一般 RSI，更不能证明全面超越现存 agent。** 仿生机制应落实为可执行状态、局部更新和有对照的实验；名称、运行时长、内核通过数及自修改次数不代替改进器有效性。

## 1. 证据截止与三个问题的直接回答

本稿按固定来源区分源码、条件性数学结论、主线既有实验和本轮新增执行。初始路径清点与 c39 固定源码矩阵不被写成每个历史文件都已逐行认证；历史测试计数不相加。[C1]

主线研究增量已跟进 db05、ef8、bfc、57d、0994，并整合到 32d2a1fe6bc3df3c00d387a9cafff9a6657791dd。截至 0994 的 32 个提交已通过完整 Git tree 核对，变化在 NDU research 子树；compare 返回的 300 文件上限不是完整差异数。之后的 6 提交、26 路径新增 CPU 异常证据保留及 17 项故障夹具，并修改一份 run_cpu.py；主审核验 26 项实际 blob 和 12 个三方 tree 对象，独审完整读取这批变更。它们没有重新执行科学入口。[C27] 57d 的稀有转移与 27 基线、0994 的 Calls4、隐式导数和计算成本分别使用已实读的原源码与回执。[C2,C3,C12,C13]

本 PR 的生产接口已独立审到 objective handoff、94511c77c6eb6cffea8bc877f3e442018161345a 的指定模型代际消费，以及 e3a5030 基线的单 Cell 参数候选物化。随后核对了 canonical decoder 的 510 项测试、全盒数值分析的 517 项测试，以及基于 511b648473c7c4adf1e1a2b227de03ae0963ac9c 的统计驱动坐标提案 524 项测试；这些是各自版本的重叠套件，不能相加。[C20–C22,C25] 新 B1/T8/d4/L2 云捕获与唯一一次冻结 checker 为一个具体未训练网络 trace 提供了实际数值合同。[C23,C24] 原生 phase、投影、切换、持久 session、affine 商见证的原执行身份保持。paired v2 与 paired rare 是独立新执行；原 METHOD 按原 SHA 恢复，未恢复的旧结果没有补造。[C4–C9,C11,C14–C18] 无候选生命周期增量也已核对全部源码与真实 195 项通过/2 原 worker skip 的回执，范围是 coordinator 协议与 synthetic receipts，未记作生产 owner 已执行。[C26]

新增主线固定到 036e737ce7c5ba3c811ff5eaef6444c1569acd3a：21 个提交、三个完整子树、175 个新增文件的实际字节与 Git 身份均已核对。原真实图像/语音内容资格已有 28 次完整 forward，参数更新仍为零；两份配置误差与包络稿保持条件性理论身份。[C28] 新 HCSNPenPhaseV1 数学分析明确区分泄漏基底、完整相位输出与浮点执行：八步掠过阈值反例只针对理想驱动接口，不改写其他 profile 的定理。[C29]

### 1.1 Cell 系统能否支持 RSI？

现有 Cell 已有持久身份、类型化 kernel/checkpoint、历史见证、代际参数候选与父代冻结，不只是七个对话角色。它们能支持长期状态、局部可塑性及可回放的组织演化。真正仍待证明的是：系统对自身改进器的改变，能否在同一父代、相同信息和完整预算下，持续产生更好的独立未来结果。[C1,C9]

应分别衡量任务模型变好、改进器发生可继承变化、继承改进器比冻结改进器更有效。这三个命题不能互换。ICLR 2026 的 DGM 已提供工具与工作流自修改、候选档案和经验评价的实际对照，因此 Hepta 必须与这样的基线比较，不能将“已有自修改”定义为独占的范式突破。[N6]

### 1.2 “干细胞”应如何选择？

干细胞应首先是**统一可执行契约，而非所有细胞必须服从同一 ODE**。建议把共同对象固定为

\[
\mathcal C=(id,family,role,generation,\theta,h,\mathcal P,\mathcal U,
clock,budget,lineage,evidence),
\]

其中 h 是完整运行状态，θ 是参数，P 是类型化端口，U 是更新/复位/迁移规则；时钟、预算、谱系和证据身份同样是契约的一部分。分化改变数值 profile、端口和学习规则，但不能悄悄丢弃状态或改变动作、费用与权限语义。

现有 Sparse、Temporal V1/V2、mixed dispatch 与 role wrappers 已提供这个方向的基础。mixed 和 role wrapper 是组合机制，不应再计为新的数值算法。HCSN 的连续演化、first-passage 和 reset 可作为一类 profile；精确 MEM 的 HOLD/WRITE/RESET 可以保持离散语义；不应为了统一公式让持久记忆无故衰减，或把一个有界标量 ELF 当作完整神经细胞。[C1,C4]

本轮已有整数 x/v/b phase 的持久恢复、分叉，以及新 session_v2 的受管生命周期与新进程迁移。affine 商见证进入 input_conditioned_frozen_erlang_v1 的局部 b/ready 递推，有真实 Colab 数值对照。[C4,C14,C15] 随后的独立新 trace 已把 64 个状态转移、128 次 native 调用、两层 hidden 和 readout 连到严格区间检查；这缩小了某个具体完整前向轨迹的数值缺口，但不是旧云结果的追溯认证或所有输入资格。[C23,C24] 这些可作为有明确边界的 stem profile 候选，仍需与 Sparse、Temporal 和受限读出在同一任务、同一预算下比较；不等于各族学习图已装入普通生产 Cell owner。

### 1.3 为什么保留七族，需要多少亚型？

PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 是当前合理的工程职责边界：观察、保留、预测、选择、独立核验、执行和改变系统。它们有不同输入、失效模式与验收指标，便于发现错误归属和构造消融实验。

**“七”不是生物学常数，也没有证据证明其最优。** 发育图谱显示细胞类型随阶段继续细分；它支持稳定大类与动态亚型并存的动机，不能推出软件必须正好七类，也不能规定所有细胞共享一种动力学。[N1] 当前应稳定七族 ABI，允许族内多个实例、可变亚型和有版本的连接图；分化是否值得增加，用同预算的合并/拆分实验决定。应比较固定七族、合并职责、共享参数但独立状态、动态亚型四种设置，并计入通信、迁移、回放与评价成本。

## 2. 四种容易混淆的“七”

| 层次 | 精确含义 | 不能推论 |
| --- | --- | --- |
| 七个功能 family | PERC / MEM / PRED / CTRL / VERIFY / ACT / LEARN | 不等于七种已完成训练的通用智能能力 |
| 11 个 Rust roles、17 个允许绑定 | 10 个专属 role，加跨七族的同一个 Communication role | 不等于 17 种不同学习算法 |
| canonical 七 owner stages | 既有产品编排的七个阶段及其 authoritative owners | 不等于七族神经网络已经接通 |
| split 的七阶段事务 | ArtifactCas、StateMigration、ShadowChild、IndependentSelection、FinalUseReady、SupervisorFence、CnsRouteCutover | 不等于真实生产迁移/路由 owner 全部就绪 |

family-role 映射已有实际类型与 identity 检查：

| Family | 专属 role | 加入 Communication 后绑定数 |
| --- | --- | ---: |
| PERC | Representation | 2 |
| MEM | MemoryRead | 2 |
| PRED | Predictor | 2 |
| CTRL | Value、Decision、Planner、Router | 5 |
| VERIFY | Evaluator | 2 |
| ACT | ActionProposal | 2 |
| LEARN | Plasticity | 2 |

Communication 绑定仍须指定 family；它不是通配符，也不是第八族。[C1]

固定源码中的 canonical 阶段及 owner 则是：

| CanonicalStageV1 | Owner |
| --- | --- |
| ObjectiveValidated | objective.compiler |
| UtilityEvaluated | utility.ndu |
| NeuralSignalCollected | neuron.runtime |
| PromptPortfolioBuilt | prompt.optimizer |
| IntuitionDecided | intuition.policy |
| ContextCompiled | context.compiler |
| EvaluationAdmitted | learning.eval |

本稿已重新读取这些实际枚举与 Agentd 消费源码。当前普通 neural stage 仍取 SparseConfig/SparseTick 并调用 sparse_tick；七 owner 编排存在，不能证明七 family、真实 learner 和完整下游 outcome 已在普通请求中共同运行。[C10]

## 3. 逐族：实现、实际新增、缺口与下一项验收

下表中的“新增”包含明确标注的当前 PR 执行及并发主线实际结果；共享数值原语不被冒称为某族已获得独立语义能力。

| Family | 现有真实实现 | 新增且已有执行证据 | 仍缺的生产或科学证据 | 下一项可验收工作 |
| --- | --- | --- | --- | --- |
| **PERC** | Representation 绑定、有界多模态投影和共享 encoder 契约；研究模型能消费自然输入，演示 population 仍有 IdentityEncoder/affine head 配置。[C1] | 原 NDU A 实际完成文本、图像、语音；最新其他基线已有视频执行。affine 云资格比较同权重未训练双层网络；新冻结 trace 的 32 组 state/hidden、16 组 head 全端点数值检查及 8 token 的严格 argmax margin 全通过，范围仍是该 trace。[C3,C12,C15,C23,C24] | 自然 encoder 在普通 Agentd 的安装、真实在线信息条件、表示变化后的联合后继与合法动作资格；不能用 embedding 距离代替决策信息保留。 | 固定一个实际 encoder 制品和 observation schema，使普通请求消费其输出；记录缺失/失败/时间与版本；冻结后以新数据检查下游质量、漂移和同预算基线。 |
| **MEM** | Sparse/Temporal V1/V2 状态、typed 历史、完整精度 checkpoint 和独立 memory artifact/model adapter；精确记忆、连续状态和历史证据有不同语义。专用 first/latest 与信用路径须按其研究来源单列。[C1] | 新 session_v2 最终 10 项测试、16 个本地 worker 的 384 次调用验证恢复与最终字节；Calls4 新配置真实覆盖 TAIL 提交后的冷恢复。原 phase 验证保留独立历史身份。[C4,C13,C14] | 真实检索/回放对未来任务的贡献，错误事实撤回、污染控制、信用归属、长期保持；“保存准确”不等于“内容正确”。 | 真实 outcome 进入有来源的情景记录；区分事实/信念/程序记忆；对比无回放、统一回放、情景/程序分开回放，并同时测前后向迁移、遗忘与回放费用。 |
| **PRED** | Predictor 绑定、Temporal 状态和 head 学习契约；研究支路有受限 forecast/readout。Sparse drive residual 不能直接当未来外部标签，memory adapter 的零 temporal prediction 也不是已学世界模型。[C1] | 矩校准、encoder 抽象、CTMC/稀有转移已有条件理论；隐式 NDU V3 实际比较 172 个梯度分量。新 paired v2/rare 的整数枚举缩小数值验证缺口。[C2,C7,C12,C13,C16] | 真实行动条件联合后继的学习与校准、失败/成本相关性、模型内容改变后规划收益；有限合成律不等于自然环境联合律。 | 把 ACT 的实际后继与成本绑定到预测行；使用冻结后的配对新样本，同时验证最优/实际策略继续值族；报告多步误差和任务收益，不能只报一步拟合损失。 |
| **CTRL** | Value/Decision/Planner/Router 的身份绑定和决策合同；上游有有限 NDU 规划器及约束。角色名称本身不产生完整规划算法。[C1,C2] | 真实规划/执行/恢复及新 Calls4 TAIL；27 策略保留 NDU 计声明 setup 后输 3 赢 23 的结果，计算成本给出条件性 416,211 工作单位门。双 native 8 图、3,360 transitions 及不收缩反例另有执行。现有整数 readout 已有精确全盒端点/参数差接口，但它不赋予 NDU 继续值语义。[C6,C12,C13,C22] | 内容质量是否进入收益/成本/后继；真实状态充分性、在线可部署性与全策略 gap；共同幅度界不推出两闭环增量收缩。 | 保持原目标、合法性与计价，实际减少收费规划工作或接入计算—执行控制；同时让真实内容参数改变质量或联合后继，比较强基线与完整策略误差。 |
| **VERIFY** | typed 身份、当前 witness、预算、OOD/校准与外部评价边界；已有冻结四格消费者及全局尝试预算。[C1,C9] | 原 57 文件原字节保留；薄入口拒绝身份坏类型、未知成本与 final batch 复用，真实写失败无截断最终文件；严格有限概率核验、原生生命周期和错误注入各有回执；新 decoder 检验畸形长度分配前拒绝，新 trace 使用全端点区间而非浮点差，坐标评估另钉完整原行并保留真实损失上升反例。[C5,C7,C9,C14–C18,C21,C24,C25] | 真正独立采样、数据未泄漏、完整 costs、跨分支全局尝试账本；schema 合法不等于结果真实。 | 为一次真实候选提供独立新鲜评价批和可追溯费用；注入 identity 替换、holdout 复用、未知成本及失败轨迹，确认拒绝后再评价真实质量。 |
| **ACT** | ActionProposal 与 DENY_ALL advisory receipt；实际效果属于宿主授权及 driver，不由认知输出自行取得。[C1,C10] | 真实完成、setup 失败和冷恢复；Calls4 保留已准入 native 失败及 null 工作量/效用。数值消费者实际调用 ELF，未借 Python fallback 替代 native 成功。[C3,C5,C6,C13,C15] | 普通请求的实际 driver/outcome 闭环、跨进程外部效果语义和原端到端时限；提议不是已发生效果。 | 将一个普通请求从决策交给真实 driver，保存成功/失败/超时与成本；实际掉电/重试后验证效果与账本对应，再把 outcome 回流 MEM/PRED/LEARN。 |
| **LEARN** | 三因子统计、精确 Gram/RHS、受限读出与泛型 propose_cell_update<K>；mask、相邻代际、预算和 parent freeze/fence 已有检查。真实 SharedReplay→Ledger→发布/加载/预测链已存在。[C1,C18] | 已从实际 HeadStatistics 的 Gram/RHS 求出受全盒与输出差预算约束的单坐标整数提案，经过原 materializer→canonical bytes→decoder，再用各自合法代际 batch 调用真实 evaluate。524 项测试含相同 moments 下真实损失 2→0 与 22→24 两种结果；完整原行独立绑定；无候选的协议路径另经 195 项通过/2 原 worker skip，仍需独立评价。另有真实图像/语音 HCSN 内容图的 28 次 forward 与一阶梯度资格，仍为 0 次参数更新。[C13,C20–C22,C25,C26,C28] | 真实目标/教师与未来任务收益；完整 runtime bundle/profile/policy、learner/独立采用/普通后继消费接线；统计提案的合成数据经验损失不等于泛化或 improver 进步。 | 用有来源的实际任务行驱动同一提案路径，以冻结后的独立新数据和完整成本评价，再交原 owner 进行兼容制品发布/后继消费；保留无候选和被拒候选，再做同父代四格实验。 |

## 4. 四模态与 NDU：必须更新的结论

### 4.1 原 H=36 的真实执行及边界

“尚无四模态真实联合执行”已经过时。bfc 保存 actual adapters、共同 durable owner、native NDU plan、真实 normal、提交后 crash、fresh-process resume 与 native setup failure。[C3] 原 NDU A 最终 p=(32,2,2,0)：执行文本、图像、语音，视频调用及输入读取为 0；其 TAIL=false、coverage_complete=false 继续保留。另一 functional_joint 合同不能拼成同一次 NDU 质量最优运行。

normal 有 2,532,864 MAC、20 次 neural 调用；resume 后缀有 304,128 MAC、16 次调用，未重读原 raw、未新增 native setup、未更新参数。失败路径保留非零退出和未知工作/成功效用 null。目标仍为 generation_graph_only、no_output_quality_training，四个独立历史请求不等于共同跨模态语义任务。

### 4.2 27 策略已经完成声明 setup 的价值审计

57d 的 ROG 执行新增 26 个事前声明基线，复用封存 NDU A，共 27 策略；没有重跑 A，也不是本稿重跑。最佳简单策略为 priority_speech_image_text_video。NDU 在 generation 指标较好，但计入声明 setup 后**输 3、赢 23**；相对最佳完整效用差约 −0.0001862420025 CU，严格负区间已保存。[C12]

这补齐了先前 full_setup_value_audit_performed=false 对应的一项研究缺口，不能继续写成“没有成本比较”。计价仍按原合同的 native completed work 与 setup 映射；Python、载入、研究发现等外部成本没有因此全部归零。A 与最佳基线仍 video=0，**其他基线实际执行了视频**，例如进度可达 (24,2,2,8)。所有策略仍无内容质量训练。

0994 的计算—执行推导给出具体目标：在同问题、同目标、同计价和原 gap 前提下，保留已选生成路径的额外收费工作须不超过 **416,211**；原值 **2,313,211**，至少减少 **1,897,000** 才达到该充分门。这是精确有理数端点派生，未实际实现这些节省，不是硬件加速比或新盈利结果。元控制器的计算、加载、验证、通信和失败成本仍需计入。[C13]

### 4.3 Calls4 已覆盖指定 TAIL 提交后恢复

新 Calls4 将神经调用上限从 28 改为事前冻结的 4，并绑定新目标、支持及控制器身份。原生表自然选择语音与图片初始化/读出后进入 TAIL。正常路径真实提交 32 个 WAIT；崩溃路径在 owner.complete_batch 提交并读回同字节 BLOB 后退出，已提交 1 个 WAIT，新进程完成剩余 31 个。[C13]

新配置 coverage_complete=true、tail_recovery_observed=true；恢复时原 raw 文件缺失，新增 raw 读取、神经根调用和 native 启动均为 0，五个成员在同事务内增加 epoch。每条完整路径 45 次 owner 操作，恢复后新增 35 次。另有 20 个拒绝案和一个已准入 native 失败，未知工作/效用保留 null；WAIT 仍付 holding/dispatch 费用。

关闭的是**新 Calls4 的指定提交后故障点**。原 H36 的 false 不改写；Calls4 最终 (0,2,2,0)，文字、视频未初始化，无共同语义/质量改善或训练更新。提交前执行状态不明的 pending 崩溃、任意掉电与外部效果 exactly-once 未由此全部证明。

### 4.4 隐式 NDU 已接通真实内容图，参数更新仍待验收

implicit_ndu_autograd_v3 是固定支持、CPU float64 的一阶参考；不对 80 次二分比较分支逐条求导，也不支持 profile 参数、二阶导或离散 argmax 切换。原原语资格包含 172 个梯度分量、8 个值比较、7 次 gradcheck 和 10 个拒绝案；64 原子案的 gradcheck=null 保留，另有独立梯度比较。该原语阶段自身没有神经模型执行。[C13]

main 036e737c 增量已进一步保存真实图像和语音 HCSN 的内容梯度资格。每个模态使用四个预先指定的训练样本、原 checkpoint 的 FP64 副本，初态仍为 boundary=ready=0.5。原唯一执行共 28 次完整 forward：隐式反传与显式 alpha 加权内容链式反传一致，输入投影、主体、decoder 三组梯度均有限非零；六条预定方向各用两个步长，12 项差分通过，原权重与输入最终恢复。[C28]

图像、语音的方向差分最大绝对误差分别为 8.369519514288618e-11 与 2.348010260411226e-10。这是固定点的一阶数值资格，不是完整 Jacobian 的严格误差证明。原 994 项公开记录审阅与 3331 项已存 Tensor 算术审阅没有额外运行模型或反传，不能与 28 次 forward 相加计作独立科学实验。[C28]

该执行的训练更新、native 调用均为 0。两模态分别声明了效用单位，不能比较 NDU 数值大小来宣称共同语义质量。先前图像时间劣势、语音重建负结果及视频 MLP 对照继续保留。因此“真实内容参数与 NDU 完全未连接”已过时，“已用全局 NDU 训练并提升完整 HCSN”仍未成立。下一步应完成有来源的真实参数更新、输入到初态与持久 context 路径、固定目标及完整费用下的独立后继评价。[C28]

新增配置理论已给采样/求解/根残差到策略损失的连接，以及固定可行集的包络梯度、参数依赖硬约束乘子项和近似配置梯度误差。这些论证要求真实共同联合场景、可实现动作及各自的导数/误差前提；现有独立模态训练批次尚未满足完整联合配置条件。[C28]

### 4.5 encoder 与 CTMC 的理论进展

ef8 已补精确/近似值保持、完整联合后继误差传播、精确合法性和在线信息条件；有限 CTMC 与 rare-transition 也已有条件性推导。它们不应继续列为“没有理论”。未闭合的是自然 encoder、参数更新和实际策略是否满足前提，实际联合律是否正确，以及离散化、策略取得、费用与学习效用能否一起成立。[C2,C12,C16]

## 5. 神经科学与 AI 论文怎样改变研发选择

以下来源是原始论文/正式会议记录。工程含义属于 Hepta 的设计推论，不是论文已经替 Hepta 完成的资格。

| 来源 | 实际发现及核查范围 | 对七族的具体含义 | 不能推出 |
| --- | --- | --- | --- |
| Gao 等，Nature，2025-11-05：[N1] | 小鼠视觉皮层发育图谱显示大类较早建立、较细类型持续分化；重新核对官方摘要与指定正文。 | 稳定 family、动态亚型；谱系和迁移状态显式版本化。 | 七类最优、任意软件分裂会改善任务。 |
| Yaeger 等，Nature，2026-12-23：[N2] | 新皮层树突平台电位与快速、输入特异的可塑性/学习相关，并有干预实验；官方原文索引显示不同层及输入通路存在差异。 | PERC 保留稳定基础特征与快速上下文通道；LEARN 单独核查事件、reset 与更新时序。 | 所有细胞共享一个学习方程，或局部更新等于任意全局目标梯度。 |
| Meng、Wang，Nature Communications，2026-03-12：[N3] | 特定错配网络中，正负预测误差群体与全局第三因子调节局部抑制学习；读取官方摘要/结果段落。 | PRED 分开正负残差；LEARN 把局部资格迹、全局调制及符号绑定到实际 outcome。 | 一般非凸网络的精确 BP 替代或普遍收敛。 |
| Prakash 等，ICML 2026：[N4] | 线性化 ReLU 分析与持续学习实验联系谱塌缩和可塑性丢失；正式记录/摘要已重开。 | 监控有效特征秩、曲率方向和新任务学习能力，设置保秩/L2 对照。 | Q24/HCSN 事件系统已自动满足同一理论。 |
| Rosseau、Müller、Nowe，ICML 2026：[N5] | 动态等距、休眠单元恢复及 AdamO；正式记录/摘要已重开。 | 把 Jacobian 奇异值/休眠比例加入 LEARN 与稳态的诊断，比较正则化机制。 | 稳态幅度有界就足以保持学习能力。 |
| Zhang 等，ICLR 2026 DGM：[N6] | 工具/工作流代码自修改、候选档案和编码基准上的经验改善；本次取得官方 PDF 的索引段落与正式会议身份。 | RSI 基线须含自修改档案式 agent，除参数学习外也比较改进规则、工具和实验选择。 | 无限自改进已被证明，或 coding 分数自动迁移到全部自然任务。 |
| Thompson 等，Nature Neuroscience，2026-07-23：[N7] | 程序性回放与海马独立性、回放内容和随后行为的关系；读取官方返回段落。 | MEM 区分情景与程序回放；测内容、次序与成本，不能只增加回放次数。 | 任意 replay 队列都提高质量，或相关性替代所有因果检验。 |
| Hafner 等，Nature，2025-04-02：[N8] | Dreamer 的环境模型、actor/critic 与回放经验形成学习闭环；官方摘要/算法介绍已重核。 | PERC/PRED/MEM/CTRL/ACT 必须通过真实后继和收益关联，模型学习与行为改善同时验收。 | 有 world-model 名称就胜过现有模型式 agent。 |

Nature 多个直接 HTML 打开仍失败，本稿使用检索器实际返回的官方摘要/正文范围，不宣称已经通读全部方法、补充材料和原始数据。ICML 两页为直接可读正式记录。DGM 直接 PDF 本次遇浏览器验证，但官方搜索返回正式 PDF 段落；不把不可访问页面写成新的完整全文审阅。

具体方法保持两种时间尺度分离：快速活动/资格迹与较慢参数可塑性；代内学习与更慢的亚型、拓扑、改进器变化。前者限制局部信用延迟，后者使父代冻结、独立评价和代际比较有明确对象。候选三因子形式为

\[
e_{ij,t+1}=\rho_e e_{ij,t}+a_{i,t}\psi_{j,t},\qquad
\theta_{t+1}=\Pi_\Theta[\theta_t+\eta_t(g_t m_t e_t-\lambda\theta_t)].
\]

a 是突触前活动，ψ 是规定符号的局部突触后/预测误差信号，e 是资格迹，m 是绑定真实 outcome 的调制量，g 是外部合同给定的数值更新门，η 是步长，λ 是衰减系数，Π 将候选保持在参数域 Θ。g 不授予发布/执行权限，m 不能由候选自评分替代。仅在 0≤ρ_e<1、局部驱动有界等前提下，资格迹才有几何界。

这仍是待比较的方法。资格迹有界、参数域不变、原生整数正确分别解决对应问题；局部信号与新隐式 NDU 导数的方向/偏差、长期可塑性和真实收益要分别验收。稳态同时检查活动范围、有效秩、休眠比例与新任务学习能力。

## 6. 配对风险、共同幅度与 RSI 的数学边界

恢复的原 METHOD 推导了同一真实后继上的完整继续值 f0、f1 风险增量界。需要共同支持、完整值的全支持漂移 δ、候选先冻结、同批配对样本及新鲜的条件 IID 采样。四个矩不能换成来源不一致的四批数据；latent 支持可变，但真实动作、联合后继对应和精确合法性不能悄悄改变。

为区分时间步 h，本节将原稿风险参数 Δ 记作 κ。取 \(M>0,\kappa>0,\beta\ge0,\beta M\le1\)，完整值域为 [-M,0]，定义
\[
\psi_\kappa(v)=\beta\kappa(\sqrt{1+v/\kappa}-1),\quad
\Phi_p(f)=\mathbb E_pf-\psi_\kappa(\operatorname{Var}_pf).
\]
J 为同时检验的完整函数对数，n 为每行样本数，α∈(0,1) 为失败预算；
\(a=\min\{1,\sqrt{\log(8J/\alpha)/(2n)}\}\)。统计取得的 δ 或律漂移上界须另分配失败预算。其半径为

\[
\xi=\min\{2\delta,\delta Ka\},\quad
K=2+3\beta M+\frac{5\beta M^3}{16\kappa},
\]

并需将旧基准误差、候选预测残差、真实律漂移及完整策略 gap 一起带入控制误差。小参数/embedding 步长不是 δ 的替代条件。[C7]

**新 independent_finite_verification_v2 已严格完成固定实例的数值尾事件核验。** 四状态、两动作、每动作 n=128，共 366,145 计数组合、732,290 分类；用整数多项式质量和向外 sqrt 区间，未决质量 0。预定 r=1/50 严格小于理论 ξ；原 ξ 联合尾概率上界不超过 0.000000960220658594202093544605，完整精确分数、来源/输入/结果哈希和 ROG 任务身份均保存。该任务耗时约 1.02136 秒，无随机抽样、训练、native 或四格 admission。

历史计数例的更紧 r 策略界仍在 0.026026891069825179337692945186 与 0.026026891069825179337692945192 之间，高于旧真实遗憾 0.025。有限已知律下真实遗憾降到 0，并不使这条不确定性界本身取得严格改进判决。原 METHOD 按原 SHA 恢复；旧结果等缺件仍缺，本目录的新九文件不是旧九件的恢复。

**新 paired rare v1** 执行前冻结 h=κ=1/64、M=1、β=1/10、δ=1/20、n=128、J=2、α=1/100，实际律为 (378,1,2,3)/384 与 (378,3,2,1)/384。严格 r=1/200 下，一次整数多项式枚举得到 366,145 向量、732,290 分类、全部无未决，联合尾上界不超过 **0.000130876699292389221711210635**；CPU 约 3.073870 秒、wall 约 3.080005 秒。[C16]

执行前已证明 r<rare 半径<Hoeffding 半径。独审实读冻结源码、结果和 receipt，只核对身份与已报告整数质量，没有重跑枚举。两行真实增量约 −0.0490；**覆盖通过不产生收益或采纳结论**。

若共同实际律 \(p_h=I+hQ\) 有概率至少 \(1-\bar qh\) 的完整“不跳转”原子，四矩在该原子上固定，则
\[
a_h=\min\{1,\sqrt{2\bar qh\,\ell/n}+\ell/(3n)\},\quad
\ell=\log(8J/\alpha).
\]
执行后的解析补充用 \(q=\operatorname{Cov}(f_1-f_0,f_1+f_0)\) 得到 \(|q|\le4M\delta\bar qh\)，并在原四事件上收紧系数：
\[
K_{\rm sharp}=2+3\beta M+
\frac{5\beta M^3}{16\kappa}\min\{1,4\bar qh+6a_h\}.
\]
没有新增事件或重跑实验。固定例严格满足 \(1/200<253/38400<\xi_{\rm sharp}<3367/307200<1/10\)，原 r 事件的同一尾界可用于更紧半径。[C16]

κ=h 时，在常数统一有界、完整值冻结、新鲜样本、全时间层预算及独立证明的传播权重和 ≤C_T/h 等条件下，\(\ell_h/(n_hh)\to0\) 使统计贡献趋零。概率收敛还需 α_h→0，沿网格几乎处处结论可用可求和预算；固定 α 不被写成无条件收敛。这只处理统计项，时间离散一致性、真实策略取得、费用和内容学习仍须独立成立。

另一条独立边界来自 projected switching：合法模式虽可依赖历史，但两个非负增益矩阵都有共同 3/4 行和，加上噪声/舍入界，仍得到同轨迹幅度包络。它没有控制两个闭环选择不同模式产生的差异项。实际 native 反例输入距离 1，输出一个坐标相差 2,097,151，明确否定 3/4×1+1 的增量界。[C6] 幅度稳定、模型误差可界和改进器有效性是三件不同的事。

四格研究继续复用冻结消费者：父代优先 00/01/10/11，同父代两改进器、完整同预算、独立 improver episodes；未知成本拒绝、final batch 不复用、全局 k(k+1) 尝试预算不逐代清零。对子代测很多题不等于重新执行很多次改进器。对角差与正交互都不能替代两个父代上的简单改进器效应。[C9] 有界效用下固定正幅度改善的谱系只能有有限次数晋级，不能从该条件保证推出无限 RSI。

## 7. 当前新增接口与 HIA 的最终状态栏

### 7.1 生产 objective handoff

**状态：局部材料交接接口已实现并实际通过指定 crate 验证，已推入固定提交 db72253410bd6a678259e3ae6725561383e39f15。** 新 AgentdCanonicalObjectiveMaterialV1 是字段私有的 borrowed 材料，唯一生产构造边界位于 ObjectiveStart 认证、durable publish/readback 与 current trust 之后；provider 接收第三参数，返回的 envelope/profile/context 必须与宿主原件全等，检查发生在 invocation.validate 和 runner 之前。真实观察型测试停在 NOT_READY，三种替换分别拒绝，半配置与 Production gate 保持。[C11]

本轮实际 `just test -p codex-hepta-agentd --lib` 在独立 ROG 工作区上 **279/279 通过、0 跳过**，其中三项为新增入口测试；总执行 72.499865 秒，nextest 测试阶段 17.021 秒。首次构建因稀疏检出漏掉固定基线 docs/modules/MODULES.json 而退出 101、未运行测试；该失败回执原样保留。随后补齐同一基线输入，测试通过。后续规定的 fix/fmt 退出 0，恢复两处无关自动修改后再 fmt 通过。最终九文件中八件与测试时字节相同，第九件仅一处 assert 断行；执行方保留测试时源码及前后摘要，没有将格式化后未重跑描述成重跑。[C11]

本稿独立只读审阅五个目标文件和对应差分，并读取最终执行摘要；没有重新编译。这项关闭的是“认证后的原 objective 材料无法合法传给工厂”的断点。它没有实现普通生产 provider、完整 intuition host、剩余六 owner 的实际输入，或 CellUpdatePort 的学习/采用闭环。七族与七 owner 的完成状态仍须分别验收。

### 7.2 Affine HIA：实际原语、云资格和受管生命周期

原 packed 核的 25→23 ops、Core/行为/编码资格与 native refinement 因 int.shr.checked 超出 Safe Core 而 unsupported 的记录保留；原 ELF 未被改写成已执行。后续独立商见证方案采用 6-ABI，baseline 19 ops、candidate 17 ops，native 重算分子并验证所提商确为唯一 Q24 floor。四项独立 HIA claims 返回 proved。[C15]

官方 384-case evaluation 已完成，baseline/candidate 各有 256 return、128 trap；优化指标是完整 artifact_bytes，**13728 对 13728，outcome=unchanged**。机器文本 759→698 不能替代原指标宣称收益。有限 measurements 自身不宣称普遍 refinement，四项证明以各自原件为依据。原 measurements 1,548,496B 与 ledger 1,518,544B 均按官方 SHA 恢复，分为 ≤393216B 原字节片；没有重新 evaluate 或重格式化原 JSON。

| 独立执行 | 真实结果 | 范围 |
| --- | --- | --- |
| Colab v1 fixture | 512 全部按预期：384 return、128 native abort，含 30 个域内错误商 | 错商/越界拒绝属于成功资格，不算正常数值返回 |
| Colab v1 轨迹 | 4×128 步，与 Fraction 仿射参考的轨迹界通过 | 同系数序列；f32 舍入尚无全局形式界 |
| Colab v1 下游 | 同权重未训练双层 HCSNStem；hidden 最大差约 1.19209e−6，logits 约 1.29640e−6，argmax 变化 0 | 未训练，也未取得任务质量改善 |
| 初版系数网格 | 713/836 接纳、123 拒绝 | 原拒绝记录保留 |
| Colab domain v2 | 836/836 接纳，恢复全部 123；123×32=3936 完整轨迹检查通过，9544 次 native 调用 | 同一原生核/证明，无系数强行 clamp/rescale；约 1.262871 秒资格入口 |
| v2 最大实测误差 | native 对 f32 约 1.90735e−6，对精确参考约 2.58889e−6 | 有限网格和轨迹，非完整网络误差定理 |

两次 Colab 的 collect/release 记录独立保存。系数生成、Q24 编码、商提议与状态编排仍由 host 执行；这只覆盖 input_conditioned_frozen_erlang_v1 的局部 b/ready 递推，未成为完整原生学习图或生产 owner。

随后发现原资格 driver 的 close 没有卸载 CDLL、关闭后仍可调用。原两次云运行源码保持原 SHA，另加 managed_session。最终 v2 生命周期回归 **12/12、0 跳过、16 次已完成真实 native 调用**，包括映射卸载、构造失败、并发/重入关闭、错误返回和只消费一次的 generator 系数；实际约 0.111347 秒。此前 11/14 的版本及回执保留，未混入 Colab 计数。该部分按实际原回执报告，本稿没有重跑 FFI。[C15]

成本 ledger 共 6,847 条，其中仅 8 条绑定当前 context，6,839 条 unscoped；不是 6,847 次本任务科学执行。外部模型/发现成本与 adoption 成本仍未知，full_search_cost_complete=false、net_optimization_benefit_proved=false。表中数值通过不构成净改善 admission。原件收集现已完成：最终交付索引包含 130 项树成员，127 份内容文件另经长度、SHA-256 和 Git blob 身份核验；这属于原件保全，不增加科学实验次数。[C15]

### 7.3 新持久 session_v2

最终 source SHA 为 f6fe761a17d3a41ad8b13090ee70ff754509768a853c29d68ab6343694b62460。真实测试先发现返回值验证失败没有 fail-close，保留失败后修复；最终 **10/10 测试、4 次真实 native 调用**，另有 **16 个本地进程、384 次调用＝256 managed＋128 legacy**。[C14]

四个情景由原 Colab 最终 checkpoint 迁移至新 driver/new branch/generation+1；16+16 重启、本地 32 步和 legacy 32 步的 8 个整数状态字均一致，最终新 checkpoint 字节一致。原 Colab 是起点来源，不能写成本轮 v2 云执行。原 state.py 不变；初版 9/384 与最终 10/384 分别保存。216 个运行成员原 ZIP 不冒充曾丢失的旧 13 文件恢复。该接口仍未自动安装到生产 CellStateOwner。

### 7.4 指定模型代际的真实消费

94511c77c6eb6cffea8bc877f3e442018161345a 新增 PredictBound(expected full pin)。比较绑定实际 resident 的 artifact_id、七个 payload pin 字段和 source_use_digest；既有加载已校验实际 payload 字节、manifest、owner 与 current trust。先移出 resident slot，身份不符、权限失败或取消均不恢复；保留句柄不能复活旧 slot。[C18]

真实 ROG crate 验证 **280/280、0 跳过**；随后同一个新增 case 定向重跑 **1/1** 以保留输出，不能再算一项新增覆盖。19 条原观察包含 gen1 一次、gen2 九次和九字段各自拒绝；错误 pin 后用正确 pin 重试仍返回 model is not resident。两代确经训练、签名 registry、发布、重新加载及数值消费，但同一 synthetic fixture 的输出均为 Q32(1)，权限仍 DENY_ALL，未产生数值改善。

最终独审核对两份测试源码 ZIP、七份 final 字节、仅日志/格式差异，并从原 stderr 重提取全部 19 条。测试后 fix/fmt 的格式差异没有被冒称重新跑测试。该接口不认证 selector、不授予 adoption、不替代 CellUpdatePort；legacy Predict 继续存在，普通调用方也未自动全面迁移。

### 7.5 精确 CI 格式识别修复

旧 fmt-check 把两份冻结 BUILD.json 证据误当 Starlark。新共享识别函数仅修正 .json 后缀，保留其他 BUILD/WORKSPACE/.bzl/.sky 规则，未扩大目录 ignore 或改写证据。真实固定 buildifier 验证正确路径通过、坏格式/语法仍失败，34 项 scope 测试通过。[C17] Codespell、Architecture 和其他 gate 不因此绕过；最终 CI 状态仍须绑定实际 head。

### 7.6 新的条件性跨层输出误差界

最初推导对应固定 model.py 的 input_conditioned_frozen_erlang_v1，比较**同权重、同配置**的理想实数网络与满足局部数值合同的 Q24 混合实现。它把上一层误差导致的下一层 drive、duration、gate 变化明确计入，并完成独立源码与解析复核。该推导及其最初精确包络例本身没有执行模型；随后新增的云 trace 和数值合同另在 §7.8 记载，不能用后者改写原执行状态。[C19,C23,C24]

局部理想流为

\[
\dot b=-3b/4+(9c+27p)/64+(3h/16)r,\qquad
\dot r=1/2-(1/2+h)r.
\]

单位方块不变，同一输入下的无穷范数收缩率至少为 \(1/2\)；输入强迫的统一常数可取 \(513/512\)。但完整 block 含 RMS、gate、out 和 residual，不能据此推断整个网络收缩。逐 token 的合同具有

\[
E_t\le qE_{t-1}+LX_t+z_t,\qquad
Y_t\le CX_t+HE_t+w_t
\]

的形式：\(X_t\) 是本层 hidden 输入差，\(E_t\) 是全部 b/ready 状态最大差，\(Y_t\) 是输出差；\(L,C,H\) 由该层实际矩阵范数、RMS epsilon、duration 和 residual scale 给出，\(z_t,w_t\) 保留系数与其它算术缺陷。下一层使用自己的这些量，并令其输入差由上一层输出差控制。状态差可 cap 1；合法 mix 的范围还给出独立输出上界，可与 Lipschitz 界取较小值。

这个结果关闭了“把同一系数序列误差界直接沿不同层套用”的理论缺口，仍是**有条件的完整输出误差界**。实际浮点 exp/expm1、rounded gap 的 near 分支、norm、Linear、gate、cast 与初始状态都必须满足明确且有限的误差合同。近零多项式本身有截断余项，不能设成精确 ODE 解。当前没有为旧 Colab 权重恢复完整逐操作包围，也没有取得任务质量、参数更新后网络或长期统一收缩的结论；保守范数界还可能很松。同权重条件也不能自动覆盖下节的参数编辑。

冻结脚本随后实际完成了源码常数的有理数与存储 binary64 检查、36 个边界顶点检查，以及假设范数条件下的精确有理误差包络计算。原 RESULT/回执已读取；36 点到连续边界的结论仍依赖文中的多重仿射极值论证。该运行没有 model forward、native、训练或云调用，actual_rounded_gap_defect_qualified 与 floating_arithmetic_defects_qualified 均为 false。包络例子的范数 caps 是假设，保守结果也不足以建立小 logits 误差或 argmax 保持；不能改写成旧训练模型的实际合同。[C19]

### 7.7 单 Cell 参数候选已经可精确物化

新 materialize_cell_head_candidate_v1 将调用方明确声明的 typed 坐标与 ParameterDeltaV2 物化成不可变 next-generation CellHead。它只编辑实际 base head 的权重或 bias，不从 layer_id/parameter_id 字符串猜布局。全局 parameter_id 与真实坐标分别去重；lower/upper 约束增量，Q32 raw 必须被 256 整除才能精确转为 Q24，随后检查加法与原 head 参数范围，没有静默舍入或 clamp。[C20]

候选请求身份绑定完整 base canonical preimage、expected base digest、下一代、排序后的 typed 地址以及 delta 六个字段。head 的 cell、encoder、shape、threshold 保持，head 摘要重新绑定候选代际与参数；base 借用对象和原 bytes 不变。新增 canonical_bytes 提取保持旧 head 摘要的原编码。调用方映射与非零 evidence 本身均不授予权限。

作者在隔离 ROG 实际执行两 crate 的 just test：**503/503、0 跳过，11 个测试 binary**；其中新增 8 项候选测试和 1 项 canonical preimage 测试。总计约 39.230144 秒，测试阶段 9.313 秒。503 项不是全部新增，也不与前述 279、280 项相加作为唯一覆盖数。本稿读取原 RESULT、stderr 和包含精确已测试五文件的 ZIP，核对最终四文件（含全部生产代码）字节相同；第五份测试源码经 rustfmt 改变布局。完整格式差分可由原 ZIP 与 final 重建一致，fix/fmt 均退出 0，未冒称格式化后另跑一次测试。

**本次实际覆盖了一个重要的代际边界：g+1 head 拒绝旧 generation 的 feature batch。** 真实回归随后创建匹配新代际的 SharedEncoderOwner/batch，才由既有 evaluate 消费候选。synthetic fixture 的 action 由 1/2 变为 5/8，value 由 1/4 变为 0；这些是已运行断言支持的数值变化，stdout 没有逐步轨迹，也没有质量标签或改进结论。

这项最初完成的是单 head 参数候选物化，未创建生产 learner、norm-profile/mutation-policy 资格、独立 selector、durable publication/adoption 或通用 CellUpdatePort。后续 canonical decoder、全盒数值分析及统计提案已分别实现并执行，见 §7.9–7.10；现有 population CLI 的另一种 JSON/IdentityEncoder 格式仍不能混为同一 codec。单 head 升为 g+1 后，不能直接消费旧 generation 的 feature batch：相等约束属于 SharedFeatureBatch→CellHead 及当前 route policy 的具体消费边界。population specs 本身可逐 cell 声明 generation，journal 保存固定定义表；这不意味着整个 framework 只有一个全局世代。[C21,C22] 生产采用仍须满足相应 bundle 或版本向量的兼容合同，不能只改批次标签绕过。

### 7.8 一个新冻结双层 trace 的实际数值合同

这是一次独立的新捕获：模型种子 2026122901、输入种子 2026122902，B=1、T=8、d=4、L=2；完整 22 个 tensor、200 个未训练参数与配置保留原始位模式。输入/collector/schema/checker 在 c256658982b2d25a8e41ab06865272cc15ccc945 先冻结，再实际执行一次 Colab 捕获，保存 64 个状态转移与 128 次 native 调用，collect 后 release。native 调用覆盖局部商见证；系数生成、其它层运算和状态编排仍由 host 执行。源参数前后相同，没有训练。[C23]

root 随后只运行一次冻结 checker。它按原始 binary32/binary64 位模式读取实际权重、中间值和 native 轨迹，用有理数/向外区间包围 exp、phi、sqrt、近零分支与局部算术缺陷；逐层使用实际输入和上一层输出误差，逐时点保留初态、状态递推、RMS、gate、residual 和 head 合同。原 float32 reference 的坐标差单独报告，不代替理想实数误差。

原 checker 退出 0，32 组 state/hidden 与 16 组 head 全端点不等式合格，未决为 0，8 个 token 的严格 head margin 条件均通过。末 token 第二层 hidden 的局部上界约 0.0029884012、旧全局范数式约 8.3945951；logit 局部上界约 0.0018049305、全局式约 5.0700904。独立理想 logit 包围误差上界约 \(2.4534646\times10^{-7}\)，最小理想 margin 约 0.031906789。较紧的局部合同在这条实际轨迹上已能给出有用判断；不能把这些数值当作所有权重/输入的统一界。[C24]

局部 RMS Jacobian 界使用已经传播的输入半径，对连接实际与理想输入的整段求界，没有使用观察误差回填。第二层末 token 的完整对比如下。

| 输出误差量 | 全局 RMS 传播界 | 局部 RMS 传播界 | 独立实数区间误差上界 |
| --- | ---: | ---: | ---: |
| hidden 二范数 | 8.394595134604 | 0.002988401156 | 4.978375020e-7 |
| 分类最大坐标 | 5.070090448857 | 0.001804930523 | 2.453464618e-7 |
| 回归最大坐标 | 4.057278066904 | 0.001444361426 | 4.886713785e-8 |

采集内部 7.5238 秒包含于其子进程的 11.6261 秒；本地 checker 2.9883 秒包含于外层 3.1612 秒。嵌套时间没有相加为全成本，外部费用未知仍不计作零。[C23,C24]

本稿作者没有重跑 checker 或模型：只读核对 213 个 OUTPUT_MANIFEST 成员、原 trace、128 对调用/返回与 64 对状态记录、全部 16 个层时点、16 个 head 记录及其已保存有理关系和严格 margin。外层 Colab 回执是明确标注脱敏的派生件，列出四份原件身份与移除路径；外部真实执行依赖原 runtime/collect 来源，trace 的 SHA 本身不认证外部行为。[C23,C24]

这关闭的是**一个新冻结未训练 trace 的具体数值合同**。旧两次 Colab 结果保持原身份，并未被追溯形式认证；全输入域、训练后权重、长期漂移、任务质量和一般 RSI 仍不由此成立。

### 7.9 Canonical 解码与所有合法 feature 上的 head 差界

原 materializer 之后，新的 canonical decoder 按既有 bytes 格式解码。它在 ID/Vec 分配前检查声明长度、shape 乘加和完整 extent，要求调用方的外部 digest pin，再复用原 constructor 检验字段与 canonical identity；不是新的 owner 或发布入口。正确最大合法长度为 **590,209 B**。初轮唯一失败是测试常量误写为 590,207，原 509/510 及自动重试被保留；只修该测试值后实际 510/510、0 skipped。207 个结构畸形分配探针均为 0 请求，正常解码正对照为 18 请求/1,870 B；它们是具体回归结果，不是所有恶意字节组合的形式穷举。[C21]

随后对实际一次 trunc0 head 给出并实现只读精确分析。设 \(S=2^{24}\)，合法共同 feature raw \(|x_i|\le8S\)，一行分子为 \(N=Sb+\sum_iw_ix_i\)。全盒代数端点与两代差为

\[
L=b-8\sum_i|w_i|,\quad U=b+8\sum_i|w_i|,
\qquad B_{\rm raw}=|\Delta b|+8\sum_i|\Delta w_i|.
\]

共同尺度向零截断满足
\[
|T_S(N_1)-T_S(N_0)|\le
\left\lceil|N_1-N_0|/S\right\rceil .
\]
盒顶点使分子都是 S 的倍数，因此上述端点与差界精确取到，不需要额外的两次舍入松量。action/value 行需 \(L\ge-8S,U\le8S\)；uncertainty 还需 \(L\ge0\)。整个 head 两边均全域有效时，才可把代数界解释为所有合法输入上的成功返回输出界；constructor 允许某些参数，但 evaluate 仍可能在合法 feature 上越界拒绝。

517 项实际测试包含四顶点逐行端点与差 \([11,0,1,0]\) 取到、9 个向零样本、三个 role 各自的一 raw 编辑越界，以及 threshold 改变导致 abstain 改变。之前物化 fixture 的候选在选定点可成功、但全盒为 false，这一结果被明确保留。[C22]

相同 feature 假设必须由各自合法的代际 batch 满足；同 encoder digest 不自动证明换代前后数值输入相同。若要把参数差当作 paired-risk 的 \(\delta\)，还必须证明该 readout 正好对应**完整继续值**，并界定其它残差、共同动作/后继和全支持 feature；单个 action logit 或任意 value 标签不够。[C22]

### 7.10 由真实统计量决定的坐标候选，及量化后损失复验

新接口从真实 HeadStatisticsV1 的 exact Gram/RHS 产生一个声明 action 的 weight/bias 提案。它要求父代全盒有效，绑定完整原始有序 sample ID/features/targets，并重新构造统计进行比较；仅比较 moments 不足以固定原数据。bias-one 特征与当前源码一致，\(u_r=(x_r,S)\)。

对 raw step h，未截断平方损失的整数分子差为
\[
\Delta Q(h)=Ah^2-2Bh,\qquad
A=G_{kk},\quad B=S\,v_k-(G\theta)_k .
\]
RHS 前的 S 必须存在。可行区间同时满足全盒输出、原参数、输出差预算及 Q32 增量上下界；weight 的全盒 raw 差为 \(8|h|\)，bias 为 \(|h|\)。先用精确 signed floor/ceil 和区间 clamp，再比较连续最优点两侧整数；不计算可能溢出的 \(B^2\)。零列、零步和强制区间内无理想下降分别返回，没有创建伪候选。

只有非零理想严格下降才走原 materializer→canonical bytes→decoder→全盒复核。实际损失入口仍要求原行完整身份，以及调用方实际生成的两代合法 SharedFeatureBatch；它逐行调用原 evaluate，以整数累加真实一次 trunc0 输出的损失，允许报告不改善。[C25]

本轮实际两 crate **524/524、0 skipped，新增 7 项回归**。245 个数值设置逐一与 5 个可行步的直接分子平方枚举一致；weight/bias 各在 65,536 行边界取得 \(\Delta Q=-2^{120}\)，验证该具体最大幅度路径在 checked i128 中执行。最关键的两个提供数据集具有相同 G/RHS，给出同一理想编辑，但真实损失分别 **2→0** 与 **22→24**；bias 跨零例真实损失 **1→1**。这些不是掩去的失败，正是说明真实量化损失必须另验的实际反例。[C25]

因此当前已从“手填 delta 的集成测试”前进到“提供数据的实际统计量决定 delta，并走真实表示与评价接口”。数据仍为明确标注的合成 fixture，教师真实性、独立未来质量、生产 learner/bundle/owner 采用和一般 RSI 没有由这些单元回归得到证明。524 与 517/510/503 是相继版本的套件，不是可相加的独立覆盖总量。

### 7.11 没有候选时，保留原模型也有完整协议路径

坐标求解器可以返回 NoSignal、NoChange 或 SurrogateNotImproved，不能为了进入既有 Training 阶段而伪造一个 g+1 候选。新的 artifacts coordinator 增加 TrainingRetained：记录当前 bundle、实际 dataset/update_rule 和显式工作/时间/制品计数，允许真实为零但不得超过原预算；该训练观察本身既不设 NoUpdate，也不提供 next-task bundle。[C26]

随后必须接受原 evaluator 的 RetainedModelEvaluation，匹配原先冻结的 profile，才进入保留决定、原 Selection 和 RetainedModelNextUse。候选 Evaluation 与保留 Evaluation 双向不可替换；没有 candidate 时，模型 cutover 的 NextUse 路径拒绝。原 observation tags 0–7 的编码不变，新类型使用 8/9；live 与恢复后的 frozen scope 都核验实际 update_rule。

真实独立 ROG crate 测试 **195 项通过、2 个原有 subprocess worker 入口跳过，新增 5 项均通过**。两个被跳过 worker 的调用父测试在同一原日志中通过。六张 synthetic receipts 的记录显示 candidate=false、保留 generation=1，仍经过评价、选择、下一使用；错误类型、提前阶段、错误 dataset/rule/owner/evidence、超预算与恢复 scope 均有回归。测试后 fix 只删除一处测试内多余 clone，fmt 改布局；原受测九文件与最终六文件分别归档，未声称格式化后重跑。[C26]

这关闭了**协议上必须捏造候选才能继续**的局部缺口。观察的签名/来源认证、实际成本、durable owner、普通 Agentd learner 与真实下一任务执行仍属于既有外部 owner 合同；synthetic receipt 通过不等于这些生产行为已经发生。

### 7.12 HCSNPenPhaseV1：基底归约与完整相位的稳定性条件

对固定源码对应的理想系统 \(v'=d-v,\ f'=-f\)，阈值 \(v=1/2\) 时执行 \(v\to0,\ f\to f+1\)。因此 \(z=f+2v\) 跨重置连续，满足 \(z'=2d-z\)；它的输出基底可由一个泄漏状态精确生成。完整输出还包含 \(\tfrac15\psi(2v)\)，不能从该归约推出相位无用。[C29]

已有两个精确反例：其一让两条八步驱动具有相同末基底与当前驱动、却有不同相位输出；其二从零状态出发，构造两条共同趋近合法输入的八步路径，使输入距离趋于零而完整末输出差趋向严格正数。这证明理想驱动层面的完整八步映射在该域上不连续，不能共享基底的全局收缩率。瞬时 \(q+\tfrac15\psi(q)\) 仍严格单调，并有 \(4/85\) 与 \(166/85\) 的双侧斜率界；事件时间的敏感性是另一个问题。[C29]

该结论未声称冻结坐标 embedding 能生成反例驱动，未声称固定 readout 必然区分它们，也不是已观测的 f32 故障。当前生产数值代码保持原样。它为 stem 选择增加一个具体要求：需要统一扰动界的 profile，必须证明可达域与阈值条件，不能把稳定基底直接替换成完整细胞的稳定性结论。固定模型在真实数据上的相位消融仍须以另外的冻结协议与实际执行判断质量和成本。[C29]

## 8. Framework 应保留什么、改变什么

**保留**现有 single-owner、typed kernel/checkpoint、journal/witness、不可变制品、scope/source frontier、parent freeze/fence、explicit admission、DENY_ALL 认知边界，以及 Codex App Server 与既有 runtime 执行主干。它们支撑状态真实性、故障恢复和代际可比性。不要增加一个同时拥有学习、执行、数据和最终评分的总控制器。[C1,C10]

**需要定向改造**的部分是：

1. 将选定完整数值 profile 接入 durable Cell owner，保留精度、时钟、reset、FFI 和失败语义；单 scalar/phase 合格不能跳过这一连接。
2. 把真实宿主材料接入普通 provider：objective 交接只是第一段，其余 owner 输入必须来自实际 authoritative sources；完整 readiness 继续约束 Production。
3. 使真实 driver outcome、延迟奖赏、MEM credit、已实现的统计候选与独立评价形成同一可追溯事务；用真实来源替换合成训练行，普通下一请求和冷恢复必须消费已选择的兼容制品。
4. 参数、head、encoder、策略或图变化时，重新验证完整继续值及合法动作合同；实际内容必须进入风险、收益、费用或联合后继，不能用完成数伪装内容学习梯度。
5. 为每一项收益声明记录完整成本、候选失败、数据来源、统计单位与全局尝试编号；局部确定性证明与任务统计证据分开保存。

近期最小可验收交付应是一条普通请求贯通上述七族职责的真实学习链，并在冻结父代、等信息/预算、未来独立数据上比较冻结 learner、标准梯度/受限读出与局部三因子候选。随后再研究动态亚型、连接图和改进器继承。它是依赖次序，不是把原目标缩减为几个周期性脚本。

## 9. 固定来源

### 仓库与执行证据

[C1] [当前源码矩阵及 37 文件的审阅范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/research/cell_system_review_20261229/CURRENT_SOURCE_AUDIT_ZH.md)；该报告源码基线 c39，完整实现身份及原文件链接均在其配套 JSON。旧 SEVEN_CELLS 的早期 main/robust 比较保留历史含义，不覆盖新泛型 update 等进展。

[C2] [db05/ef8 NDU 增量审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/research/cell_system_review_20261229/NDU_INCREMENT_REVIEW_ZH.md)；[有限 CTMC 源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/finite_ctmc_ndu_continuum_v1)。

[C3] [四模态联合实际运行、恢复、独审与冻结源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfc68dca1fcaaab382506353f65592bcc42b906c/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1)，重点 actual_rog_v1/results/NORMAL_RESULT.json、resume/RESUME_RESULT.json、independent_review 与 frozen_repo。

[C4] [当前 PR 的原生持久 phase 交付记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/research/cell_system_review_20261229/native_stem_integration)；[原生图与跨环境资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/research/cell_system_review_20261229/native_graph_integration)。

[C5] [projected edit 消费者与原 12-test 回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/research/cell_system_review_20261229/native_plasticity_integration/consumer_review)；[固定 gain 生命周期实际新验证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/research/cell_system_review_20261229/native_graph_lifecycle)。后者 13 项测试、14,084 次父进程返回的 native 调用；原隔离 abort 不混算为成功调用。

[C6] [双 native 切换实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/research/cell_system_review_20261229/projected_switching_integration/local_run_v1/RESULT.json)；独立方法审阅同目录 INDEPENDENT_METHOD_REVIEW_ZH.md。

[C7] [本交付的配对方法与新严格有限核验](paired_encoder_risk_bridge_v1/independent_finite_verification_v2/README_ZH.md)。原 METHOD SHA-256：7381545df463e3d20fedc31e9d3793fd838c9dabf8306b07c8d09cd670614895；新 v2 RESULT：f68517296d60c84f72224205dd080bb6e2085380e78d569a3a5f3edae220115f；ROG job：1a2c3c48dc2-49c7-1a5c7。

[C8] [本交付实际已读的四模态/CTMC 增量复核](NDU_FOUR_MODAL_CTMC_INCREMENT_REVIEW_ZH.md)。

[C9] [原冻结四格消费者及协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/improver_identifiability)；[当前薄入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/tools/hcsn/improver_identifiability)。原 57 文件及旧执行身份保留。

[C10] [canonical 七阶段枚举及 owner 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/codex-rs/hepta-intelligence/src/canonical.rs)；[Agentd 实际 owner ports 与 Sparse neural stage](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020d9354a2dfa6a57ee1cdb2354dfd14989dc87d/codex-rs/hepta-agentd/src/intelligence_product.rs)。

[C11] [objective handoff 的固定交付与执行审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/db72253410bd6a678259e3ae6725561383e39f15/research/cell_system_review_20261229/production_objective_handoff)。实际测试回执 SHA-256：480f2445e2e9b8a1721f1dea905d0268acdfbf474152b5591aabe30b4aec0932；含首次构建失败、279 项通过及格式化后的来源范围。

[C12] [57d 稀有转移与 27 基线的独立增量审阅](NDU_RARE_TRANSITION_AND_BASELINE_SETUP_INCREMENT_ZH.md)；[原 27 策略 setup 执行目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1)。

[C13] [0994 Calls4、隐式 NDU 与计算成本的新主线审阅](NDU_CALLS4_IMPLICIT_AND_COMPUTE_INCREMENT_ZH.md)。其来源固定于 [0994 的 NDU 研究树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0994c51b266e705eb1a9a6b07e2168c19358c9ea/research/ndu_portfolio_continuation_20261229)，本稿据主审已经实读的源码、证明和执行回执更新。

[C14] [新持久 session_v2 的完整交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/935c09424b1c88a32d2050db113dde1833092826/research/cell_system_review_20261229/native_stem_lifecycle_v2)。独审 JSON Git blob：2e2de44343a2a75cc844f6a0ebb46b7bb99c5af3；最终独审说明：4dd92584342842505b374e76177039daaba854f3。

[C15] [affine 商见证、原官方评估、两次云资格及受管生命周期](native_bready_integration/README_ZH.md)。最终说明 Git blob：df75a02a3938d03fb47486a5fd84017878cca835；DELIVERY_MANIFEST：d89f6b04ab9f14aba019840ddcbd1a8877e051c0（列 129 件，自身另计）；130 项完整树索引：2a3c9f5f109ec7292525dd7b55987f73b9ecdcca。云 v1 RESULT：4119df8d3e76d07cfa30c96e586e2be7fa9c6c65；domain v2 RESULT：5be0bffc2e93dbb4f472c836160067bdd840dc70；managed v2 RESULT：7a18c0d491fb40e163b8fe9faf92278ffaa934e3。官方原件重组清单见 [ORIGINAL_ARTIFACTS_DELIVERY.json](native_bready_integration/witness/evaluation/ORIGINAL_ARTIFACTS_DELIVERY.json)。

[C16] [paired rare 的冻结方法、新整数枚举和后续解析收紧](paired_rare_transition_verification_v1/README_ZH.md)。执行前冻结提交为 31755cf02e0c2bc1097882bb0598ee1f863d1c83；原脚本 SHA-256：d62c96f3ed214364d32d629e553114265adcf824417d3eeb2789c4f2a1973686。独立只读复核见 [INDEPENDENT_REVIEW_NEURO_V1.json](paired_rare_transition_verification_v1/independent_review/INDEPENDENT_REVIEW_NEURO_V1.json)，Git blob：0d5247d11b133142ea0bbb2bc7e507557e87042b。

[C17] [JSON 证据与 Starlark 的精确格式识别修复](format_json_evidence_v1/README_ZH.md)。最终交付清单 Git blob：9f85bfcba8aba3231481c13b82a90974dec791e3；保留原失败、固定 buildifier、正确/错误 Starlark 和原证据不变的实际记录。

[C18] [指定模型代际消费的固定交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94511c77c6eb6cffea8bc877f3e442018161345a/research/cell_system_review_20261229/production_cell_identity)。独审 Git blob：a923721b4297e7df153f70956704169d07826846；实际完整测试回执 SHA-256：e8b65f944e9ddbae1dfb689b008981f384f7f1e18f89703d256f4be1c6c304f2；定向回执：37f780dbac100dac15506298cefaabccbd76aab242c3a0242da4d78a0b2c51d5。

[C19] [输入条件 HCSN 的跨层系数扰动与完整输出误差推导](multilayer_perturbation_v1/THEOREM_ZH.md)。本稿原数学复核绑定 15,082 B、SHA-256 701618a358b0905922928e6e29bf77f8e7c0cbef5f493f32b0c713d9f07ea322；补充范数定义后的最终稿为 15,255 B、SHA-256 7d99a74e0e935d0682252c1124b419a6608eb87c047b080dc2adec1b869d6cda。原独审见 [INDEPENDENT_MATH_REVIEW_NEURO_V1.json](multilayer_perturbation_v1/INDEPENDENT_MATH_REVIEW_NEURO_V1.json)，Git blob 2ac48718bdaee015ba652572702ca5034d954c76；[最终版本绑定补充](multilayer_perturbation_v1/FINAL_SUBJECT_BINDING_NEURO_V1.json) 为 b460ebcf3705401fd5f3fdee040c5ef03f4c11fb。实际 model.py Git blob 36f6c71d0b01cfab16bb28f2d6e22041587444cd，config.py 为 2d8cece354840fc1aa952d3d54ea67e97fe9d892。它是新解析推导；旧数值执行的来源与状态保持不变。新精确常数/包络检查见同目录 RESULT.json（SHA-256 9823c4632b6051b7c81673c976cf70a00a678e8518ad05e785b89d24e41f9f50）与 EXECUTION_RECEIPT.json（d6301ea427e97d8fe99b28b23a7eda5871e5b6a443f503a56317f970887263d0），不是模型运行。

[C20] [单 Cell 参数候选物化的实现、限制与实际验证](cell_head_materializer/MATERIALIZER_REVIEW_ZH.md)，完整原件索引见 [DELIVERY.json](cell_head_materializer/DELIVERY.json)。生产函数 Git blob：3a4ee86d40ba7722c463a5f5ab0ada46292f9139；旧 canonical preimage 提取：4cdaf66c4934cdae98b2d05861565726666f7068；最终测试源码：f752015a796dcf3db3e1edf3de1c89298c86ab7f。原两 crate RESULT SHA-256：fd57f08b0ec541c255398d8435b701d7c5438b3ad09595a8be9fe72304176aad；原 stderr：6fc79e59febd9315aea84e24019779ab21651bd7e80f2bc8cabfc29de8b4caa7；限定独审 SHA-256：6dbc9f35b14dd64910997c7125505102b49de9ac369d9571d363bd63bfaac091。

[C21] [既有 canonical 格式的 head decoder 与两次实际测试](cell_head_codec/HEAD_CODEC_REVIEW_ZH.md)，及 [owner/bundle 路径和逐 Cell generation 说明](cell_head_codec/owner_paths/OWNER_BUNDLE_PATHS_ZH.md)。成功轮原 RESULT SHA-256 c2a724947fdb8bc589d573e0c2f3510ae01317419e118242468224f99eb65505；最终 decoder b799d314dacc6a25477d08957765e99cec40ad4812537ec13d5b339ae60888c9。限定独审 Git blob 673add3f1d09e48422eddd8bb009d1a214303e42。原失败轮及其 exact source 保留。

[C22] [实际整数 head 的统一输出界推导](cell_head_uniform_bounds_v1/THEOREM_ZH.md) 与 [真实只读数值分析接口及执行](cell_head_numeric_analysis_v1/HEAD_NUMERIC_REVIEW_ZH.md)。前者 SHA-256 719bb2425fe5a1432c305d387d2fc058c5a9e4bf08bcaaa7fc85b50b6272db48；后者实际 517 项原 RESULT 80cfe0facafce1d6d7fd794bff195a4638ec63c92219cf193b87521bb4aeca50。分析生产源 c796570adedba95a05388ae781dd21190a4a2d687f620f33256a5fb85da8b4fe；最终独审 9dec6ed23a636082f0e403b17cb9cbe13351fa0cac28d54a76a708de6f09cd4e。

[C23] [新冻结双层 native trace 的采集与范围](native_multilayer_trace_v1/README_ZH.md)，[脱敏外层回执](native_multilayer_trace_v1/COLAB_RECEIPT.json) 和 [完整交付索引](native_multilayer_trace_v1/DELIVERY_MANIFEST.json)。原 TRACE 174,922 B、SHA-256 ea488816c2f188b498ef11803f9fd7e3cbac873a22d848282512220745b758f4；collector 最终源码 c6cecc1f45375472e7c2c8b32bfe1ad20872b21f18caf374165597fda5547557，完整交付索引 929ecefb447b87316df408c17a94b5a92d76169decdf24e6375ef8ea7ff478d9。

[C24] [具体 trace 的区间数值合同与原执行说明](numerical_contract_v1/README_ZH.md)，[唯一一次原 RESULT](numerical_contract_v1/execution_v1/RESULT.json)，以及 [只读结果复核](numerical_contract_v1/execution_v1/INDEPENDENT_RESULT_REVIEW_NEURO_V1.json)。checker 源 SHA-256 cf53274fb3ecff241a3a8e5ba9f0e1956bd7dbeebaad86b1e202d9e3163293fc；区间核 b391697ececdd7099eaf559b743ff5f64fb93ed402dce2cf553e442fee609147；原 RESULT 381cdbe93517c3a97e48cbc53f522afebda2fd7d34f2341923f260d0eead43a3、回执 1c0b8a2b921f29c811d88dc6522162e0e192dbc2107c2ccdbbf62f1c6e78065a。独审 cc0db695b01c6a04f9529de6fc8eee4e48ba9cf55b857d7a1ee085ee71c45d42 没有重跑 checker。

[C25] [源码驱动的坐标整数优化与截断损失反例](head_coordinate_learning_v1/THEORY_ZH.md)，SHA-256 eb0c7aa1df06287dbb38ed029e7a7a0e500fffb32398c030d37b7f2b58ec2003。实现与原执行见 [HEAD_COORDINATE_REVIEW_ZH.md](cell_head_coordinate_learning_v1/HEAD_COORDINATE_REVIEW_ZH.md) 和 [限定独审](cell_head_coordinate_learning_v1/INDEPENDENT_REVIEW.json)。已实际核对的原 RESULT 为 481b523a17aa31d3caf38f94f70529d43939074b1e868581d8ba4312e635c95a，原 stderr d5c32329f5febfef95be61367ad7b9aa41862efd4ca35488dcb159c1792876c1，10 成员受测源码 ZIP a4a469acad4ac18915875cb2fbc983a5756a7d4364de5c1730cde53be1e8a135。最终求解器 4a32e6696d5db1bd8b8857d98e298e5bfbf37dc1f126f73abbd3b57bc6a2b582；实际损失消费者 d9b61de424a82dcfb8eadf0f47ff37f11b0dce7e39213d4400a5700555c937b4；只读独审 eb37854714039287d1afdbc3316b98bdde17db76712814782bb9a276b0ebc69f。

[C26] [保留原模型的训练/独评协议与原执行交付](retained_training_v1/)。基线 22e2aa9fac5d6c4aa230210d52a49c5645db86cc；原 RESULT SHA-256 70a7bafddf5a4734a2cc9f6dbb0aaf8ed81d00bde9383c2933a338f871bd45ad，原 stderr 9a14ff02250a9d8073abba071f7a60a1b73277431731908e81ea341929e7ab1b。原受测源码 ZIP e86e35a64c7d0a0269b96fe14350c248e39e7535af62fa9a80eee888c9ea6b2a；最终源码 ZIP a4c6ec99b293314aaf71c8a68ecdfb53ca98da3969b82eed84e215e2d2f3e798。独审 [INDEPENDENT_REVIEW.json](retained_training_v1/INDEPENDENT_REVIEW.json) 为 aba551865f9cb6012a085ee774c17455005410045b1f8ecbfdaedfadff22b6e7；两个原 worker 的源码读取与保留的失败路径查找见 SKIP_SOURCE_READ.json，SHA-256 3d2388f9717e169f387591b2f169174bbc0c02c729d782ce7b3d1203d9089d6e。

[C27] [main 32d2a1fe 的 CPU 失败证据保留增量独审](upstream_run_cpu_review_32d2a1fe/REVIEW_ZH.md)；[三方 tree 与 26 路径核验](upstream_run_cpu_review_32d2a1fe/ROOT_MERGE_CHECK.json)。新 run_cpu.py SHA-256：0432f6a12e070219bf42f56504ed99c9d5855d3d00b93d0212a259ff3c041dae；原 17 故障夹具 RESULT：82da05b5ecb55226377382a9673983251dc3c33f74e6ee9865917e0182323057。原科学入口的命令、预算及 gate 保留；这批异常夹具不等于重跑科学 qualification。

[C28] [main 036e737c 的增量审阅](upstream_main_036e_review/REVIEW_ZH.md)、[精确 175 文件清单](upstream_main_036e_review/SOURCE_INVENTORY.json) 与 [根审范围](upstream_main_036e_review/ROOT_REVIEW.json)。原内容梯度执行及摘要在 [content_ndu_gradient_v1](../ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1/README_ZH.md)；两份理论在 [配置误差](../ndu_portfolio_continuation_20261229/output_allocation_error_v1/THEORY_SOURCE_ONLY_V1_ZH.md) 与 [包络梯度](../ndu_portfolio_continuation_20261229/output_allocation_envelope_v1/THEORY_SOURCE_ONLY_V1_ZH.md)。本次 Codespell 原 RESULT SHA256 bd95c02c79a33645e2fcb0aa37a3e35c25c874f6e20f8ce3965a071037a41ac8；没有重跑原科学。

[C29] [HCSN Pen Phase 基底与相位分析](hcsn_pen_phase_reduction_v1/THEOREM_ZH.md)、[八步掠过阈值反例](hcsn_pen_phase_reduction_v1/GRAZING_STABILITY_ZH.md)、[独立数学审阅](hcsn_pen_phase_reduction_v1/GRAZING_INDEPENDENT_REVIEW.json) 与 [最终记号说明](hcsn_pen_phase_reduction_v1/ROOT_REVIEW.json)。原生产源 SHA256 3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69，基底文稿 SHA256 83e5d3054a42a6811ff05597c96496790452a1cf5ba92dc516020ea3d6bb3646。未执行数据集消融，未改生产数值。

### 原始论文

[N1] Gao et al., *Continuous cell-type diversification in mouse visual cortex development*. Nature 647, 127–142, 2025. [DOI 10.1038/s41586-025-09644-1](https://www.nature.com/articles/s41586-025-09644-1)。

[N2] Yaeger, Mojica Soto-Albors, Liu, Beltramini & Harnett, *Dendritic plateau potentials drive rapid plasticity and learning in the neocortex*. Nature, 2026-12-23. [DOI 10.1038/s41586-026-11327-4](https://www.nature.com/articles/s41586-026-11327-4)。

[N3] Meng & Wang, *Global error signal guides local optimization in mismatch calculation*. Nature Communications 17, 3868, 2026. [DOI 10.1038/s41467-026-70354-x](https://www.nature.com/articles/s41467-026-70354-x)。

[N4] Prakash et al., *Spectral Collapse Drives Loss of Plasticity in Deep Continual Learning*. ICML 2026, PMLR 306:99578–99625. [正式记录](https://proceedings.mlr.press/v306/prakash26b.html)。

[N5] Rosseau, Müller & Nowe, *Preserving Plasticity in Continual Learning via Dynamical Isometry*. ICML 2026, PMLR 306:105718–105755. [正式记录](https://proceedings.mlr.press/v306/rosseau26a.html)。

[N6] Zhang, Hu, Lu, Lange & Clune, *Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*. ICLR 2026. [官方 PDF](https://openreview.net/pdf?id=pUpzQZTvGY)。

[N7] Thompson et al., *Replay of procedural memory is independent of the hippocampus*. Nature Neuroscience 29, 2237–2248, 2026. [DOI 10.1038/s41593-026-02362-5](https://www.nature.com/articles/s41593-026-02362-5)。

[N8] Hafner, Pasukonis, Ba & Lillicrap, *Mastering diverse control tasks through world models*. Nature 640, 647–653, 2025. [DOI 10.1038/s41586-025-08744-2](https://www.nature.com/articles/s41586-025-08744-2)。
