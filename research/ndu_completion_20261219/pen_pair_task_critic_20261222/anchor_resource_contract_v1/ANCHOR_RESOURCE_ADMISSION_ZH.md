# Baseline 锚定左新／右旧：完整成本门与共同绝对资源帽

状态：source-only 接受接口与证明；未执行新头、模型、故障注入、定价或本接口。旧科学输出、旧失败记录和判据保持。本文接 FAILURE_ANCHORED_NDU_ZH.md 修订 26b7b63f6d41101dec097a17fcd0cc4145f8a7ae；该文 F19 是逐路径矩差，F19a 才是同 μ 期望差。本接口不重跑 Root 已完成的 90／91 诊断，不新增 Owner、调度器或通用账本。

## 1. 必须先固定的两个不同任务

原 baseline 为同一请求上已付费完成的左 stop4、右 stop8；候选先完整保留这一 pair，再可选计算冻结新 stop4 左头，成功时返回“新左、原右”，可恢复失败时返回完整原 pair。离线诊断的潜在成功输出不等于已执行这段在线程序。

| 固定合同 | 必须通过的费用条件 | 质量条件 | 不能推出的结论 |
|---|---|---|---|
| A：完整成本不高于 baseline | 原合同指定的全部成本指标、单位、统计规则和同一 μ 比较均满足；另保留原绝对路径帽 | 同 μ joint moment 严格改善，逐输出风险不增 | 质量收益不能补偿一个独立硬成本门 |
| B：共同预设绝对资源帽内优化质量 | baseline 与候选都在同一个预先声明的完整资源帽内；候选所有额外工作入账 | 固定外部质量效用和风险门不变 | 不声称候选更便宜，也不声称净费用效用已改善 |

若原问题要求 A，不能因为候选多做一个头而自动改成 B。B 可以是明确的新任务 epoch；其上限须在新的接受决策之前固定，并对两方案共同适用，不得读完本次结果再抬高。若原 utility 已含实际费用，B 的纯质量目标也不能替代该 utility。要保留净费用目标，就另核本文 §6 的同一 driver／价格合同。未知物理价格、时延上界或交付费用保持未知，相关门不得标为通过。这里新帽的预设是对下一次执行／接受决策而言；已暴露 cal128 不能因此改称盲测或独立验证，当前 anchor 本身来自已保留结果的机制诊断。

费用合同应指定 pathwise、同 μ 期望或其他原已声明的门。例如期望成本门是对每一固定根顶点 μ_i 核 E_{μ_i}(C_A-C_0)≤0；它不是每条路径 C_A≤C_0，也不是每个内部节点重新选择一个最坏条件 μ。任何额外要求的逐路径上限仍独立成立。

## 2. 原代码可定位的工作，不扩称完整物理成本

### 2.1 两个原付费头和十二个真实 point

固定 point 源 b421c3b84f95dacabecfe573ca8bff83eb82b56d，12984 B，SHA256 b1c35601c01eb891b5c7f8c92aff9681a73ff6498086d9c960d126b43dffc17b；portfolio 源 ac26a4f90343f55a19e6464cd8050efc78c16121，11860 B，SHA256 fa3a3f8c59795a2fff108af50872c39bccee7de77033a6208ed0d4f2497ac56b。

原 HcsnPenPortfolioV1::limit_for_points(12) 按 2 BEGIN + 12 POINT + 2 EMIT 给出下面的所选算子上限。它不是全部分支的实际计数，hit 操作可能小于预留；实际 used、held、remaining 仍取本次原 session receipt。

| 原 15 维字段 | 12 point／2 Emit 上限 |
|---|---:|
| normalized_coordinates | 24 |
| decay_f64_exp | 2 |
| projection_fma | 288 |
| table_fma | 576 |
| sigmoid_exp | 576 |
| shape_exp | 288 |
| hit_ln | 288 |
| hit_exp | 288 |
| hit_expm1 | 288 |
| readout_fma | 960 |
| feature_divisions | 48 |
| cells_started | 288 |
| cells_completed | 288 |
| points_completed | 12 |
| boundary_state_finite_words | 1152 |

原 source 明说 loading、checks、copies、control、I/O 和完整物理成本另计。Emit 只有 Ready 可调用；每次 480 次 F32 readout FMA 与 24 次 feature division 在操作发生处扣费，成功进入 Emitted，错误保留已花前缀并关闭。不得从 Emitted 恢复成 Ready 免费再算一次，也不得从原两头的 960 FMA 中减掉原左头：baseline-first fallback 已真实计算并需要保留它。

正常 baseline 完成时应核两个 child point counts=(4,8)、paid_mask=3、输出均存在且有限、模式与原 API 完成态一致、held=0、used 为两 child used 之和、used+remaining=limit；同时核原控制操作账。只看到一个“passed”字段或八行旧机制 fixture 不足以建立本请求的这些事实。

### 2.2 原冻结新 stop4 左头的有限增量

固定 pen_stop_readout.py 源 17510ca6f2fbea0499da40fd286ee8f97a16bfb0，15341 B，SHA256 4dd9cf9667c6950813cdf0d2b105cca1222dec04dbe626283ce4fde663fa41ea。这里只调用已有 StopHeads.predict(4, words, work)，不重新拟合、改权重或换截距；HEADS 原 artifact 14168 B 的实际接受 pin 仍是必要输入。

输入是原左 stop4 的 48 个 finite F32 words：24 个 sum 和 24 个 last。state_feature 使用固定 sum/8，不改成 sum/4；实际路径先在 binary64 除 8，再转回 binary32 后提升到 F64。下表保留原账本字段名，不能把其 feature_F32_divisions 名称解释成实现没有 F64／pack／unpack 工作。

| 原增量账字段 | 一次正常成功预测 |
|---|---:|
| head_predictions | 1 |
| head_prediction_returns | 1 |
| feature_calls | 1 |
| feature_F32_divisions | 24 |
| feature_F32_to_F64 | 48 |
| head_standardization_subtractions | 48 |
| head_standardization_divisions | 48 |
| head_multiplies | 480 |
| head_additions | 480 |
| head_class_comparisons | 9 |

每类 score 从该类截距开始，按 j=0..47 顺序执行独立 F64 multiply，再 F64 add；不得换 FMA、BLAS 或改变归约顺序而称原字值不变。最低 index 的 argmax tie 规则也固定。原 charge 在相应工作前预扣，返回次数只有完成后增加；预算拒绝及算术失败保留已花计数，不能补成一次完整返回。

上述十字段不是整个新头调用的完整机器账。至少还要保存并限制：读取／校验 HEADS，解码和有限值／shape 检查，48-word snapshot 与复制，feature pack／unpack，分支与有限检查，十个 score 导出及类输出，原 pair 保留与完整 pair 选择、恢复、持久化和交付。若它们已在真实共同服务缓存中，可按预先固定的缓存／摊销合同记账；不得为当前 cal128 临时除以 128，也不得在新代码里自动认为可复用。

原 F64 predictor 的数值和上述逻辑工作已可静态定位，但一个新 Rust/HIA/其他实现仍需固定 dtype、FENV、操作序及真实 paid path 的逐字对照。保存的离线 words 只支持确定性离线评分，不证明在线新头已经运行或省算。

### 2.3 十二点预算已用尽当前锚定方案的点分配自由度

这里“逐路径右锚定”还要求真实计算原右路到 point8，而不是借用另一次运行已计算的右输出。若每条成功路径共享 points_completed≤12，右完成8点，左至少完成当前共同前缀4点，则计数非负性强制左恰为4、总计恰为12。原模型的其余算子预留即使有未使用余量，也不能取消 points_completed 这一独立坐标的上限。若在相同调用里先完成 baseline 再追加 refine，原十二点已经支出，不能回补。

所以当前固定48＋matched stop4 head 的收益主要检验 prefix-matched readout；它不证明动态 portfolio actor、风险 critic 或 NDU 逐步分配比静态选择有效。后续动态 actor 必须把这个同 decoder／同全部费用的固定48方案作为必要的强 comparator，而不能只比失配的旧 stop4 head。是否真正交付和费用可行仍按本接口分别验，不因其成为 comparator 就预填通过。

要重新获得分配自由度，需要在原合同内确实存在多个可行、可区分的计算／输出动作，并给每一动作合法的条件风险预算和完整资源分配。例如放弃逐路径右8锚定须重新证明右风险门；改变总点帽、引入新的更早 prefix decoder 或用另一个已计算右输出都属于新合同／额外成本前件。提高预算不能作为相同预算下动态控制收益的证据。当前 HEADS 的4/6/8菜单、已冻结训练／cal／test拆分和本轮候选都不因此改变。

## 3. 原成本门 A 的可判定结论

把本次所有已声明成本类别合并成共同坐标的向量 C；不同单位不直接相加。假设两条耦合路径的 baseline 阶段与交付合同相同，且候选没有任何已证明省去的工作，则

C_A(ω)=C_0(ω)+E(ω)，E(ω)≥0。                                      (A1)

E 包括成功或失败前的全部可选工作、校验、选择与额外交付代价；公式不是由“源码大致相似”得到，须由实际 prefix 身份与账本接合建立。若某个坐标 E_j 在正 μ 质量上严格为正，则 E_μ(C_Aj-C_0j)>0；相应零余量成本门拒绝。若合同给已知固定非负价格 p，且 E_μ[p·E]>0，则该标量成本门也拒绝。证明直接由非负积分与严格正集合成立。

就当前程序结构，原 native15 上限可能仍过，而新头 work 坐标非零。只核 native15 再宣称“全部成本不增”不满足 A。另一方面，逻辑操作增多不独自证明某机器上的墙钟、能耗或收费一定增多；没有真实价格／测量时这些指标是未判定，不是 0，也不是已证恶化。若作者声称省掉其他工作，必须给同一合同下实际省去的分支、字值一致与费用证据，不能直接在 E 上填负数抵销。

A 的实现返回按指标区分的 pass／reject／unknown；只有所有必需指标均 pass，才有完整成本准入。某个质量门通过或极小 F64 误差不能把 reject／unknown 升为 pass。

## 4. 合同 B 的最小在线接受接口与归纳不变量

### 4.1 只增加一次可选头，不复活原 session

接口复用原 PortfolioSession 的 begin／step／Emit 和原 StopHeads.predict；不把相同形状的虚构 receipt 当实调用。建议接点只做：

1. 按已冻结原 schedule 完成 baseline(4,8)，保留原两头完整输出，以及左 stop4 的 48 个实际 sum／last words。snapshot 来源可以是原仍可读 view，但不能改变 child mode；额外 view／copy 计入原控制或新辅助账。
2. 核 baseline 返回候选的完整身份、原 session 完成／余额关系、原右输出字值、模型／HEADS／运行库 pin 和固定输入 identity。不在该在线接口接收 label。
3. 在新头任何工作之前，检查一整次新头上限及成功／失败收尾的共同储备。未足额则不运行新头，选择已保留 baseline；这个拒绝仍记录已花校验与交付工作。
4. 至多调用一次冻结 StopHeads.predict(4, raw48, work)。每个实际操作沿原 charge 顺序记账；异常保留 work 的当前前缀，不 retry，不调用原 Emit 再造 baseline。
5. 成功时构造一个完整 pair=(new_left, original_right)；可恢复失败时构造完整原 pair。不得先提交半个新 pair 再尝试补右。完整 pair 的实际返回／提交记录独立于“内存里已有结果”。
6. 尾部核原 15 维没有因新头被减记，新头只有一个 attempt／至多一个 return，所有固定身份和返回右 words 相同，完整账与截止条件成立。保留失败原因、阶段、全部已写／已返回前缀。

这些是可实现的接线条件，不声称当前已部署。已有保存数据评分只能供第 2 层的离线质量接受；在线第 1–6 步仍需实际新程序和原返回链核验。

原 baseline 本身失败的请求仍以原 failure payoff 留在同一根 law 和同一统计分母；只有两方案该分支的真实结果／费用确实相同，才能把其相应差记为零。不能筛掉 baseline 失败行，再把条件于成功的改善称为原无条件任务改善。可选阶段发生在完整 baseline 已保留之后，也不自动证明外部最终交付。

### 4.2 共同帽与可恢复失败储备定理

令完整已声明资源向量 L≥0 在 epoch 开始固定；原生 15 维、新头十字段、辅助／I/O 等不能混单位。对每个坐标维护已花 U、已预留 H、可用 R，初始满足 U+H+R=L。原 session 的账保留；外层只组合其实际 receipt 与新工作账，不重写原内部余额。

设可选头每个允许前缀的原记账数不超过 h（§2.2 给其成功上限），结束后的成功提交及可恢复失败返回分别有已证明上限 d_S、d_F。令 d=max(d_S,d_F) 逐分量取最大。若新头开始前 R≥h+d，预留 h+d；若不满足，只走已有 baseline 的可付费返回分支。原 baseline 交付的最低储备也必须在开始 baseline 计算之前已保留。

每次操作先检查对应储备，再记录实际扣费。未验证的调用／系统异常保留其未决 held；只有已核完整实际前缀，才能释放“预留减实际”的部分，不能把已发生费用退回。原 head 的有限 charge 可作为该子账，外围持有整次预留；遇到缺失／损坏的子 receipt 就保留预留并拒绝正常完成，不能按空账退还。

**定理 A（固定可恢复域的资源保持）。** 若所有允许操作与收尾在上述预留覆盖内、原 count／状态 transition 真实执行、每次结算只释放未用预留，则任一前缀 U,H,R≥0 且 U+H+R=L。可恢复成功或失败完整结束时 H=0、U≤L；失败前已花工作全在 U 中。

证明：预留只把非负量从 R 移到 H；实际扣费只把所覆盖量从 H 移到 U；经验证的未用量只从 H 移回 R。每一步保持非负和总和，有限次归纳成立。原子内部失败若发生在扣费之后，扣费仍在 U；若外层尚未结算，覆盖它的 H 不释放。最后的分支只使用 d 所覆盖的剩余储备，因此在给定可恢复域内保留完整返回的能力。□

本定理是被声明并实际覆盖的资源计数结论。逻辑操作数不能自动给墙钟、峰值内存、磁盘、系统调用或真实价格上界；相应项目若属于任务硬门，必须用原运行层的实际上限／收尾保证接入。有限工作也不保证进程不被外部 kill；不可恢复或交付失败域 D 仍按失败理论计入，不能当作正常 fallback。

### 4.3 最少机器字段与判定顺序

一个纯接受函数 assess_anchor_receipts(task, baseline, optional, returned, offline) 只消费已有原件与新原件，不能自己补造成功。task 明确 mode=A 或 B、原效用标尺、根 μ 家族、各成本指标的单位／门、不可恢复失败的评价、全量源／runtime身份、已冻结候选。baseline 要含原 input/model/pair/raw48 的来源和原 session 原账；optional 要含完整 attempt stage、原十字段、辅助费、实际输出或异常；returned 要指明究竟交付哪一个完整 pair，右输出逐字身份，以及该返回也受计量；offline 则含同一质量 law 的 moment 外包、逐输出风险和允许失败损失界。

判定按以下优先级：
- 身份或 baseline 失败：拒绝“锚定成功”声明，按原失败合同保留原件。
- 可选工作储备不足：不调用可选头；返回 baseline 仅在原交付条件成立时可确认，不宣称质量严格改善。
- 可选头成功但 word／finite／费账／完整 pair 校验失败：走仍可执行的受控 baseline 返回，否则记录 D；不把校验失败输出用于质量优势。
- 完整 actual-return 域成立后，分别评估质量、左风险、右风险、失败预算和费用。任一必需项 unknown 不产生 whole_task_accepted。
- 无实际新程序证据时可以标记 offline_quality_bound 和 source_operation_bound；不得标记 online_anchor_delivered、full_physical_cost_admitted。

保留本轮所有拒绝结果。更改 HEADS、fee、driver、阈值、数据支持、候选或失败预算都是新 epoch，不覆盖当前结论。

## 5. Root 已完成诊断给出的具体余量，及它没有给出的费用许可

本节输入来自 Root 已执行且原件保留的 cal128 诊断；本文没有重新读取未见 test、运行模型或重复 90／91 枚举。候选是原 allocation(4,8) 上冻结新 stop4 左头＋原 stop8 右头；原 baseline errors=(118,14)，理想候选=(27,14)，右 128 个类逐一相同。95 行改善、4 行损害、29 行不变；改善中原右错 12 行、原右对 83 行。均为已暴露经验 law，不是新独立泛化证据。

置 t=exp(-5/2)、c0=t(1-t)>0。Root 的同 μ 顶点精确删除诊断给出：
- 最坏移除至多 90 行改善、且可恢复 fallback 真正交付原 pair 时，左风险上界 -383/65536，质量矩差上界 -κ90，其中 κ90=(383/65536)c0>0。
- 可移除 91 行改善时，存在 +c0/512 的 moment 恶化 witness。
- 因而在第一个限定域里，质量 CE 同 μ 增益至少 κ90/5；该式使用质量 reward∈[0,1]，不是含任意费用的净 utility。

这里“90”是已保存 128 行上的对抗删除预算，不是现场故障率已测得≤90/128，更不是未知输入的失败概率。此结论依赖实际完整 baseline-first 返回；右门余量是零，任何额外未返回且把原本正确右输出判错的质量都必须另核，不能由左裕量抵消。

**可计算的净费用附加门。** 若原任务确实用 r-C 作为终值、费用已在同一 utility 单位固定，则必须先取得包含共同 C0 的 κ>0 与 m_pre≤Mbar；输入依赖 C0 的指数权重不能从当前纯质量 κ90 直接省去。这里 κ 必须是对真实预费用 m_pre 的同 μ 剩余改善量：已扣除本次可选头失败移除收益、未闭返回分支及数值／scorer／模型误差的正确上包。若手中只有理想余量 κ_ideal，应先证明 κ≤κ_ideal−B_failure−E_other 且 κ>0；未知损失不得置零，也不得在费用公式之外悄悄遗漏。对额外费用 0≤K≤Kbar，修订 F19a 给

ΔM_A(μ) ≤ -κ + (exp(5 Kbar)-1) Mbar。                           (A2)

若 0≤5 Kbar<1，可不新增 exp/log 计算而用 exp(x)≤1/(1-x) 得到充分门

5 Kbar < κ/(Mbar+κ)。                                           (A3)

证明：对 0≤x<1，逐项比较指数与几何级数得 exp(x)-1≤x/(1-x)；代入(A2)，解 Mbar x/(1-x)<κ 即得。若使用 κ 的向下有理外包与 Mbar 的向上有理外包，方向保持。□

仅当共同 C0 是已固定常数（特别是 0）时，共同正因子在(A2)/(A3)中可消去，才可用当前质量 κ90 与质量 Mbar=1 给相应 sufficient threshold。输入依赖共同费用需要原 μ 全 law 重算或足以覆盖重新加权后的集合；现有 restricted μ 族一般不闭合。任何 Kbar／价格未知时，(A3)只是精确门公式，不是已经通过。

合同 B 若固定的是纯质量效用，则无需把未定价格强塞入(A2)，而应诚实完成绝对资源门；这与承诺一个含费用的原 NDU 目标是两件不同的事。

## 6. 一般递归 NDU：失败与费用沿同一正运输传播

本节沿用已封连续合同 e6d37b013e1ab35a06231101e5a2eb99ed0a485f 的比较前件：usual filtration、适当 càdlàg 过程、完整 Brownian／互不共同跳的 marked-noise 表示、正的 jump／boundary aggregator、共同有界值盒和相应解唯一性、积分真鞅／可积条件。仓内 NF 基础 driver 是 y-only；z／jump 的一般式是具有额外前件的扩展，不由当前确定性 PEN forward 自动实现。

固定同一个根 μ、同一外部效用 epoch 和耦合 filtered law。令 I 为潜在理想方案，A 为真实失败／费用方案。两者若时长不同，必须用真实模式状态在同一比较时轴上定义 utility；停止后吸收规则要保持原 driver／终端合同，不能为了套公式擅自把停止后的 driver 置零。

在完整 transformed driver 中线性化差值：
d=F_A(t,Y_I,Z_I,Q_I)-F_I(t,Y_I,Z_I,Q_I)；
其余 Y/Z/Q 差形成系数 a,b,γ。自然 reset 的 J、强度或 state 改变全部进入这个完整 driver 差，不能漏记或再重复加一次。可预测边界则写成
J_A(Y_A^+)-J_I(Y_I^+)=ell·(Y_A^+-Y_I^+)+deltaJ，
ell≥0，deltaJ=J_A(Y_I^+)-J_I(Y_I^+)。

设 Γ 为这一比较产生的同一个非负 adjoint，连续／自然跳段满足
dΓ=Γ_-[a dt+b dW+Σ_r γ_r dNtilde_r]，γ_r≥-1，
可预测边界乘以 ell。对适当 stopping／终端条件应用乘积公式与真鞅条件得

Y_A(0)-Y_I(0)
 = E_μ[Γ_T(ξ_A-ξ_I)+∫_0^T Γ_t d_t dt
              +Σ_τ Γ_{τ-} deltaJ_τ]。                          (A4)

推导：对每一无可预测边界的区间，将 ΔY 的线性项与 dΓ 的连续／补偿跳交叉项逐项抵消，留下 Γd；鞅项条件期望为零。在每个边界用上述代数分解，未来 continuation 差乘 ell，新增 deltaJ 用入边权重 Γ_{τ-}；有限次拼接即得(A4)。所有项用同一 Γ，不能对随机时长的“本段费用”和“剩余 continuation”分别取不相容的最坏运输后仍声称一个 Tε 界。

### 6.1 物理扣费与 utility 惩罚的必要区分

物理 budget 减少只定义后续可行动作，不自动产生 -K 的 utility 项。下列三种仅在外部合同逐项声明时成立：

| 明确的 utility 机制 | (A4)中的对应缺陷 | 费用损失上界 |
|---|---|---|
| 终端 r 改为 r-K | ξ_A-ξ_I 含 -K | E_μ[Γ_T K] |
| 完整 driver F_A=F_I-k_t | d_t=-k_t | E_μ∫Γ_t k_t dt |
| 可预测 jump aggregator J_A(v)=J_I(v)-k_τ | deltaJ_τ=-k_τ | E_μΣΓ_{τ-}k_τ |

k、K 均用既定 utility 单位，不能拿未经定价的 FMA 次数代入。若费用作为 f 的非线性输入，则应直接计算完整 F 差或它的统一上包，而不是假定 d=-cost。若新工作还改变时延、失败概率、后续可行域或输出，则这些差异也在 d、ξ、J 或状态/law 条件中，不能只计一项“新头价格”。

若潜在理想策略对 baseline 已有根增益下界 g_μ，A_F≥0 是固定上界，K、k、ε 诸损失项均非负且满足上述可积条件，并且
ξ_A-ξ_I≥-A_F 1_F-K，
d≥-k-ε_d，
deltaJ≥-k_τ-ε_τ，
则由(A4)的正性逐项得到

Y_A-Y_0 ≥ g_μ
 - E_μ[Γ_T(A_F 1_F+K)
       +∫Γ_t(k_t+ε_d,t)dt
       +ΣΓ_{τ-}(k_τ+ε_τ)]。                                    (A5)

严格改善要求右侧对所有原根 μ 为正；相应硬风险与资源门仍须独立通过。这里不使用失败与质量／费用独立性。若原理想改进界来自 critic，g_μ 必须已经扣除同一值盒内的 residual、模型漂移和 argmax 误差，不能把自报 critic 增长直接填进 g。

### 6.2 可以数值代入的保守损失界

若基本 y-only profile 的所有自然 jump J=id，且无 z／jump driver 导数，Γ 在连续段是普通正积分因子。若 a≤L、L≥0，有限可预测 multiplier≤L_*、L_*≥1、次数≤N，则 Γ_t≤Gbar=L_*^N exp(LT)。因此(A5)中的终端损失至多 Gbar(A_F P_μ(F)+E_μK)，running／boundary 项也分别由同一个 Gbar 乘实际期望积分／和上包。自然 jump 非 identity 或一般 z/jump 扩展不自动享有这一逐路径界。

一般扩展中，若 |b|≤K_z、|γ_r|≤K_r、λ_r≤lambdabar_r，且前述正性与真鞅条件成立，可用

E_μ Γ_t² ≤ C2(t)²
 = L_*^{2N} exp[(2L+K_z²+Σ_r lambdabar_r K_r²)t]。              (A6)

对固定时间由 Itô 的平方公式、正交／disjoint marks 和 Gronwall 得到；有界停止时刻用同一被停止的过程给相应 T 上界。预测边界的每次乘法贡献至多 L_*²；N 是该路径上所有这类应用的共同有限上界，不能漏掉被合同编码为这类有限边界的正时长 paid head 完成 aggregator；若它是自然跳通道，则已进入 transformed driver／γ，不重复计入边界 N。

于是
E_μ[Γ_T A_F 1_F] ≤ A_F C2(T) sqrt(P_μ(F))，
E_μ[Γ_T K] ≤ C2(T) sqrt(E_μK²)；
若 0≤K≤Kbar，后者≤C2(T) sqrt(Kbar E_μK)。
running 项可用
E_μ∫Γ_t k_t dt
 ≤ sqrt(∫ C2(t)²dt) sqrt(E_μ∫ k_t²dt)。                        (A7)

这些是 Cauchy–Schwarz 的直接结果。有限 boundary cost 同理在每个 bounded τ 用 C2(T)；可使用联合损失的 L² 界避免不必要拆分。它们是充分上界，通常不紧，且不能用一个未验证的终端 F64 ULP 估计来替代全域常数。只有原 λ、driver／J 导数、值盒、费用范围真实可界定时才可代入；否则该控制问题保留未闭项。

### 6.3 非平移 driver 的具体费用反例

用已有连续稿中的有界域 ODE profile：f(y)=clip(y,0,2)²/2，无噪声，段长 1/2，终端 v∈[0,1]。区间内解始终未触上 clip，真实 continuation 为 Φ(v)=v/(1-v/4)。

终端扣费 1/4 时，真实值 Φ(3/4)=12/13；不扣费值 Φ(1)=4/3。真实损失为 16/39，不是 1/4。错误的“先求值再减费用”给 4/3-1/4=13/12，比真实值高 25/156。该例的外部 cost 是明确的终端 utility 扣项；物理预算另记。它说明即使无随机性、所有范围有界，V-cost 也不代表一般递归接受接口。本节只复用已陈述的解析式，不新增执行。

## 7. 与当前实现交接的确定结论

1. 当前 baseline(4,8) 的原 native15 上限和冻结新头的十字段成功上限已逐源码定位。原 baseline 两头保留，加一个新左头的逻辑工作不能凭空消失。
2. 源码可立即执行的接线是“保留 baseline → 整次预留 → 一次原新头 → 完整 pair 选择 → 全账／返回尾核”。需要作者实现并测量的新增部分仅是这个明确接点、辅助账和真实返回域；无需再训练模型或重建另一套 Owner。
3. Root 已验证的同 μ 删除余量可作为明确经验 law 中的质量／可恢复失败接受门，不能当作现场故障、费用、总体泛化或一般递归 NDU 已通过。
4. A 与 B 的判定可分别落地。当前信息能排除“只核原 native15 就宣称全成本不增”的说法；它没有确定真实物理价格。B 的 selected-operation cap 可以精确定义，完整 task pass 仍要求原任务所需辅助／物理项目都被覆盖。
5. 对真正含费用的一般 NDU，(A4)–(A7)给出可实现的参数化损失计算。冻结外部效用、同一根 law、实际费用路径和正运输条件后，才可将已证明理想增益 g 与失败／费用总损失比较。没有这些前件时保留失败或未知，不能更换效用标尺让接口通过。

## 来源与证据范围

- 连续合同全文：e6d37b013e1ab35a06231101e5a2eb99ed0a485f，48979 B / SHA256 9a1acdbbacfb5fba5c38d1d2ae54743e7bce78dba7b20427b34f778c00af28b9；原论文／代码来源在已封 SOURCE_BINDINGS 8c9b51bd623eb26ff849ee6ddd132ade018befed，13119 B / b8a83532beb05ebd930f7cff31bb97fef106dabe818ccb524fe9fccd16d32567。
- 失败合同最小修订全文：26b7b63f6d41101dec097a17fcd0cc4145f8a7ae，16513 B / 6c5818d164a71fc0fc3fb255fd7c06d5b703418a265bf5212f9f79a68dd9d729；旧稿 20174690b6a0e8441a6d3f072b1977cdc50f3eda 保留。
- point／portfolio 的既有机制 actual：018d7da4bdcc4b325e676ea1e879537b76c50a59、b39bae672901ccbba7d6d90ac995ca77436e88e1；这些不能替代新 anchor 程序执行。
- 本文 §5 的 128 行数字来自 Root 已完整核算并在会话提供的固定诊断；本文未重新运行或新增正常分支原件，未把此处引述扩大为独立全文原始结果审阅。
