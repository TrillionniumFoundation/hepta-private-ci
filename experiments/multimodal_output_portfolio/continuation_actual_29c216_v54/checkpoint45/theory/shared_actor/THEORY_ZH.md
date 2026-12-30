# 固定请求下的共享可见状态 actor：DS 的单调改进、有限损失界与实施门

## 0. 结论、身份与尚未完成的工作

本稿对冻结 DS 源 `bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758` 作源码对应的数学扩展，不修改 DS。完整读取的 18 件原文与 SHA256 在 `SOURCE_READSET.json`，各原字在 `readset/`。实际聚合以 `source/ds_value.py`、`saved/dsr_value.py` 及 `dependencies/joint3e/source/jw_law_risk.py` 为准；条件请求解释沿用已审 `ndu_root/context_conditioning_and_training_v1/THEORY_ZH.md`，不重新声明该文的原 main 实验为本次实际。

关键结论如下。

* DS 使用平滑方差风险，不是直接的 mean−β·standard-deviation。实际 flow 的风险导数为正，来自完整值盒的证明；不能用很小的 16 原子最小概率，宣称其对整个实数空间单调。
* 在同一真实状态、同一合法动作集合、固定 W/目标/费用/条件 law 下，使用**同一 policy 自己的所有孩子**，可证明逐节点改进传到初始固定 μ 风险。共享 actor 只有真正实现相应动作门，才继承此结论。
* 对 DS 当前稀疏两 flow/一 reset 图，若 Stop-only 节点的真实值精确、每个决策节点的改进亏损至多 ε，则一轮策略值下降至多 `13ε/5`；通用允许 root reset 的两 flow/一 reset 类为 `14ε/5`。若把终端 critic 残差也算作 ε，不可继续用这两个常数。
* 离线目标评分可以生成 teacher 和验证区间；目标、hard score、teacher Q、未来分支不得进入部署 actor。现有 DS `diagnostic` 只让 share 选择不读目标，其 Stop/reset 仍由离线 oracle 选择，不能作为已实现的 target-free policy。
* 本包给出有界、可执行但**未运行**的独立区间关系 gate。它检查完整规范化图的风险平方界、own/optimal 递归、actor margin 与有限损失；真实图来源、可见特征实现与实际 actor 前向仍是独立的前置准入，不能靠输入自述替代。

没有运行项目函数、模型、原 producer、原 reader、H、Git 或新训练。没有实际 actor 参数、实际收益或泛化结果。以下新推导只限固定有限 DS 动作类；不是连续份额、完整不受限 818 图或所有共享网络参数的全局最优定理。

## 1. 精确聚合公式与费用位置

对概率向量 p、孩子值 v，写

\[
m=p\cdot v,\qquad z=\sum_i p_i(v_i-m)^2,\qquad s=\sqrt{1+z/h},
\]
\[
G_{h,\beta}(p,v)=m-h\beta(s-1). \tag{1}
\]

`jw_law_risk.point` 恰好保存 m、z、s 的向外有理区间及式 (1)。源码没有把 σ=√z 乘 β 后直接相减。原始 binary64 概率先按固定 340-bit 联合 law 转为精确 Fraction；这里分析的是这些固定精确值对应的实数风险，不是硬 codec 或浮点程序的导数。

DS 的两个风险 ABI 为：

| 层 | 原子 | h | β | 额外系数 |
|---|---:|---:|---:|---:|
| 同一请求、同一当前 parent 的联合 flow | 16 | 1/4 | 1/2 | γ=1/α=4/5 |
| 两个完整请求的静态初始风险 | 2 | 1/2 | 1/4 | 1 |

这些 h 是风险 ABI 的常量，不等于一次 ActiveStep 的 `DURATION=1.0`，也不能擅自换成 16 个 q.step 的单 tick 步长。条件训练正文第7节另给的是外部期望目标；本稿保持 DS 实际的外部静态风险 (3)，没有把两者认作同一目标。

令 P=1/2000，d_s=P 当 remaining_flows>0，否则 0；e_s=P 当 entry 尚未付，否则 0。源码的净节点动作值是

\[
\begin{aligned}
B_{s,\mathrm{stop}}&=H_s-f_{\mathrm{emit}}-d_s,\\
B_{s,\mathrm{reset}}(v)&=v_{r(s)}-P-d_s,\\
B_{s,a}(v)&=\gamma\{G_{1/4,1/2}(p_s,(v_{s,a,i})_{i=1}^{16})-f_{\mathrm{flow}}\}-e_s-d_s.
\end{aligned} \tag{2}
\]

flow_fee 在 γ 内；entry、decision、reset 费不在 γ 内。reset 不消耗 flow，不另乘 γ；它消耗一个 reset fuel，保持已经支付的 entry、当前持久 raw/output 和累计 physical ticks。每个请求的 root 值最后再减一次已保存的 common-prefix `f_root`。固定外部请求权重为

\[
\mu=(1/2,1/2),\qquad J^\pi=G_{1/2,1/4}(\mu,(V^\pi_{0,root}-f_{0,root},V^\pi_{1,root}-f_{1,root})). \tag{3}
\]

源码还报告 feature-derived `parent_nu`，其两权重在 [3/8,5/8]；它是另列诊断，不代替 (3)，不能由 actor 更新来制造任务重权收益。本文主要目标始终为 (3)。原 nine static-pair、dynamic、diagnostic 比较和所有旧标签保留。

## 2. 风险导数、全实数域条件及精确反例

### 2.1 真实子节点权重

对固定 p、h>0、β≥0，(1) 在所有有限 v 上光滑，包括 z=0。直接微分得

\[
q_i:=\partial_{v_i}G=p_i\left(1-\frac{\beta(v_i-m)}s\right),\qquad \sum_iq_i=1. \tag{4}
\]

在概率单纯形的切向量 dp 上，可使用 gauge

\[
g_i=v_i-\frac{\beta(v_i-m)^2}{2s},\qquad d_pG=\sum_i g_i\,dp_i,quad \sum_i dp_i=0. \tag{5}
\]

这与源码 q/g 完全相同。h 没有从风险中消失：它在 s 中；若换成标准差表达式，(4) 的有效系数是

\[
b_{\mathrm{eff}}=\frac{\beta\sqrt z}{\sqrt{1+z/h}}<\beta\sqrt h.
\]

对未平滑的 `m−b√z`，z>0 时导数是 `p_i(1−b(v_i−m)/√z)`；z=0 通常不可微。不能把该模型的 b 直接替代 DS 的 β。

### 2.2 固定 p 上全实数空间单调的充要条件

只考虑 p_i>0 的支持。若仅一个正原子，G 等于该坐标，条件为空。若支持至少两个，G 在整个实数空间逐坐标单调，当且仅当

\[
\boxed{\beta\sqrt h\le\min_{0<p_i<1}\sqrt{\frac{p_i}{1-p_i}}.} \tag{6}
\]

**证明。** 对每个 i，把其他坐标按条件概率合并；平方分解或加权 Cauchy 给

\[
z\ge\frac{p_i}{1-p_i}(v_i-m)^2.
\]

故 `(v_i−m)/s < √h√((1−p_i)/p_i)` 对正差成立，(6) 推出所有 q_i≥0。零概率坐标恒不影响 G。反之，若某一 i 不满足 (6)，取 v_i=t，其他正支持坐标全为 0，并令 t→+∞。此时 `(v_i−m)/s→√h√((1−p_i)/p_i)`，所以充分大且有限的 t 使 q_i<0。连续性给提高这一坐标反而降低 G 的有限邻域。等号边界对任何有限 v 仍不产生负 q。□

对未平滑的 `m±b√z`，相应全域条件为 `b≤min√(p_i/(1−p_i))`，没有 h。两者都不能只凭 `Σq=1` 推出单调。

### 2.3 本例不能使用全域小概率门

四路固定 law 保证 p_min≥1171/268435456。flow 的 β²h=1/16，而

\[
\frac{1171}{268435456-1171}<\frac1{16}
\]

（等价于 19907<268435456），所以这一统一概率下界不足以通过 (6)。更强地，合法四边缘全为 1/2 时，`(++++)` 原子 p=51/1024；令其 v=16、其余 15 原子 v=0，得到

\[
m=51/64,\quad z=49623/4096,\quad s^2=50647/1024,
\quad [\beta(v_i-m)]^2=946729/16384>810352/16384=s^2.
\]

因此该原子的 q_i<0。这是固定四路 law 的**越盒**反例，不是一次 DS 实际端点。16 不在源码值盒内，故它不推翻下一节的 DS 合法域证明，但足以拒绝“任意实值 critic 都可直接喂给旧 G0”的说法。

外层固定 μ=(1/2,1/2) 的 β²h=1/32≤1，故它单独满足全域门；冻结 parent_nu 的 p_min≥3/8 也足够。但外层合法不修复内层越盒。

## 3. 不变值盒、严格单调与 sup 范数稳定性

设 K=[−1/16,1]，直径 D=17/16。对 v∈K^n，m 也在 K，s≥1，所以

\[
1-\beta D\le q_i/p_i\le1+\beta D. \tag{7}
\]

flow 给 `15/32≤q_i/p_i≤49/32`；initial 给 `47/64≤q_i/p_i≤81/64`。这是与 p_min 大小无关的整个 K 盒证明，不是只检查实际中心的导数。

对 K 内任意 v,w，沿两者线段积分 (4) 得

\[
\min_i(v_i-w_i)\le G(p,v)-G(p,w)\le\max_i(v_i-w_i),
\quad |G(p,v)-G(p,w)|\le\|v-w\|_\infty. \tag{8}
\]

G 代数上满足 cash-additivity：`G(p,v+c1)=G(p,v)+c`。式 (8) 的证明仅在线段内积分，因而没有偷偷把 `w±ε1` 移出 K。G 在 K 上内部性 `min v≤G≤max v` 也由 (8) 与常数向量得到。由 (2)，flow 的孩子误差系数是 γ=4/5，reset 为 1，Stop 为 0。

### 3.1 值盒不是通过剪裁真值获得

假设 H_s∈[0,1]，真实费用非负，现金 b_s∈[0,1/16]，合法性逐字遵守 `ds_budget.legal/successor`，并且所有 policy 的动作均合法。按 `remaining_flows+remaining_resets` 下降归纳，证明每个 own-policy 和有限类 optimal 值满足

\[
-b_s\le V_s\le1. \tag{9}
\]

Stop 由 `b_s≥d_s+f_emit` 直接成立。reset 的 child cash 为 `b'=b_s-d_s-P`，故 `V_child−P−d_s≥−b_s`。flow 的 child cash 为 `b'=b_s-d_s-f_flow-e_s`，所有 16 孩子共享这一现金；由已经归纳的孩子值及 G 内部性，

\[
B_{s,a}\ge-\gamma(b_s-d_s-e_s)-d_s-e_s
\ge-b_s,
\]

最后一步仅用 `d_s+e_s≤b_s`。各动作上端≤1；有限最大仍在同盒。root 初始 cash 是 `1/16−f_root`，最后减 root 费后两 row 仍在 K。该归纳先证明子值在盒，再应用 (7)，没有用未知父值或未知 θ 单调性循环论证。

源码 `intersect_box` 只将**已有外包区间**与独立证明的 K 相交，不改真实 V。未来 critic 若越盒，必须选择并记录：拒绝；或显式的新 prediction projection `hatV_K=Π_K(hatV)`。因为真实 V∈K，投影不增加预测 sup 误差，但它只改预测，不得裁掉真实奖励或失败数据。原 frozen ABI 不因此自动获得新的 projection 路径。

## 4. 同一完整当前状态与自己的孩子

数学状态 s 至少包含请求的可见条件、当前物理四数组、当前 persistent raw/output、重组 cache、同 W/origin、cash、entry_paid、remaining_flows、remaining_resets、physical_ticks 和足以决定原动作限制的历史。若用压缩特征 φ(s)，下面的逐状态结论只有在其对未来 law、奖励条件和可行动作足够，或另有明确 alias 误差时才能转给 φ。

`ds_transition.signals` 中现有 kernel actor 看到当前 head features、root encoded、depth/2 和参考剩余量 `(52−7−18depth)/52`。参考剩余量不是选中路径的 cash；这个旧 actor 也不自动含 reset fuel、entry 和 persistent output。它用于当前 law，不是本文待训练的 share/Stop/reset 控制器。reset 恢复物理根，却保持 raw/output 和资源历史，所以“相同 root 物理数组”不等于相同控制状态。

固定 W 后，有限图的每个合法 action、所有 16 子节点与目标 hard return均已存在；所有图边下降有限 rank。令 B_s,a 为 (2)，

\[
V_s^\pi=B_{s,\pi(s)}((V_j^\pi)_j),\qquad
V_s^*=\max_{a\in A_s}B_{s,a}((V_j^*)_j). \tag{10}
\]

V^* 是该固定有限、按状态独立可选动作类的上界。共享参数 actor 类是它的子集，不因网络共享就自动具有逐状态拼接闭合性。选中动作后以 V^* 孩子估算的 selected-Q 不是 V^π；源码 `one_class` 与独立 `dsr_value.verify` 已分别保存 own 与 optimal，两者不可替换。

Stop-only 节点的所有合法 policy 都取同一真实 Stop。cash 不足和稀疏历史限制会删去动作，但不可为了强迫继续而删除 Stop。将原稀疏类扩成全部 legal 818 图、连续 a∈Δ4、随机混合 action 或新 shared-W 均是新问题，不能直接继承当前 graph 的 all-options 证明。

## 5. 精确策略改进与风险加权优势恒等式

固定可行 baseline π 和另一个可行候选 ρ，定义对 **baseline own children** 的优势

\[
A_s= B_{s,\rho(s)}(V^\pi)-V_s^\pi. \tag{11}
\]

若所有 ρ 可达节点 A_s≥0，则按 rank 归纳 V_s^ρ≥V_s^π（从每个相关根出发）；若在全图都成立，则在全图改进。固定 μ 的 J 也不下降。共享 actor 可作为 ρ，只要它实际产生这些合法动作；不能先对每个状态任意选好动作，再无证据宣称一个共享网络可同时实现。

更精确地，写 D_s=V_s^ρ−V_s^π。沿 `V^π_child→V^ρ_child` 积分，得到

\[
D_s=A_s+\lambda_s\sum_j\bar q_{s,j}D_j, \tag{12}
\]

其中 flow 的 λ_s=γ，bar q 是沿线段 q 的平均；reset 的 λ_s=1、唯一 child 权重1；Stop 的后项为0。bar q_i≥15p_i/32，和为1。外层同样有

\[
J^\rho-J^\pi=\sum_{x=0}^1\bar r_xD_{x,root},
\quad\sum_x\bar r_x=1,\quad\bar r_x\ge47\mu_x/64. \tag{13}
\]

反复展开有限 DAG，(12) 是各优势沿候选 policy 路径、按 λ·bar q 相乘后的有限和。它不是以原 p 直接加权的普通期望优势，也不是根节点梯度内积的替代证明。

如果所有 A≥0，且某个候选可达节点有严格正优势 a，则初始增益严格正。该节点在 row x、路径上 f 次 flow 时，一个保守下界是

\[
\frac{47\mu_x}{64}\left(\prod_{e\text{ on path flow}}\frac38p_e\right)a>0. \tag{14}
\]

reset 权重为1。可以用实际 law 给更紧记录；用统一 p_min 的结果通常极小。一个不可达节点的正优势不保证根严格改进；若其他优势为负，也不能仅凭一个正节点用 (14)。

## 6. 可执行近似 actor/critic 门与累计损失

### 6.1 one-step 误差与 actor gap

设每个动作的预测分数 hatQ_s,a 满足真实 baseline own-Q 的区间/误差门

\[
L_{s,a}\le B_{s,a}(V^\pi)\le U_{s,a},\qquad
e_{s,a}=\max(|\hat Q_{s,a}-L_{s,a}|,|\hat Q_{s,a}-U_{s,a}|). \tag{15}
\]

若只知道 `||hatV−V^π||∞≤ε` 并使用精确同一 one-step operator，则 flow 的 e≤γε，reset 的 e≤ε，Stop 的 e=0；有模型、费用或数值误差时需加第8节项。定义实际 actor 的有限 action gap

\[
\eta_s=\max_{a\in A_s}\hat Q_{s,a}-\hat Q_{s,\rho(s)}\ge0. \tag{16}
\]

η 可以从完整保存的预测分数和实际 chosen action直接核；它不是 logits 的最大差，也不是训练 loss。因为 baseline action在合法集合中，

\[
A_s\ge-(e_{s,\rho(s)}+e_{s,\pi(s)}+\eta_s). \tag{17}
\]

更有用的直接安全门是

\[
L_{s,\rho(s)}\ge \overline V_s^\pi, \tag{18}
\]

或预测 margin≥`e_rho+e_pi`。只靠平均平方 critic loss 不能推出 (15) 的全状态界。区间重叠时 (18) 是 unknown，不得把选中 interval upper 当作 baseline optimal upper。

### 6.2 非下降不足时的精确可计算亏损递推

令 ζ_s≥max(0,−A_s)，例如

\[
\zeta_s=\max(0,\overline V_s^\pi-L_{s,\rho(s)}), \tag{19}
\]

并在 Stop-only 节点使用其两 policy 同一动作的精确事实 ζ_s=0。定义

\[
E_s=\zeta_s+\lambda_s\max_{j\in\mathrm{children}(s,\rho(s))}E_j, \tag{20}
\]

空孩子最大值为0。由 (8)、(11) 和 rank 归纳，`V_s^ρ≥V_s^π−E_s`，固定 μ 下 `J^ρ≥J^π−max_x E_x,root`。ζ 可以按每状态区间不同，(20) 不需要运行新 forward。

对统一 ζ≤ε、Stop-only ζ=0，DS 最长决策路径是

`root flow → first-atom decision/reset → post-reset decision/flow → terminal Stop`。

三项决策权重为 `1,γ,γ`，所以

\[
\boxed{J^\rho\ge J^\pi-\frac{13}{5}\varepsilon.} \tag{21}
\]

通用两 flow/一 reset 类若允许 root reset，最大三项是 `1,1,γ`，给14/5。DS 的最大局部 error 可以用 `(e_rho+e_pi+η)`，粗界为 `13(2e+η)/5`，逐节点使用 (20) 更紧。

若 Stop-only 的 critic/终端残差也按统一 ε 计入，则最长路径另有 γ²ε；相应通用全节点残差常数分别为 DS `81/25` 与允许 root reset 的 `86/25`，不是13/5或14/5。若终端误差与决策误差不同，直接用 (20) 保留其实际折扣；不要一概假设所有路径都运行两次 flow。

### 6.3 有限类 regret，需要 optimal 的孩子或完整 Bellman residual

若 (15) 改为对 V^* own optimal recursion 的 action-Q 保证，则局部最优缺口

\[
\Delta_s=\max_a B_{s,a}(V^*)-B_{s,\rho(s)}(V^*)
\le e_{s,\rho(s)}+\max_a e_{s,a}+\eta_s. \tag{22}
\]

令 R_s=Δ_s+λ_s max_child R_child，则 `0≤V_s^*−V_s^ρ≤R_s`，初始 regret≤max row R。以 (21) 的条件代入可得 `13(2e+η)/5`。这要求相对于真正有限类 V^* 的误差，不能由 V^π critic 直接冒认。

另一条实际可用路线是不知道 V^*，只用 baseline own V^π 的**全部**动作残差

\[
\delta_s=\max_a B_{s,a}(V^\pi)-V_s^\pi\ge0.
\]

上界可用 `max_a U_s,a−lower(V_s^π)`，Stop-only 精确置0。令

\[
F_s=\delta_s+\max_a\lambda_{s,a}\max_{j\in children(s,a)}F_j. \tag{23}
\]

则 V^*−V^π≤F。全部动作的 children 缺失时不能计算完整 δ。完整 upper/own lower 直接给 `upper(J^*)−lower(J^ρ)`，无需把所选策略 upper 冒称最优 upper。source 的 overlapping-interval 选择规则不自动证明 chosen action 真 argmax。

### 6.4 保留实际 p 的更紧误差传递，无须新增风险求值

式 (20)、(23) 的 max-child 是容易核的统一界。已知真实 p 时，可以改用有限单纯形线性上界

\[
\Psi_p(E)=\max\left\{\sum_i w_iE_i:\sum_iw_i=1,
\;15p_i/32\le w_i\le49p_i/32\right\}. \tag{26}
\]

因为实际线段平均 bar q 必在此集合，flow 误差可用 γΨ_p(E)，reset仍是唯一child误差。Ψ非负、单调，且不超过max E；所以原递推的归纳证明不变。这个小线性问题可完全有理地求：先填各下界，剩余质量按 E_i 降序填到各上界；若较小E获得可移动质量而较大E尚有容量，交换会增加目标，故该算法最优。只需16项排序和加减比较，不调用 G 或sqrt。

初始两个固定μ权重同理属于 `[47/128,81/128]`，其精确误差上界为

\[
\Psi_\mu(E_0,E_1)=\frac{81}{128}\max(E_0,E_1)
                     +\frac{47}{128}\min(E_0,E_1). \tag{27}
\]

当前DS root只有first atoms0、15可有后续选择；其他root children为Stop-only，改进/策略regret残差为0。设p_B=p_0+p_15，则统一决策亏损ε的root系数还能界为

\[
1+\frac85\min\left\{\frac{49p_B}{32},
                   1-\frac{15(1-p_B)}{32}\right\}\le\frac{13}{5}. \tag{28}
\]

这是已声明图上的保守更紧式：两种root动作中，Stop无后继；flow后每个可继续节点至多两个单位权重的决策残差。它不拿原p冒充risk cotangent，也不把某次实际p数值当全域参数事实。独立gate实现 (26)、(27)，统一13/5仅作为解释性兜底；本包未运行这些计算。

## 7. 区间验收的具体顺序

独立 gate 的输入必须先由完整 DS physical/codec/retention saved reader 与 root 原件审阅建立：固定 MF、两个完整 row、每个合法 action、所有 children、law、hard return、费用、原 normal/process/receipt/source-before-after。这个来源条件与数学关系不同；一个写了 `passed:true` 的摘录不是其替代。

之后对 baseline、candidate、all-options 三张表分别按 rank：

1. 每个 flow 的 lower-children、upper-children 各带保存的 sqrt 区间；独立以 pairwise variance `Σ_{i<j}p_i p_j(v_i−v_j)²` 核平方包含，不调用 sqrt/isqrt/模型。
2. 按原费用位置和72-bit outward-grid重复区间算术，再核选中 policy 的**自己的**孩子。all-options 表的上下端分别取全部合法 Q 的最大。
3. 初始两 row 减 root fee，再用固定 μ 的同一风险 ABI；baseline/candidate/optimal 不混用 law 或 row。
4. 保存每个实际 actor choice、预测 Q、完整可见 feature 字节与 feature/model identity。相同 feature+合法mask 的确定性 actor 不能输出不同 action。这个一致性检查不证明 feature 未包含 target，也不证明模型前向；两者必须另有源码/实际读回。
5. 给出 (18)、(19)–(23) 的逐节点记录，以及 candidate-own lower 与 baseline-own upper、all-options optimal upper 的直接差。非负安全门、严格增益和未知重叠分开报告。

`source/VERIFY_ACTOR_INTERVALS.py` 实现上述数学核心；其输出明确 `physical_source_admission_established_here=false`、`target_free_model_execution_qualified_here=false`。它不是完整 DS reader、训练器或参数更新器，也不会以自己的数值关系 PASS 代 root 真实准入。所有 future actual 槽均为空。

## 8. 近似 law、费用和状态预测的误差不得遗漏

在 K 上，概率方向 (5) 的 span 不超过

\[
K_\beta=D+\beta D^2/2.
\]

对 normalized p,p'，沿概率线段积分并使用切向总和0，

\[
|G(p,v)-G(p',v)|\le K_\beta\,\operatorname{TV}(p,p'). \tag{24}
\]

flow 为 K_F=1377/1024，initial 为 K_I=2465/2048。证明不把 TV 错写成未除2的 l1，也不把跨请求初始风险系数当 flow 系数。若孩子值误差ε、law TV误差τ、flow费误差δ_f、entry/decision误差δ_e,δ_d，则对应 flow Q 误差可取

\[
e_{s,a}\le\frac45(\varepsilon+1377\tau/1024+\delta_f)+\delta_e+\delta_d+\delta_{\mathrm{arith}}. \tag{25}
\]

reset 和 Stop 按 (2) 逐项加自己的费用/奖励误差。若 predictor 还预测了错误 parent、budget、mask 或离散孩子身份，不可仅把这个错误塞入连续范数 ε；首先需要同一状态/动作/孩子对应或明确的近似模型耦合假设。hard argmax、codec、branch eligibility 变动可以不连续。

固定 μ 下初始没有请求 law 误差项。若另报 parent_nu 诊断变化，最多使用 K_I·TV 的独立敏感性，不得将其称为固定 μ 下游控制增益。更新 encoder/W 后所有状态、law、hard奖励与旧图都可能改变，本稿固定 W 的读取不提供跨 W 误差资格。

## 9. 信息约束与共享参数是实际 blocker

### 9.1 明确可见信息

训练可使用 sealed 终端目标来计算 H_s、完整 teacher Q、critic 回归标签和离线验收。部署 actor 的输入只能是当前可观测请求/缺失mask、已生成内容、当前物理/latent/cache、公示的预算/时钟/entry/reset/history，及已声明的持久 output 信息。目标正文、hard quality、teacher action/Q、未来 atom/未来生成结果、评价器的 target-derived seal/tag 不可作为预测输入。

记录 owner/request/source 身份用于证据联接，不等于允许把不可见目标身份作为网络特征。仅两个固定请求上的可见 request ID 记忆可通过有限图拟合，但不得声称泛化。理论的 full-information oracle 若在同一可见状态下依赖未知 target，就不是可部署策略；正确线上问题应使用给定可见信息的条件奖励/信念状态，或明确限制比较类。

### 9.2 alias 下界

若两个可达状态有相同 actor 可见 feature 和合法mask，而全信息最优 actions a,b 不同，且各自相对其他所有 actions 的 optimal-Q gap 至少 δ>0，则任意确定性 memoryless 共享 actor 至少在一处有局部 regret≥δ。因为它在同一输入必须输出同一个 action；(12) 应用于 `V*−Vρ`，所有局部 optimal gaps 非负，给该错选状态到初始的正权重下界（形式同 (14)）。

这要求真正 feasible own lower 与所有替代 actions optimal upper 的严格分离。selected-own upper 不是 optimal upper；区间重叠不能构造该下界。若两个状态没有都可达于所比较策略，或 alias 的合法mask不同而mask本身可见，必须重新论证。

原离线 dynamic oracle 还可能已经接近该有限类最优。训练 target-free actor 的自然验收是相对它的有限 regret 上界，而不是要求新 actor 必须严格战胜这个全信息 oracle。策略改进实验应另有一个真正可部署的 baseline（例如全 Stop，或已冻结的可见状态控制器）。旧 static/diagnostic 类中的 oracle Stop/reset 也不自动成为可部署 baseline；不能在推理遇到不确定时回退到不可见的 oracle。

恢复物理根而保留输出的 reset 是一个明确需要检查的 alias 来源：只看 physical State 的 actor 可能无法辨识不同累计输出。这里只指出源码允许这种区分；没有运行 DS actual，也没有伪造该轮已出现严格 alias gap。

随机 actor 也不能简单套“凸组合两个 deterministic V”的说法。随机选 action 若成为 NDU 下一层 law，会形成另一个联合概率/风险模型。本文最小协议先用确定性 masked actor，不引入未声明随机化目标。

### 9.3 共享参数不产生矩形策略类

有限 Bellman optimum V* 允许每个状态独立选动作。网络参数 φ 将这些选择耦合；可能存在相互冲突的标签、不可分特征或容量限制。必须测量实际 η 和每节点门，不能把单个网络训练 loss 小解释为 η=0。逐状态贪心更新若无法由同一个 φ 实现，只是 teacher，不是一个可执行 policy improvement step。

## 10. 训练路线与合法梯度范围

最小可靠路线先固定 W、固定实际 DS 图与 μ，只训练一个新的可见状态 actor 和其 critic。离线 teacher 可用完整表；actor 的 Stop/reset/share 均由同一可见预测器确定。固定 optimizer、步数、两候选 step/seed，保存所有未通过区间门的参数；不删不利候选。每次候选用完整自己的策略孩子重新做 saved-value 算术与 gate，严格 own 改善才称接受，其余 HOLD。

这是可检验的有限离线 actor 拟合/政策改进，尚非大模型训练。交叉熵拟合 teacher、回归 Q 或 softmax surrogate 的梯度，不等于原 hard deterministic policy 的 NDU 梯度：在固定状态集、离散 argmax 不换动作的开邻域，实际 policy 值可以局部常数；在切换面不光滑。

如果未来另立光滑控制/primitive profile，并对状态、law、奖励、合法域与实际 VJP 全部资格化，在固定 policy 结构下才能用

\[
dV_s= d r_s+\lambda_s\left(\sum_i q_{s,i}\,dV_i+\sum_i g_{s,i}\,dp_{s,i}\right)
\]

并补费用、γ或state-control自身的导数。初始 fixed μ 只传 `Σ r_x dV_x`，没有学习 μ 的梯度；flow 的 q 前必须乘4/5，reset传1。DS 当前 `JOINT_REVERSE_ALLOWED=False`、`WEIGHT_PROPOSALS_ALLOWED=False`，因此以上不是当前已实现反向图。critic 值误差界也不自动给 critic 梯度/VJP 误差界。

## 11. 最小有限实验合同与预算

完整未来步骤在 `EXPERIMENT_PROTOCOL_ZH.md` 与 `FUTURE_CONTRACT.json`。分三道独立门：

1. **保存图资格**：真正成功的冻结 DS producer + 独立 reader + 全原件/root准入；当前本包没有这些新 actual。最大2×211节点；每 row 最多211 Stop、13 flow、2 reset，合计每 row226 actions，两 row452。
2. **可见特征/actor资格**：新 feature allowlist、完整 current/carry/resource连接、固定参数前向、同输入确定性、所有合法mask与非法输入测试。全图每 row仅5个可能非trivial决策父节点，最多10个；其余仍逐一保留 Stop-only。现有 kernel actor不能冒认新控制actor。
3. **有限训练和独立区间验收**：预注册最多16更新，每更新最多2个候选（总32），每候选最多一份完整 gate input；包括固定 equal-share、最佳 static、可见 diagnostic、新 actor、显式错删carry/目标不可见性负控。所有失败/HOLD保留。原 DS forward/native/codec0新调用；新 actor训练/前向和新有理risk核次数必须如实另记，不能写“0科学”。

单次数学 gate 最多三套值表、78个flow enclosures、3个initial enclosures，162个平方风险点；每点最多120个 pairwise variance项。它不求新根、不调用 isqrt，不改变输入 witness。已有的原 witness 可逐字复用；但原 DS 只为选中 own action 保存其 own-risk，新 actor 自己的递归以及 baseline 的其他动作通常需要**新的有限有理平方根包围生成器**，不能谎称都已经存在。该生成器、规范化提取器和实际 actor 尚未实现/运行；未来应另封 source，明确最多162个 witness 点、调用计数和 root 准入。这里实现的是独立 verifier，不是伪造未来 witness。工作/存储硬帽用于失败保全，不能承诺任何整数输入都在时限内完成。

真实 feature 维数、模型参数、训练实现、source/normal 和实际来源仍需新源码冻结。现在未填任何实际模型或训练结果。执行只由 root 在完整源审后安排，本包没有 H normal dispatch。

## 12. 必须保留的负控与结论边界

* 越盒 critic 例：第2.3节的合法 p、v_i=16。应拒绝旧正盒 ABI；不能悄悄把它当合法 DS。
* 少乘 γ、把 reset 也折扣、把 entry费放入 γ、用reference clock当cash、reset时丢输出：均应被源/区间/可见状态门拒绝。
* 只核 selected action 或把 own upper当optimal upper：不得输出全类 regret。
* 用 baseline的孩子评价 candidate、用 optimal孩子评价 selectedown：应在独立 own recursion中失败。
* 只凭 baseline正梯度、平均criticloss、observed endpoint gain、局部凹性或三share结果，均不能推出共享参数全局最优、连续份额最优或新请求泛化。
* 允许训练读目标，并不允许推理读取。即使完整有限图 actor门通过，也须写清仅该固定请求集、模型、合法动作和声明信息类。

本包的新价值是把“离线动态控制优于静态”继续推进为一个有数学条件、可验证亏损、明确推理信息集和独立验收路线的共享 actor 问题。是否真的训练成功，仍等待未来完整实现与实际证据。
