# Hepta 的 Cell 架构、HIA 实施边界与 RSI 验收

**文档性质：基于固定源码和已收回实验的实施设计。本文提出的接口、联合采用与 RSI 实验尚未因此实现。**

审计基准为主线 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`；七类研究源码固定为 `962e8614fc5e94861a31db8925b08f995adb5cf6`。新增实验以本轮审计目录内各自的 source/protocol/result manifest 为准，不能将研究分支、主线和新增研究包视为同一个已经接通的运行版本。[R0][R1][R2]

## 1. 架构结论与当前证据

Hepta 适合继续发展为有状态、共享表示、稀疏激活、分层学习的 cell system。最合理的下一步是保留已建立的 owner、generation、journal、receipt、evaluator、session 主干，重整实际计算与学习之间的六个接口边界。现有证据不足以支持推倒框架，也不足以声称七类 cell 已形成能力完备的仿生系统、实现真正 RSI，或全面超越其他 agent 架构。[R0][R1]

建议采用 **一个共同 Cell 契约、两类可训练计算模板、七个功能职责、若干正交 traits**。四个数量必须分开：功能职责数、可训练模板数、实际参数共享组数、运行实例数。枚举七个名字不等于训练出七种能力；把七个对象合并成共享条件参数库，也不自动损失能力。本轮分化布局对照恰好得到 shared-bank 与 routed-head 的参数及预测逐位相同，故保持 `HOLD / NoUpdate`。[R1]

当前最有价值的正证据，是 MEM/PRED 的真实数值更新、候选评价、Python owner 采用及新进程消费已经可以复现；它尚不是主线原生 daemon 的联合采用，也没有真实任务全成本净收益。本轮 HIA 算术得到有限测试域一致性，并完成一次明确改善自身基线、仍显著慢于 Rust 的优化；动作效用实验则给出一个应保留的负结果：本次 plain IPS＋L2 配置弱于 ridge 强对照，未获得采用资格。这三类结果分别约束架构可运行性、数值实现和学习有效性，不能相互代替。[R1][R9][R10][R11]

## 2. 一个契约、两个模板、七个职责、正交 traits

### 2.1 共同 Cell 契约定义什么

共同契约负责标识和约束一次可恢复的计算：cell 身份、角色与 lineage、scope、参数 bundle、状态 schema、输入输出端口、资源上限、更新范围、证据来源、回退行为，以及状态前后继与执行回执。它不要求所有 cell 都是一份神经网络，也不把模型输出转换为执行外部效果的权限。主线已经存在这些要素的类型与 owner 实现，但 `CellDefinitionV2`/十一种 `CellRoleV1` 与实际 V1 执行路径的接线仍需显式完成，不能把类型定义当成生产调用链。[R3][R4][R5][R12]

迁移应增加版本化的 execution binding，把角色合同绑定到实际 owner、数值 ABI、已准入 bundle 和调用端口，而不是直接令历史读取契约承担运行含义。尤其是 definition 与 capability profile 的两个 `objective_digest` 已分别进入摘要，合法历史样例允许不同值；应先定义二者关系和新版本的校验规则，不能静默添加相等要求而破坏原有有效域。[R12]

### 2.2 两类可训练模板的准确范围

| 模板或组件族 | 当前研究分支允许的职责 | 当前 kernel / 更新范围 | 下一步的约束 |
|---|---|---|---|
| `shared_semantic` | PERC、MEM、VERIFY | `shared_head`；`frozen` 或 `heads` | 显式绑定共享表示的真实提供者、版本、缓存和成本；private head 不能被写成完整文本或图像生成器 |
| `stateful_temporal` | PRED、CTRL、ACT | `gru`、`diag_ssm`；`frozen` 或 `kernel_and_heads` | 区分参数、每个 run 的 hidden state、时间语义及恢复；GRU 默认仍是事件更新 recurrence |
| 确定性组件族 | 七职责均可使用 | `retrieval`、`rule_verifier`、`numerical`、`tool_wrapper`；`frozen` | 保留可审计检索、规则、数值和宿主工具调用；LEARN 当前属于此类 |

表中是 `population.py` 的实际准入范围，不是建议中的全部未来模型。`cfc.py` 的存在不意味着 CfC 已准入；当前兼容表没有 CfC，且该实现尚缺官方实现直接 parity 等验证。HCSN 也明确处于准入 registry 之外，不能作为本阶段依赖或既得能力。[R2]

### 2.3 七个职责不是七种生物细胞类型

七个职责仍为 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN**。十一种 `CellRoleV1` 是更细的语义接口分类；HNMF 的七类记忆 population、七个规范 owner port 又属于其他层级，不能建立一一对应关系。[R1][R3]

生物 atlas 的多层分类远多于七类，也受分析粒度和状态影响。神经调质研究进一步提示，同一身份的功能状态可以变化。因此，七个职责适合作为工程起点；是否继续拆分应由损失冲突、时间尺度、负迁移、状态隔离和权限边界决定，不由“更像某类细胞”的命名决定。[P1][P2] 从这些研究导出的设计建议，是把下列 traits 与 lineage 分开：

- **时间 trait：** 快速事件状态、较慢的经验整合、跨 session 持久记忆，以及真实时间间隔。
- **可塑性 trait：** 冻结、head 更新、kernel＋head 更新、候选产生节奏与预算；准入可塑槽位与真实优化器执行记录分别计数。
- **状态与计算 trait：** hidden-state schema、局部 compartment、通信拓扑、激活条件、共享表示组、缓存与持久等级。
- **调制 trait：** 在预定范围内改变增益、学习率或路由偏好；不可借调制改变 authority、输入 provenance 或 evaluator 独立性。

这些 traits 是待检验的建模自由度，不是照搬生物机制后的收益保证。持续学习中的低使用率单元重置、特征谱与可塑性研究，可以提供更新候选和诊断量；必须同时检查旧能力、未来适应和成本。局部稳态满足有界性也不能推出全电路功能改善。[P3][P4][P5]

### 2.4 7–128 与可塑 2/3 的含义

现有研究合同要求 7–128 个逻辑实例、保留所有七个 lineage，默认最多 2 个可塑实例，可显式设置为 0–3。它们是当前实现的容量、资源和验收边界，**不是生物规律、最优规模或 RSI 理论常数**。同一 lineage 的多个可塑实例分别占槽；run partition 不额外消耗逻辑槽位。扩大范围必须另行验证资源、调度、恢复和效用，不能以“128 内能构造配置”推断“128 个细胞已有效协作”。[R2]

## 3. 保留的主干与需要重构的六个边界

### 3.1 保留已有所有权和恢复主干

主线 owner 已区分 admission、dispatch、commit 和结果不确定后的 readback；同一操作重放不能授权再次 dispatch。journal 结合独立 durable anchor 保护恢复边界，回放计算状态而不重做模型推理或外部效果。更新接口产生有界候选而不授予发布权限。独立评价绑定 owner、run、候选集合、authority epoch 和签名身份。应在这些基础上接通 cell circuit，避免为每个“生物组织”重新实现一套状态和效应系统。[R4][R5][R6][R7]

四种版本或所有权概念必须继续区分：参数 bundle generation；adopt/rollback 也递增的逻辑 epoch；持久状态 writer epoch/lease；同宿主 runtime-service generation fence。它们不能互作凭证。现有 runtime-service replacement 要求精确 predecessor 和 retirement acknowledgment，但其自身不负责状态迁移、durable recovery、模型选择或外部效应授权。[R2][R6]

当前研究分支与主线显著分叉。移植单位应是带数据格式、调用方、owner、恢复和验收的最小完整切片，不应整分支覆盖主线。每个切片都必须给出普通 caller 如何抵达新实现，以及 successor 如何被下一次真实任务消费。[R1]

### 3.2 六个边界的目标接口

以下接口名表达设计意图，不声称仓库已存在同名类型。

| 边界 | 必须显式包含的对象 | 验收不变量与实施重点 |
|---|---|---|
| **Stem** | 表示提供者、artifact digest、kernel kind、数值 ABI、输入/输出 schema、可训练 mask、更新规则版本 | 共享 stem 只计算一次时，缓存键必须绑定模型和输入版本；更换 stem 不得继续消费旧 hidden state 或旧特征而无迁移证据；先提供冻结参考实现，再资格化 HIA |
| **Cell state** | scope、参数版本、hidden state、源时钟、输入 frontier、必要的 eligibility trace、随机源状态和 checkpoint | 参数与 run 状态分别拥有；恢复必须同时恢复时钟与状态；同时刻事件、缺失输入和超长间隔有明确语义；训练恢复和 serving 恢复是不同路径 |
| **Circuit snapshot** | 所有 cell/bundle 的不可变 manifest、共享参数组、拓扑、路由配置、schema、源 frontier 与总预算 | 一次决策绑定一份完整 snapshot；评价与采用的是同一个组合；首版停止准入并完成旧会话/状态交接，再为后继会话固定新版本；并发多版本和跨 owner 联合采用另行实现 |
| **Observation** | 实际输入、实际动作、真实反馈、来源与版本、反馈可用时间、行为概率/支持域、延迟/缺失标志、成本及操作身份 | 只收入已经可用的反馈；缺失不填成成功或零损失；不把预测的未选动作回报冒充观察；离线估计的支持条件由日志生成合同保证 |
| **Candidate** | 基础 snapshot、变更清单、参数/结构 patch、不可变 artifact、训练数据摘要、全程资源回执、预定评价协议 | 只能提出许可范围内的后继；不能自行扩大 mask、权限、评价集或预算；`NoUpdate` 是合法结果；失败候选也进入搜索成本账本 |
| **Acceptance** | 候选冻结记录、独立评价结果、选择理由、完整 snapshot 的发布条件、CAS predecessor、回滚记录 | 学习器和 VERIFY 不自授准入；通过数值测试不等于通过效用；评价 eligible 不等于已经采用；采用与下一次消费均须有 owner 回执 |

Observation 中时间字段尤其需要固定：当前 stem 合同使用 observation availability time，来自带 owner/clock-domain/boot-id 的源相对整数微秒时钟；它不能替代奖励实际发生时间，也不能把 elapsed time 改成事件个数。缺失值、observed mask、elapsed seconds 是明确输入。GRU 的事件更新不是连续时间流，零间隔也不保证状态恒等。[R2]

下面是首个完整链的**目标拓扑**。独立 EVAL/owner 是主干服务，不增加第八个可训练 lineage；VERIFY 的评分仍只是模型建议。[R2][R7]

```mermaid
flowchart TD
    P["PERC：固定表示"] --> M["MEM：检索与关联"]
    P --> D["PRED：条件结果预测"]
    M --> D
    M --> C["CTRL：效用决策"]
    D --> C
    V["VERIFY：约束与置信评估"] --> C
    C --> A["ACT：宿主许可动作"]
    A --> O["Observation：实际反馈与成本"]
    O --> L["LEARN：冻结候选与证据"]
    L --> E["独立 EVAL 与 snapshot owner"]
    E --> S["已采用 circuit snapshot"]
    S --> M
    S --> D
    S --> C
```

## 4. 七职责的具体 HIA 路线与联合验收

HIA 的合理迁移单位是拥有明确输入、状态和数值语义的 kernel。授权、工具宿主、事务、签名和独立评价仍由相应 owner 承担。先证明同一个计算与参考实现一致，再比较目标机的成本和任务收益。表中列出的是实现方向；本轮已资格化的 Q24 更新和 CellHead 数值核，也尚未构成完整 HIA serving 路径。[R2][R9]

| 职责 | 建议的首个 HIA 实现 | 单职责需要验证什么 | 放入完整电路后必须验证什么 |
|---|---|---|---|
| **PERC** | 固定输入规范化、mask 处理、共享特征投影及小型 head；真实基础模型通过固定版本接口提供表示 | 缺失值、形状、数值范围、缓存失效与 reference parity；共享调用和成本可追踪 | 训练/评价/实际使用消费同源表示；不得因未来信息或缓存串 run 而改善指标 |
| **MEM** | bounded 检索候选评分、关联/ranking head、可选门控写入评分；记忆存储仍由 memory owner 持有 | 检索一致性、候选覆盖、旧内容保留、训练用源版本；比较强检索与 no-update 基线 | 恢复后新 session 真正使用采用后的记忆/参数；对后续选择和任务回报有增益，而非仅 cue NLL 降低 |
| **PRED** | 现有 GRU 或已准入 diagonal recurrence 的 step/readout；随后再移植梯度和优化器 | 序列、缺失、时间、state checkpoint、梯度和优化器状态一致；校准与条件误差 | 预测变化改善实际决策或提供可信不确定性；不能用总体 MSE 代替动作排序和未来任务收益 |
| **CTRL** | 从统一候选特征到 bounded logits/value 的 head、约束后的策略和成本计算；先固定策略再验证可塑版本 | 合法动作集合、归一化、支持域、真实 propensity、决策边界；训练目标与策略抽样一致 | 相同信息下胜过 no-update 与强回归/策略基线；把探索、训练和失败动作成本纳入完整效用 |
| **VERIFY** | 确定性规则核加校准风险 head；明确区分 hard rule、建议分数与 abstention | 规则覆盖、误拒/漏检、阈值冻结、校准和异常输入；无权限提升 | 降低实际错误且避免无谓阻塞；与 CTRL/ACT 一起评价成功率、代价和完成时间；不能取代独立 EVAL |
| **ACT** | bounded skill recurrence、动作参数生成和序列化检查；真实效果通过既有 host tool owner | 参数合同、状态恢复、同操作 readback、超时与重复调用边界；模型输出只作为 proposal | 正常 caller 的真实结果、终态回执、失败恢复与不重复 effect；模拟成功不能替代工具执行证据 |
| **LEARN** | 当前先保留确定性调度/训练编排；对已选定算法逐步移植梯度、优化器和局部更新核 | 冻结数据、可训练 mask、预算、真实 step/cost 回执、候选复现；允许明确 NoUpdate | 产生的后继被独立选择并在未来任务使用；以后若学习更新器自身，再进入 meta-improver 对照 |

神经科学证据在这里给出的是待检验机制：MEM 的慢整合/快速检索、PRED 的多时间尺度误差补偿、CTRL 的状态依赖调制、LEARN 的可塑性保持和局部信用。不能据此断言某个同名软件模块已复现海马、基底节或特定神经元。与细胞级局部计算有关的 NCA 结果也只支持在指定任务和训练方法上的可行性；它不提供七职责的必然性或通用 RSI 保证。[P2][P3][P6][P7]

### 4.1 HIA 现状如何进入计划

本轮 Q24 子核保留两次独立 ties-to-even 舍入、局部 clamp 和最后的 L1 趋零缩放；2,235 个有效样本与 39 个非法样本分别支持有限样本上的输出一致和拒绝且不写入。输入界的静态证明、独立有理数 oracle 与原 Rust helper 对照共同提供了可审查基线，但它们没有执行完整的历史聚合、owner 和生产 caller。[R9]

后续固定八字节读写展开在同一 corpus 上通过，并在预定原生计时协议中使 HIA 自身改善 2.32–4.17 倍；候选仍耗用 Rust 时间的 11.79–18.91 倍，且代码和 helper 栈帧变大。这是有限主机上的性能结果，不能宣传为 HIA 相对 Rust 加速，更不能外推为训练或 agent 加速。接下来应分别定位主循环状态搬移、重复 header 读取、内部调用封送等成本，再决定是否值得增加编译器优化；新 compiler 或新内存 primitive 必须有自己的资格化边界。[R10]

### 4.2 后续实际增量

[完整宽度 CellHead](hia_head/RESULTS.zh-CN.md)已经通过 558 项原生资格，包含 104 项
拒绝不写和历史 64D 训练头回归；原运行丢失的原始文件通过事前登记的同源环境
复现获得可复核证据，两个运行身份分开保留。它扩展 G0 的数值范围，不构成 G2
的 owner 接入或 G1 的效用改善。

[舍入强度削减](hia_rounding/RESULTS.zh-CN.md)消除了 rounded 的三处 IDIV，保持
原 2,274 项有限资格；整体时延仍有负向配置和明显波动。下一步应以完整运行的
成本分布决定优化重点，不能将指令消除等同于 agent 提速。

持续采用还需要[跨轮误差与净效用规则](SEQUENTIAL_NET_UTILITY_PROOF.zh-CN.md)：
按总预算分配各轮错误额度，使用选择后的条件期望和完整成本上界。该数学条件
尚未因此接入 native selector；它不替代源数据、状态或独立评价的实际实现。

## 5. 第一条完整链：MEM/PRED/CTRL 联合真实收益

### 5.1 为什么先做联合链

当前可复现的 MEM/PRED 更新证明了候选生命周期，但原研究已有 selected-only 更新降低 MSE、DEV 选择错误却由 2/12 增至 4/12 的反例；普通同 mask SVD 同样没有解决。因此，下一目标应是：**同一份 circuit snapshot 上，MEM 提供的信息、PRED 的条件估计和 CTRL 的选择共同提高未来任务全成本效用，并能由正常 owner 采用与恢复。** 仅提高某个 head 的训练分数不再满足这一目标。[R1] 后续对原始 35 份证据和 104 份冻结源码的审计已定位其机制：numeric 修好两题，sequence/text 新增四错，聚合 MSE 被 numeric 的校准收益拉低；冻结 gap 还含候选交换后不变的公共偏移。按当前线性表示强制 gap 反对称后只剩 A·δ，严格正确排列两个旧 numeric 例子需要互相矛盾的 A 符号。这些事实解释了为何还需更充分的共享候选表示；没有在旧 DEV 上拟合修复。[R15]

第一轮可以冻结 PERC、VERIFY、ACT、LEARN 和 CTRL 的策略规则，只允许 MEM/PRED 两个实例可塑，检验它们是否在既定决策规则下带来真实收益。后续另立协议开放 CTRL 的可塑性，保持不超过当前显式 3 槽限制；不能边看评价结果边改变可塑范围。[R2]

### 5.2 最小、可辨因的实验矩阵

共同起点、相同可用信息、相同未来任务分布和完整预算下，至少保留：no-change、只更新 MEM、只更新 PRED、MEM＋PRED 联合更新，以及单独登记的 MEM＋PRED＋CTRL 候选。比较包含强检索/回归基线，而非只与弱 uniform 或随机策略比较。每个候选冻结完整 snapshot 和评价协议，再进入未暴露的评价 session。已经暴露的 12 个 DEV 任务可以用于机制重放和定位，不能再称为独立确认。[R1][R11]

必须保留端到端证据：实际任务输入和源版本、动作前真实日志、工具或环境的实际反馈、观察可用时间、训练候选、独立评价、采用回执、下一 session 的 successor 消费以及旧能力结果。模型生成的未选动作预测不能填补 missing counterfactual。若原日志行为是确定性的，缺少支持的替代动作不能仅靠换估计器得到识别；应在允许的动作范围内预先安排真实探索，或限制策略只在有支持部分变化。[P8][P9][P10]

### 5.3 决策目标与下一份方法协议

PRED 的条件误差与 CTRL 的实际效用是两个目标。对于具有真实行为概率、支持域和 chosen outcome 的日志，可研究 IPS、DR 或相对于基线受限的改进；DR 的回报模型只是估计组件，不能把其预测包装成真实反馈。多步工具任务还要处理序列依赖和状态分布变化，本轮单步 contextual-bandit 界不能直接移用。[P8][P9][P10]

本轮冻结后在 Kaggle 收回的 36-case 诊断应改变方法选择：在可用线性信息环境，plain IPS＋L2 动作净回报 0.550785，而 ridge 为 0.678175；对 uniform 的预登记正下界分别为 0/12 与 12/12。XOR 与隐藏必要信息环境都没有通过下界。这不证明 IPS 一般无效，但足以拒绝当前配置取代强对照。72 个正式比较是两类候选分别对 uniform，而不是 IPS 对 ridge 的显著性检验；这些回报还没有扣训练、探索和筛选成本。[R11]

这一设计已落实为 R2 表示消融：源码与协议在 `cfc3613c71ad22729ae444e0860fa256edb8fb02` 冻结，采用十二个新种子，固定 ridge、可拟合容量、策略温度和正则，仅比较原始表示、可见交互项与无关交互项；已完成独立静态复核。[R13] 随后真实 Kaggle 结果显示，XOR 的 interaction−raw 12/12 正下界，query 动作净回报由 0.485323 到 0.722241；无关交互没有通过同一界，hidden 条件也没有正下界。该结果只支持这项手工表示干预，未修复旧 DEV，也未形成自动 stem 发现或全成本收益。[R14] 先问“缺表示还是缺信用/优化”，再研究局部更新规则。隐藏必要变量的环境要求新增真实可观察信息或接受不可识别限制；增加 cell 数或更新次数本身不会产生该信息。此阶段允许得到可信负结论，不以持续产生候选替代有效进展。[R11]

### 5.4 联合采用必须有自己的协议

如果 MEM/PRED/CTRL 分别评价、分别采用，线上可能出现从未共同评价过的组合。先持久化所有不可变候选 artifact，准备完整 circuit manifest，由组合 owner 核验依赖、源 frontier 和资格结果。源码续审表明，当前 canonical freshness 要求 owner current binding 精确一致，Cell journal header 固定原定义，产品 owner 还有不可变配置 pin；这些机制不能直接支持更新 owner 后让旧会话继续运行。首版应停止新准入、完成或明确终结旧会话，交接或按协议重置状态，在 `start_canonical_intelligence` 的 `provider.build` 之前固定完整新 manifest，再开放后继 generation。活动选择/交接需要持久记录及恢复，不能由内存 CAS 替代。[R16]

后续若实现并发热切换，才加入多版本会话租约、active-manifest durable CAS、旧版本引用保留和状态迁移：在途 session 继续消费旧 manifest，新 session 绑定新 manifest。失败在发布前保持旧 snapshot，发布后通过回执与 manifest readback 处理不确定结果。这是后续设计目标，尚非现有主线保证。[R16]

这个设计需要明确 crash points、retirement、引用生命周期、状态重置/迁移和资源占用；多个独立 journal 或 generation fence 并不会自动提供跨 owner 原子性。不能先修改若干 cell 的活动指针，再用一个最终标志掩盖中间混合版本。若当前系统暂时不能实现联合发布，应让候选停留在研究状态，并把“联合采用”保留为未闭合 blocker。[R4][R5][R6]

### 5.5 先接通真实输出，再接学习采用

对正常 ObjectiveStart 链的源码续审发现：`AgentdIntelligenceOwnerInputsV1` 预先装入相互独立的 neural 和 intuition 请求；实际神经端口执行 `sparse_tick` 并返回 checkpoint 摘要，策略端口使用原 `intuition_request`。阶段回执的 predecessor 摘要能证明执行顺序，不能证明新 MEM/PRED 输出进入 CTRL 的评分。因此，接入必须同时改变真实数据依赖，并保证现有 intuition owner 认证的候选、分数、校准、模型绑定和 propensity 与 canonical 决策完全相同。[R16]

源码也有实际 shared-terminal 的冻结、拟合、发布、加载和预测，且 daemon 可在 bootstrap 配置存在时启动该服务；需要补普通调度和通用 Cell learner，而非另造一套无来源的训练账本。重型训练应在锁内冻结合法数据、锁外计算、提交前复核；不能把现有窄表格同步拟合直接扩大成持 learning writer 锁的长训练。N1–N6 分别是正常 composition、Cell 执行/数据依赖、观察/冻结数据、真实有界 learner、整回路评价/选择、完整快照采用。首个切片冻结拓扑和 CTRL 参数，只学习 MEM/PRED 两个实例，但 CTRL 必须实际消费二者的输出并接受联合收益评价。[R16]

`SparseCheckpoint` 尚不是研究 GRU/diag-SSM 隐状态及优化器状态的 native codec。若首版使用有状态 temporal stem，版本化状态格式和恢复是依赖；若先采用现有 sparse/stateless 路径，就如实收窄能力。不能用职责名字、digest 或单 Cell journal 代替这些实现。[R16]

## 6. 可计算性、并行效率与成本模型

### 6.1 有限 cell 图为什么仍可由普通程序模拟

考虑一个有限 cell 图。每个 cell 的参数、状态、消息和结构描述使用有限编码；每次事件的计算、路由、结构变更和调度规则可计算。将全局状态编码为各 cell 状态、消息队列、拓扑、版本、调度位置、资源计数和必要的随机源状态的元组。

给定相同的初始状态、外部输入流、调度选择和随机数流，普通程序可以逐事件执行相同转移。初始编码与原系统相同；若第 k 个事件前状态相同，程序读取同一事件及输入，执行同一可计算转移，便得到相同输出、队列和后继状态；据此归纳，任意有限事件前缀的可观察轨迹相同。有限、可计算的 split/merge/retire 只需加入转移规则。异步系统则固定或模拟相同 interleaving；不能省略可能影响结果的调度信息。

这项论证只否定“把程序叫作 cell 就获得新的可计算性”。它不否定结构先验、局部通信、稀疏激活、并行硬件、故障隔离或学习动力学带来的效率与泛化优势，也不证明模拟与原实现的时间、能耗或内存相等。若系统调用外部模型或真实环境，模拟器必须使用同一接口/输入流；论证没有凭空重建环境或提供 oracle。无限精度、不可计算转移不在工程假设内。NCA 可以作为具有局部结构先验的算法证据来研究，而不必引入新的可计算性主张。[P7]

### 6.2 单步成本与总预算

先选定可加总的工作量或统一成本单位，再记录：

\[
C_{\mathrm{step}} = C_{\mathrm{stem}} + C_{\mathrm{route}} + C_{\mathrm{comm}} + \sum_{i\in A_t} C_{\mathrm{kernel},i} + C_{\mathrm{persistence}}.
\]

共享 stem 的真实调用只计一次，额外 cache 构建/失效和复制仍入账；`A_t` 是实际激活集合，不能以总人口代替，也不能只报告 active head 的 FLOPs 而忽略基础模型。持久化包含必要日志、摘要、checkpoint 和提交。多个逻辑 cell 可以批处理，未必每个都需要独立进程。[R2][R4][R5]

并行 wall latency 应按依赖关键路径和排队测量，不能机械等于上述总工作量之和。建议同时保留 CPU/GPU 时间、token、内存峰值、通信字节、存储写入和真实时间，避免未经声明的单位换算。若定义净效用，应提前声明任务回报与成本的换算、风险惩罚及摊销周期。

完整预算 B 还包括探索、候选生成、超参数搜索、训练、失败尝试、独立评价、状态转换和恢复。继承的 pretrained stem、数据和工具能力要在对照中相同，或把新增资源明确列为干预。将数小时工具准备排除出单个 kernel timing 可以有测量理由，但在全系统成本中不能因此消失。研究所耗 20 小时与获得 20 小时有效学习不是同一指标；任务完成依赖实测收益和可复现证据，不依赖人为延长运行。[R10][R11]

## 7. 如何检验“分化”确实有用

分化实验必须控制四类自由度：**同可用信息、同总/可训练容量、同激活计算预算、同搜索与评价预算**。共享与分化都应拿到相同的输入、数据、外部模型、可用标签/propensity 和任务划分；对每一方记录总参数、激活参数、训练参数、共享参数及状态容量。若某种结构需要不同计算预算，则应比较效用—成本曲线，而不伪装成完全相同预算。[R1][P3][P4]

| 对照或候选 | 需要回答的具体问题 |
|---|---|
| **Homogeneous** | 在相同资源内，所有任务使用同类计算与共同更新规则时表现如何？保留职责标签但同质计算，可避免把接口数量误当分化能力 |
| **Shared** | 相同条件信息下，共享参数库或共享 stem＋head 是否已经表示了同样的函数？本轮 bit-identical 对照应作为必须保留的零差异基准 |
| **No-change** | 训练、探索、迁移和额外通信扣费后，保持原系统是否更好？ |
| **Split** | 是否确有持续负迁移、互不兼容的表示/损失、时间尺度或隔离要求？分配相同总容量后是否仍有收益？ |
| **Merge** | 合并是否降低成本且保持功能？共享状态是否引入干扰或来源混淆？ |
| **Retire** | 低边际价值实例能否安全退出？依赖、checkpoint、历史回执和在途 session 是否仍可解释与恢复？ |

结构候选应与参数候选一起冻结、独立评价，并允许结构复杂度下降。不能只开放 split，而不给 merge、retire、no-change 同等资格；否则搜索方向事先排除了更简单的解释。

当前 7-lineage 合同不允许直接降到一个逻辑 cell。可以先用同一模板、同一参数库承载七个逻辑职责，研究“是否需要独立计算/参数”；若要比较真正少于七个逻辑 cell 的系统，应建立明确版本的研究合同和适配器，另行验证 owner/恢复，不应绕过当前 population 校验。[R2]

## 8. RSI 应检验改进器的后续收益

### 8.1 共同起点的操作性定义

将 solver 记为 S，改进器记为 I，其后代改进器记为 I′。固定同一个未来任务分布 D、同一个适应数据可用性合同 E，以及同一个完整总预算 B，从共同 solver 出发分别产生：

\[
S_I = I(S;E,B),\qquad S_{I'}=I'(S;E,B).
\]

主要比较量为：

\[
\Delta_{\mathrm{improver}} =
\mathbb{E}_{x\sim D}[U(S_{I'},x)]-
\mathbb{E}_{x\sim D}[U(S_I,x)].
\]

亦可同时报告两者相对 S 的改善与达到固定质量所需成本。因为起点相同，较好的后代 solver 不能仅来自继承了更强的初始 solver。固定基础模型、工具权限、可用数据和硬件配额；若 I′ 使用更多外部资源，那是另一项干预，需单独评价。U 的任务收益、错误损失和资源扣费应提前定义，不能事后选择有利口径。

适应集可供两者使用，确认集必须在候选冻结后保持未暴露；配对 seed/任务、统计单位、比较数量、停止规则和失败处理提前固定。任务之间相关时不能把同一任务的多个 token 或步骤当成独立样本。发展 I′ 的 meta-training、搜索及失败成本也必须进入 B，或采用预先声明且两方公平的生命周期摊销；不能把大量事先搜索免费赠给 I′。

### 8.2 多代重复与结论上限

先证明 I′ 相对 I 在上述共同起点比较中提高了后续改善效率，再允许它参与产生下一代改进器。每代继续从共同的当代 solver 快照分叉比较父/子 improver，使用新确认任务、统一预算和预先声明的多重比较/顺序评价规则。改变任务分布必须记录，不能不断换成更容易的任务来构造单调曲线。

下列结果本身均不足以证明 RSI：更多 commit、新 generation、一个 solver 分数提高、训练 loss 下降、工具调用自动化、连续运行较长时间，或某个改进器在其已经见过的 benchmark 上得分上升。需要看到的是**产生下一次有效改进的机制，在相同起点和完整成本下变得更有效**。自修改 coding agent 研究可提供 archive、候选搜索与工作流修改的实验设计参考，但其有限 benchmark 增益不能替代这里的共同起点检验。[P11]

即使完成若干代正结果，也只支持在给定分布、资源和代数范围内的递归改进证据；不推出无限增长、任意任务优势、全面超越所有 agent，或没有后续瓶颈。当前 Hepta 尚未完成这一操作性 RSI 实验。[R0][R1]

## 9. 五阶段 gate 与明确的未完成项

每个 gate 都保留失败结果和 `NoUpdate`，并分别关闭可计算证明、实验有效性和生产接线问题。下面是实施次序，不是已完成清单。

| 阶段 | 进入下一阶段所需证据 | 当前可确认状态 | 仍需完成 |
|---|---|---|---|
| **G0 Numeric** | 数值域/溢出证明、ABI、非法输入不写入、独立 oracle 与原实现、恢复状态格式；目标机成本可审查 | Q24 更新及全宽 head 完成有限 corpus parity；首次优化改善自身，舍入候选整体提速未稳定，仍慢于 Rust | head 宿主绑定、GRU/diag recurrence、梯度/优化器、状态历史与完整 owner 的覆盖；不将子核 PASS 扩成全部 HIA PASS |
| **G1 Actor utility** | 真实 observed feedback、支持条件、冻结协议、强基线、未见任务、完整成本效用与旧能力保持 | 单步 IPS 诊断已执行；当前 IPS 配置不采用；R2 表示消融获得限定正结果；原 DEV 排序退化未修复 | 隔离表示/优化因素，重放定位旧失败，以新任务确认真实 MEM/PRED/CTRL 联合收益 |
| **G2 Owner integration** | 普通 caller、源绑定、完整 snapshot 评价/发布、重启消费、crash/readback、回滚与在途 session | Python MEM/PRED 生命周期复现；主线有可复用 owner/journal/evaluator 主干 | 版本化 execution binding、依赖完整移植、原生调用链、联合采用及其失败恢复；独立评价 custody 不能仅靠子进程声称 |
| **G3 Structure** | 同信息/容量/激活/搜索预算的 homogeneous/shared/no-change/split/merge/retire 比较，效用—成本改善 | 布局参考对照为等价，HOLD；无自动结构搜索收益证据 | 真正冲突任务、路由与结构干预、负迁移诊断、拓扑/状态迁移和规模边界验证；CfC/HCSN 另走准入 |
| **G4 Meta-improver** | 同 S、D、B 的 I 与 I′ 后继收益比较，独立确认，多代重复与完整成本 | 尚无符合该定义的 RSI 证据 | 可评价的改进器变更、元训练/搜索对照、全流程防泄漏与多代结果；有限成功保持有限结论 |

G1 与 G2 的准备工作可以并行，但不能拿 G0 数值通过跳过任务效用，也不能在联合发布缺失时宣布联合学习已经上线。具体任务优先顺序是：先缩小并解释决策失效的机制，同时接通一条可冻结、可评价、可原子发布的 MEM/PRED/CTRL 链；待其有全成本收益后，再扩大可塑范围、细胞人口和结构搜索，最后检验改进器的递归收益。

## 10. 源码、实验和一手研究索引

### 仓库与本轮证据

- **[R0]** 固定主线 [`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e76b324a27d8fdb4a3aeddbf2794123c860c48d5)；本轮 `research/cell_rsi_20261213/README.zh-CN.md`、`SCOPE.json`。
- **[R1]** 本轮 `research/cell_rsi_20261213/SEVEN_CELL_AUDIT.md`、`evidence/owner_reproduction.json`、`evidence/layout_reproduction_summary.json`；54 个固定研究 blob 与原始结果见 `evidence/seven_source_evidence.tar.gz` 及 manifest。
- **[R2]** 七类研究固定提交 [`962e8614fc5e94861a31db8925b08f995adb5cf6`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/962e8614fc5e94861a31db8925b08f995adb5cf6)，`scripts/hepta_cells/POPULATION.md`、`population.py`、`stem_contract.py`、`cfc.py`。
- **[R3]** 主线 [`codex-rs/hepta-types/src/cell_role.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs)。
- **[R4]** 主线 [`codex-rs/hepta-neuron/src/cell_types.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_types.rs) 与 [`cell_owner.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_owner.rs)。后者的 bounded in-memory owner 不单独构成 durable 保证。
- **[R5]** 主线 [`cell_journal.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_journal.rs)、[`cell_update.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_update.rs)。
- **[R6]** 主线 [`codex-rs/hepta-agentd/src/runtime_service_generations.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/runtime_service_generations.rs)。
- **[R7]** 主线 [`codex-rs/hepta-agentd/src/intelligence_evaluation.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_evaluation.rs)。
- **[R8]** 主线 [`codex-rs/hepta-agentd/src/shared_terminal_cell.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)：已有源绑定的 narrow terminal baseline；引用它不表示完整联合学习已实现。
- **[R9]** 本轮 `research/cell_rsi_20261213/hia/README.md`、`RESULT.json`、`qualify.py`、`MANIFEST.json`；原始数值语义见主线 [`plasticity.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/plasticity.rs)。
- **[R10]** 本轮 `research/cell_rsi_20261213/hia_performance/README.md`、`PROTOCOL.json`、`TIMINGS.jsonl`、`ANALYSIS.json`、`SOURCE_CHANGE.patch`。
- **[R11]** 本轮 `research/cell_rsi_20261213/decision/RESULTS.zh-CN.md`、`decision_objective_results.json`、`CLOUD_RUN.json`、`PROTOCOL.json`；实验源码/协议冻结于 [`4a2f8dfbcde957c460fba48fe1511a2e05008776`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4a2f8dfbcde957c460fba48fe1511a2e05008776)。
- **[R12]** 本轮 `research/cell_rsi_20261213/CONTRACT_WIRING_AUDIT.md` 及 `contract-audit-evidence/`；其中区分固定源码引用、历史恢复意图与实际执行消费者。

- **[R13]** 本轮 `research/cell_rsi_20261213/stem_ablation/FREEZE.json`、`PROTOCOL.json`、`STEM_R2_STATIC_REVIEW.md` 和 `STEM_IDENTIFIABILITY.zh-CN.md`；源代码和协议冻结于 [`cfc3613c71ad22729ae444e0860fa256edb8fb02`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cfc3613c71ad22729ae444e0860fa256edb8fb02)。这项冻结记录本身不是实验结果。

- **[R14]** 本轮 `research/cell_rsi_20261213/stem_ablation/RESULTS.zh-CN.md`、`stem_ablation_results.json`、`CLOUD_RUN.json`、`REPRODUCTION_COMPARISON.json` 和 `RESULTS_REVIEW.md`。同种子跨宿主复现不增加独立科学样本。

- **[R15]** 本轮 `SOURCE_SPECIFIC_CREDIT_FAILURE.md`、`SOURCE_SPECIFIC_CREDIT_FAILURE_MANIFEST.json`、`POSITION_INVARIANCE_PROOF.zh-CN.md` 和 `source-specific-credit-evidence/`。仅复核原已暴露记录和代数，没有新增科学拟合或确认样本。

- **[R16]** 本轮 `NATIVE_INTEGRATION_SLICE.md`、`NATIVE_INTEGRATION_SOURCE_SEARCH.json` 和 `native-integration-source/`。固定主线的 51 个源码文件身份、37 个文件实际函数体阅读范围及 16 次按清单 pathspec 限定的查询，其中部分覆盖整个 `codex-rs`；具体生产/外部部署未执行。

### 一手研究：这里只引用影响设计的结论

详尽七职责映射和证据强弱见本轮 `research/cell_rsi_20261213/NEUROSCIENCE_AND_METHODS.zh-CN.md`。下列文献支持机制与实验设计，不直接证明 Hepta 的实现效果。

- **[P1]** Yao 等，*A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain*，Nature，2023-12-13。[论文](https://www.nature.com/articles/s41586-023-06812-z)。
- **[P2]** Joshi 等，PNAS，2026-10-19，DOI `10.1073/pnas.2609893123`：神经调质对功能表型与分类的影响。[作者论文记录](https://pubmed.ncbi.nlm.nih.gov/42896062/)。
- **[P3]** Dohare 等，*Loss of plasticity in deep continual learning*，Nature，2024-08-21。[论文](https://www.nature.com/articles/s41586-024-07711-7)。
- **[P4]** Prakash 等，*Spectral Collapse Drives Loss of Plasticity in Deep Continual Learning*，ICML/PMLR 306，2026。[论文](https://proceedings.mlr.press/v306/prakash26b.html)。
- **[P5]** Stolting 与 Beer，Journal of Computational Neuroscience，2026-05-13：稳态可否恢复电路功能取决于局部可用信息能否区分相关状态。[论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC13233920/)。
- **[P6]** Perks 等，Nature，2026-09-02：电鱼 cerebellum-like 感觉预测回路及多时间尺度结构。[论文](https://www.nature.com/articles/s41586-026-10690-6)。
- **[P7]** Etcheverry 等，*Reasoning with Neural Cellular Automata*，arXiv，2026-09-28。[预印本](https://arxiv.org/abs/2609.36126)。
- **[P8]** Swaminathan 与 Joachims，*Counterfactual Risk Minimization: Learning from Logged Bandit Feedback*，ICML，2015。[论文](https://proceedings.mlr.press/v37/swaminathan15.html)。
- **[P9]** Dudík、Langford、Li，*Doubly Robust Policy Evaluation and Learning*，2011。[预印本](https://arxiv.org/abs/1103.4601)。
- **[P10]** Laroche 等，*Safe Policy Improvement with Baseline Bootstrapping*，ICML，2019。[论文](https://proceedings.mlr.press/v97/laroche19a.html)。其 MDP 定理需要自身假设，不能直接当作 Hepta 当前资格保证。
- **[P11]** Zhang 等，*Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents*，2025-05-29 首发，2026-03-12 v3。[预印本](https://arxiv.org/abs/2505.22954)。
