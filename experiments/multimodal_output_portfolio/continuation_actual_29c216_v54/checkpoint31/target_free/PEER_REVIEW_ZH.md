# 目标不可见推理桥：独立理论审阅

## 1. 结论、原件及范围

**结论：在声明的同一有限图、合法可见策略、有效全图误差界和全域 G+ 条件下，残差双界、2E regret、86/25 与 172/25 系数、概率稳定界、式(12)及式(13)成立。未发现必须否定这些条件命题的反例。第3节有两处必须明确的实施与表述边界，见第5、6节；这不构成已训练 critic 或实际部署的准入。**

原 99aa6e 稿审阅状态：`ADMIT_CONDITIONAL_THEORY_ONLY_WITH_TWO_REQUIRED_CLARIFICATIONS`。本包冻结前，root 已另存 v1r1；第10节核对其全部差分，两项明确化均已闭合。v1r1 的最终审阅状态为 `ADMIT_CONDITIONAL_THEORY_ONLY_CLARIFICATIONS_CLOSED`，不构成运行批准。

全文审阅的原稿为：

- 原路径：`/workspace/library-files/hepta_private_ci_29c21622_work/root_target_free_inference_bridge_v1/THEORY_ZH.md`。
- 完整长度：14,494 bytes。
- SHA256：`99aa6e5316816014faf1f22f37cb379295453dd73dc04f1a7f0074f4bac76017`。
- 本包逐字保全：`provenance/THEORY.original.md`。原稿未修改。

另保全 5cc537 集成合同的清单、合同和导数证明。此次只对其值盒、真实现金、时钟、reset/carry、feature15 与初始 law 的相关段落进行来源交叉核对，不把这些有限交叉阅读称为新整包 producer/consumer 审阅。各完整路径、长度、hash 与范围见 `SOURCE_REFERENCES.json`。

本次没有调用项目函数、producer、saved reader、模型、codec、CE、native、solver、FD 或训练；没有 H 调用、Git ref 更新或新 actual。纸面反例是定义明确的数学对象，没有伪装成当前生成原件中的观测。

两处明确要求如下：

1. 式(12)的续值分拆使用全域 G+ 的 1-Lipschitz。真实 child 值在 K 足以支持 law 误差常数，预测 child 值不必在 K。若实际实现使用仅在 K 内获准的 G0 快捷式，必须另检验预测输入的合法域。
2. 初始 law 误差 K0 ην 是模型 **value** 误差项。一般同策略类的预测目标选优对应 regret 上界 2(D+K0 ην)，另加实际优化误差。当前完整矩形类的逐节点精确 greedy 有独立于初始 ν 的特例，不能将该特例用于受限 shared-θ 类。

`PROPOSED_MINIMAL_CLARIFICATION_ZH.md` 给出不改公式(12)及既有目标的最小文字修订；它是建议稿，不是对原件的写入。

## 2. 残差定理与两种误差必须分开

令真实动作算子为 T(n,a)，包含节点 controller、flow/entry、reset、Stop/emit 各项原费用。固定合法动作集合 A(n)，flow 的 sup 范数 Lipschitz 系数 γ=4/5，reset 为1，Stop 不依赖 child。为消除形式上的空集歧义，可以显式规定 γStop=0；原文的 max∅=0 已表达这一用法。

对全图全部合法动作，假设

\[
|\widehat Q_{n,a}-T_{n,a}(\widehat V_{\rm child})|
\le\varepsilon_{n,a},\qquad
\widehat V_n=\max_a\widehat Q_{n,a}.
\]

这里 ε 是实际数值关系的有效上界，不是 critic 自报概率，也不是经验均方误差。有限逆拓扑递推

\[
E_n=\max_a\{\varepsilon_{n,a}+\gamma_a\max_{j\in child(n,a)}E_j\}
\]

有两个不同结论，二者都需要保留：

\[
|V_n^*-\widehat V_n|\le E_n,
\qquad |V_n^\pi-\widehat V_n|\le E_n
\]

其中 π 是同一预测表上的精确 argmax，使用固定 tie 顺序。

第一式由有限 max 的稳定性得到：

\[
\begin{aligned}
|\max_aT_{n,a}(V^*_{child})-\max_a\widehat Q_{n,a}|
&\le\max_a|T_{n,a}(V^*_{child})-\widehat Q_{n,a}|\\
&\le\max_a\{\gamma_a\max_j E_j+\varepsilon_{n,a}\}=E_n.
\end{aligned}
\]

第二式使用真实部署策略自己的 child 值和等式 \widehat Q(n,π(n))=\widehat V(n)，不能用 optimal child 代替。各 reset/flow 边严格降低整数秩，因此无须无穷时域收缩论证。策略可行给 Vπ≤V*，再由三角不等式得到 0≤V*−Vπ≤2E。

若 π 仅达到预测动作差 ζ(n)，则

\[
R_n=\zeta_n+\gamma_{\pi(n)}\max_jR_j,
\qquad |V_n^\pi-\widehat V_n|\le E_n+R_n,
\qquad V_n^*-V_n^\pi\le2E_n+R_n.
\]

证明在 selected action 的同一次归纳中额外增加 ζ 即可。区间 max-lower 不是精确 argmax；必须给出它相对实际预测值的 ζ 上界。非唯一最优动作、max 的不可微或 shared-θ 参数化不会破坏这些针对固定预测表和固定可行策略的值不等式。它们可能影响该表是否可由受限 actor 实现，属于另一问题。

## 3. 有限深度系数和初始聚合

记 F 为一次 flow、R 为一次 reset、S 为 Stop。reset 最多一次、flow 最多两次，t=0 禁止 reset。全部均匀 ε 路径误差的可能最大形式如下：

| 动作序列 | ε 的系数 |
|---|---:|
| S | 1 |
| RS | 2 |
| FS | 1+γ |
| RFS | 2+γ |
| FRS | 1+2γ |
| FFS | 1+γ+γ² |
| RFFS | 2+γ+γ² |
| FRFS | 1+2γ+γ² |

现金剪枝只能删除序列。由于 0<γ<1，最坏系数为

\[
2+\frac45+\frac{16}{25}=\frac{86}{25}.
\]

因此全图均匀残差 ε 导致 regret≤172ε/25。原文 ε≤10^-4 时的 0.000688 是正确的条件数值，并不是实际误差测量。控制费已经包含在残差算子内，不能再人为新增一个 controller 残差节点。

每个 row 的固定 root 费用只需在所比较的两个策略之间相同，即可逐 row 抵消；不必进一步要求不同 row 的固定费用相同。原文采用更强的相同费用条件不会使结论错误。

同一实际初始 ν 下，G+ 的保序性和 sup 范数1-Lipschitz 给

\[
0\le G^+_\nu(V^*_{root})-G^+_\nu(V^\pi_{root})
\le2\max_r E_{root,r}.
\]

这里 V* 是可逐状态拼接的完整有限控制类的 Bellman 值。受限 shared-θ actor 的最优值至多为它；没有证明一个共同 θ 实现全部 Bellman argmax。误差定理允许评价一个真实共同 θ 策略，前提仍是它的全图预测/残差和可见输入确实满足假设。

## 4. 概率稳定常数：切向导数、闭单纯形与同一 child

本 profile 的真实值盒为 K=[−1/16,1]，宽 M=17/16。定义

\[
G^0_{h,\beta,p}(v)=\mu-h\beta\big(\sqrt{1+\operatorname{Var}_p(v)/h}-1\big),
\quad \mu=p\cdot v.
\]

在该盒 βM<1。对正概率坐标，值导数

\[
q_i=p_i\left(1-\frac{\beta(v_i-\mu)}s\right),
\quad s=\sqrt{1+\operatorname{Var}_p(v)/h}\ge1
\]

满足 q_i≥(1−βM)p_i≥0。因此该盒上概率约束算子 G+ 等于 G0；p_i=0 时由连续表达式给 q_i=0。这里是精确实数数学域，不是未经检查的机器预测字值域。

在归一化概率的切向方向 d（Σd_i=0）上，

\[
D_pG[d]=\sum_i g_i d_i,
\qquad g_i=v_i-\frac\beta{2s}(v_i-\mu)^2.
\]

g 只在相差公共常数的意义下代表切向导数；禁止把它用于非零和概率增量而不处理归一化。平移 min(v) 至0后，g_i∈[−βM²/2,M]，故

\[
|g\cdot d|\le\operatorname{osc}(g)\,\frac{\|d\|_1}{2}
\le\left(M+\frac{\beta M^2}2\right)\frac{\|d\|_1}2.
\]

沿 p 到 phat 的闭单纯形线段积分即可，根式始终严格正，零参考概率不造成分母奇点。由此

\[
K_{flow}=\frac{1377}{1024},\qquad
K_{initial}=\frac{2465}{2048}.
\]

两个常数均正确且只是保守常数。h 在 law 导数中的外层 h 与根式的 1/h 抵消，原文没有遗漏 h 系数。

此结论要求真实与预测概率在同一归一单纯形、同一原子/child 对应上。把 atom 次序换掉、把另一 W 的 child 或另一 state 的值接进来，不属于一个 TV 误差。reset 精确也必须包括 origin、carried raw/output、现金、entry、三个时钟及 child 对应；仅 physical400 相同不够。

## 5. 式(12)成立；G0 快捷式的预测输入域必须单独准入

原文式(12)最容易被误读为预测续值也已经属于 K。正确证明不需要这个假设，只需要使用真正全域 G+。对真实 v∈K^d 和任意有限预测向量 w，

\[
\begin{aligned}
|G^+_p(v)-G^+_{\widehat p}(w)|
&\le |G^+_p(v)-G^+_{\widehat p}(v)|
  +|G^+_{\widehat p}(v)-G^+_{\widehat p}(w)|\\
&\le K_{flow}\operatorname{TV}(p,\widehat p)+\|v-w\|_\infty.
\end{aligned}
\]

第一项在真实 K 内使用第4节；第二项使用 G+ 的全域1-Lipschitz。不能把第二项换成未经合法域检查的 G0。

每个 flow 局部 law 误差在费用/折扣位置上为 γKflow ηp。至多两个 flow，累积 γ+γ²；Stop 质量误差只出现一次，权重至多1；精确 reset 不增加局部模型误差。于是对每个固定策略及完整最优值，

\[
D\equiv E^{model}_{2,1}\le\eta_H+
\left(\frac45+\frac{16}{25}\right)\frac{1377}{1024}\eta_p
=\eta_H+\frac{12393}{6400}\eta_p.
\]

这证明了式(12)，并没有把预测值归入 K。预测最优策略的真实 regret≤2D 来自同策略类的两次 value 比较，不能把预测 optimal 的 child 当部署策略自己的 child。

### 必须关闭的实现域条件

若部署或保存残差检查调用的是仅已证明 K 内等于 G+ 的 G0 内核，则每个实际传入的预测 child 向量都必须：

- 通过 K 域检查；或
- 通过另一份完整证明与实现支持的合法域检查；或
- 改用已验证的真正全域 G+。

没有这些条件时应拒绝/保持 HOLD，而不是把预测值默认视为真实值。若显式 clipping，clipping 就属于新的预测映射，必须保存 clipping 后的值，并针对它重新取得残差界；不能沿用 clipping 前的经验 loss 或未经验证的界。

### 域外反例：合法真实联合 law 加上越盒预测值

取固定 joint law 家族的 u=v=1/16、κ=−1/2，按 (--,−+,+−,++) 排列：

\[
p=\frac1{131072}(114975,7905,7905,287).
\]

这四个概率保持实际规定的正下界。令预测续值 w=(0,0,0,4)，flow h=1/4、β=1/2。设 r=287/131072<1/64，则

\[
s^2=1+64r(1-r)<2,
\quad q_{++}=r\left(1-\frac{2(1-r)}s\right).
\]

另一方面 4(1−r)²>4(63/64)²>2，因此 q++<0。G0 在该预测向量附近不保序，不能直接套用 G+ 的保序/1-Lipschitz 结论。这个例子没有改变合法 p，也没有声称真实 child 值越盒；它只否定“任意 critic 输出可无检查交给已限定的 G0”这一实现捷径。它不是本次实际模型运行结果。

## 6. 初始分布误差：value 界与 policy regret 的因子

原文第172行在“regret≤2E_model”之后写“如果 initial 分布也被另一个模型预测且 TV误差≤ην，则增加 Kβ0ην”。这句话没有明确增加到哪一种界；在实现合同中必须消除歧义。

设对同一策略类的每个 π，真实根值与模型根值的 sup 误差至多 D，且真实根值在 K。对实际 ν 与预测 νhat，完整初始目标为

\[
U(\pi)=G^+_\nu(V^\pi),\qquad
\widehat U(\pi)=G^+_{\widehat\nu}(\widehat V^\pi).
\]

同第5节分拆得统一的 **value** 界

\[
|U(\pi)-\widehat U(\pi)|\le D+K_0\eta_\nu.
\]

若 πhat 在该同一策略类中对预测初始目标达到优化误差 ηopt，则以 supremum 而不要求最大值实际取得，也有

\[
\sup_\pi U(\pi)-U(\widehat\pi)
\le2(D+K_0\eta_\nu)+\eta_{opt}.
\]

证明为 U≤Uhat+误差、预测选优误差、Uhat(πhat)≤U(πhat)+误差三步。一般不能只在原 regret 的2D后加一次 K0ην。

**当前完整矩形控制类的特例。** 若策略由预测模型的逐节点精确 Bellman greedy 选出，它在每个根 row 上同时最优，选择不依赖初始权重。可以直接在真实 ν 下比较两组 row 值，保留 regret≤2D。这是当前严格逐节点 greedy 类的更紧结论；不使初始模型误差消失于 value 比较，也不能推广到跨 row 受同一 θ 约束的策略选优。

### 受限策略类的明确反例

仅允许两种完整策略 A、B，其两个 row 的值分别为 A=(1,0)、B=(0,1)。设

\[
\nu=(1/2+\delta,1/2-\delta),\quad
\widehat\nu=(1/2,1/2),\quad0<\delta\le1/8.
\]

两组 row 值完全精确，D=0，初始 h0=1/2、β0=1/4 与原定义相同。预测目标打平，固定 tie 选择 B。真实 A、B 的方差惩罚相同，均值差为2δ，故真实 regret=2δ；TV(ν,νhat)=δ。由于 K0=2465/2048<2，只有一次 K0δ 不足。该例不反驳完整矩形类的逐节点 greedy，因为类中没有可拼接的策略 (1,1)；它说明为何必须标注策略类和双倍因子。

当前真实 ν(W)有精确公式，本轮没有理由用预测 ν 取代它。此误差接口是可选的后继条件，不是宣称目前存在 ην 的实际估计。

## 7. 式(13)和目标不可见的信息限制

在同一组 S 中，actor 的完整可见表示字节、domain、合法 mask、固定模型参数与 tie 规则相同，确定 memoryless actor 必须选择相同动作 a。对每个 n∈S：

\[
V_n^*\ge\max_b L^{feas}_{n,b},\qquad
V_n^\pi\le Q^{opt}_{n,a}\le U^{opt}_{n,a}.
\]

因此 regret≥max(0,max_b Lfeas−Uopt)，对组取 max，再对动作取 min，正是式(13)。无需把下界对应的 continuation 与部署策略混成同一策略。

两种区间角色不可交换：

- Lfeas 必须来自某个完整可行 continuation 的自己的值下界。
- Uopt 必须覆盖动作 a 之后全部可行 continuation 的最优值。某个 selected policy 的上界只覆盖该策略，不能替代 Uopt。

如果已有 joint producer 只保存 selected child 自己的区间，则目前数据不足以计算该 D_S；必须另做真正的 optimal upper 递推并说明资源，或明确报告不可计算。原文已经正确保留这个边界。

来源合同确认 reset 的 physical/cache 回 origin，而 raw/output carry 来自 reset 前 parent；t、depth、entry 与累计物理时间并不清零。feature15 不自动包含完整 carry 和真实现金。因此源码允许不同历史被压缩为同一观察的结构可能性；还不能从这种可能性宣称当前实际已发现相反的最优动作或正 D_S。

信息限制需要按实际数据流解释：

1. π 的输入必须由当时可见信息生成。把事后选出的 owner、oracle 结果或 target 派生标签改名为 metadata，不使它变成可见信息。
2. 固定训练权重可以使用获授权的训练数据；这不能把同一 development 输入说成未见测试，也不能由“在线未读 target”推出样本外泛化。
3. 若 actor 增加 history、carry、额外状态或随机数，其策略类和碰撞组需要重建；式(13)不直接约束不同信息类。
4. 全图残差是对固定图的离线评价。它不授予部署时读取未来硬质量，也不证明真实世界 law 与该有限图相同。

原文关于两输入范围、真实可见状态、HIA 只提供明示算子/ABI/预算的限制是恰当的。既有 support2 或 selector 的资格不覆盖四原子风险与新 critic。

## 8. 可直接实施的下一有限目标

下一任务可以是一个固定 critic 的全图预测及残差保存协议，无需先宣称普遍充分的 encoder。最低完整接口如下：

| 顺序 | 固定输入/输出 | 必须核对的关系 |
|---|---|---|
| 1 | critic 权重 owner、版本、训练曝光、固定观察 ABI | 模型与可见信息类先于评价冻结 |
| 2 | 全图 VisibleDecisionState、合法 mask、预测 Q 原词 | 所有预测在读取评价 hard 表之前封存；来源不可由未来标签决定 |
| 3 | 实际 risk 内核及输入域 | 全域 G+，或每个 G0 预测 child 的合法域证明；probability 归一与 atom 对应 |
| 4 | 真实保存 law、child、费用、hard quality 的动作值区间 | 包含全部 controller/entry/emit/reset；不重用错误状态或费用点 |
| 5 | 每动作 ε、每节点 E、实际选择及 ζ | ε 覆盖整个区间与预测点的最大差；独立逆拓扑递推 |
| 6 | 部署策略自己的值、可选 optimal upper、碰撞组 | 不以 selected upper 代替 optimal upper；评价目标固定 |
| 7 | 在线选择记录 | 只有实际可见输入、合法 mask 和固定 critic；选择时不访问评价 target |

还可使用更紧的分离递推，避免无必要地用两次同一个最坏 E：

\[
B_n=\max_a\{\varepsilon_{n,a}+\gamma_a\max_j B_j\},\quad
P_n=\varepsilon_{n,\pi(n)}+\zeta_n+\gamma_{\pi(n)}\max_jP_j.
\]

直接归纳得 |V*−Vhat|≤B、|Vπ−Vhat|≤P，故 regret≤B+P；这只是保存关系的更细上界，不改变原命题。初始同 ν 后再用 G+ 的1-Lipschitz。

若某真实观察组已经取得正的 D_S，同时主张同一个确定 memoryless exact-greedy critic 在全图满足统一 ε，则必须有

\[
D_S\le\frac{172}{25}\varepsilon,
\qquad \varepsilon\ge\frac{25}{172}D_S.
\]

这提供可检验的能力边界：存在别名下界时，不能同时声称该观察类的全图残差可任意趋零。此式是两个条件命题的结合，本次没有计算任何实际 D_S 或训练误差。

## 9. 未决项和明确非结论

本审阅关闭的是所列条件理论的数学核对和两个需要明确的边界，不关闭实际 critic 实现、训练、held-out 评价、在线零 target 数据流或状态充分性。没有把固定 finite graph 的控制最优值改称 neural 参数全局最优，没有提供一般 QVI 收敛，也没有把 HIA 切换当作质量提升证明。

建议 root 在另版原稿中加入第5节分拆和第6节 value/regret 因子说明。原 99aa6e 文本和本报告保持独立；若原稿修订，本报告不自动声称新全文已审，后继可以只核精确改动与新完整 hash。

## 10. 冻结前收到的 v1r1：两项明确化已闭合

root 在独立目录保存了修订稿：

- 原路径：`/workspace/library-files/hepta_private_ci_29c21622_work/root_target_free_inference_bridge_v1r1/THEORY_ZH.md`。
- 完整长度：15,717 bytes。
- SHA256：`2c273b4289b8dbfd1c2d993ff5126e9f02b7b51c2bd932ad526fd036f4bb50de`。
- 本包逐字保全：`provenance/THEORY.v1r1.original.md`。
- 全部文字差分：`provenance/THEORY_v1_to_v1r1.patch`。

已经独立比较完整字节：root 新目录的 `PARENT_THEORY.original.md` 与本包 99aa6e 原稿逐字相同；v1r1 仅替换旧第172行并增加相邻公式/说明，原文其余部分全字节不变。所有新增文本和公式均已完整阅读。因此，本结论覆盖旧全文和新版本的全部差分，不依赖作者摘要。

核对结果：

1. 新式(12a)在真实 v 处拆解 law 差，再以全域 G+ 的1-Lipschitz处理任意预测值。只用 G0 时另需合法域依据，否则调用完整 G+ 或拒绝；正确关闭第5节条件。
2. 新段落明确 D+K0ην 为同策略 value 误差，预测初始目标选优的 regret 为2(D+K0ην)，实际优化误差另加；同时要求同策略类和全类有效界。完整矩形逐节点 greedy 的2D特例被独立列出，不推广到 shared-parameter 受限类；正确关闭第6节歧义。

两项修改没有改变固定原费用、实际 ν(W)、式(12)的系数、有限图、真实/预测 law 的角色或部署信息限制。未发现修订引入新的确定数学错误。所有实际 critic、训练、部署、HIA 实现与世界模型条件仍按第9节未闭合；本次没有新计算这些对象。
