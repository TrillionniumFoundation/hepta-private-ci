# 固定 joint 保存图上的最优上界、固定 μ 归因与策略判断 V2

状态：独立 V2 理论与有界源码草案，未执行。第1—8节保留 V1 的数值和信息论范围；第9—13节是本版新增内容。本文不修改 f4cb89 的生成、梯度、J/U 接受门、最终 owner 或既有任何结果。

## 1. 精确对象与目前尚未闭合的接口

对象仅是 `ndu.encoder-shared-W.joint-TA.initial-Gplus.max2.v1` 已完整生成并保全的有限图：每个实际完成的 endpoint 固定自己的 W，固定共同份额 a=1/2、相关参数 κ=−1/2，两个实际 reference input、最多两次 Flow、一次 Reset。每个合法 Flow 的四个共同事件子节点全部进入图；Stop 在每个节点存在，终点禁止 Flow/Reset。并未优化连续份额、W、原 ordinary paid J、一般输出分布或总体人群目标。

CP31 原件为 `provenance/cp31/THEORY_ZH.md`，SHA256 `2c273b4289b8dbfd1c2d993ff5126e9f02b7b51c2bd932ad526fd036f4bb50de`。f4cb89 的完整 source manifest 为 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca`；源定位与逐文件原件 pin 在 `metadata/READ_SOURCE_PINS.json`。

真实入口上的阻塞是：原 joint reader 证明的是 **原保存 own-policy 的 U 区间**。它逐节点验证 max-lower 选择和该 policy 的子值，但没有把每个合法动作接到其最优 continuation 的上界。因此其 selected-own-policy upper 不能作为 optimal upper，用它计算不可避免 regret 会产生无效的正下界。

本草案填补这个有限图缺口：从完整保存图重新作有限区间归纳，得到所有合法动作的最优上界，以及一份明确完整 history policy 的下界。它不重新运行 encoder、生成转移、native、codec、hard-quality、target loader 或梯度。未来执行会进行新的有限有理算术和平方根包围，必须如实计数；不能把它们写成“零新增数值运算”。

joint actual 的路径、whole ZIP/normal pins、root review，以及未来 predictor 输入均保持 null。没有 actual 可以仅靠源码审阅变为 PASS。

## 2. 完整状态、合法动作和实际信息范围

数学状态包括固定 input 身份与 embedding、当前 physical 四数组、当前 cache features、四组 persistent raw/output、当前 path history、remaining flows t、remaining resets k、cash b、entry-paid 位、physical ticks 与原 owner/source 身份。实际节点身份与所有子节点由 `jw.current_node`、`jw.complete_node_children`、`jw.complete_generation_row_index` 及原 ACK 连接。

归纳 rank 取 r=2t+k。Flow 使 t 减一而 k 不变，Reset 使 k 减一而 t 不变，所以每条边严格减 rank。不能把 Reset 叫作新的 root，也不能删掉 carried raw/output；真正 Reset 是同 W 原 physical origin 与当前 persistent outputs 的组合。

数学上的完整 history policy 以实际输入身份和已经发生的动作/事件 history 选择合法动作，不需在部署时查询新的 target。本文的下界 witness 由离线 hard 表计算，因此是这个有限 reference 实例上的可行策略见证，**不是已经训练或部署的 target-free actor**，也不证明泛化。若实际部署接口不提供该 history 或输入标识，它属于更受限的信息类，不能把这份 witness 宣称为该类的可部署策略。所有 alias 结论都相对于单独声明的受限类。

源码预注册三种信息类，比较只在同 endpoint、同 input row、同 W 内进行：

| 信息类 | 真正纳入的变量 | 明确没有纳入的变量 |
|---|---|---|
| `feature15_mask` | 实际保留的 actor[0] 全 15 个 F64 字、当前合法动作 mask | 实际 cash、reset 余额、entry 位、history、persistent raw/output、target/hard/value |
| `feature15_accounts_mask` | 上项，加 cash、t、k、entry-paid、physical ticks | persistent raw/output、history、target/hard/value |
| `current_state_accounts_history_mask` | 四 observed input 原字与 input-only missing positions、origin encoded、当前 physical 四数组、cache features、完整四 raw/output、accounts、history、mask | target、hard return、未来 children、Q/V/argmax；opaque node identity 不作为 feature |

feature15 的最后两个字来自原 reference `depth/2` 和 `(52−7−18 depth)/52`，不是实际现金。在 f4cb89 中只有合法 Flow 节点调用 `jw.complete_current_signals` 并保存 feature15。没有信号记录的节点，本草案不重新计算、不填零、不用事后值代替特征，而是报告 `missing_actual_feature_nodes`。

第三类是明确提出的更丰富输入接口，非已有训练模型。四 observed payload 和 mask 从原 `modal.missing:request` 取全字并独立重核原 packet seal，先于 root/graph index；不从 hard reward 请求取输入。row/endpoint/W 只作为 alias 比较域分栏，不是额外喂给 actor 的 synthetic 特征。optional predictor 对同 endpoint 两 row 的完整相同 observation 还必须给出相同 Q 字。原物理信号 actor 也不自动等于新的 Stop/Flow/Reset 选择器。

每份 observation 保存完整 canonical typed bytes。SHA 仅作索引；同组入桶时仍比较完整 bytes。与 target/hard 表的连接留在离线 evaluator，observation 的显式白名单不接受这些对象。

## 3. 原费用和 G+ 的共同值域

记 P=1/2000、总现金 B=1/16、α=5/4。原 frozen fee 表给出 emit>0、refine>0、flow=refine+2P、entry=reset=decision=P。root common prefix fee 在 row 聚合时只减一次。

节点 decision charge d=P（t>0）或 0（t=0）。entry charge e=0（已付）或 P。本文的 Q 已经包含 d；原保存 Q 在减 d 之前，二者不可混同。

\[
T_{n,S}=H_n-f_{emit}-d,\qquad
T_{n,F}(x)=\frac{G^+_{p_n}(x_1,\ldots,x_4)-f_{flow}}{\alpha}-e-d,
\]
\[
T_{n,R}(x)=x-P-d.
\]

cash 后继分别是 b_F=b−d−f_flow−e 和 b_R=b−d−P。完整合法性规则与原 `jw_budget.legal` 逐项对齐，包括为下个 decision 和 emit 保留现金；不能删 Stop 来迫使 continuation。

在固定 K=[−1/16,1] 上，跨度 M=17/16。对本 profile 的正归一化 p，
\[
G_0(p,x)=\mu+h\beta(1-\sqrt{1+\mathrm{Var}_p(x)/h}),\qquad \mu=p\cdot x.
\]
其子值偏导为
\[
q_i=p_i\left(1-\frac{\beta(x_i-\mu)}{\sqrt{1+\mathrm{Var}_p(x)/h}}\right).
\]
flow 的 (h,β)=(1/4,1/2)，initial 的 (1/2,1/4)。因 βM≤17/32<1，所有 q_i>0，且 Σq_i=1。因此在完整 K 盒内，原非负概率约束 G+ 等于 G0，单调、平移等变、sup 范数 1-Lipschitz，并有 min x≤G+(p,x)≤max x。该论证不要求将预测值偷偷裁入盒；出盒预测在当前 G0 实现入口直接拒绝。

所有可行 history policy 的节点值都在 [−b_n,1] 内。证明按 rank：Stop 下界由 b−d≥emit 及 H≥0；Reset 用 x≥−b_R 得 T_R≥−b；Flow 用 x_i≥−b_F、G 单调得
\[
T_F\ge\frac{-b_F-f_{flow}}{\alpha}-e-d
=-\frac b\alpha-(d+e)(1-1/\alpha)\ge-b,
\]
最后一步由 b≥d+e。上界 1 由 G≤max child≤1、α>1 和非负费用。root fee 再减一次后仍≥−B。因此完整 Bellman 归纳中使用共同 K，不只依赖某一条已选 policy 的区间。源码的范围交集是这条独立证明的使用，不是对实际输出值的截断。

## 4. 真正 optimal upper 与可行 lower 的构造

令 Π_rect 为此有限完整 history 树上的合法策略类；固定 W、固定原子 law、固定 hard 表和所有原费用。该类可以逐历史拼接策略。V* 是它的最优节点值。对任何更受限的共享参数/受限信息 actor，其最优值不超过 V*。本文不把这个矩形松弛最优宣称为共享 actor 可实现值。

在每个节点维护 L_n、U_n。每个合法动作 a，用所有真实后继区间 [L_c,U_c] 构造
\[
\ell_{n,a}\le T_{n,a}(V_c^{\pi_c}),\qquad
u_{n,a}\ge T_{n,a}(V_c^*).
\]
下端用已构造的各 child witness；上端用各 child optimal upper。单调性保证后者是 conditional-first-action 的真正上界。再令
\[
L_n=\max_{a\ legal}\ell_{n,a},\quad
U_n=\max_{a\ legal}u_{n,a},\quad
\pi^{witness}(n)=\operatorname{firstargmax}_{S,F,R}\ell_{n,a}.
\]
由有限归纳，L_n 是同一完整 history policy 的可行下界，U_n≥V*_n。为使这条可行性不只停留在证明文字，另一个 fixed-policy pass 用完整 witness policy 的**自己孩子**计算上下区间，并核其下端与 L 完全相等。原保存 own policy 也单独 fixed-policy 求包围，从不把这两种 fixed-policy upper 移作 U_n。

两 row 减原 common prefix fee 后，以同 endpoint 的实际 ν 和 initial G+ 聚合。单调性给
\[
U_{witness}^{lo}\le U_{rect}^*\le U_{all-options}^{hi}.
\]
报告 `new_witness_optimality_gap_upper=U_all-options^hi−U_witness^lo`；原 own policy 的 gap 用其重新核验的 own lower，而不是将 own upper冒认为最优上界。若实际部署限制 history 或输入可见性，这个 witness 的可行类限制必须保留。

current/trial0/trial1 的 W、ν、完整图不同；每个 endpoint 独立计算，且全部已完成 endpoint 保留。此分析不重新挑选候选或更改原两个接受门。

## 5. 向外包围与独立保存关系检查

只读 exact saved hard Fraction 和由实际 F64 law 字构成的有理 p。新计算使用 Q96 外向网格。对于有理 x≥1，令
\[
r=\left\lfloor\sqrt{\left\lfloor 2^{192}x\right\rfloor}\right\rfloor.
\]
lower=r/2^96；若 r²=x·2^192 则 upper=lower，否则 upper=(r+1)/2^96。保存全部 p、child values、mean、variance、sqrt operand、上下根和 G 上下界。

独立 `td_verify.py` 不调用 isqrt，不导入 bounds/alias/residual constructor，不求策略固定点。它采用 centered variance（constructor 用二阶矩差），验证 lower²≤x≤upper²、网格步长、精确端点、G 外向舍入、每个 action 的完整递推、所有 max、每份 witness 自己的 child 和 initial ν。每条 risk point 必须恰好作为一个用途的 witness 被消费，没有不明额外返回。

检查器还从已 fsync 的文件重新读取完整 observation，核固定字段白名单、合法 mask、实际 endpoint/row 路径及跨 row 同摘要的完整字节相等。原图提取器、typed canonicalization 和 rational parser 属于共享的受审接口；本稿没有把它们宣称为两套独立实现，也不声称第二个外部 reader actual 已经执行。独立性具体是平方不等式、方差表达式及 Bellman/alias/residual 递推的不同实现。

对原 own-policy 的 Q72 保存区间，只要求与新 Q96 严格有效包围相交。没有重新标记旧数值、没有假称两个精度的区间端点应逐字相等。

这是有限已保存实例的实数算术诊断，不是原 IEEE 程序的导数证明，不是 hard codec 可微性，也不是新生成质量测量。

## 6. alias 的严格局部不可避免 regret 下界

令 S 为同一个已声明可见信息类下**完整字节相等且合法 mask 相同**的一组节点。对确定性、memoryless、固定 tie 的 actor，它在这一组选择同一个 a。

使用第4节的所有动作表，定义
\[
D_{n,a}=\max\{0,\max_b\ell_{n,b}-u_{n,a}\},\qquad
D_S=\min_{a\ legal}\max_{n\in S}D_{n,a}.
\]
任意采用 a 的可行 continuation policy 的值≤Q*_{n,a}≤u_{n,a}，而最优值≥max_b ℓ_{n,b}，所以其在某个 n∈S 的 regret 至少 D_S。这里的 u_{n,a} 是完整 conditional optimal upper；若错用 selected continuation upper，结论不成立。

D_S>0 才是严格局部障碍，D_S=0 或没有组不证明表示充分。该结论不自动成为 root expected regret：仍需指定 reachability/概率/初始 law 和 regret 聚合。随机 actor、额外 memory、未声明现金输入或跨调用状态不在该确定性类里。草案不把缺失 feature15 节点硬塞进一个“零特征”组。

## 7. Bellman residual 合同与部署误差

残差需要另一份独立冻结 predictor 的保存输出，包括每个节点的所有合法 Qhat 字、完整 observation descriptor、model/source/provenance。没有这个输入，结果必须为 `NOT_EVALUATED_NO_COMPLETE_PREDICTOR_INPUT`。原 hard 表、原 own Q、离线最优表都不能充当 actor 预测。

当前 optional ABI 仅接受全覆盖的 `current_state_accounts_history_mask`。feature15 终点/无 Flow 节点没有原 signal，尚不满足完整残差输入合同。不得通过重算 feature 或复制别节点预测弥补。

令 Vhat_n=max_a Qhat_n,a，πhat 为固定 Stop/Flow/Reset 顺序的首 argmax。要求每个 Vhat∈K；G0 限定实现对出盒预测拒绝。保存真实 T_a(Vhat_children) 的上下包围 [l,u]，取
\[
\epsilon_{n,a}=\max(|\widehat Q_{n,a}-l|,|\widehat Q_{n,a}-u|),\quad
E_n=\max_a\{\epsilon_{n,a}+\gamma_a\max_c E_c\},
\]
其中 γ_S=0、γ_F=4/5、γ_R=1。Reset 非收缩不妨碍有限 rank 归纳。对完整目标，|V*−Vhat|≤E 且 |V^πhat−Vhat|≤E，因此 regret≤2E。固定 same ν 的 initial G+ 给 initial regret≤2 max_row E_root。common prefix fee 两侧相同，只减一次。

若所有局部 ε≤εbar，max2/reset1 的 E≤(86/25)εbar、regret≤(172/25)εbar。源码实际计算逐节点 E，常数仅是统一上界，不用它掩盖某个缺失动作。

新的 residual pass **不**把 T_a(Vhat) 与 [−cash,1] 交集；预测 child 只被要求在 K，未被证明是可行 policy 值，故较窄 cash 下界不能套用。这与第4节 feasible/optimal pass 的合法范围交集是不同前提。

另用同一 πhat 的自己子节点做完整 fixed-policy value 包围，得到 `optimal upper−actor feasible lower`。它与 2E 均有效时才可取 min。没有预测器的 target-free 因果原件，仅看一张数表无法证明未偷看 target；本合同把这项作为独立 root review 条件，不谎称字节一致性已经证明信息隔离。

本版不估计新的转移 law，不实现 CP31 的 model-law-TV 扩展；p、ν 均取当前完整实际保存图。因此不存在未资格化 law 误差被暗中设为零的问题：评价对象本来就是这一固定 law。将来用 learned law 的部署误差须另交合格 η 与相应 source。

## 8. 完整原件、预算和未执行范围

`td_run.py` 先以完整 f4cb source/normal/whole archive、所有 typed/CAS/ACK、双 seal、原 target-release 等谓词调用**原冻结 inert consumer**，无科学 producer 导入。它不根据 public RESULT 或 source-only peer 跳过这一阶段。随后在同一个只读 archive 上提取所需完整记录，附每个 node/children/signal/hard/value 的真实 sequence。

由于 `jw.endpoint_value` 将两 row 的 value 放入 endpoint-wide phase，extractor 按完整 node identity 连接；不把这些 value 误当 row-generation phase 内记录。该 ABI 已逐字定位，不等待实际后猜测。

上限为三 endpoint×两 row×62 nodes=372 nodes，每 row 最多14 Flow，因此最多84个 Flow 节点。四个 value pass（all-options、witness、original own、optional actor）各 Flow 两 point，共≤672；optional residual 每 Flow 两 point≤168；四种 initial 聚合每 endpoint 两 point≤24；V1 部分总≤864；V2 新增上限见第13节，仍以1024作拒绝帽。没有 predictor 时更少，但不据此填 actual 次数。计数器覆盖新 enclosure 加减乘除/sqrt；解析、独立 checker 的 Fraction 比较及原 frozen saved-reader 的全部保存关系算术不包含在这个数字中，分别受固定输入规模、整数位数与共同绝对期限约束。

所有有理整数限16384bit、单份 observation≤4MiB、全部 observation≤1GiB。whole saved admission 继承35GiB archive/600256 member/128MiB member、6GiB AS、3GiB完整输出及7GiB free disk。work14400+close1800、normal16500，单CPU/nice15。这个帽不是成功时间或内存充分性定理；触帽 FAIL，不删动作/子节点/区间/失败原件。

工作超时先装 hard closing handler，再抛异常；关闭按绝对 deadline `min(task_start+16200, close_start+1800)`，到期 os._exit(124)。已完成新数值原件和失败 prefix 尝试完整保全；硬截止只能保证此前已耐久前缀，不能承诺失败时仍产出全部最终档。所有输出 create-only，逐文件 fsync、父目录屏障、全字读回，完整 own ZIP 再核 CRC/SHA/EOF。

本次交付仅源码/理论/AST/元数据；未调用项目函数、reader、isqrt 值计算、模型/native/codec/target、H 或 Git refs。future normal 的实际 input pin/root flags 为空，尚不可派发。


## 9. 固定外部 μ 的同图初始值

对已完成 endpoint e、原输入 row i∈{0,1}，记减去一次原 common fee 后的行策略值为 vᵉ,πᵢ。所有下游 node law、物理转移、hard 表、费用及策略均固定在 e，只有本节的初始 law 改为预注册 μ=(1/2,1/2)：

\[
U^\mu_e(\pi)=G^+_{\mu,h_I,\beta_I}(v^{e,\pi}_0,v^{e,\pi}_1),
\qquad (h_I,\beta_I)=(1/2,1/4).
\]

原 νᵉ 的 U 分栏完整保留。μ 是对同两个实际 reference row 的外部比较约定，不是新的总体抽样 law，也不是一次 frozen-μ 训练。

**命题 1。** 若每行的完整区间为 [lᵢ,uᵢ]，则以它们的全 lower 和全 upper 端点各作一次有向平方根包围即可包住 U^μ。因 μ 正归一、值域仍是 K，§3 的严格单调性对 μ 成立。没有重新生成任何行，也没有新下游 G 调用。

将每行 optimal upper 组合给全 history-policy 最优值的上界；将每行完整 witness 自己的值组合给同一拼接可行策略的下界。其可行策略类仍是 §4 的完整输入/history 类，不自动缩成已部署共享 actor。由同一 μ 单调性，减法 `optimal_upper−own_lower` 和 `optimal_upper−actor_lower`（若合法 predictor 存在）也是有效的 regret 上界。**own-policy upper 不在这些比较中代替 optimal upper。**

每个 endpoint 分别计算 optimal、witness、own，以及有完整已准入 predictor 时的 actor；缺 actor 时该栏为 null。每栏只消费两个新的初始 risk point。μ 下 trial−current 区间包含本次 W 改变造成的下游 law、生成、hard 表、费用后行值和策略选择全部变化；不把它命名为纯生成质量。

## 10. 使用同一个 B 的归因恒等式

对一个已完成 trial t，c 表示 current。取原 own policies，并明确只读其实际行值：

\[
A=G^+_{\nu_c}(v^{c,own}),\qquad
B=G^+_{\nu_c}(v^{t,own}),\qquad
C=G^+_{\nu_t}(v^{t,own}).
\]

这里 B 没有使用或构造“current 状态配 trial 参数”的模型端点。它只是在两个真实 trial 行值上作一个明确的事后标量聚合。A/C 复用 V1 已保存并独立核验的 Q96 own initial 包围，同时保留原 producer Q72 U 与来源连接；不要求不同精度端点逐字相同，也不再为 A/C 增加 risk point。

**命题 2。** 精确实数恒等式为

\[
C-A=(B-A)+(C-B).
\]

B−A 是固定 current 初始 law 的下游行值变化；C−B 是固定 trial 行值的初始 law 重权变化。因为 G 包含方差风险项，不能再把这两项称为单纯 mean 贡献或线性权重贡献，更不能单凭其符号识别训练路径的因果效应。

如果 A∈[aₗ,aᵤ]、B∈[bₗ,bᵤ]、C∈[cₗ,cᵤ]，保存三个直接区间

\[
B-A\in[b_\ell-a_u,b_u-a_\ell],\quad
C-B\in[c_\ell-b_u,c_u-b_\ell],\quad
C-A\in[c_\ell-a_u,c_u-a_\ell].
\]

把前两项区间相加会额外引入 ±(bᵤ−bₗ)，因此其和通常严格宽于第三项。源码记录同一个 B 的来源及所有区间，并另外保存这个区间和；不错误要求端点相等，也不将两个 B 当作独立样本。仅 lo>0 或 hi<0 才分别标严格正或负；其余保留 UNRESOLVED，lo=hi=0 单列 EXACT_ZERO。

同一归因要求同 archive/binding/source、同两个 row 的 observed packet、固定费用/合法历史/预算拓扑。允许并保留不同 endpoint 的 W、physical/raw/output、实际四原子 p、hard 值和 own action；将这些差异强行相等会拒绝本来有效的新 W，而不是保护来源。完整 frozen reader 的 target/cohort/owner 门仍先行通过，不由本扩展的摘要代替。

## 11. 从原表证明所选策略为有限 Bellman 最优策略的充分条件

令 π 为 own 或新完整 witness，v⁽π⁾ₙ 为它在节点 n 的真实 fixed-policy 值，l⁽π⁾ₙ 为已核有效 lower。令 u⁎ₙ,ₐ 为 §4 完整 all-options 表中条件于首动作 a 的 optimal upper。本文比较的所有量已包含本节点 decision charge，均尚未减 row common prefix；后者对所有策略是同一常数，最后只减一次。

按 rank 从小到大，定义证明状态 Pₙ。只剩合法 Stop 时，Pₙ=true（trivial），没有数值 margin，字段为 null。否则 π 在 n 选择 aₙ，定义

\[
m_n=\min_{a\ne a_n,\,a\ legal}\bigl(l^{(\pi)}_n-u^*_{n,a}\bigr).
\]

仅在所选 aₙ 的**全部实际孩子**均已证明各自 π 最优、且 mₙ≥0 时置 Pₙ=true。mₙ>0 再标当前动作严格唯一。Flow 的四个实际正概率原子都必须进入孩子集合；Reset 的真实 carried-output 后继是唯一孩子；Stop 无孩子。非所选子树虽不要求 π 最优，但其对应 u⁎ 必须来自原全合法动作 Bellman 上界，不能来自它的 own continuation。

**命题 3。** Pₙ=true 蕴含 π 在 n 的真实有限图值等于 V⁎ₙ。若有其他合法动作且所需孩子全闭合、mₙ>0，则 aₙ 是该节点唯一最优动作。证明如下。

- 仅 Stop 的情况直接成立。
- 归纳假设使选中动作的每个真实孩子满足 v⁽π⁾=V⁎。因此按同一个固定单调节点算子、费用与 law，选中动作的 v⁽π⁾ₙ 正好等于其 optimal-continuation Q⁎ₙ,ₐₙ，而非仅一个 proxy。
- 对任一其他 a，Q⁎ₙ,ₐ≤u⁎ₙ,ₐ≤l⁽π⁾ₙ≤v⁽π⁾ₙ。因此 v⁽π⁾ₙ=max Q⁎=V⁎。严格 mₙ>0 使每个其他动作严格劣。

归纳不依赖动作 argmax 唯一，也不假定区间不重叠。若任一所需孩子未闭合或 mₙ<0，只能说本充分条件不证明，状态是 UNKNOWN；不能据此断言 π 次优。若 mₙ=0，只证明最优、不证明严格唯一。只剩 Stop 不用 Infinity 伪造数值分离。

源码对每个已完成 endpoint、每个 row、两类策略保存全节点的所选 action、自己的 lower、所有竞争 optimal upper、每项有理 margin、孩子身份/证明状态、未闭合原因。另从 root 真实所选动作遍历全部可达分支，列出其状态及最小严格 margin。最低严格 margin 仅取“有竞争动作且已证明严格”的可达节点；若集合为空为 null。它不是全 policy 唯一性证明。Root 状态只有在该所选可达子树全部闭合时才成立。

## 12. 最优策略判断与导数资格的边界

命题3是此固定有限图上精确实数值的比较定理。它不证明 hard codec 随 W 可微、不证明原 IEEE 运算的实数梯度等价、不证明 native/primitive VJP 或跨 W 活动集合稳定。即使所有动作都严格分离，也还需独立的可微性、邻域连续性、目标/参数及合法图稳定条件，才能将“当前选中策略最优”用于局部导数定理。

本文不把离线目标表做成 actor 输入；§2 的可见字段白名单与 optional predictor 的来源门完全保留。对原 own policy 的这一判断可指出当前反向依赖的有限策略是否已经由原保存区间证明为最优，但不改变其原计算、接受或 owner。

## 13. V2 有限工作、记录和独立验证合同

V1 的最多864风险点保持。新增 fixed-μ 初始聚合至多3 endpoint×4种行值×2端点=24点；两个 trial 的共享 B 各2点，至多4点。故完整新结构上界为892，小于原1024拒绝帽。无合法 predictor 时固定 μ actor 栏不产生点。A/C 旧记录只作已核引用，绝不第二次消费旧点；每个新增点仍只消费一次。

所选策略归纳不加任何风险点或根搜索。每种策略每 row 检查所有≤62节点，最多2×6×62=744；树中边数≤61，全部所选孩子链接≤2×6×61=732。每节点最多两个其他合法动作，故 margin subtraction≤1488。一次节点 margin 的 min 至多一次有理次序比较，≥0、>0 两次；两项可达分支最小值各至多每节点一次，共≤5×744=3720，源码独立拒绝帽4096。布尔/索引/身份相等检查另受完整固定节点数与绝对 deadline 约束，不冒计为上述有理次序比较。

每个新增两原子 risk point 在原 Arithmetic.bump 口径中恰为25单位（2项概率求和、均值与二阶矩、方差、被开方数、一次 isqrt 计数、两侧 G 端点）；28点至多700单位。每 endpoint 至多3个 gap subtraction 共9，每 trial 的三直接差、两项区间和与四种固定 μ 差至多16、两个 trial 至多32，因此 μ/归因新增计数≤741。再加最多1488次策略 margin subtraction，总新增≤2229。这个口径不声称一次 isqrt 或大整数乘法只有一个底层机器操作。

1488次差值计入原2,000,000 enclosure arithmetic 帽。固定 μ/归因的精确差值和风险点运算也计入同一计数器；不同实现 verifier 的算术不混入 constructor 计数，另受最多892点、744节点、16,384-bit字段帽、文件帽及原 CPU/AS/绝对期限约束。V2 不更改原14400+1800/16200、normal16500、6GiB AS、3GiB输出等资源。

`td_fixed_mu_verify.py` 不导入扩展 constructor、不调用 isqrt；复用原 Points 的不同方差公式/平方不等式核已保存记录，独立检查新 law/行端点/精确差分与 A-C 来源引用。`td_policy_status_verify.py` 也不导入 constructor，不求策略；在已核原表上独立按 rank 得出孩子状态、全部竞争差值与可达性，核完整理由和精确计数。两者从实际 fsync 后文件重读，验证不依赖 constructor 的内存对象。

整个 V2 actual 仍为 null。本稿只允许后续 root 明确授权运行新的有限保存值算术与完整回读；没有当前 executed PASS，也没有新模型/native/codec/target/权重更新、H 或 Git ref 操作。
