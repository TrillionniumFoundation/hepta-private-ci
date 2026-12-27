# Learned8 → actor24：独立数学审阅与可实现合同

## 1. 结论、对象和限制

所审六文件 overlay 在既有 22 块、829263 参数的 Walsh／learned8 图上，仅新增 `actor_mass R∈R^(8×3)`，成为 23 块、829287 参数。新增路径是**当前完整状态的 learned mass 特征 → 路由 logits**，不是给 kernel 添加隐藏信号，也不是重新定义 C0。未发现需要修改这六个文件的确定性正反向接线阻断。

审阅对象是 `root_adaptive_actor_v1/source/` 的六份完整原文，以及其 `MANIFEST.json`、`SOURCE_DIFFS.patch`、`build_overlay.py`。六份 parent 原文与 manifest 的 bytes/SHA 一致；重新生成的文本 diff 与原 diff 一致；objective 的所有函数／类 AST 不变，且全文仅改 core import；`fee_check` AST 不变。完整来源与实际只读脚本在 `SOURCE_AND_ALGEBRA_REVIEW.json`。没有导入或执行候选科学模块，没有新 forward、VJP、LP、资格、硬解码、目标读取或 Git 修改。

本稿证明三件不同的事：

1. 新残差路由的实数链式法则、参数身份和费用接线在源级成立。
2. 一个明确的**构造有限动作表**存在严格净收益，说明新观测能增加路由表达能力；不声称当前自然状态可达或真实数据已有收益。
3. 固定所有非 actor 参数后，可以定义一个仅 72 参数的真实缓存树优化合同；**当前六模块尚未实现这个 cache consumer，也未开放硬质量或 external-CE 梯度入口**。

原 22 块 study 保持原样。不能以本次审阅替代新的 23 块完整图数值资格。

## 2. 正向与反向：零残差也必须保留 R 的导数

对一个非终止节点的 N 行，记

\[
f=[\text{boundary}_8,\text{encoded}_5,\text{clock}_2]\in\mathbb R^{N\times15},
\qquad u=\text{readout.output}[:,8:]\in\mathbb R^{N\times8}.
\]

这里 u 是实际输出给 head 的**混合后**八维 mass 特征；mix 不等于 1 时，它不是单独的 raw potential 投影。新 actor 为

\[
\ell=fW+b+uR,\quad s=\operatorname{softmax}(\ell),
\quad\pi=\tfrac1{16}{\bf1}+\tfrac{13}{16}s.
\]

W 有 45 词、b 有 3 词、R 有 24 词。kernel 仍只接收原 f 的 15 维；其两点事件概率 p 的 `[1/16,15/16]` 支撑，与路由三动作的 floor 不是同一约束。C0 仍由原 full400 state 的前八个 boundary 特征经过固定 ψ 映射取系数。

给定相对于 raw logits 的种子 g，链式法则为

\[
\bar W=f^Tg,\quad\bar b=\sum_ng_n,\quad
\bar R=u^Tg,\quad\bar f=gW^T,\quad\bar u=gR^T.
\]

源码在 R 全零时跳过新增前向 `u@R` 与加法，所以同一合法输入下保留旧 actor 的运算片段。反向仍无条件计算 `u.T@rawbar`；只跳过恰为零的 `rawbar@R.T`。**R=0 不意味着 R 的梯度为零**；只有具体种子／特征导致抵消时它才为零。这是实数算术公式的导数，不是 IEEE 舍入函数的导数。

完整反向顺序正确：head feature bar、原 actor/kernel 对 boundary 的条，以及新 R 对 mass 的条，在同一个 `readout.pullback` 前相加一次；每节点的完整四状态 bar 与 C0 local state bar 汇合；20 条物理边逆深度传播后，root `initial.pullback` 一次，再 `input.pullback` 一次，direct embedding/missing 各加一次。新增 R 的参数 bar 在所有节点累加；forced Emit 的 rawbar 被强制为零，不产生人为终点策略梯度。

对路由 log 概率种子 β，现有 objective 的变换保持

\[
g=\tfrac{13}{16}s\odot\left(\frac\beta\pi-
\left\langle s,\frac\beta\pi\right\rangle\right).
\]

新代码不重复这个 softmax/floor 变换，只消费它返回的 rawbar。不能再乘一次 π posterior 或 softmax Jacobian。

### 身份、布局与旧分支

R 被纳入 `core.SHAPES`、Owner arrays/seal、Tree 的 Owner 绑定、参数 `NAMES`、from-owner、make-owner、flatten-gradient 和 finite 检查。`admit` 将其限制在 `[-16,16]`，梯度 admit 不错误地施加参数盒。

`extend_readout_owner(old,R)` 保留已有 22 块及初值 `mode`，是零残差兼容入口。通用 `make_owner(values)` 沿既有逻辑建立 `trainable_mixture` 模式，**不是任意 mode 的无损 round-trip**。未来 actor-only 更新必须保留原 initial owner／mode，不能因仅修改 W/b/R 而偷偷将 `legacy_exact` 切成另一计算成本与导数合同。

顺序以 `NAMES` 为准。当前 `shapes()` 的 dict 插入顺序把 R 放在两个 readout 块之前，而 `NAMES` 将 R 放在最后；已审函数按名字寻址，因此没有当前错配。未来序列化／缓存 consumer 不可将 `NAMES` 与 `shapes().values()` 按位置 zip。

零 R 兼容仅指共同准入域的原算术片段。新增 profile、Owner/Tree identity、manifest 和 ledger 都有意改变，不能要求整个对象或全部日志逐字等于旧对象；也不能把源级运算一致说成已完成跨环境全图数值验证。

## 3. 构造例：质量相关的 mass 观测可严格改善付费路由

### 3.1 两个旧 moment 不可区分的状态

八个 cell 均采用以下两种质量状态，age 和 escape 都为零，boundary 相同：

- 状态 A：active bin 2 与 bin 12 各有 1/2 质量。
- 状态 B：active bin 7 有全部质量。

原 active 权重 `(j+1/2)/40` 在三格分别是 `1/16,3/16,5/16`。两者旧 moment 均为 3/16，后八维旧特征均为 −5/8。令一个 potential channel 在所有 cell 的 bin 2、12 为 +1，在 bin 7 为 −1，其余为 0，并取该通道 mix=1。由于 learned 输出有全 cell 的 1/8 缩放，A/B 的该特征恰为 +1/−1。所有质量与 potential 均满足声明的局部域。

再固定 encoded 和 clock 相同。旧 15 维 actor 在两个 context 只能产生同一 π；新残差可读取这个 ±1。注意：旧 15 维 actor 本来就没有读入八个 mass moment；这个例子同时给出了旧 moment 的碰撞，但并不意味着当前 learned8 head 也只能看到旧 moment。

这是两种合法的局部状态和一个声明的有限条件律。没有证明它们能由本研究已保存的输入、Walsh 初值和固定 QVI 参数精确到达；没有从状态维数推断自然质量提升。

### 3.2 固定动作表与旧类上界

取等先验两个 context，η=4，三个动作值为

\[
Q_+=(1/2,3/4,1/4),\qquad Q_-=(1/2,1/4,3/4).
\]

先固定这两行 Q，考虑任意在两行产生同一个 π 的旧 actor。全 context 指数矩为

\[
M(\pi)=\pi_0e^{-2}+(1-\pi_0)\frac{e^{-3}+e^{-1}}2.
\]

后项与 e^-2 的差为 `e^-3(e−1)^2/2>0`，因此 M 随 π0 增大而减小。闭 floor 多面体给 `π0≤7/8`，于是

\[
M(\pi)\ge M_0=\tfrac78e^{-2}+\tfrac1{16}(e^{-3}+e^{-1}).
\]

这里只用闭 floor 类作对旧类有利的放宽上界；有限 softmax logits 通常不能取到该顶点，没有宣称它能取到。

令 `a=(log 11)/2`，新 actor 取 W=0、b=(0,a,a)，R 的上述一行取 (0,a,−a)，其余行零。两个 context 的 logits 分别为 `(0,log11,0)` 与 `(0,0,log11)`，故实际 floor 变换在实数语义下给出

\[
\pi_+=(1/8,3/4,1/8),\quad\pi_-=(1/8,1/8,3/4).
\]

参数满足盒：由 e^4>13>11 得 0<a<2<16。新指数矩在两行相同：

\[
M_1=\tfrac34e^{-3}+\tfrac18(e^{-2}+e^{-1}).
\]

这里 M0/M1 是固定 **NDU 动作值 Q** 的 action/context CE 指数矩。将 Q 嵌入 C0 后，证明的是相应递归目标；它们不是自动等于真实 terminal reward 的外部风险矩。外部 CE 仍须由完整物理 path 与真实硬 M 单独计算。

### 3.3 明确额外 root 费用后的严格优势

仅新控制器再支付一个两行相同、在根直接扣除的固定费用 `δ=1/20`。它是本构造的声明费用，不是已标定的 MAC／硬件时长价格。由正级数及 `1/k!≤1`，`exp(1/5)≤5/4`；由基本 Taylor 和正尾界，`8/3<e<3`。直接代数得到

\[
M_0-\tfrac54M_1
=\frac{e^{-3}}{32}(-3e^2+23e-28).
\]

多项式在 `[8/3,3]` 上导数 `23−6e≥5`，左端值 12，所以

\[
M_0-e^{4\delta}M_1\ge\tfrac38e^{-3}>0.
\]

因此新 paid actor 的 η-CE 严格大于这个固定 Q 表上的所有旧 actor。无需新 exp/log 数值就可检查这个证明。共同的其它 root 费用在两类中相同，比较时消去。若把 δ 改为 cubic 内费用、不同节点费用或 context 异质费，不能原样使用这个公共乘子证明。

这还是**理想实数参数**和已声明 Q 的证明；没有把 `log11/2` 的实际 F64 近似、libm、完整生成或硬码转换包含在外包内。

### 3.4 零 R 处新梯度确可非零

同一固定表，若 W=b=R=0，则 π=(1/3,1/3,1/3)。记 `S=e^-2+e^-3+e^-1`。两 context 的 root posterior 均为 1/2。对 u=±1 的那个 R 行，解析导数为

\[
\bar R_1=\frac{13}{16}\frac{e^{-1}-e^{-3}}{8S}>0,
\quad\bar R_2=-\bar R_1,\quad\bar R_0=0.
\]

所以前向零残差快路与非零 R 梯度可以同时成立。新代码保留这条参数导数是必要的；若把 R 的整个反向分支也因 R=0 跳过，就会错误地封死这条新增训练路径。

## 4. C0 嵌入：盒内常系数例与实际 ψ 必须分开

上述动作表可嵌入**一个根决策、每个 continuation 后强制 Emit**的有限 C0 profile：事件 p=1/2，增量 −1/+1，population C=1>0。两个事件子值相等，故 Z=0；utility 为常数不等于创新 covariance 退化。

若声明常系数 `ρ=3/32,κ=1/32`，则

\[
F(y)=\tfrac{35}{32}y+\tfrac1{32}y^3,\quad F'(y)>0.
\]

令 `cR=18/2000,cE=9/2000`。想得到 continuation 动作值 q∈{1/4,3/4}，设置两个子节点的 Emit gross 都为

\[
G_{child}=F(q+cR)+cE.
\]

子净值为 F(q+cR)，根 C0 唯一解是 q+cR，再在 driver **外**扣 cR，恰得 q。当前 Emit gross 取 `1/2+cE`。最大 `q+cR<4/5`，且

\[
G_{child}<F(4/5)+cE=1791/2000<1.
\]

这是有效的系数盒内反例，A 可取盒内同一个值，因 Z=0 不影响此反解。

**独立审阅限定：不能把这组有理系数冒称实际 `coefficients_from_features` 的输出。** 源码 cubic map 为 `.02+.0425*sigmoid(raw)`，raw 的 nominal feature-box 下界是 −.96；κ=1/32 需要 sigmoid(raw)=9/34，即 raw=log(9/25)<−1。该点虽在大系数盒内，却不能仅靠“在盒内”就宣称实际 ψ 已取到。按保存系数字解释为实数，独立 Fraction 检查同样给 raw 下界>−1、目标 sigmoid<4/15；由 e<11/4 可得到同一排除。此处不额外宣称全 libm 实现的 IEEE 排除证明。

若需要**保持原 ψ 的数学形式**，无需更改 actor 或 C0 源：任选一组共同合法 boundary，令真实 ψ 给出的系数为 `(ρ*,κ*,A*)`，改用

\[
F_*(y)=(1+\rho_*)y+\kappa_*y^3,
\quad G_{child}=F_*(q+cR)+cE.
\]

原系数盒保证 `ρ*≤1/8,κ*≤1/16`，从而

\[
G_{child}<\tfrac98\tfrac45+\tfrac1{16}(\tfrac45)^3+\tfrac9{2000}
=1873/2000<1.
\]

于是同一 Q 表和严格 gain 证明仍成立，只是 child gross 不再被写成那组特定有理 cubic 的值。若使用保存的 PRICE 字和实际乘法费用，必须用实际 cR/cE 字构造该等式或另加外包误差；不能把其 F64 字直接等同 18/2000、9/2000。

这个嵌入证明一个声明的有限 payoff／transition 模型存在，不证明现有固定 QVI 能产生对应 head 输出或硬质量，也不证明在当前 depth2 的所有 downstream actor 同时变化时原 Q 表仍固定。对实际 21 节点优化，必须逐候选重算完整 Q。

## 5. 72 参数缓存树优化：合法的最小合同

### 5.1 可以固定和复用的量

将所有非 actor 块、原输入/packets、kernel、initial mode、readout、head、driver_raw 和固定 ψ 映射冻结。只变化 W45、b3、R24，共 72 参数。在当前 full-tree `forward` 中：

- physical 分支枚举固定，held input 只来自 encoded 加冻结 driver offset，未消费 π；
- kernel 只接收 boundary8+encoded5+clock2，未消费 actor 权重或 logits；
- head/readout 仅消费固定条件状态及冻结参数。

因此每个完整 action/sign path 的状态、kernel p、head 输出和 conditional payload 不随这 72 参数变化。变化的是 π、path reach law，以及下游策略变化引起的递归价值。

如缓存**确实来自完整真实硬生成/评分**，且每 path 的 target conditional law、合法后继、完整费用不变，则可复用

\[
G_{ih}=E[r\mid i,h],\qquad
M_{ih}=E[e^{-4(r-c_{ih})}\mid i,h].
\]

新的 actor 只对固定 path 的硬结果改变采样频率，所以这种复用不需要再次生成每个 path。它不能把原 continuous-extension G 或旧诊断 M 转化成真实硬评分：来源必须原本就是真实硬合同。任何 head/readout/initial/body/driver/input/kernel、target law 或费用改变，均使这种简单复用失效；必须重新认证被改变部分。

### 5.2 每个候选仍必须重新求的 NDU

缓存状态并不冻结 node action Q。令 `V_h(θ)` 为新 actor 的值，继续项仍是

\[
Q_{h,a}(\theta)=H_{h,a}(V_{h,a,-}(\theta),V_{h,a,+}(\theta))-c_{h,a},
\]

\[
V_h(\theta)=-\tfrac14\log\sum_a\pi_{h,a}(\theta)e^{-4Q_{h,a}(\theta)}.
\]

每个 actor 候选必须逆深度重算所有新 child values、population cross moment B、Z、cubic root/denominator、action/context posterior，绑定新的候选和 law digest。对于固定 p/x，C 的数值可能保持不变；这**不允许复用当前 API 的旧 joint-primal handle、完整 C0 step 或旧 cubic factor/VJP**，因为它们还绑定旧 child y、B、Z 和值。此方案仍使用新 LINEARIZE/forward 返回及相同候选的 reverse；若将来细分可复用 covariance factor，须另立接口，不能把旧 factor 当新 primal。

对本 depth2 全树，每个 context 有 5 个非终止节点、每节点两个二点 C0。一个 N2 actor 候选对应 10 次 batch forward、20 次 scalar LINEARIZE/cubic；若求完整 NDU actor 梯度，再对应本候选的 20 次 scalar reverse。没有因缓存状态就把这些算作零。

### 5.3 NDU 与外部 CE 使用不同的 credit

NDU reverse 从 root context tilt 出发，经每节点 action posterior 及 C0 child derivative 得到 credit `c_ih`；当地 log-policy bar 为

\[
\beta^{NDU}_{iha}=-c_{ih}\,\chi_{iha}/4.
\]

外部 CE 则来自真实**物理 path 概率**。对 context 先验 ν_i、path 质量 μ_ih(θ)、已含完整 path 费的 M_ih，以及新固定 root extra d_i：

\[
J_{CE}(\theta)=-\tfrac14\log Z(\theta),\quad
Z=\sum_{i,h}\nu_i\mu_{ih}(\theta)M_{ih}e^{4d_i},
\quad \omega_{ih}=\nu_i\mu_{ih}M_{ih}e^{4d_i}/Z.
\]

若 action a 出现在 path h 的前缀上，记为 h≽(n,a)，则

\[
\beta^{CE}_{ina}=-\tfrac14\sum_{h\succeq(n,a)}\omega_{ih}.
\]

这些公式的数学 law 使用真正归一化的实数 π 与事件 p。当前程序实际保存 F64 log-policy、log-reach，再用 `_ce` 的普通 exp/log；保存 log 字解释为实数后，其质量和未必恰为 1。新 consumer 必须固定所比较的数值／实数语义，保留原质量和诊断；不能静默归一旧保存 log law，也不能把普通 F64 exp/log 的结果称为严格概率／风险外包。若要求保存字实数证书，可复用既有严格区间路径，但仍须针对这次新 actor 的完整返回。

把相应 β 各自送入同一个 floor-softmax Jacobian，再汇总 `f.T@g,sum(g),u.T@g`。**不能把 NDU credit 拿来替代物理 CE posterior**。只有三块 actor 被优化时，非 actor 的 state/input/readout bars 可作为诊断或省略计算，不得把它们用于偷偷更新其余冻结参数。

若 d_i 依赖参数，另加 `−context_tilt_i * d_i'`；如果 M 随参数变化，还要加 `−ω_ih M'_ih/(4M_ih)`。本 72 参数复用合同要求这些被固定；改变路径操作费用时必须显式更新相应 M 或重新定义 moment。这里没把一般 C0 视为现金可加：仅当前边费用 driver 外扣，以及完整根 extra 外扣，沿既有位置处理。

### 5.4 费用与实际计算预算

新前向 residual 每个非终止 row 有三组 8 项 dot：24 次乘法、21 次 dot reduction 加法及 3 次原 logit 加法。全树 N2 有 10 个这种 row，所以新增逻辑计数为 240 乘法+240 加法；R 全零时快路为零。一次在线 path 最多两次非终止决策，对应最多每 row 48+48。forced Emit 不执行 residual。

这些是声明的算术计数，不包含 guard、owner seal、内存、反向、BLAS 指令或 wall time。full-tree 账单不等于 online 一条 path 的账单。全部新 readout/initial 成本仍另保留；本例 δ 不是由这些数自动导出的时长价格。

现有 `work()` 继续拒绝旧 tariff，`QUALITY_TARIFF_ADMITTED=False`。`qualification_initial_fee` 可在独立研究合同中承载预先声明的固定根 extra；它不能无声替代未来按节点实际支付的 routing 成本。R=0 与非零 R 计算量不同，做公平比较时必须固定一份共同预算／预收费上界或逐候选诚实计费。

## 6. 下一实现的最小边界与接受规则

当前 overlay 没有缓存 consumer、硬输出评分、真实风险优化器或部署 selector。下一独立实现可只接入以下步骤，不修改原 22 块 study：

1. **冻结 cache 身份。** 读取经成功执行、完整封口认证的条件树数据；绑定输入、nonactor 参数全部原字与 initial mode、kernel、path membership、state/features、hard payload/target-law 证据、G/M、所有旧费用及新固定费用。无目标泄漏；不从分数倒造输入。
2. **形成有限未采用 actor 提案。** 只改 W/b/R 的 72 词，保留其它参数原字和 mode；盒及 finite 准入。创建显式新 owner/projection，不能把旧 Tree 的 owner 字段原地替换、冒充旧 seal 仍有效。
3. **真实重算该候选的路由与递归。** 所有新 π/log π/path mass、NDU C0/CE、物理 external CE 分别保留。费用与资源门先声明；全部实际输入返回、拒绝和超预算前缀保留。当前 native objective 明确拒绝 external-CE cotangents，未来应新增明确缓存研究入口，不能绕过这个 guard。
4. **采用仅依据端点。** 实数证书用 `L_CE(candidate)≥B_upper`，需要风险不降时再与 incumbent 上界比较；NDU 改善用 `L_J(candidate)≥U_J(incumbent)+δ_accept`。若只用普通 F64 门，应明确为数值门，不能称 IEEE 外包。边界重叠、源/输入不符、支持/盒/rank/费用/资源失败均保持 incumbent，不判连续问题不可行。
5. **范围分开。** 真实缓存硬 M 下的 actor-only CE 改善可以表示已曝光有限 cohort 上的路由改善；不能表示每 path 的生成质量改善、自然泛化或全网络最优。现有 continuous-anchor 资格即使通过，也仍不满足这条真实硬采纳合同。

若只有固定 Q 的一层问题，最优路由可用线性指数矩分析；实际共享 72 参数通过多层 C0 耦合，不因参数少就成为凸优化，也不保证一个梯度方向带来有限步改善。原 actor floor 与共享参数的可达集仍保留，不能借示例抹去它们。

## 7. 源审处理决定

六份 overlay 可继续保持原字。当前发现的是需要写入新协议的范围条件，不是要求修改已审源码：常有理 C0 例与真实 ψ 分开；初值 mode 不由通用 make-owner 隐式迁移；参数顺序用 NAMES；R=0 的新梯度不得因快路省略；费用只在原位置扣；外部 CE 与硬缓存 consumer 均尚未实现。

本审未给新的资格矩阵或执行授权；不改变 root 的发布职责。后续完整 23 块资格应绑定原 Pure8 成功证据和新源，明确其连续叶锚点、native 返回与参数／状态完整链，保持硬质量与真实风险为独立合同。
