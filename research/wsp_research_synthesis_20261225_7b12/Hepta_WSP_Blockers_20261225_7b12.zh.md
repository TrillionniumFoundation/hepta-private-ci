# Hepta Weight-Space Programming：结果与剩余 blocker

状态：持续推进中。受限问题证明无解，只关闭该条搜索路线，不等于模型已经修好。本账本不宣称全部 blocker 闭合，也不宣称已连续工作满20小时。

## 当前发现

Pocket4实际注册对象是Laya/ModernBERT的PRICE→ACT模型，6个F32 adapter张量共2,379个参数字已绑定到实际文件与原执行方式。E6的CTMC、First-Passage、Belief、Continuation Q及NDU属于另一研究计算图，需要显式caller、状态和动作接口。

共同目标、保护项、半径及F32序列化下，直接解和64步强PGD在两个半径分别给出逐字相同的adapter。144次真实ROCm head评价没有修复PRICE错误，两个候选均被行为门拒绝。原小球末层问题已有容量排除；研究球all32联合问题也被精确排除。接续研究依据可达性改变表示、目标或编辑域，不重复相同问题。

完整六步E6双law图已经精确核验，但三个固定先验仍得到已有策略的相同完整收益分布。有限目录全局CVaR优化器已实现并通过解析资格，实际目录退化保留。

原生HIA已有算子、轨迹及owner资格。真实F32 snapshot→fresh实例→拒绝/回退桥v3已完成44项检查；两个真实候选仍被原质量结果拒绝。v1资源定位和v2大输入artifact错误均保存原记录和成本。安装态MCP、真实加载身份、成功候选发布与冷恢复仍开放。

## Blocker验收表

| ID | 目标与状态 | 已有证据 | 剩余出口 |
|---|---|---|---|
| B01 | checkpoint身份：部分完成 | current/parent/base、6张量、原ROCm及72条noop | 注册candidate与服务加载字节的权威绑定 |
| B02 | 独立数据：开放 | 32/40为开发；226已评价；old480为回顾集 | 更晚且访问账本完整的新成熟cohort |
| B03 | 最新方法复现：部分完成 | WeightCode SCAN重放；ALTER算子；最新原文 | 完整上游checkpoint/环境及多次编辑发现 |
| B04 | 模块统一：开放 | 选定main及研究源，区分Laya/E6/HCSN/NDU | 实际状态、动作、费用、结算接口；非整仓完成声明 |
| B05 | 解析算子：限定范围完成 | 12个33×33表有理区间及六步线性误差界 | 输入校准、reset/first-passage语义、质量影响 |
| B06 | First-Passage/Reset：开放 | 区分解析表、状态机及可编辑参数 | 穿越事件/reset epoch、状态充分性、端到端消融 |
| B07 | Call/Put：部分完成 | 固定59-op Core/ELF验证与反例 | 与ACT/ESCALATE及caller的语义绑定 |
| B08 | Belief/Continuation：有限图完成 | 396节点全先验Bellman、Bayes及PMF | 新世界后验校准；参数域可表示性或架构扩展 |
| B09 | NDU全局目标：无约束固定图最优已闭合 | 旧276η上界与共同策略全θ下界精确相等 | 原硬风险/均值/调用预算；参数域可表示性 |
| B10 | 对强训练比较：固定问题完成，质量未达成 | 两半径direct/PGD字节一致；真实head和成本 | 有依据的新域/目标、独立质量及完整训练比较 |
| B11 | 减少重复训练：两路线排除 | 原球31/31 margin界；研究球all32排除 | 40-only仿射保护域，240/246合同差异，扩层依据 |
| B12 | 实际编辑/回滚：部分完成 | kernel、轨迹owner及F32桥44检查通过 | 成功质量候选提交、发布后恢复及安装态集成 |
| B13 | 安装态Agent工具：开放 | 原合同及固定注册表/MCP源码恢复 | snapshot/circuit/plan/verify/commit/rollback集成 |
| B14 | 有效候选自动采纳：开放 | 失败候选真实质量冻结，caller true不能覆盖 | 原门内通过候选、新独立数据及加载身份 |
| B15 | GitHub交付：持续完成 | 每包Git blob SHA/size读回；Library保全 | 同步新结果，逐项验收开放出口 |

本表区分限定研究问题完成与原目标达到。没有用定时续研、空转或延长单个实验代替这些出口。

## 实际直接编辑对强训练

固定scorer.3，其余网络、旧输入与保护项一致。两个半径各比较直接求解和64步PGD；训练基线实际包含128次Torch F64 autograd更新。

| 条件 | F32参数关系 | PRICE正确 | ACT正确 | 行为门 |
|---|---|---:|---:|---|
| 原current/noop | 比较基线 | 1/32 | 20/40 | 基线 |
| 原小球direct/PGD64 | 两方法逐字一致 | 1/32 | 20/40 | 拒绝 |
| 研究球direct/PGD64 | 两方法逐字一致 | 1/32 | 20/40 | 拒绝；另超原小球 |

直接求解加特征分解CPU约0.116788秒，PGD约0.116175秒，共同矩阵构造和准备另计。本问题没有直接编辑的质量或求解时间优势。CE下降不足以通过行为门。[共同目标和144次真实评价](https://github.com/TrillionniumFoundation/heptatrader/commit/93914dd194ba07a17b90376b410708cf67f67115)。

旧研究单例曾达到PRICE2/32、相关其他赢家保持，但不通过原小球。它作为部分改善保留，不与all32方案混淆。[原容量和曝光证据](https://github.com/TrillionniumFoundation/heptatrader/commit/53a820b6db91229307b21825adc625cc6f25e6a7)。

all32的432约束含192条任务margin及240条旧PRICE保护，τ=1/1024。16个sweep、6,912次对偶坐标更新后首次严格排除，科学CPU2.907002秒；独立保存证明审计CPU2.281214秒。0新adapter/head/encoder/梯度。

保存非负λ满足β=bᵀλ>0且β²>R²||Hᵀλ||²。必要半径比下界位于`[1.0124773264715259,1.0124773264724354)`；它不是最小可行半径上界，不能推断扩大1.25%便成功。结论仅覆盖固定实数表示和编辑球。[完整求解与审计](https://github.com/TrillionniumFoundation/heptatrader/commit/f9cf679a4869f712633fa47f02c9952eb15023bb)。

## 公开方法与解析研究

WeightCode SCAN官方编辑程序重放：新组合集0/2568→2563/2568，旧集合996/1000保持；embedding-only为0/2568，输出头-only为683/2568，组合修改257参数。它含既有任务信息，未新发起LLM编辑发现，也不是Pocket收益。ALTER完成固定算子和边界例代数复现，未重跑完整机器人评测。[复现和消融](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/79edd8cf986cc4ddc831bc7abb22a8b621aa04f3)。

E6的12个表最大逐元素误差界约2.31×10⁻¹⁴、最大行L1界约8.10×10⁻¹⁴，仅证明保存生成元与表的数值关系。[区间检查](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dc9b792b031ac2d549b841d29ee2be5d863c10ec)。

完整双law图396节点、1,849个包络、1,929个二维向量；独审572个continuation等式、3,138个支配不等式及30个Bayes动作值。科学CPU41.375381秒、墙时46.120798秒；三个先验PMF同旧global，无新增收益。[完整六步图](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5d3f902aff15684539e00f11ddefd97e317660ba)。

有限目录CVaR优化器通过6组解析答案和3项错误输入，包括无理最优点。两个实际目录各有三份完全同分布策略，实际混合搜索为0。[优化器及阴性结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7e717bc57efd4ae98e349a42b5da60c1050a9dea)。

## 全η最优性已闭合，硬预算需要另解

旧276个η分数、109296个动作字、833个概率标量及四份原联合PMF已经全部恢复并绑定；后来六份完整组件PMF也一致。新审计完整子进程CPU0.543241秒、墙时1.125001591秒，0新DP、Actor、梯度或候选。[完整提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8b2b2a48fad0ce399cd261038342a8252f70050e)。

共同策略在两law有相同最大loss，该原子质量分别约0.177213和0.176315，均超过0.05。因此全部未知先验θ的CVaR相同，J随θ仿射。最坏law的J精确等于原known-law全η上界，显示值0.11307379497086814；该结论覆盖固定图的共同历史策略和随机化。上界仍依赖原精确DAG执行，并非本次重新独立定价每个节点。

该策略两law的CVaR均增加约0.12，原风险门失败。接续问题把mean、CVaR和calls硬预算纳入优化。known-law可对公共loss折点逐个建立受约束occupation问题；unknown-law仍须同一历史策略，不能让两个law各自选最优动作再冒充鲁棒解。相关证明见 `GLOBAL_ETA_UPPER_BOUND_REUSE_20261225.zh.md`。

## F32参数事务与原生Runtime

F32桥v3的唯一实际H任务为`1a2ae8d9b5b-d253-28d67`，正式终态succeeded/exit0，完整结果SHA `c0845c7d1759e81fde1620760a6143c34a197fed71643a3bf89503265ddc478d`。44项检查全过：6次formal native、6次owned native、6次VM、6份lease均释放，0新forward/gradient。原大小球的两个实际候选完整装入独立新实例后，消费此前冻结的原质量false并拒绝，隔离实例的current完整adapter保持9988字节不变。

第二次copy故障只使未发布实例被丢弃；逆补丁各恢复完整原adapter。修改质量记录、caller自行传true、旧ticket重复派发和复制数据库继承执行身份都被拒绝。4次真实head factory、initial6次factor copy，以及fresh14次copy尝试/13次返回分别记账。host CPU22.154048秒、child CPU3.450314秒、墙时26.810555秒为结果记录窗口，终态持久化另计；58次guard Core assembly和约18.2亿字节源哈希包含在host费用内，不能算成12次native核的纯耗时。

v1因原项目资源定位缺项、v2因112988字节workload超过旧inline门失败，原源、请求、终态和成本均保留。v3通过既有artifact path入口交付相同workload，没有扩大旧inline门或改两候选质量。成功质量采用、发布后完整冷恢复、真正安装态MCP闭环仍未资格。

固定Runtime源码已有`weight_guard_journal.rs`的持久intent/completion与恢复，也已有weight session原进程监督器、有界ridge和Bellman planner。下一步应复用这些模块，加入明确generation请求、完整LoadProfile、typed circuit和服务端质量authority。隔离Python/SQLite宿主、HIA数值核与安装态工具分别记录，不能因为外层调用HIA便声称整个系统全原生。

## 最新Pocket4现场与新数据缺口

2026-12-25 18:45:14 UTC（纽约13:45:14）唯一被动检查显示，注册candidate与9988字节adapter未变；RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2。训练/forward窗口仍HOLD，新的mature行计数字段不存在，保持unknown。当前没有进程内adapter attestation，因此磁盘注册身份不等于服务已加载身份。[现场与源码链证据](https://github.com/TrillionniumFoundation/heptatrader/commit/bad63c230389a6ce7651b5063a2a55464d4301b6)。

`tools.sock`缺失，execution listener队列4097/4096，通用catchup错误仍持续。固定参考源码显示tool server在gateway通过remote readiness后才启动；它不是可以另起的同名socket unit。最新权威quote仍是11月4日，未取得新数据。旧有限catchup诊断补丁及20个C++用例已经保留，本次不重跑，也未部署或补造终态。

云计算优先遵循现成HeptaRuntime路由。最新正式可用性探针里，三个Colab路径报告AUTH_KEYRING_LOCKED、三个Kaggle路径HTTP_ERROR，0科学派发；这不抹去先前已成功收取并正式释放的Colab全η运行。小规模本地有界证明审计逐项记录fallback，未据连接失败制造长时作业或重复提交未知任务。

## 继续执行的具体出口

1. 完成40-only仿射域的精确可达性审计；保留τ=0索引tie与τ=1/1024两种目标、原球与既有研究球。未排除不等于可行，更不等于ROCm采纳门通过。
2. 证明并求解硬预算有限控制问题；用精确原系数核验数值提议的上下界。每个新计算先固定输入、预算和可核验出口，完整保留失败。
3. 实现复用现有Runtime所有者的typed generation接口，资格成功发布、epoch/ticket和恢复机制；明确机制fixture与真实质量候选的不同来源。
4. 源审权威新数据恢复链、真实加载身份和语义接口；不把旧226/480重命名为独立新数据，不以变更risk门或生产配置制造“通过”。
5. 按证据继续定位表示、First-Passage/Reset、Call/Put、Belief、Q及NDU的可写域。`STATE_CALIBRATION_AND_REPAIRABILITY_20261225.zh.md`已给出输入校准折算、完整轨迹等价及信息缺失三项条件；隐藏坐标没有已证明语义时不任意命名。

这份账本记录可验收的进度。开放项继续由并发工作推进；科学最优性、模型收益、事务正确性和生产集成分别以各自证据关闭。
