# 四模态 simultaneous allocation：有限条件求解、误差界与可执行退出门

## 1. 研究对象与父源

本包固定父源 `root_four_modal_joint_law_v1/SOURCE_MANIFEST.json` 的 SHA-256 为
`39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467`。
父文第 2–3、6、9 节分别定义同一请求下的四事件联合律、相关矩阵、allocation Hamiltonian 与模态置换。本包不改变该 law，不导入或执行其 sampler。

在一个固定 state、固定 critic V、固定 W 和固定时钟比 c>0 处，令

\[
\Delta_4=\{\alpha\in\mathbb R^4:\alpha_i\ge0,\ \mathbf1^T\alpha=1\},\quad
Q=\operatorname{diag}(s)R\operatorname{diag}(s),\quad s_i=DV\,d_i,
\]

\[
H(\alpha)=k+r^T\alpha+\frac12\alpha^TB\alpha-\ell(\alpha)
+c\beta\{1-\sqrt{1+\alpha^TQ\alpha/c}\}.
\tag{1}
\]

这里 k 吸收当前 state 的固定项，例如 −cρV。份额控制四条**同时发生的增量**，共同协方差为 D diag(α) R diag(α) Dᵀ；不是以 α 随机抽取一条 kernel。R、D、s、B、r 在本次 α 搜索中不变。若实际 kernel probability、路由方向、critic 或费用随 α 另行变化，必须求其额外导数，不能套用下面的证明。

假设 R 对称半正定；父源给整个概率盒上的更强 R≽(27/32)I。V 对状态凹且二阶可微，M=DᵀD²VD≼0，B=R∘M≼0。后一结论可直接证明：取具有 Eξξᵀ=R 的噪声，则 xᵀBx=E[(diag(ξ)x)ᵀM(diag(ξ)x)]≤0。费用 ℓ 在闭单纯形上有限、下半连续、凸；smooth 算法另外要求在邻域可微并有统一 Lipschitz 梯度。

对这一个固定 state 的 Hamiltonian，仅核该点的 B≼0 已足够；全状态 V 凹是易陈述的充分条件，不是 reference 输入已经证明的神经 critic 属性。

**结论范围：**本包的“global”是同一个固定 (state,V,W,law,cost) 下，对整个 Δ₄ 的 conditional global optimum。它不是对 W、critic、世界律、离散 codec 或完整 HJB 的全局优化定理。

这里还假设整个 Δ₄ 在该现金/路由状态下可行。预算或 mask 只允许某个 face 时，要把 LMO 与 gap 的顶点集合同步换成该 face；一般额外约束则需它的真实线性优化 oracle，不能继续只取四个坐标最大值。Stop/reset 与所选 flow 的价值比较仍属于外层递推；本求解器没有抹去它们，也没有判定 flow 必然胜出。(1) 是已声明时钟缩放的局部 Hamiltonian；原有限时步 G+ backup 的一致性余项、PDE 比较和长程误差不在本次 conditional gap 内。

## 2. 风险曲率：两侧界、存在与唯一性

写 q=αᵀQα，A=√(1+q/c)。Q≽0，A≥1。取 Q 的平方根，A=||(1,Q^{1/2}α/√c)||₂，故 A 凸，(1) 凹。ℓ 下半连续使 H 上半连续；紧单纯形上存在最大值。这个存在性不要求可微、β>0 或 Q 可逆。

在 ℓ 二阶可微处，风险部分满足

\[
\nabla H=r+B\alpha-\nabla\ell-\beta Q\alpha/A,
\quad
\nabla^2H=B-D^2\ell-\beta T_\alpha,
\]

\[
T_\alpha=Q/A-\frac{(Q\alpha)(Q\alpha)^T}{cA^3}.
\tag{2}
\]

对任意方向 z，由半正定 Cauchy–Schwarz，(zᵀQα)²≤(zᵀQz)q，因此

\[
\frac{z^TQz}{A^3}\le z^TT_\alpha z\le\frac{z^TQz}{A}\le z^TQz.
\tag{3}
\]

下界的代数是 1/A−q/(cA³)=1/A³；不能漏掉 c 或再多乘 c。
而

\[
q\le q_{\max}:=\max_i Q_{ii},\quad
A\le A_{\max}=\sqrt{1+q_{\max}/c},
\tag{4}
\]

因为 ΣαᵢQᵢᵢ−αᵀQα=(1/2)Σᵢⱼαᵢαⱼ(eᵢ−eⱼ)ᵀQ(eᵢ−eⱼ)≥0。

设在切空间 T={z:1ᵀz=0} 上，−B+D²ℓ≽m₀I、Q≽m_QI，则 H 在 Δ₄ 上 μ-强凹，

\[
\mu=m_0+\beta m_Q/A_{\max}^3.
\tag{5}
\]

只要 μ>0，最优 α 唯一。Q≻0 时可取 m_Q=λ_min(Q)，得到题设的 βλ_min(Q)/Amax³ 下界，但这不是唯一性必要条件。对任意已知 conditional gap g，强凹性与最优点的一阶可行方向条件给出

\[
\|\alpha-\alpha^*\|_2^2\le2g/\mu.
\tag{6}
\]

### 零方向和 β=0

R≽(27/32)I 意味着 Q 的核正好由 sᵢ=0 的坐标构成。四项 s 都非零时 m_Q≥(27/32)min sᵢ²。恰好一项 s 为零时，Q 虽在 R⁴ 上奇异，核与 T 仅交于零；由零坐标 zⱼ=−Σᵢ≠ⱼzᵢ，||z||²≤4Σᵢ≠ⱼzᵢ²，可取

\[
m_Q\ge(27/128)\min_{s_i\ne0}s_i^2.
\tag{7}
\]

两项以上为零时，风险本身沿某个 eᵢ−eⱼ 平坦；B 或凸费用仍可能给强凹性。即使不强凹，线性收益也可能留下唯一顶点，不能反过来将 μ=0 判为多解。β=0 时风险全消失，按线性/二次收益及费用判断唯一性。s 全零时风险值和风险梯度均严格为零，不做 0/0 除法。

本实现费用为 dᵀα+(1/2)αᵀCα+maxⱼ(aⱼᵀα+bⱼ)，C≽0。其 max-affine 部分允许不光滑；(5) 的强凹界仍可由光滑二次项与风险得到。source 用有理 Gershgorin 下界和 (7) 给可核 m₀、m_Q；μ 下界为零时保留未知，不虚构正数。

## 3. 全单纯形 gap、KKT 和非光滑边界

smooth 情形令 g=∇H(α)，定义

\[
G(\alpha)=\max_i g_i-g^T\alpha.
\tag{8}
\]

G≥0，且对任意 y∈Δ₄，由凹性 H(y)−H(α)≤gᵀ(y−α)≤G。故 G 是**全单纯形**的条件 suboptimality 上界，不是局部 Hessian 或有限采样猜测。G=0 当且仅当 α 为全局条件最优。KKT 可写 λ=gᵀα，gᵢ≤λ，αᵢ>0 时 gᵢ=λ。边界坐标的梯度可以严格小于 λ；不应强迫四个梯度都相等。

非光滑 ℓ 的任何有限支撑超梯度 g∈∂⁺H(α) 仍给 (8) 的上界。对有限 max-affine，可在**实际 active planes**中取任一凸组合的斜率；source 确定选择最小 active 索引。一个选择的 G>0 不证明非最优。例如 H(x)=−|x−1/2| 在 x=1/2 已最优，选择单侧超梯度仍可能给正 gap，而两侧平均为零。

一般有限 lsc convex ℓ 并不保证闭边界存在有限次梯度或统一梯度界，例如 ℓ(x)=−√x 在 x=0。存在性仍成立，但本算法的 bounded-subgradient 前提不能自动推广。无额外 qualification 时，正确一般最优条件是 0∈∂(−H+I_Δ)(α)；将其拆成费用次梯度和 normal cone 需要相应连续延拓/和规则条件。本实现的有限 max-affine 加二次函数在整个 R⁴ 有有限连续凸延拓，满足该要求。

### 区间梯度的可计算门

若每个真实 gᵢ∈[lᵢ,uᵢ]，则

\[
G\le\overline G:=\max\{0,\max_i[(1-\alpha_i)u_i-\sum_{j\ne i}\alpha_j l_j]\}.
\tag{9}
\]

使用同一 α 的值区间 [L,U]，给 H*≤U+Gbar。所有已访问点的可行 L 的最大值为 Lbest，所有合法全局上界的最小值为 Uglobal；始终 Lbest≤H*≤Uglobal。退出门为 Uglobal−Lbest≤ε；否则达到预定步数后输出 `BUDGET_HOLD`。边界 tie 不删，gap 的小负数不以容差放过，全部判断是精确有理数。

保存点的 `gap` 两端包住的是所选超梯度的 G，不是价值 regret 的双边区间；G 的正下界不证明价值 regret 为正。最终 summary 只把 G 的上端用于全局价值上界。

## 4. 有误差 Frank–Wolfe：可实现迭代和收敛

smooth 成本下，设 −D²H 的算子范数≤L。由 (3)，可取

\[
L=\|-B+C\|_2+\beta\|Q\|_2
\le\|-B+C\|_\infty+\beta\|Q\|_\infty.
\tag{10}
\]

Δ₄ 的直径平方为 2，所以 FW curvature C_FW≤2L。取 gtilde 与真实 g 的逐坐标误差≤e，选择最大 gtildeᵢ 的顶点 v（同值取最小索引）。真实线性 oracle 误差最多 δ=2e。更新 α⁺=(1−γ)α+γv，γ_t=2/(t+2)，得

\[
h_{t+1}\le(1-\gamma_t)h_t+\gamma_t\delta_t
+\frac{C_{FW}}2\gamma_t^2,\quad h_t=H^*-H(\alpha_t).
\tag{11}
\]

证明：smooth 凹函数的下 Taylor 界给 H(α⁺)≥H(α)+γgᵀ(v−α)−C_FWγ²/2；gᵀ(v−α)≥G−δ≥h−δ。

γ₀=1 消去未知 h₀，因此从 b₀=0 计算同一右端递推，b₁以后严格上界真实 h。b₀=0 **不宣称初点最优**。对 T≥1，展开有

\[
h_T\le\frac{2}{T(T+1)}\sum_{t=0}^{T-1}(t+1)\delta_t
+\frac{2C_{FW}}{T(T+1)}\sum_{t=0}^{T-1}\frac{t+1}{t+2}.
\tag{12}
\]

若 e_t≤e，则标准归纳还给 h_T≤2e+2C_FW/(T+2)。没有误差下限为零的假设时，不能宣称 arbitrary ε 收敛。每次保存的 U_t+b_t 也可加入 Uglobal，与 (9) 取更紧上界。L=0 只会令曲率项为零，算法不除以 L；第一次完整顶点步的误差界仍有效。

## 5. 非光滑费用：精确投影和平均值上界

取合法超梯度 g_t、近似 gtilde_t，||gtilde_t−g_t||∞≤e_t。设固定 η>0，

\[
\alpha_{t+1}=\Pi_{\Delta_4}(\alpha_t+\eta\widetilde g_t).
\tag{13}
\]

投影用排序和阈值精确计算：xᵢ=max(yᵢ−τ,0)，τ由 active 集使总和等于1；全是有理数，source 不以近似归一代替投影。对任意最优 α*，投影的非扩张性与凹超梯度不等式给

\[
2\eta[H^*-H(\alpha_t)]
\le\|\alpha_t-\alpha^*\|^2-\|\alpha_{t+1}-\alpha^*\|^2
+\eta^2\|\widetilde g_t\|^2+4\eta e_t.
\tag{14}
\]

最后项来自 ||α_t−α*||₁≤2。令 D₀²=maxᵢ||α₀−eᵢ||²≤2，求和即得

\[
H^*\le\frac1T\sum_{t<T}H(\alpha_t)+
\frac{D_0^2}{2\eta T}+\frac{\eta}{2T}\sum_{t<T}\|\widetilde g_t\|^2
+\frac2T\sum_{t<T}e_t.
\tag{15}
\]

source 使用已保存值的上端点与实际梯度范数/误差代入 (15)，再取最小全局上界。平均点 αbar=(1/T)Σα_t 可行，凹性给 H(αbar)≥平均 H，最后另作一次值/梯度区间评价；不会把教师标签代替实际函数值。

若所有超梯度 ||g_t||∞≤G∞、e_t≤ebar，设 M=G∞+ebar>0、T=m²、η=1/(2Mm)，则

\[
H^*-H(\bar\alpha)\le3M/m+2\overline e.
\tag{16}
\]

这是有限 max-affine 路线的 O(T^{-1/2}) 界，不假装得到 smooth FW 的 O(T^{-1})。本实现用 actual (15) 而不是强迫粗界 (16) 通过。M=0 的全常数目标可直接由 (9) 的零 gap 退出；实际步长定义另外保留一个正的区间误差上界，避免除零。

### Smooth 强凹时的另一个可用更新界

若 H 在邻域 C²、μI≼−D²H≼LI、0<η≤1/L，投影梯度对最优点满足

\[
\|\alpha_{t+1}-\alpha^*\|\le(1-\eta\mu)\|\alpha_t-\alpha^*\|+\eta\varepsilon_2,
\]

故距离≤(1−ημ)^T D+ε₂/μ。若需要由距离转值损失，使用统一梯度范数界 G₂ 乘该距离；**不能在一般边界最优点直接使用 L||α−α*||²/2 的上界**，因为受约束最优点的梯度未必为零。source 不依赖这条额外快速率，实际退出仍用 (9)、(11)、(15)。

每个 smooth 有误差投影步 d=α⁺−α 另有
H(α⁺)−H(α)≥(1/η−L/2)||d||²−ε₂||d||。
这给条件模型内的充分改善余量；真实 codec 或原 paid-J 仍须独立值门。

## 6. 精确有理数与 sqrt 区间的计算合同

运行输入只使用父 law 的一个明确切片：u=(1/2,1/2,1/2,1/2)，所以 R 对角为1、TA为−1/8、其他五对为−1/64，均是精确有理数；不是将一般 u 的无理相关矩阵偷偷四舍五入。s、r、B、C、费用斜率、c、β、k 全由 `CASES.json` 的规范约分有理数字符串给定。

一般 u 下 R 含 sqrt(vᵢvⱼ)，一般 critic 系数也未必有理。其生产接口需额外严格系数区间或模型误差界；本实现不声称覆盖这些未准入输入。

对有理 radicand x≥1，令 S=2^48，n=floor(sqrt(x)S)，source 用整数 isqrt(floor(x S²)) 得 n。保存 n、x 与端点 n/S、(n+1)/S；若平方恰相等则上下端相同。独立 checker 只验证 n²≤xS²<(n+1)² 与整平方分支，不运行 isqrt，不搜索新根。

风险值用 A 上下界作反向单调包络；每个带符号 β(Qα)ᵢ/A 按其符号选除法端点。梯度中点向下量化到同一 dyadic 网格，保存实际逐坐标误差。因 A≥1，root width≤2^-48，统一误差界为

\[
e_t\le\overline e=(1+\beta\|Q\|_\infty)2^{-48}.
\tag{17}
\]

所有基准、候选、gap、投影、active plane、相同步长序列与保存上界使用同一精确模型，完全不调用 libm sqrt、numpy 或原 NDU solver。

八个冻结案例覆盖：完整风险内点；严格收益顶点；两个零方向的多解；一个零方向仍可唯一；β=0 的线性 tie；非光滑 max-affine；β=0 的强凸费用；全部零方向常数目标。七个 smooth 案例各最多128次更新、129个点；非光滑为64次、65个迭代点及1个平均点。因此冻结案例的总结构上界为969次 point评价、960次更新、977个风险/Amax根包络；另有两次对固定整数64的isqrt检查，不是风险求解。PSD共360个至多4阶主子式；实际次数和是否达到目标尚未执行。

第一个案例有独立纸面基准：在等收益/零成本下最大化 H 等于最小化 q。由 Rα=λ1 得
α*=(65/246,65/246,29/123,29/123)，q*=881/3936。它在内部且 Q≻0，因此唯一。此解析点没有喂给 reference 算法作为结果；root 后续可用它检查数值输出，不把纸面推导当已执行。

## 7. 独立保存 checker 与拒绝边界

`check_saved.py` 不导入 producer/core，不执行模型、actor、物理 kernel、codec、随机抽样或旧 native。它只消费原保存点和冻结 source，独立重算其局部有理关系：用置换行列式核PSD（不同于producer消元），用平方关系核根包络，核每个点的价值/超梯度/误差/全局 gap，核真实 FW 顶点/投影更新、完整连续trace、平均点和所有上下界来源。它不生成新的 allocation 点或运行另一遍优化循环。

全部八个案例与每一个实际迭代都保留。未满足目标的案例允许 `BUDGET_HOLD`；不能删除它们来让整体报告看似“全部最优”。checker 可证明的是保存上界及算法关系，不替代根对 process normal、来源 pin、真实退出/日志、时钟及云 owned 生命周期的准入。

如果 B 不是负半正定、费用不是凸、R/D依赖α而未计导数，则 (8) 不成立为全局界。简单反例 H(x)=(x−1/2)² 在 x=1/2 梯度零、形式 gap 零，却不是最大值。source 对 −B、C、Q 核全主子式，不靠若干随机向量或仅对角正负判定。

## 8. 接入真实四模态控制：固定项与误差预算

law顺序是 T,A,I,V；项目 packet 顺序是 T,I,A,V。α、s、r、方向和梯度用置换 (0,2,1,3)，R/B/Q 同时置换两轴。仅改变一个向量的顺序会改目标，不能以近似 gap 吸收该错误。

实际接入必须绑定同一请求/state、同一 critic 和导数版本、同一四 kernel law 原词及方向、同一费用表，先证明/验证上述凹性条件，再求 α。固定全头调用费若与 α 无关，可进入 k，不影响最优份额；若按是否启用头收固定费用 1_{αᵢ>0}，该费用通常非凸，不能直接塞入凸 ℓ。四模态可另枚举15个非空 support：每个闭face按该 support 全额付固定费用求条件上界，再比较全部face；边界上多付的费用不高估实际可行值，实际support那一项又覆盖原目标，所以正固定费情况下完整枚举可闭合。这个后继未实现，不改变任何原 fee。

若代理 Hamiltonian Htilde 的系数误差在整个 Δ₄ 有界：||Δr||∞≤e_r，max|ΔBᵢⱼ|≤e_B，sup|Δℓ|≤e_ℓ，|Δk|≤e_k，max|ΔQᵢⱼ|≤e_Q，且两个 Q 都PSD、c/β相同，则

\[
\sup_\Delta|H-\widetilde H|\le E=e_r+e_B/2+e_\ell+e_k+\beta e_Q/2.
\tag{18}
\]

原因是 ||α||₁=1、两个根的 radicand≥1，以及 sqrt 在 [1,∞) 上 Lipschitz 常数1/2。若代理点的全局 gap≤g，则同点真实条件 regret≤g+2E。训练集均方损失、单点FD或 baseline 梯度不是这个全域 E。

建议实际接口输出 α 原有理/原词、当前 H 值区间、global gap、误差预算 E、适用域与来源 pin。只有 g+2E≤目标才可称对应固定 critic 条件求解完成；再将 α 放入原 joint增量/预算/持久状态，以原 hard 终端质量和 paid-J 实际重评。allocation 的 H 改善、shared-W surrogate 方向、真实硬目标的严格改善是三个不同事实，不能互相替代。

若部署要把有理 α 编码为实际机器份额 αhat，应先按实际词证明 αhat∈Δ₄；不能只声明浮点求和“接近1”。本模型有统一超梯度坐标界 G∞，所以额外的部署舍入损失至多 G∞||αhat−α||₁。可将它加在 g+2E 后，或直接对 αhat 重新做同一局部值/gap区间检查。若舍入同时改变 kernel law 或路由，则还需 (18) 的相应新误差，不能只算份额坐标漂移。

本包所有科学 actual 保持 null。这里只提交可执行有限参考源和可审数学界，不运行任何候选、优化器、checker、H或云任务。
