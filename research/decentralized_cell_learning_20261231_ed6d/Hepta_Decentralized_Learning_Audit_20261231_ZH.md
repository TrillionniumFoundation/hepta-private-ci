# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

R2 当前研究报告 V13 · 2026-12-31（America/New_York）  
完整主线清单：hepta-private-ci `1ca1fefeb8d2adc5b60568a5f84cd629e53ae446`；Trillionnium-Chain `660e56ddb933c9a30740599d86ea932d07dc6f5e`。源码候选及既有执行各自绑定独立版本，不能互借资格。

## 1. 当前判断与实际新增成果

**可实施的路线已经相当明确：经授权的可见 Agent/MCP 轨迹 → 版本化 Cell 局部学习 → 独立任务评价 → 原 owner 采用 → 后继真实使用 → 多运营商保管与结算。现有仓库有实质代码和有限执行结果，但还没有完成这一整条链，也没有证明用户越多就会自动形成更强 foundation model。**

本轮新增的内部仿射算子编辑、有限 Markov 平稳编辑、R19 四状态物理 reset 投影，已经分别完成三次独立、预冻结、无自动重试的精确控制。它们证明了可利用结构直接计算的具体更新及其边界；没有用这些有限数学结果替代真实模型质量、原生采用或系统收益。

| 本轮对象 | 实际结果 | 精确范围 |
| --- | --- | --- |
| 内部仿射 rank-one 编辑 v2 | 9/9 组，330 个断言；Python Fraction；一次执行 | 固定有限仿射电路、稳定域、保护目标、共享输出耦合及原始参数惩罚反例 |
| 有限 Markov 编辑 candidate001 | 7/7 组，2,109 个断言，39,201 个语义步骤；V8 BigInt；一次执行 | 固定 2/3 状态核、平稳读出、可达域、残差与固定持有时间扩展 |
| Circuit 临界性与切换 | 原一次执行 15/15 组，2,164 个断言；完整源和 RESULT 继续保全 | 有限比较系统与反例，不是实际神经图或网络测试 |
| 快速特征 codec | 原一次执行 21 组控制；三档共 15,747 次决策保持 | 同一已曝光 5,249 行；完整流节省约 39.64%–46.76%，没有新样本泛化 |
| 最新完整主线清单 | 43,262 个 blob，7,036 个含 root 的 tree 路径，6,568 个唯一 tree 对象身份一致 | 全路径/对象完整，不声称每行都完成语义审查 |
| R19 四状态物理 reset | 6/6组、533个断言，原一次执行 | 固定有限投影；真实中间reset不等于端点仿射混合 |
| 原连续物理过程 | 再生公式、Poisson缓存、投影误差与多项式矩优化推导已读审 | 0新连续模拟、0原生优化器，不借有限投影通过数 |
| HMCELL3 新 RunStart 消费者004 | 17路径、8个拟新方法；六阶段已在隔离目录实际应用，19/19目标源相同 | Bazel原门已启动、结果待定；0 Rust测试/采用，默认关闭 |
| Native来源侧车001 | 6路径、4新方法与2fixture迁移；独立补丁重放和旧门逐字核对 | 0编译/执行；后继输入及实际评分仍在接线 |
| Chain C32 计量诊断 | 6路径、18个拟新方法；ROG隔离基线准备中 | 尚无新测试终态；C31原任务已恢复为exit1/4个boundary失败 |
| CI 并发修复 | PR #8906 已推至 2641e0f；原 required 检查正文保持 | 新 architecture 两个资格 job 仍为 queued，没有通过结果 |

本次续进实际始于 **2026-12-31 08:33:04 纽约时间（13:33:04 UTC）**。此报告编制时尚未达到 20 小时；没有创建按小时续研任务，没有用长时间空转或重复实验充当研究。工作仍在推进，所有 blocker 未闭合。

前版完整细节保留于[固定 V10 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91af880cfe880292e73ef0c508ea3019c29456b7/research/decentralized_cell_learning_20261231_ed6d/Hepta_Decentralized_Learning_Audit_20261231_ZH.md)。当前文件集中说明最新结果；旧结果、失败、源码与执行记录仍保留在原路径和 Git 历史中。

## 2. 双仓最新进展：清单、源码、实际执行分开

### 2.1 Hepta 最新完整范围

1ca 主线共有 **50,297个非root条目：43,262个blob、7,035个子tree、0gitlink**。逻辑文件字节总和1,051,520,529B，按每条路径累计。7,036个tree路径对应6,568个唯一tree对象，身份重建不匹配0；完整清单不等于逐行语义审查。

相对上一完整a968 cut，新增834个blob、修改3个、删除0个，共837个blob路径/1,027个含tree条目变化。根目录只有research和tools变化，**codex-rs子树相同**。27次增量tree读取均未截断。

完整JSONL为9,940,395B，SHA256 `47bc033f046c51bbbf8b2187c8f23ebdc6e30ed92ea75f838f856bfc18fffbe0`。恢复时核对已发布a968原gzip分片、合并字节、CRC及完整解压身份；由原树与新完整对象重建1ca。没有用compare被截断的300项列表冒充完整差异。见[完整新清单](R2/latest_1ca/COMPLETE_INVENTORY_MANIFEST.json)、[全部差异](R2/latest_1ca/DELTA_FROM_A968.json)、[新增tree原件](R2/latest_1ca/INCREMENTAL_TREE_OBJECTS.json)。完整文本尚未另存新Library版本；已发布原a968分片和增量足以重建该固定树。

### 2.2 新主线的 HCSN 与 NDU 成果

对 a968 新增理论、实现及原结果进行固定来源审阅，结论如下。

| 路线 | 已有证据 | 仍然开放的边界 |
| --- | --- | --- |
| 任意先验停止场 | 已知静态二元观察律上的有限赔率轨道、Bellman 解；32/64 位两个独立 profile | 自然轨迹的观察模型识别、跨 profile 兼容与真实当前性 |
| 有限观察额度 | 原单次 6,328/6,328 检查，53 个主要头、536 行；H 实测 0、1、3、6 | H=64 是允许上限，不是本次已测范围；没有真实 owner 额度/截止资格 |
| 有限终端效用 | 原 15 头、44 行、166 个 Q；13 次编译及 2 次正仿射目标变换 | 目标变换保持策略，不是同目标收益或学习新能力 |
| 多观察通道 H/M 缓存编辑 | 有限窗口、proper 策略、完整 Bellman 校验的条件理论 | 本次范围内没有对应已运行实现；单通道三对角优势不能直接搬用 |
| NDU TV24 | 原 24 候选调用：10 返回、14 拒绝；10 独立参考；原终态 exit 0 | 固定精确律/CDF，不是耦合非线性 NDU 全局极值或自然收益 |
| 两矩核、TV104 适配 | 原两个 ordinary unittest 各 8/8，通过日志和终态已读 | 51/21 个 API 位置是静态计划，不是新增动态计数 |
| 有号联合DAG/TV104-DAG | 原ordinary分别8/8、10/10，终态已读 | 固定有号联合语义，不是自然数据或全部动态策略 |
| approximate inner gap | 原22候选：8返回/14拒绝，8独立参考、原终态exit0 | 真实MP1/P256 future producer仍未接通 |
| 原四模态执行器 | FourRegistry、JointForward、JointOwner 及旧目标实际动作/恢复证据 | 新 P256 目标、配对自然数据、真实未来 producer 尚未接通 |

HCSN 的 64 位 loader 会重求解；32 位及有限效用 loader 重建对象并核 Bellman 行。成本与运行时身份不能因同名而合并。跨实现 16 案例对照在该 cut 只有派生摘要，原 JSON 尚未上传；原 Colab 请求的 allocation/execution/release 仍 UNKNOWN。

本根线程完整读取 NDU 当前架构、多个 README、TV24 参考摘要/接受/终态、两组普通测试 stderr/终态，未重跑原科学。HCSN 子审阅另有 29 个固定 blob 的完整/选段范围索引。见 [HCSN 增量审计](R2/latest_a968/MAIN_A968_HCSN_AUDIT_ZH.md)、[NDU/Cell 复核](R2/latest_a968/NDU_CELL_REVIEW_ZH.md)。

1ca 新增审读还确认：leaf9、Q32桥10、frozen family6均有各自原ordinary通过终态；计划API数量不是动态计量。Gap22实际829 attempted/824 completed primitives、1,683/1,681 checkpoints，失败前费用全部保留。新矩形下界与同点Gap11仍为source-only，不能借Gap22结果。当前tabular检索已有predict→排序→context数值消费；新Memory logits进入Intuition是另一缺口。完整来源/范围见[1ca NDU审计](R2/latest_1ca/NDU_CELL_ROOT_AUDIT_ZH.md)和[HCSN/PRED/Memory增量审计](R2/latest_1ca/HCSN_MEMORY_AUDIT_ZH.md)。

关键工程事实是：普通 Cell 决策仍按合法候选 activation 选一个输出；带有 ndu_snapshot_digest 不等于执行 M20。已有研究用组合接口也不是普通 Agentd 已采用新全局目标。源码存在、固定小模型最优、自然任务净收益是不同完成项。

### 2.3 Chain 当前范围

Chain main 仍固定于 `660e56dd`，实际集成切片在 [PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)，C30 source=e415a434、metadata=720d318e。原 34/34 publication 与 44/44 source 控制保留，旧 57 项没有重跑。

**原 16-worker、4 秒压力确认门尚未通过，HOLD_NO_GO 保持。** R3 已定位本地 History 重放、资源等待及未覆盖尾段；七个 submission ACK 不是独立确认成功。C31原job `1a2ce18f20a-13a23-5e95` 已找回authoritative终态：**failed、exit1**，完整supervisor stdout2,718B、无截断、stderr0。三组原门分别44/44、16/16、44/44通过；project boundary242方法有4失败。可见失败因目标负控前先触发“incomplete explicit v31 publication paths”；完整独立gate日志和原源身份继续恢复。这不是压力门通过，也没有重派原任务。见[原status与stream](R2/chain_c31/ORIGINAL_JOB_RECOVERY.json)。

新 C32 只补真实计量接口：同一 caller Instant epoch、同步 parse/import 外侧的累计进程 CPU 计数器括号、Linux 实际 PID/TID/starttime/namespace 端点、五阶段及尾段覆盖。该差值只作为声明累计计数器语义下的包含窗口；精确 request CPU、物理 CPU、child/deferred 覆盖不作推定。原四阶段PhaseCost、容量、截止和最终资格门没有放宽。C32的18方法正在ROG隔离来源准备；当前没有测试成功或新压力执行。

## 3. 去中心化轨迹学习应怎样接入现有系统

### 3.1 数据入口和因果条件

观察对象是用户授权的可见输入、输出、工具调用、工具返回、错误和最终反馈。MCP 事件、transport delivery、模型实际输入、decision cohort 是不同事实；当前的可见集合不能自动证明模型消费过全部成员，也不能恢复其他模型未提供的内部推理或权重。

现有 cohort candidate004 已写原 Core response owner 到 AppServer 的 21 路径接线，9 个拟测试方法尚未原生执行。并行 R3 callback-history 有其自身固定源 64/64 记录；本根线程没有重跑，也没有把它与旧公开 MCP V2 的 243 项合成新候选通过数。

一条可训练样本应由原输入/决策 owner 绑定实际可见前缀、模型/工具版本、授权范围、延迟 outcome 和缺失状态。不能把未来结果提前放进输入，不能把未观察的反事实动作当成同质量标签。工具轨迹主要教会条件动作、恢复和格式；是否获得语义能力仍取决于数据覆盖、表示和真实评价。

### 3.2 Cell 不是一个新的独立服务进程

保留现有 Agentd、single writer、learning/artifact owner、Supervisor 和操作恢复。大量 Cell 在同一宿主内共享 encoder、buffer 和不可变版本快照，数值热路径不为每个 Cell 启动 daemon/MCP 或逐步访问链。

新 Cell 需要明确：输入/输出与状态 schema、数值单位、clock epoch、完整参数元组、编辑掩码、局部学习信号、成本、checkpoint、版本转移和失败行为。当前七功能族、十一角色、十七合法绑定可继续使用；实例数由同预算收益决定。

| 功能族 | 优先职责 | 实际需要检验的改进 |
| --- | --- | --- |
| PERC | 共享表示与输入编码 | 跨来源语义对齐、压缩后的任务充分性 |
| MEM | 精确检索与神经读出 | 保持事实/撤销、检索排序、容量与干扰 |
| PRED | belief、时间状态、结果预测 | 校准、多步预测和漂移下保持 |
| CTRL | 价值、路由、规划、停止 | 同一目标与全成本下的实际动作选择 |
| ACT | 有界动作提案 | 原 effect owner 的真实终态与恢复 |
| VERIFY | 独立任务评价 | 未曝光未来任务、最差子组和保持 |
| LEARN | eligibility、局部编辑、候选生成 | 原始目标改善、实际候选字节和失败回滚 |

统一的是计算与所有权合同，可以保留连续/事件态、精确离散控制态和精确记忆三种数值语义。HCSN 不因名称或仿生外形自动成为唯一通用干细胞。

### 3.3 当前正在补的真实采用接口

生命周期审计确认：CellPopulationRun 冻结完整有序 definition 表；reset 保留旧 definition；Sparse split_state 是纯数值 payload，不是升级授权。Temporal 专用 genesis 不能直接用于 HMCELL3 更换模型。共享 CLI bootstrap 已存在，但所读 compose 没有把 parameter plasticity 资源接入；programmatic 同 live writer producer 则确实存在。

新Memory RunStart candidate004已修复003审出的三项源级问题：HMCELL3 bias槽位、port重入可能Sparse回退、完整legal candidate-set未绑定。原003及错误原件保留；004共17路径、8个拟新方法，独立全文静审已完成，Recover仍无新测试覆盖。

原认证/持久RunStart → State当前检查 → 默认None的host provider → 完整原record/canonical snapshot/Cell表 → 原AuthBus/Fleet复核 → 原bounded runner → HMCELL3 forward → 原Cell prepare/infer/decide/commit → neural receipt。

原model_tuple_digest、prompt_registry_digest、artifact_set_digest语义保留。support descriptor通过原artifact manifest与独立VerifiedArtifactSelectionV1绑定，完整候选集在support/frontier与实际调用双入口重验。CURRENT失败关闭缓存；部分已提交前缀保留；UNKNOWN/pending不重新数值派发；同run重试读取原receipt。默认关闭，尚无真实采用。

六阶段A/B/C/D/E/E2增删分别281/229/174/322/428/224行，根文本重放与实际隔离git apply均完成。实际19/19文件与冻结后像一致（004的17加前件2fixture）。准备检查因两个旧fixture末尾空行exit1，原失败保留。官方Bazel9.0.0身份已核，精确`just bazel-lock-update`首次任务已launch；尚无锁生成成功终态、Rust编译或测试成功。原test→fix→fmt顺序保持。

**实际输入仍是objective_function字节，输出是神经trace；尚未证明Intuition评分数值依赖新logits。** 新[Native来源侧车001](R2/native_intelligence_source001/DESIGN_ZH.md)已写6路径/4新方法：原非幂等dispatch ACK后冻结实际NativeRequest、持久dispatch和完整ACK；同control完成settle后才把只读侧车附着到opaque turn。根独立重放完整/分阶段补丁，6后像相同，原ACK门、冷重放块、V1摘要块逐字保持；这仍是source-only，0Rust/native。

侧车只供后继另一次已授权RunStart读取。原Objective/完整RunStart与terminal ACK body没有凭空补齐，也没有把完成后的结果塞回本次动作前输入。State旧request克隆与worker effectiveRequest之间的传递仍需贯通，且Q24/Q32不能替代效用单位或校准。见[精确source→score映射](R2/memory_next_run_candidate004/SOURCE_TO_SCORE_ZH.md)。

见 [固定生命周期审计](R2/memory_lifecycle/LIFECYCLE_REVIEW_ZH.md)、[修正后的原字段合同](R2/memory_next_run_contract_002/CONTRACT_ZH.md)。同 run 热迁移另需真实 drain、持久 fence、状态迁移、新 writer 与路由交接；新开文件不是恢复。

## 4. 最新权重编辑能替代 BP 到什么程度

### 4.1 四类问题应采用不同方法

| 问题 | 合理的直接方法 | 不能由此推出的结论 |
| --- | --- | --- |
| 固定特征线性读出 | QR/RLS、约束最小二乘、LP/二次规划 | encoder 已学会全部语义 |
| 固定有限控制模型 | Bellman、策略迭代、缓存占用统计 | 自然观察模型正确、模型识别免费 |
| 已知稳定算子局部方向 | resolvent、rank-one/Woodbury、参数场反演 | 任意大步改变、任意拓扑仍精确 |
| 一般 encoder/decoder 与结构 | 局部训练、投影、梯度或混合优化的公平比较 | 当前已取得全面无 BP 优势 |

不用网络 BP 不等于没有优化或全局信用：求线性系统、枚举/策略改进、构造目标、定位修改、验证和保护任务都要计算。对共享输出目标，局部“各自最优”也可能相互冲突。

一手材料阅读得到：COLA 官方实现仍有局部 autograd、proxy loss 和 Adam/SGD；RLSEdit 的目标向量求解有 Adam/backward；Forward Projection 的局部投影/ridge 有明确标签与表示条件；DISCO 冻结视觉骨干并训练 LoRA/router，不是语言 foundation 已涌现；所读 M-ORE 官方固定仓只有说明/许可，不能据它声称算法复现。

来源：[COLA ICML 2026](https://proceedings.mlr.press/v306/wang26be.html)、[COLA 官方固定源](https://github.com/Criticality-Cognitive-Computation-Lab/COLA/tree/837b945db9dbb599d03a27bc0745d81d80182ceb)、[Forward Projection 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12988171/)、[FP 官方固定源](https://github.com/robertoshea/forward_projection/tree/29ea819e1661db8d3e4e683fe0beec5ffb321fc7)、[DISCO 预印本](https://arxiv.org/pdf/2609.36770)、[M-ORE ICML 2026](https://proceedings.mlr.press/v306/li26ji.html)。本轮没有运行这些外部大模型复现实验。

### 4.2 本轮完成的内部算子编辑

固定 \(x=Ax+b\)、\(R=(I-A)^{-1}\)，编辑 \(A_t=A+tuv^\top\)。在预先给定的可逆/稳定域内，令 \(p=Ru\)、\(\alpha=v^\top p\)、\(\beta=v^\top x_0\)，则

\[
x_t=x_0+\beta\,\frac{t}{1-\alpha t}\,p.
\]

变量 \(z=t/(1-\alpha t)\) 将同一固定电路、多输入的固定输出目标转为一维二次问题；保护任务也可形成区间交集。对 \(\lambda z^2\) 有直接投影解，但 \(\lambda t^2\) 是另一目标。实际反例中 \(t=1/9\) 的 \(z^2\) 最优点，在原 \(t^2\) 目标下被 \(t=1/8\) 改善；没有把四次驻点求根当作已执行。

九组原运行还验证多边耦合：两条相反边各自按 \(t=1/4\) 更新，独立预测为 \((5/4,5/4)\)，实际联合状态为 \((4/3,4/3)\)。即使状态方向解耦，共享输出目标也可能需要联合优化。不能把两个 Cell 的单独改进直接相加。

原 source SHA256 为 `9d9f06e118e2447afb8842caa492bf38ab7d35deb3a8b872a31ec6adfab3a8cd`；RESULT 为 116,552 B，SHA256 `033ed2bcd679027e02b1b0f8a75eedfbca66ecc8b277febaffafbfc0923e5088`。科学 CPU 17,566,482 ns、wall 18,492,530 ns、max RSS 15,872 KiB；外层含启动回收约 168,546,914 ns。执行 1 次、自动重试 0、模型/用户/native/owner 调用 0。

[完整源和原执行](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md)保留旧版及修订。发布清单曾把 string 错传给接收 byte-array 的 Git 身份函数，27 个元数据 ID 随后前向更正；源字节、SHA256、实际结果和远端内容未变。旧新映射保留于 PUBLICATION_IDENTITY_CORRECTION.json，不能抹去该更正历史。

### 4.3 本轮完成的 Markov 平稳与持有时间扩展

原 R19 的 \(Q\mathbf1=\mathbf1\)，因此不能把 \(I-Q\) 当作严格收缩可逆系统。对不可约有限行随机矩阵，令

\[
\pi Q=\pi,\qquad Z=(I-Q+\mathbf1\pi)^{-1},\qquad
Q_t=Q+tuv^\top,\quad v^\top\mathbf1=0.
\]

写 \(h=v^\top Z\)、\(a_0=\pi u\)、\(\alpha=hu\)，在已准入区间内：

\[
\pi_t=\pi+\frac{ta_0}{1-\alpha t}h.
\]

矩阵非负域、不可约性和分母分别检查。不同上下文通常有不同 \(\alpha\)，不能统一使用一个响应坐标。固定奖励下平稳均值可线性化，但改变模型/奖励/clock 后须重新推导。

固定正持有时间向量 \(\tau\) 的时间平均收益为 \(\eta=\pi r/\pi\tau\)，它与每步平均 \(\pi r\) 不同。两状态实例在同一更新后分别为 \(1/3\) 和 \(1/2\)。若改变跳率通常也改变持有时间，就不能继续借固定 \(\tau\) 的结论。

原七组只执行一次，标识 `markov_rank_one_candidate001/functions_v8_001`。26 次候选、23 接受/3 拒绝；25 次独立线性 oracle、24 成功/1 奇异；2,109 个断言与 39,201 个语义步骤保留。RESULT 32,409 B，SHA256 `b3bdaf4972e6fa6353c16323e60313cfc884e07869c0ada79c3c559e0d19d688`。V8 墙钟观测科学 13 ms、外层工厂加运行 15 ms；CPU/RSS 未测量，不借 Python RLIMIT 的资格。

见 [Markov 理论](R2/markov_rank_one_candidate001/THEORY_ZH.md)、[固定持有时间扩展](R2/markov_rank_one_candidate001/FIXED_HOLDING_TIME_EXTENSION_ZH.md)、[原运行](R2/markov_rank_one_candidate001/ACTUAL_READOUT_ZH.md)、[独立执行后核查](R2/markov_rank_one_candidate001/execution_v8_001/POSTRUN_INDEPENDENT_REVIEW.json)。

### 4.4 从抽象矩阵推进到原 HCSN 的真实 reset 参数

新推导沿原 R18/R19 物理公式，固定 \(D,\beta,\kappa,h,q>0\)，只改变 reset 位置 \(a\)。以共同标号的活动/年龄状态和同一有界输入比较，原完整 resolvent 满足

\[
R_q^{(a_1)}-R_q^{(a_0)}
=k_{q,h}\otimes(\mathcal r_{a_1}-\mathcal r_{a_0}),
\quad
\mathcal r_a=\frac{F_f(a)+\ell(a)G_g}{1-e^{-qh}\ell(a)}.
\]

分母至少 \(1-e^{-qh}>0\)。固定同一空间投影后，得到来源明确的 \(Q_{a_1}-Q_{a_0}=uv^\top\)，且 \(v^\top\mathbf1=0\)。因此可以计算真实两个 reset 端点的投影平稳变化。

这不是生成元的 rank-one 结论；改变 D/β 一般是无限秩微分扰动。中间确定位置 \(a\) 也一般不沿端点矩阵弦线。若另行允许每次随机选择两个 reset 位置，则混合概率 \(p\) 与弦线坐标是明确的非线性映射
\(s=pB_1/[(1-p)B_0+pB_1]\)，而不是 \(s=p\)。该随机规则属于一个新模型合同。

不同 reset 的 \(C_0\) 商图粘合也不同，不能无声明识别为同一 Banach 空间。每个 q 的 resolvent 差秩一不推出固定物理 T 的传播差秩一；确定不应期不能由有限固定 CTMC 隐藏阶段精确代替。独立 CTMC 稿同时区分 q-resolvent、uniformization 和固定时间指数；增加虚 Poisson 步不能产生新增 useful work。

[完整 reset 推导](R2/physical_reset_bridge/RESET_PARAMETER_BRIDGE_ZH.md)、[CTMC 扩展](R2/physical_reset_bridge/CTMC_GENERATOR_BRIDGE_ZH.md)、[范围勘误](R2/physical_reset_bridge/CTMC_SCOPE_CORRECTION_ZH.md)和主审记录已固定。四状态原物理参数控制现已按冻结源唯一执行：6/6组、533个断言，5,755个有理数构造、4,414次算术、20,911次GCD迭代。科学Date.now观测11ms、外层13ms，CPU/RSS未知。真实reset中点与端点弦线不共线的精确minor为−466/9765；显式随机reset的p=1/2对应弦线31/59。它只证明原固定投影，0native/model/用户/owner采用。见[原完整执行](R2/r19_reset_four_state_candidate001/ACTUAL_READOUT_ZH.md)。

### 4.5 原物理长期目标、投影误差与多项式矩

新的[再生推导](R2/physical_regenerative/THEORY_ZH.md)直接使用活动生成元`(D f''−β f')/s`、命中0后确定不应期h再reset到a。原周期均值为T=h+sa/β，Green密度为K=(s/β)[exp(−b max(y−a,0))−exp(−by)]，b=β/D。物理奖励是周期奖励/T，不能拿嵌入跳链平均或有限投影平稳分布代替。

对分段常奖励，在每一共同分区内R=Aa+B exp(ba)+C；H=R'T−RT'满足H'=R''T，所以非平坦时至多一个内部驻点。线性保护边界最多两个。Poisson缓存003另对固定有限投影共享基线方程，完整最终舍入误差已列明；原001记号冲突及002修正保留。

[投影桥](R2/physical_regenerative/PROJECTION_BRIDGE_ZH.md)给出`ν=µΠ`与`ρ=||νQ−ν||₁`，再由共同小化系数δ获得`||πQ−ν||₁≤min(2,ρ/δ)`，同时计分区、尾部与奖励逼近项。δ很小时界可能无用；当前没有计算实际ρ或宣称新精度达标。

[多项式矩推导](R2/polynomial_reset/THEORY_ZH.md)进一步对总次数d≥1的P(R₁/T,…,Rₖ/T)构造N=TᵈP及H=TN'−dT'N。H在实指数多项式环境空间中，非平坦驻点计重数不超过d(d+5)/2−1；d=1保留原更紧的一根界，二次类保守界6；d=0是常数退化，另行处理。保护多项式、平坦段、切点孤立可行、实际编码参数与所有系数/求根费用单列。多项式的有穷根数不等于已经实现数值根隔离。

以上全文与独立复核已保全；它们推进的是条件数学与确定算法范围，**0新连续求解/模拟、0原生优化器**，没有证明一般NDU或端到端训练全面优于BP。

## 5. Cell 之间怎样形成高效而可靠的 Circuit

### 5.1 稀疏路由、共享表示与分层通信

近期合理结构是同宿主稀疏 Circuit：共享 encoder 处理一次输入，Cell 使用有版本的紧凑表示；只激活与任务相关的子图。慢路径负责候选生成、评价、迁移和参数发布，热路径消费固定版本。跨设备优先传任务级结果或经过验收的表示，不把每一步神经激活广播上链。

路由需要实际预测置信度、合法动作、负载和成本。新增 Cell 的价值应通过禁用/替换/打乱、固定图与学习图、同参数/同激活预算集中模型对照确定；不能按 Cell 数直接计容量或净收益。共享权重的实例增多也不等于独立可训练自由度增加。

### 5.2 数值稳定、切换和完整状态

绝对比较矩阵在统一加权范数下收缩时，消息误差可作几何包围。接近临界增加记忆长度，也增加恢复轮数和精度成本。单独谱半径小于一仍可能有很大的非正规瞬态；多个各自稳定的图任意切换仍可能不稳定。

结构变化需显式状态映射、共同物理单位、完整延迟历史及在途消息策略。原精确两矩阵例最短稳定停留为 5，范数充分界为 8。不能把充分界写成必要条件，也不能把当前状态迁移当成完整历史迁移。精确事实 MEM 可采用保持不变量，不必强制所有模块严格遗忘。

主线 Temporal 投影证明进一步说明：相同模型、时间常数、实际时间步和完整 Q61 状态下，坐标分裂与更新交换；Q24 readout 不能代替完整状态。子 Cell 已取整的误差均值直接平均可能失真，正确维数加权仍可差一个 Q24 LSB。活动比例能由完整 activation 重算；一般 prediction error 还需原 receipt 的 prediction 或未取整误差和。原五组 V8 见证 14/14 只属于有限参考检查，没有 Rust/HIA aggregator 资格。

来源：[Circuit 原推导](R2/circuit_criticality/CIRCUIT_MEMORY_COMMUNICATION_ZH.md)、[主线投影与信号证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/projection_signal_review/PROJECTION_SIGNAL_THEORY_ZH.md)。

### 5.3 通信优化的实际结果与全成本

同一 5,249 行上，快速 codec 的三档完整流为 349,534 / 310,183 / 308,322 B，相比 raw 579,100 B 节省 39.641858% / 46.437058% / 46.758418%，15,747 次动作全部保持。编码加接收 CPU 为 0.472109 / 0.451176 / 0.505035 秒。

独立 Fraction 审计还花费 2.229540 / 2.705056 / 2.814561 秒；全路径 CPU 为 2.701649 / 3.156232 / 3.319596 秒，不能宣布端到端已更快。新旧身份元数据长度不同也已计入完整流。真实网络、并发队列、能耗和端到端质量尚未测量。

见 [原始完整 RESULT](R2/feature_message_codec_fast/RESULTS.json)及[方法](R2/feature_message_codec_fast/METHOD_ZH.md)。新完整 59 文件远端归档仍需恢复；没有根据摘要重造缺失流。

## 6. HIA 的作用与实际开发顺序

HIA 的价值在于确定的机器码后端、ABI、数值布局、带界算子、消息 codec、状态版本和 patch/verify/rollback。它能减少框架开销并提供可检查的执行语义；数据覆盖、全局信用、校准和泛化依然是独立问题。

已冻结 HMCELL3 materializer002 把原 V2 提案写为精确 Q12 字节，再走原 decoder 和完整逆 patch。后续 profile001 补上原 V3 的可表示性缺口：Q32 delta.raw 必须是 \(2^{20}\) 的整数倍，依原三次 toward-zero 乘法顺序、实际全层范数与 i16 字范围验收；失败不事后舍入。四个新 profile 方法和五个继承 materializer 方法都尚未执行。

48 B 合成模型的已静审预计读出分别为原 \((11436032,-1146880)\)、half \((11429826,-1147392)\)、full \((11424644,-1152000)\)。这些是源码/手工算术核对，不是本轮实际 Rust 结果。non-grid clamp 负控只覆盖预检；half-grid 负控才声明经过原 V3→V2→materializer，覆盖勘误单独保留。

新 HIA midpoint decoder 的 51 文件原包已恢复。第一轴模块 58/59 个操作、三块、一函数；其他轴中间值可需 64/66 bit，不能借第一轴推全档成功。该候选的新 admit、compile、native 次数均为零。短暂检出的独立 Hepta 编译器 `83f8b04d` 与安装 profile 身份不同；没有清空选择器或伪装成原 MCP 资格。

见 [Q12 全源](R2/memory_profile_001/FULL_SOURCE_REVIEW.json)、[主审](R2/memory_profile_001/ROOT_REVIEW.json)、[独立审阅](R2/memory_profile_001/INDEPENDENT_REVIEW_ZH.md)、[覆盖澄清](R2/memory_profile_001/COVERAGE_CLARIFICATION.json)。

## 7. Useful work、规模效应与 foundation model

### 7.1 useful work 应以什么为对象

候选文件、模型 forward、训练步数、收到 ACK、通过数值一致性都可以是真实工作，但可支付的 useful work 还要回答：谁需要这个结果、相对于哪个固定基线改善、是否在独立任务上成立、全部验证/传输/保管/恢复成本是多少、后继用户是否真的使用。

奖励依据应绑定固定任务和评价尺度、独立未曝光结果、当前候选身份、实际消费与可恢复结算。等价重基、正仿射改目标、重复确定求解、增加 uniformization 虚步都不能被当成同任务新增质量。协议完成度和模型收益应分别记账。

链适合记录版本、工作资格、保管承诺和结算事实；完整张量、每步轨迹和高频训练流不宜直接进入全节点状态。多运营商的权重保管、发现、按需加载、授权/撤销与消费闭环仍需实际跨独立运营商验证，同机冷进程不等价。

### 7.2 用户数增加为何不自动形成更强模型

规模增加同时带来有效样本、重复、偏差、未知结果和冲突目标。不同教师的 tokenizer、表征、工具状态和错误模式不同；轨迹拼接本身没有统一潜在空间。没有覆盖的条件能力也无法仅由已有可见轨迹恢复。

可取的中间目标是：一个共享输入/输出合同下、可组合且保留知识的稀疏专家系统，在教师关闭后仍完成独立新任务。若只按路由继续调用外部教师，得到的是外部服务编排；若要形成自己的 foundation model，还需学习统一表示、稳定组合接口、长期保持与新任务泛化。

评估必须包括同预算集中学生、固定专家图、学习图、删边/替换、直接编辑/BP/混合路线、教师关闭以及时间外测试。增加实例后平均分上升还要检查最差来源、遗忘、尾延迟和全部费用。

仓内自然任务已经有具体反例：HCSN 视频预测某面板优于 copy-last，但 MLP 更准更快；HCSN/EWMA 的 TRAIN 受限编辑成功后，在 high-hazard 等未来面板未通过原保护门。保留这些失败才能判断下一步应修表示、校准还是优化，不应继续把局部解析算子正确当成端到端能力已证明。

### 7.3 RSI 的对象还包括改进器

系统若自动改模型 \(\theta\)，还没有自动证明递归改进。需要版本化改进器 \(\phi\)，在同父代、同信息和同总成本下比较新 \(\phi\) 产生的后代在未来任务上的贡献，并保留旧能力和失败恢复。当前人类/外部 Agent 写代码、运行小面板和推送，不是系统自己已经完成该闭环。

## 8. 已发布内容与当前工程状态

研究分支 [PR #8911](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8911)保留并行 R3，本轮通过当前 head 为父、expected_sha、force=false 继续提交。不会改写或删除并行 HIA 分支。内部 rank-one 原执行已在 a08faef 后发布，元数据更正在 91af880。V12提交097c5149已把43个新增/更新文件逐一全文回读核对；V13将完整1ca清单、原结果恢复、连续物理推导、Memory来源候选和当前状态合并到本报告。

独立 [CI PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906)已推进到 `2641e0f05f1202d6a29df533df0787bc0e4fcc21`。只把 architecture 的 concurrency 从 workflow 移到具体 qualification job，并按原分支与 matrix lane 分组；required 原 always() 与全部拒绝检查字节不变。PyYAML 6.0.3 结构核对通过，这不是 CI 执行通过。run `53056637561` 的 base-merge/source-head 当前仍 queued。

旧候选把 required 改成 !cancelled() 的建议没有发布；因 GitHub 保护分支可能接受 skipped/neutral，该建议不能证明取消时拒绝合并。独立更正保留，不靠放宽 required checks 解决排队。

直接仿射八组的独立 CI run `53053205769`、job `164280278094` 仍 queued，没有科学结果；它与实际完成的内部 rank-one 九组、Markov 七组是三个不同对象。原未知任务按原身份查证，没有换key重派。C31现已查得exit1；pocket4旧positive准备原job查得exit0但native0。未获终态的其他任务继续保持UNKNOWN。

本地执行器仍离线/502；H通道已恢复部分实际主机访问，Mac/x230/pocket4/ROG按各自真实调用结果记账。Memory004隔离资格已从来源准备推进到Bazel首次launch，Chain C32在ROG准备。原科学已在Git持久化，functions运行时替换后从原件恢复，0科学重跑；新Library版本尚未生成，不能把Git发布回执写成Library保存成功。

## 9. 剩余 blocker 与实际闭合条件

| 对象 | 当前推进 | 必须取得的下一份证据 |
| --- | --- | --- |
| 实际模型输入/轨迹 | 可见 cohort 与 callback 接线已有候选/独立旧资格 | 原输入 owner 绑定实际消费，覆盖并发、缺失、撤销与延迟反馈 |
| 可写参数 | materializer002、Q12 profile001 已静审 | 原 V3 输出到完整实际 HMCELL3 bytes 的原生链，保留全部拒绝 |
| 下一任务采用 | candidate004修源完成，19文件实际准备，Bazel原门启动；侧车001独立源审 | 完整项目门、真实effective评分、原选择/配装及后继任务 |
| 同 run 迁移 | 既有 handoff 协议可复用 | Sparse/Memory 实际 fence、状态政策、route 与恢复 |
| 原物理编辑 | 四状态6/6实际；再生/Poisson/多项式矩与投影桥已审 | 实际原物理优化器、误差/完整成本及owner消费 |
| NDU | 固定小模型、CDF/普通测试已有结果 | 同目标真实 producer、配对条件律、完整成本和 owner 动作 |
| Circuit 组织 | 稳定/切换/通信理论和有限控制 | 实际图学习的同预算因果对照、异步完整历史及保持 |
| HIA | 原子核和新完整候选并存 | 每个新候选自己的 admit/refinement/native/ABI 与真实消费者 |
| Chain 压力 | C30有限功能通过；C31恢复exit1；C32实际资格准备 | 原4项失败修复及完整原门；16-worker/4秒确认与真实成本 |
| 多运营商与支付 | 接口/局部证据存在 | 独立运营商保管/发现/加载/撤销/消费/结算闭环 |
| foundation/RSI | 可组合架构与具体学习候选 | 教师关闭、未来任务、跨来源保持及改进器多代因果收益 |

这些条件决定哪些可以标为已闭合。当前不能将本轮推导与有限控制提升成“全面训练优势”“全模型长处已融合”或“全部 blocker 闭合”。

## 10. 原件与阅读入口

- [当前机器状态](R2/CURRENT_STATUS.json)：当前固定来源、实际执行和开放项。
- [Markov 原执行](R2/markov_rank_one_candidate001/ACTUAL_READOUT_ZH.md)：7 组与原始 RESULT、协议、源、前后独审。
- [内部算子原执行](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md)：9 组与修订/元数据更正。
- [1ca完整清单](R2/latest_1ca/COMPLETE_INVENTORY_MANIFEST.json)与[增量审读](R2/latest_1ca/NDU_CELL_ROOT_AUDIT_ZH.md)：43,262文件和全部tree对象身份；原a968清单继续保留。
- [HCSN 增量审计](R2/latest_a968/MAIN_A968_HCSN_AUDIT_ZH.md)：先验、额度、效用、模型 profile 及既有结果。
- [生命周期审计](R2/memory_lifecycle/LIFECYCLE_REVIEW_ZH.md)：原 owner、CURRENT、handoff 与下一任务接点。
- [物理 reset 推导](R2/physical_reset_bridge/RESET_PARAMETER_BRIDGE_ZH.md)：从原物理参数到有限秩一差。
- [并行 R3 报告](R3/AUDIT_REPORT_ZH.md)：原并发成果与 Chain 诊断。

Library 已分别保存：
[Hepta_Main_a968_Complete_Inventory_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-ba98018f67b48191be839afd3557ac0d_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Markov_Rank_One_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6ec988c5d5d88191b786588e5a1c657d_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Operator_Rank_One_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-3e1437e477508191b15f8351997bb032_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_Circuit_Criticality_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7f377af4e8b8819191a4aaeaa88b9a59_8da960a3c0b48191a74898256d846263&account_id=personal)；
[Hepta_HIA_Midpoint_Decoder_Candidate_20261231_Recovered.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7d1e0a142ee08191bb8df4911d876b01_8da960a3c0b48191a74898256d846263&account_id=personal)。

本报告继续随实际推导、源审、实验终态和提交更新；原科学只在各自唯一执行身份下计数。
