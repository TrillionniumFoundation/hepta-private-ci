# 固定 d2be 有限模型的全参数盒 U* 上界

## 1. 固定对象和结论

只研究 `initial_gplus_profile_v1` 的四个合成 joint-quality 状态、十个实际 mixture portfolios、rank k=0,1,2、固定 Stop/flow/reset 费用及共享 θ∈[-1,1]³。原 d2be 源和 actual 不改；所有新搜索 actual=null，没有新求解、训练、FD、H 或 Git ref 操作。

记 V*_{k,θ} 为该模型完整合法动作集的精确 Bellman 控制值，定义

\[
U^*(\theta)=G^+_{1/2,1/4}(\nu_\theta,V^*_{2,\theta}),
\qquad\Phi_0=\mathrm{id},\quad c_0=0.
\]

这是初始风险 U，旧外层期望 J 不能替代。各 rank 内的 flow 是有折扣固定点；rank 只限制即时 reset 次数，并非有限物理时间时域。

**结论：**

\[
-C\le V^*_{k,\theta}(s)\le0,\quad C=51/500,
\]
\[
\boxed{|U^*(\theta)-U^*(\theta')|\le
\frac{206601}{16000000}\|\theta-\theta'\|_1.}
\]

该界允许最优策略切换，不从 baseline 梯度推全盒单调。它只覆盖固定有限合成目标，不是普通 paid J、真实 encoder/world law 或连续 QVI 的结论。

## 2. 源码结构与最优值较小盒

冻结 `source/ig_model.py` 给出 α=3/2、γ=2/3、h=1/2、β=1/4、λ=0。flow 费用是 (51,52,53,54)/1000 的份额和，十动作包含纯 text，故最低费用 fmin=51/1000 在每个状态、每个 rank 都合法。Stop 为 (−1,−2/5,−3/5,0)，reset 目的地 (2,3,0,0)、费用 1/25、rank 降一且与 θ 无关。flow 分支为

\[
T^{flow}_{s,a,\theta}(v)=\gamma[G^+(p_{s,a,\theta},v)-f_a].
\]

每层取全部合法 Stop/flow/reset 的 max。reset 的较低 rank 值在当前层固定，所以同 rank 算子对值是 γ 收缩。有限动作、逐 rank 收缩给出唯一固定点及可实现全部状态最优值的有限 stationary Markov 策略；该类不能未经证明换成受限共享 neural actor 类。

G+ 单调、现金可加、1-Lipschitz，常数向量满足 G+(p,−C)=−C。取 C=fmin/(α−1)=51/500，则最低费用 flow 满足 γ(−C−fmin)=−C。因此完整 max 无论其他分支多低都至少为 −C。上端 v=0 时，flow<0、Stop≤0、较低 rank≤0 时 reset<0。原算子将 [-C,0]⁴ 映回自身；先证 rank0，再逐 rank 归纳，得到声明的共同值盒。

**这个盒只约束完整控制最优值，不约束任意固定策略。** 下解用到了每个状态都可选最低费用 flow。本次实际 coverage 策略最高层首状态约 −0.109488，低于 −C=−0.102。原固定策略通用 [-1−k/25,0] 盒保持，不删除其更宽范围。

## 3. 规范化 law 灵敏度及精确常数

对 v∈[-C,0]⁴、正的规范化 p，βC=51/2000<1 保证完整支持。令 μ=p·v、s=√(1+Var_p(v)/h)，则

\[
G^+(p,v)=\mu-h\beta(s-1),\qquad
D_pG^+[\dot p]=\sum_i g_i\dot p_i,
\]
\[
g_i=v_i-\frac{\beta(v_i-\mu)^2}{2s},\qquad
\sum_i\dot p_i=0.
\]

μ 位于值范围中、s≥1，所以 osc(g)≤C+βC²/2。减去 g 最大最小值的中点这个公共 baseline 后，

\[
|g\cdot\dot p|\le\frac{\operatorname{osc}(g)}2\|\dot p\|_1.
\]

p 到 p' 的线段仍规范化、正概率且完整支持，故积分给出

\[
|G^+(p,v)-G^+(p',v)|\le L_p\|p-p'\|_1,
\quad L_p=\frac12(C+\beta C^2/2)=\frac{206601}{4000000}.
\]

factor 1/2 来自零和切向，不是 TV/L1 混淆；等价 TV 常数为 C+βC²/2。此振幅界安全统一，不声称在当前最小概率约束下最锋利。同一 p 下另有 |G+(p,v)−G+(p,w)|≤||v−w||∞。

## 4. 原 affine law 的全盒 Jacobian 范数

四个 (x,y,xy) 构成完整 {−1,1}² Walsh 表。原每个模态的三列 Jacobian 为

\[
(x+\chi xy)/64,\quad(\sigma x+y)/64,\quad(\tau y+xy)/64,
\]

χ、σ、τ 均为 ±1。每列有两个零、两个绝对值 2/64 的元素，列 L1 范数为 1/16。实际 portfolio 是非负份额和，因此其每列 L1 范数≤1/16。故统一有

\[
\|p_{s,a,\theta}-p_{s,a,\theta'}\|_1\le\frac1{16}\|\theta-\theta'\|_1.
\]

nu 的每列是四个 ±1/32，L1 为 1/8，所以

\[
\|\nu_\theta-\nu_{\theta'}\|_1\le\frac18\|\theta-\theta'\|_1.
\]

这些来自冻结 affine 源的完整全盒常数，不是两点割线。原 p≥1/32、nu≥5/32 在线段上保持。

## 5. 无需固定 policy 的逐 rank 值差

记 d=||θ−θ'||1、E_k=||V*_{k,θ}−V*_{k,θ'}||∞。max 是 1-Lipschitz。Stop 没有参数差，reset 只传播 E_{k−1}，flow 分支差≤γE_k+γLp d/16。两个固定点比较得到

\[
E_0\le\gamma E_0+\gamma L_pd/16,
\qquad
E_k\le\max\{\gamma E_k+\gamma L_pd/16,E_{k-1}\}.
\]

对 0≤γ<1，E≤max(γE+a,b) 推出 E≤max(a/(1−γ),b)，否则右端严格小于 E。利用 γ/(1−γ)=2，

\[
E_0\le L_pd/8,\qquad E_k\le\max\{L_pd/8,E_{k-1}\}\le L_pd/8.
\]

**无需乘 K。** reset 与 flow 是替代分支，并且 reset 目的地、费用无参数差。若改变 reset fee/destination、合法图或 hard quality，则必须加入其差异项，不可沿用本常数。

初始 G+ 先换值再换 nu，得

\[
|U^*(\theta)-U^*(\theta')|
\le E_2+L_p\|\nu_\theta-\nu_{\theta'}\|_1
\le(L_p/8+L_p/8)d=\frac{206601}{16000000}d.
\]

此证明比较完整 Bellman 算子，不穿过 argmax 求导，覆盖 tie、最优 policy 改变及不可微参数点。

## 6. 分盒上界、可行下界与严格接受门

对 B=∏[l_j,r_j]，取中心 c_B 和 L1 半径 R_B=Σ(r_j−l_j)/2。若同一目标的已合格保存来源证明

\[
\ell_B^\pi\le U^{\pi_B}(c_B)\le U^*(c_B)\le u_B,
\]

则对盒内每点有

\[
U^*(\theta)\le UB_B:=\min\{0,u_B+LR_B\},
\quad L=206601/16000000.
\]

u_B 必须来自 **完整控制值 upper**，例如 `optimal.U_interval[1]`，不能使用 fixed/deployed 的 upper。下界可用同中心的可行部署策略 `deployed.U_interval[0]`，即使该固定策略超出较小值盒也不影响可行下界身份。

有限叶盒覆盖整个 Θ 后，UB=max_leaf UB_B、LB=max_合格点 ell^pi，满足 LB≤supΘ U*≤UB。UB−LB≤ε 时，返回实现 LB 的参数和自己的部署策略，即为此有限数学目标的 ε-最优可行部署。UB_B≤LB 的盒可以安全剪枝。预算耗尽且 gap>ε 时只返回 BUDGET_HOLD、上下界与剩余叶，不能称全局最优。

严格改善是另一门：新可行 lower>固定旧目标 upper。搜索结束、gap 小或参数变化均不意味着 ACCEPT；零更新和 HOLD 保留。

## 7. 参数域与有限性边界

在自然实数 affine 扩展上，U* Lipschitz 且 Θ 紧，所以最大值存在。原 Python `make_model` 只接受 Fraction 时，有理域稠密，sup 与实数扩展相同，但有理域不保证取得最大值；有限算法返回有理 ε-最优点即可。若部署另限 Q20，则需声明该域；逐坐标最近 Q20 投影损失≤3L/2²¹，不能默默合并两个域。

若每轴均匀二分 d 次，半径≤3/2^d，且每中心完整控制 upper 与自己的部署 lower 差≤η，则全局 gap≤η+3L/2^d。允许精度随 ε 收紧后，这给出任意正 ε 的有限充分构造，但中心数为 8^d。例如 ε=10⁻³、η≤ε/2 的充分深度 d=7，中心数 2,097,152；不能冒称现有单次 CPU600 已可完成这一最坏构造。

实用下一实验须先固定有限节点/点数及总 deadline，以上界优先拆分并保留 BUDGET_HOLD。可额外证明 branch dominance 或所有潜在最优策略的统一导数符号以缩盒，但 baseline 梯度正、若干 FD 或当前正候选成功都不能证明全盒单调。

目前只有 baseline 和两个小位移的实际中心，尚无覆盖全盒且 gap 足够小的完成证据。本稿不执行搜索、不生成新中心值、不把理论常数写为 actual 全局最优。

## 8. 自审与范围反例

1. 常数下解使用的是所有状态/rank 均合法的最小费用 flow；若加入剩余预算且某状态不再允许该 flow，下解必须重证。
2. C 不约束固定 coverage 策略，已保存值明确给出反例；因此分盒 upper 的 oracle 身份必须是完整控制值。
3. Law 范数中的 1/2 已由零和切向证明，不能再把 L1 错当 TV 多除一次 2。
4. No-K 因子依赖参数无关 reset；参数化 resetfee 的差会沿 rank 累加，不适用当前省略式。
5. 共享 θ 跨 state/rank 已完整保留；优化动作策略仍是原完整有限反馈类，不代表任意共享 neural actor 类可实现相同控制。
6. 初始目标是 G+(nu,V*)；旧 J=nu·V* 的实际值与梯度不得混进此全盒 upper。
7. 中心点数学包络及自己的部署 lower 是后继实验必须真实生成/读回的条件，不接受 mock、未经核实的 PASS 或仅一行 solver 残差。
8. 真正分散投资所需 joint increments/covariance 与本稿随机 kernel mixture 不同；本稿并未改变 d2be 的 mixture law 语义。
