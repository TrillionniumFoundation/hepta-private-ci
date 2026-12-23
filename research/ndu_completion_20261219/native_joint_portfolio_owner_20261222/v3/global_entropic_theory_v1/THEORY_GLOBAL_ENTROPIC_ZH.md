# Native V3：从冻结目标贪心到有限期全局 entropic NDU 的条件

代码固定于 ca4bf923d0be4ce3679f4a067134b1d0a81513c3；ROG V3 的四个主文件与该提交逐字节一致。
只读代码、验证有限代数关系；不改 Rust、不编译、不重跑测试、不运行模型。身份与原始读回字节另存。
现有Host执行的是“完整合法菜单上的冻结经验续值贪心”。全局最优还需闭合决策图、正确续值、择优证书和执行完成契约。
冻结本身不妨碍最优性：若冻结表就是同一有限问题的Bellman解，它可以直接使用；当前构造器没有核验这一点。

## 1. 当前代码事实

| 事实 | 直接依据 |
|---|---|
| eta固定且>0；续值只要求有限、键不重复，未验证Bellman方程 | [E:L45–87][E-target] |
| 公式是 -log E exp[-eta(R+V(S'))]/eta，使用count/N；没有gamma | [E:L131–237][E-eval] |
| 保留联合(next_state,outcome)计数，未知state/action拒绝 | [J:L30–39][J-atom]、[J:L120–224][J-fit] |
| 每个source outcome在[-1,1]；有限样本身份不是总体准确性证明 | [J:L119–146][J-fit] |
| model/target在Host内冻结，mp1.terminal续值须为0 | [H:L166–230][H-new] |
| state ID绑定配置、budget、counts、version、phase、四latent与声明context | [H:L58–115][H-state] |
| decide覆盖当前完整合法菜单，直接支持后继经物理shadow校验 | [H:L251–337][H-decide]、[T:L93–154][T-table] |
| choose先扣注册成本并更新version/count，再等待确认；反馈核验联合支持对 | [O:L265–327][O-transition]、[H:L401–446][H-confirm] |
| Emit-first比较是 candidate.value > best.value+1e-12，不是无容差精确max | [O:L239–275][O-select] |
| numerical_error_bound和population_error_bound实际均为None | [E:L275–288][E-bounds] |
| 累计操作预留与deadline/cancellation独立于物理MAC预算 | [H:L244–398][H-decide]、[W:L29–80][W-control] |

atom另存的Q32 probability没有参与此entropic公式；不能把它的舍入误差当作这里已经发生的概率误差。
真实评价器到FixedQ32奖励的量化、计算中的F64误差、经验律到总体律误差是三个不同对象。
当前constructor只检查state唯一且Ready；不会提前证明所有可达节点的所有未来合法动作都有完整律和续值。
本审阅只陈述这条Native接线的性质，不声称全仓其他通用求解器或证书不存在。

## 2. MP1的有限无环层次

固定配置是budget=351232、init=3584、refine=8704、总refinement上限2、paid Emit=330240。[O:L127–153][O-config]
完成d次refine并返回Ready时，d∈{0,1,2}，remaining=347648-8704d。
refine合法性保留“本次refine+完整Emit”预算；不存在零费用的STOP替代动作。[O:L197–219][O-menu]
在“决策→实际执行→合法确认”的压缩图中，可取rank h(s)=3-d，terminal rank=0。
refine严格降低rank，Emit直接终结；最多两次refine与一次Emit。latent字值不变也不会阻止count/budget/version推进。
Clean与Committed限制了合法菜单；最优性必须相对于同一policy profile，而非擅自扩大为Adaptive。
这只界定完成动作数，不保证pending能确认、wall time受限或后端一定成功。
终端后补零只是固定长度记号，不代表在付费Emit之前允许免费停止。


## 3. 精确全局最优定理

设S是初态可达的有限Ready图，另有terminal。需要明确验证以下条件：

1. 每个非终端合法菜单A(s)完整非空，所有支持后继已登记且rank下降，terminal值为0。
2. P(r,s'|s,a)是目标问题的条件联合律；状态充分，context冻结，未表示历史不改变未来律或菜单。
3. eta在全程相同且>0；全局目标是同一单位下逐步NET奖励之和，paid Emit最终收益/费用恰计一次。
4. 政策非预知且可按节点拼接合法后续政策，没有未入状态的跨节点共同约束或共享参数可实现性限制。
5. 每个选定动作按同一律执行并确认完成，或失败/超时被纳入同一个具有终止收益的模型。
6. 冻结续值是该问题的V*，实际选中的动作属于真实Q*的argmax；F64误差与1e-12规则必须处理。

定义
\[
B_P^a v(s)=-\eta^{-1}\log\sum_{r,s'}P(r,s'|s,a)e^{-\eta(r+v(s'))},
\qquad Tv(s)=\max_{a\in A(s)}B_P^a v(s).
\]
则从terminal按rank后向计算的V*=TV*唯一；取每节点argmax的策略，最大化
\[
J_\pi(s)=-\eta^{-1}\log \mathbb E_\pi[\exp(-\eta\sum_{t<\tau}R_t)\mid s],
\]
其中tau包括paid Emit终结，允许自适应选择refine次数与停止时刻。

证明：令Z_pi=exp(-eta V_pi)、Z(terminal)=1。条件期望塔和状态充分性给
Z_pi(s)=E[e^-eta R Z_pi(S')|s,pi(s)]。负对数递减，因此
\[
Z_*(s)=\min_{a\in A(s)}\sum_{r,s'}P(r,s'|s,a)e^{-\eta r}Z_*(s').
\]
后继rank严格较小，逐层递推无循环且唯一；最优后继在每条历史上支配任意后续政策。
固定eta的现金平移性使已实现过去收益只给正的公共乘因子；满足假设时无需仅因累计现金再扩状态。
随机动作混合给Z的凸组合，有限菜单内有确定性动作不劣于混合。
同一神经参数被要求同时实现所有节点动作时，政策拼接可能失效；上述DP至多给该受限类的放松上界。

## 4. 现有fixture就是冻结目标不等于全局解的反例

Fixture给所有Emit净奖励1/4；根Text refine两等概率分支奖励为-1/2、+1/2；之后refine奖励均为0。
人为冻结这两个后继续值为5/4、1/4，故两原子的R+V恒为3/4，测试据此要求先选Text。[F:L117–225][F-fixture]
但是同一有限模型的两个后继真实最优剩余收益都只能是1/4，因此
\[
Q_*({\rm Text})=\tfrac14-\eta^{-1}\log\cosh(\eta/2)
<\tfrac14=Q_*({\rm Emit}),\qquad \eta>0.
\]
严格性由cosh(x)-1=(e^x-1)^2/(2e^x)>0直接得到；fixture的eta=1。
这是测试所声明的冻结目标行为，不是联合配对或owner执行错误；该功能测试没有验证全局最优。
确定性版本也足够：当前Emit得1/4，refine当期0而后续Emit得1；冻结后续为0会过早Emit。


## 5. 无折扣续值残差的有限期累计

entropic backup单调且现金平移。若后继上|v-w|<=epsilon，则
\[
|B_P^a v(s)-B_P^a w(s)|\le\epsilon,\qquad |Tv(s)-Tw(s)|\le\epsilon.
\]
证明是将r+v夹在r+w±epsilon之间；故Lipschitz常数为1。
确定性R=0时Bv=v(next)，常数差原样保留，不能换成代码没有的gamma<1。
无限零奖励自环的T为恒等映射，有无穷多个固定点；当前问题靠有限rank后向归纳而非收缩。

令v是全可达图上声明的近似续值，v(terminal)=0；qhat是实际F64动作表。
假设有可靠界 |qhat(s,a)-B_P^a v(s)|<=b(s,a)，其中可包含联合law及数值误差。
定义rho(s)=|v(s)-max_a qhat(s,a)|，delta(s)=max_a qhat(s,a)-qhat(s,pi(s))>=0。
delta应由实际表与所选动作精确复算，不直接宣称等于1e-12；比较中的F64加法也会舍入。
记b(s)=max_a b(s,a)、e(s)=rho(s)+b(s)，定义有限递推界，terminal均为0：
\[
E_*(s)=e(s)+\max_{a,s':P>0}E_*(s'),\quad
E_\pi(s)=e(s)+\delta(s)+\max_{s':P(\cdot|s,\pi)>0}E_\pi(s').
\]
于是
\[
|v-V_*|\le E_*,\quad |v-V_\pi|\le E_\pi,\quad
0\le V_*-V_\pi\le E_*+E_\pi. \tag{R}
\]
证明：非扩张性把后继误差至多原样传上一层；且|v-B_P^pi v|<=rho+delta+b(s,pi)，归纳即得。
若第k层e<=e_k、delta<=d_k，根值误差<=sum e_k，策略差距<=2sum e_k+sum d_k。
当前最多三层，统一界时为3e与6e+3d；没有epsilon/(1-gamma)项，也不用无限迭代收敛。
三层确定性零奖励链可让每层残差epsilon、根误差3epsilon，线性累计确有必要。
当前缺全图rho证书，b的主要来源又是None，不能为这次运行填入未经证明的数值全局界。

另一条认证路径是为真实Q*生成区间，证明所选动作下界不小于其余动作上界。
同一问题的V*区间若能按rank认证，可在F64点值不等于V*时仍证最优政策；当前接口没有接入这层证书。
tilted_weights只是局部近似敏感度；和接近1不等于整段误差传播已认证。[E:L90–107][E-estimate]
数值区间未分离的动作可以保留近似regret界，不可把不确定的近并列结果宣布为exact optimum。

## 6. 联合law误差：两种不同的累计方法

若P和Phat在共同的(r,s')空间上TV<=d，且X=r+v(s')在两律支持并集上的span为D，则
\[
|B_P^a v-B_{\hat P}^a v|
\le\phi_\eta(d,D):=\eta^{-1}\log[1+d(e^{\eta D}-1)]. \tag{L}
\]
证明：f=e^-eta X的期望差至多d(max f-min f)，两分区和至少为min f；比值至多1+d(e^{eta D}-1)，取log。
真律可能出现的后继也必须有定义的续值与统一收益界；只在经验支持上取span不能控制未知后继。
如果另有对应奖励的统一量化误差epsilon_R，可通过平移夹逼另加epsilon_R；FixedQ32类型本身不给真实量化误差。
将(L)与独立数值界nu相加成为b，再用(R)累计，是第一种方法。

第二种方法对同一固定政策比较完整路径。匹配历史上各步条件联合kernel的TV若至多d_k，则条件最大耦合给
\[
d_{\rm path}\le1-\prod_k(1-d_k)\le\sum_k d_k.
\]
若同一总净收益在两路径律上的span为S，则|J_P(pi)-J_Phat(pi)|<=phi_eta(d_path,S)。
此界对所有合法政策统一成立时，最优值差也不超过该界；经验最优政策的真实regret至多其两倍。
若经验政策尚有求解误差，再加相应经验regret。不要同时累计这条整路径界与第一条方法中的同一law误差。
若真实律也遵守单步[-1,1]且最多三次完成动作，总收益在[-3,3]，可取S<=6。
任意冻结续值只要求finite，不能据此把局部X的span也统一填写为6。

边缘law不足：R与v(S')各等概率±1，反相关给R+v=0；独立配对给分区和cosh(eta)^2>1。
二者边缘完全相同，后者CE却为-2log cosh(eta)/eta<0。Native保留联合对是必要的正确前提。
拟合计数、唯一evidence身份及一次支持反馈都不证明总体TV界；真实支持集外的结果被拒绝也不说明其概率为0。


## 7. 接入backend所需的具体可验证契约

以下是建议新增或接入的契约，不声称Native V3已经实现；机器可读清单见INTERFACE_CONTRACT.json。

| 契约 | 最少字段与验证 | 当前接线缺口 |
|---|---|---|
| problem_pin | source/model/target/context、eta字值、policy、reward单位/时序；全图与执行是同一问题 | 已有声明digest，缺端到端语义/来源核验 |
| reachable_graph | root/terminal、state/rank、完整legal_action_ids、joint atoms/counts；全部可达分支物理合法且闭合 | 当前只逐次检查直接分支 |
| continuation_certificate | 每节点value/interval、topological_order、backup/残差；含root和terminal | 续值只要求finite，root可不在现continuation表内 |
| selection_certificate | 实际table、selected、observed_gap、数值区间；证明argmax或报告近似损失 | F64点值与1e-12规则，没有认证误差 |
| law_certificate | empirical/population scope、联合TV、支持并集、reward bounds与联合置信范围 | population_error_bound=None |
| execution_receipt | 前后state/version、action、真实latents/outputs、评价器net_reward、费用 | confirm接收声明观察；Emit原子不绑定具体output向量 |
| completion_admission | 累计work、原deadline、失败/未知结算与执行时钟 | 留足Emit注册预算不保证求值、后端或确认完成 |
| general_ndu_profile | 聚合器、单调性、innovation/clock/reset及约束状态 | joint模型没有这些字段，当前公式不是一般NDU driver |

下一层可执行流程：封存问题与联合graph→验证物理/菜单/终止闭合→按rank生成续值与区间/残差证书→冻结target→Host消费并独立核验实际反馈。
先证明有限经验问题，再用独立证据决定能否升级到真实总体结论；一次正常反馈不能证明其他合法动作的律。
费用要写清计入位置：各原子已经NET，不再重复扣MAC价格；固定init费用若未在R链内须显式列为一次常量。
如果目标只评价最终portfolio，可约定refine奖励为负费用、Emit奖励为最终效用减Emit费用；阶段之和才是该目标。
如需稠密信号，可另证potential shaping：R'_t=R_t+Phi(s_next)-Phi(s)，且Phi(terminal)=0，则总和只差固定的-Phi(s0)，保留固定初态的entropic策略排序。
此为建议奖励契约，代码没有替调用者证明它；还须核验每个实际NET奖励仍满足当前[-1,1]类型约束。
如果encoder/初始配置也成为可选变量，init不再共同常量，必须把相应选择、成本和收益纳入上层问题。
全局平均quality/pixel约束或共享训练参数会破坏逐节点拼接；须扩充约束状态或另证约束求解等价性。
四latent及objective digest本身不证明encoder表征充分、跨模态奖励标定或参数训练全局最优。

## 8. 资源完成、paid-stop及一般NDU的限制

节点结构预留W_eval(s)=3*sum_a atom_count(s,a)，与真实neural MAC、CPU/GPU时间不是同一个量。
不扩状态而保证任意允许政策可完成时，至少需要W_needed(s)=W_eval(s)+max_{a,s'}W_needed(s')的操作准入证明，另加deadline与backend完成保证。
wall时间不能从3N推导。没有统一完成保证时，应把剩余work、clock和失败终态纳入模型。
Host的state ID没有reserved_work或deadline，同一物理snapshot可有不同计算余量。[H:L58–115][H-state]、[H:L166–175][H-new]
fixture第一步预留18、之后15、最终Emit3；只给第一步足够额度不保证最终paid Emit还能求值。[F:L185–304][F-fixture]
late confirm可结算已付费动作，但不更新原control；不能把不完成悄悄视作一个净值0的免费终止。

若唯一合法paid Emit净值为-1/2，原问题值为-1/2；加入免费STOP=0会改变目标问题。
数值方面，0<q_refine=2^-42<1e-12时，即使表值精确，Emit-first阈值仍允许保留值0的Emit。
因此exact optimum需要额外argmax证书，否则保留局部delta并用(R)报告regret。

固定eta entropic递归等于同一CE下的全程加性净收益，依赖上述塔性质；eta随阶段改变一般只定义另一种嵌套风险偏好。
一般recursive NDU可能也能在DAG上求解，但必须给出真正聚合器及单调性、动态一致性与状态充分条件。
反例：子节点U1可选0或1，根聚合U0=-U1；子节点贪心选1令根得-1，根全局应选0。
“有限”本身不赋予任意NDU聚合器最优性原则，更不证明一般全模态大模型训练的全局最优。

## 9. 证据范围与尚不能证明的项

九项代数检查只验证有限恒等式和反例；不是Rust测试或模型实测，每项费用/失败另存ALGEBRA_CHECKS.json。
runtime_hia按给定对象手核了有限DAG/Z变换、非收缩、比较阈值和fixture反例；它未独立读本轮源码，不宣称完整代码复审。
尚未证明：总体联合law准确性、真实backend完成性、全图闭合、当前冻结表Bellman残差、数值误差界、逐动作真实argmax，以及一般NDU/共享训练参数全局最优。
本地状态契约、完整当前菜单、联合反馈支持和有限rank可作为下一层基础；不能把尚缺条件当已闭合。

[E-target]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs#L45-L87
[E-eval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs#L131-L237
[E-bounds]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs#L275-L288
[E-estimate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs#L90-L107
[J-atom]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_world_model.rs#L30-L39
[J-fit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_world_model.rs#L119-L224
[H-new]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs#L166-L230
[H-state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs#L58-L115
[H-decide]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs#L244-L398
[H-confirm]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs#L401-L446
[O-config]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-ndu/src/modality_portfolio.rs#L127-L153
[O-menu]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-ndu/src/modality_portfolio.rs#L197-L219
[O-select]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-ndu/src/modality_portfolio.rs#L239-L275
[O-transition]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-ndu/src/modality_portfolio.rs#L265-L327
[T-table]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_action_table.rs#L93-L154
[W-control]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/work_control.rs#L29-L80
[F-fixture]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/tests/joint_portfolio_owner.rs#L117-L304
