# 硬输出的概率梯度与递归 NDU 连续伴随

## 0. 结论、语义和适用条件

此片给出可以接现有 N2 / GC 反向端口的局部导数，不将硬 codec 视为可微函数。固定支持上的条件概率梯度可以训练产生该实际概率 law 的 actor；连续 Hepta、generator 和 encoder 路径必须另由真实同点 VJP 接入。两者对共享参数相加。若现有输出实际是确定性 argmax/round，而没有对应的随机输出 law，不能凭空套 likelihood-ratio 得到硬生成梯度。

本片只冻结源码、证明和九组独立纯代数资格。没有执行候选函数、exp/log/tanh/cubic、采样、模型、codec、目标读取、native 或远端。后续实际资格由 root 单独启动；新资格不能追认先前生产图的全梯度。

数学基准是有限树上的精确实数表达式。每个节点必须固定：owner 与 forward 身份、历史、可见状态、动作及事件支持、实际 law、费用位置、偏好定义、终端来源。正概率在所声明参数邻域内保持支持；函数可微且分母非零。连续/无限支持还要求同一支配测度、可微密度和允许交换导数与积分的可积上界。这些条件不是仅填一份 JSON 即被证明。

保存 F64 字可以作为实数输入的精确常量，但“对这个实数延拓求导”不等于“对会再次舍入的整个数字程序求导”。`de_math` 定义 exact `1+rho_word`；旧 Python/native 的舍入次序和 64 次二分程序不是同一可微对象。本文隐式导数不微分二分分支。

以下 η>0。若无另行声明，偏好 ν（η、ρ、κ、A 及其固定状态映射）外生校准并固定；可训练 critic 是预测器，不是允许自行增大奖励的效用定义。

## 1. 归一 CE 的三个直接伴随

令 w_i=exp(ell_i)>0，W=Σw_i，π_i=w_i/W，t_i=exp(−ηv_i)，N=Σw_i t_i，τ_i=w_i t_i/N。

\[
C(v,\ell,\eta)=-\frac{\log N-\log W}{\eta},\qquad
dC=\sum_i\tau_i\,dv_i+
 \frac1\eta\sum_i(\pi_i-\tau_i)\,d\ell_i+
 \frac{\sum_i\tau_i v_i-C}{\eta}\,d\eta .\tag{1}
\]

证明是对两个有限正和分别微分，再对 1/η 用乘积法则。故上游 seed λ 对 value、log-weight、η 的伴随分别是 λτ_i、λ(π_i−τ_i)/η、λ(τ·v−C)/η。原 raw weight 的伴随再除以 w_i。

η 偏导在固定 ell、v 下还可写为 −KL(τ‖π)/η²≤0；如果实际 ell=ηm，则另加 `dell=m deta+eta dm`；v、费用、状态或偏好中任何 η 路径也要加。不能把固定 ell 的负号直接用于 η 同时控制 actor 的总导数。

若输入是 log-softmax(q)，其 VJP 为 b−πΣb。归一 CE 的 log bars 和为零，因此它通过 log-softmax 后不变。原 raw CE 对已归一 log-policy 的直接 log bars 则需要这一分母链。不能先用 (π−τ)/η，再额外减一次 normalization。

## 2. raw-log CE 及总质量成本

旧运行的局部 raw 标量与新归一参考分别是
\[
C_{raw}=-\log N/\eta=C-b,\qquad b=\log W/\eta .\tag{2}
\]
\[
db=\frac1\eta\sum_i\pi_i\,d\ell_i-
 \frac{\log W}{\eta^2}\,d\eta
 =\frac{\sum_i dw_i}{\eta W}-\frac{\log W}{\eta^2}\,d\eta .\tag{3}
\]

因此 raw payoff bars 仍为 τ，但 log bars 是 −τ/η，η 偏导是 (τ·v−C_raw)/η。两种导数的差恰为 (3)，含总质量对状态、参数和 η 的全部依赖。不能只比较两个数值差而漏掉质量偏移的梯度。

如果实际实数 law 正好是 log-softmax，W恒为1，raw 与 normalized 的整体实数函数相同；把 raw 局部 log bars 穿过真正 log-softmax 后也得到 (1)。保存 F64 log words 不保证 exp(logword) 的实数和严格为1；若选择 word-real 端点定义，应按所选语义保留 W。

每层 action、event、context 都要独立核 normalization。共同常数 b 可以在同一平移位置作共同移项，但跨 nonlinear C0 的非统一偏移不能直接汇总后在根抵消。原 `_context` 构造的机器 −log(n) 与新 exact equal-context law 也不可未经原件绑定就视作同字。

## 3. actor/value 共参：必须同时保留两路

若同一个真实 q_i 既作 payoff 又作 logits=αq_i，(1) 给出
\[
\bar q_i=\lambda\left[\tau_i+\frac\alpha\eta(\pi_i-\tau_i)\right],\qquad
\bar\alpha=\frac\lambda\eta\sum_i(\pi_i-\tau_i)q_i .\tag{4}
\]

α=η 时总 q 梯度为 λπ；α>η 可有负分量和大于1的绝对行和。例如实数 q=(0,log3/4)、η=4、α=8，π=(1/10,9/10)、τ=(1/4,3/4)，合计梯度为 (−1/20,21/20)。这是合法实数点，故固定 π 的单调/非扩张性质不能推广到 π(q) 耦合映射。

现有 critic 的预测 qhat 与实际 C0 payoff 常是两个不同函数，不能把 (4) 的“同一 q”条件硬套上去。正确做法是把 payoff bars 送入实际 payoff 图，把 log bars 送入真实 policy 图，再在相同 owner/state 坐标求和。若它们最终共享参数，则共享参数自然收到两份贡献。

## 4. likelihood-ratio 的有效用途和有限样本偏差

对固定支持的实际条件 law π_θ，score s_i=∂θ logπ_i 满足 Σπ_i s_i=0。固定 payoff 时，
\[
\nabla_\theta C=-\frac1{\eta M}
 E_{\pi_\theta}\big[e^{-\eta v_i}s_i\big],\qquad
 M=E_{\pi_\theta}e^{-\eta v_i}.\tag{5}
\]

若 payoff 对固定结果 i 还含已绑定的光滑连续路径，则再加 E_τ[∂θv_i]。这是条件 law 与条件连续图的分解，不是为同一个依赖重复计两次。任意只依赖当前历史而不依赖当前 sampled action 的 baseline 可从 (5) 的分子减去；baseline 作为控制变量的数值固定，不另向它反传一个伪目标导数。

完整有限枚举能精确计算 M 和期望。若使用实际抽样，只有已知精确 M、合法 score 与可积性等条件齐全时，样本均值版本可称无偏。用同批样本的指数和作随机分母，是自归一比值，通常有偏；另批有限样本估计 M 也不自动使其倒数无偏。

一个完全有理反例：π=(1/2,1/2)，t=(1,1/3)，s=(−1,+1)，η=1。真实 (5) 为1/2；样本量1的自归一估计期望为0；样本量2枚举四种结果后期望为1/4。九组资格预先固定这一检查，不抽样、不调用 log 或 exp。

学习到的条件概率、估计的 normalizer、近似的 C0 根/分母、随机未来值和随机局部 adjoint 也可能引入偏差或相关性。不能把某个局部分子无偏扩写成完整递归梯度无偏。有限样本范围、条件 law 误差和偏差应独立报告。

## 5. 两原子 C0：全部输入链

固定正原始权重 w_−,w_+，q=w_−/M，p=w_+/M，M=w_−+w_+，不同且有序的 increments x_−<x_+。令 Δ=u_+−u_−，d=x_+−x_−，m=qu_−+pu_+。两原子回归严格满足 Cov(x,u)/Var(x)=Δ/d，故 z=Δ/d，不依赖权重（保持 x、u 固定）。

当前负风险号的隐式式为
\[
(1+\rho)y+\kappa y^3=m-A\tanh^2z,\quad
D=1+\rho+3\kappa y^2>0,\quad
g_z=-2A\tanh z\,\mathrm{sech}^2z .\tag{6}
\]

保持同点精确 primal，seed λ 的中间 bars 为
\[
b_m=\lambda/D,\ b_z=\lambda g_z/D,\quad
\bar\rho=-\lambda y/D,\
\bar\kappa=-\lambda y^3/D,\
\bar A=-\lambda\tanh^2z/D .\tag{7}
\]
\[
\bar u_-=qb_m-b_z/d,\quad\bar u_+=pb_m+b_z/d,\quad
\bar p|_{x,u}=b_m\Delta,\quad
\bar d=-b_z z/d,\quad(\bar x_-,\bar x_+)=(-\bar d,\bar d).\tag{8}
\]
\[
\bar w_-= -p\bar p/M,\quad\bar w_+=q\bar p/M,\quad
(\bar\ell_-,\bar\ell_+)=(-pq\bar p,pq\bar p).\tag{9}
\]

证明：对 (6) 隐式微分得 D dy=dm+g_z dz−y dρ−y³dκ−tanh²z dA，再用 dm、dz 的商法则。没有把 covariance 假设为1，也没有微分二分程序。

如果实际 x=x(p)，总概率导数必须是
\[
\bar p_{total}=\bar p|_{x,u}+\bar x_-x'_-(p)+\bar x_+x'_+(p).\tag{10}
\]

旧原生 adapter 的标准化 Bernoulli 实数表达式为 x_−=−sqrt(p/q)、x_+=sqrt(q/p)，从而 z=sqrt(pq)Δ。这时
\[
\partial_p y=\frac{\Delta-A(q-p)\Delta^2\operatorname{tanhc}(z)
 \mathrm{sech}^2z}{D},\quad\operatorname{tanhc}(0)=1.\tag{11}
\]

式 (11) 不是固定保存 increment 字的 p 偏导。实际旧 VJP 保留 weight 路与 increment 路相加，数字端点消费者则将保存的 raw weight/increment 词作为独立输入。二者的局部定义要显式选择，不能把保存字实数延拓当成整个 sqrt/F64 程序的精确导数。

导数存在只需 D>0 等局部条件；child bars 非负还需相应整盒单调门。一般条件下 (8) 可能出现负值，不能从公式自动宣布比较原理或 contraction。

## 6. 费用、时间与状态依赖偏好

若 u_s=G_s−c_terminal，孩子侧费用伴随为 −bar u_s；若 y_net=y−c_current，则 current 的伴随是 −λ，不能除以 D。dynamic-root 位于 C0 外、critic 位于 action CE 外时同理，在各自节点接收到的 seed 下系数为负一。Stop 的 static 费也只由其 action value bar 乘负一。

对于一般时间步 F_ν(y;h)=C+h r、最终 Y=y−c，显式时间 bar 是 λ(r−∂_hF)/F_y，再加 C、r、ν、状态/actuator 和费用对 h 的全部路径。本文可执行代数核只实现原 h=1 C0，不把该通式冒充已实现可变时钟。

如果 ν=ψ(s) 而 ψ 的权重固定，仍有 (D_sψ)^T barν。旧 `modal_native_adapter.pullback` 的 `full_state` 已包含这个 ψ 链；`coefficient_bars` 是诊断，不能再次沿同一 ψ 加回。若 encoder、initial 或 generator 改变 s，状态依赖风险偏好也随之变化。要冻结各节点实际系数，须另设外生系数 profile，不能仅说“旧头权重未训练”。

费用相同不代表可从 posterior 中删掉：不同路径/行费用改变 exp 权重。真实离散 active mask、预算量化、是否启动整块的现金费有非光滑边界；固定 mask 内连续 gain 可以反传，跨 mask 用明确离散 law、枚举或端点接受。gain 趋零而仍执行整块，不免实际费用；offline 枚举的实际工作也不按策略概率缩账。

## 7. 递归顺序、停止和有限支持

反向按真实 DAG 的 postorder：context CE → action CE → C0/条件 CE →实际孩子终端与连续状态 → actor/event →共同 owner。每节点采用它自己的上游 seed。Stop 没有未来生成路径；其 policy logit、已付公共准备费与自身输出路径仍存在。

只有纯 normalized CE、相同 η、同一条件 law 和正确路径费用的位置满足 tower 时，嵌套 CE 才能在指数空间展成联合路径。九组的五动作/九叶 Q07 检查这一受限闭合。含三次逆、tanh 风险、后置费或不同 η 的递归 NDU 不能据此一概展平为一个终端 CE；必须保留 C0 的局部 bars。

对固定 finite action value 表和无额外耦合约束的 normalized CE，关于策略的最大值由最优确定行动实现；随机 lottery 不自动产生 Merton 分散化。质量、预算等约束可能需要混合，但这是另一个优化问题。本片只计算给定实际 law 的导数，不替 root 的条件 LP/约束优化片作结论。

EOS/停止也应是固定结果树中的显式事件。预定最大长度下允许 EOS 可形成固定有限支持；top-k 支持变化、零概率进入/退出、阈值停止、目标条件未建模的 branch pruning 不能使用内部点 score 公式。可在每个固定 face 内求导，但跨 face 需单独边界项、离散选择或新结果比较。

## 8. 真正硬输出梯度的两条合法新路线

路线 A：实际生成器按 K_θ(y|history) 采样固定 token/codeword y，固定硬解码映射 B(y) 与 reward R(B(y)) 不显含 θ。此时编码/argmax/round 不求导；θ 经实际 K 的 score 进入 (5)，连续状态在固定 y 下的光滑后续路径另接 VJP。完整 sampled log-prob、终止规则和采样器必须保全，不能把一个未执行 softmax 当成旧 greedy 输出的 law。

路线 B：实际连续样本 X 有共同支配测度密度 f_θ，硬 B(X) 是参数无关映射。在可积可微条件下使用 ∂θlog f_θ(X)，而不是对 B 求 pathwise 导数。若截断、支持或 B 本身依赖 θ，则还需对应边界项，当前代码拒绝冒认它们已处理。

现在的确定性 codec 在每个无边界 cell 内可能有零硬导数，跨 cell 更新可改变输出。SSE/hard-lower 可以提出方向，但不是该硬目标的全梯度。实际端点的独立严格比较可以接受任意来源的 proposal；没有统一 Jacobian 误差界不阻断所有有限步改进研究，也不因此获得收敛或全局最优。

不能把四模态 law 随意假设为独立。只有实际条件分解一致时，联合 log law 才是逐条件 log 的和。共享 encoder/Hepta 状态产生的相关性由条件历史传递。

## 9. 最小源级接入与完整梯度边界

`de_evaluate.row_value` 明确九条 hard 路径；J 含 C0，四 H 为 normalized gross CE；`de_math` 提供新 word-real 的包含定义而不提供导数。本片的实数局部代数只能在与其一致的 primal/law/coefficients 上使用。

旧 `modal_finite_objective.aggregate` 的 `−context_posterior*action_posterior/4` 是 raw-log、固定生成器/事件/状态/费用的 policy seed，不是完整 joint gradient。新 GC 的 row scalar/common/active reverse 已有更完整物理与参数路径；本片接口应注入对应 node-local law/payoff bars，不另造一张独立图相加。

真实 generator 反向仍需区分 raw 和 post-tanh output 两类 cotangent；inactive carry 各自作 identity，active raw PB 不再乘一次 tanh。四候选 feature 汇总后再单次共同 readout PB；物理直接 carry bar 与 readout state bar相加。原 input 与 initial 的 embedding bars相加，missing 分支不产生真实 encoder 的 bar。

固定塔投影的条件数学边界是 q_m=W mean(h_mt)，u_m=q_m/||q_m||，bar q=(I−uuᵀ)bar u/||q||，bar W=Σbar q mean(h)ᵀ，要求非零 norm 和同点真实 h、W、mask。它只训练投影层；F64 cotangent→F32 显式舍入以及 fresh graph replay 的实际限制另行核准。本文没有导入或完整审阅该未运行 encoder 包。

一次消费的 native handle 不能 reset、伪造或从 JSON 复活。J 列使用真实 C0 native contexts；四 H 没有 C0 风险链。若合成固定拉格朗日系数的标量，可先线性组合合法输出种子，在同一个实际 backend 支持范围内执行一次 VJP；若要求五个独立参数梯度，必须使用实际多输出 VJP 或有身份校验的 fresh replay，不把固定一次消费接口默认为可重入。

## 10. law/值误差和不能外推的界

对共同 payoff 区间 [L,U]、固定 η 和两归一 law p,p_hat，令 R=U−L，TV=半个 L1距离，则
\[
|C_p(v)-C_{\hat p}(v)|\le\frac{e^{\eta R}-1}{\eta}\,TV(p,\hat p).\tag{12}
\]
证明：平移令 exp范围为 [e^{-ηR},1]，两个期望差≤(1−e^{-ηR})TV，log在该正区间的 Lipschitz 常数≤e^{ηR}。另有共同 payoff sup误差≤ε 时 CE误差≤ε。

固定两 increments、孩子及系数时，C0 的 z 不随 p变；由隐式分母≥1+ρ，law-only差≤R|p−p_hat|/(1+ρ)。若 increments也变、系数或费用不同，须另加对应项，不能套这个固定 law 比较。

值/law 接近不保证梯度接近，例如 p_θ=1/2+εsin(θ/ε²) 的幅度小而导数可大。H50/J90 等固定终端、固定 graph、特定控制器的 Hessian 界不外推到 encoder/generator、可变 law 支持、codec 或可学效用。

J 上升而某个硬质量下降，证明的是该 J 优化不蕴含该质量不降；若外部偏好正确表达成本/风险取舍，它不单独否定 NDU。质量 floor、向量约束和效用校准应作为明确规范选择，不能通过同时学习 ν 来消除一个不喜欢的评价结果。

## 11. 可执行代数核的诚实范围

`exact_lr_algebra.py` 的输入只接 int/Fraction，拒绝 float、零质量、零 span、越界位数。exp质量 t、C0 的 y/tanh(z) 均须由调用方绑定真实 primal；模块不自行验证非零 transcendental primal。`law_contract.py` 只核声明的结构，不认证真实 sampler 或完整图。

九组资格包括 normalized/raw质量链、共享 q 双路、真实有理 z=0 C0、全部 weight/increment/child 链、标准化 p 双路、纯 CE 九叶闭合和自归一有限样本有偏反例。固定异常全部先记录，命名返回先 durable 再断言；资格不能把给定 jet 的代数正确性变成未提供 forward 的正确性。

完整实现出口、必需输入、固定矩阵与资源见 `INTERFACE_ZH.md` 和 `PROTOCOL_ZH.md`。来源副本逐字保存在 provenance，只作审阅来源；新程序不导入任何旧模型/native/codec模块。
