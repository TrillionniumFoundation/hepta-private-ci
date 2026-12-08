# 固定 β 的内容深度：效用范围、梯度与额外查询工作

本附录补充已发布的 `GENERAL_BETA_BERNOULLI_AND_SMALL_STEP_LIMIT.zh-CN.md`、relative-adjoint 推导和 `GLOBAL_CATALOG_VIRTUAL_ROOT_TILTED_ACTOR.zh-CN.md`。新增内容是利用**剩余的完整内容层数**收紧区间及查询成本，并区分值域收缩、参数导数和估计方差。这里没有新增有限模型网格、采样、Torch、native、provider 或 optimizer 实验。

## 1. 恰好 H 层的精确范围

固定生成核、公开初态、边界条件和 actor 参数点。每条路径恰好经过 H 个内容层，无提前 STOP；各层共同使用常数 `0<β≤1`、`i=1−β`。用 h 表示剩余层数，递推为

\[
U_h(s)=1-\beta+\frac{\beta}{q_h(s)},\qquad
q_h(s)=E_{\pi K}[1/U_{h-1}(S')\mid s].
\tag{1}
\]

终端值在 `[g_min,g_max]`，其中 `0<g_min≤g_max<∞`。如果边界还抽随机媒体和正确的 posterior target，则边界值是其条件 harmonic CE；逐样本相同的正值界保证此条件值也在该区间。

Harmonic CE 单调且保持常数。归纳立即得到

\[
\boxed{l_h:=1+\beta^h(g_{min}-1)\le U_h\le
u_h:=1+\beta^h(g_{max}-1)},\qquad
u_h-l_h=\beta^h\Delta_g,
\quad\Delta_g=g_{max}-g_{min}.
\tag{2}
\]

下界始终不小于 `min(1,g_min)>0`。常数终端分别取两个端点时等号成立。对同样边界范围中的所有合法策略，这也是根值的共同范围；对 actor 无关的数据类质量，再作一次零流 harmonic data-root 聚合仍在同一范围。因而

\[
\sup_{\pi,\sigma}|U_0^\pi-U_0^\sigma|\le\beta^H\Delta_g,
\qquad
|\log U_0^\pi-\log U_0^\sigma|
\le\log(u_H/l_H)\le\beta^H\Delta_g/l_H.
\tag{3}
\]

这里的下标 0 指初始时刻，式 (1) 的下标 h 指剩余层数，二者不是不同的 utility 定义。

## 2. 小值域本身不能控制所有参数导数

令前 H−1 层确定推进，仅最后一个动作在终端值 1、2 之间选择。其第二动作概率是

\[
p_\phi=\tfrac12+\tfrac14\sin(\omega\phi),\qquad
U_0(\phi)=1-\beta^H+\beta^H\frac{2}{2-p_\phi}.
\]

动作概率始终在 `[1/4,3/4]`。在 `φ=0`，

\[
\partial_\phi\log U_0=
\frac{2\beta^H\omega/9}{1+\beta^H/3}.
\tag{4}
\]

对每个 H 选择 `ω=β^(−H)`，其值域仍按式 (2) 缩小，导数却不趋于零；固定 H 时也可任意增大 ω。此族的 policy score 随 ω 增大。因此，从有限值域直接声称“全 MLP、encoder 或 generator 的梯度必然很小”是不成立的。

### 有统一 score 界时的可证结果

现在额外固定 encoder、生成转移核、emission 和边界函数，只微分 actor；动作共同正支持，允许微分与条件期望交换，且每个局部 score `s=∇φ log πφ(a|state)` 满足 `‖s‖≤B`。特别地 `Eπ[s|state]=0`。记 `C'=1/U_(h−1)`，局部 log-gradient 的 actor 项及传播核是

\[
L_h=-\frac{\beta}{q_h^2U_h}E[C's],\qquad
M_h(a,s')=\kappa_h\frac{\pi(a|s)K(s'|s,a)C'}{q_h},
\quad \kappa_h=\frac{\beta}{q_hU_h}.
\tag{5}
\]

把 `C'` 减去其区间中点不改变 `E[C's]`。由于 `q_h≥1/u_(h−1)`、`β/[q(β+(1−β)q)]` 随正 q 递减，

\[
\|L_h\|\le
\frac{B\Delta_g\beta^h u_{h-1}}{2l_{h-1}u_h},
\qquad
\kappa_h\le\frac{\beta u_{h-1}}{u_h}.
\tag{6}
\]

完整 relative adjoint 在 t 条边后的总质量因此不超过
`ρ_t=β^t u_(H−t)/u_H`。按式 (5) 展开所有层的局部导数，公共因子望远镜消去，得到

\[
\boxed{\|\nabla_\phi\log U_0\|
\le\frac{B\Delta_g\beta^H}{2u_H}
\sum_{d=0}^{H-1}\frac{u_d}{l_d}.}
\tag{7}
\]

固定 `β<1`、终端正值区间及不随 H 增大的 B 时，这是 `O(Hβ^H)`。全局 harmonic data-root 的 log-gradient 是各类 log-gradient 按接受质量的混合，所以相同 uniform 界也成立。β=1 时没有指数衰减。若 actor score 只满足矩条件，则不能直接沿用这个 uniform-B 结论；全 MLP 的既有 state/parameter-moment 附录仍是单独要求。

## 3. 提前 STOP、流效用与实际时间的限制

**提前 STOP。** 式 (2) 用到了每条路径完整经过 H 次正流变换。若允许根立即 STOP 取值 2，而继续到值为 1 的终端，则两策略根值差为 1，与 H 无关。固定但路径长度不同的 STOP 边界也需要按真实剩余深度或保证的最小层数重新包络。learned STOP 的松弛及 lifted utility 更不能自动继承这里的 `[l_H,u_H]`。

**非恒定 i。** 确定、时间依赖、对同层所有状态/动作共同的 `i_t,β_t` 不一定破坏范围收缩：只要正值域成立，`l_t=i_t+β_t l_(t+1)`、`u_t=i_t+β_t u_(t+1)`，宽度仍是 `Πβ_t·Δ_g`。但中心不再一般趋向 1。若 `i_t(s,a)∈[i_t^−,i_t^+]`、β_t 仍是共同的非负确定数，则一个安全宽度上界是

\[
\sum_{t=0}^{H-1}\left(\prod_{j<t}\beta_j\right)(i_t^+-i_t^-)
+\left(\prod_{j<H}\beta_j\right)\Delta_g.
\tag{8}
\]

状态/动作相关 β、可训练的 i/β、actor 依赖的边界和生成器都需要另外的导数或范围论证。负流即使尚未破坏 U 的正性，也可能使 κ>1；这时不能继续使用 subprobability/killing 与本附录的 Bernoulli 成本解释。

**固定物理时域。** 令 `Δ=T/H`、`β_Δ=e^(−δΔ)`、`i_Δ=1−β_Δ`，δ≥0，则精确地

\[
\beta_\Delta^H=e^{-\delta T},\qquad
u_H-l_H=e^{-\delta T}\Delta_g.
\tag{9}
\]

所以细化同一物理时域不会把终端影响额外压到零。相反，一边令 Δ→0，一边每步仍固定 β=1/2，相当于 `δ=(log2)/Δ→∞`。这不是固定折扣强度的连续极限。

若完整状态转移另外满足真正的生成器一致性及正值、光滑和稳定性条件，已发布的一般小步推导在此归一化族给出 `f=δ`，扩散型形式为

\[
\partial_tU+\sup_a\left\{\mathcal L^aU
-\frac{\|\Sigma^{aT}\nabla U\|^2}{U}\right\}+\delta(1-U)=0.
\tag{10}
\]

这里不重复声称已证明 scheme 收敛或 native semigroup。当前 catalog 草案是**有限 H=2、β=1/2 的逻辑内容步**，terminal `G=1+k∈[1,2]`；若其条件 law 通过新资格，根内容值及 global data-root 值在 `[1,5/4]`。通用 engine 的参数允许 H≤64，并不等于所有 H 已有 native 资格。单纯把内容步改成 H=3 会给 `[1,9/8]`；另一个已实施的 H3 proper-pair terminal root-success 研究没有这些半参数正流层，不能套用这一范围。冻结 Hepta 核的固定时钟及曾发现的完整状态小步限制也没有被式 (10) 修复。

## 4. 完整深度带来的更紧 oracle 工作界

本节另外要求 `1≤g_min≤g_max`，从而 raw reciprocal C∈(0,1] 可以作为 Bernoulli 概率。第一节允许 `g_min<1`，但此时不能直接继承这个 raw-C factory；需要先证明适当的正尺度归一化。

令 K 计原内容转移调用；W 计每次内部 proposal 尝试和每次完整 terminal query。新虚拟根的每次 class draw/encode 另计一个 primitive。定义

\[
S_h:=\sum_{d=0}^{h-1}u_d
=h+(g_{max}-1)\frac{1-\beta^h}{1-\beta},\qquad
R_h:=u_0+S_h,\quad S_0=0.
\tag{11}
\]

β=1 时取有限和定义 `S_h=hg_max`。一次条件 Bernoulli oracle 的完整成本满足

\[
E[T_h|s]/C_h(s)\le S_h,\qquad
E[W_h|s]/C_h(s)\le R_h.
\tag{12}
\]

证明：一次 query 的平均尝试数是 `C_h/q_h`。若 child 的 K 成本不超过 `C_child S_(h−1)`，则父层成本除以 C 不超过 `1/q_h+S_(h−1)≤u_(h−1)+S_(h−1)=S_h`。W 的归纳相同，但 terminal `W_0=1`、`W_0/C_0≤u_0`。全过程包括失败 child 和内部重试；没有使用成本与成功独立的错误假设。

内容 outer 的一行直到首次 child coin=1 才终止，无论该行最终 alive 还是 kill。其期望 K、W 分别不超过 `S_h,R_h`。结合式 (6) 的存活质量，包含虚拟根全部拒绝的 global 算法得到

\[
\boxed{E K_{global}\le S_H+\sum_{t=0}^{H-1}\rho_t S_{H-t},\qquad
E W_{global}\le u_H+R_H+\sum_{t=0}^{H-1}\rho_t R_{H-t}.}
\tag{13}
\]

其中根的 `u_H+R_H` 来自 `E(1+W_query)/q_*≤1/q_*+R_H≤u_H+R_H`。接受后 fresh outer 的条件成本界对每个类相同，故接受类偏置不影响这些上界。常数 terminal `G≡g_max` 使所有区间及平均成本递推同时取等，说明这些 mean-operation 界在该成本约定下可以达到。

对 β=1/2、terminal `[1,2]`，`u_h=1+2^(−h)`、`S_h=h+2(1−2^(−h))`。例如 H2 的 global K/W 界是 `41/5`、`293/20`；H3 为 `109/9`、`1369/72`，均比既有通用 `8H`、`8H+10` 更紧。它们不是实际 wall time、内存、codec 或文件大小界；每次 primitive 的全部实际工作仍需完整计费。β→1 时，式 (13) 可能是二次时域成本；既有零流完整-root 后端的线性界不能被这里的组合实现取代。

## 5. 更紧二阶界仍不代表训练有效

设 N 是 fresh outer 实际返回的 alive edge 数。由 `P(N≥t)≤ρ_t`，

\[
E N^2\le\sum_{t=1}^H(2t-1)\rho_t
=\frac{\sum_{t=1}^H(2t-1)\beta^t+H^2\beta^H(g_{max}-1)}{u_H}.
\tag{14}
\]

所以 bounded-score 梯度仍有 `E‖G‖²≤B² E N²`。对半参数、`g_max=2`，上式化为
`[3·2^H+H²−2H−3]/(2^H+1)`；H2/H3 分别为 `9/5`、`8/3`。其极限是 3，但中间 H 可以超过 3，不能把该极限冒充所有 H 的统一上界。

最简单的反例是 `G≡1`，两动作各以 1/2 选择、actor 只有共同 logit，局部 score 为 ±1/2。所有原 utility 都恒为 1，真实梯度严格为零。每个 inner coin 却总是一，outer 每步独立以 β 存活，故无限预算估计器仍有

\[
\operatorname{Var}(G)=\tfrac14\sum_{t=1}^H\beta^t
=\frac{\beta(1-\beta^H)}{4(1-\beta)}.
\tag{15}
\]

β=1/2 时此方差趋于 1/4，而非零；β=1 时为 H/4。因而效用范围和正确梯度收缩，并不保证该采样后端有可用信噪比。新增层数还会增加内部前瞻和媒体查询，必须用独立效率比较决定训练方案，不能用无偏性或二阶有限代替收益证据。

`FIXED_BETA_VALUE_SPREAD_SCALAR_ARITHMETIC.json` 只用 Fraction 重算 H=2、3、8 的式 (11)–(15) 标量值；没有增加旧有限 law 网格或神经执行。native 的真实 conditional catalog、完整前缀独立性和资源资格仍由其单独协议处理。
