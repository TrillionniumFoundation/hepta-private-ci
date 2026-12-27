# 面向 Hepta neuron / Hepta cell / RSI 的 HCSN 共享基座审计与实训

日期：2026-12-27，America/New_York。研究分支：`research/hcsn-rsi-stem-20261227-49878`。本报告依据固定仓库源码、真实计算回执和完整权重制品。工作区两次重启后的文件从已发布 Git 对象、Library 备份和 Pocket4 原始回执恢复；恢复不生成或修改实验结果。

## 1. 已实现的模型与当前判断

本轮将目标落实为 **0.1B、0.5B、1B 的事件／状态共享基座**：领域前端编码已获准观测，HCSN 主体维护连续状态，各 cell 通过有单位、来源和版本的读出头分化。语言生成可以是以后的一种读出任务；当前训练不依赖 next-token 自回归或 BERT 掩码目标。

设计中的执行关系如下。当前研究实现已覆盖领域前端、共享主体、typed 读出、候选编辑和回滚；图中的生产 owner 接线与全局 NDU／RSI 质量仍按后文独立验收。

```mermaid
flowchart TD
  E["有来源的事件与轨迹"] --> F["领域前端"]
  F --> C["共享 HCSN 主体"]
  S["scope 独立动态状态"] <--> C
  C --> H["有单位的角色读出"]
  H --> N["硬约束与 NDU"]
  N --> O["执行 owner"]
  O --> R["真实结果"]
  R --> W["TRAIN 局部编辑"]
  W --> V["保留与未来评价"]
  V --> G["候选代际切换"]
  G --> C
```

三个完整模型已实际物化，并在真实历史观测上完成整网权重空间编辑，参数分别为 **100,780,041、503,599,113、996,582,409**。每层四个 dense 矩阵、输入层和已声明读出均参与前向，没有用未使用参数凑规模。完整权重保存在 Pocket4，初末差分、选中父模型审计、完整开发和冻结测试分别留存。[运行索引](RUN_INDEX_stage64_128_192.json)；[尺度设计](SCALE_DESIGN_ZH.md)。

首轮整网编辑未击败强预测基线。本轮随后实际加入原始观测旁路与预测增量头、执行耗时／退出状态分化、同尺寸初始主体对照及物理共享制品。当前有工程可运行性和窄域能力证据；全部十一角色的通用 foundation 能力尚需跨角色任务、保留、成本与未来评价证据。参数写入成功不直接关闭质量问题。

选择 **输入条件化相位型两状态 renewal 核**（继承仓库 Erlang 价格／概率通道） 作为继续研究主线，依据是实际状态接口、精确区间流、可恢复编辑、完整 latent 与三档执行。尚无全部 HCSN 架构族在相同任务和实际成本下的完整排名，因此这一选择是可落实的研究主线，不声称已经证明全局最优。[架构族复核](ARCHITECTURE_FAMILIES_ZH.md)。

## 2. 全仓覆盖与版本

本轮枚举 41 个可访问仓库：TrillionniumFoundation 37 个、ProfHepta 4 个；取得这41仓的完整默认分支树，并检查主仓 hepta-private-ci 的 5,915 个 head。主仓 HCSN 相关分支名 247 个，其中 239 个与 12 月 21 日清单相同、8 个新增。主仓初始固定树有 21,322 个文件、1,385 个 HCSN 路径，语义清单另外纳入 2 个相关路径。9 个大型树的截断缺口补齐，补读共 412,372 条目，路径编码假命中单独排除。“全量”指可访问仓库／默认树／head 清单，不能解释为逐行审读全部历史分支的每个文件。[覆盖说明](audit/REPOSITORY_COVERAGE_ZH.md)；[树证据](audit/TREE_EVIDENCE_INDEX.json)；[增量](audit/coverage_delta.md)。

需求审计保存 35 份完整源文件，含 role、shared encoder、cell head、runtime、NDU、ledger、terminal fitter、split owner、Memory V6，逐份核对 Git blob、SHA-256 和字节数。[需求审计](audit/STEM_REQUIREMENTS_ZH.md)；[清单](audit/STEM_SOURCE_MANIFEST.json)。

纽约时间08:40的需求身份刷新固定在 `66837aac10f5fd6a76637a49de41470673195461`，35份核心来源全部与此前已读的 `74e9f8c20024ea907fdd5f74792b8e77c561ac8b` 相同。[最新逐文件核对](audit/MAIN_REFRESH_66837aa_BLOB_CHECK.json)。新增8个研究记录路径中的6个文本已补读：canonical objective/provider候选两次标准编译失败、测试用例执行数均为0，当前仍待新候选通过；两个二进制归档未在本轮取回。[本次增量复核](audit/MAIN_REFRESH_66837aa_REVIEW_ZH.md)。此前74e9f8c的完整增量阅读中，相对 `9f1ae42`，35 份中 34 份不变；仿生规范追加 64 行七类细胞实施检查点，此前正文不变。T6/T7 方法、结果和独立审阅已完整补读。生产 Rust 端口未因此自动切换为本轮 HCSN。[最新 main 复核](audit/LATEST_MAIN_REVIEW_ZH.md)。

## 3. 基座干细胞的实际需求

### 3.1 七种 family 与十一种 role

PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 是职责家族；实际 role 注册有十一种。family、可执行 kernel、参数块、运行实例和 OS 进程分别计数，七个家族不决定最优实例数。Communication 是跨家族角色。现有 V1 可执行 cell 仍用固定 SparseConfig，仅添加角色标签不会选择新 kernel。[角色需求](audit/STEM_REQUIREMENTS_ZH.md)；[最新规范](audit/main_74e9f8c_followup/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)。

| Role | 基座与分化头需要提供什么 | 合格监督与验收 |
|---|---|---|
| Representation | 保留来源、时间、缺失模式的共享表示 | 合法观测配对、OOD、漂移、延迟与内存 |
| MemoryRead | 可寻址检索，独立于短时动态状态 | 来源、修订／撤销、新鲜度、召回、矛盾 |
| Predictor | 后续观测、事件、资源结果分布 | 真正未来观测；NLL、Brier、误差、校准 |
| Value | 与 objective／单位绑定的 continuation 或终值 | 独立 outcome、风险和资源轴 |
| Decision | 在合法候选上选择、拒绝或 slow path | 完整候选、真实 propensity、结果与约束 |
| Evaluator | 独立判断候选和退化 | 外部结果、false accept/reject、回滚事实 |
| Planner | 计划结构、时域、恢复与成本 | 真实步骤依赖、动作和独立结果 |
| Router | 分配、负载、延迟、成本、fallback | 真实路由／排队／完成记录，固定策略基线 |
| ActionProposal | 带前置条件和有效期的提案 | schema、合法 mask、执行 owner |
| Plasticity | 编辑、保持、纠错、分化与合并 | 编辑前后独立质量、全部成本、旧任务保持 |
| Communication | 有序、去重、过期、背压 | 发送、ACK、交付、失败记录 |

共同底座必须学习可被多种真实 role 使用的状态。没有监督的 action、confidence、uncertainty 保持缺失或 typed abstain；不能拿报价终值或 process exit 自动填满所有 role。模型输出提案不会给自己执行权限。

### 3.2 接口容量、单位与代际

现有 shared encoder 支持 1–4,096 维 Q24 输入／输出、范围 ±8，一次 request 的 driver forward 可供最多 4,096 个唯一 cell 共享；旧 NeuronRuntime 另有 512 的容量限制。旧 `CellRepresentationV1` 的 drive／prediction 各为 1–256 维且同宽。新的 1,024／2,048／2,560 维 latent 走 shared 端口，不能静默截断成四维。[运行合同](RUNTIME_CONTRACT_ZH.md)；[完整 latent 桥](../../tools/hcsn/rsi_stem_20261227/SHARED_LATENT_RUNTIME_ZH.md)。

现有 affine head 至多 16 个动作、262,144 个参数；旧精确 head 统计后端 feature 上限为 64。共享端口上限 4,096 不意味着旧统计器已支持完整 D。当前 D 维求解为新 schema 的独立研究后端，原生接入另行验收。[需求源码](audit/STEM_REQUIREMENTS_ZH.md)。

输入绑定 source frontier、scope、generation、objective、可用时点、deadline、合法 mask 和前处理；输出绑定单位、normalization、精度、权重版本和状态范围。worker 对另一任务的预测耗时，不能填成本次模型推理实测 latency。一次窗口计算与逐事件 streaming 的 BF16 数值也不能默认逐位相同：本轮完整 latent 桥明确绑定 chunk=1 profile，并记录已有 stream/batch 最大 hidden 差 0.013671875。[完整 latent 资格](shared_latent_gpu_qualification.json)。

### 3.3 NDU 与 RSI

NDU 实现区分 utility、risk、resource、uncertainty，先做硬可行性／风险／资源过滤，再显式聚合、Pareto 或 scalarization。只有单位、方向、normalization、来源和任务目标明确的估计，才能成为对应 axis 的输入。单一监督 loss 不能直接等同全局 NDU。[NDU 需求](audit/STEM_REQUIREMENTS_ZH.md)。

模型改进和改进器学习分别验收：父／后继模型与父／后继改进器做 2×2 交换，在固定未来任务族与完整预算下比较；保留冻结、reset、固定规则和同预算搜索控制。当前编辑规则为冻结代码，尚未证明 LEARN role 学会了更有效的改进规则。[RSI 增量要求](audit/LATEST_MAIN_REVIEW_ZH.md)。

## 4. HCSN 架构选择及可检验优势

### 4.1 不同数学系统分别评价

原概率 QVI／吸收与延迟网络有 first-passage、reset 与通量语义；反射网络改变边界条件。固定 H 两状态相位系统是非线性 ODE，能产生振荡；移动边界三状态只有 b 松弛精确，其余状态需完整 RK4。有限锚点构造能代数写入有限目标，但宽度与权重条件成本随问题增长。本轮相位型 stem 是另一个受限实现，不能直接继承这些系统的理论或 checkpoint。[六族复核](ARCHITECTURE_FAMILIES_ZH.md)。

本轮为取得可结合的时间扫描，明确移除同层旧边界对当前速率的反馈，速率由层输入决定并在持有区间冻结。这改变模型族；没有把原 QVI／非线性相位网络无损解析化。

### 4.2 主体方程与条件稳定性

每通道有 boundary b 与 ready a，输入产生有界 Call／Put／hit：c、p、f∈[0,1]。当前实现为：

\[
\dot a=\tfrac12(1-a)-fa,\qquad
\dot b=\tfrac34\left(\frac{3c+9p+4af}{16}-b\right),\qquad
\Delta=0.05+0.95\,\sigma(W_t\bar h+\beta_t).
\]

区间内冻结通道，令 λ=1/2+f、a*=1/(2λ)，则 a'=e^(−λΔ)a+(1−e^(−λΔ))a*；b' 为 b、a 的仿射组合。接近相等的指数率使用 expm1 与级数分支，避免消去误差；映射可结合。[冻结源码](../../tools/hcsn/rsi_stem_20261227/model.py)。

b,a∈[0,1] 的区域不变性可由边界导数核对：a=0 时导数为 1/2，a=1 时为−f；b 的目标项也在 [0,1]。相同逐层通道系数和区间长度序列下，该局部两状态差的无穷范数收缩因子不超过 max{e^(−Δ/2), 1/4+3e^(−3Δ/4)/4}，Δ≥0.05 给出约 0.97531 上界。这个条件结论不包含不同输入、跨层矩阵、残差和外部控制反馈，不能当全网或 RSI 稳定证明。

每层四个 dense 矩阵为 drive／time／gate／out；无参数 RMS 和 1/√L 残差尺度。动态状态 FP32，主矩阵 BF16。内部 Δ 不等于墙钟秒；events=∫af dt 是期望 renewal 数，不是逐个硬脉冲或一般 Brownian 首达时间。当前双状态收缩也意味着久远初态信息衰减，长期可寻址记忆应另有明确机制。

### 4.3 与 cell 需求的对应

| 特性 | 实际用途 | 当前界限 |
|---|---|---|
| 事件与状态更新 | 流式表征、显式 reset／checkpoint | worker T=1 cold 尚不检验长期时序 |
| 精确仿射区间流 | 避免该受限动力学的积分离散误差；时间扫描 | 输入冻结、无同层旧边界反馈是前提 |
| 状态与慢参数分离 | scope 独立状态、generation 不变权重 | 不能代替无限期记忆 |
| 同 latent 多头 | 同一事件一次前向服务多个读出 | 不同领域输入仍分别前向 |
| 局部可写矩阵 | 小头分化、主体有界候选和回滚 | 局部信用不自动等于整体质量收益 |
| 非 token 目标 | 直接处理数值、事件、工具与控制 | 原始模态语义前端仍需独立训练 |

实现仍是 dense 网络，没有凭 spiking 名称获得稀疏跳算或低能耗。可移植 Hillis–Steele 时间扫描深度 O(log T)、工作 O(T log T)，尚无融合线性工作 kernel。四矩阵理论每事件计算量约 0.201／1.007／1.992 GFLOPs；两状态每 stream 约 192／480／760 KiB，均不是全系统吞吐或总显存实测。[资源公式](SCALE_DESIGN_ZH.md)。

历史五种子表示试验中，HCSN 历史48维准确率81.33%，reservoir 同维86.17%，原始40维85.55%；旧1.016B也保留 head-only 优于隐层编辑的记录。它们支持保留完整历史和强基线，不能由金融解析结构推出通用优势。[历史来源](ARCHITECTURE_FAMILIES_ZH.md)。

T6/T7 为本轮审阅而未重跑的其他研究。T6 修复三个二周期训练回归，但新24族为0胜0负24平，保留一个 assessment 退化。T7 对预构造24族的同门固定步平均 assessment 增量为7.69030959085464e−10，native 调用1,754对400，成本比4.385；24终点导数区间仍排除零。它们没有证明本轮三档 foundation 或改进器 RSI。[完整复核](audit/LATEST_MAIN_REVIEW_ZH.md)。

## 5. 最新研究与本轮编辑算法

已核查2026年正式论文及明确标注的最新预印本，保留其算法、规模和限制。知识编辑从已有表征出发；直接套用事实编辑公式不能证明随机初始化的1B已具备通用表征。OTE–SE、StableEdit、EvoEdit、GLIME分别提供连续编辑、稳定或容量处理的候选机制，需按原对象和训练路径解释。官方来源与逐项审查见[文献补充](NEW_LITERATURE_SUPPLEMENT_ZH.md)、[来源清单](new_literature_sources.json)与[正式连续编辑来源](SEQUENTIAL_EDITING_SOURCES_ZH.md)。

| 研究 | 对HCSN可用的内容 | 已核实的边界 |
|---|---|---|
| DMoL，ICML2026 | 局部深度一致性和递进目标 | 模块内BP，单调性有表达／求解条件 |
| CLAPP++／DFB，ICML2026 | 合法多视图的局部表征 | 显式局部梯度；深线性正交定理不能直接外推到当前HCSN |
| Preconditioned DeltaNet，ICML2026 | 曲率、关联读写、循环规模参照 | 1B、50B tokens外层使用AdamW与BP |
| Moonwalk，AISTATS2026 | 降低精确全局导数的存储 | 仍需全局cotangent与右逆；8→D前端秩至多8 |
| DeltaNet-PC，2026预印本 | 快记忆RLS与慢参数分工 | 约0.20M记忆任务，未建立1B foundation实证 |

本轮实现组合为：显式局部目标、分列ridge、完整前向接受、固定训练回放、不可变代际。训练器使用MSE／CE局部导数，经读出构造各block的局部目标；drive／time敏感度在固定入射状态下作一步有限差分，gate使用局部sigmoid导数。求出列块weight／bias候选后重新运行完整模型，再决定接受、缩步或回滚。训练路径不调用autograd，不做跨层BP／BPTT；局部导数仍明确存在。[源码](../../tools/hcsn/rsi_stem_20261227/weight_edit_train.py)。

固定特征时，列块问题对应正则最小二乘；主体变化使特征和状态变化，必须重建统计。不能将这种变化特征训练称为全局累积RLS等价。guard绑定每个head的单位、schema、normalization、objective、固定参考和TRAIN anchors；dev／test不进入接受门。其保证仅覆盖所声明anchors，纠正或撤销事实需owner更新合法回放。[独立数值审阅](WEIGHT_EDIT_REVIEW_ZH.md)。

已修复覆盖率把bias改变误记为整列更新的问题，分开记录尝试列、实际列、bias、重复写和最终净变化；取消全局autograd状态污染。4+4步恢复与直接8步的参数、采样、guard reference和anchors逐位一致；active NaN、非法标签、单位／分区冲突及异常回滚有具体反例。[执行器资格](campaign_runner_qualification.json)；[数据隔离](campaign_data_review.json)。

500M worker曾在TRAIN fold出现α=1e−6候选超出冻结int64毫秒decoder范围。独立extension对任一fold的数值／范围失败排除整个候选的pooled排名，不删坏行或单个坏fold；修复前未打开500M dev，原四源与100M结果不变。[候选门](../../tools/hcsn/rsi_stem_20261227/worker_cost_phase/CANDIDATE_GATE_EXTENSION_V1.json)。

1B worker的6,612个唯一输入特征已完整采集，但原第一TRAIN折的弱ridge PCG未满足残差门：544维SPD系统、500步上限，条件数约7.80×10^7，真实残差约1.09946×10^−9，高于1×10^−9门槛。新增TRAIN-only extension排除任一折不收敛的整个分类候选，保留独立cost候选，全部alpha／fold继续记录；原迭代上限、容差、网格与四个数值源未改。11项合成资格及独立复核通过，1B真实新fit尚未发起。[冻结求解扩展](../../tools/hcsn/rsi_stem_20261227/worker_cost_phase/SOLVER_ADMISSIBILITY_EXTENSION_V1.json)。

真实100M best64的12个TRAIN局部方向诊断中，12/12对总目标一阶下降、12/12有有限步改善，cosine为0.00676936–0.07362697；prediction12/12，drive／Value各11/12。诊断用FP32 shadow的全局autograd作独立比较，没有将这些梯度写回训练。父checkpoint保持不变。该结果揭示局部信用和角色冲突，不能替代泛化收益。[实际方向检查](credit_direction_review/README_ZH.md)。

## 6. 首轮真实整网编辑：数据、规模与结果

报价域v3有6,665个24×8窗口：TRAIN5,269、dev135、test1,261，来自74,072个唯一quote时间戳；6,276个唯一历史，389个重复历史占5.836%。Value有371／9／9个已观察终值，为IB PAPER所选行为、USD单位、佣金后结果；没有完整反事实动作价值，也缺少可恢复的终值可用时点，且54条旧材料此前已曝光，故属于回顾性研究。[manifest](stem_observed_combined_v3.manifest.json)；[采集](DATA_ACQUISITION_ZH.md)。

均值／方差和Value尺度只用TRAIN；目标不因输出范围而截断。动作字段只在最后时点出现，前23个下一观测目标看不到未来选择。四维drive是重建、四维prediction是下一观测、一维Value是所选行为终值，没有虚构其余role标签。

| 档位 | 层×宽 | 实际参数 | 尝试／接受 | last相对初值净变化元素 |
|---|---:|---:|---:|---:|
| 0.1B | 24×1,024 | 100,780,041 | 64／46 | 42,867,251 |
| 0.5B | 30×2,048 | 503,599,113 | 128／110 | 314,457,142 |
| 1B | 38×2,560 | 996,582,409 | 192／156 | 500,835,016 |

记录的循环计时76.843／239.445／610.086秒不包含全部准备、资格与项目开销。主采样唯一TRAIN记录128／256／384，占2.43%／4.86%／7.29%；呈现3,072／6,144／9,216不包含guard与候选重放。仅一个seed=49878。[完整运行索引](RUN_INDEX_stage64_128_192.json)。

三档开发选择均为第64步。后续分化和参数审计引用具体的选中step64容器：100M报价增量／父参数审计使用last64，SHA `dd205c966124e7262e07ac11529d6969df2bf59f2a5c02edc64e6563b70507fa`；500M／1B使用各自best64。100M另一个best.pt的SHA为`8c99dbeab0fc35124d0d1f592c484f526757f190a68385c42d28245ad0e11c81`，文件身份不同；本报告不补写未经单独核验的容器／张量等价。更晚last128／192的净变化数也不用于冒充选中父模型。独立逐张量审计如下；100M参考虽取head-only64，但194个input/body张量逐个确认与原step0完全相同，head不参与此比较。[选中父参数审计](parent_parameter_audit/)。

| 实际选中step64父容器 | blocks净变化／元素总数 | 比例 | input净变化／元素总数 |
|---|---:|---:|---:|
| 100M | 42,856,433／100,761,600 | 42.5325% | 1,894／9,216 |
| 500M | 186,189,397／503,562,240 | 36.9745% | 4,246／18,432 |
| 1B | 184,550,422／996,536,320 | 18.5192% | 5,215／23,040 |

以下数值越低越好。dev有135窗口、3,105预测行、9个Value标签。100M head-only用同初值／采样／64候选，改变8,982个head元素、input/body不变；同候选预算不是同FLOPs或墙钟预算。

| best64模型 | dev预测标准化MSE | dev Value MSE，USD² | dev drive MSE |
|---|---:|---:|---:|
| 100M整网 | 0.123159222 | 227.819078 | 0.032191937 |
| 500M整网 | 0.121563842 | 326.672656 | 0.006992427 |
| 1B整网 | 0.121935983 | 225.425218 | 0.010687819 |
| 100M head-only | 0.109054507 | 205.787720 | 0.013190775 |
| persistence／训练均值／直接重建 | 0.014598458 | 245.775423 | 0 |

冻结协议先于test发布，完整test1,261窗口、29,003预测行、116,012预测scalar、9个Value标签，未截短。[协议](EVALUATION_PROTOCOL_v1.json)；[完整结果](EVALUATION_RESULTS_v1.json)。

| best64模型 | test预测标准化MSE | test Value MSE，USD² |
|---|---:|---:|
| 100M整网 | 0.812991218 | 213.164810 |
| 500M整网 | 0.668074726 | 295.988982 |
| 1B整网 | 0.721504038 | 154.761869 |
| 100M head-only | 0.738596790 | 159.433530 |
| persistence／训练均值 | 0.134104873 | 133.143102 |

首轮预测均逊于persistence，Value均逊于训练均值；1B未编辑初值test Value为126.188，也好于编辑后。更晚500M／1B last虽然部分预测误差下降，Value dev升至592.376／954.621，因此保留best64，并完整保存退化记录。参数写入、训练下降和独立任务收益分别报告。

## 7. Predictor 分化：原始观测旁路与增量权重编辑

新schema `hepta.hcsn.stem.prediction-residual.v1` 使用“当前原始观测＋TRAIN标准差×预测增量”。零增量严格等于persistence，不截断目标或原单位输出。固定选中step64的具体父容器提取完整D维特征，再拟合FP32增量头，与同初始主体及原始输入ridge比较。5,269个TRAIN窗口进入此阶段，内部rolling folds及父模型曝光记录purge均留痕；该schema不能resume旧campaign。[协议](prediction_residual_phase/PROTOCOL_ZH.md)；[100M比较](prediction_residual_phase/COMPARISON.json)。

| 方法 | dev标准化MSE | 原单位MSE，bp² | 标准化MAE |
|---|---:|---:|---:|
| persistence | 0.014598458050 | 0.034267031024 | 0.069185809612 |
| 当前8维ridge | 0.014309711722 | 0.034118859478 | 0.070048171735 |
| 100M初始主体＋增量头 | 0.013694584571 | 0.034065622232 | 0.073460572912 |
| 100M已编辑主体＋增量头 | 0.013685464579 | 0.034051865640 | 0.073439624446 |
| 当前＋lag1，72系数 | 0.013714924525 | 0.033897550724 | 0.070822987818 |

100M增量版本相对persistence的标准化MSE改善约6.254%，原单位MSE改善约0.6279%，但MAE变差约6.1484%；spread改善与bid／ask／mid退化分开报告。已编辑主体对同初值主体的差异很小，内部CV反而偏向初始主体。lag1原单位MSE与MAE优于HCSN增量版本，拟合加评价0.849253秒；它是看过较早dev后的探索对照，不称fresh test。[lag基线](lag_history_phase/README_ZH.md)。

100M实际改动4,100个增量头元素，另外198个tensor逐位／dtype不变。500M完整135窗口GPU数值资格已通过，改动8,196个head元素，另外246个tensor不变；all／initial的dev标准化MSE分别0.01405984172／0.01405863550，原单位MSE为0.03402221050／0.03402238432，排序随指标改变。1B all已经完成5,404个窗口特征、拟合和实际权重物化：改动10,244个Prediction元素，另外310个tensor逐位／dtype不变，8窗口GPU重载hidden差为0。其all/init完整135窗口数值对照尚未完成；initial首段确认完成TRAIN 1,728/5,269，第二段仅有启动回执，隧道中断后状态未知。500M完整回执与1B已完成证据已按原始捕获字节发布到[尺度扩展目录](prediction_residual_scale_extension/README_ZH.md)。其44项文件manifest区分原文件、原stdout和新汇总；1B完整成对资格不由局部回执推断。

本阶段同时改变了旁路、目标、读出精度和训练覆盖，因此不能把所有改善归因于某一个改动或主体学习。增量读出是针对Predictor需求的真实权重编辑；它没有重新编辑其它body张量。旧Value／drive读出保持原义，其质量不因新的预测头而自动合格。

## 8. 非交易分化：worker成本与退出状态

真实Hepta supervisor census包含73,631个物理执行、73,368个有效未删失终态；有效分区TRAIN39,974、dev6,682、旧test26,712。物理身份去重、跨分区request group purge均已执行；相同元数据的不同实际运行继续计入。旧test在角色拟合／选参期间未打开。[数据说明](WORKER_COST_DATASET_ZH.md)；[producer审阅](worker_cost_data/WORKER_PRODUCER_REVIEW_ZH.md)。

输入16维：八类executable、timeout／CPU quota／memory cap／nice及四个有效值存在bit；不读argv、env、stdin、任务文本，不用结束时间或退出码。存在bit不等于用户显式设置。每个物理请求是T=1 cold event；当前试验不检验长时序优势。

目标为log1p(supervisor elapsed ms/1000)及条件非零退出概率。反变换耗时是对数位置量的反变换，不是算术期望。进程退出不等于任务成功／失败，更不等于NDU效用或已校准uncertainty。timeout、cancel、signal、unknown、Pending不作普通终态，合法mask分开处理。[role合同](../../tools/hcsn/rsi_stem_20261227/worker_cost_phase/WORKER_COST_ROLE_CONTRACT_ZH.md)。

各档沿用与各自selection绑定的选中step64 blocks，新增固定seed的16→D前端及拟合的FP32 cost／exit头；本分化阶段body与frontend改动为零。存储头参数3(D+1)，两个exit logits对称编码同一个log-odds，因此独立拟合系数仅2(D+1)。100M／500M实际新head净变化3,075／6,147，完整模型参数100,782,083／503,603,203。

| 方法 | dev log MSE | dev Brier |
|---|---:|---:|
| TRAIN常数基线 | 2.608031571 | 0.071115899 |
| 16维metadata读出 | 1.480105852 | 0.062108509 |
| 100M初始主体 | 1.472041948 | 0.069527403 |
| 100M已编辑主体迁移 | 1.477938430 | 0.069526997 |
| 500M已编辑主体迁移 | 1.474793580 | 0.068300840 |

100M未显示报价主体编辑的正迁移；退出状态上metadata更好。BF16表示有碰撞：100M TRAIN的1,869原始组合得到1,856种hidden，dev731→729。dev中5,911行输入曾出现在TRAIN；request group隔离不等于全新输入。所有尺度和初始主体控制按固定TRAIN rolling-fold规则继续，不据dev或未来结果重新选参。[逐臂报告](../../tools/hcsn/rsi_stem_20261227/worker_cost_phase/results/)。

旧worker TEST的六臂协议、执行器和56项CPU合成资格已发布；根任务独立源码审阅和重复运行通过。它固定26,712条合格执行、17个cohort和7项指标。全六臂完成后，还须冻结实际模型、selection、额外helper、数据和源，才打开TEST行数组；当前尚未打开。[预测试审阅](worker_retrospective_evaluation/ROOT_PRETEST_REVIEW_ZH.md)。

## 9. 同一主体的物理共享与真实未来记录

### 9.1 共享stem bundle

`hepta.hcsn.shared-stem-bundle.v1`将报价增量角色和worker角色存于同一文件，只保留一份blocks。构建逐张量比较两个角色主体的shape、dtype、数值、父来源和阶段源码；任一不一致拒绝。前端、读出、单位、归一化和动态状态按域独立。两个运行视图引用同一个ModuleList、参数对象和设备存储，并调用原始role decoder。[实现](../../tools/hcsn/rsi_stem_20261227/stem_bundle/README_ZH.md)。

| 已完成尺度 | 实际唯一参数 | 主体参数 | 真实GPU数值资格 |
|---|---:|---:|---|
| 100M | 100,800,524 | 100,761,600 | 192参数张量共享，12组输出差异全0 |
| 500M | 503,640,076 | 503,562,240 | 240参数张量共享，12组输出差异全0 |

固定数值fixture为8个24步报价窗口、8个worker cold event，共9次主体调用；对照独立运行器并验证跨域状态隔离。它证明物理共享和数值等价，不是质量数据。构建不训练、不修改原权重，原独立制品继续保留。1B使用同一冻结构建器与资格程序，两个role制品齐备后再计完成。[实际回执](shared_stem_bundle/)。

### 9.2 未来采集与冻结评分

observer于纽约时间07:02:56.095554开始，08:02:56.096580正常完成，实际3,600.005506秒；1,277条链式记录通过完整性检查。时间与序号双cutoff后有214候选，主评价207个完整合格终态、14非零退出、72种不同16维输入。4个不支持类别和3个未观察终态不进入主评价，未知不填零。相对已核查历史的新request group次群206。37条source_version_changed隔离（36条在双cutoff后）不能算失败标签。[完整采集证据](worker_prospective_data/)。

100M、metadata基线、normalization、cohort与指标先冻结。模型／cohort规则早于cutoff；评分实现采集期间固定，期间可能看到operational job status，但未用导出的未来目标作拟合或选模。评分不改权重、阈值或归一化；其它尺度TRAIN选择团队不接收未来数值。实现冻结与实际执行身份分别保留。[协议](worker_causal_observer/WORKER_PROSPECTIVE_REPLAY_PROTOCOL_V1.json)；[评价](worker_prospective_evaluation/REPORT_V1.json)。

| 主群207执行 | 冻结100M | metadata |
|---|---:|---:|
| log MSE | 2.195096990 | 2.234800495 |
| log MAE | 1.245056159 | 1.269381554 |
| Brier | 0.062968969 | 0.063025467 |
| binary log loss，nats | 0.246830830 | 0.243126336 |
| 反变换位置量MAE，ms | 20,852.628 | 22,383.060 |

耗时log MSE相对改善约1.777%，反变换位置量MAE改善约6.837%。Brier差很小，而log loss变差；次群206的Brier为0.063250561对0.063198426，方向翻转。单主机、短时段、14个非零退出和重复输入不支持概率已校准或广泛跨任务优势的结论。

这是未来观测的离线replay。first-seen START可能晚于子进程启动，observer的model_prediction_made=false，没有在启动前用预测调度。原worker旧test亦未被这次评分打开。[冻结评分报告](worker_prospective_evaluation/REPORT_V1.json)。

## 10. HIA、去中心化编辑与生命周期

HIA的直接作用是确定性算子、固定精度ABI、来源与effect边界、显式machine plan和独立verifier。它不替代监督、表征或信用分配。本轮实际训练后端为Torch／ROCm；Colab T4仅做过三档FP16前向资格且已释放，训练更新数为0；Kaggle尚无可用认证。不能把资源探测记成云训练。[Pocket probe](scale_probe_pocket_v2.json)；[Colab资格](scale_probe_colab_t4.json)。

固定encoder、同schema／normalization／units／generation下，平方损失affine／ridge读出的合法唯一观测可累计增广特征[h;1]的Gram、目标交叉矩与总权重；相同全局正则缩放和精度下，聚合后对应同一固定特征目标。不同head的mask／权重相同时才能共用Gram。logistic IRLS需要在相同参数点聚合迭代统计，不能用一次固定A/B直接求解。主体更新后h变化，旧统计须重放重编码或经过明确可验证的变换。[精确流、分布式ridge及有限锚点容量推导](OPERATOR_AND_EDITING_THEORY_ZH.md)给出条件与证明；当前未部署为去中心化训练网络。

运行实例复用既有owner生命周期：当前generation不可变，候选checkpoint可恢复，shadow评价，独立future selection，FinalUse、parent fence、route cutover、journal和rollback。现有split代码完成状态分区和optimizer reset，但canonical startup的相关owner adapters尚未全部安装；研究加载器不能自行产生admission。[生命周期源码审计](audit/STEM_REQUIREMENTS_ZH.md)。

MemoryRead应区分有来源、可纠正／撤销的事实存储、动态快状态和慢权重；两状态收缩核心不能替代无限记忆。关联矩阵快记忆或专用相位cell须在相同任务合同下比较容量、干扰、延迟、版本迁移和实际净效用。当前同latent共享只适用于相同输入、scope、generation与前处理，跨域不同输入仍单独计算。

## 11. 完成判据与未闭合问题

| 项目 | 当前状态 | 真正闭合所需证据 |
|---|---|---|
| 可访问仓库／默认树／head清单 | 固定快照及缺口补读完成 | 后续新提交明确增量复核 |
| 三档完整模型与整网编辑 | 有真实权重、恢复与净差分 | 质量验收另计 |
| 完整latent、类型、恢复和rollback | 研究接口数值资格通过 | 生产owner／journal／canonical consumer接线 |
| Predictor增量分化 | 100M／500M成对完成；1B all实物完成，initial第二采集段终态未知 | 三档all/init及独立任务，保留强lag基线 |
| worker分化和初始主体控制 | 100M双臂、500M transfer完成；1B transfer新fit、500M／1B initial未启动 | 全六臂冻结选参、完整test与跨任务证据 |
| 同一主体物理共享 | 100M／500M实际GPU通过 | 1B同程序验证，新增领域逐项资格 |
| 主体学习的额外收益 | 尚未成立 | 优于初值主体、head-only、简单记忆与同成本强基线 |
| 通用语义、计划、记忆、路由 | 监督覆盖不足 | 合法模态／任务轨迹、独立outcome与可用时间 |
| 全局NDU策略收益 | 尚未成立 | 候选／propensity、约束、任务效用、全成本因果比较 |
| 改进器自身RSI | 尚未成立 | 模型×改进器2×2、固定未来族、全部搜索成本 |

截至纽约时间09:18:09，用户告知隧道已恢复后，本对话的实际 `h.host_health(pocket4)` 仍返回 `NOT_FOUND / tunnel_client_not_seen`，消息为客户端300秒未出现。该传输结果不说明模型作业失败、停止或GPU空闲。保留原1B采集第二段与快照的job ID；固定baseline的CPU启动和备份v3没有收到确认，亦不记作完成。恢复次序为核对原作业与已提交chunk，再续接1B对照、其余worker角色、1B共享制品及预先冻结的完整TEST。没有用新key重复投递未确认作业。[精确状态](remote_execution_pending/TRANSPORT_AND_JOB_SNAPSHOT_V1.json)；[baseline未确认收据](remote_execution_pending/FIXED_BASELINE_EXECUTION_PENDING_V1.json)。

当前可交付定位是版本化研究stem及有明确适用范围的advisory role。每个role独立满足质量、保留和成本门后，再提升为该职责的默认能力。保留确定性规则、精确记忆和固定策略对照，有助于区分需要大主体的能力与只需少量系数的能力。

## 12. 交付与复现身份

源码位于`tools/hcsn/rsi_stem_20261227/`，报告及聚合证据位于本目录。真实GB级checkpoint保存在Pocket4 `/home/alex/hcsn_stem49878/`下的runs、prediction_residual_results、worker_cost_phase_v1及shared_stem_bundle_v1。[实际模型索引](MODEL_ARTIFACT_INDEX.json)列出18份已确认完整模型容器，提供绝对路径、字节数、SHA-256及来源回执哈希；Git不保存这些大权重或私人逐执行／逐奖励样本。完整制品与小型head patch的参数量分别列明。

六个首轮冻结源码、各role阶段源码、dataset、normalization、TRAIN选择、实际权重和runtime profile分别绑定。拒绝重试、特征采集、数值资格和质量评价各自计数。直接main写入此前被自动批准审查拒绝，本轮按允许方式推送研究分支，保留分阶段可审阅提交。没有绕过限制或建立小时续研任务，也没有把计算时长当作持续研究时长、宣称已连续完成40小时。

仓库要求的原 `just fmt` 入口已实际运行。隔离恢复官方锁定工具后，R5仍因归档的原始 `jobs.rs` tab／import格式差异返回1；90份Python源与Rust原件字节保持，原配置不覆盖这些研究Python路径。原文件作为来源证据保留，完整失败diff与工具身份已发布，不记作格式通过。[实际格式结果](FORMAT_ENTRY_REVIEW_ZH.md)。

Draft PR：[#8819](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8819)。当前只更新研究分支，未合并main。新理论的独立审阅与补充说明见[审阅回执](operator_theory_review/RESOLUTION_ZH.md)。

核心导航：[运行索引](RUN_INDEX_stage64_128_192.json)；[初期step16](RUN_INDEX_step16_complete.json)；[参数审计](parent_parameter_audit/)；[冻结test](EVALUATION_RESULTS_v1.json)；[权重编辑审阅](WEIGHT_EDIT_REVIEW_ZH.md)；[需求](audit/STEM_REQUIREMENTS_ZH.md)；[最新main](audit/LATEST_MAIN_REVIEW_ZH.md)；[架构族](ARCHITECTURE_FAMILIES_ZH.md)；[共享制品](shared_stem_bundle/)；[最新文献](NEW_LITERATURE_SUPPLEMENT_ZH.md)。
