# Hepta 的细胞架构、学习证据与下一阶段研究路线

研究截止：2026-12-27，America/New_York。本文综合固定源码审计、最新一手研究与本轮已经完成的原生数值实验；全树元数据固定于 main `16ec62b…`，HCSN 定向增量核对至 `20be0058…`，并独立读取未合并研究分支 `143a05e…` 的模型、配置与原始评价。Rust 集成门的最终执行数字、交付分支和最终 Git 提交由执行封面给出；本文不预填这些结果。

## 一、先回答三个根本问题

**第一，Hepta 能否建立以 cell 为基本单位的仿生 AI 系统，并走向 RSI？架构上可行，能力上仍需分层证明。** 这里的可行指实现细胞化运行与学习机制，不是已经证明 RSI 必然可达。cell 可以成为有持续状态、有局部学习、有明确效果边界的计算单位。只要这些单位确实在普通任务中消费前态、预测后果、获得独立信用并采用有益更新，就具有超出固定提示流程的研究价值。但“用了细胞”“能改自己的参数”“连续运行很久”都不能单独证明递归自改进。RSI 的关键还包括：系统改进了自己的学习或搜索机制，而改进后的机制在新的起点和未来任务上，能够以相同总预算产生更好的下一次改进。当前证据没有达到全面超越现存 agent 范式的程度。[S1–S5，R15]

**第二，基本干细胞应选择共同的运行契约，而不应先锁死为一种统一网络。** 建议共同 stem 统一有界输入、私有状态、版本化转移、反馈与更新、资源及效果权限、可恢复回执；其内部允许语义表征、时间动态、持久状态和确定性服务四种内核家族。七个一级谱系 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 可以继续作为第一版组织结构，具体实例与亚型由任务需求产生。七是工程起点，不是生物学证明的最优类型数，也不是七个固定进程。[R01、R02，S1]

在共享事件骨干的具体选择上，应优先复用现有事件/latent HCSNStem 的结构，而把四标量相位控制器作为专用数值子算子。这个优先级来自已经存在的完整输入、隐状态与读出实现，仍需同任务比较决定质量和规模；它不是 HCSN 已经优于所有语义模型或时间模型的判决。[S6、S9、S10]

**第三，现有 framework 值得保留，但需要改造核心数据流与状态接口。** 已有 owner、journal、witness、FinalUse、独立评价及候选管理提供了难得的恢复和权限基础。最需要改变的是仍绑定 Sparse 状态的接口、canonical 神经结果与真实评分的连接、普通 worker 的真实学习调用链，以及跨运行记忆与参数采用的生命周期。应按实际调用链替换这些限制，而不是把现有基础全部推倒，也不能把新增角色标签写成架构改造已经完成。[S1–S5]

这三个回答共同决定下一步：先形成一条真实且可审查的“观察—持续状态—决策—结果—信用—更新—独立采用—下一次使用”链，再扩大内核、知识和任务范围。生物启发负责提出机制假设，数学负责说明成立条件，实验负责决定这些机制是否值得保留。

## 二、从仓库进度看，当前最缺的是什么

完整全树元数据核验固定于 main `16ec62b…`，记录为 **21,938 个文件、3,044 个目录、370,370,310 字节**，重建的 **3,045 个 tree objects 全部匹配**。相对 52232 基线新增 121 个文件、修改 1 个文件，无删除、无 codex-rs 变化。因此下面产品调用链的固定源码结论仍适用，但 HCSN 研究增量必须更新。这个全树清点证明路径和对象覆盖，不等于逐行完成每个文件、每个历史分支的语义审读；较早观察的 5,923 个 heads 也不能这样解释。[E7]

固定 `52232ed…` 源码中的 `CellRoleV1` 有 11 个职责标签，七谱系映射到这些标签，Communication 为横切职责。但实际 `CellDefinitionV1`、请求与快照仍直接携带 Sparse 配置或 checkpoint，`decide_cell` 仍走 `sparse_tick`。因此“七种职责存在”与“七类异构计算单元已共同运行”属于不同完成度。[S1、S2]

更直接的缺口在 canonical 路径：实读的 `collect_neural_signal` 执行数值 tick 后丢弃下一 checkpoint，只把回执摘要交回流水线；后续 intuition 仍使用预先配置并克隆的 request。摘要可以绑定一次执行，但不能证明输出进入了真实评分，也不能证明下一次普通请求消费了状态。ordinary worker 的入口调用 `run_intelligence` 或 `run`，已有 durable-learning 包装器不能因为存在就算默认启用。[S3、S4]

本轮 Credit 候选补齐了共享终端中的 Credit / HistoricalCredit 接线：使用同一学习 sink 和 writer，锁后检查当前 admission 与 ledger binding，新的写入继续检查当前授权，历史查询精确匹配原 batch 和原 evidence，不补写 ACK。它解决的是信用记录的可达性与恢复语义；真实独立 allocator 输入、真实任务 outcome、训练协调及采用仍要由普通宿主接上。执行封面的 Rust 门只应证明它实际测过的集成范围。[E5]

同样，同 run 的 next-use 验证切片针对已有 bridge，检查前态消费、冷重开、原历史回读和 stale preparation 拒绝。它没有替默认 CLI 选择真实 feature source、CellPopulation owner、原 witness、Assigned feature request 和最终使用授权。把测试 fixture 中的 signer 或特征直接移入生产入口，会改变原有权限边界，不能用来填补接线缺口。[E6，S4、S5]

本轮另外完成 plasticity 的两个准入切片。继承的 readiness 候选已接入完整 automation predicate，并通过 328 项 agentd 测试；新宿主时钟切片在每次 dequeue 和完整 readiness 后采样真实 Unix 毫秒，原请求的事件时间和签名窗口不变，最终 333 项通过，其中 5 项新时钟回归实际执行。两者各保留 6 项既有 ignored。公共错误枚举和原调用签名保留，测试时钟仅在 cfg(test) 存在；锁等待、共享当前 ledger/trust 和整个提交事务的当前性仍须另行处理。[E10–E11]

因此可以把当前进度分成四层：数值内核已出现可严格核对的新闭环；持久 owner 与信用通路已有可复用基础及具体候选；普通产品调用链仍需真正连接；跨任务学习和递归改进的科学效果尚待证明。这样分层，才能让每个实现产生明确进展，而不是把不同层的成功互相替代。

后续定向增量审阅推进至 `20be00585afe3f97c1dcabce32d63e714f314b15`：从上述全树快照到 `19483cdcabd83d29644c86a4ff642085303072c8` 为 8 次提交、46 条路径；再到 `20be0058…` 为 5 次提交、14 条路径，均在 HCSN 研究与工具范围内，没有 Rust 生产源码变化。第 5.4 节、`HCSN_DIRECT_STEM_SOURCE_MANIFEST.json` 与 `hcsn_qualification_v2/HCSN_20BE_REVIEW_SOURCE_INDEX.json` 分别覆盖这些增量；21,938 文件的全树数字仍只指 `16ec62b…`，不将定向增量审阅冒充另一次全树清点。[E7，S15–S18]

## 三、怎样选择 stem、内核和分化数量

### 3.1 共同 stem 需要六项不可混淆的契约

第一是输入契约：观测来源、可用时间、模态、质量、权限和容量明确，未来结果不能伪装成当前特征。第二是状态契约：快速动态、资格迹、持久记忆、已提交权重和慢调制分别拥有生命周期。第三是转移契约：内核身份、状态 schema、模型与编码版本必须同时绑定，旧快照不能静默套进新方程。

第四是更新契约：候选改变哪些参数块、依赖哪段经验、保留哪些能力、何时提交和怎样恢复，都必须可表示。第五是输出契约：预测、动作提议、记忆读取和学习提议各有可核对字段；输出数值本身不附带外部执行授权。第六是资源契约：计算、通信、排队、状态和候选评估都计入预算，实例增殖不能免费。[S1、S5，E5]

分化是在这六项共同契约内选择不同实现，而不是复制一个万能网络再改名称。具体建议如下。

| 内核家族 | 主要能力来源 | 适合承载的职责 | 必须另外证明的能力 |
|---|---|---|---|
| 语义表征与读出 | 真实训练数据、已有模型、任务适配与知识来源 | PERC，知识密集的 MEM/PRED/CTRL | 模态质量、知识覆盖、校准、迁移及成本 |
| 时间动态内核 | HCSN、SSM、GRU 或受控线性系统的状态转移 | PRED、部分 MEM、CTRL、LEARN | 长时稳定、动作条件预测、事件/reset 梯度与适应收益 |
| 持久状态内核 | 可寻址记忆、索引、版本、replay、恢复 | MEM，以及其他谱系的长期状态 | 真正保存—检索—消费、修正撤回、冷启动与遗忘 |
| 确定性服务内核 | 明确协议、约束、调度与外部效果状态机 | VERIFY、ACT、部分 CTRL | 拒绝行为、并发恢复、效果确认和资源边界 |

同一个职责可以组合多个家族。例如 MEM 的检索可用确定性索引，内容表征可用语义模型，工作状态可用时间动态；VERIFY 的可学习评价头必须服从独立、不可由候选任意改写的验收规则。统一的是接口和责任，不能把不同层的正确性都归结为一个神经激活值。

### 3.2 七谱系保持稳定，亚型与实例允许变化

发育图谱显示细胞分化有连续轨迹，多模态电生理研究也说明类型识别受不同特征和批次影响。它们支持“类型、状态和位置不能混为一谈”，并不为软件提供七个天然类别。功能连接研究可启发按实际表征与贡献学习稀疏路由，但不能推出某一皮层连接规律适合所有任务通信。[R01–R03]

因此新增视觉输入，优先增加 PERC 亚型；新增慢巩固，优先增加 MEM/LEARN 状态层；新增工具，优先增加 ACT 实例。只有一项职责具有独立生命周期、独立效果边界、独立评估指标，并且拆分在消融中带来净收益，才考虑新增一级谱系。反之，若两个亚型长期使用相同输入、状态与更新规则，合并后不损害能力，就应允许合并。

实例增殖要与资源曲线一起评估：增加第 k 个 cell 后，未来任务增益是否超过编码、消息、同步、检索和学习开销？需要预先定义回收与合并规则，记录被拒绝、休眠和失败的实例。仅把并发进程数量增加到很大，不会自动形成有效分工。

### 3.3 现有总架构已经为细胞化预留了位置

`docs/DEVELOPMENT.md` 已将 DecisionCell 定义为 backend-neutral 的有状态向量单元：有效参数由共享基座、organ adapter 与 cell adapter/head 组成，cell 不必独占进程、数据库或模型服务器；organ 隐藏内部细胞图，外部调用者通过稳定的 typed port 使用它。这些目标与高度分化的系统相容。原 TaskFlow 的持久 run、step、outbox 与恢复机制可以承载 Neural Circuit；允许反馈的 circuit 需要明确的新版本，旧 DAG 的历史不能被重新解释。[S14]

因此本轮建议落实既有四十模块的分工，改造实际限制异构状态和结果消费的接口，而不另建一个全局调度器或通用状态总库。研究报告中的七谱系是功能分类，当前 49 个 hepta Rust crate 是代码包，四十模块是责任划分；三者不是互相替代的数量指标。[S14，E7]

NDU 也应继续使用现有 System、Domain、Agent、Episode 四种 subject。Cell 是这些作用域内的局部计算与学习单元，不自动成为第五种 NDU subject。上层向局部提供有界的资源/风险预算、continuation、shadow price 与不确定性；局部资格迹把真实后果映射为候选更新。System/Domain 快照可缓存并慢速更新，无须在每个 cell 的热路径上运行中心 RPC 或完整 FBSDE。效用递推、参数反向传播和随机敏感度的数学对象必须分别定义。[S14]

持续自改进沿用这一结构：目标及评价规则保持外部绑定，学习者产生新的参数、路由或代码候选，经独立比较后进入下一版本。代码存在、数值正确、加载成功、未来行为改善和递归层收益分别验收。owner composition、真实评分消费和异构状态接口仍需按后文的具体出口实施。[S14]

## 四、最新计算神经科学应怎样影响实现

树突教学信号研究支持认真检验局部、结构化信用。2026 年的向量化教学信号，以及 12 月 23 日发表的两项 plateau 可塑性研究，都提示学习与输入位置、细胞状态、时间窗口和门控有关。对 Hepta 的可操作推论是把全局任务结果、局部资格迹、参数块选择和持久更新分开；不能由这些论文推出脑实现了项目中的某个固定梯度公式。[R04–R06]

记忆研究支持多时标、多位置的维护。程序记忆 replay 可以在特定实验条件下独立于海马，星形胶质细胞群体具有与记忆稳定相关的跨日状态；这为局部 replay 和慢调制提供了研究动机，但不意味着每种软件记忆都要模仿一类生物细胞。去甲肾上腺素系统的空间组织，则支持比较分区调制与无差别广播，而非先验认定“一个全局奖励标量足够”。[R07–R09]

机器学习证据也提出了直接约束：长期训练可能丧失学习新任务的可塑性，因此要同时测旧能力保持和新任务适应速度；嵌套学习提供多时间尺度的建模视角；CTM 提供另一条时间动态与自适应计算路线；临界动态的最新结果值得作为诊断假设，但“接近临界”不能充当智能指标。[R10–R13]

世界模型研究要求 PRED 为动作后果服务：一步预测误差下降只是中间量，还要看 CTRL 是否因此做出更好的选择。DGM 等自改进 agent 已研究代码修改、候选谱系和独立任务评估；Hepta 的强基线必须包含已有自主改进路线，而不只是无记忆、无学习的提示链。PAST-Bench 可提供经验保存与使用的路径级评估启发，但其预印本身份不能被写成已经确立的普适 RSI 标准。[R14–R16]

## 五、HCSN 要区分完整事件骨干、规则场与原生子核

### 5.1 优先复用已有事件/latent HCSNStem

本次独立读取固定分支 `143a05e…` 的 `model.py`、`config.py` 和 `EVALUATION_RESULTS_v1.json`，确认它不是四标量控制器的另一种命名。输入是 `[B,T,input_dim]`，经过 input projection；每层具有真实 drive、time、gate、out 矩阵、残差计算与 boundary/ready 两状态；输出保留完整 `[B,T,D]` hidden、逐层末状态和具有外部语义合同的 raw heads。三档 width/layers 分别为 1024/24、2048/30、2560/38。[S9]

这套输入条件化 renewal 在每个区间冻结速率，并移除了同层旧 boundary 对当前速率的反馈，才获得可结合的仿射扫描。它不是移动边界三状态隐式模型的无损改写；同输入下的局部状态收缩也不等于整个深层残差网络或 RSI 闭环全局稳定。源码的顺序 scan 为 O(T) 工作，便携 parallel scan 为 O(T log T) 工作、O(log T) 深度，不能称为已完成融合线性工作 GPU kernel。[S9]

已有领域模型的真实参数数为 100,780,041、503,599,113、996,582,409，和下面规则场的三档数目不同。历史分支存在数据驱动的局部编辑、完整模型及共享接口，不能把它们描述成“仅规则网格”或“尚无三档 stem”。本轮可以按任务采用数据训练、局部导数、ridge、直接赋权或组合方法，再以效果和完整成本选择。[S9、S10]

原始冻结评价保留了负结果。在 1,261 个 test 窗口、116,012 个带标签预测分量上，100M/500M/1B all 的标准化 prediction MSE 分别为 **0.812991、0.668075、0.721504**；100M head-only 为 **0.738597**；当前观测 persistence 为 **0.134105**。三档均未胜出，扩大参数没有呈现单调改善。value 只有 9 个终值，不能凭它宣称稳定效用收益；部分模型与 persistence 各有 Q24 范围问题，预测质量与生产可准入性还要分开检查。[S9]

该评价由预选 step 64 的 checkpoint 进行冻结 test，没有新增训练；其协议明确单 seed、历史回顾数据存在先前曝光、不证明通用 RSI 或 foundation 质量。后续 residual-head 研究虽有局部改善，分支补审保留了 edited body 与同尺寸 initial body 差异很小的结果。应先识别到底是读出、旁路、表征还是主体学习贡献了收益，再决定扩大哪部分。[S9、S10]

因此建议复用它的事件输入、完整 latent、typed heads、独立 scope 状态与 generation，继续接语义前端、MEM 和真实任务。复用架构不等于复制质量结论，更不等于把未合并研究分支记为当前默认产品能力。本次读取了源码与结果原件，并在 Pocket4 上直接流式核对索引中的 18 个现存模型容器，共 13,849,280,754 字节：全部大小与 SHA-256 匹配，读取前后文件与路径身份稳定。核对使用 128 MiB 内存限额，实际历时约 36.20 秒；没有下载或复制权重，也未反序列化、重新统计 tensor、运行模型或重测质量。18 个容器包括快照和角色衍生，不能计作 18 个独立基座。[E8]

### 5.2 四维规则场是可复用组件，不是另一套广泛知识

main 的四标量组件采用固定上壁、移动边界、三状态 x/v/b 隐式 HCSN。这里 b 是边界状态，与下一节线性实验的两维学习参数 b 不同。可达目标状态可以反解为 drive 与边界控制，但该 profile 没有完整硬 reset/spike 事件机制；它与前述 boundary/ready renewal 必须分别验证。[S6、S7]

该组件的 0.1B、0.5B、1B 格点具有真实 F32 存储与插值读取，精确参数数为 99,550,567、498,550,119、998,191,653；单角色事件声明最多读取 1,103 个系数。这三档来自同一小型解析规则程序，主要增加分辨率与可编辑位置，数据训练步数为零。这个判断只适用于该规则场，不能套用到已经数据训练的事件骨干。[S6、S7]

signal、target、uncertainty、budget 四个输入及十四个数值输出，尚不能承担通用语义。belief 仍需经验校准，局部 utility 仍需外部结果验证，target 必须有因果来源。在线性键上保护指定投影，或在支持区域外保持局部场值，都不等于所有旧任务保持；已发生的递归状态变化也不会因撤回规则自动消失。

### 5.3 新 main 已有稀疏残差、完整有界 phase 和外部结果

固定 `16ec62b…` 的新增稀疏规则模块已实现，不能再列为“尚无实现”。三条有来源、带支持区间的规则在紧凑基座上形成 **1,498 个参数、9 个 buffer** 的组合模型；报告的 1,974 个有限案例包括 1,846 个区间外/无关角色逐值保持，残差误差最大约 2.22×10⁻¹⁶，并验证冷加载、冲突拒绝和实际状态变化。这证明规则执行、局部保持与持久化，不证明规则具有泛化效用。[S12]

HIA 也已超出 Q24 插值小核：已有 **bounded moving-implicit phase step**，原生执行表读取、32 次二分、边界松弛及 x/v/b 更新。7 条独立 256 步轨迹共 1,792 次原生调用，报告最大 x 偏差约 8.9823×10⁻⁴、真实物理方程残差约 4.9659×10⁻⁵。它仍是明确数值域、固定表格的单 phase profile，sigmoid 预处理在调用端；不能外推到完整四维场、角色头、模型加载或事件骨干的全 HIA 执行。这是读取既有记录，未计入本轮新增的 2,345＋294 调用。[S11]

预算感知持久化读出也有真实独立模拟环境结果。新候选的平均总成本 **0.168090670**，低于原紧凑读出的 **0.197174313**，但零动作是 **0.168976286**：相对零动作均值仅改善约 0.52%，16 场景中 **4 胜、12 负**，配对中位差反而为 **+0.030611846**。四个胜例均为常量目标，反转、两次切换和斜坡全部失败。报告还保存完整动作预算与成本核对，不能把平均微小改善写成稳健控制优势。[S13]

这组增量改变了开发起点：应复用已有事件骨干和已验证子算子，针对真实失败设计新的预测与控制机制。它没有消除语义知识、长期记忆、跨任务保持、完整生产采用与递归改进的独立证据要求。[S6、S9–S13]

### 5.4 新主线已具备三档直接赋权事件骨干与真实 GPU 资格

固定 main `19483cdcabd83d29644c86a4ff642085303072c8` 已把 `143a05e…` 的事件 HCSNStem 架构复用为三档可物化模型：实际参数分别为 **100,824,092、503,687,196、996,692,508** 个 Float32，包含每层四个稠密矩阵、输入投影及七个四维读出。它保留每坐标的 `(b,ready)` 更新状态；32 维输入和七族名称对应显式数值探针。参数由解析正交基与更新动力学契约直接赋值，构造不用标签、梯度、随机权值或 GPU；这新增了真实矩阵骨干，参数量不表示已学到同等数量的知识。[S15]

构造器逐片写入完整张量；消费者核对源、清单、全部载荷字节、类型、形状及计数，在 CPU 上完整覆盖空存储后才返回模型。它没有重新推导每个权值公式，元数据也不能单独证明历史执行过程。三个小规模构造测试通过，其中 37,212 参数实物检查点完成往返与分块一致性，Float32 输入投影和读出的逆关系最大误差约 **3.11×10⁻⁸**；这与后续全尺寸执行是不同层次的证据。[S15]

进一步逐项读取三份实际 GPU 结果：历史执行绑定冻结 v1 `9f30703313a5e8f9f50860792524c18e8f3fc642`，三档各有 **18/18 项配置内功能检查通过**。运行设备为 **AMD Radeon 890M**，冻结输入形状为 **[4,6,32]**；全部 **104、128、160** 个线性站点被调用。顺序、并行和逐步执行、因果前缀保持、有限历史影响及受保护的局部 ACT 读出编辑有相应检查；冷加载和回滚检验的是默认初态下的新 consumer 重放，不是进行中的 recurrent-state 会话恢复，也没有验证生产 owner fence 或 route cutover。单列 CPU/GPU 诊断也各自实际通过，最大绝对差依次为 **7.45×10⁻⁷、1.01×10⁻⁶、2.38×10⁻⁶**；该诊断没有参与 v1 顶层 `passed`，不能只凭总通过标记推出跨设备一致。外部资格子进程墙钟分别为 **10.67、26.11、52.58 秒**，包含加载、校验、编辑、传输及多次前向，不能当作单次推理速度。[S16–S17]

这关闭了“三档真实参数能否完整构造、装载并进入数值计算”的缺口。对限定输入和初态，由实际 Float32 系数行范数独立算出的实数域隐藏态上界约 **6.191、6.534、6.774**，均低于 8；它不自动涵盖任意长浮点累积误差。数值探针不是语义预测器，有限锚点编辑与非零历史影响也不等于新知识泛化或长期有效记忆。新结果明确没有任务质量、校准、NDU 效用或生产准入主张，因此不能沿用旧训练分支的质量分数；完整事件骨干的 HIA 执行、七族真实任务收益、学习保持与 RSI 交叉评估仍须分别完成。[S15–S16]

固定 `20be00585afe3f97c1dcabce32d63e714f314b15` 新增失败记录 V2：普通异常时保存已经积累的数组，用严格 JSON 标签表示 NaN/Inf，并将跨设备比较明确标为独立诊断。v1 的异常路径原先可能丢失尚未落盘的 raw，但三档成功运行已有原件，不因此失效；微型测试 fixture 曾创建临时随机 Linear 再清零，也不改变实际大模型采用解析 CPU 赋权的事实。V2 新源码不替换旧三档执行的 v1 身份。[S17–S18]

本轮从 Pocket4 正确的 `qualification_v2/` 路径只读取回历史 V2 原件：**37,212 参数 smoke 的 CPU 正常报告通过 18 项功能检查，并保存 138 个数组；一次已记录的 CPU 前向后注入 RuntimeError 的失败报告保存 10 个数组、traceback 与显式 NaN 标签**。两个 NPZ 的实际字节、内部成员和冻结输入摘要均匹配；失败的 10 项与正常运行对应 CPU 数组逐字节一致。13 份实得源码/协议对应固定 `20be0058…`，两份报告各 11 项 source pins 全部相符。说明稿中的 `reporting_v2/` 路径有误，旧 Git 树及 25 成员压缩包未包含这些 V2 回执；本次按新取回身份归档，不计为新模型执行或三档 GPU 的 V2 重跑。原监督进程日志未取得，证据限于原报告、实得源码及原始数组的一致性。[E12，S18]

历史 12 项故障单元测试的原始日志仍未取到。为独立核对记录器，本轮另在隔离临时目录对固定 `20be0058…` 的同字节 `failure_recording.py` 和 `test_failure_recording.py` **新执行 12 项 CPU/NumPy helper 测试，12/12 通过，无失败、错误或跳过**；实际测试墙钟约 0.044618 秒、进程 CPU 约 0.043985 秒。新 RESULT 和完整日志单独归档，没有启动 HCSN 模型或 GPU，也不回填历史测试日志。覆盖异常后留存、NPZ 失败时逐数组回退、严格非有限标签、首次中断记录、既有原件不可变及数值失败不被改写等行为；保存保证仍依赖存储可写和解释器能完成收尾，不涵盖 SIGKILL、主机丢失或再次中断。以上改进增加了失败记录的可核查性，没有增加语义、任务质量、NDU 或 RSI 证据。[E13，S18]

## 六、本轮全 HIA 数值路径究竟证明了什么

### 6.1 两状态、两参数，含真实跨状态耦合

本节 v9 的“两状态”指整个单元只有两个标量状态，不是前述每层、每通道各有两个状态且含大规模矩阵的事件 HCSNStem。

新单元固定

\[
A=\begin{pmatrix}1/2&1/8\\-1/8&1/2\end{pmatrix},\quad
x_t=A x_{t-1}+\operatorname{diag}(u_t)b,\quad y_t=(1,-1)x_t,
\]

其中只有 \(b=(b_0,b_1)\) 是学习参数。每次调用内 b 固定，处理完整批次后才更新一次。实数松弛的精确 sensitivity 与梯度为

\[
E_t=A E_{t-1}+\operatorname{diag}(u_t),\quad h_t=(1,-1)E_t,
\qquad \nabla F(b)=\frac1n\sum_t(y_t-d_t)h_t^\mathsf T,
\]

\(F(b)=\frac1{2n}\sum_t(y_t-d_t)^2\)。非零交叉项使它不同于两个互不相干的标量增量。前向、完整 2×2 资格矩阵、残差、损失、批梯度、投影与参数更新，全部由 HIA 生成的直接 x86-64 工件执行；Python 提供冻结观测并把已接受的返回权重带到下一调用，科学执行不导入独立 oracle。[E1–E4，S8]

这证明一个有限但非平凡的学习路径已原生化。它没有语言、视觉、外部行动、非线性 HCSN 动力学或自我修改学习规则，也不包含生产 journal 和 crash recovery。固定 A 及输出系数没有被训练，不能把两参数实验扩大解释为一般深层信用分配。

五臂都使用同一种**标量残差** \(e_t=y_t-d_t\)；各臂权重变化后，具体残差值当然可以不同。完整向量信用来自参数特异的 eligibility/sensitivity，即标量误差乘各参数对输出的局部影响。结果支持在全局标量目标之下区分局部影响，而不是否定标量奖励、强化学习或三因子规则。当前实验是监督平方误差任务，没有研究一般 RL 的回报估计，也没有复现生物树突机制。[E1、E4]

### 6.2 数值契约、稳定性与误差界

协议使用 signed i64、Q16，\(S=65536\)，每个乘积单独向零截断。每批 1–128 行，\(|b_j|,|u_j|\le1\)，\(|d_t|\le8\)，\(0\le\eta\le1/4\)。输入最长 4,144 字节，输出必须恰为 112 字节、14 个词。reset 在该行前同时清除 x 和 E，不清除权重、累计梯度或损失；如果只清 E 而保留依赖参数的 x，就只能称为截断近似。[E4]

由 \(\|A\|_\infty=5/8<1\)，合法输入和零初态下

\[
\|x_t\|_\infty\le8/3,\quad |E_{ij,t}|\le8/3,
\quad |y_t|\le16/3,\quad |y_t-d_t|\le40/3.
\]

向零截断不会放大单项乘积幅值，因此离散程序也保留相应范围界。最大原始乘积低于 \(2^{40}\)，128 行梯度和损失累加低于 \(2^{30}\)，在 signed i64 范围内。证明要求头部先验证、每行算术前验证该行；HIA 可以先计算合法前缀再拒绝后面的坏行，但所有输出写入延后，故拒绝保持输出不变。它不意味着拒绝请求完全不消耗计算。[E4]

令 \(q=1/65536\)，相同输入与 reset 下，量化状态误差至多 \(8q\)，资格迹逐项误差至多 \(16q/3\)。完整向量梯度每分量的保守界是

\[
\epsilon_g=\frac{2066}{9}q+\frac{512}{3}q^2,
\qquad \epsilon_L=\frac{646}{3}q+128q^2.
\]

投影更新每分量误差至多 \(\eta\epsilon_g+q\)。这些是全部合法 wire 范围的最坏界，不是本次平均测量误差。资格迹近似的是实数松弛的导数，不能说它求出了离散取整程序对实数参数的普通导数。数值误差界、有限差分核对和原生字节一致性是三种互补证据，不应混写成通用编译器正确性证明。[E4]

冻结训练集的实数目标是严格凸二次型，其 Hessian 经有理数计算满足 \(\mu>0.23\)、\(L<0.48\)。取 \(\eta=1/4\)，精确实数投影梯度下降的参数误差每步至多乘 \(377/400\)，64 步因子至多约 0.022595；Q16 则另有上述扰动。在二范数中可写为原收缩项加 \(\sqrt2(\eta\epsilon_g+q)\)，不能据此承诺每个量化步骤都严格单调下降。这是本冻结问题的学习保证，不是任意数据、任意非线性网络的保证。[E4]

### 6.3 真实 Colab 结果与五个对照

数据在执行前冻结：12 条训练、12 条留出轨迹，每条 8 步，教师参数 \((3/8,-1/4)\)，标签来自精确递推后一次量化。每臂从零权重开始、学习率 1/4、64 次完整 96 行批更新。留出仅在训练前后以冻结模式评价，不参与选步数、超参数或数据。五个对照为冻结、完整向量、对角迹近似、原始误差广播，以及把真实梯度投影到共同方向的强对照。[E1、E2]

每臂 67 次调用＝初始留出＋64 次训练＋最终留出＋最终训练诊断；7 次轮换顺序重复，合计 **7×5×67＝2,345 次 Colab CPU 原生调用**。七次使用相同数据和确定性学习过程，是计时重复，不能当作七套独立任务或七次统计发现。单臂每轮 64 次训练调用共处理 6,144 行；数据仍为 12 条预设训练轨迹和 12 条冻结留出轨迹，重复调用不增加不同轨迹数。[E1]

| 对照 | 最终 Q16 权重整数 | 原生留出损失整数 | 返回参数处的精确实数参考留出损失 | 64 次训练 ABI 墙钟中位数 |
|---|---:|---:|---:|---:|
| frozen | (0, 0) | 1552 | 0.0236921685 | 1.791623 ms |
| vector | (24567, -16033) | 0 | 0.00000277758 | 3.069638 ms |
| diagonal trace | (24549, -16240) | 0 | 0.000000476922 | 3.067560 ms |
| raw error broadcast | (39625, 39625) | 5320 | 0.0811965524 | 2.094464 ms |
| common direction | (10926, 10926) | 1404 | 0.0214296030 | 3.087589 ms |

权重与原生损失均按 S 缩放；实数参考损失是在原生返回参数处用独立数学模型计算，**不是原生输出的未量化损失**。Q16 损失为零仍允许正的真实残差。完整向量在该任务中显著优于冻结与共同方向，但对角迹在固定 64 步预算下更接近最优：这说明完整梯度被正确实现，不说明它在每个有限预算上都胜过有偏近似。raw error 是负对照，不能仅靠击败它来证明方法先进。[E1、E2]

共同方向从相等初值只能保持 \(b_0=b_1\)，其在冻结训练目标上的最优实数损失大于 0.03。这为本任务二维信用与一个共同更新方向的可分离性提供了明确解释；不能外推为所有标量调制都无效。留出与训练共享教师及八步时长，验证的是同一线性族内序列泛化，不是新架构、长时外推或语义迁移。[E4]

### 6.4 资格、来源与成本的证据边界

本地另有 **294 次原生资格调用：255 个完整输出比较、37 个拒绝用例、2 个 reset 见证**。比较覆盖全部 112 输出字节和输入不变性，非法长度及后段非法行保持输出不变。这与 Core 准入和范围证明共同支持该 ABI 的有限验证范围，不是任意外部指针安全或通用机器精化定理。[E3]

云端记录经独立核对器重算全部 2,345 次输出，核对固定顺序、旋转 order、模式、步数、学习率、输入权重继承、history、summaries 与成本汇总，并实际读取 artifact、fixture、runner、driver 和云 source 字节。空 runs、自报减少次数、跳过训练、换臂/改学习率、伪造 summary 都不能仅凭自报 passed 通过。实际原生工件为 26,312 字节，摘要固定；执行回执记录 CPU runtime 成功、产物完整收回并确认释放。[E1–E3]

计时需要保留两种口径。表中 ABI 计时包括 ctypes 与计时开销，不包括宿主打包和独立 oracle；整个 campaign 记录的计时区间约为 CPU 0.357653 秒、墙钟 0.358604 秒，包含循环内宿主记录工作，但不代表 Colab 分配、加载、收集、释放的端到端时间。五臂得到相同观测和更新机会，冻结与原始误差模式省略 trace，实际指令量不相等。没有电量、计费和整 agent 成本测量，就不宣称这些成本优势。事后核对器能验证记录与算术、汇总和来源一致，不能独立成为远端执行或计时的硬件证明；远端发生过执行由单独的 Colab 回执支持。[E1–E3]

## 七、framework 怎样改造才真正支持分化

建议围绕三个接口边界逐步实施。第一，将具体 Sparse 配置提升为受限的异构 kernel/state 接口：每种实现声明输入和状态 schema、参数版本、可用数值范围、reset、更新与迁移规则，以及计算和存储预算。可以保留 Sparse 作为已知实现，新增实现先通过同一 owner 的准备、提交和恢复流程；不能允许任意 callback 绕过真实 inference-control。[S2、S5]

第二，把计算准备与持久提交分开。纯计算 worker 获得只读快照，返回绑定原 owner、预期前沿、真实模型输出和版本、不可由调用方自行构造的准备结果；宿主在当前准入和前沿重新检查后提交。超时或取消后仍继续运行的同步 worker，不应获得独立发布状态的能力。现有 opaque preparation、CAS 和 witness 可作为基础，而不必另建第二套 writer。[S5，E6]

第三，把状态结果接入真实决策，而非只交换摘要。canonical 路径需要在实际神经输出确定后，构造对应的同一份 scoring request、propensity、qualification 与 Decision evidence，再由现有 owner 完成认证。预先签好的旧 request 不能靠替换向量继续使用；后续 policy 或外部执行拒绝时，也要保留已经提交的神经操作回执。不同 owner 的提交不会因为一个进程 mutex 就自动构成跨系统原子事务。[S3、S5，E6]

运行内状态与跨运行 MEM 必须分开。同一已准入 run 的 A/B/C 操作可以继承 checkpoint；新 RunStart 需要明确选择可继承的记忆、原版本与迁移规则，不能复用固定 run_id 混过 scope 校验。episode reset 只处理快速状态与迹，冷重开读取原持久版本，factory reset 才可能清除学习参数；三者应有不同操作和回执。

资源接口还需要核对实际持有量。本轮发现 Credit 队列数量与 allocation 长度有界，但传入 Vec/String 可保留远大于有效内容的容量；现已在入队前深复制有效数据并收紧 allocations 容量，保持完整身份与签名字节。327 项 agentd 测试通过，6 项既有 ignored 保留；独立源码审阅确认 clone 未被改成可能复用旧容量的 clone_from。这个结论限于 Credit/HistoricalCredit 的入队载荷，不涵盖未 poll future、调用方副本、其他消息或整个进程 RSS。锁与磁盘等待的时间界仍需单独验收。[E9]

## 八、七类分化细胞的下一步 HIA 任务与验收

下面每项都区分数值实现、产品连接和行为收益。HIA 的作用是把需要原生执行的有界转移、trace、评分或更新落实到明确 ABI；它不能替代数据来源、外部服务和有权限的持久 owner。验收阈值应在新实验前冻结，依照任务质量与实际预算确定，不从最终留出结果倒推。

### PERC：让真实观测形成可消费的表征

下一项研究应回答：哪些变化属于噪声，哪些变化应触发表征适应？先选择一类真实输入，把 encoder、tokenizer、预处理、坐标、量化、缺失掩码和可用时间绑定到同一 feature receipt。HIA 实现有界投影、归一化或适配头，避免把宿主任意数组当作已获准的真实特征。[R02、R03，S4、S7]

验收包括非法和非有限输入拒绝、模型/来源版本替换拒绝、缺失模态与时间错位，以及真实评分实际消费输出。科学对照应保留强感知模型、共享 encoder 加小头、独立小头，提供相同可见信息并计算编码开销；在留出分布变化中报告质量、校准与失败率。仅生成一组数值特征或核对摘要不足以关闭 PERC 能力出口。

### MEM：将长期记忆和运行内状态拆开验证

先实现工作、事件与程序记忆的独立状态层：写入与检索有来源和版本，陈旧记录可修正或撤回，局部 replay 不必由一个串行总控统一执行。HIA 可承担有界读取评分、压缩状态或局部巩固更新，持久发布仍由原 owner 完成。慢状态与快速 trace 分开，使 episode reset 不会意外抹除知识。[R07、R08、R11]

验收要求丢弃原进程内存后仍能恢复、读取并使用原记录；关闭记忆、替换为精确检索、允许相同额外上下文三类对照应区分存储机制与信息增加的贡献。任务至少包含延迟回忆、纠错、过时知识更新与干扰，记录实际被消费的版本；保存成功率和检索命中率不能代替后续任务净收益。

### PRED：从两参数路径走向动作条件世界模型

本轮 v9 可作为最小可信数值基线。下一步在相同输入输出合同下加入动作条件、多步预测、显式 dt 和延迟标签，比较简单趋势、可训练线性/残差、GRU/SSM 与已有 HCSN 事件骨干。复用事件骨干时绑定完整 latent、dtype、chunk 与 scan profile；三状态 implicit、输入条件 renewal 和硬事件模型各需自己的 sensitivity/reset 推导，不能套用当前线性公式。[R12、R14，S6、S9]

HIA 验收先覆盖整个选定模型的前向、状态、损失与更新，再测长时稳定、多步误差、分布校准和外推。已有 bounded phase 可直接作为资格明确的子模块；事件骨干的矩阵、renewal scan、读出与参数加载仍需独立原生资格。后续把同一预测接给 CTRL，检验是否减少真实行动损失。只有预测更准但选择未改善，应报告为表征或模型进展，而非决策能力已经提高。[S11]

### CTRL：使目标、资源和局部调制形成可检验控制

先让已经提交的 MEM/PRED 输出真实改变合法候选的评分、propensity 或选择，保持原认证一致。HIA 可实现有界评分、有限前瞻、分区调制和预算分配；调度与取消仍由 runtime 执行。局部调制可比较全局标量、结构化向量与冻结条件，以数据判断是否需要更细分的信用和时标。[R04、R09]

验收包括资源竞争、突发负载、长短任务共存、节点失败及反馈振荡。记录等待、消息、所有候选和被拒更新的成本，而不只报告执行成功的分支。与固定策略、条件策略、相同预算的前瞻控制比较未来效用；若加更多 cell 只增加通信而无净收益，就不继续扩张该结构。局部 utility 的增长要由外部任务结果独立验证。

### VERIFY：将数值、运行事实和任务价值分别核验

VERIFY 应分成三类检查：算术和 ABI 正确性，状态/版本/效果契约一致性，任务收益的独立评价。前两类适合确定性 HIA/服务实现；第三类可使用评估模型，但需要固定数据、评分规则及校准。候选生成器不能同时改自己的通过标准、删掉失败尝试或把历史回执解释为新授权。[E2、E5]

验收以明确坏例为核心：空实验、缺轮次、错臂、错版本、错误汇总、未确认效果、旧授权重用均被对应检查拒绝；真正无害且合法的输入应仍被接受。每项检查必须声明它证明的对象：算术一致不能证明远端计时，进程成功退出不能证明任务完成，独立模型打分也不能代替真实外部结果。需保留未来任务托管与完整尝试分母。

### ACT：把行动与效果恢复接到真实系统

ACT 的 cell 输出应是有类型的行动提议，由现有宿主进行当前权限与资源准入；HIA 可以进行提议构造和局部决策，不能凭一个成功数值返回就宣告外部副作用发生。请求、原 operation、作用域、版本、终态与回执要一一绑定，不为学习路径增加第二个执行 owner。[S4、S5]

验收必须面对真实断连、超时、重复请求、部分成功和恢复查询。效果未知时先回读原操作，不能自动当作失败而新发一次；外部服务没有相应契约时，不承诺无条件 exactly-once。把操作完成与任务目标实现分开测，使用真实工具返回及独立 outcome。模拟 signer 与 fixture 可验证协议，但不等于真实服务质量验证。

### LEARN：从可信更新走向持续学习与元改进

下一条完整链应为真实 outcome、守恒 credit、参数/trace 归因、候选更新、独立比较、采用或拒绝、冷启动消费。credit 守恒只能说明账目一致，不能保证信用在统计或语义上正确；参数 delta 必须绑定实际 Parameters/Model/Policy payload、support 和 lineage，不能通过改 kind 标签伪装成已经部署。[E5，R04–R06]

HIA 扩展局部资格迹、参数块更新、多时标巩固与塑性监测，保留冻结、错误信用、对角/完整迹、共同方向和标准优化器对照。任务流同时测新任务速度、旧任务保持、前后向迁移与候选总成本。只有在这种普通学习已可靠之后，再允许生成学习机制的新版本，进入下一节交叉评估；开发人员手动改进学习代码后测试通过，应计为工程进展。

## 九、RSI 必须做 learner × parent 交叉评估

“新系统比旧系统得分高”可能来自更多知识、更好的初始模型、更长上下文或额外计算。为了识别递归改进，需要把被改进的系统 parent 与改进它的机制 learner 分开。设旧、新 parent 为 \(P_0,P_1\)，旧、新 learner 为 \(L_0,L_1\)，固定数据可见性、工具、任务与改进预算 B，测量

\[
\Delta_{ij}=\mathbb E_\tau\left[
J_\tau(L_j(P_i;B))-J_\tau(P_i)\right].
\]

| 学习机制 | 从旧 parent P₀ 开始 | 从新 parent P₁ 开始 |
|---|---|---|
| 旧 learner L₀ | Δ₀₀：普通改进基线 | Δ₁₀：更好起点上的旧机制 |
| 新 learner L₁ | Δ₀₁：交换 learner 的效应 | Δ₁₁：新起点与新机制组合 |

真正关心的是固定起点时 \(\Delta_{01}-\Delta_{00}\) 与 \(\Delta_{11}-\Delta_{10}\)，而不只是新系统对角项更高。如果新 learner 只在它自己的 parent 上表现好，应检查接口依赖、共同适配或特定任务过拟合；如果 parent 已接近任务上限，要报告可改善空间，不把较小增益直接解释为学习能力下降。必要时保留兼容适配器并将其成本和修改列为独立变量。

任务应分成开发、候选选择与最终未来评估，最终集合不能反复反馈给 learner。多代研究要记录完整谱系，包括失败、拒绝与回滚；比较旧任务保持、适应速度及不同 parent 上的收益分布。最低基线应包含同语义模型与工具的普通 agent、关闭记忆、冻结普通学习、替换时间内核，以及冻结元改进但保留普通学习。与已有自修改 agent 比较时，也要统一可访问数据与候选尝试预算。[R10、R15、R16]

采用标准应在运行前冻结：未来任务的收益及不确定性、保持能力约束、故障率和实际总成本共同达标，更新才进入持久版本。下一代冷启动应消费这个已采用版本，并真实产生下一次改进；仅保存新文件、在同一内存进程中继续训练，或从很多尝试挑一个最优结果，都不能单独完成这一证明。

有限结果能够支持“在这些任务分布、起点和预算下，新 learner 更会改进系统”。要向更强 RSI 主张推进，需要跨任务家族、多代、外推与独立复核逐步积累；不存在由一项凸优化证明或一个仿生名称直接跳到普适超越的推理。

## 十、计算资源与下一轮工作的具体顺序

本次 HeptaRuntime Colab 使用 CPU、无加速器，适合这个小型原生 ABI；执行记录已确认 collect 完成、产物收回，且 owner-bound release 的释放效果得到确认。后续仍优先通过 HeptaRuntime 使用 Colab 与 Kaggle，但按真实任务选择资源：小型数值证明、边界检查和 native 微基准用 CPU；语义编码、大批量状态训练和需要显存的任务再用 GPU。不能把未执行的 Kaggle 计划写成已有结果。[E3]

总成本应拆成编码、推理、状态读取、通信、候选生成/训练、全部独立评价、失败拒绝、存储与冷重开，并另记云端分配和收集。能源与金额没有实际测量时不作估算性优越主张。相同调用机会适合控制数据条件，相同实际资源才适合比较效率；两种实验都可以做，但必须分开解释。

接下来的实施顺序应由依赖关系决定。先完成真实普通入口的 owner/source/授权组合与 canonical 实际评分消费；随后让 MEM/PRED/LEARN 经原 writer 产生可恢复、可采用的真实任务更新；再扩展异构状态与完整选定 HCSN 的 HIA 后端；最后进行持续学习和 learner × parent 的多代交叉评估。每一步都以来源、实际输入输出、失败路径、成本和未来收益作为交付物。

当前应继续追踪的出口包括：默认产品调用链、真实结果和信用来源、跨运行记忆、参数采用与冷用、HCSN 全路径、语义知识来源、长期保持、递归层因果证据以及严格资源契约。本轮的全 HIA 两参数路径、Credit 接线和 next-use 验证分别缩小了其中的具体缺口；它们的价值在于把下一步依赖变得可测，而不是把尚未完成的全系统能力提前记为成功。

## 证据与固定源索引

### 本轮实得证据

以下路径相对于仓库根；它们在最终交付中由执行封面的 Git 身份统一绑定。未将尚未给出的最终提交写成可用远端链接。

- **E1**：`research/cell_system_review_20261227/native_temporal_credit/CAMPAIGN_COLAB.json.gz`。解压后的 JSON 为完整 2,345-call 记录、五臂 history、原始输出、计时与汇总；文件 SHA-256 为 `d0968fcc875ff09a112725746ef56659fac2ecbdb783cf19c3db6d84eac46097`。
- **E2**：同目录 `POST_AUDIT_COLAB.json`。独立整数 oracle 核对、固定计划、实际源字节回执及精确实数参考损失。
- **E3**：同目录 `QUALIFICATION_LOCAL.json` 与 `COLAB_EXECUTION.json`。294-call 有限资格及独立云执行/收集/释放回执。原生工件 SHA-256：`c69dc72430e2b78d3b2eb008f02d49b7e52ba60dd8c51d9fa5d4030fa3ec1fdf`。
- **E4**：`tools/cells/native_temporal_credit/CELL_V9_MATH_AND_PROTOCOL.md`、独立 `proof_checks.py` 与研究目录的 `cell_v9_fraction_checks.json`。协议、稳定性、量化与冻结二次目标证明。fixture SHA-256：`2cb6afb2f2fad5f3ad120f57f922a96d409412f8ab597959665c2f6038691534`。
- **E5**：本目录 `CREDIT_INDEPENDENT_REVIEW_ZH.md` 及 `CREDIT_REVIEW_SOURCE_MANIFEST.json`。12 个 Rust 候选文件的独立只读审查；原始工作文件位于 `cell_v9_independent/`。
- **E6**：本交付 `N1_STANDARD_VALIDATION.json`、`N1_TEST_RESULTS.xml`、`N1_FINAL_REVIEW.json`、`N1_FAILURE_HISTORY.json`、`CANONICAL_NEURAL_NEXT_USE_DESIGN_ZH.md`、`N1_ORDINARY_ENTRY_GAP_ZH.md` 与各自源码索引。完整 189 项通过，两个新真实 bridge 回归执行；默认 CLI 组合、canonical 实际采用及跨 run MEM 仍有不同出口。
- **E7**：本目录 `inventory/INVENTORY_16ec62.json`、`inventory/SOURCE_TREE_16ec62.json.gz` 与 `inventory/MAIN_DELTA_16ec62.json`。全树元数据、tree-object 重建和固定提交差异核验；这是对象/路径覆盖证据，不是全部文件语义审读的自报证明。

- **E8**：本目录 `HCSN_CURRENT_ARTIFACT_IDENTITY.json` 与 `artifact_identity/`。固定索引 18 个现存容器的逐文件新读核验，包含执行脚本、冻结输入、完整每文件结果与真实进程终态。

- **E9**：本交付 `CAPACITY_STANDARD_VALIDATION.json`、`CAPACITY_TEST_RESULTS.xml`、`CAPACITY_FINAL_REVIEW.json` 及 `P2_CAPACITY_STATIC_REVIEW_ZH.md`。真实有界队列回归、完整 327-pass 标准门、最终源和 Rust 1.96 克隆语义独立审查；首门 test-only 编译失败单列保留。

- **E10**：本目录 `READINESS_STANDARD_VALIDATION.json`、`READINESS_TEST_RESULTS.xml`、`READINESS_FINAL_REVIEW.json`。四文件改动来自前一轮候选，本轮严格按当前前像应用、重跑标准门并完成独立核对。
- **E11**：本目录 `CLOCK_STANDARD_VALIDATION.json`、`CLOCK_TEST_RESULTS.xml`、`CLOCK_FINAL_REVIEW.json` 与 `REVIEW_PLASTICITY_CLOCK_INDEPENDENT_ZH.md`。最终 333-pass 门及五项新回归；旧 caller now 不再控制准入，公共 API 保持源兼容。

- **E12**：本目录 `hcsn_qualification_v2/` 下的 `HCSN_V2_RETRIEVED_ORIGINALS.zip`、`REVIEW_HCSN_20BE_ERRATA_AND_V2_ZH.md` 与 `HCSN_20BE_REVIEW_SOURCE_INDEX.json`。ZIP 内含三份历史 JSON、两个原始 NPZ、13 份实得源码/协议、遗留 v1 清单及新的 `RETRIEVAL_MANIFEST.json`、`VERIFICATION.json`；185,125 字节，SHA-256 `895328cc732f8254f32b33de94cb30f13453a07bcb2168b0d3fca4f94f364b86`。只读取回完成于 2026-12-27 13:17:27 America/New_York，原件路径为 `/home/alex/hcsn_direct_c7da57679085/qualification_v2/`。该独立补审与取回记录形成于 E13 新测试之前，未取得历史单元测试或原监督进程日志。
- **E13**：本目录 `hcsn_qualification_v2/fresh_recording_tests/` 下的 `RESULT.json`、`tests.log`，以及 `hcsn_qualification_v2/recheck_failure_recording_tests.py`。本轮新增 12 项 CPU/NumPy helper 测试全部通过；源码身份固定于 `20be00585afe3f97c1dcabce32d63e714f314b15`，日志 SHA-256 `cccd885ceb644e43a8d5db44277c5a97e06356c23b4ab574c4d46e4bbf1e39f4`。这是本轮新执行，不是找回历史日志，也不是模型或 GPU 重跑。

### 固定 GitHub 源码与架构材料

- **S1**：[CellRoleV1，固定 52232ed](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-types/src/cell_role.rs)。
- **S2**：[Cell 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell_types.rs)与[实际 cell 转移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell.rs)，固定 52232ed。
- **S3**：[canonical 神经计算与 intuition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intelligence_product.rs)与[Agentd 状态入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/state.rs)，固定 52232ed。
- **S4**：[ordinary worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)与[真实 sequence provider 绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)，固定 52232ed。
- **S5**：[CellPopulation owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell_population.rs)、[私有 prepare/commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/runtime_prepared.rs)、[实际 feature bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)，固定 52232ed。
- **S6**：[HCSN foundation 架构，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/ARCHITECTURE.md)。
- **S7**：[HCSN 独立架构裁定，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md)。
- **S8**：[本轮原生数值源码目录，已回读的 f11e294](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f11e294f2c1e57fdf86b748b58d7053020370542/tools/cells/native_temporal_credit)。该身份对应数值实现与本地资格的已有提交，不代替后续云记录或最终 Rust 交付身份。
- **S9**：未合并分支固定 `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` 的 [HCSNStem 模型源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py)、[参数配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/config.py)与[冻结评价原始 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json)。本次均独立读取，未执行模型。
- **S10**：[未合并分支补审与架构纠正，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md)。历史训练、shared latent 与后续 residual 贡献的边界据该补审表述，不计为本次新实验。
- **S11**：[bounded native implicit phase 的原记录，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/hia_phase/README.md)。
- **S12**：[有界稀疏残差组件与资格，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/SPARSE_RESIDUAL_CANDIDATE.md)。
- **S13**：[预算感知控制读出的全部正负结果，固定 16ec62b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md)；[独立模拟环境与评价合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/research/hcsn_foundation_20261227/CELL_TASK_BENCHMARK.md)。

- **S14**：[全局开发方案中既有的 Cell/organ、Circuit、NDU 与分层验收目标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/docs/DEVELOPMENT.md)。本报告给出该方案下的审计与具体实现建议，不建立第二套全局开发权威。

- **S15**：[直接赋权事件骨干的设计、构造及证据边界，固定 19483cd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md)；[构造资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/CONSTRUCTION_QUALIFICATION.json)；[解析赋值构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/tools/hcsn/direct_stem_20261227/program.py)；[严格装载消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/tools/hcsn/direct_stem_20261227/consumer.py)。
- **S16**：[全尺寸外部资格进程成本，固定 19483cd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/full_scale_execution.json)；[0.1B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.1B_cuda.json)；[0.5B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.5B_cuda.json)；[1B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/1B_cuda.json)。三档为同一冻结有限输入合同的数值资格，并非独立任务效果样本。

- **S17**：[冻结 v1 勘误，固定 20be0058](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/research/hcsn_foundation_20261227/DIRECT_STEM_QUALIFICATION_V1_ERRATA.md)；[独立功能回执审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md)。原三档执行源码仍为 [v1 @9f307033](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualify.py)。
- **S18**：[V2 实现与说明，固定 20be0058](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/research/hcsn_foundation_20261227/direct_stem/FAILURE_RECORDING_V2.md)；[实际 V2 qualifier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/tools/hcsn/direct_stem_20261227/qualify.py)；[失败记录器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/tools/hcsn/direct_stem_20261227/failure_recording.py)；[12 项故障测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20be00585afe3f97c1dcabce32d63e714f314b15/tools/hcsn/direct_stem_20261227/test_failure_recording.py)。历史模型运行原件见 E12；本轮 helper 测试见 E13，不只凭说明稿认定通过。

### 一手研究来源

本次沿用已核对的一手摘要、正文片段、会议原文及作者机构材料；并未宣称逐篇核验全部补充实验或完成复现。正式日未取得的会议论文保留到年份；R16 保留预印本身份。

- **R01**：[Continuous cell-type diversification in mouse visual cortex development](https://www.nature.com/articles/s41586-025-09644-1)，Nature，2025-11-05。
- **R02**：[A multimodal approach for visualizing and identifying electrophysiological cell types in vivo](https://www.nature.com/articles/s41467-026-71331-0)，Nature Communications，Published 2026-04-15；页面另列 Version of record 2026-06-12。
- **R03**：[Functional connectomics reveals general wiring rule in mouse visual cortex](https://www.nature.com/articles/s41586-025-08840-3)，Nature，2025-04-09。
- **R04**：[Vectorized instructive signals in cortical dendrites](https://www.nature.com/articles/s41586-026-10190-7)，Nature，2026-02-25。
- **R05**：[Rapid neocortical network changes via dendritic plateau-induced plasticity](https://www.nature.com/articles/s41586-026-11435-1)，Nature，2026-12-23。
- **R06**：[Dendritic plateau potentials drive rapid plasticity and learning in the neocortex](https://www.nature.com/articles/s41586-026-11327-4)，Nature，2026-12-23。
- **R07**：[Replay of procedural memory is independent of the hippocampus](https://www.nature.com/articles/s41593-026-02362-5)，Nature Neuroscience，2026-07-23。
- **R08**：[The astrocytic ensemble acts as a multiday trace to stabilize memory](https://www.nature.com/articles/s41586-025-09619-2)，Nature，2025-10-15。
- **R09**：[Topographic structure and function of locus coeruleus noradrenaline neurons](https://www.nature.com/articles/s41586-026-11026-0)，Nature，2026-09-16。
- **R10**：[Loss of plasticity in deep continual learning](https://www.nature.com/articles/s41586-024-07711-7)，Nature，2024-08-21。
- **R11**：[Nested Learning: The Illusion of Deep Learning Architectures](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html)，NeurIPS 2025 正式论文集。
- **R12**：[Continuous Thought Machines](https://proceedings.neurips.cc/paper_files/paper/2025/hash/1f1628d502c62ef3725fb3b0b8eb4219-Abstract-Conference.html)，NeurIPS 2025 正式论文集。
- **R13**：[Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse](https://www.nature.com/articles/s41467-026-79645-9)，Nature Communications，2026-12-18。
- **R14**：[Mastering diverse control tasks through world models](https://www.nature.com/articles/s41586-025-08744-2)，Nature，2025-04-02。
- **R15**：[Darwin Gödel Machine 正式会议 PDF](https://openreview.net/pdf?id=pUpzQZTvGY)，标注 ICLR 2026；[原始预印本](https://arxiv.org/abs/2505.22954)始于 2025-05-29；[作者机构说明](https://sakana.ai/dgm/)发布于 2025-05-30。
- **R16**：[PAST-Bench: Benchmarking the Foundations of Recursive Self-Improvement in Personal Agents](https://arxiv.org/abs/2608.04003)，2026-08-04 预印本；本次未核实正式发表。

