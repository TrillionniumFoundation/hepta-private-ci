# Hepta 七类细胞、RSI 与 HIA：当前审计与可执行增量

审计日期：2026-12-13，America/New_York。当前主线基准为
`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`，七类研究源码固定为
`962e8614fc5e94861a31db8925b08f995adb5cf6`。本目录保存新审计与实际执行，
后续实现和结果分别提交，不把未执行的计划写成完成。

后续主线复核至 `b49ecb2b7b88c95a855572b815bc514ac8413ca2`：共 12,550 个 tracked 路径，
相对基准仅增加/修改 3 个 Matrix 测试诊断文件；细胞、学习和 owner 源码未变。
[MAIN_RECHECK.json](MAIN_RECHECK.json)保存完整差量与源码身份，实验仍绑定各自原固定版本。

## 判断

Hepta 可以继续发展成以有状态 cell 为执行单元、共享表示、稀疏激活、
分层学习的系统。已有实现超出了概念设计，但尚未证明在未见真实任务上
持续获得全成本净收益，更未证明改进器本身递归变强或全面优于现有 agent。

建议保持 **一个共同的 Cell 契约、两类可训练计算模板、七个功能职责**，
另保留确定性检索、数值、规则和工具组件。职责数、计算模板数、共享参数组数、
运行实例数是四个不同量。不能把七个 enum 值等同于七种学成的能力。

现有单一事实 owner、执行回执、持久日志、版本恢复与外部效应边界有复用价值。
应重整实际计算、反馈、学习和后继版本消费的数据流，并完成 HIA 数值路径；
没有证据支持为了仿生命名而推倒全部框架。

## 当前源代码和证据覆盖

- [SCOPE.json](SCOPE.json)：固定主线的全部 **12,548** 个 tracked 路径、
  **49** 个 Hepta Cargo 包、**40** 个架构模块及来源文档身份。
- [主线完整 Git 树清单](evidence/MAIN_TREE.txt.gz)及其
  [身份清单](evidence/MAIN_TREE_MANIFEST.json)：每个 tracked 路径的 mode、类型与 blob 身份。
- [MODULE_MAP.md](MODULE_MAP.md)：40 个模块的责任人、源根和文件映射。
- [SEVEN_CELL_AUDIT.md](SEVEN_CELL_AUDIT.md)：七职责实现、准确分支、
  实际回归、负结果与运行接线缺口。
- [CONTRACT_WIRING_AUDIT.md](CONTRACT_WIRING_AUDIT.md)：整个 `codex-rs` 的角色契约引用、
  V1 实际执行边界，以及双 objective 的历史兼容性与未定义业务关系。
- [NATIVE_INTEGRATION_SLICE.md](NATIVE_INTEGRATION_SLICE.md)：正常 ObjectiveStart 的实际调用链、
  MEM/PRED 到 CTRL 的数据依赖断点、已有终端学习与发布代码，以及 N1–N6 最小完整接入切片。
- [NATIVE_DATA_DEPENDENCY_PROOF.zh-CN.md](NATIVE_DATA_DEPENDENCY_PROOF.zh-CN.md)：
  当前策略路径的条件非依赖性、分别通过仍可能联合退化的反例，以及 margin 保持的有限充分条件。
- [NEUROSCIENCE_AND_METHODS.zh-CN.md](NEUROSCIENCE_AND_METHODS.zh-CN.md)：
  一手研究、七职责逐项 HIA 路线、chosen-only 信用的可识别性与新目标。
- [ARCHITECTURE_AND_RSI.zh-CN.md](ARCHITECTURE_AND_RSI.zh-CN.md)：六个执行/学习边界、
  七职责的 HIA 验收、联合 snapshot、全成本对照与多代改进器实验定义。
- [HIA_EXISTING_BRANCHES.zh-CN.md](HIA_EXISTING_BRANCHES.zh-CN.md)：已有 40-module opt-in
  分支和真实 64D CellHead 历史结果，以及它们与本轮数值移植的范围差异。

这是全树与模块地图清点，加关键细胞执行链和研究分支深审，不是对所有历史分支
每一行代码的语义证明，也没有重跑整个上游 Codex workspace 和外部服务测试。

主线目前没有 tracked `.hepta` / `.hia` 文件，也没有 `scripts/hepta_cells`。
未合并的 HIA 分支已有产品 helper 接入和真实 64D head 结果；不能据主线文件清点否认这些工作。
主线的 11 个 `CellRoleV1` 是语义契约；研究的 PERC、MEM、PRED、CTRL、VERIFY、
ACT、LEARN 是功能 lineage；HNMF 七类记忆 population 又是另一层分类。
研究分支相对固定主线为 diverged，242 ahead / 15,309 behind。
因此，旧研究分支不能直接充当当前主线的完整后继。

进一步对全 `codex-rs` 的 10,329 个 tracked 文件进行固定提交搜索：角色/V2 的
88 处直接命中全部在 `hepta-types`；V2 的五处引用仅是定义、实现、两项测试和导出。
实际执行 owner 消费另一套 V1。恢复这些历史只读契约的 PR 明确没有恢复旧 runtime，
因此不能把这次恢复当作生产分化已经完成。

双 `objective_digest` 的差异已在合法成功路径 golden 中固定，并且两者分别入摘要。
未找到必须相等的规范，故未添加会破坏历史读取/摘要有效域的 equality 检查。
已将这一校验边界写入 Rust 字段/方法文档；后续仍需明确目标的业务关系及 actual owner 的版本化 execution-binding。

### 正常运行链：摘要先后关系不等于模型输出依赖

进一步固定源码审查了 37 个文件的关键函数体，并保留 16 次按清单 pathspec 限定的查询，
其中部分覆盖整个 `codex-rs`。
正常 canonical 入口的 `collect_neural_signal` 调用 `sparse_tick`，返回 checkpoint 摘要；
`decide_intuition` 消费预先装入的独立请求。当前这条具体路径没有把 MEM/PRED 输出交给 CTRL。
所以，仅插入一次 Cell 推理或把阶段摘要串起来，还不能改变后续实际决策。

仓库同时已有真实的 shared-terminal Freeze/Train/Publish/Load/Predict、源数据复核、
durable artifact 发布和选择校验。这些应复用，不能描述为“完全没有学习代码”。
缺口是正常 composition、Cell 数据依赖、观察到冻结数据、真实 learner、整回路评价/选择、
完整快照采用六个连接。源码查询未发现普通产品的具体 invocation provider 或连接 worker 的
`NeuronInferenceControlPort` 实现；这是有界源码审查结论，不是对外部宿主的不可达性证明。

第一版采用应在 `provider.build` 前固定完整 manifest，停止新准入并明确交接旧会话及状态，
再开放后继版本。当前 owner freshness 和 journal header 不自动支持旧会话、新 owner 同时存活。
`CellParameterBundleOwnerV1` 的内存 CAS、artifact registry 的 CURRENT、已选择的在线回路
是不同概念。跨版本热切换及多版本会话租约是后续待实现能力。

## 本轮已实际复现

从固定研究提交下载并核对 **54 个源码 Git blob**。原源码测试 **17/17** 通过。
第一次执行的摘要和后续为保留完整原始日志而进行的同源复验分开记录；二者
不是 34 个独立测试。[原始复验日志](evidence/seven_source_tests.txt)。

| 执行 | 实测结果 | 可以得出的结论 |
|---|---|---|
| 默认 MEM/PRED owner 闭合 | MEM NLL 0.693147→0.164069；PRED 0.763306→0.000275366；各 64 次真实更新 | 数值 cue 任务上，候选生产、独立进程评价、owner 采用、新进程消费可执行 |
| source-bound 反馈 | 24 个已提交观察、2 次学习调用、1 次本地动作、3 次回执重放 | 有真实软件生命周期；外部效果为 0，不是生产工具能力验收 |
| 分化布局对照 | 3 seeds、12 fits、288 steps；routed heads 与条件共享参数库逐位一致 | 仅拆对象没有产生额外表达或学习优势；结果保持 HOLD / NoUpdate |

完整原始资料在 [seven_source_evidence.tar.gz](evidence/seven_source_evidence.tar.gz)，
SHA-256 `b9a124eae12cbbbc349702173278df8bb364aa038ccfc877446bea35a0b3f9a9`。
其中包含原始 source、checkpoint、SQLite、训练/评价/恢复记录及分化结果。
该归档来自本轮真实 CPU 执行，不是主线原生 daemon、跨主机或 GPU 任务结果。

## 科学问题不能由工程通过替代

原研究已经出现 selected-only 更新降低 MSE，却把 DEV 选择错误从 **2/12**
增加到 **4/12** 的结果；普通同 mask SVD 同样退化。旧 12 个 DEV 任务已经暴露，
不能改目标后再把同一批任务称为独立确认。

本轮针对这一缺口推进：PRED 的结果预测与 CTRL 的策略净效用分开训练；
只有执行前真实记录行为概率、实际执行后获得 chosen outcome，才使用 IPS
估计或优化替代策略。确定性日志缺少的动作结果不能由模型预测冒充。
共同的固定特征和输出合同保留，新增方法作为研究候选单独验证。

### 原 DEV 退化已落实到具体数据与结构

[逐例来源审计](SOURCE_SPECIFIC_CREDIT_FAILURE.md)核验原证据 35/35、冻结源码 104/104，
并将旧 12 个 DEV 决策与 checkpoint 对账，没有重新拟合或读取确认集。
Selected-only 修好 2 个 numeric 旧错，却新增 3 个 sequence 和 1 个 text 错误；
总体 MSE 0.288454→0.242612 的下降来自 numeric 的大幅改善，错误数仍由 2→4。

冻结回归含不随完整候选交换反号的公共分数/context 项；本来源 left/right 是随机排列
的位置，不是稳定 solver 身份。仅在原线性表示上强制反对称，gap 只剩 A·(rL−rR)，
不能同时对两个已知 numeric 例子取得严格正确 margin。[有限推导](POSITION_INVARIANCE_PROOF.zh-CN.md)
说明为何“补位置一致性”仍需要更充分的候选表示和新的效用验证。

已查明的是旧失败的逐例来源、聚合抵消和冻结函数结构；新任务 utility 仍未修复。
原 logger 为确定性策略，不能事后填 0.5 propensity，假装获得缺失的反馈支持。

## 本轮新增实现与研究结果

### HIA 原生数值核与有界优化

[HIA 数值实现](hia/README.md)已真实编译为 x86-64 原生代码，并与当前原始 Rust helper
及独立有理数参考比较。**2,235 个有效输入逐字节一致，39 个非法输入拒绝且不写入**。
正确语义为两次独立 ties-to-even 舍入，随后局部 clamp，必要时全局 L1 趋零缩放。
这里的 1–256 表示一次调用的参数组数，不是 256 个逻辑细胞的人口资格验证。

第一份实现明显慢于 Rust。进一步进行了一次可审查的限定优化：只展开固定八字节
读写循环，其余六个函数保持相同源码；全部原始样本再次通过。
[固定性能实验](hia_performance/README.md)保留 432 个原生计时块。候选相对原 HIA
改善 **2.32–4.17 倍**，96/96 个匹配块更快；新基准下仍为 Rust 时间的
**11.79–18.91 倍**。原生 C 计时循环移除了逐次 Python 调用，不能直接用旧探针倍率
与新倍率比较。代码与两个 helper 的栈帧变大，性能和空间代价同时报告。

第二份[舍入优化实验](hia_rounding/RESULTS.zh-CN.md)同样先冻结后执行，原 2,274 项
资格通过，实际 IDIV 3→0；但 432 个计时块中主配对仅 55/96 更快，配置中位数
比值为 0.929–1.103，不能宣称稳定整体提速。所有负向结果和调度噪声保留；
这一候选没有获得性能采用结论。

这些结果覆盖有限域原生算术、一次明确改善及一项整体收益未定的候选，未接管历史聚合、状态 owner、
生产采用或 serving，也没有证明任务/训练加速。

### CellHead 完整数值域：558 项原生资格通过

[新 head 数值包](hia_head/RESULTS.zh-CN.md)保留当前 `CellHeadV1` 的宽度 1–4096、
动作数 1–16 和 ±8Q 输入/参数域。商余分解在 i64 内实现原 i128 总点积后的一次
趋零除法，并承诺输入/输出拒绝时整 frame 不变。

源码与 558 项语料先在 `d4669b4` 冻结，然后实际运行 HIA、原 Rust 数值摘录及
独立 Python 大整数参考：**454 个成功、80 个输入拒绝、24 个输出拒绝全部一致**。
完整输出、边界哨兵和调用参数槽一并检查。128 项来自两份旧训练 head 和同一批
64 行 TRAIN 输入，属于数值回归，不能计作新的独立任务。

首次通过后执行环境整体替换，未推送的逐例文件丢失；先在 `f26c0d1` 登记，再用
精确恢复的同 SHA 编译器执行一次同源环境复现。完整复现证据已保留，逐例 JSONL
及 gzip 摘要与原回执一致。原回执重建和新复现分别归档，不合并样本数。

数学域证明与有限语料执行分别成立，不能称为对全部输入和编译器的穷举证明。
此包没有 owner、身份、generation、digest、状态恢复或生产采用接线，也没有
head 性能测量和任务效用结论。

### 直接动作效用候选：保留负结果

[动作学习模块](decision/DECISION_CREDIT_NOTES.md)实现标准 observed-action IPS＋L2，
七项数学/接口测试通过，默认评价只报告 `NoUpdate`。独立评价界明确依赖已知行为概率、
全域支持/奖励界、独立固定样本和冻结候选；不能由不同 row ID 自动推出这些假设。

源码与协议在 `4a2f8dfbcde957c460fba48fe1511a2e05008776` 冻结后，经 HeptaRuntime
在 Kaggle CPU 完成 12 seeds × 3 环境的 36-case 诊断，实际结果已收回并核对 manifest。
科学脚本 wall 时间约 3.14 秒、CPU 约 3.08 秒；准备、排队、提交和收集另计。

| 环境 | IPS 动作净回报 | ridge 动作净回报 | IPS / ridge 对 uniform 的正下界 |
|---|---:|---:|---|
| 可用线性方向 | 0.550785 | 0.678175 | 0/12，12/12 |
| XOR 方向 | 0.485856 | 0.484886 | 0/12，0/12 |
| 必要潜变量不可见 | 0.485660 | 0.488481 | 0/12，0/12 |

本 IPS 候选不采用。以上只扣动作成本，未扣训练/探索/筛选成本；query 解析均值是
描述性报告。72 项下界比较的是各策略对 uniform，不是 IPS 对 ridge 的显著性检验。
此实验同时改变目标、优化器、策略尺度和正则，不能只归因于目标函数，也没有重放原
DEV 的 2/12→4/12 退化。详见[完整结果与方法论更新](decision/RESULTS.zh-CN.md)。

### 固定表示的受控消融：获得有限正结果

R1 之后，另用十二个新 seeds 固定同一个 ridge、同一 chosen-action 日志和十二个拟合系数，
比较原始表示、可见乘积交互与无关交互。源码/协议先冻结，再经 HeptaRuntime 在 Kaggle CPU
执行 36 cases、108 个正式比较；脚本内部 wall 1.984 秒、CPU 1.922 秒。

XOR 环境中，原始表示 query 动作净回报 **0.485323**，交互表示 **0.722241**；正式
interaction−raw 的正下界为 **12/12**。线性环境 raw−uniform 为 12/12；其他方向均为 0。
这是手工表示先验在指定合成任务中的收益，没有证明自动分化、原 DEV 修复或全成本收益。

云端取回曾遇 HTTP/SSH 中断，期间先登记一次完全同源本地复现；随后原云端结果恢复。
两份结果全部保留，180 个数据摘要与 108 个正式决策一致；权重有最大 7.11e−15 的浮点差异。
这仍是一组 36-case 科学样本，不能将两台宿主计为独立确认。
见[完整结果](stem_ablation/RESULTS.zh-CN.md)、[冻结协议](stem_ablation/PROTOCOL.json)
和[结果复核](stem_ablation/RESULTS_REVIEW.md)。

## 连续改进的新验收推导

[跨轮误采用预算与全成本门槛](SEQUENTIAL_NET_UTILITY_PROOF.zh-CN.md)给出有条件的
同时下界：候选和协议先于新评价材料冻结，每轮使用可预测且累计不超过总额的
错误预算；一份具体分配是 δ/[g(g+1)]。未来分布在选择后仍满足声明条件时，
采用应满足 `A_H × LCB > 全部额外成本上界`。固定窗口、重要性权重界、独立任务
单位、无重叠收益记账和拒绝轮次成本都必须明确。独立静态复核指出的条件已修正。

这份推导没有新增确认数据或实验，也不自动建立无限 RSI。它防止把不断搜索、
局部算术提速或沉没成本遗漏包装成长期净收益。

## 下一步必须分别验收的 blocker

| 编号 | 缺口 | 闭合要求 |
|---|---|---|
| B1 | 七角色与主线真实执行分离；正常神经/策略端口之间缺实际表征数据依赖 | N1–N6 依赖完整接入；普通 caller、真实输入/终态回执、重启消费 |
| B2 | HIA 数值基线已完成；完整状态/owner 与性能仍未完成 | 继续接上历史/状态/参数 ABI、目标机恢复、生产 caller、同域全成本 |
| B3 | 原 DEV 机制已查明；R2 有限表示改进成立，真实 utility 仍未修复 | 共享候选/反对称表示、可识别反馈、独立未来任务与强基线 |
| B4 | 个别 cell 改善不保证联合电路改善 | MEM/PRED/CTRL 联合采用、联合效用、旧能力保持和回滚 |
| B5 | 分化/结构增长的全成本收益未知 | 同信息/容量/搜索预算对照，保留 no-change、共享、合并和退休候选 |
| B6 | 递归改进器收益未证实 | 祖先/后代改进器从共同 solver 出发，在新任务上比较后续适应效率 |

可验证的有界性、数值一致、版本一致和持久恢复，分别有用；它们不推出
能力增长。RSI 的研究终点应是改进机制本身在固定任务分布和完整资源预算下
提高后续净改善效率，而不是持续产生新 commit 或更换模型编号。

本轮未将用户要求的持续 20 小时标记为已经完成；实际实验时长、准备和等待
分开记录。没有用周期任务替代主动研究，也没有人为延长实验来制造时长。
