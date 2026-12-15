# 固定 Gap 概率律的 Fisher 扰动界与 Encoder/Q24 接合

本稿连接已经验证的 reset 联合概率律与 encoder 参数误差。它证明固定支持坐标上的
Hellinger、总变差及有界风险效用误差界，明确端点模型的时间尺度冗余，并复用原有
196,608 条记录核对 Fisher 恒等式。没有新抽样、模型训练或多模态质量实验。
经验 Fisher 不构成连续参数域上的数值证书。

## 1. 概率空间、路径与适用域

参数顺序为 \(\theta=(v,\mu,\sigma,b,t)\)，域为
\[
\mathcal D=\{b>0,\quad v<b,\quad \sigma>0,\quad t>0,\quad \mu\in\mathbb R\}.
\]
在一个区间冻结这些参数，令
\[
X_s=v+\mu s+\sigma W_s,\quad M_t=\sup_{s\le t}X_s,\quad
N=\max(0,\lfloor M_t/b\rfloor),\quad V=X_t-bN,\quad U=b-V.
\]
这是重复瞬时 reset 的端点模型；它与当前训练 Core 的 interval-end soft write
不同。本稿不把它的定理直接转移到那个 Core 或一个连续自适应控制器。

在共同空间 \(\Omega=\mathbb N_0\times(0,\infty)\) 上，以 counting measure \(\times\,du\)
为支配测度，使用固定 \((N,U)\) 的密度 \(p_\theta(n,u)\) 和 score
\(S_\theta=\partial_\theta\log p_\theta|_{n,u}\)。令 \(a^2=\sigma^2t\)、
\(d_n=(n+1)b-v\)。已有密度为
\[
p_\theta(n,u)=\phi_a(d_n-u-\mu t)(1-e^{-2d_nu/a^2})
\quad\text{if }n=0\text{ or }u<b.
\]
若 \(n\ge1,u>b\)，令 \(d_0=nb-v\)，则
\[
p_\theta(n,u)=\phi_a(d_n-u-\mu t)
e^{-2d_0(u-b)/a^2}(1-e^{-2b(u+d_0)/a^2}).
\]
两支在 \(u=b\) 连续，但 barrier 偏导一般有折点。该点概率为零，生产参考实现
拒绝在该点请求 score。这里的 Fisher 明确定义为
\[
I(\theta)=E_\theta[S_\theta S_\theta^\top],
\]
不是固定 terminal voltage \(V\) 观察坐标的 Fisher。后者的原始 barrier score
在边界处具有无限二阶矩；不能把它替换进本稿的公式。

给定端点 \(\theta_0,\theta_1\)，取直线路径
\(\theta_s=\theta_0+s\Delta\theta\)，\(\Delta\theta=\theta_1-\theta_0\)。
要求整条路径包含在 \(\mathcal D\) 的一个紧子集 \(K\) 中。等价的充分条件是
沿路径有统一正下界 \(b_{\min},(b-v)_{\min},\sigma_{\min},t_{\min}>0\)，以及所有
参数的有限上界。只说“两端在某个紧集里”，却不检查路径，不足以用于任意非凸参数域。
本 \(\mathcal D\) 本身是凸的，所以两个严格内部端点的直线确实满足所需条件。

密度及有限矩来源：reset_gap_law.py，Git blob
1025ab7e0a86d3debfec16744fbcaca5a9070d0f；对应完整推导
RESET_GAP_TRAINING_ZH.md，blob 3d70671fee1c6aefc014b29cbc80ec9002c26f99。
它们的绑定见 fae2b9115538c845130c28d5d8ae79d74e03d5d3。

## 2. Fisher 路径长度控制 Hellinger 与总变差

**定理。** 对上面的路径，使用未除以 \(\sqrt2\) 的 Hellinger 范数，
\[
H(p_0,p_1):=\|\sqrt{p_1}-\sqrt{p_0}\|_{L^2}
\le \frac12\int_0^1
\sqrt{\Delta\theta^\top I(\theta_s)\Delta\theta}\,ds. \tag{1}
\]
若 \(\mathrm{TV}(P,Q)=\frac12\int|p-q|\)，则
\[
\mathrm{TV}(P_0,P_1)
\le H\sqrt{1-H^2/4}\le H,\qquad
\overline\delta=
\min\!\left(1,\frac12\int_0^1
\sqrt{\Delta\theta^\top I(\theta_s)\Delta\theta}\,ds\right)
\tag{2}
\]
是一个总变差上界。使用归一化 Hellinger 定义时，常数需相应调整。

**证明。** 原 score 公式中的 \(k/(e^k-1)\) 位于 \((0,1]\)。在 \(K\) 内，
第一支的 \(d_n\)、第二支的 \(b,u+nb-v\) 均有统一正下界。因此
\[
\|S_\theta(n,u)\|\le C_K(1+n+u)^2.
\]
又有
\[
N\le M_t^+/b,\qquad U\le b+|X_t|+M_t^+.
\]
Gaussian endpoint 与 Brownian maximum 在 \(K\) 内有统一有限的任意阶多项式矩，
故 \(\sup_{\theta\in K}E_\theta\|S_\theta\|^2<\infty\)。这足够保证以下路径导数
可积；无需假设 score 在整个样本空间有界。

对几乎每个固定 \((n,u)\)，函数 \(s\mapsto\sqrt{p_{\theta_s}(n,u)}\) 连续且
分段 \(C^1\)：直线上的 \(b_s\) 对给定 \(u\) 最多穿过一次分支界面。若 \(b_s\)
恒定，则舍弃那个单一 \(u=b_s\) 的零测度集合。因此该函数绝对连续，且几乎处处
\[
\frac{d}{ds}\sqrt{p_{\theta_s}}
=\frac12\sqrt{p_{\theta_s}}\,\Delta\theta^\top S_{\theta_s}.
\]
分支连续性使界面没有跳跃或额外 delta 项。由基本微积分定理和
\(L^2\) Minkowski 不等式，
\[
H\le\int_0^1\left\|\frac{d}{ds}\sqrt{p_{\theta_s}}\right\|_2ds
=\frac12\int_0^1\sqrt{E_{\theta_s}[(\Delta\theta^\top S_{\theta_s})^2]}\,ds.
\]
有限矩已保证右边有限，从而证明 (1)。再由 Cauchy--Schwarz，
\[
\mathrm{TV}\le\frac12
\|\sqrt p_1-\sqrt p_0\|_2\|\sqrt p_1+\sqrt p_0\|_2
=H\sqrt{1-H^2/4}.
\]
这证明 (2)。同一证明对 b 恒定的 C1 参数路径也成立，只需将常向量 Δθ 换成路径速度；下节的 gauge 曲线属于此情形。

若另外得到经过独立认证的统一矩阵上界 \(I(\theta)\preceq B_K I_5\)，则
\(\overline\delta\le\min(1,\sqrt{B_K}\|\Delta\theta\|_2/2)\)。
紧性只证明某个有限 \(B_K\) 存在；本稿的三个经验矩阵没有给出它的认证数值。
坐标单位改变也会改变矩阵特征值；路径二次型应与同一参数坐标中的扰动配套使用。

## 3. 有界下游效用：同时控制概率律与 payoff 变化

固定同一个风险厌恶参数 \(\eta\ge0\)。在共同 gap 空间上，定义
\[
C_\eta(P,R)=
-\eta^{-1}\log E_P e^{-\eta R}\quad(\eta>0),\qquad
C_0(P,R)=E_PR.
\]
设 \(R_0\) 的 essential range 包含在 \([m,m+D]\)，\(D<\infty\)，并且
\(\varepsilon=\|R_1-R_0\|_\infty<\infty\)。这里的范数相对于共同支配测度；
本密度在整个 gap 空间为正。对任何 \(\delta\in[0,1]\) 满足
\(\mathrm{TV}(P_0,P_1)\le\delta\)，有
\[
|C_\eta(P_1,R_1)-C_\eta(P_0,R_0)|
\le \varepsilon+
\frac{\log(1+\delta(e^{\eta D}-1))}{\eta},\quad \eta>0. \tag{3}
\]
在 \(\eta=0\) 时，
\[
|C_0(P_1,R_1)-C_0(P_0,R_0)|
\le \varepsilon+D\delta. \tag{4}
\]

**证明。** 由 monotonicity 和 translation equivariance，
\(|C_\eta(P,R_1)-C_\eta(P,R_0)|\le\varepsilon\)。
对固定 \(R_0\)，令 \(f=e^{-\eta(R_0-m)}\in[e^{-\eta D},1]\)，
\(z_i=E_{P_i}f\)。总变差的振幅界给出
\[
|z_1-z_0|\le(1-e^{-\eta D})\delta,\qquad
\min(z_0,z_1)\ge e^{-\eta D}.
\]
所以
\[
|\log z_1-\log z_0|
\le\log(1+\delta(e^{\eta D}-1)).
\]
三角不等式证明 (3)。令 \(\eta\downarrow0\) 得到 (4)，也可直接用期望的
总变差振幅界证明。这里没有把有限样本估计误差当作分布距离，也不要求两个分布
相互独立。若风险参数本身改变，需要单独增加该变化的分析，不能直接使用 (3)。

**移动 barrier 的 payoff 项不能省略。** 实际 decoder 通常使用 terminal voltage，
故共同空间上的 payoff 应写成
\[
R_\theta(n,u)=r_\theta(n,b_\theta-u,\text{context}).
\]
即使两个 gap laws 很接近，\(b_1\ne b_0\) 仍改变 \(V=b-U\)。
若同一 reward 对 voltage 全域 \(L_V\)-Lipschitz，则仅由该变化带来的误差至多
\(L_V|b_1-b_0|\)。若 decoder、context、encoder 或其他 reward 参数也变动，
必须把这些变动的独立一致误差界一起放进 \(\varepsilon\)。
固定 gap 的 Fisher 不能当作固定 \(V\) 坐标的距离，也不能跳过
\(\partial_b V|_U=1\)。

式 (3) 仅对有界 reward 或已另外证明相应条件的情形有效。
线性 \(rN+qV\) 一般无界，不能凭它在旧实验中有有限指数矩，就套用一个不存在的
有限 \(D\)。本稿不宣称对任意语言、音频、图像或视频的语义效用已有这样的范围或
Lipschitz 证书。多 cell 的边际分布界也不能自动控制耦合的完整 portfolio；
那需要一致的联合/条件概率律与整体 reward 条件。

## 4. 精确时间尺度冗余与 drift Fisher

端点联合 law 只依赖
\[
(v,\ m=\mu t,\ a^2=\sigma^2t,\ b).
\]
例如令 \(s=tr\)，Brownian scaling 给出路径 law
\(X_{tr}\overset d=v+(\mu t)r+(\sigma\sqrt t)B_r\)，\(0\le r\le1\)。
因此对每个 \(k>0\)，
\[
(v,\mu,\sigma,b,t)\longmapsto
(v,\mu/k,\sigma/\sqrt k,b,kt) \tag{5}
\]
保持 \((N,U)\) 的概率律完全相同。

对任意非界面点求导，得到
\[
tS_t-\mu S_\mu-\frac{\sigma}{2}S_\sigma=0,\qquad
S_t=\frac{\mu}{t}S_\mu+\frac{\sigma}{2t}S_\sigma. \tag{6}
\]
于是非零向量
\[
a_\theta=(0,-\mu,-\sigma/2,0,t)^\top
\]
满足 \(I(\theta)a_\theta=0\)，所以 \(\mathrm{rank}\,I(\theta)\le4\)。
没有证明 rank 恰好等于 4；有限样本的近零特征值也不是严格 rank 证书。
沿整个 gauge 曲线，式 (1) 的路径速度二次型恒为零，与相同 law 一致。

由于 \(X=(N+1)b-U\)，密度中 drift 仅出现在 Gaussian 项，
\[
S_\mu=\frac{X-v-\mu t}{\sigma^2}=\frac{W_t}{\sigma},
\qquad I_{\mu\mu}=\frac{t}{\sigma^2}. \tag{7}
\]
给定 endpoint 后的 Brownian bridge maximum law 不依赖 drift；
对 maximum 只保留 count 区间不会新增 drift 信息。这也可直接从两支密度对
\(\mu\) 求导并计算 Gaussian 二阶矩得到。

**算法上的含义。** 若直接对五个物理参数做 Fisher 求逆，会遇到模型固有的奇异方向。
可固定一个时间尺度，或在 \((v,\mu t,\sigma^2t,b)\) 商坐标中构造算法。
加 damping 可改善数值求解，但不能把不可辨识参数变成已辨识量。
这只是该冻结区间的端点 kernel；完整 Core 的其他时间依赖、控制约束、读出或
外部 deadline 可能打破这种冗余，必须逐项审查。

模型中的 \(t\) 不是实际 encoder/decoder 调用数、MAC、GPU 秒或端到端延迟。
沿 (5) 改变 \(t\) 不改变所需采样/score/decoder 算法调用；
不能通过缩短这个模型参数声称实际计算费用已下降。

## 5. b71 主线的三个 Q24 接口不能混用

以下事实固定于 commit b71d226f55a5ce627ee138d9e7294d5f001570e6。

| 接口 | 维度/计算约束 | 数值行为 |
|---|---|---|
| FrozenQ24ProjectionStemV4 | input/output width 各自至多 512；rows 至多 256；active rows × input width × output width 至多 2,000,000 MAC | 整数 dot 使用 nearest/ties-to-even；加 Q24 bias 后 clamp 到 [-8,8] |
| ModalityProjectorV1 | input 至多 4096；output 至多 1024；weight 元素数至多 262144；总 features 含 missing masks 至多 4096 | i128 affine 累加后除以 Q24 scale，整数除法向零截断；输出超范围时拒绝 |
| NDU Z coordinate conversion | driver dimension 1..32、utility dimension 1..8 | 先转换 Z 坐标，再 nearest/ties-to-even；对已转换的 F64 original_z 检查量化误差 |

源码：
[FrozenQ24ProjectionStemV4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs)，
blob 591df9049a51f1ea54a2acbff58fa6e3d5064d2f；
[ModalityProjectorV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-neuron/src/multimodal_stem.rs)，
blob 624e4fcbd86d3d0b6604015db547d0a416b3afa9；
[Z conversion](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-ndu/src/z_conversion.rs)，
blob 23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6。

768 维 embedding 不能直接作为 V4 的一行输入。若改走单个 ModalityProjectorV1，
768 维输入对应的 output 实际至多 \(\lfloor262144/768\rfloor=341\)；
768→512 的 393216 个权重超过其参数上限。这些是不同接口，不能用一个接口的宽度
或舍入承诺替另一个接口背书。

### 5.1 线性压缩不可能自动无损

任意线性 \(A:\mathbb R^{768}\to\mathbb R^k\)，\(k\le512\)，都有
\(\dim\ker A\ge256\)。对任意单位核向量 \(h\)，\(A(x+h)=Ax\)，所以任意后续
decoder \(D\) 至少对 \(x,x+h\) 中一个的重建误差达到 \(1/2\)：
\[
\max(\|D(Ax)-x\|,\|D(A(x+h))-(x+h)\|)\ge1/2.
\]
固定 affine bias 不改变该结论。这里指包含该点对的连续输入域。
若同时要求同一有界 Q24 字母表上的一向量输入/输出，
\(M^{768}>M^k\) 的计数还给出独立的有限精度不可逆性论证。

这不排除受限低维数据流形上的注入映射，也不排除压缩对特定任务已充分。
要声称这些性质，需要该任务的数据与误差证据。分成多个 token/row 可保留总维度，
但它改变 reader 的输入组织、坐标、mask、预算及训练适配条件；
它不是原 768→512 单向量线性投影已经无损的证明。

### 5.2 V4 的半 ULP 只覆盖一项误差

令 \(h=2^{-24}\)，参考 affine 输出为 \(z=Ax+c\)，Q24 表示的输入、权重、
bias 分别为 \(x_q,A_q,c_q\)。V4 实际输出可写为
\[
\widehat z=\Pi_{[-8,8]^k}\!\left(Q_h(A_qx_q)+c_q\right),
\]
其中 \(Q_h\) 是逐坐标 nearest/ties-to-even；对 admitted profile 的整数累加，
每个 dot 的舍入误差至多 \(h/2\)。令 \(\Pi\) 是逐坐标 clipping，利用其
nonexpansiveness，
\[
\|\widehat z-\Pi(Ax+c)\|_\infty
\le h/2+\|A_q\|_{\infty\to\infty}\|x_q-x\|_\infty
+\|A_q-A\|_{\infty\to\infty}\|x\|_\infty+\|c_q-c\|_\infty. \tag{8}
\]
若参考是未 clipping 的 \(Ax+c\)，还须增加
\(\|\Pi(Ax+c)-(Ax+c)\|_\infty\)。clipping 幅度不是半 ULP。
接口没有自动提供“浮点 encoder 到 x_q”的误差，也没有证明 learned projection
保留语义。若需 \(L^2\) 范数，可用 \(\sqrt{k}\) 乘 (8) 的右侧。

ModalityProjectorV1 的向零截断在其自身 admitted affine 值上的误差小于 \(h\)，
不能声称 \(h/2\)。Z conversion 的半 ULP 针对经过坐标转换的 original_z，
不覆盖 whitening solve 的条件数误差，更不覆盖 encoder 压缩。

### 5.3 可接入的合同

令冻结参数 map \(\Phi\) 把已定义 feature 送入五个物理参数。
在明确输入域内，若能提供：

1. 压缩/接口相对于目标参数 map 的一致误差
   \(\varepsilon_{\theta,\mathrm{projection}}\)；
2. 参数 map 的 Lipschitz 常数 \(L_\Phi\)，以及 (8) 等得到的 feature 误差
   \(\varepsilon_z\) 与剩余实现误差 \(\varepsilon_{\theta,\mathrm{impl}}\)；
3. 整条参数路径留在紧内域 \(K\) 的证据；
4. 统一 Fisher 上界 \(B_K\)，以及有界整体 reward 的 \(D,\varepsilon\)；

则
\[
\|\Delta\theta\|_2
\le\varepsilon_{\theta,\mathrm{projection}}+L_\Phi\varepsilon_z+
\varepsilon_{\theta,\mathrm{impl}}
\]
与 (1)--(4) 组成一条明确的分布/效用误差合同。可用受约束参数化维持
\(b,b-v,\sigma,t\) 的正 margin；这不自动验证 learned encoder 的校准或质量。

本稿建立这条合同的数学连接与现有代码边界。未测得或未认证的量保持待解决；
不能拿三个样本矩阵的最大特征值替换 \(B_K\)，也不能把 provenance/digest 匹配
当作语义正确或 portfolio 最优的证明。HIA 可以承载已明确的 kernel、VJP、
固定点格式与成本核算，但本稿没有完成 HIA lowering 或 GPU 一致性执行。

## 6. 已存样本的描述性复算

analyze_gap_fisher.py 在执行本次后处理前冻结为 Git blob
a693d14b69d06509ed037fec8eb9dd4c6dca199e，
SHA256 2e5c748faaca3e924a0aaa7512b4636c1428358f0b16e6f8a37f3ce88a1c3fd6。
它只加载原 v2 的三个 NPZ，核对 bytes、SHA256 和 manifest，
不导入 sampler、production kernel、Torch、模型或 optimizer。
输入数组在设计本分析前已经观察过，故该分析明确属于描述性数据复用，
不是新的前瞻质量试验。

每组 65,536 条记录，累计复用 196,608 条；新增 draws、production kernel calls、
model forwards、training updates 均为零。单线程后处理实际 0.3549 秒。
计算未中心化 \(S^\top S/N\)，保存完整 5×5 矩阵、逐元素样本标准误、
score 均值及所有 signed F64 特征值。累加使用本环境 64-bit mantissa longdouble；
特征值求解明确降为 F64，并且没有把小负值裁成零。
固定的 \(10^{-12}\) scaled tolerance 仅检查浮点代数恒等式；
没有给经验 \(I_{\mu\mu}\) 差异设统计验收阈值。

| seed | \((v,\mu)\)；共同 \((\sigma,b,t)=(.7,.9,.8)\) | empirical \(I_{\mu\mu}\) | exact \(t/\sigma^2\) | 最大 pointwise gauge 残差 |
|---|---|---:|---:|---:|
| 902501 | (-.2,-.6) | 1.622603828910891 | 1.632653061224490 | 1.85095e-15 |
| 902502 | (.15,0) | 1.629140002040319 | 1.632653061224490 | 2.14715e-15 |
| 902503 | (.2,.9) | 1.622030650820104 | 1.632653061224490 | 2.73826e-15 |

按 Gaussian drift score 得到的 \(I_{\mu\mu}\) 估计量精确 IID 标准差为
\(\sqrt{2/N}\,t/\sigma^2=0.0090192191478\)。
三组 observed-minus-exact 除以该标准差分别是 -1.11420、-0.38951、-1.17775；
这些只是观测描述，没有转成置信保证。

三个经验矩阵的全部 signed eigenvalues 分别为：

- 902501: [-2.92101e-16, 0.02056737, 0.09718429, 5.33961193, 7.91795406]。
- 902502: [-8.13335e-17, 0.05894382, 0.84281822, 6.74518903, 10.30780977]。
- 902503: [-8.71925e-16, 0.08475329, 1.80333962, 7.19213376, 17.63473259]。

最大 scaled pointwise gauge 残差为 1.77889e-16；
\(\|\widehat I a\|/(\|\widehat I\|_F\|a\|)\) 最大为 7.23492e-18。
从 endpoint 独立代入式 (7) 与保存的 drift score 差异最大为 1.03173e-15。
近零方向与解析恒等式一致；这些浮点数不是实数区间包络。

完整输出 gap_fisher_analysis.json 冻结为 blob
e33b7558ec569d7ecdd66d553fa38def57f15aac，
SHA256 3d6b15bf9bc982ca30ad2c01eae6440c45bd36a851af2d9b5fe977ff24b8df8f。
它记录全部三个原 NPZ SHA、原 analysis/manifest SHA、物理参数顺序、矩阵、
标准误、恒等式残差、环境和零新增科学账本。独立审阅应直接复算这些已存数组，
无需重抽样或重新执行旧科学网格。

## 7. 闭合范围

已给出固定 gap 坐标下的概率律扰动定理、bounded-reward 效用连接、时间尺度零方向、
drift Fisher 恒等式，以及 b71 两类 Stem 与 Z conversion 的具体兼容边界。
已经执行并保全的结果是已存数据的描述性复算。

后续的 [COMPACT_FISHER_ENVELOPE_ZH.md](COMPACT_FISHER_ENVELOPE_ZH.md)
给出了一个指定紧域上的构造性上界，独立使用 Brownian 路径包络与精确 Fraction：
\(B_K=136216256131/777924\)。在该域内，若五个物理参数各误差至多 \(2^{-25}\)，
则 \(\mathrm{TV}\le13942833/10^{12}\)。这项解析补充不依赖上面的经验特征值，
也不改写已执行复算的结果。其证明 blob 为 80374c311746618651f51b800f58ff17ec0b8046。

仍未闭合：真实 encoder 的压缩/参数误差与进入该紧域的合同、下游 semantic reward
的范围与扰动证书、端点 kernel 的训练 Core 替换、F64/GPU/HIA 一致性、真实多模态
质量与 OOD 泛化。三臂 projected-AdamW 干预有独立协议和执行门，本稿不更改它们，
也不拿概率律的理论界代替质量证据。
