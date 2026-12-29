# 多噪声 2m 子节点 C0：隐式 VJP、单调性与动作 max

本文件只推导实数一阶公式并规定未来数值 ABI。没有执行候选、数值求根、模型、native、FD/VJP 或任何目标读取。已冻结的纯 8 资格和 multinoise 数值 v2 源码均未改变。源码事实的逐件字节身份见 `SOURCE_PINS.json`；接口定义见 `ABI_CONTRACT.json`。

## 1. 固定的问题与独立变量

设正整数 m、固定 h>0，子值按 **j 正支、j 负支** 排列为 c[j,+]、c[j,−]。固定均匀权重 1/(2m)，定义

\[
\mu=\frac1{2m}\sum_{j=0}^{m-1}(c_{j,+}+c_{j,-}),\qquad
z_j=\frac{c_{j,+}-c_{j,-}}{2\sqrt{mh}}.
\]

单步根 y 是

\[
(1+\beta h)y+\kappa h y^3
=\mu+h\ell-\nu h R(z),\qquad \beta,\kappa,\nu\ge0. \tag{1}
\]

本条 VJP 的输入是 children、ell、beta、kappa、nu；h、权重、噪声几何、风险枚举固定。ell 是一个独立的外生输入槽。若调用者让 ell、系数或 children 依赖同一状态/参数，必须在上游把这些分支的余切相加，不能只使用其中一条。

特别是已保存 manufactured 源的 `running` 用已知解构造 ell，其中也出现 BETA/KAPPA/NU。若未来研究“改变这些常量同时重构 ell”的总导数，必须另外加上 ell 的链；本文给的是五组独立输入的偏导。当前数值 v2 没有调用此 VJP。

左边关于 y 的导数

\[
D=1+\beta h+3\kappa h y^2\ge1+\beta h>0.
\]

它从负无穷严格增至正无穷，所以任意有限实数右边有唯一实根；隐函数定理给出下面的导数。无需预先假设根位于原 scalar native 的 [-.35,1] 区间。

## 2. 两个风险的完整一阶导数，包括 z=0

**component**：

\[
R_c(z)=\sum_j\tanh^2 z_j,\quad
g_j=\partial_jR_c=2\tanh z_j\,(1-\tanh^2z_j).
\]

**radial**：令 r=||z||₂，

\[
R_r(z)=\tanh^2r,\quad
g_j=\begin{cases}
2\tanh r\,(1-\tanh^2r)\,z_j/r,&r>0,\\
0,&r=0.
\end{cases}
\]

radial 在原点不是不可微：tanh²r=r²−(2/3)r⁴+O(r⁶)，故风险在 z=0 的梯度为 0，Hessian 为 2I。实现必须在 r=0 分支明确返回 0，不能先计算 0/0 再掩码。非零而很小的 r 也不能无声明直接把梯度截成 0；应使用已固定的稳定 norm/quotient 或有误差约束的连续展开，并保留具体算法身份。

令 q=|tanh s|∈[0,1)，函数 2q(1−q²) 在 q=1/√3 取最大值。因此两种风险均有

\[
|g_j|\le K:=\frac4{3\sqrt3}.\tag{2}
\]

component 的整体 ||g||₂ 可达 √m K；radial 的整体 ||g||₂≤K。这里使用的 child CFL 只需要逐坐标界，不能将这两个整体界混同。component 风险依赖所选噪声坐标基，radial 在正交旋转下不变，二者不是同一个模型。

## 3. 完整隐式 VJP

对 (1) 求微分，固定 h，得

\[
D\,dy=d\mu+h\,d\ell-hy\,d\beta-hy^3\,d\kappa
-hR(z)\,d\nu-\nu h\sum_jg_j\,dz_j.\tag{3}
\]

给任意有限上游 seed b，记 a=b/D。完整余切为

\[
\boxed{\bar c_{j,+}=a\left(\frac1{2m}-\frac{\nu\sqrt h}{2\sqrt m}g_j\right)},\qquad
\boxed{\bar c_{j,-}=a\left(\frac1{2m}+\frac{\nu\sqrt h}{2\sqrt m}g_j\right)},\tag{4}
\]

\[
\boxed{\bar\ell=ah,\quad\bar\beta=-ahy,\quad
\bar\kappa=-ahy^3,\quad\bar\nu=-ahR(z).}\tag{5}
\]

等价的中间余切是 bar(mu)=a、bar(z)=−a nu h g。可用于把实现拆成“隐式根→风险→差分/均值”，但分解条与 (4) 不得重复累加。统一把 coefficient slots 排列为 **ell,beta,kappa,nu**；使用命名字段更安全。没有 h bar、事件权重 bar 或 sigma bar；“固定/未请求”不能伪记为它们的全导数为零。

若最终净值另为 v=y−fee，则从 v 的 seed b 进入上述公式，另有 bar(fee)=−b。不能静默把外扣 fee 置换成 ell，因为 (1) 中 ell 位于隐式逆函数内部。

z=0 时 g=0，所以所有 2m 个 child bar 等于 b/(2mD)，nu bar=0。m=1 时 component 与 radial 相同。一般的 beta/kappa bars 不因 z=0 消失；仅在 y=0 时相应为 0。

## 4. CFL、符号及收缩界

定义单位 seed 的 child 分子

\[
n_{j,\pm}=\frac{1\mp\nu\sqrt{mh}\,g_j}{2m}.
\]

由 (2)，充分条件

\[
\boxed{\nu^2mh\le27/16}\tag{6}
\]

保证 n[j,±]≥0。每对分子和为 1/m，因此

\[
\sum_{j,\pm}\frac{\partial y}{\partial c_{j,\pm}}
=\frac1D\le\frac1{1+\beta h}.\tag{7}
\]

这首先是 **unit seed / 非负 seed** 的符号结论。b<0 时 child bar 非正，不能声称任意 VJP seed 的 child bar 都非负；对一般 b，CFL 下 child bar 的 L1 和为 |b|/D。

严格 CFL 给统一正下界 (1−nu√(mh)K)/(2mD)；等号允许某些 child partial 为 0，旧 scalar adapter 的“非零 seed 必须严格正”的验收不能原封套用。反过来，某个具体受限 child 集即使不满足 (6) 也可能单调；(6) 是全域充分条件，不是每个实际样本的必要门。

固定 ell、系数、h 后沿 child 线段积分，(4)–(7) 给逐分量序保持与

\[
|C_h(c)-C_h(\tilde c)|\le\frac{\|c-\tilde c\|_\infty}{1+\beta h}.
\]

非负且和为 1 的插值再与其复合保持该界。若这些输入/系数随 child 改变，必须重新计入额外链，不能继续沿用这个偏导界。beta=0 时该统一界是 1，不能称严格压缩。

对于保存的 F64 输入，(6) 可把各 word 解为精确二进制有理数，核 **16 nu² m h≤27**，无需对 sqrt 或 4/(3√3) 做普通浮点边界判定。但实数 CFL 证书仍不自动证明普通 F64 算出的每个 bar 非负；临界点需要独立误差/方向区间或显式数值拒绝。不能把负的浮点 bar 夹成 0 来通过。

## 5. 有限 action max 的 tie 和广义导数

设有限动作集合，每个分支 f_a(v) 是相应固定风险/几何/参数下的 C1 根函数，U(v)=max_a f_a(v)。唯一最大分支时，普通导数就是该分支导数。

在 active set I(v)={a:f_a(v)=U(v)} 有多个元素时，

\[
U'(v;d)=\max_{a\in I(v)}\langle\nabla f_a(v),d\rangle,\qquad
\partial_C U(v)=\operatorname{conv}\{\nabla f_a(v):a\in I(v)\}.\tag{8}
\]

有限 C1 分支保证局部 Lipschitz 与该 Clarke 公式。建议实际接口固定 **first-max / 最小 action index**：先保全所有 action 根词，再以严格 `>` 逐项更新 winner；数值相等（包括 +0 与 −0）保持较小 index。反传选该分支给它 b，其余 0，是一个确定的分支/Clarke 选择，**不是所有方向的真实方向导数或唯一 Jacobian**。不得用未声明的 isclose tie 带、softmax、随机 tie 或事后挑对结果有利的分支替代。

也可声明 λ_a≥0、Σ_active λ_a=1 的 tie convex rule，然后给各分支 seed b λ_a；这需要单独固定规则并保存 λ。不能把任何未归一或含负权的“平均”叫合法 max 梯度。b<0 时方向导数是 b·max_active(dot)，并非 max_active(b·dot)。

如各分支满足 CFL，以上非负凸选择仍有 child partial≥0，合计 Σλ_a/D_a≤1/(1+h min_a beta_a)。如果同一个物理 child 经多个 action/index 出现，scatter-add 恰好一次，不可丢弃或重复 alias 路径。有限 max 的函数值稳定性亦满足 max_a L_a，不依赖 tie 选择。

实际保存的是近似 F64 根。F64 相等/first-max 只定义该数值返回的 tie 行为；若要认证它等于实数方程的唯一动作，须有各 action 的真实根包络及严格间隔。当前 `np.maximum` 数值实验没有 max VJP，不因本文获得新的导数资格。

## 6. 根误差、数值 VJP与完整 IEEE 图的区别

实数二分初界 B=|rhs|/(1+beta h) 包含唯一根；48 次理想实数二分宽度≤2B/2^48，中点误差≤B/2^48。若真实方程残差的已证明上界是 epsilon，则 |y_hat−y_star|≤epsilon/(1+beta h)。

当前普通 F64 `residual`/`width` 只是保存的数值诊断，并不是有向实数误差包络；它们不能单独替代上述前提。若在 y_hat 用 D_hat 套 (4)–(5)，这是实数隐式公式在已返回 F64 根的数值影子，不是 48 次比较/where/舍入程序的算法导数，也不自动是精确根导数。源/返回必须清楚标注这一区别。

同理，radial risk 的数学可微不意味着 norm/tanh 库实现、periodic floor/index、action max tie 或 hard codec 可作无条件光滑链。本文不证明参数→生成→离散 payload→真实分数的可微性，不证明完整 IEEE 图，也不声称新的 native 实现已经存在或通过。

## 7. 与一般 covariance native 的关系

在理想均匀 stencil，噪声增量 ΔW=±√(mh)e_j，故 EΔW=0、Cov(ΔW)=hI、cross_j=h z_j。于是实数回归 B C⁻¹ 等于本文 z。**这是该特定解析 stencil 的等式**，不是任意 native 输入的协方差恰好 hI，更不是实际状态增量 covariance 等于 I；物理扩散的 covariance 是 h sigma sigmaᵀ。

将 sqrt 后的 F64 增量、F64 归一权重送入一般 weighted-moment estimator，会实际计算其 C/B/solve；不能把这些结果强制为 hI 或宣称与直接差分式逐词相等。若选择 regression 语义，必须用另一 profile、保存实际 C/B 与相同 factor 的 reverse，并重新验证模型/导数桥。本文的最小新 ABI 明确选择 **direct_stencil**，不改原一般 covariance 库。

## 8. 已核现有实现的具体差距

1. 已保存 scalar binary `ndu-finite-law-numeric.rs` 的 profile 是 driver_dimension=1、utility_dimension=1、Increment、duration_micros=1000000。LINEARIZE 固定两原子；p∈[1/16,15/16]，q必须与F64(1−p)逐字相同；两个 child 在[-.35,1]。它的 ym,yp 是 **minus,plus**，新 stencil 是 **plus,minus**，禁止位置强转。新 h 是精确 F64 模型时间输入，不借旧 integer micros 静默舍入；例如 h=1/128 对应 7812.5 微秒，不是整数。
2. 该 binary 只计算 weighted moments/regression 与其 VJP，**没有 native cubic/tanh C0**。现有 Python `NativeWeightedAdapter` 计算 cubic/risk/系数链，并把 mean/z seeds 送回 native；它是 h=1 的 rho/kappa/amplitude 形式，没有独立 ell 槽。形式对应 rho=beta*h、cubic=kappa*h、amplitude=nu*h 也不授权绕过旧系数/状态/范围准入复用旧 ABI。
3. Rust底层 `FiniteLawLinearizationV1` 本身已有向量 covariance/cross/Z/JVP/VJP；covariance profile 允许 driver dimension 1..32、utility dimension 1..8。不能把 scalar transport 的限制误说成底层库完全没有多维导数。但该事实也不是新 C0 transport/费用/风险/返回资格。
4. 保存的 HIA backend 外部 ABI 是 integer/bool scalar 输入、至多一个 scalar/unit 输出，目录没有 F64/sqrt/tanh 内核。integer gate 可核预算和 host 注册的完整 descriptor token；数值数据仍须留在显式 Runtime/native worker。u64 word 按位运送不等于 HIA 已获得 F64 算术；Q24 不能直接重命名为 F64。
5. `root_live_hia_capability_v1` 中 manifest/backend 内嵌 catalog SHA 为 61325aad…，另保存 language_catalog 内嵌 catalog SHA 为 ca5e51df…。本次分别钉住原件，**没有把两者合成新的同版本部署证明**。未来注册需要一套匹配的实际 manifest/backend/catalog；此差异不阻断当前独立 Python 数值实验。

## 9. 快速外层静审结论

`RUN_NUMERIC_V2.py`（3947 B，3eac7b95…）完整静读并 AST/compile-only。未见所读范围确定执行阻断：实际 pub SHA→3 文件身份→selected runtime→NumPy origin→create-only admission→同源 runpy 顺序清楚。fixed v1 owned 根中的 `first_numeric_v2` 是新结果目录，未覆盖原数值稿。

此结论不宣称运行已经完成。selected runtime 只有解释器和两个 NumPy 文件；CPU220/230、外部240wall、AS2GiB只是上限；前置异常由 normal 原 stderr 保全，不会自动进入候选内 FAILURE。未改变源码、预算、门或作业。
