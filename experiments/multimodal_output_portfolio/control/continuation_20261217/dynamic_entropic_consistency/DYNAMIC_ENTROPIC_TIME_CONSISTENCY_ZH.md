# 动态 entropic NDU：时间一致性、折现单位与多模态完成时点

状态：源绑定的条件证明及固定算术检查计划；本稿没有运行新模型、策略、轨迹或数值检查。
本页说明已存在的单步 count/N 经验 CE 在什么条件下属于同一个全轨迹目标。
一个经验行的精确求值、逐节点最优、共享神经策略的一次更新，都不自动是全局 NDU 最优。
全部已发布的正负结果与生产接口 None / DENY_ALL 保持不变。

## 1. 先固定完整路径目标

取有限 H、动作前 filtration \(\mathcal F_0\subset\cdots\subset\mathcal F_H\)，先固定一个合法策略 \(\pi\)。
本页最大化 reward；cost 以负号进入 reward。真实生成、通信、controller 和 decoder 费用只记一次。
\(r_k\) 是本步在下一决策前可观察的净增量，故为 \(\mathcal F_{k+1}\)-可测；G 是完成后的终值。
取根单位风险参数 \(\eta>0\)，正且有限的 \(D_k\in\mathcal F_k\)，\(D_0=1\)，以及 \(D_{k+1}=D_k\delta_k\)。
\(\delta_k>0\) 可在本次联合转移中随机实现。假设所比较策略下各根单位剩余回报有共同有界范围。
可用更弱的指数可积性替代，但须逐式保证有限性。定义唯一待比较目标
\[
R^\pi=\sum_{k=0}^{H-1}D_k r_k+D_HG,\quad
J^\pi=\mathcal C_\eta(R^\pi\mid\mathcal F_0),\quad
\mathcal C_\eta(X\mid\mathcal F)=-\eta^{-1}\log E[e^{-\eta X}\mid\mathcal F].
\tag{1}
\]
eta 的单位为根 reward 单位的倒数；这里的正 partition 绝非 \(Z^{\rm BSDE}\) innovation。
任务分布、质量、输出要求、费用、discount、信息时序和可行策略类均属于目标身份。
训练 critic 是逼近该目标；更换 scorer、风险厌恶或归一化后根值上升，不自动是旧目标改善。
一般 NDU 的范围沿用 canonical bridge [I1]；本页只证明明确的离散有限期合同。

## 2. 固定根单位的精确 tower

令 \(R_{k:H}=\sum_{j=k}^{H-1}D_jr_j+D_HG\)，
\(U_k=\mathcal C_\eta(R_{k:H}\mid\mathcal F_k)\)，\(\mathcal P_k=e^{-\eta U_k}\)。
若 G 已完成并可测，则
\[
U_H=D_HG,\quad
\mathcal P_k=E[e^{-\eta D_kr_k}\mathcal P_{k+1}\mid\mathcal F_k],\quad
U_k=\mathcal C_\eta(D_kr_k+U_{k+1}\mid\mathcal F_k).
\tag{2}
\]
证明：\(e^{-\eta U_{k+1}}=E[e^{-\eta R_{k+1:H}}\mid\mathcal F_{k+1}]\)；
已实现的 \(D_kr_k\) 可从内层条件期望提出，然后使用同一 law 的条件期望 tower。
要求 reward 与下一信息态的真实配对；不能把两个相关因子的期望相乘。
固定参数 conditional entropic 的时间一致性参照 [P1]；这里另写清增量和单位。
对任意 k<m，重复 tower 还给 U_k=CE_eta(Σ_{j=k}^{m-1}D_j r_j+U_m|F_k)：同一联合路径 law 可精确合并宏步。
这不意味着改变生成求解网格仍是同一 law；Natural36 的1/7/25完整网格不是可直接截取的轨迹前缀。

若累计值 \(A_k=\sum_{j<k}D_jr_j\) 当前可测，则
\(\mathcal C_\eta(R^\pi\mid\mathcal F_k)=A_k+U_k\)。
因此同一 history 下重解后续控制与原目标条件排序一致。
以下隐藏过去奖励是放宽§1可观察增量假设的扩展；在原假设下，A_k自动为F_k可测。
若过去累计收益隐藏且与未来相关，不能直接提出；普通预测 belief 未必充分。
完整可观察 history 可作控制状态，但把目标压成“纯未来 CE”还需 [I2] 的充分性或风险加权信息态。
例如需要 \(\nu_k(ds)=E[e^{-\eta A_k}\mathbf1_{\{S_k\in ds\}}\mid\mathcal F_k]\)，不能直接换成普通 posterior。
若终端 G 仍未观察，终端边界改为
\(\mathcal P_H=E[e^{-\eta D_HG}\mid\mathcal F_H]\)，或显式加入一次完成转移。
这不能给 actor 泄漏 realized G，也不能据此删除隐藏的过去奖励。

## 3. 当期单位下风险参数必须协变

定义局部单位 \(V_k=U_k/D_k\)、\(\eta_k=\eta D_k\)。因为 D_k 当前已知，
\[
V_H=G,\qquad
V_k=\mathcal C_{\eta_k}(r_k+\delta_kV_{k+1}\mid\mathcal F_k),
\qquad \eta_{k+1}=\eta_k\delta_k.
\tag{3}
\]
此处 V_H=G 只适用于已观察终端；隐藏终端沿用上一节的条件完成边界再除以 D_H。
这是(2)的精确单位变换；随机 delta 仍留在联合 \((r_k,S_{k+1},D_{k+1})\) 中。
固定每决策步 discount gamma 给 \(\eta_k=\eta\gamma^k\)，不是每层仍用同一个局部 eta。
真实时间贴现 \(D_k=e^{-\rho t_k}\)、\(\delta_k=e^{-\rho\tau_k}\) 要求保留 t 或 D。
动作控制 duration 时，每决策步乘 gamma 与按实际 elapsed time 贴现是两个不同目标。
reset 不能恢复已耗时钟、预算或 discount。宏步 running reward 须含段内相应贴现积分。
把所有费用移到宏步末尾仅在其声明时点/单位下成立；D=0 用根单位吸收边界处理，不除以0。

**严格策略翻转例。** 根 \(\eta=2\log2\)，首步确定 reward0、\(\delta_0=1/2\)。
下一步在 risky \(G=0,1\) 各半与 safe \(G=3/8\) 中选择，之后不再折现。
正确局部 \(\eta_1=\log2\) 给
\[
\mathcal C_{\log2}(G_{\rm risky})=\log_2(4/3)>3/8
\ \Longleftrightarrow\ 65536>52488.
\]
错误地保留局部 \(2\log2\) 给
\[
\mathcal C_{2\log2}(G_{\rm risky})=\tfrac12\log_2(8/5)<3/8
\ \Longleftrightarrow\ 4096<5000.
\]
原固定根目标选 risky，错误局部规则选 safe；根单位再乘1/2不改变原排序。
这不是抽样/舍入误差。[Rusz]后续 discounted coherent 理论使用正齐次性 A4；
固定正 eta 的 CE 不满足 A4，不能借其 stationary 公式省去(3)。

## 4. 可变 eta：新的递归目标可以时间一致

须区分直接条件族 \(X\mapsto\mathcal C_{\eta_k}(X\mid\mathcal F_k)\)，与事前冻结 eta 规则后逐层嵌套的目标。
前者在任意变化 eta 下通常没有固定参数 tower。
即使中间没有新信息，外层对内层已算常数的 CE 仍是该常数，不会恢复原 eta 的最终 CE。
此处其它eta规则也须逐层严格正、有限且F_k可测，并在评价前冻结；利用未来数据挑eta不属该结论。
后者各层保序，在固定信息、同一 continuation、可行拼接和存在性条件下，仍可定义时间一致的动态偏好。
不能笼统称它“时间不一致”；准确结论是它一般不等于(1)的单一固定 eta 终值 CE。
(3)是保持(1)的精确特殊规则；其它适应规则须声明自身递归目标，不需强迫 flatten。

固定 law 与有界 R，令 \(dQ_\eta/dP=e^{-\eta R}/E e^{-\eta R}\)，微分得到
\[
\partial_\eta\mathcal C_\eta(R)
=-\operatorname{KL}(Q_\eta\Vert P)/\eta^2\le0.
\tag{4}
\]
故仅降低风险厌恶就可能提高报告值，未改善任何输出。
若原 NDU 确实允许 valuation control，应冻结其可行 family、代价、时序与外部比较标尺；
不能事后把它当作固定旧 eta 的收益，也不能任意改 scorer。

## 5. 归一化、奖励整形与根任务聚合

全局常数 \(a>0,b\) 下，\(R'=(R-b)/a\) 满足
\[
\mathcal C_{a\eta}(R')=\{\mathcal C_\eta(R)-b\}/a.
\tag{5}
\]
只缩放质量或每节点标准化，却不转换风险、continuation、费用和 terminal，会改变目标。
数值 LSE center 在完全加回时只是恒等变换，不等于改变评价标尺；数据后选择 a/b 另改变估计问题。
状态依赖单位可像(3)记录全部相邻正换算；一般非线性归一化没有(5)的保证。

可证明的 running-quality 修正是固定 adapted potential \(\Phi_k\)：
\[
r'_k=r_k+\delta_k\Phi_{k+1}-\Phi_k,\qquad G'=G-\Phi_H.
\tag{6}
\]
逐路径求和得 \(R'=R-\Phi_0\)；同一已知初始态下所有策略只差同一常数。
不调整 terminal 就不 telescoping；把每步总质量都当增量累计也不是(6)。
若 \(\Phi_0\) 随随机 prompt 改变，须恢复它后比较同一个 pooled 根目标。
一般 y-dependent NDU 不自动现金平移，不能直接搬用(5)(6)。

对随机任务 X，令 \(u(x)=\mathcal C_\eta(R\mid X=x)\)：
\[
J_{\rm pooled}=-\eta^{-1}\log E_Xe^{-\eta u(X)}
=\mathcal C_\eta(R),\qquad J_{\rm mean}=E_Xu(X).
\tag{7}
\]
二者一般不同。任务0/1各半且任务内回报确定、eta=log2时，
\(J_{\rm mean}=1/2\)，\(J_{\rm pooled}=\log_2(4/3)<1/2\)，因为16<18。
可拼接的任务逐点最优在两目标下可能相同；共享参数耦合时不能据此等同目标、梯度或 normalizer。

## 6. 输出权重、动作彩票与真实费用

固定多模态质量 \(G_w(o)\) 可依赖原任务要求；权重和缺失模态处罚属于外部目标。
允许 w 根据历史、在未来输出前调整时，须将其作为原已声明控制或状态，连成本和联合生成 law 一起评估。
看到输出后任意重配评价权重会改变信息时序/目标：输出(1,0)、(0,1)各半，
固定 w=(1/2,1/2) 得质量1/2，输出后权重全给成功模态得1；生成输出完全未变。
后者可明确声明为选择任务，但不证明固定权重任务改善，也不能代替必需模态完成。

物理组合 w 与选一个动作的 lottery p 按 [I3] 分开。
\[
\mathcal P(p)=\sum_a p_aE[e^{-\eta R_a}],\quad
\mathcal C_\eta(R_A)=-\eta^{-1}\log\sum_a p_ae^{-\eta\mathcal C_\eta(R_a)}.
\tag{8}
\]
后式一般不是 \(\sum_a p_a\mathcal C_\eta(R_a)\)；未执行输出的反相关性不会自动对冲彩票。
无约束 simplex 的最小 partition 是最小动作 partition；赔率、预算或共享网络耦合下不可任取 Dirac。
动作前已知 c 可由 \(\mathcal C_\eta(X-c)=\mathcal C_\eta(X)-c\) 提出。
随机或与 next state 相关的费用保留配对；动作费 c_a 不同时，
彩票 partition 含 \(\sum_a p_ae^{\eta c_a}E e^{-\eta X_a}\)，不能改成混合后任减平均费。

## 7. STOP、完成与 horizon

STOP 后若仍需未出模态、decoder、传输或 owner completion，它是一个真实完成核。
先计联合质量、duration 与净费用，再进入可测 terminal；不能用未完成 latent 冒充已兑现 G。
reserve 是容量而非第二笔收费；已调用 policy 的 STOP 与未调用 policy 的 forced finish 分开。
cell reset 不恢复真实预算、已付费用、任务要求或 discount 时钟。

有界停止时间 \(\tau\le H\) 的目标是
\(\sum_{k<\tau}D_kr_k+D_\tau G_\tau\)，tau是完成而非仅提出STOP的时点。
扩成 H 层时，完成后设 reward0、\(D_k=D_\tau\)、\(G_H=G_\tau\)；
也可在完成转移支付终值后将其余 terminal 设0。
继续把 \(G_\tau\) 延迟到 H 并乘新的 discount 会改变目标。
例 tau1/H3/gamma1/2/r0=-1/8/Gtau1：原值3/8，错误继续折现到H得0。
“每次成本正”不保证有限步；须统一正消耗下界与有限预算，或另证 non-Zeno/尾界 [I4]。

## 8. 经验 tower 也需要同一个联合过程

有限轨迹银行有固定正权，节点保留完整 prefix history，所有条件频率都从同一银行及权重分解取得时，
按(2)倒推与直接对原银行完整 R 求 CE 相同。
证明：链式条件概率的分母逐层相消，恢复原路径权重；这是有限 law 恒等式，不要求 IID。
分别拟合条件行或合并不同 prefix 后，递推仍定义一个拼接过程，
但它不自动等于原经验轨迹 bank，更不自动等于总体真实过程。

严格反例：等权路径 \((r_0,r_1)=(1,-1),(-1,1)\)，G=0。
真实总值恒0、partition1。合并中间 history，独立重采第二步边缘±1后，
新总值为-2/0/2，质量1/4、1/2、1/4；eta=log2时新 partition25/16>1，
CE为 \(-\log_2(25/16)<0\)。这是跨时相关性丢失，不是 CE tower 失败。
保留每行(reward,next state)配对是必要进展；state是否充分、各行是否属于同一受控law仍须证明。

[I5]的连续总体TV、自适应target及独立校准条件仍生效。
严格区间只覆盖声明的 count/N、Q32/F64 exact-word 目标算术，不估计真law，也不证明bank兼容。
digest固定输入身份，不能验证物理信息、费用或 conditional-law 语义。

## 9. 动态最优性的额外条件

同一真实信息态、共同合法集、固定完整目标、有限 H 与正条件核下，(2)给每个固定策略的精确值。
对能按历史/状态和时间拼接的反馈类，有限动作或适当可测选择/极值存在条件下，
倒推最大CE（等价最小正partition）给该反馈类最优值。
证明是逐步保序与可行策略拼接；不需要、也不允许把动作 CE 线性平均。
共享85/90或一般神经参数类通常不能拼接；逐点最优 action map 不一定可同时表示。
经验greedy、critic驻点或一次训练梯度，都不提供共享类全局最优性。

一般递归 NDU 使用自己的 Phi/implicit g_y/g_z 算子与真实比较条件 [I4,I6]。
正权倾斜是有明确适用域的另一个 scheme；有限facets与完整Fenchel也不因连续driver相同就等价。
有负原子敏感度的Euler即使有唯一根，也不能靠递归语法套反馈最优定理。
固定eta CE属于特定entropic子类，任意 learned driver 的值不必等于(1)。

根单位CE保持sup-norm 1-Lipschitz，冻结模型/数值/critic误差可接
\(E_k\le E_{k+1}+\epsilon_k+b_k\)，实际actor另付真实Bellman残差tau [I4,I5]。
局部单位且 \(0<\delta_k\le\bar\delta_k\) 时，continuation误差改为
\(E_k^{local}\le\bar\delta_kE_{k+1}^{local}+\epsilon_k^{local}+b_k^{local}\)。
目标不同、核不兼容、STOP缺完成或共享策略不合法时，误差账本不能补定义缺口。
真实自然改善须对同一根目标给候选/基线扣误差后的比较；本文没有把未测误差填0。

## 10. 当前接口必须冻结的信息

| 层 | 必须明确的合同 | 单步Rust不自动提供 |
|---|---|---|
| 目标 | 外部质量、完成要求、根任务聚合、风险参数/单位 | trained scorer与原目标等价 |
| 时序 | history/信息态、可见量、reward/terminal实现时点 | 未见state的真continuation |
| 折现 | 根D或完整时钟；delta与outcome的联合关系 | duration/discount字段及law |
| 费用 | net reward已计费、reserve与真实支付区分 | owner value自动等于全局净收益 |
| law | 统一state/action语义、跨节点支持/配对/来源 | 同一真实轨迹law、IID与校准 |
| 控制 | 合法mask、完成/吸收、共享或可拼接类 | 动态或神经全局最优 |
| 数值 | exact-word目标、换单位舍入、各层有效误差界 | 任意eta/domain通用区间 |
| 身份 | source/target/contract/continuation/model pins | 语义认证、接受或生产授权 |

Rust [I7] 只算某state/action的 \(X=\mathrm{outcome}+C(\mathrm{next})\)，risk是target中的一个F64 word。
它不执行 STOP、不读取 W/clock/reset，也没有动态主循环。
把 \(D_kr_k\) 编码成其 Q32 outcome 时，须另证范围/可表示性或计舍入；
不能只改 contract digest 就称旧原始值已换单位。
局部 eta_k 的机器乘法也有误差；任意正eta理论域不等于独立区间包的有限准入域。
原 numerical_error_bound / population_error_bound仍None，authority仍DENY_ALL；
外部区间参考实际通过不自动修改这些字段。

## 11. 来源与精确绑定

[P1] Detlefsen–Scandolo，SFB649 Discussion Paper2005-006，§6，特别Proposition6.4。
官方工作论文归档：https://d-nb.info/1206827556/34 。
本次实读该范围；期刊DOI 10.1007/s00780-005-0159-6，不冒称版本编号逐字相同。
其固定参数递归是背景；(1)–(8)及反例在本页按明确reward约定自行证明。

[Rusz] Ruszczynski，Risk-Averse Dynamic Programming for Markov Decision Processes，作者工作论文2009：
https://optimization-online.org/wp-content/uploads/2009/12/2497.pdf 。
实读§3定义/递归与A1–A4、§5选择条件、§6折现结构；仅作范围参照，不把A4用于entropic。
发表DOI 10.1007/s10107-010-0393-3；本次未审其余求解算法或勘误。

| 内部来源 | Git blob | 本次使用范围 |
|---|---|---|
| I1 canonical bridge | 1d197431fdf8206e484fd130f4d109c3f46ed6a5 | 重读§4–6 |
| I2 encoder信息充分性 | c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1 | 全文重读 |
| I3 Merton物理组合 | bf5a6b0e6d7389d15662dbec03c76d02e0db9152 | 全文重读 |
| I4 closed-loop误差账本 | 9959c32740f3e41e7429a15c7121851f8e65da6e | §1–4接口重读 |
| I5 population joint entropic | b51cea8aeb903ee71a202fc94aff217abdeb28ad | 复用已审全文及独审 |
| I6 positive-tilt solver | 3e72041e5071daa29d0b6c345c4cdb805d09255d | 全文重读 |
| I7 Rust count/N evaluator | c674248f084d67d5691dde8d0e8f4042ca377ee7 | 全文重读，e8732f21已发布 |
| I8 独立exact interval core | e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 | 不重跑，不作为新检查执行依赖 |

本页补足折现/单位协变、适应风险规则的递归语义、经验bank跨节点兼容和具体目标变化反例。
配套检查仅固定整数/有理数恒等式，不生成轨迹、求CDF/LP、训练或调用旧Rust/Python求值器。
