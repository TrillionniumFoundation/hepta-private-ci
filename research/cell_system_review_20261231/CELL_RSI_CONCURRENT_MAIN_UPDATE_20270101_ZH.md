# Cell / RSI：并发主线更新的证据增量与剩余边界

日期：2027-01-01。第1—6节比较基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`，增量终点为 `d6a28d316177555db8bf2d26beece3d20b622997`。第7节另审 `1d0ab179fb1bf779363993dfde863677f4263a10` 至 `7bd0250504cce73da07a19ec45705852ed5a27e6` 的后续四个提交，第8节核PhasePair至 `a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4`。发布前研究增量的审阅截止固定为 `cbec7cd37ea2a5b89942d66fbf5474c73fca7385`，见第9节。本文件补充 [固定源码审计](CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md)，不改写该审计或冻结实验。

## 1. 增量身份与总体判断

四个新增提交依次为 `4021a52`、`6680ca5`、`5d4219a`、`d6a28d3`。本次对上述两个完整SHA执行的 `git diff --name-only -- codex-rs hia docs` 结果为空；新增内容属于研究记录、风险门/映射资格材料和标记事件NDU的Python参考。因此，固定审计中的生产接线结论仍适用，但科研及工程资格进度必须计入下面的新证据。

[最新当前状态](CURRENT_CELL_SYSTEM_STATUS_ZH.md)明确保留第1—10节的历史判断，在第11节追加实际结果。不能把历史“尚未执行”继续当作这些对象的当前状态；也不能把不同源码投影、不同阶段的通过记录合成一次全仓全绿。

**最重要的更新：现在已有固定D5模型下、冻结候选的新验证轨迹和实际风险门资格。** “完全没有新独立风险面板”的表述已经过时。开放项应改为真实任务条件律与模型错设、完整费用及摊销、因果forecast接口、原owner采用和下一实际任务收益；这些没有被有限D5面板自动关闭。

## 2. 新资格记录能证明什么

| 对象与来源 | 新记录 | 适用边界 |
|---|---|---|
| [风险边界R2](risk_boundary_r0/ACTUAL_QUALIFICATION_R2_ZH.md)及[保存件复核](risk_boundary_r0/SAVED_REVIEW_RESULT_R3.json) | 96个冻结候选；1,449,984条新完整五步episode；754次native＝62固定正例＋657新验证前缀正例＋35拒绝；独立保存件复核3,205,347项断言 | 正确有限D5 law、冻结训练结果和新条件独立完整轨迹前提下的统计门及数值资格。完整成本合格数、owner采用均为0；断言数不是独立样本数 |
| [D5—Gaussian映射R3](d5_gaussian_law_map_r2/ACTUAL_QUALIFICATION_R3_ZH.md) | R2数学源码、R3封套；7份完整1712字节模型；231个权重RNE对照；42个拒绝；独立读取23,602项断言 | 数学law、完整payload/recipe和限定功能误差界。native、滤波步、新观察、拟合、采用均为0；不等于54个学习模型全部构造或原生执行 |
| [Current134分层资格](current134_layered_qualification_r0/CURRENT134_LAYERED_QUALIFICATION_ZH.md) | R1为2,383 PASS / 12 FAIL；补齐原fixture后，R2仅原12项全部PASS；同冻结源码2,395个非ignored身份具有分层通过证据 | 固定`3c3ad76133539a319d9687719cbee6719d52f203`与134文件候选投影。没有一次2,395项全绿的新运行；8个原ignored保留；不自动覆盖当前main、独立Gaussian拒绝切片或本会话Circuit补丁 |
| [联合事件费用研究](../ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/README_ZH.md)、[定理](../ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/THEORY_ZH.md) | 有限联合后继/费用law、盒不变性、收缩、时间误差、rate/fee灵敏度与Python参考；原记录10项行为检查和27项独立复核 | 关闭声明有限模型的数学费用接口；未获得真实生成law、资源计价、自然内容收益或全HIA训练图资格 |

Current134的原完整远端包已逐成员回读；该提交冻结时本地大包与Library仍标记 `transfer_pending`。本审查不替它变更保管状态。新记录也明确保留R0入口失败、R1实际失败和限定补测，不能擦除这些层次。

## 3. 新风险门与原完整区间HOLD并不矛盾

[原冻结推导](risk_boundary_r0/source/SPEC_AND_PROOF_R0_ZH.md)区分训练估计a、实际策略c和统计分母d：b=1/2，c为向b舍入的中点，d在c与b之间且距c不超过其间距的四分之一。使用的是 `p_a/p_d`，实际动作仍由c产生。

单步恒等式 `E_theta[p_a/p_d]=1+(theta-d)(a-d)I(d)` 给出错误方向下的非负超鞅。条件于固定训练结果及正确的新IID完整轨迹law，七个预定前缀上的首次越阈停止受同一概率预算控制；轨迹内部的依赖已经包含在32词联合law中。有限PRNG回放只验证模拟遵守规则，不证明实际业务数据服从该law或无限IID。

被接受候选的相应闭风险域是 `[1/4,d]` 或 `[d,3/4]`。旧 [全成本参考](full_cost_risk_gate_r0/INDEPENDENT_REVIEW_ZH.md) 的270个HOLD针对完整 `[1/4,3/4]`：该完整域包括中点基线锚点。**新证据支持有统计条件的单侧域，旧结果要求完整域稳健，两者使用不同的风险集合。** 原全区间最坏上界为负，不妨碍收窄后某些候选具有正下界。

三族统计接受数为23/0/23；κ为0、1/10,000、1/2,000、1/1,000时，统计接受且保守费用下界为正的联合数也是23/0/23；κ=1/200时为0/0/23。全部480条费用记录保留。新23/0/23与旧16/0/16的分母、阈值和数据不同，接受数之差不能用作优越性估计。

系列总错误预算1/20，本轮j=0的1/40已经消耗，96个候选各为1/3,840；后继新验证须登记j=1，不能重新领取j=0预算。这个新系列也不构成既往全部探索的追溯校正。

## 4. 与新全成本和费用感知参考的兼容条件

**全成本参考在数学上兼容，证据采用仍需接线。** `full_cost_gate.py::bound_domain`可计算合法闭子区间，但原`qualify`仍只是 `conditional_synthetic_D5_assumptions_only`，`deployment_authorized=false`。新的风险记录应以原候选、a/c/d、目录、停止规则、预算和实际结果身份进入独立证据验证；不能仅由caller填上“风险已验证”就取得权限。改用新域和成本计划须产生新绑定结果，不能改写原270对象。

风险实际报告已对冻结SPEC的成本措辞作出正确勘误：Lκ是期望改善的保守下界，可形成足够保守的可支出预算；`C_all<Lκ`充分推出净改善，反向不成立。成本上界可用于充分接受和保守HOLD；要证明实际净改善不可能，须实际成本或有效下界。准备、失败搜索、验证、通信、存储、迁移、维护及推理差额的同单位计价和实际复用N仍缺失，资源秒数不能直接充当对数效用成本。

**费用感知选择器改变了行为，不能继承旧动作收益。** [新选择器](fee_aware_action_r0/fee_aware_action.py)在同条件概率下直接优化有费目标，与统计风险域方法不冲突；但必须绑定新31前缀行为表，重新计算完整32路径、两端点及全成本，并保留同参数旧策略、旧中点基线和费用一致中点基线三组比较。原风险证据能否供其使用，取决于原统计覆盖条件、候选/域身份与预算仍成立，不能只复制原接受位。

最新状态第11.3节记录的1,705动作同格证明针对旧无费RNE规则，**不证明新有费相邻格点选择稳定**。有费选择需比较实际效用差与Gaussian概率误差产生的界；无法区分时保留原动作。七份模型映射、旧格点证明和旧native资格不能代替这项新行为的资格。

**标记事件NDU与对数财富全成本是不同目标。** 新定理保存 `V_j-k` 的联合law，因方差含费用二阶矩及后继—费用相关性，单独记录期望费用不足以保持原NDU。连续场的 `beta*M<=1` 和有限步统一充分门 `beta*(M+K)<=1` 也不能混用；Euler行每步至多一事件，不等于真实连续时间多事件完整law。该定理可用于设计成本状态与预算接口，不能直接把D5的期望log财富收益、一个标量费用上界或原比较器返回值当作NDU收益证明。

## 5. 原五组blocker如何更新

| 固定审计blocker | 增量后的准确状态 |
|---|---|
| B1 普通任务Cell接线 | 生产树未变，仍开放。新增Gaussian数学映射为接线提供内容身份；动作前真实forecast、转换、普通owner消费仍需同链验证 |
| B2 七阶段学习与NextUse | 仍开放。风险统计与模型文件增加了可消费材料；没有原owner发布、真实新run冷加载、已提交step和NextUse终态 |
| B3 调度、时间单调性及全成本 | 仍开放。新风险门有真实资源读数，NDU有更完整费用合同；两者未组成生产累计成本账。Current134资格不覆盖本会话Circuit补丁 |
| B4 生产split/迁移ports | 未受本增量关闭。Gaussian模型限定新任务cursor0播种，不验证旧posterior迁移或生产writer切换 |
| B5 因果净收益与改进器能力 | 有明确子项进展：新增固定D5独立验证、有限数值资格和数学费用接口。真实任务模型覆盖、完整净收益、采用后下一任务及跨代改进器优势仍开放 |

[最新状态第11.6节](CURRENT_CELL_SYSTEM_STATUS_ZH.md)明确：动作前forecast源码和面板仅静态冻结，官方解析、编译、VM、native和owner采用均为0。必须从已观察t步的真实state只读取得下一观察概率；不能先消费假未来观察，再把旧offset136字段冒充事前预测。其后才是精确Q16转换、完整1712字节模型及recipe绑定、当前版本/generation/sequence/截止/预算检查、独立选择与原owner提交、下一新任务fresh seed和真实使用。

多模态方面，新README保留真实四臂训练的负结果：NDU臂验证/测试共同U均略低于同结构mean臂，语音还落后简单基线。因此联合事件费用定理不能被描述成已经改善内容质量或超过现有agent。下一研究须保留原模型函数起点、强基线、逐模态结果及全部拒绝试探成本。

## 6. 本次复核范围

本次只读检查固定提交差异、上述指定报告和数学推导，并查看风险原RESULT、保存件复核JSON、Current134结果JSON的数量、终态层次与适用范围。原风险RESULT写出时为 `passed_pending_outer`；后续保存件记录另核原outer/provider终态，不能把前者单独当完整成功。未重新解包并复核百万轨迹、未重跑数值门、Rust测试或科学面板；未将原独立读取器的断言计为本次新检查。

本增量与原固定审计及新full-cost/fee-aware参考可共同发布，但综合报告必须采用这里更新的证据层次：承认有限新风险验证已完成，同时保留实际条件律、完整成本、因果接口和owner下一任务采用的开放边界。

## 7. 发布前第二段生产与研究增量

第二段固定为 `1d0ab179fb1bf779363993dfde863677f4263a10...7bd0250504cce73da07a19ec45705852ed5a27e6`。此处确有生产源码变化，不能沿用第1节只针对前一范围的“生产树未变”。四个提交未修改本会话已发布的三个 Circuit 文件或 full-cost、fee-aware 目录。以下为只读源码审阅，不新增运行或把其它会话的通过计入本会话。

| 提交 | 已核实源码变化 | 对当前路线的影响 |
|---|---|---|
| [`5b068d1`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b068d1927e00699835ff7c5f02a4642e3a96445) | `fixed_budget_feedback.py` 保持根时域、已耗事件计数、原预算及固定 dual；枚举完整有界联合计数律；分别返回惩罚值和原策略值，已确定超支时先移除共同惩罚因子；独立参考用75位十进制直接枚举及求导 | 为 Control 的持续预算状态和条件反馈提供有限参考。输入真实状态/历史仍由调用者提供，`sampled_paths=0`、`dual_reoptimizations=0`、`owner_writes=0`；不是受控路径实测、HIA或普通任务采用。提交报告的2,129项通过不作为本次新增测试 |
| [`e35ba2e`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e35ba2e5288a57209d2f51c6243edaeb02e221b5) | 四份逐模态保留训练源码；训练/validation 门同时绑定当前与固定初始质量底线；拒绝试探恢复原值并保留成本；初始validation输出张量同一性检查；test 仅在训练后评价且明确已暴露 | 处理原四臂语音退步和起点不一致的具体方法缺口。新增质量门改变可行集；代码不能替代新结果，已用于步长选择的validation不能称独立未来数据 |
| [`7dfdddd`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7dfdddd4031c06bff6226258e7f12484ecadf33b) | 原 current19 最终十四文件进入生产树；Gaussian request有界transport解码/逐字重构，专用CLI早于owner启动，显式feature及平台门；固定binary副本、单执行permit、结果保留、超时/取消/输出限额和原child回收 | Gaussian native worker桥已经落入生产源码。原19项资格绑定其冻结源码，未在当前合并树重新全包验证。纯计算结果仍非业务owner receipt；它不补全model/selection/下一任务采用，也不自动提供动作前forecast |
| [`7bd0250`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7bd0250504cce73da07a19ec45705852ed5a27e6) | `editor.py` 对已在容差内的目标先采用零编辑；投影奇异值截断依原key尺度，避免放大投影噪声；稳定范数、全过程有限性、复数拒绝及量化后重新检验 | 局部受保护线性编辑更稳健。输入目标仍由外部指定，保护有限key不保证全分布保持或长期效用；提交报告的17项回归不作为本次新执行 |

Gaussian worker 的现有错误与恢复语义须保持：取消或未知结果不会授权自动重发；丢弃原调用future后，原runtime持有的任务完成清理并保存结果；原worker handle仍须存活，`take_completed`只取历史计算结果。`reaped=true`只表示原Child已wait，不能推断全进程组已回收；未回收的child会封住该handle。源码未宣称这是恶意代码沙箱或宿主进程消失后的持久恢复。

同时已按提交读取 [TRAINING_OBJECTIVE_ANALYSIS_ZH.md](../ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/TRAINING_OBJECTIVE_ANALYSIS_ZH.md)。单层 `U=H⁻¹(Fβ)` 在 H 严格递增、固定可行域时保留最优解集合；原训练方向又显式恢复 `∇Fβ`。该诊断要求把下一轮动态 NDU 与现有单层终态重权区分：建立共同条件信息、真实可执行动作、联合后继/费用law和中间继续价值，而非只增加求根层。它不消除beta风险项，也不证明新质量门必然产生可接受更新。

本会话自己的 Circuit 修复已在 [`1d0ab17`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1d0ab179fb1bf779363993dfde863677f4263a10) 发布：真实目标10项通过、包级169项通过，前者是后者子集；随后fmt字节不变。此结果仅针对固定基线加三个实际测试文件，详见[原验证记录](circuit_clock_regression_r0/README_ZH.md)。上述第二段并发提交的资格与它分开保留。

## 8. PhasePair生产增量：新增复合核，七family不变

本节只读比较 `7bd0250504cce73da07a19ec45705852ed5a27e6` 至 `a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4` 的三项生产提交：`b10c4453f39c98b7f87aa89e798322f323961116`、`899a0e23466772561f4f1ddefa9865402db8ed90`、`a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4`。原8403ecd审计继续保留为固定版本记录。本增量未运行测试或修改生产代码；区间内另一个`25ff79a1`是NDU训练研究，不计入Pair生产变更。

**1．没有新增family或role。** 七family、十一role、十七合法绑定不变。16格是一个Cell内部的潜在状态，不是16种细胞。新配置实现联合belief与目标程序的组合，不能据此宣布第八family或新的外部权限。依据为未变化的`codex-rs/hepta-neuron/src/cell_role.rs`及hepta-types角色定义。

**2．确实新增独立CellKernel复合核；Mixed尚不支持。** [phase_pair_program.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/phase_pair_program.rs)中的`PhasePairProgramConfigV1`直接实现sealed `CellKernelV1`，对应独立`PhasePairProgramCheckpointV1`和`CellCheckpointV1`。lib已注册并公开导出，配置摘要使用明确的`hepta.cell.phase-pair-program.rust-p32-fast-slow.v1`身份。当前应说“**五种既有基础核版本，加一个PhasePair复合核，共六种具体配置**”。

[cell_mixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/cell_mixed.rs)仍只有Sparse、Temporal、TemporalV2、Program、PhaseBelief五variant，没有Pair的config/checkpoint分支或`From`转换。Mixed和Role wrapper不是新的基础数值核。默认Sparse sequence bridge与Agentd也未在这三个提交中增加Pair入口。

**3．完整16态posterior保留耦合。** [phase_pair_numeric.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/phase_pair_numeric.rs)表示两个C4物理轴的4×4联合分布。第一通道观察fast符号，第二通道观察fast/slow是否同号；后者可产生后验相关性。传播逐轴作用于完整joint mass，不归一化各切片，也不改成两个边际的乘积。fast混合时仍保留slow信息。发生率与传感器law是显式已知参数，尚不是学得的世界语义。

**4．goal是持久离散状态，与物理时钟分离但原子提交。** 同一checkpoint保存16个binary64 posterior位模式及完整Program checkpoint。冻结selector有一位fast/slow目标：Keep保留，Fast/Slow显式改写，随时间不衰减；它只是目标选择位，不是自然语言目标理解。每个事件先按elapsed传播并吸收当次传感器，再应用当次goal，最后从posterior作只读forecast并选择相应边际；保存posterior不随forecast前移。

输入为两个{-1,0,+1}传感器和Keep/Fast/Slow三选一，共五feature，复合readout宽度六；零传感器表示缺失。初始sequence必须1；后继sequence连续，时间差严格为正且不超过max_gap；时刻加forecast horizon溢出拒绝。clock epoch、runtime、generation与实际两份完整参数bytes绑定配置身份，旧checkpoint不能因同shape换模型或换钟继续使用。fixture为fast rate 1.25、slow rate 0.125，max_gap为64秒，默认horizon为0。

**5．已有真实typed owner路径和回放规格，尚非普通任务采用。** [cell_phase_pair_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/cell_phase_pair_journal_tests.rs)用真实`CellOwnerJournalV1<FileAnchorWitnessStore,PhasePairProgramConfigV1>`及原prepare/infer/decide/commit API，定义两项测试：posterior与goal同frontier提交、文件重开一致、exact replay不重新encode/dispatch、同operation异goal冲突、后续运行对照/owner隔离；以及rate/sensor/horizon/clock/runtime/generation变更拒绝、journal/witness字节不变。

测试transport仍是有界数值fixture，queue/latency/memory是构造值，calibration刻意设置为宽松功能路由条件。Action receipt保持`AuthorityPosture::DENY_ALL`。这足以说明真实owner API与持久路径已被接入测试，不能说明已有设备准入、经验ECE/OOD、普通Agentd调用、独立artifact采用、真实下一任务或任务净收益。`prediction_error_q24=plus.min(Q−plus)`是边际模糊度，不是已测任务误差。

[phase_pair_program_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/phase_pair_program_tests.rs)另有五项数值/状态测试规格，含独立16×16生成元uniformization对照、跨tick边际投影丢失相关性、fast混合保留slow、goal与forecast、frontier/身份拒绝。三项提交消息说明恢复自历史保留的七项Pair测试及原包门，并明确历史成绩不是当前main新执行；本次未重跑或复核完整历史运行归档，不能将这七项记成本次通过。

**6．后端明确为Rust P32，尚无Pair HIA资格。** Pair直接调用[phase_belief_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4/codex-rs/hepta-neuron/src/phase_belief_cell.rs)中的Rust传播函数；该文件此次只把原函数改为crate可见。算法采用小步32阶项、循环卷积平方及每轴rate×time≥40时的均匀近似。P32是算法profile；参数采用f32位编码，主要计算与joint状态为f64。开启hia-native不会悄悄替换Pair后端。

本次没有新增Pair的HIA入口、Core/ELF/ABI执行或设备资格；旧四相PhaseBelief的HIA证明不能继承为16态joint+Program证明。有限oracle案例容差`2e−11`也不是全参数机器证明；同binary/platform回放不能外推跨平台bitwise一致。

该增量使“同一个权威owner原子保存可衰变相关belief与不衰变目标”从架构提案成为生产源码原型。下一步可复用此合同，但仍需Pair的Mixed/普通worker接线、经验校准与真实条件law、费用账、typed credit/migration/split、独立选择和新run采用；goal setter不等于自主目标生成或持续学习。

审阅范围还包含`codex-rs/hepta-neuron/{BUILD.bazel,fixtures/phase_pair_numeric_v1.json,fixtures/phase_pair_program_selector_v1.json,src/lib.rs,src/cell_journal_tests.rs}`：两fixture加入BUILD，lib导出核与checkpoint，journal测试入口注册Pair。固定提交的`CellKernelV1 for`检索得到六具体核及Mixed/Role两包装；Pair标识在codex-rs只命中实现、两测试、lib、BUILD，未建立Agentd或infer-worker-host调用。该负搜索限定于这些固定符号，不作为全程序动态可达性证明。

## 9. 最后固定截止的研究与执行记录

本节审阅截止固定为 `cbec7cd37ea2a5b89942d66fbf5474c73fca7385`。相比本会话风险桥提交 `11ea42b`，七个并发提交增加31条路径，没有改变本会话的三个Circuit文件、HIA原件或冻结风险桥。本节只读取已发布源码/记录，未重跑这些并发实验；后续main前进不自动扩大此审计范围。

### 9.1 多模态保留训练：静态资格与实际报告分开

固定目录新增最终34源/217,834字节装配的协议、变更和独立静审，源清单SHA为 `fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`。它保持零残差 `E_t+C` 起点，在原完整law cotangent上加train/development-validation逐模态门，允许零接受和付费回滚；validation用于选择，已暴露test不能恢复为首次开放确认集。

[该截止的README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/research/ndu_portfolio_continuation_20261229/baseline_preserving_training_20270101/README.md)报告一次35.047920347秒执行、768预测/64反向，四臂各六候选全部被train语音保留门拒绝、0接受、原权重保持且最终质量门失败。不过，本次按这个相同commit读取它所链接的 `ACTUAL_READOUT_ZH.md` 和 `ACTUAL_READBACK.json` 均返回404；比较树也未列这两份原件。因此本审计记录该README的负结果陈述，同时把执行细节列为**报告级证据、完整原件尚未在该截止交付**，不伪称已独立核对这次训练结果。静审通过与实际质量失败没有被合并成训练成功。

### 9.2 固定dual反馈：已发布本地与Colab原件

[`710693ab`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/710693ab5068235c173ab28067524fb4b0407d13)新增[实际运行说明](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/RUN_ZH.md)、结果、环境、冻结清单、计数修正历史及去标识云回执。它将第7节当时仅在提交中列出的资格落为可读原件。本次已读取RUN、Colab回执与fresh-child说明，未重新运行其75位参考或2,129检查。

同一六源、同一面板在本地与HeptaRuntime Colab各记录2,129项通过：25正向状态、3正向根拟合、18预期拒绝；反馈入口335次含320成功/15预期异常，其中tower的288次已经包含在335内。根拟合真实入口6次含3成功/3预期异常，旧v1只记成功3次的历史与修正仍保存。两个平台重放不是两组独立任务，也没有采样受控路径。

云回执记录新建任务自有CPU runtime和独立Python科学子进程，状态COLLECTED、科学执行停止、自有runtime/kernel释放均确认。该局部云成功不消除其它历史UNKNOWN任务。科学段约1.500秒不含准备、import、分配和回取，不能用于公平加速或全成本结论。条件风险数值门与单事件求积仍无全可达域向外误差界；HIA/native、owner写入与设备执行均为0。

### 9.3 对象任务细胞：构权、继承修补与整数HIA会话

审计截止固定为 `cbec7cd37ea2a5b89942d66fbf5474c73fca7385`，不延伸到之后主线。核对 `964502da`、`f3cf6546`、`f6fcf0fa`、`cbec7cd3` 四提交，增量只有 `tools/hcsn/program_cell_20261231/object_tasks/` 下九个源码/README文件，`codex-rs`、`hia`、`docs` 均未改变。本段只读源码、资格入口及提交说明；下述运行成绩属于原并发执行，不是本轮新测试。固定树未随这九文件提交原生成的模型包、native库、`QUALIFICATION.json`、`SUMMARY.json` 或 `SESSION_TRACES.jsonl`；本次没有独立读回这些原件，不能将提交说明升级为本轮完整执行保管审查。

#### 1. 实质进展与输入边界

这批实现补上了一个具体的程序细胞纵向片段：**直接构造生命周期权重 → 对父代数组作受约束继承修补 → 匹配权重的HIA整数后端 → 绑定观察的Python会话与提案**。它有完整行为比较及失败拒绝接口，不只是新增角色名称。[模块说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/tools/hcsn/program_cell_20261231/object_tasks/README_ZH.md)

输入仍是调用者已经提供的语义对象。`objects.py::Node/Frame/Goal` 接收UID、role、label、边界框、visible/enabled和明确Goal；`select` 使用Unicode规范化后的精确标签匹配、几何关系与可操作条件。陌生名称由Goal同时提供，测试说明匹配不依赖固定词表，不说明自然语言理解。这里没有从原始像素、声音或自然语言中识别对象，也没有真实设备驱动。

`qualify_sessions.py::make_case`用固定种子生成标签、几何和干扰对象；`IndependentObjectEnvironment.act`独立检查UID和矩形命中，再按脚本给出success/no_effect/uncertain。该独立环境不调用被测选择器构造答案，具有协议对照价值；观察和结果依然是构造场景，不能称自然模态或live-device成功率。

#### 2. 264整数、10个F32与四项继承编辑

`policy.py::source`手工定义11条生命周期规则，维度为4状态、9事件、6输出。由既有编译器得到的整数参数数目为 `11×(4+9)+11+4×11+6×11=264`，另外有4个初始状态位。对象选择还依赖宿主的六个固定合取系数和一个偏置，以及字符串/关系代码；这些语义不能归给264个状态机参数。

`Model.authored`用既有保护编辑器直接构造2×5、40字节的F32几何头。它给出矩形内部的固定比例位置；`Model.point`把存储矩阵转为float64在宿主计算，不是HIA执行的感知头，也不是本轮训练得到的参数。[权重与分化实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/tools/hcsn/program_cell_20261231/object_tasks/policy.py)

`differentiate_recovery(parent)`复制父代已有数字数组，只改四处：`update_weights[4]: -1→0`、`update_weights[37]: 1→0`、`output_weights[4]: 0→1`、`output_weights[48]: 1→0`，保留point字节和父代其他特化。唯一允许改变的映射是状态 `(armed,pending,done,failed)=(1,1,0,0)` 收到no_effect：由失败停止，改为保持armed、清pending并请求新观察。其余 `16×9−1=143` 个映射逐项比较完整Step，包括state/output/guards/active；重复分化为零编辑，测试禁止重新编译一个新标准模型替代继承。

这是预先指定的四参数程序修补及小状态空间保留，不是自动学习编辑位置或通过训练优化目标。143项是单步映射，不是143个任务，也不保证经过允许变化的转移后整条轨迹不变。

#### 3. HIA实际承担的部分

`hia_integer.py::render_program`在 `numeric.Weights` 的canonical conjunction约束下，把guard系数降为整数掩码；首个匹配规则、状态更新、输出、guard/active trace均进入生成的HIA。`compile_kernel`调用固定Hepta `dc7c2d68440cc030426054e19665b6f20a85290a` 的官方assemble/native builder；`NativeIntegerCell.forward`经`ctypes`调用机器代码，不以Python转移代替显式native后端。[HIA实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/tools/hcsn/program_cell_20261231/object_tasks/hia_integer.py)

ABI为 `program_step(u64 state_bitset,u64 event_index)->u64`，打包state/output/guards/active，限制 `n+o+2r<=63` 并保留 `UINT64_MAX` 为无效输入。冷加载检查weights、generator、numeric、HIA source及native库身份；匹配的权重与后端须显式传入Session，错误不静默回退Python。

宿主仍承担对象选择、几何头、观察版本/时间、会话绑定、尝试预算、反馈真值和提案管理，编译器也仍含Python工具链。这是新专用实现，不是失踪历史HIA模块的恢复，更不是全模型HIA自举。内容摘要核对不自行提供外部执行权限。

原 `f3cf6546` 提交说明报告ROG实际资格：16个kernel、4,156次完整Step对照、8,192次序列转移及冷进程/拒绝检查通过。`hia_integer_qualify.py` 的口径与此相符：两个任务权重加14个固定种子的随机/边界权重；任务权重各有32条128步因果序列，所以8,192是转移数，不是独立任务数。小状态宽度穷尽，32位边界kernel只取有界状态样本；不能推广成任意ProgramCell或编译器精化证明。

#### 4. 原48/96→64/96与192对轨迹的口径

`qualify_sessions.py::SCRIPTS`规定六个脚本环境，每个16个新名称/几何变体。单个变体的期望如下：

| 环境 | 父/子完成 | 父/子提案 |
|---|---:|---:|
| 首次成功 | 1 / 1 | 1 / 1 |
| 确认首次无效果、随后成功 | 0 / 1 | 1 / 2 |
| 效果不确定 | 0 / 0 | 1 / 1 |
| 两次无效果 | 0 / 0 | 1 / 2 |
| 歧义后唯一 | 1 / 1 | 1 / 1 |
| 陈旧后新鲜 | 1 / 1 | 1 / 1 |

因此提交说明所报每后端父48/96、子64/96，提案96→128，与脚本合同一致；新增16次完成全部来自“确认首次无效果、第二次成功”。另外16次新增提案发生在最终仍失败的两次无效果环境，不能从成本中删除。源码中的 `(16−32c)/96` 只是完成计1、每额外提案付c的构造效用示例，不是实测全成本净收益。[会话资格入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/tools/hcsn/program_cell_20261231/object_tasks/qualify_sessions.py)

实际面板定义为96案例×父/子×dense/HIA，即384次Session run，形成192对跨后端投影轨迹。投影只移除随机Session UUID，保留其余模型、状态、提案和帧身份，并检查native调用数等于模型步数。192对相符是后端一致性，不是192个独立设备任务。另一个测试面板的96选择场景×3排列也不是288个独立任务。

原 `f6fcf0fa` 说明记录32个object/session测试与10个分化/内核边界测试，覆盖歧义、陈旧观察、session隔离、事务失败、重试上限、内部几何点和受保护映射。本次仅阅读这些测试及其原执行说明，不将它们计为本轮新增通过。

#### 5. 与Rust Cell、七阶段和采用的关系

`session.py::Session._step`确实连接Python会话与显式整数HIA后端；`observe/revalidate/feedback`提供有用的提案新鲜度、版本、绑定和预算边界。Session没有设备I/O；`POSTCONDITION_OBSERVED`是调用者的事实断言，不是模型自行观测到后置条件。[会话实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbec7cd37ea2a5b89942d66fbf5474c73fca7385/tools/hcsn/program_cell_20261231/object_tasks/session.py)

本九文件路径没有生成或消费Rust `CellOwnerJournalV1`、`CellPopulationRunV1`、`LearningIterationCoordinatorV1`、独立Selection或NextUse的真实采用receipt；分化说明、模型摘要和资格输出也不能替代这些owner。运行中Session的状态保护及native冷加载，不等于持久业务journal、原operation消歧或跨进程任务恢复。

因此可以承认“构造对象任务上的参数继承修补、专用整数HIA后端及宿主会话合同”的实质进展；尚不能据这批材料关闭普通Rust Cell任务接线、自动七阶段学习、独立采用、真实设备效果或完整成本收益。最小下一步应绑定一个真实原owner和独立的观察/后置条件来源，保留同预算对照、全部额外尝试成本、当前版本及下一任务使用证据。
