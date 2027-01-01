# 固定 main 的 HCSN / theta 研究增量审计

审计日期：2026-12-29。目标固定为 `380dc7fabb66e6516cfb79bb6a2a55d2039009fe`；比较基线为 `caa241095262e045e09579f432bddcd15f311e22`。下文的“当前”只指该固定目标，不指随后移动的 main 或本 root 尚未发布的工作区。

根任务后续处理：依据本审阅第7节，阶段 C 同时把 HCSN 总览中的“股权全域为正”修正为“全域非负、继续区严格正、停止区为零”。这与原数学正文一致，不改变定理、实验、旧清单或旧回执。本文其余内容仍是380dc7固定树的历史审阅；旧文件字节可由该提交恢复，旧远端清单不被追写成修订版身份。

## 1. 结论、范围与执行归属

**该增量增加了可核验的研究证据与一个固定特征读出选择程序；没有新增 Rust Cell kernel、原生 HX/theta 接线或普通 Agentd 的大 stem 安装。** 七功能族的 typed/mixed 持久执行基础已在比较基线中，不能把这 9 个研究提交写成首次完成该基础。新增结果支持长 duration 流公式的有限 Torch CPU 资格，以及一个已知标量目标上正则化读出的有限留出改善；不支持七族任务能力、语义知识注入、全模型稳定性、同质量训练速度优势或 RSI 闭环已经完成。

本次用 Git 对象读取核实：基线到目标为 **9 个提交、71 个变更路径，25,363 行增加、1 行删除**，路径前缀仅 `research/`、`tools/`。这是 diff 范围确认，不是对 71 个文件及其全部历史依赖的逐行语义审计。重点读取选择程序/协议、Torch runner/参考构造/回执、454 行数学稿、实现审计及 HX/theta/readout 的相关接口；没有重扫全仓或所有研究 heads。

| 证据类别 | 本报告可作的判断 | 不计入的执行结论 |
|---|---|---|
| 本子任务新执行 | 固定 Git 对象读取、文件摘要/JSON 交叉核对、检查记录计数；从已保存三列预测与目标复算 SSE/MSE/max-abs，并按已保存候选指标核对排序 | 没有调用实验入口、生成新数据、拟合候选、导入 Torch/NumPy/SciPy、运行 Rust 或联系远端执行 |
| 另一路上游执行 | 读取已提交的 Torch 49 项记录、选择实验结果、旧 HX/theta/readout 回执及 424 项独立审阅记录 | 不转记为本 root 新运行、当前 CI 完成或本子任务独立复现实验 |
| 本 root 已有 Stage B | 固定回执记录 neuron 348 passed / 0 skipped；三个直接消费者 all-target check exit 0；保留其测试源集合身份 | 不与上游 49 项、旧 theta 42 项或其他树上的 Rust 数量相加 |
| 本 root 并行 TemporalV2 | 该工作有单独冻结源码和独立执行/收集流程 | 固定目标中没有 `temporal_trace_v2.rs`；不把后续 V2 或 Colab 方法验证结果写入本快照的通过状态 |

Stage B 的实际命令、source-set SHA 和 348 项摘要见 [B 执行回执][B-TEST]；当前能力及保留边界见 [Cell 增量][CELL-DELTA]。本子任务只新增本文件，没有修改被审计源码、协议、结果、门限或其他文档，没有 commit/push、fix/fmt 或实验重跑。

## 2. 源码与 JSON 身份核对

下列 SHA-256 是本次从固定目标 Git 对象实际计算的字节身份，不是从 README 直接抄作验证结论。选择程序、协议、memory、lock、seal、开始标记与结果之间的引用全部匹配；lock 中完整候选记录与结果的 `all_candidates` 相同，选中权重与被选候选相同。

| 文件（相对仓库路径） | 固定目标的 SHA-256 |
|---|---|
| `tools/hcsn/direct_stem_20261227/upstream/model.py` | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |
| `tools/hcsn/direct_stem_20261227/upstream/config.py` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |
| `tools/hcsn/direct_stem_20261227/test_long_duration.py` | `14cf9b1f9bf22612c7dd3c77f2a77d36c71acab10eaf8a69abab650afbc09d0c` |
| `research/hcsn_rollover_theta_20261229/torch_qualification/runner.py` | `c82b1b65803f5b40064d4664c7a44b2f450f0e53f4b2f9c0aceacf6fefd74ae1` |
| `research/hcsn_rollover_theta_20261229/torch_qualification/REFERENCE.json` | `de45aaeda4db2b89a5373cdbb357ef557d34b1bf5c6ad0a064decc516f19598b` |
| `research/hcsn_rollover_theta_20261229/torch_qualification/MANIFEST.json` | `0a8dc9d8fed317ff59b7eca15075c8beae64cc9fa85610a70a811994c9f21d20` |
| `research/hcsn_rollover_theta_20261229/torch_qualification/BUNDLE.json` | `732be16114d4e4ad2317a396c3fbde807b79ab3cf083969a502d345f6c2abab9` |
| `research/hcsn_rollover_theta_20261229/torch_qualification/RESULTS.json`、`stdout.log` | `124f419f38ecdaf7a088b75363cf0b08cf17401f3f734cf3da6a9e0dd3fcc895` |
| `tools/hcsn/theta_memory_20261229/memory.py` | `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b` |
| `tools/hcsn/theta_edit_selection_20261229/qualify.py` | `e4bc701f791bfbe36dc3c05b4213c26439d56f2b42e51704ebb565e82d5f0dc0` |
| `tools/hcsn/theta_edit_selection_20261229/PROTOCOL.json` | `81681aff51d58f45a136e4a43e92a78cafcffbedd299d1ef22b85666ecacfefa` |
| `tools/hcsn/theta_edit_selection_20261229/SELECTION.lock.json` | `8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675` |
| `tools/hcsn/theta_edit_selection_20261229/RESULTS.local.json` | `41af96263173d9988b1f66db7290482249efc9b766ec3e8ace96842512bcccc5` |
| 原 `tools/hcsn/theta_memory_20261229/RESULTS.local.json` | `df5ff7df16b678f7ad5380891677e300cf4a4ea86de30c2536bc27cd6aac7af8` |
| `research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md` | `1b9e42bfb2a27aeecc24366494147985cd75148bb9bf84a0e0a244e94532812d` |

Torch bundle 的六个内嵌文件各自摘要正确，并与目标提交中的原路径或公开审阅副本逐字节一致；`SHA256SUMS` 的 11 项全部匹配。manifest、execution、reference、result 对源码身份的记录一致。实际 model/config/test 字节也匹配 manifest 所标注的历史执行源 `1466940fc26191200410096cf40a2a9f9c02e963` 的摘要。本次是对这些固定字节与回执绑定的核验，没有重新运行那个历史提交。[manifest][TORCH-MANIFEST]、[runner][TORCH-RUN]、[执行回执][TORCH-EXEC]

原 memory、原失败结果、修复后的 stem model、HX model/qualifier、HX readout qualifier 及 observable readout API 在 `caa… → 380…` 间均未改变。HX model SHA 为 `8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49`；observable API 的目标 Git blob 为 `da657b41854b7a69cb48e432234a4a27bd949eca`，与 HX readout 入口的固定依赖相符。因而本增量不能记为新实现了这些早已存在的接口。[HX model][HX-MODEL]、[HX readout 来源绑定][HX-READOUT]、[observable API][OBS-API]

## 3. Torch 49 项：有限 CPU 数值资格已补足，执行范围没有扩大

独立遍历公开 `checks` 得到 49 个唯一名称，49 条 `passed=true`，与顶层计数和执行摘要一致。各组最大误差直接由已保存记录汇总，与 README 一致：

| 实际组别 | 记录数 | 保存的最大绝对误差或结果 |
|---|---:|---|
| F32 五个仿射系数与四顶点不变域检查 | 15 | `4.6913534168524507e-8`；`rtol=atol=2e-6` |
| F64 五个系数与四顶点检查 | 15 | `1.7208456881689926e-15`；`rtol=atol=2e-11` |
| F64 加权标量的一阶导数 | 7 | `2.942091015256665e-15` |
| 同一加权标量的完整 2×2 Hessian | 7 | `1.19678711385518e-11` |
| 长区间 gradcheck / gradgradcheck | 2 | 两项 true |
| F32/F64 极长区间有限性 | 2 | 值、Jacobian、Hessian 有限 |
| 故意错误的比较器负对照 | 1 | `0.01` 系数扰动被拒绝 |

系数参考覆盖五个 duration `{0.05,1,100,1000,10000}` 与三个 drive `{-4,0,4}`。参考构造使用独立标量通道公式和 SciPy 矩阵指数；远端 runner 没有导入 SciPy。导数对照的矩阵指数路径复用实际 channel 函数，因此独立性限于积分路径，并非再次独立验证所有 channel 导数。它检查五个系数的指定加权标量对 `(drive_pre,time_pre)` 的导数；两项有限差分检查另覆盖完整五系数向量。[参考构造][TORCH-BUILDER]、[runner:75–177][TORCH-RUN]

极端区间测试使用 `drive_pre=-4,time_pre=0.2`，duration 由 sigmoid 选在 `[1e18,1e20]` 内；验收条件是有限性，不是该区间全域误差证明，也不是恰在 `1e20` 端点与矩阵指数比较。源码修复保留 signed Taylor 近零分支，改用较慢衰减缩放并屏蔽未选 Taylor 分支，确实针对旧 `0*inf` 路径。[实际公式:49–73][STEM-FLOW]

执行回执记录 Python 3.12.3、NumPy 2.3.5、Torch 2.9.1+cpu、单 CPU 线程、succeeded/exit 0、无重试和空 stderr。公开 result/stdout 实际同为 **34,132 字节**；回执的 **34,129 字节**是替换账户路径前的原始远端输出，两者摘要本就不同。当前公开字节与公开摘要匹配，不能拿原始字节数直接判定公开文件截断。本次未取得未脱敏原件，只有上游回执声明其唯一改动是路径前缀及 checks 未变；没有将这项声明升级为本子任务对原始远端流的独立读回。[execution:19–89][TORCH-EXEC]、[result:1196–1222][TORCH-RESULT]

**可更新的结论：**长 duration 修复已有源绑定的实际 Torch CPU 数值和自动微分证据。**保留的范围：**这是 adapted Torch-only runner，不是原四个 unittest 原封执行，不包含 HX/theta/readout qualifiers，不是 Rust、GPU/HIA/NPU 或端到端 stem 资格。CI 仅有 `2026-12-29 07:32:08 UTC` 的 queued 快照；本审计未查询其后状态。原脚本体约 `1.521728 s` 也不是相对其他架构的速度实验。[Torch 说明][TORCH-README]

## 4. 新读出选择：固定合成任务通过，原失败继续有效

协议是 151 个冻结指数特征、40 个训练点、两个旧读出锚点，六个 TSVD/无 ridge 候选加八个 ridge 候选。验证为 257 个日期，种子 `2026122901`；新留出为同一声明 log-uniform 日期分布的 1,024 个点，种子 `2026122902`。目标明确为 `erfcx(sqrt(t)) + 0.05*t*(t-0.2)/(1+t)^3`，不是未知任务目标。[协议][SELECT-PROTOCOL]

锁记录有 14 次 proposal 调用：13 次返回候选、1 次 API 拒绝，11 个候选通过训练/验证改善规则。依据保存指标重新按代码排序仍选中 `ridge_1e-8, rank_rtol=1e-10`。平局绝对阈值为 `1e-12 * max(baseline_validation_sse, float64_epsilon) = 1.614371850459571e-15`，只有该候选进入平局范围。没有重新求解或独立重现唯一 API 拒绝项。[选择代码:84–177][SELECT-CODE]、[锁文件][SELECT-LOCK]

| 同一新留出集上的读出 | SSE，1,024 点 | MSE | 最大绝对误差 |
|---|---:|---:|---:|
| 原正谱 baseline | `0.007055299586773188` | `6.889941002708193e-6` | `0.006720221012127381` |
| 原无正则候选 | `13.10392793915295` | `0.012796804628079052` | `0.6170764433641627` |
| 锁定 ridge 候选 | `2.0818442636662355e-11` | `2.033051038736558e-14` | `8.52941491102932e-7` |

本次只从已保存预测/目标用标准库算术核对这些指标，全部在相对 `1e-12`、绝对 `1e-25` 比较条件内一致，没有计算新模型前向。所选 SSE/baseline SSE 为 `2.9507524635369707e-9`，原无正则的同一比值为 `1857.3170108494517`；这两个比值是同一合成留出集的误差比，不是训练速度或语义能力倍数。[结果:7922–7960][SELECT-RESULT]

实际更新 L2 范数为 `0.010620826307789058`，上限 10；两个锚点的最大/L2 漂移均为 `1.1102230246251565e-16`，分别低于 `1e-10` 与 `1.1893121472468506e-10`。源码和保存记录确实使用物化后 `candidate-prior`、`K@candidate-K@prior`，不是只用理想增量。选择、结果与实际候选约束记录相符；所选权重有两个负值，最小 `-1.068653753523368e-8`。因此新读出不继承原正谱核的完全单调性或全时间域核误差保证。[memory:186–282][MEMORY-EDIT]、[实际候选门][SELECT-CONSTRAINT]

旧 81 点留出的 baseline SSE `0.000559764022414708`、无正则 SSE `0.9458473568062479`，以及 `heldout_quality_gate_passed=false`、`candidate_admitted=false` 均保持原字节。旧资格的 42/42 是数值/接口检查，不能改写成旧质量门已通过。新实验有自己的有限候选质量门 true，但 `model_activated=false`。不同点数的训练/验证/旧新留出原始 SSE 不用于跨划分的每样本优劣比较。[原失败:485–520][OLD-FAILURE]

必须继续保留三项已经由上游 README 披露的流程范围，不把它们作为本次新发现或另加准入任务：

- `PREREGISTRATION.json` 是外部工作流程记录；`qualify.py` 从未读取它，入口没有代码强制的预注册要求。
- 本地时间、seal 和目录独占 marker 支持当前封存记录的先锁定后评价，不证明任何环境都没有其他运行，也不是不可回写的外部时间戳。
- `evaluate` 在生成新日期前创建 marker，并只评估 baseline、旧无正则与锁定候选三列；一次性保护只在该输出目录内有效。结果 `counts.fresh_holdout_rows_generated=0` 继承选择阶段计数，实际留出数量应读 `fresh_holdout.count=1024`，不可将前者误读为没有评价留出。

这些判断来自 [代码:180–243、252–271][SELECT-EVALUATE]；[上游 424 项审阅][SELECT-REVIEW]是另一次保存数组核对，不是本 root 的新增 424 项测试。现有成功准确表述为：预固定网格与验证选择在这个固定解析目标上产生了通过新有限留出门的候选；它没有抹去原反例，亦没有证明任意旧输入保持、未知知识写入或基础模型训练可被替代。

## 5. 与已有 HX / theta / readout 接口的关系

| 已有接口或新增论证 | 本次可确认的进度 | 适用条件和不可合并的身份 |
|---|---|---|
| HX `features` → `frozen_step` → `sequence` | 已有可执行链，不只是设计建议；特征及其 Jacobian、冻结两状态流和实际序列总敏感度均有入口 | `x∈[1e-4,3]`，步长 `0≤dt≤1e4`；先检查停止域余量和 E/F/G 正性。F 是被选作神经 rate 的有限期限概率，G 是贴现首达量，不是物理 hazard/vanilla put |
| 新全局停止论证 | 从光滑粘贴候选补充单调性、全域非负性、停止区不等式和横截条件 | 正参数及候选根下要求 `αb≤P`、`(r+ℓ)αb≤C`；是充分域，不覆盖整个参数盒。浮点 margin/QUADPACK 后验估计不等于严格区间包围 |
| 非自治 renewal | 实数状态核在共同可测外部输入下，`[0,1]^2` 不变，收缩率至少 1/2，输入增益至多 2 | 固定恢复系数、输入三通道在 `[0,1]`；全网络 residual/projection、不同或状态依赖时钟、同层反馈和整数 TemporalTrace 不能直接继承 |
| theta `step` 与 `lowpass_step` | 两个不同输入约定已经分别实现，均不能再写作尚待创建的接口 | 原 `dq=-ωq+drive` 的卷积增益为 `Σw(1-exp(-ωT))/ω`；独立低通 `dq=ω(value-q)` 才是单位 DC 增益。原解析目标核 rρ(t) 的无限时域 L1 增益不有限；有限模式库的 Σw/ω 有限 |
| `preserved_readout_proposal` | 已有固定特征零空间/最小二乘与 ridge 候选，并检查实际 F64 保留和范数门；本次增加预固定选择与新留出 | 只保护声明的有限保留行及其线性张成空间；有符号读出、特征/时钟变化后的旧等式、目标可达性和质量各自有条件 |
| HX → `solve_observable_readout` | 已有 24 条、每条八段的实际 HX 序列，形成 `(final b, final ready, total events, 1)`；固定 API 的完整概率求解、有限行保护与错误坐标/改变动力学反例存在 | 七分类目标及 prior 人工构造，七个 softmax outcome 不是七个 Cell family。要求完整有限概率、共同特征坐标及数值秩；不是自然语言知识到目标的映射 |

源码依据：[HX model:26–156][HX-MODEL]、[原卷积/低通:65–109][MEMORY-FLOW]、[显式/窗口构造:122–183][MEMORY-CONSTRUCT]、[可观测读出:42–61][OBS-API]、[HX 实际接口调用:65–177][HX-READOUT]。数学条件见 [停止域:11–152][MATH-STOP]、[renewal 与参数梯度:156–287][MATH-RENEWAL]、[记忆/时钟/反馈:333–437][MATH-COMPOSE]。

特别应区分：Torch 49 项测试的是 direct-stem 中已有的 Erlang channel/affine integrator；它没有调用 HX 特征链、theta 模式库或 observable readout。两条链共享可讨论的 renewal 结构，不共享一次测试的执行身份。

数学稿中的独立 gain 数值记录与其 JSON 一致：1,000 个冻结映射、4,000 个角点、50 对各 100 段切换轨迹；最大 semigroup/state/count 比值分别为 `0.9999988839929096`、`0.8321351990922233`、`0.7791926054084787`，不变域超出量 0。这里只核对记录与文字，不重新执行 `renewal_gain_check.py`，也不把有限样本代替全局证明。[gain JSON][GAIN-RESULT]

theta-theory 另一仓库的更新、PFT/HIA R17 的性能与失败摘要，是上游另作的固定版本观察；本次没有重开该仓库全文或重跑对应实验。其离线历史压缩结果不能计为已实现的在线 HCSN 更新器；HIA 的特定浮点 profile 不能计为已实现整个 HX/theta 数值链。[theta 来源范围][THETA-DELTA]、[PFT/HIA 观察范围][PFT-HIA]

## 6. 七功能族与 shared stem 的进度更新

固定目标中的 `CellFamilyV1` 为七个功能族，11 roles 形成 17 个允许的 family/role 绑定；Communication 必须由某个具体 family 承载。`CellMixedKernelV1`/checkpoint 仅列 Sparse 与 Temporal V1，分区内禁止换 kernel。这个主线基础来自此前研究实现的集成，并不意味着有七种专属生物细胞模型或七种学习算法。[角色:25–62][CELL-ROLE]、[mixed:21–79][CELL-MIXED]

| 功能族 | 可据本增量更新的工程进度 | 该增量未关闭的边界 |
|---|---|---|
| PER / Representation | 固定特征、坐标身份和改坐标失配有明确可执行接口 | 没有新增自然模态 encoder、跨模态表示质量或角色专属学习证据 |
| MEM / MemoryRead | 正指数模式、原卷积与低通语义及有限精度限制可定位；typed checkpoint 基础已在 main | 151 模式 F64 原型没有自动成为持久 MEM owner、原生机器 profile 或无限长期精确记忆 |
| PRED / Predictor | 已知标量目标的新留出误差改善是真实保存结果 | 不是未来真实 outcome 的校准、闭环预测质量或不同目标分布的泛化 |
| CTRL / Value / Decision / Planner / Router | HX 准入和状态增益论证可约束候选数值域 | 没有新增普通 Agentd typed 策略、实际路由收益或全网络反馈稳定保证 |
| VERIFY / Evaluator | 源绑定、有限数值检查、实际候选保留门和错误比较器控制更完整 | 数值通过不授予采用/效果权限，外部登记也不变成 owner 强制门 |
| ACT / ActionProposal | 原 HCSNStem 的 raw head 输出合同与 Cell 执行边界仍清楚 | 没有新真实 effect、完整宽度 provider 安装或机器 ABI/恢复资格 |
| LEARN / Plasticity | 固定特征上的受约束直接求解与验证选择有可复用代码和局部质量证据 | 不提供未知目标、全局 credit assignment、表示变化后的普遍保持或完整 RSI 采用闭环 |

shared stem 的实际类接收 event/latent 输入，返回 raw head 值；其源码明确要求外部 head 语义、显式量化 schema、范围和来源，不从列号推断标签或 action。49 项 runner 只调用局部系数及导数路径，没有执行 `HCSNStem.forward` 或普通 Agentd 安装。因此，进度应写为“状态核的数值证据增强、固定读出选择有效、主线已有 typed owner 基础”；不能写成“共享干细胞已具备七族任务能力”。[HCSNStem:181–207][STEM-HEADS]

基线集成保留的专用 MEM owner、split/CJ04/profile、decision-input 和 Agentd typed 策略边界没有因这 9 个提交而消失。Temporal V1 的量化停滞已被当前 Cell 增量说明承认；本 root 的 V2 应按自己的源码、证明及测试单独更新，不追记给此处历史 snapshot。[当前集成边界][CELL-DELTA]

## 7. 明确发现与需纠正的表述

| 严重性 | 固定来源与具体问题 | 本报告采用的纠正口径 |
|---|---|---|
| P2：科学摘要范围 | [总览 README:19][OVERVIEW] 写“股权全域为正”；[正文 MATHEMATICS:73,102–123][MATH-STOP] 实际证明继续区严格正，停止区延拓为零 | 写作“股权全域非负、继续区严格正、停止区为零”。这是摘要范围过宽，不是正文最优停止证明失效或数值结果失效 |
| P3：历史来源指针 | [renewal_gain_check.json:4][GAIN-RESULT] 与[脚本:72][GAIN-SOURCE] 仍写 `HX_GLOBAL_RENEWAL_THEOREMS_ZH.md`；[独立审阅:71][OLD-REVIEW] 对应旧名、旧摘要 `ffc5937b…`，当前发布稿为 454 行 `MATHEMATICS_ZH.md`、摘要 `1b9e42bf…` | 将该字段读作历史工作文件名；当前证明直接引用本固定目标的 MATHEMATICS。不能把旧审阅摘要当成当前全文逐字节审阅证明；不改写旧回执 |

发现范围内未见需要阻断已保存有限数值结果引用的源码/JSON 身份矛盾。上表的科学措辞和来源范围已在本文件纠正；没有修改上游原文，也没有据此要求重跑既有实验。

原文已经明确披露的预注册范围、同目录 marker、signed readout、CPU-only、CI queued 历史快照和 synthetic-only 限制应继续随结论引用。扩大为不可回写注册、全局知识保持、全网训练优势、完整七族能力或 RSI 闭合，均超出本次证据。这里登记的是有范围的研究进展，不是新的生产准入。

## 固定来源

以下全部链接固定到本报告目标完整 Git SHA；行号属于该版本。旧执行源提交、旧审阅摘要和外部仓库观察另在正文保留原身份。

[B-TEST]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/cell_system_review_20261229/typed_integration/TEST_RESULT.json#L42-L108
[CELL-DELTA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/LATEST_CELL_DELTA_ZH.md#L3-L30
[TORCH-MANIFEST]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/MANIFEST.json#L1-L14
[TORCH-RUN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/runner.py#L38-L198
[TORCH-EXEC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/EXECUTION.json#L3-L89
[TORCH-RESULT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/RESULTS.json#L1196-L1222
[TORCH-BUILDER]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/reference_builder.executed.py#L40-L117
[TORCH-README]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/torch_qualification/README.md#L5-L66
[SELECT-PROTOCOL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/PROTOCOL.json#L1-L119
[SELECT-CODE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/qualify.py#L84-L177
[SELECT-EVALUATE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/qualify.py#L180-L271
[SELECT-LOCK]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/SELECTION.lock.json#L1-L12
[SELECT-RESULT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/RESULTS.local.json#L7922-L7960
[SELECT-CONSTRAINT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_edit_selection_20261229/qualify.py#L64-L81
[SELECT-REVIEW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/SELECTION_INDEPENDENT_REVIEW_20261229.md#L5-L73
[OLD-FAILURE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_memory_20261229/RESULTS.local.json#L485-L520
[HX-MODEL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/hx_renewal_20261229/model.py#L13-L156
[HX-READOUT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/hx_readout_20261229/qualify.py#L22-L177
[OBS-API]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/parameter_field/observable_readout.py#L42-L61
[MEMORY-FLOW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_memory_20261229/memory.py#L65-L109
[MEMORY-CONSTRUCT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_memory_20261229/memory.py#L122-L183
[MEMORY-EDIT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/theta_memory_20261229/memory.py#L186-L282
[STEM-FLOW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/direct_stem_20261227/upstream/model.py#L49-L73
[STEM-HEADS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/tools/hcsn/direct_stem_20261227/upstream/model.py#L181-L207
[MATH-STOP]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L11-L152
[MATH-RENEWAL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L156-L287
[MATH-COMPOSE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L333-L437
[GAIN-RESULT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/renewal_gain_check.json#L1-L25
[THETA-DELTA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/THETA_MAIN_DELTA_ZH.md#L3-L60
[PFT-HIA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md#L3-L31
[CELL-ROLE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_role.rs#L25-L62
[CELL-MIXED]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/codex-rs/hepta-neuron/src/cell_mixed.rs#L21-L79
[OVERVIEW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/README.md#L15-L26
[GAIN-SOURCE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/renewal_gain_check.py#L69-L92
[OLD-REVIEW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/380dc7fabb66e6516cfb79bb6a2a55d2039009fe/research/hcsn_rollover_theta_20261229/INDEPENDENT_REVIEW_20261229.md#L56-L73
