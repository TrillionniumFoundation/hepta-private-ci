# EP11：训练损失、实际决策与全局递归效用的有界接合

版本：source-only 命题与接口 v1，尚未选择新训练候选。没有新增 teacher、fit、gradient、rollout、encoder、模型、H 或宿主执行；仅对已读缓存作符号分析，没有写普通 ref。本文不是已冻结候选的改动，也不是新的数值结果。它以现有 common-clock 图/teacher/训练目标和有限步证明为前件；后验实际只看过获准的 MF 与 POST 两件，不能代替全部十件原件验收。

## 1. 保持同一个控制问题

状态 s 指完整允许公开的 history/observable cell、程序 phase、held P、已付费用与余额，不等于 800 维特征 x。K(s) 是冻结 selector 的公开 key（本接口为 exact800Q24＋legal4；legal 已在 x[793:797] 编码），x(s) 是其中的数值特征。相同 K 必须采取相同动作；两个不同的真实 observable cell 即便 K 相同，也不能被当成同一真实条件分布。训练中的 feature alias 是表示限制，不能通过隐藏 world 的动作选择消除。

保持同一根 law μ、同一服务核 p、两次 prefix 在内的完整十一段服务钟、原 terminal assessment、所有 readout/critic/Emit 和失败费用。held-P 是原程序中由已付 history 更新的公开状态；外部任务偏好/评价参数固定，不允许训练 θ 把评价标尺自行改大。当前有限 FIT64 的 cheap 错误资本是 (10,11)/64，仅是这个已公开经验 law 的预算。它不是未知自然总体的已证明风险上界。固定 charged LR 与无 query 的 cheap 程序分开：前者可以是同一 paid 图内的参考，后者只能在完整程序起点合同中按其真实费用比较。

允许的 policy 必须是完整可执行程序：同 key 一致，物理预算/付费状态对全部结构分支成立（包括零质量分支），失败不删行。仿射参数类通常不闭于逐节点拼接，因此 Bellman 表的最优值不自动等于该参数类的可达最优值。下文的标量 Bellman teacher V* 至少是这个同图逐节点放松的上界；若另证明完整公开程序可拼接，它才是相应标量程序类的最优值。任何情形均不把它称两风险约束最优值。

## 2. 服务必须先条件平均，再作递归 flow

在声明的盒 [-4,0] 内，一段服务的算子是
\[
 B_s(v)=F_{E_s}\!\left(\sum_c p_{sc}v_c\right),\qquad
 F_E(y)=\frac{4Ey}{4+(1-E)y}.
\]
E 来自同一 held-P 服务时长与原 driver。不得改为 \(\sum pF_E(v)\)。例如两个等质量 child 值 -4、0 时，后者为 -2，前者为 \(-4E/(1+E)\)，E>1 时不同。这个差别不是离散舍入误差。

对同一服务的两个 child 表 v,w，令 m_v=Σpv、m_w=Σpw，则精确割线
\[
 F_E(m_v)-F_E(m_w)=k_s(v,w)\sum_c p_{sc}(v_c-w_c),
 \quad
 k_s=\frac{16E}{[4+(1-E)m_v][4+(1-E)m_w]}>0.
\]
m_v=m_w 时仍可用同一公式（它是导数）。这是条件均值之间的割线，不是逐 world 单独取导数。相同服务参数、同一 p 和同一完整值盒是必要前件。

在本固定 profile 的完整服务时钟上，沿任何许可路径的割线乘积处于 [C_-,C_+]，原有限步证明给出保守 \(C_-=1/3,C_+=3\)。新方案如改变 driver/时间/服务/值盒，必须重新证明这些常数；不能因为本次后验 secant 很小就把它当新 policy 的统一上界。

## 3. 实际 policy 的 regret 是按其路径运输的局部损失

令 Q*(s,a) 是执行原动作 a 后接该标量 teacher 的完整值，包括该动作真实付费与服务，令
\[
 r_\pi(s)=V^*(s)-Q^*(s,\pi(K(s)))\ge0 .
\]
选择节点有 \(D_\pi(s)=r_\pi(s)+D_\pi(child_\pi)\)；服务节点有
\(D_\pi(s)=k_s(V^*,V^\pi)\sum_c p_{sc}D_\pi(c)\)。
从相同 root μ 沿完整图展开：
\[
 V^*_{\rm root}-V^\pi_{\rm root}
 =\sum_{\text{choice }s}\omega_\pi(s)r_\pi(s).
 \tag{1}
\]
若有合流，所有入边的权重相加；重复公开 cell 的计数按真实图键，不能按 feature bucket 任意合并。两 prefix 的服务因子必须保留。证明是有穷 DAG 的逆序代入；没有新增随机样本假设。

令 dπ(s) 是相同 candidate 路径的普通到达概率，则
\[
 C_-d_\pi(s)\le\omega_\pi(s)\le C_+d_\pi(s). \tag{2}
\]
风险采用 dπ 与 p，不采用 ωπ 或 k。标量 regret 小不意味着两个输出的错误率都不增加。

### 3.1 哪些权重可冻结

- 当前 \(\omega_\pi\) 同时依赖候选路径及候选 continuation 值；当前 dπ 也依赖 policy。将旧 policy 的零权重路径永久删除，不能对新 policy 保证。
- teacher 最优路径的 occupancy 同样不够。一个根节点有 A/B 两分支，teacher 只走 A，而待学策略误走 B；B 上没有训练权重仍可有全部后续 regret。这是支持缺失，不是调大同一已见路径权重能解决的问题。
- 可冻结的是一个对候选完整类统一成立的结构 domination \(d_\pi(s)\le c\nu(s)\)，以及全盒 C_+。须预先覆盖所有可达 cell 的全部合法动作和相同 key 的约束。若 ν(s)=0 而某许可 policy 可达 s，保证立即失效。
- 若仅为当前 candidate 作后验归因，可用它的已保存 d/ω；这不能回溯变成下一次训练的全类保证。
- 若数据允许预先冻结“与参考 policy 仅在指定 keys 改变”的有限类，可以重新证明更小的 domination 常数；不能在看 cal 后删去带来较大误差的分支。

当前五组 history 共 320 行、每组 64 world，完整 cell 支持数 M_s 给 ν(s)=M_s/320、dπ(s)≤M_s/64=5ν(s)、Σ_s dπ(s)≤3。因此最粗的 \(\bar\omega_s=15\nu(s)\) 归一后就是原权重。仅把旧 objective 改名为“可达加权 MSE”并没有新方法。

在固定 \(\bar\omega\)、Σβ=1 并比较同一个已声明误差预算 A 的条件下，Cauchy 给
\(\sum_s\bar\omega_s^2/\beta_s\ge(\sum_s\bar\omega_s)^2\)，等号在 β∝barω。因此最粗 domination 对这个界的系数仍选择原 ν。该结论不比较不同 β 下实际能训练出的误差，也不声称原 ν 对真实效用的训练全局最优。要获得实质新信息，需更小的预定可达类/整盒界、动作差目标或完整实现证书。

## 4. 从本次真正的 score/clip/Q24 读出到局部 regret

令 \(\bar q_{sa}=64 f_{\theta,a}(x_s)\) 是未裁剪实仿射效用；部署实际使用
\(c_{sa}=\operatorname{clip}(\bar q_{sa},-4,4)\)、
\(\widehat q_{sa}=c_{sa}+\xi_{sa}\)，后者来自原 typed/Q24 路径。
设真实 teacher 值 Q*、拟合的已冻结 dyadic 目标 Y 满足
\(|64Y_{sa}-Q^*_{sa}|\le\varepsilon_{sa}\)。
记 \(e_{sa}=f_{\theta,a}-Y_{sa}\)，
\(C_s=\sum_{a\in A_s}(e_{sa}-\bar e_s)^2\)，
\(d^{clip}_{sa}=c_{sa}-\bar q_{sa}\)，
\(\alpha_s=\max_{a\in A_s}\widehat q_{sa}-\widehat q_{s,\pi_s}\ge0\)。
则
\[
 r_\pi(s)\le64\sqrt{2C_s}
 +\operatorname{range}_{A_s}(64Y-Q^*)
 +\operatorname{range}_{A_s}(d^{clip})
 +\operatorname{range}_{A_s}(\xi)+\alpha_s. \tag{3}
\]
证明：比较真实最优动作与实际选中动作，加减实际分数；实际分数差最多 α；中心化误差 range≤√(2C)。所有 range 单位是原效用，不再多除或多乘64。α=0只在实际 selector 选一个合法最大值时成立；精确 tie 规则仍需保留：当前 selector 的任何 legal top tie 都回 slot3，即使 slot3 不在该 top 集中，故不能一概置 α=0。

所以对任何统一上界 \(\bar\omega_s\ge\omega_\pi(s)\)、训练权重 β_s>0，
\[
 D_\pi\le64\sqrt{\,2(\sum_s\beta_s C_s)
                         (\sum_s\bar\omega_s^2/\beta_s)}
              +\sum_s\bar\omega_s b_s, \tag{4}
\]
其中 b 是式(3)余项。仅对当前已知 graph 的结构界，亦有原更紧形式
\[
 D_\pi\le192\sqrt{30D_Y}+3\sum_s d_\pi(s)b_s . \tag{5}
\]
这里明确取 \(D_Y=\sum_s\nu(s)C_s\)，是用于此界的 centered 数据误差，不是 normal-equation residual、FW gap 或 optimization gap。已缓存原 affine_coupled_objective.exact_value_gradient 的目标（N=320、κ=1/4、无1/2、bias不罚）为
\[
 F_Y(\theta)=\frac1{320}\sum_i\left[
 \sum_{a\in A_i}(e_{ia}-\bar e_i)^2+\kappa\,k_i\bar e_i^2
 \right]+\frac{\|W\|_F^2}{1024},\qquad k_i=|A_i|. \tag{5a}
\]
同一行括号也等于
\((1/k_i)\sum_{a<b}(e_{ia}-e_{ib})^2+
(\kappa/k_i)(\sum_a e_{ia})^2\)。
因此 \(D_Y\le F_Y\)，前提是分组 \(\nu=M_s/320\) 只合并原 teacher、mask 与目标完全相同的行；只因800维feature+mask相同就先平均不同Y，会改变原目标与误差。F没有减最优常数，ridge与公共值锚非负。若使用保存F数值代入，须有对同一个θ、同一F64目标Y的认证上界，不能把浮点近似值无向当上界。优化gap \(F_Y-F_Y^*\) 单独不能上界 \(D_Y\)；utility单位的误差另需乘4096。本最小接口保留原 κ 公共值锚和 ridge。若这些分数仍被当作 continuation value critic，非线性递归 flow 需要值水平，纯排名对共同平移不识别；若另定义纯 actor 分类器，排序可以决定动作，但不能同时宣称其值已识别。四列目标的精确 F64 中点转换误差、clip与量化误差、近似 selector 差分别保留。

## 5. 与局部决策损失直接相接的固定 surrogate

这一节只给可核的候选接口，不选择新权重、步长或训练轮数。所有目标、reference 动作和训练权重必须在训练分区内冻结，不用 cal 的误差反复选它们。

已知同一 teacher 的有向区间 \(Q^-_{sa}\le Q^*_{sa}\le Q^+_{sa}\)。为每个 cell 固定一个合法 reference 动作 b_s，定义
\[
 c_{sa}=\frac{\max_{b\in A_s}Q^+_{sb}-Q^-_{sa}}{64}\ge0,\quad
 h_{sa}(\theta)=[f_{\theta,a}(x_s)-f_{\theta,b_s}(x_s)+c_{sa}]_+,
 \quad H_s^2=\sum_{a\in A_s}h_{sa}^2. \tag{6}
\]
reference 自身的常数项不能偷偷删去；它记录 reference 可能非最优及区间宽度。shared key 的动作规则仍完全一致。若 reference 表不能由同 key 的一个动作实现，必须先固定一致的 b，不能按隐藏 world 选择 reference。

由 \(r_\pi(s)\le64c_{s,\pi_s}\) 及 \([z]_+\ge z\)，
\[
 r_\pi(s)\le64\sqrt{H_s^2}
 +\operatorname{range}(d^{clip}_s)+\operatorname{range}(\xi_s)+\alpha_s. \tag{7}
\]
证明：\(c_\pi\le h_\pi+f_b-f_\pi\)，实际 selector 的差式给
\(64(f_b-f_\pi)\le d^{clip}_\pi-d^{clip}_b+\xi_\pi-\xi_b+\alpha\)；
再用 \(h_\pi\le\sqrt{H_s^2}\)。没有把训练分数最大值当成已执行 typed 分数最大值。

对统一 \(\bar\omega\) 和固定 \(\beta_s>0\)，式(4)第一项可替成
\[
 64\sqrt{(\sum_s\beta_s H_s^2)(\sum_s\bar\omega_s^2/\beta_s)}. \tag{8}
\]
这是控制分类决策损失的上界，不是实际效用单调增加定理。阈值、平局、clip 和量化的真实误差仍要进入余项。

四列仿射参数上，\(\sum_s\beta_sH_s^2\) 为凸、连续可微的分段二次函数。令 z_s 为含截距的实际特征，梯度 Lipschitz 常数可保守取
\(4\sum_s\beta_s(|A_s|-1)\|z_s\|^2\)；reference 常数项梯度为0。证明：每个非 reference 项的梯度方向在两列分别为 z 与 −z，平方范数为 \(2\|z\|^2\)，正部平方的二阶上界为该方向外积的2倍，求和即可。

此项耦合四列，不能直接沿用旧 objective 的梯度、步长、L、每轮算术计数或旧201个 objective 的资格。若正式选择，应与原值锚／ridge 一起冻结完整 objective、梯度、约束投影和全目标非增验收；本稿没有改原候选。

整体损失下降不保证 selector 改善。一个符号反例是 Q=(0,−ε)，旧分数 (c,c−ε) 选对，新分数 (−η,0) 选错；取 ε>η>0 且 \(2c^2>\eta^2+\epsilon^2\)，后者的普通平方误差更小但效用少 ε。参数可选在同一有限分数盒内。这不是本次数据的新数值结果。

## 6. 从风险可行的完整 reference 获得有符号改善界

标量 teacher 可能不满足两风险，也可能不在原参数类。更直接的下一接口是先从同图受约束 oracle 得到一个完整、公开 key 一致、真实计费、两风险可行的 \(\pi_0\)，并保留其 value interval 和全图风险证书。若只得到 work_limit 的 upper 而没有完整可行 lower/witness，不得假造这个 reference。

需要在候选可能到达的所有历史上定义 \(\pi_0\) 的合法 continuation，不能只保存它原路径上的值。off-path 值指在同一已指定 controlled history/action 联合核上从该历史改用 reference 后缀；不能对 reference 本身零概率的历史任意捏造统计条件分布。令
\[
 A_0(s,a)=Q^{\pi_0}(s,a)-V^{\pi_0}(s).
\]
沿当前图，zero-clock choice 边本身按原 child 继续，费用仍在原服务／终端节点。此时
\[
 V^\sigma(s)-V^{\pi_0}(s)
 =A_0(s,\sigma_s)+[V^\sigma(child_\sigma)-V^{\pi_0}(child_\sigma)].
\]
服务节点按同一 p 的均值差取正割线。因此
\[
 V^\sigma_{\rm root}-V^{\pi_0}_{\rm root}
 =\sum_s\omega^{\sigma,\pi_0}(s)A_0(s,\sigma_s). \tag{9}
\]
若未来加入非恒等边界 J，必须把它的完整差和乘子加入运输，不能继续套当前 identity-choice 式。

这里的 off-path extension 是同一冻结 DAG/条件分支核上的分析 potential，不要求“先走σ再切π0”的拼接程序仍属于原共享key参数类。它必须在合法物理状态域定义，并与同一 terminal assessment、EP11起点相接；不能用π0下零概率历史的未经定义条件期望代替。

若把已选 bindings 本身加入状态并据此收紧合法菜单，π0的动作可能不再允许。此时须给兼容 continuation，或使用任意有效域 potential h 并完整保留其残差。对后一种情况，设
\(\eta_s=B_{s,\sigma}(h_{\rm child})-h_s\)，terminal \(\eta_t=G_t-h_t\)，同盒割线递推给
\[
 V^\sigma_{\rm root}-V^{\pi_0}_{\rm root}
 =(h_{\rm root}-V^{\pi_0}_{\rm root})
 +\sum_{\rm nonterminal\ s}\omega_\sigma^h(s)\eta_s
 +\sum_{\rm terminal\ t}\omega_\sigma^h(t)\eta_t . \tag{9a}
\]
证明同样是逐节点加减 \(B(h)\) 后逆序展开。服务节点 residual、根差和 terminal residual 都不能被默认为0。只有原reference extension确实满足相应Bellman与terminal等式时，才退化为式(9)的choice-only advantage；否则不得继续把任意h称作π0 continuation value。最终σ本身始终须满足原全局key一致与风险/资源条件，分析potential不授予免费换策略。


符号可以正或负，普通概率 dσ 沿候选路径。若 \(\ell_s\le A_0(s,\sigma_s)\)，例如使用同一 reference 的已认证 \(Q^-_{\pi_0}-V^+_{\pi_0}\)，统一乘积界给
\[
 V^\sigma_{\rm root}-V^{\pi_0}_{\rm root}
 \ge \tfrac13\sum_s d_\sigma(s)\ell_s^+
       -3\sum_s d_\sigma(s)\ell_s^- ,
 \quad \ell^+=\max(\ell,0),\ \ell^-=\max(-\ell,0). \tag{10}
\]
负项必须用运输上界；把正项也乘3然后称下界是错误的。证明是逐节点用正运输保持 \(A_0\ge\ell\)，再对正、负项分别用乘积下界和上界。

一个不依赖候选 occupancy 的保守方案是：仅允许每个可能到达 cell 的合法选中动作满足 \(\ell_s\ge0\)。此时全图非减；严格改善还需有正下界且 dσ 为正的到达质量。该局部条件并非必要条件，可能排除真实全局改善。若采用整体正负抵消，则必须核同一最终 σ 的完整 dσ 和费用，不能继续使用旧 reference occupancy 或各节点单独换最坏 μ。

风险使用普通线性条件期望，另有
\[
 R_j^\sigma-R_j^{\pi_0}
 =\sum_s d_\sigma(s)
 [Q^{\pi_0}_{R,j}(s,\sigma_s)-R_j^{\pi_0}(s)]. \tag{11}
\]
这里没有 NDU 割线 k。故局部 utility advantage 正不保证风险下降，反之也不能只用 risk critic 的均方残差批准动作。

如果训练目标直接针对避免损害 reference，可用同一个可兼容 b_s 与认证 \(A_0^-(s,a)\le A_0(s,a)\)，冻结
\[
 c^-_{sa}=[-A_0^-(s,a)]_+/64,\quad
 H_{s,-}^2=\sum_a[f_a-f_{b_s}+c^-_{sa}]_+^2. \tag{11b}
\]
与式(7)相同的代数给
\[
 [-A_0(s,\sigma_s)]_+
 \le64\sqrt{H_{s,-}^2}
     +\operatorname{range}(d^{clip})+\operatorname{range}(\xi)+\alpha_s .
\]
这是同reference的负advantage控制，而不是把原scalar-max标签改名。它仍只限制损害：严格改善必须另外保留真实到达质量上的正advantage下界，并通过式(10)作正负合并；两风险另证。只把这个凸损失训小，不会自动创造正advantage或风险余量。若reference不能合法完成当前状态，先处理式(9a)的完整residual，不套用该continuation目标。


## 7. 风险资本限制可拼接菜单，或仅作离线完整策略证书

给每个实际公开 cell 预定两个资本 \(C_j(s)\)。以下全图条件足以保证每个允许的完整策略都满足根风险门：

- terminal 的 \(C_j(s)\) 支配同一条件 law 下的真实 terminal risk \(E[e_j\mid s]\)；若叶已拆为 assessment atoms，则逐 atom 支配其 e_j；
- service 满足 \(\sum_c p_{sc}C_j(c)\le C_j(s)\)；
- 每个被允许的 choice 动作满足其实际 child 资本不超过当前资本；
- 在同一 root μ 下，初始资本均值不超过 \(10/64,11/64\)；
- 物理预算、paid Emit 与失败语义在所有结构分支上成立，包括零质量分支。

证明为逆序归纳：terminal 成立；service 用相同 p 保序；choice 只从已满足不等式的动作取一个；最后对同一根 μ 平均。只证明当前 reference 动作可行，不能自动把所有替换动作加入菜单。assessment 的标签不成为下一次行动的可见输入。

资本不得依未公开 world 编号改变。若 selector 只看 K，而完整公开 cell 比 K 更细，实际可用动作至少取该 K 所有别名 cell 证书允许动作的交集；不能在部署时按不可辨 cell 选不同 mask。也可另定义更丰富的公开输入，但它是另一个接口／资源版本。固定 reference 的条件风险可作为资本起点，但同 key 的可替换动作交集仍可能为空或只剩 reference。

最小后继可以**只离线核最终完整策略的资本证书**，在线仍原四列／原8 typed 操作，不新增过滤器。若以后将资本查表、risk critic 或 mask 过滤真正放到线上，其时间、内存访问和费用必须计入完整程序，并重新验证相同费用下的比较；不能冒称原8次 typed 已付过这些工作。仅在训练 loss 加风险 penalty 不产生这一证书。

零风险余量尤其需要区分：若某一风险恰在边界，非负通用误差半径不能据“预测未增加”认证真实未增加。可用精确同 law 的有符号风险差、结构上的逐路径不损害、可证明的完整策略精确实现，或另一个真有负余量的 reference；不能靠校准失败后反复放宽阈值取得证书。

若有多个预定 μ，必须同一个完整 σ 对每个根 law 同时满足资本门，不能各节点分别挑最坏 μ 后当成原非矩形根问题。当前 FIT64 是一个已公开有限 law，不因此获得外部统计保证。

root 对偶目标 \(V^\pi_{\rm root}-\lambda^\top R^\pi_{\rm root}\) 可用于候选排序或合法上界；但把 terminal 改成 \(G-\lambda e\) 并递归，不是同一目标。非平移 flow 有 \(F_E(-\lambda)\ne F_E(0)-\lambda\)。对偶 multipliers、条件资本与旧 utility driver 的角色分别记录，不能凭终端扣罚声称已解根约束问题。

以下对偶段固定同一个根μ；多μ的完整问题仍须同一个π满足所有根约束，不能独立求出πμ再拼接。对偶上界的精确定义是：对 λ≥0，若
\(U_\lambda\ge\sup_\pi\{V^\pi_{\rm root}-\lambda^\top(R^\pi_{\rm root}-b)\}\)，
则 \(U_\lambda\ge V_B^*\)，因为每个可行π的括号值不少于Vπ。这不要求凸性，但也不保证零对偶gap。没有解出这个完整程序sup，只写一个局部terminal penalty不产生Uλ。

对两完整策略，真正的根Lagrangian差为
\[
 \Delta{\cal L}_\lambda
 =\sum_s\{\omega^{\sigma,\pi_0}(s)A_0(s,\sigma_s)
          -d_\sigma(s)\lambda^\top A_{R,0}(s,\sigma_s)\}. \tag{11a}
\]
两类权重不同且前者依赖值。把同一个常量λ放到每个局部utility target中，通常不能复现该式；若要局部化，必须保留实际运输或有符号上下界，不能声称一个普通加权MSE已自动优化根约束目标。

## 8. 单独的策略实现条件：margin 只提供充分路线

令 Q24 分母为 2^24，z_s=(x_s/Q24,1)，原归一化 score 上限 c=1/16。对任意合法 a,b 以及 0<η≤2c，有精确等价式
\[
 \operatorname{clip}(f_a,-c,c)-\operatorname{clip}(f_b,-c,c)\ge\eta
 \iff
 \begin{cases}
 f_a-f_b\ge\eta,\\
 f_a\ge-c+\eta,\\
 f_b\le c-\eta.
 \end{cases} \tag{12}
\]
正向由 clip 的单调、1-Lipschitz 和输出范围得出；反向分别检查两分数都在内带、上端饱和、下端饱和三种情形。只约束 raw gap 不够：两列共同饱和会产生新的 tie。三条线性约束对应的非负平方 hinge 可以加入固定凸 objective，不必强迫全部 raw score 永远位于内带。

若已有逐列归一化量化误差界 ε_a,ε_b，取 η≥ε_a+ε_b+1/Q24 可保证真实 typed 分数至少相差一个 tick。互补的表→仿射合同对当前完整参数域给出每列 402/Q24 的通用界，因此 805/Q24 是其稳健充分 margin；这里不从实际样本误差另选更小阈值，也不把该未执行后继当作已运行的 numeric qualification。

对目标 slot3 强制它严格唯一最高，是充分但非必要。当前 tie→3 规则甚至允许 slot3 不是连续/离散 top 时仍选3。最后必须按实际量化、RNE、clip、legal mask 和 tie 流程核动作，不能用连续 affine margin 替代部署选择器。

最小实现转移不要求全部声明的 full keys 都匹配：如果一个已认证完整可行 reference π 的实际到达集 Rπ 上，每个 public key 的 native 动作都与 π 一致，且时间/价格/失败程序没有变化，归纳可得 candidate 从根经历同一 law 的路径、费用、终端与两风险。Rπ 必须按完整原图定义，不是仅训练时抽到的路径；若质量为0的结构支仍可能消耗硬资源，仍要逐支保持其物理合同。匹配全部可达key是同scope转移证明，单纯平均动作正确率不是。

连续参数域 C 内的 infeasibility witness 只能排除被写明的连续 margin 系统。不能自动排除 native 量化后非线性动作格局，或更宽的非margin实现。互补接口已有三点0/1/0的解析反例：同一个连续 affine 差无法在有序共线三点上严格正/负/正，但实际 RNE 的一tick效应可以做到。本文不重跑该反例，也不据“凸约束不可行”宣称整个 native 策略类无解。

本节与局部损失界互补：式(7)/(8)能给保守 regret 上界；完整可行表的动作匹配能给精确同law策略转移。两者都不能由“训练 hinge 下降”直接推出风险门或正收益。

本节的部署语义是已声明的 typed/Q24 算序；这些命题不声明任何新的 Rust/HIA 编译或原生接线已经完成。

## 9. 有限样本如何把完整策略比较变成可信选择

### 9.1 新数据的单位必须是完整冻结程序

当前 FIT64、旧 CAL、已查看的 UJI/test 属于已暴露的开发证据。本稿不把任何旧行改名为独立校准，不产生新标签或新预测。若要有限样本声明，先用训练材料完全冻结 M 个程序和同一个 baseline，随后获取新校准样本；停止、失败、费用和两输出全部记录。每行所需的是这些完整程序的合法观测，不能把只记录已选 action 的 trajectory 填成其他 action 的输出。

设新行独立同分布于 ρ，冻结 law 目录为 μν，具有预先已知、归一化、可核的密度比 0≤Wν≤Bν。程序 i 在第 r 行的逐输出差为
\(D_{rij}=e_{rij}-e_{r0j}\in[-1,1]\)，包含实际失败结果。不同 i、j、ν 在同一行内无需独立；只要求各完整行在冻结训练以后满足声明的采样条件。 这些成对 terminal errors 足够用于下述风险门，但不单独识别一般递归NDU；效用仍需同一observable transcript的条件联合核、driver与全费用，或另已证明的特殊线性／moment profile。若实际只拥有 off-policy partial logs，必须另给覆盖、合法 propensity/模型识别和其误差；本定理不能直接使用。

令 Nμ 是 law 目录长度，j=1,2。定义
\[
 U_{ij\nu}=\frac1n\sum_{r=1}^n W_\nu(I_r)D_{rij}
 +B_\nu\sqrt{\frac{2}{n}\log\frac{2MN_\mu}{\delta}}.
 \tag{13}
\]
则以至少 1−δ 的概率，同时对所有预定 i,j,ν，
\[
 R_{ij}(\mu_\nu)-R_{0j}(\mu_\nu)\le U_{ij\nu}. \tag{14}
\]
证明：每个加权差位于 [−Bν,Bν]，单侧 Hoeffding 给出
\(\Pr(EY-\bar Y>r)\le\exp[-nr^2/(2B_\nu^2)]\)；代入式(13)，再对 2MNμ 个事件作 union bound。没有假设这些事件之间独立。

baseline 与它自己是逐路径同一结果，故 U0jν=0 是结构恒等，不应给它另加正半径。式(14)控制所有候选，因此允许看校准 U 后只作预先规定的程序选择。结论是“错误准入的无条件概率≤δ”，不是“给定本次通过后仍有1−δ概率正确”。相对这次已冻结目录再增加或修改候选，或读校准标签后继续训练／搜索一个未覆盖家族，都超出此前事件；训练完成后、首次校准读取前重新固定一个目录则应作为另一个完整预注册版本。

式(14)首先是相对 baseline 的风险差上界。如果新域还要求绝对风险≤(10,11)/64，必须另证该域 baseline 的绝对风险或同时估计绝对风险；原 FIT64 的错误计数不能替代这个前件。

### 9.2 共享程序混合及零余量

若 w 在输入之外以独立、早公开 seed 选择一个完整程序，且选择器本身的全部时间/费用已经包含在各分支程序合同里，则
\[
 R_j^{w}(\mu_\nu)-R_{0j}(\mu_\nu)
 =\sum_{i=0}^{M}w_i\,[R_{ij}(\mu_\nu)-R_{0j}(\mu_\nu)]
 \le\sum_iw_iU_{ij\nu}. \tag{15}
\]
式(15)中的 i=0 零项有额外身份前件：这个分支须与 comparator baseline 的完整执行逐路径相同，或已另证新增选择前缀不改变其风险。不能因为分支最终调用同一 baseline 就免费抹去选择器可能耗尽预算、超时或失败的影响。若新增前缀使分支0成为另一个程序，也须把它列入非基准候选目录、统计风险差并计入同一个 union bound；原始 baseline 可独立作为不进入该混合的保留选项。其效用仍计完整选择成本，即使风险恰好不变。

w 可按同一个同时事件由 cal 选择；所有 j,ν 使用同一个 w，不能按隐藏标签或不同 worst-law 切换。硬资源约束逐个正权程序及所有结构支检查，不能用平均耗费替代路径上界。

因此一个明确的保守规则是 w≥0、Σw=1、对全部 j,ν 有 ΣwU≤0，再执行原完整程序的效用比较。若某个门的所有 U_i≥0，则该门强制所有 U_i>0 的列权重为0；多个门取零集合交集。交集只有 baseline 时，本规则只能保留 baseline。若所有非基准经验差为0而半径严格正，也不能靠给这些程序小正权重通过零余量门。这个结论限定为该同时线性上界规则，不声称所有可能统计方法都不可能改进。

这里的 w 是完整程序的 seed 权重；服务 p 是条件联合 law；held P 是效用 driver/控制状态。三者不同。风险混合的线性性不意味着 NDU 值线性：当前递归入口通常需应用真实 seed/服务算子，例如 F_E(ΣwV_i)，并支付揭示与选择成本。“早公开”本身不把这个算子变成 ΣwV_i。若 w 依赖初始文本或可见特征，整体就成为另一组需要冻结和验证的完整路由程序，不能继续套常数权重乘无条件风险的式(15)。

## 10. 完整联合 law 误差怎样进入递归值和风险

### 10.1 同一事件覆盖所有 continuation

若要从条件样本而非完整策略输出学习，必须先固定有限的 history/action 行、完整联合 atom 支持、可见状态映射、所有结构分支与 root law。第 r 行已知 k_r 个完整 atom，取得固定 n_r 个行内 IID 样本，q_r 为经验分布，p_r 为真实分布。定义 TV(p,q)=max_A(q(A)−p(A))。对 k_r≥2，
\[
 \Pr\{\operatorname{TV}(p_r,q_r)>\epsilon_r\}
 \le(2^{k_r}-2)\exp(-2n_r\epsilon_r^2). \tag{16}
\]
k_r=1 时 TV=0。证明对全部非空、非全集 A 使用单侧 Hoeffding；A 的补集已在同一目录，故不另乘2。跨行不需独立，再以预定 δ_r 作 union bound。

在这个同时事件上，对于盒中的任意 continuation v，
\[
 \left|\sum_c(p_{rc}-q_{rc})v_c\right|
 \le \operatorname{span}(v)\epsilon_r. \tag{17}
\]
这是整盒统一界，故数据选择的 actor/critic 仍被覆盖，前提是它使用同一冻结行、合法菜单与值盒。只给某个预先数值函数的点态拟合误差，不能自动覆盖随后经同数据优化出的 continuation。未知 atom 支持、没有 coverage、数据后重划状态或未界定的 representation defect 都是另一个缺口。

当前服务先条件均值再 flow，在 [-4,0] 上若 F_E 的全盒 Lipschitz 常数为 L_s，同一 flow 的纯 law 缺陷可取
\[
 \delta^{law}_s\le 4L_s\epsilon_s. \tag{18}
\]
encoder/alias 造成的历史条件核差、driver/时间参数、terminal/失败判别、输入/算术误差另列。不得用 value MSE 同时抵消这些误差，也不能以旧 policy 一条路径上的 secant 代替全盒 L_s。

### 10.2 节点式递推与共同根比较

设每个同动作段的真实/模型算子在同一个值盒内有完整统一误差 δ_s，且对 children 的 sup 范数 Lipschitz 为 L_s。对一个完整合法 policy σ，可逆序定义
\[
 E^\sigma_s=\delta^\sigma_s+
 L^\sigma_s\max_{c\in\mathrm{child}(s,\sigma_s)}E^\sigma_c. \tag{19}
\]
terminal 用实际 terminal-map 的误差初始化。精确同law的恒等 choice 边取 δ=0、L=1；若相应动作本身有边界/成本误差，必须加入。由三角不等式和 Lipschitz，逐节点归纳得 \(|V^\sigma_s-\widehat V^\sigma_s|\le E^\sigma_s\)。

这里直接取实际 child，不依赖“rank严格递增便等于相邻层”的错误替代。更精细的非负导数/平均权重运输可以减小界，但必须保持同一完整 operator。对 Bellman 最优值使用同样形式还需要真正可拼接的完整菜单；四列参数化策略类不自动满足此条件。

对同一 root law μ 的 reference 与候选，
\[
 V^\sigma_\mu-V^{\pi_0}_\mu
 \ge\widehat V^\sigma_\mu-\widehat V^{\pi_0}_\mu
       -E^\sigma_\mu-E^{\pi_0}_\mu. \tag{20}
\]
对多个预定根 μ，必须对同一个 σ 逐 μ 保留完整条件 law，最后取这些同 μ 差的最小下界。不能在中间节点各自换最坏 μ，也不能用两次独立 minimum 的差作 gain。符号反例：旧值 (0,−2u)、新值 (−u,−u)，u>0 且2u≤4；两个 minimum 的差是正 u，但同 μ gain 的最小值是 −u。

风险资本另有同 law 的界：若 child capital 位于已给盒，law 差需留
\(\operatorname{span}(C_{child})\epsilon_s\) 的裕量；有符号 risk-difference capital 不能默认为 [0,1]。它不由式(18)的效用误差推出。原硬资源/paid/Emit 条件仍覆盖完整结构分支，包括经验次数为0的 atom；TV小不表示罕见违规支可删除。

这些结论说明需要什么新数据，而不是宣称现有64行已足够识别真实状态或自然 population。当前已保存的确定性公共任务图可作一个固定有限 law 的精确机制实验；跨任务/跨域有限样本结论仍需要上述独立采样、支持和表示前件。

## 11. 最小下一方法与可审接口

### 11.1 先固定完整 reference，再选择训练任务

下一轮首先固定同一全程序族、same-root law、费用与两风险预算。一个可行性检查完整结束的 constrained oracle 可以提供 reference；work-limit 的 upper 或未闭合的摘要不提供可执行 lower witness。Root 刚报告一次 risk 运行在 2438<4096 flow 内 complete 并有约0.00754887967的正 headroom；本文尚未读取该次全部原件，不把摘要升级为已验收 witness，不改旧 candidate 的负 gain 与两次+1/64风险记录。

状态追加：Root 随后完整接受这次风险 oracle 的正收益实际并正常发布 2a463c208782b4349ec41cdea6af1364379427b2。这个引用记录 Root 的验收；本文作者尚未独立读取该次全部 actual 原件，未把它写成本文新增独立实际审阅。上述历史 pending 摘要保留；训练用 witness 的精确字段仍应从这次已接受原件逐项绑定，不从近似 headroom 反推。

取得完整 reference 后，有两个明确而不同的任务：

1. **精确程序实现。** 将 reference 自身 Rπ 的公共 key/目标动作交给表→仿射接口。训练可用固定的三类 clipped-margin hinge，但最终以完整实际 typed/RNE/clip/tie 动作一致性为准。若逐key一致且原全部费用/硬状态相同，直接转移有限同law的 value/risk；不需把 affine 分数解释成准确 value critic。连续 margin 不可行时，只能报告这一充分构造失败，不把它扩大为 native 无解。
2. **有界的策略改进。** 如要允许不同动作，需要在候选可达并集上固定同一个 reference 的完整 continuation，构造 A0、风险差及其误差界；再选择式(6)的决策损失和式(3)的值/clip/量化误差记录。训练权重使用已证明的全类 domination，或固定公开受限改变目录的更小 domination。最终使用式(10)/(11)或完整 same-law 实际评估核两风险与效用，不能只按新 objective 更小批准。

第二种任务如缺 off-reference continuation，必须明确返回 missing_reference_completion，不能用旧 scalar-max teacher 或免费 restore 填补。第一种任务只需自身到达集，但仍不能只核某条抽样 rollout。原 graph/teacher 已保存的信息可支持有限离线算术接合；计算新的 value/target/flow 仍须明确计数、冻结且由 Root 另行授权，不在本稿执行。

不预选新的系数、step、迭代数或 cal 阈值。若正式选择增加 coupled hinge，必须先冻结整个 objective、原值锚/ridge保留与否的语义、约束投影、完整梯度/L、每轮工作计数和验收。原200次更新、8typed、320readout的通过不能自动替代新 objective 的资格；部署如仍仅使用原权重格式及调用路径，其实际费用也要由新资格保持。

### 11.2 最小字段合同

现有 selected_policy.by_key_id / by_choice_gid / nodes 是 reference 的接点；必须连同完整 bytes/SHA、graph/clock/公共key绑定与实际 status 使用。建议只增加一个薄的训练输入描述，不新增 Owner 或 scheduler：

| 字段 | 必须表达的内容 |
| --- | --- |
| program_scope | graph/clock/driver/terminal/source pins；全十一服务含两prefix；cheap/paid完整程序身份及选择费用 |
| root_laws | 预定同根 μ/权重；policy 是否可见 law id；所有比较使用同一个最终policy |
| reference | actual witness pin、feasible lower/upper、两风险、完整public bindings与真实费用 |
| coverage | realization_Rpi 或 candidate_union；若是后者，必须有 reference 的 off-path completion |
| cells | 完整observable cell id、exact800Q24、legal mask、共享key、conditional joint children |
| targets | 同一个reference的 value/action-value/risk intervals；scalar-max只作另标的relaxation |
| domination | dπ≤cν 的结构证书、whole-box C±/L、β和支持；不能把旧occupancy直接当通用权重 |
| deployment | 原C域、clip、Q24/RNE、tie→3、每列误差界、原8typed实际调用与费用 |
| capital | 同p的两输出资本/风险差证书；zero-frequency结构资源；labels不成为selector输入 |
| validation | 训练内部固定提案；随后独立新cal/完整程序观测；旧FIT/CAL/UJI状态保留 |
| outputs | 训练objective与误差分账；typed动作匹配或same-law改善下界；两风险；完整失败前缀 |

接口层必须拒绝把 terminal scalar M 当一般 continuation operator、把可见状态特征等同已证 sufficient state、把仅logged动作当全菜单结果、把某个μ下的策略拿去另一个μ独立换选择。需要扩 state/action、在线risk过滤、追加feature或critic调用时是新资源版本，不能塞进本次原计数。

### 11.3 正确使用很小的 oracle headroom

令同一个已明确程序族的风险约束最优值有上界 U_B，cheap 有下界 C_lo。如果 U_B≤C_lo，则该族内仅换 critic/actor 权重不可能严格优于 cheap；证明由任意可行π的 Vπ≤U_B。若 U_B>C_lo，仅说明这个上界没有排除改进，不是存在性或可实现性证据。

若已得到完整可行 reference 的下界 L_ref 与 cheap 上界 C_hi，且能够对最终部署 σ 证明
\(V^{ref}-V^\sigma\le\epsilon\)，同时保留两风险，则
\[
 V^\sigma-V^{cheap}\ge L_{ref}-C_{hi}-\epsilon. \tag{21}
\]
右侧严格正才给同scope的净效用改善。对多个μ分别作该同μ比较。两风险若没有余量，ε作为utility误差不能替它们买安全；精确动作实现或独立风险证书仍必要。

原 scalar-oracle headroom 是放松值，不带风险或参数可实现性。原连续 FW/optimization gap 是训练目标的优化信息，不是式(21)的部署 regret。后验0 clip/quant action flips、0充分排序 obstruction 也不证明表示足够，不能据此认定“只需多训几步”或“优化绝无作用”。

还可以将误差界写成可核的充分停止条件。若已知 h=L_ref−C_hi>0、固定 \(T=\sum\bar\omega^2/\beta\)、余项上界 B<h，则式(4)的误差预算 A 满足
\[
 A<(h-B)^2/(8192T)
\]
足以让该 utility regret 上界小于 h；对式(8)的 hinge 预算则分母为4096T。这里使用 \(V^{ref}-V^\sigma\le V^*-V^\sigma\)，仍须另过两风险。条件可能很保守甚至不可达；它只是训练误差证书的单位一致阈值，不是看到 cal 结果后搜索阈值，也不是证明优化会达到它。

本文的完整费用指冻结实验中已声明的时钟/价格和实际工作记录。未知物理价格、平台差异或新接口开销不能填0；维持同一实验费用模型不等于现实成本全部已识别。

## 12. 结论范围

本稿给出的是当前完整计费有限图上的精确 performance-difference 身份、可冻结的全类权重条件、实际部署误差与决策 surrogate 的保守界、两输出资本/统计选择条件，以及一个可复用的薄接口。没有生成新数值结果、训练、拟合、teacher、gradient、模型、H或普通ref。

优先的真实闭环是：先接受可行完整程序 witness，再验证它在实际量化selector上的实现；允许动作偏离时才动用同reference的全路径 signed advantage/资本证书。自然分布上的可信改进还需真正新的独立数据和已声明的状态/联合law条件，不能从当前有限任务族或已曝光cal自动推出。
