# 随机预付、公开中间观察与已承诺服务：有限递归接缝 V1

状态：SOURCE_ONLY。本文只给证明、手算和具体接口设计；没有调用参考入口、Rust、H、模型或真实服务，没有修改普通 Git ref。受控 capture 父件为 533bf8864837459def93190bee762d1a6d620169；生产读域固定为 8c17cfb0fec4a041628dd4915a8b94854d24f288。准确原件见 SOURCE_AUDIT.md / SOURCE_PINS.json。本文不放宽原 V1/Cohort 的来源合同。

## 1. 已有接缝与真正缺口

现有 capture 保存 request、prepay 开始/结束、post-payment service 开始/结束、实际支付及 ACK。prepare_post_payment_cohort 只把已经付费后的一个 committed service 变成同账户 Cohort；其 C0 已含实际预付，Done fee=0。这个结果不能直接称为共同决策时刻的 Stop/Refine 价值。

当前缺少的是：从共同决策前缀开始，保留随机预付时间、公开中间事件、分支费用和后续服务的同源条件化。blocking prepay/produce/acknowledge 端口没有可验证的中间公开事件接口。现有 Cohort 只支持 completion/survival 观察以及无新信息/无新费用的固定 post program。

数值层已有可复用能力：原 graph 允许 duration=0，要求 child index 前向；transport_counted_sums_v2 也允许 duration=0，返回向外均值包围，series_terms=0。限制是原 Cohort 完成记录的 duration>0 与观察 profile，不能把它错误归因于指数内核，也不能为适配旧接口补造一 tick。

## 2. 一个明确且有限的数学 profile

固定公开接口、时钟量子、费用单位、终端 assessor、held preference、合法动作目录和有限 horizon。数学状态写为

\[
z=(h,t,j,\mathrm{phase},C,\mathrm{pending},\mathrm{eligibility},P).
\tag{1}
\]

h 是完整公开历史，含已发布动作、mark、Done/StillPending、支付确认及实际公开 fee；t 为固定量子的 tick；j 为同 tick 内严格递增的事件序号。C 是已确定且已记入原 journal 的累计费用。pending/eligibility 与合法菜单由原 owner 状态决定。私有 sample/evidence/隐藏后继、原始 ns 审计及账户内部身份不自动成为 h。

原始 ns 只有在协议保证在线 agent 看不到它时才可仅作 audit。若 agent 能看见更细时间、进度回调、输出前缀或排队信号，必须放入公开历史；相同 tick/C 不足以合并。本文采用已声明的离散 tick 模型，不声称 floor-tick 近似等于连续物理时间效用。量子和 disclosure schedule 不能随候选动作事后重选。

事件图有限且无环。正时间边推进 t；零 tick 边推进 j；总事件数有界，禁止零时间循环。固定策略只能在真实公开 decision 节点选合法动作。服务未授权取消/切换时，pending 节点只有继续等待这一强制后继。可随机化的公共控制币须真实属于该决策协议，不能偷看私有行。

以下证明先针对固定、可实施策略。若每个完整公开状态有覆盖全部合法动作的真实条件核，且允许按这些节点拼接控制，再把固定策略的线性动作混合换成 max，得到该有限声明策略类内的 Bellman 最优值。它不自动等于共享参数 actor 的最优，也不从一次 capture 得到未执行动作的反事实 law。

## 3. 分阶段递归及证明

令 E>=1，m∈[-4,0]，定义

\[
\Phi_E(m)=\frac{4Em}{4+(1-E)m},\quad
\Phi_1(m)=m,\quad \Phi_A\!\circ\Phi_B=\Phi_{AB}.
\tag{2}
\]

分母为正；
\(\partial_m\Phi_E=16E/[4+(1-E)m]^2>0\)，
\(\partial_{mm}\Phi_E=32E(E-1)/[4+(1-E)m]^3\ge0\)。
E>1 时在该区间严格凸。它保持 [-4,0]。

**正时间等待节点。** 从 z 到下一次实际公开边界经历已知 Δ tick，其间无额外公开信息或可选动作，P 持有不变。下一公开观测 o 的条件核是 K_z(o)，子值包含该观测之后所有服务与费用。则

\[
V(z)=\Phi_{E(z,\Delta)}
       \left(\sum_o K_z(o)V(z_o)\right).
\tag{3}
\]

先按真实完整公共 key 分组求 continuation 均值，再对该等待段做一次 flow。不能先对私有原子各 flow 再平均。

**零 tick 公开边界。** 同 tick 的公开 mark、已确认支付、控制承诺或 ACK 按实际先后建节点：

\[
V(z)=\sum_o K_z(o)V(z_o).
\tag{4}
\]

这是 Δ=0/E=1 的规则，事件本身不能删除；其信息可改变随后条件核或合法动作。零 tick 不等于没有实际 ns、结构工作、费用或副作用。若费用确认和发布是一个原子操作，可用相邻零 tick 内部节点表达，但其中不得插入协议未允许的动作。

**终端。** 对每条完整原始 trace，用原 terminal assessment 形成

\[
Y_i=G_i-C_i^{\mathrm{final}}\in[-4,0].
\tag{5}
\]

同一 terminal 公开叶若还含未披露的 assessment 原子，其值是该叶的条件均值。没有叶后 flow/动作时可用质量和净值和表示；隐藏行不能各自选择动作。

按拓扑反序：叶满足(5)；假定子值正确，下一公开边界的条件期望和无新增信息等待的 Riccati flow 给出(3)，即时披露给出(4)。固定策略混合在真实决策时点做；有限归纳得到根值。只在核、费用、clock、菜单与完整信息结构均相同且可拼接时允许 DAG 共用后继；初版直接用公共前缀树即可，不先假定 age/state_id 已充分。

现有 canonical 数值 profile 的指数为
\[
E(z,\Delta)=\exp\{(4-P_L-P_R)\Delta/64\}.
\tag{6}
\]
这是由原 Q32/Q48/Q38 实现读取出的尺度；本文手算 E=2 是另行明确的数学例，不冒称 P=(0,0) 的一 tick。

## 4. 费用只计一次，不能把未知变成零

C0 是共同起点之前原 journal 已确认的总费用。其后每次唯一支付 receipt 只使 C 增加一次实际 paid_fee。prepay 完成后，post-payment service 的 Done fee=0；若 ACK 阶段另有真实费用，则这是另一个明示费用事件，不能仍套用该零费后缀。

本 profile 的效用合同把这些累计费用在(5)扣一次。因此 waiting/settlement 边不再加 \(-c+V\)，固定 post flow 内也不能再次减 prepaid fee。这里没有把任意 running-utility 流重新搬到终端；若原合同有即时 utility 扣款，需另给对应递归 profile。

为使 C 是公开状态，最小版本只接纳结算时即公开确认实际金额的费用事件。若某支付金额仍隐藏，它不能提前写入公共 C；应扩大隐藏状态/观察模型，或拒绝本 profile。原始 amount/receipt 真实性仍属原授权 payment provider/journal 的合同，hash 不证明物理收费。

prepay Failed/Unknown、输出或 ACK Unknown、缺失完整后缀、right-censor 都不是成功的零费用/零效用样本。初版完整估值拒绝这些来源，但保留已发生费用、时钟、输出前缀、首错和未知效果。只有另行声明且完整计入原费用责任的终止分支，才可作为合法 terminal outcome；不能删除失败样本后称原 law 不变。

## 5. 一份完整 joint trace 的多次条件化

最小 committed/fixed-policy 来源是一份不可变完整 trace bank。每条 trace 在原 bank 中只有一个 sample_id/evidence，包含共同起点、按公开顺序的事件、duration/fee/mark、私有 assessor join 与终端 gross。source ID 不作为在线决策可见的隐含标签。

令 I_h 为与同一完整公开前缀 h 相容的原始行，M_h=|I_h|。下一观测子组构成不交且完备分割：

\[
I_h=\dot\bigcup_o I_{h,o},\qquad
K_h(o)=|I_{h,o}|/M_h,\quad M_h>0.
\tag{7}
\]

每层只引用这些原始行，不能给跨 age 复用的行增发新 sample/evidence，不能以 suffix ID 绕过旧 Joint 全局唯一性规则。合并同公开 mark 的隐藏行时，若这些行对相同已公开动作的未来分布不同，正确操作仍是条件混合；不是私下多造 decision 节点。

零质量组不建可条件化节点，也不除零；未发生后缀不可作为无质量成功结果。若数值代码需要内部 unnormalized 贡献，可以把零质量贡献置0，但没有对应条件值/策略。

(7) 给的是所声明经验联合律的精确条件化。它不证明样本 iid、physical law、跨实验可交换性，或 counterfactual。若动作是行为策略采样的，不能未经原实验设计/识别条件就把按 action 筛出的记录当干预核。共同起点两个 action 的真实比较，需要各自合法采集或已经识别的受控核；一次已选 action 的完整 trace 只给该 committed 路径的证据。更一般树的每个决策核也必须有共同公开条件和完整目录来源。

## 6. 随机 duration 何时能压缩

### 6.1 开始时已实际公开的分支

若在起点通过一个合法零 tick 事件公开标签 L，L 确定该分支等待 duration D，等待中没有新增披露/动作，令 \(m_L=\mathbb E[Y\mid L]\)，那么披露前值为
\[
\mathbb E[\Phi_{E(D)}(m_L)].
\tag{8}
\]
只有标签还确定 Y（或相应 conditional mean），才可直接写为 \(\mathbb E[\Phi_{E(D)}(Y)]\)。即使已知 D，仍隐藏的终端原子必须先在同 D/同完整公开 key 内求均值。

### 6.2 完成时才知道 D

若在等待中只知道 Done/StillPending，年龄会更新条件分布。必须在真实观察格上逐层使用(3)，不能一般使用(8)；(8)通常把未来 duration/outcome 提前揭示了。若物理完成在隐藏时刻发生，但协议到固定 T 才发布且期间无其它观察，公开递归段以 T 为边界；不能用 agent 不知道的随机 D 擅自改变其信息 filtration。

### 6.3 平均时间

\(\Phi_{E(\mathbb ED)}(\mathbb EY)\) 一般是另一个模型；随机 D 与 Y/fee 的联合关系及其披露时点均被丢掉。半群式只合并同一已知、无新增披露/动作的连续等待段，不能越过条件期望。

例外应逐项证明：D 确定且无中间披露时为 \(\Phi_{E(D)}(\mathbb EY)\)；所有 flow 都为 E=1 且策略固定时，tower 可还原终端期望；恒定终端0或恒定-4也不受 flow 影响。E=1 并不消除信息对可选策略的影响。这里没有“用平均 duration 总是有效”的普遍例外。

## 7. 可独立手算的 prepay + service 对照

两个等质量世界，共同起点 C0=0；数学 profile 每 tick E=2，所有动作已承诺。prepay 后还有确定一 tick service，无新披露、无额外费用，随后终止。

| 世界 | prepay duration | Done 时实际公开 fee | 终端 gross | 完整净值 |
|---|---:|---:|---:|---:|
| A | 1 | 0 | -1 | -1 |
| B | 3 | 1 | -2 | -3 |

post-payment continuation 为
\[
W_A=\Phi_2(-1)=-8/5,\qquad W_B=\Phi_2(-3)=-24/7.
\tag{9}
\]

**Late。** 起点不知道世界；tick1 只有 Done 或 StillPending。Done 确定 A；StillPending 在这两个世界中确定 B，随后再等两 tick prepay 再接一 tick service。故
\[
V_{\rm late}
=\Phi_2\!\left(\frac{W_A+\Phi_4(W_B)}2\right)
=\Phi_2(-68/25)=-68/21.
\tag{10}
\]

**Early。** 唯一改变是起点有真实、合法的零 tick 公开标签。它不改物理 duration/fee/gross，也没有删除任何样本。则
\[
V_{\rm early}
=\frac{\Phi_4(-1)+\Phi_{16}(-3)}2
=\frac{-16/7-192/49}{2}
=-152/49,\qquad
V_{\rm early}-V_{\rm late}=20/147>0.
\tag{11}
\]

两模型的完整(duration,fee,gross)联合分布相同；值不同仅因真实披露时序。Early 的信息有实际来源前件，不能让控制器免费选择“提前知道”。本例也不主张在两种不同信息系统间获得了同一系统的可实施控制收益。

错误的平均 prepay duration 为2，连同后续 service 合并成3 tick，平均净值为-2，得到
\[
\Phi_8(-2)=-32/9,
\tag{12}
\]
既非 Late，也非 Early。错误的逐世界 flow 后平均给(11)，即把 Late 变成了 Early。先分别拟合 fee/result 或 duration/result 的边际也不保持这份 joint law。

更一般地，将每 tick2换成 r>1：
Late=\(\Phi_r((\Phi_r(-1)+\Phi_{r^3}(-3))/2)\)；
Early=\((\Phi_{r^2}(-1)+\Phi_{r^4}(-3))/2\)。
两内点不等，严格凸性给 Early>Late。故结构性反例不依赖把2误作 canonical 一 tick。

## 8. 与原 graph / Joint / Cohort 的实际接线

现有 Cohort V2 的等待递推已经正确地把 StillPending 后继和各 public Done group 的值加权后再做一 tick flow，且 Done 的完整 C 先进入 terminal assessment。应保留这条数值/费用顺序，不把每个 Done 再额外 flow 一次。

新增公共前缀层可复用以下原能力，原件和函数见 SOURCE_AUDIT.md：

1. 每一 positive-tick 或 zero-tick 边，在同 episode meter 成功预收 COHORT_NUMERIC_WORK_V2=8192 后调用 transport_counted_sums_v2；保留其 outward mean、指数界、最终端点与失败前缀。不能把其纯数值返回伪装成 physical observation receipt。
2. 原 terminal_assessment(gross,C) 是一次扣费边界；为私有原始行预先形成合法 net，然后在完整公共叶内按质量聚合。
3. 满足原 CompletionOrSurvivalOnly、duration>0、相同起始 C/P、固定 post program 的后缀，可在新 owner 内创建/保存同账户 EpisodeCohortV2，再依原 prepare→next_partition→prepare_fixed_policy_valuation→evaluate_fixed_policy_valuation 消费。拼接用 private source membership 与真实完成对象，不接受外部数值或重写报告。
4. 原 graph 数值拓扑能够表达零 tick，但每一 action 行要求所有 child 共享父 C+该行 fee。若一等待边揭示不同 fee，可先以共同旧 C 到达不同“已观察、待原子 settlement”内部节点，再各用 duration0/单一强制 action 加本分支 fee。该分解不在观察与结算之间增加可选控制，状态 ID 必须绑定完整公开前缀，不能用同 t/C 私下折叠。这个中间点只是私有数值规范形，不出具实际公开观察或 ledger receipt；真实原子结算仍只发布一次，也不能据此把实际 journal 的 C 回退。
5. 第4项只是 graph 的数值表示能力，尚未解决其来源接线。现有 JointWorldModelV1::predict_joint_counted 绑定不可变 fitted law；同一 trace 跨阶段的引用不能当成独立训练样本重新 fit。最小新接口是 owner 持有的 trace-conditioned law view，或先在专用 public-trace evaluator 内用第1项运输。不能以非零 digest、复制 sample_id 或增加 suffix ID 绕过原来源/唯一性检查。

## 9. 原 owner / account 的保留与新增边界

**工作账户。** 沿用原 EpisodeWorkAccountV1 / private non-Clone EpisodeCounter。新 capture、trace freeze、condition、数值、Cohort suffix 和后续 ledger 必须同一 Arc；新 private scope 只增加原 setup/累计，不重置全局 spent。报告、digest、detached receipt 都不能导入费用或替换账户。每次成功 charge 后立即保留镜像；原首错和取消/deadline 吸收，caught unwind 保留已发生的 receipt/output/费用与 Unknown。structural units 不是实际货币/时间，也不能价格覆盖任意模型推理。

**实际副作用。** 原支付/授权/provider/ACK合同不另造。若已有 ledger pending Execute reservation，应在原 pending owner 内扩版本化 staged completion 状态；不要同时让独立 capture 再 reserve Execute 或再次收同一支付。新服务进行中，禁止 raw setter 修改 source/clock/P、以 foreign source receipt 完成原 pending，或以完成后的孤立 hash 创建新 admission。

**共同决策起点。** 最小 committed API 从已经真实选定动作的请求开始，只估值这一条件服务。若要称共同决策→prepay→service 的完整动作价值，必须额外接入原 reserve_evaluation、record_evaluation_payment、evaluate、confirm_evaluation 之前/之后的真实 Plan clock、费用和公开状态；不能把执行优化器、等待支付和发布动作的时间永远留在根外。已完成 capture 的 request/prepay ticks只能证明其实际前缀，不能回填一个从未观测的更早共同决策起点。

原 EpisodePortfolioLedgerV1 对 current point-clock completion 有精确 binding；随机 staged 路径不满足它时应拒绝旧接口，不能宽放比较或偷偷改 projected_clock。下一版本在同 owner 内增加明确 PointV1/StagedV1 变体，PointV1 行为原样；staged 需要完整 private progress 与真实 final completion/ACK。INTERFACE_DESIGN.md 列出最小新增类型与调用位置，不把它们冒称已实现的 API。

## 10. 本次完成及未完成范围

本证明给出了有限公开事件树的正确递归、费用一次语义、同源条件化、随机 duration 两类错误压缩的反例、零 tick 表示以及具体 source 接缝。它不扩展到一般连续 survival filtration，不新增生产 K 效用，不证明自然图像/四模态 law、不校准物理 clock、不实现新优化器。

当前仅 Stop/Refine 图像接缝，不能称 MP1 四模态完成。没有执行本例或新 source gate。拟定实现必须先冻结 bounded I/O/工作量明细、来源与 host 公共 delivery 前件，再做独立源码和正常门；缺 clock、pending owner、完整公开观察或同账户能力时明确不可 admit。未完成/Unknown 的原始证据应可检查，但不生成成功 valuation/adoption receipt。
