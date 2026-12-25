# 三类递归算子的可核查常数

状态：SOURCE ONLY。所有 D_w 包含当前固定历史的真实状态链；子值槽单独求偏导。常数服务于 THEORY_ZH.md 的 (C4)，不直接充当整个根目标的参数光滑常数。

## 1. 仿射折扣算子

令
\[
F(w,v)=\sum_iq_i(w)[r_i(w)+\beta_i(w)v_i].
\]
公共阶段收益可并入各 r_i。于是
\[
\alpha_i=q_i\beta_i,\quad
\kappa=\sup_v\sum_iq_i|\beta_i|,\quad L_\alpha=0,
\]
\[
D_vk[u]=\sum_i[\beta_iD_wq_i+q_iD_w\beta_i]u_i,\quad
L_k\le\sum_i\|\beta_iD_wq_i+q_iD_w\beta_i\|_2.
\tag{P1}
\]
若 0≤β_i≤β_max，则 κ≤β_max。证明是直接求导及三角不等式；奖励项与子值无关，故不进入 L_k。若 q、β 都不依赖 w，则 L_k=0；不能只因“算子仿射”就忽略变化的概率/折扣链。

## 2. 固定风险的 entropic certainty equivalent

取固定 τ>0、q_i>0、Σq_i=1，定义
\[
F(w,v)=-\tau^{-1}\log\sum_iq_i(w)e^{-\tau v_i},\qquad
p_i=\frac{q_ie^{-\tau v_i}}{\sum_jq_je^{-\tau v_j}}.
\]
这里 p 是 tilted probability，不是实际生成到达概率。直接求导得
\[
\alpha=p,\quad \kappa=1,\quad
H=D_v\alpha=-\tau[\operatorname{diag}(p)-pp^\top].
\tag{P2}
\]

**命题 P1（∞→1 常数）。** \(\|H\|_{\infty\to1}\le\tau\)，因此可取 \(L_\alpha=\tau\)，且这个统一常数可达到。

**证明。** 对 \(\|u\|_\infty\le1\)，令随机变量 U 以 p_i 概率取 u_i。则
\[
\|Hu\|_1=\tau\,E|U-EU|
 \le\tau\sqrt{\operatorname{Var}(U)}
 \le\tau.
\]
最后使用 E U²≤1。二点 p=(1/2,1/2)、u=(1,−1) 达到等号。沿任意子值线段积分即给 α 的 Lipschitz 界。有限资格中的几个点不代替本证明。

记 \(s_i=D_w\log q_i\)。固定子值求 w 导数，
\[
k=-\tau^{-1}\sum_ip_is_i,\qquad
D_vk[u]=\operatorname{Cov}_p(s,U).
\tag{P3}
\]
因此
\[
L_k\le\frac12\operatorname{diam}\{s_i\}
=\frac12\max_{i,j}\|s_i-s_j\|_2.
\tag{P4}
\]

**证明。** 任取 Euclidean 单位向量 a，
\[
|a^\top D_vk[u]|
\le\sqrt{\operatorname{Var}_p(a^\top s)\operatorname{Var}_p(U)}
\le\frac{\max_i a^\top s_i-\min_i a^\top s_i}{2}
\le\frac{\operatorname{diam}\{s_i\}}2
\]
当 \(\|u\|_\infty\le1\)。其中方差的区间界来自
E[(X−min X)(max X−X)]≥0。对 a 取上确界，再沿子值线段积分，得 (P4)。也可用较松的 \(\max_i\|s_i\|_2\) 作 L_k。τ 在 (P3) 中抵消，但这不表示风险增大不改变整个根问题或梯度数值条件。

若 q 由 softmax logits ℓ 给出，\(s_i-s_j=D_w\ell_i-D_w\ell_j\)，可从 logit 导数差取得常数。q 接近零时，任意给定 Dq 的 score 可能无界；需要另有统一控制。q 的公共参数方向不应重复计算。

上述式子固定 τ，且没有随 w 变化的 child reward shift。添加公共 a(w) 不改变两个子值 Lipschitz 常数；可变 τ、分支奖励/状态变换或另外的显式 w 依赖，则须把对应直接项重新推入 k。也不能把 (P2) 的 τ 当作 \(\nabla_wJ\) 的 Lipschitz 常数。

## 3. 一般隐式单根

设 \(R(y,w,v)=0\) 在声明域上选择唯一的 C² 根 \(y=F(w,v)\)。以下导数界在所需根图及子值线段统一成立，且 \(|R_y|\ge m>0\)。取
\[
B_v\ge\|R_v\|_1,\quad B_w\ge\|R_w\|_2,\quad
\kappa=B_v/m,\quad K=B_w/m.
\]
隐式微分给 \(\alpha=-R_v/R_y,\ k=-R_w/R_y\)。令
\[
M_{vv}\ge\|R_{vv}\|_{\infty\to1},\
M_{yv}\ge\|R_{yv}\|_1,\
M_{yy}\ge|R_{yy}|,
\]
\[
M_{wv}\ge\|R_{wv}\|_{\infty\to2},\qquad
M_{wy}\ge\|R_{wy}\|_2.
\]
则可取
\[
L_\alpha\le
\frac{M_{vv}+2M_{yv}\kappa+M_{yy}\kappa^2}{m},
\tag{P5}
\]
\[
L_k\le
\frac{M_{wv}+M_{wy}\kappa+K(M_{yv}+M_{yy}\kappa)}{m}.
\tag{P6}
\]

**证明。** 把 \(\alpha\) 视为列向量，
\[
D_v^2F=-\frac{
 R_{vv}+R_{vy}\alpha^\top+\alpha R_{yv}
 +R_{yy}\alpha\alpha^\top}{R_y}.
\]
外积的 ∞→1 范数至多两个向量的 1 范数之积，得到 (P5)。
对 \(k=-R_w/R_y\) 沿子值方向 u 求导，分子有
\(R_{wv}u+R_{wy}\alpha^\top u\)，分母变化有
\(R_{yv}u+R_{yy}\alpha^\top u\)。应用上述范数界得到 (P6)。

若只保存方程残差 \(\delta=R(\widehat V,w,\widehat v)\)，需要真实选定根和 \(\widehat V\) 之间的整段上都有 \(|R_y|\ge m\)，才能用均值定理得 \(|r|\le|\delta|/m\)。仅在根点测到非零 R_y 不够；在错误根或跨分支区间不能套用。把导数评估在 \(\widehat V\) 而非精确选定根，还需额外导数误差项。根唯一性、符号/分支与有限精度误差分别记账。

## 4. 既有有理 implicit profile

保留 [finite_oracle.py](../recursive_reach_adjoint_20261221/finite_oracle.py) 的 polynomial profile：
\[
F(w,v)=
 \frac{a(w)+\sum_iq_i(w)[v_i+\gamma(w)v_i^2-f_i(w)]}
 {1-\chi(w)},\quad D=1-\chi>0.
\]
在 \(0\le v_i\le M,\gamma\ge0\) 上，
\[
\kappa\le\frac{1+2\gamma M}{D},\quad
L_\alpha\le\frac{2\gamma}{D},
\]
\[
L_k\le
\frac{(1+2\gamma M)\sum_i\|D_wq_i\|_2+
 2M\|D_w\gamma\|_2+\kappa\|D_w\chi\|_2}{D}.
\tag{P7}
\]
证明：\(\alpha_i=q_i(1+2\gamma v_i)/D\)，对子值和 w 分别求导。f_i、a 的直接导数不依赖 v；若它们也依赖子值，须重新推导。该算子可能放大误差，(P7) 没有强行令 κ<1。

## 5. 预声明有限资格的保守有理常数

此节只给未来微型资格的解析域，不是运行结果。固定 φ=1/2，唯一求导参数 w=θ∈[1/4,3/4]。沿既有树，
\(h_\emptyset=w/4,\ h_{na}=(h_n+w+a)/4\)，所以 0≤h≤1、0≤D_wh≤1/3。
二分概率 \(p=(1+\phi+h)/4\) 满足 p、1−p≥3/8，\(|D_wp|\le1/12\)。

| Profile | κ | L_k | L_α | 使用的范围 |
|---|---:|---:|---:|---|
| affine | 32/33 | 1/3 | 0 | 既有两个有理折扣，状态与概率全链 |
| entropic | 1 | 2/9 | 1 | τ=1；score 绝对值≤2/9 |
| implicit | 8 | 76/21 | 3/14 | 真实与 critic 子值均在 [0,32] |

affine 的 β≤32/33、\(|D_w\beta|\le1/6\)、Σ|D_wq|≤1/6，代入 (P1) 得表中界。entropic 直接由 (P2)–(P4)；2/9 是保守界，不宣称在这个具体树上达到。

implicit 有 \(\gamma\le3/32,\ D\ge7/8,\ |D_w\gamma|\le1/48,\ |D_w\chi|\le1/12\)。
M=32 时 \(1+2\gamma M\le7\)，所以
κ≤8、L_α≤3/14，
\(L_k\le[7/6+4/3+2/3]/(7/8)=76/21\)。

真实叶值在 [1,3]，a≤1/4、费用非负，上界按树高可依次用 3、5、9、20；这是直接代入
\((1/4+m+3m^2/32)/(7/8)\) 的保守界。
叶下界≥1，内部 a≥1/8、最大 fee=3/32、γ≥0、D≤1，也保持值≥1。
计划 critic 的仿射扰动幅度≤3/32，因此 implicit 真值、近似值和连线均落在 [0,32]。
entropic 使用正有理指数见证，值本身可为负，不套用这个 [0,32] 域。
这些常数只对明确的微型 profile/单参数范围有效，不迁移到真实 decoder、自由风险参数或无限时域。
