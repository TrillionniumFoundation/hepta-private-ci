# 非自治 reset / refractory 模型的独立数学复核

**结论：在声明的固定 sigma、x、r、有限 T 和确定漂移函数空间内，未发现必须修正的数学问题。** 已全文只读作者稿，重点独立核对有限计数、全日历 Girsanov、Fréchet 余项、事件测度 TV 以及确定人口反馈的短窗续接。一般点态漂移单调性的反例亦成立。

审阅绑定 `research/hcsn_free_boundary_flow_20261230/NONAUTONOMOUS_RENEWAL.zh.md`，**24406 B，SHA256 `a187b67c385db8e8c8bc0249b99c50b6d9d5b59f8a509879dec880e4efe3dae7`**。全文由只读文件工具取得，完整长度与 SHA 另由文件信息工具核对。该稿为理论文件，包含 44 个编号公式；本次没有执行科学计算、模型、模拟、自动微分或资格，也没有修改任何既有冻结源码或理论稿。

## 1. 固定对象与统一路径函数

固定有限 T、sigma>0、reset 距离 x>0、不应期 r>0。漂移 mu 是确定性 `L²[0,T]` 函数，按日历时间取值；每次 free excursion 首达 0 后暂停 r，再从同一 x 重启。这里 r 是不应期，不是金融贴现率。

在 canonical 空间 `C_0[0,T]` 上令 W 为坐标过程，P0 为零漂移 Wiener law。对一条连续路径 w，定义第一次 release `a_1=0`，并递归定义

\[
\tau_k(w)=\inf\{t\in[a_k,T]:x+\sigma(w_t-w_{a_k})\le0\},
\qquad a_{k+1}=\tau_k+r.
\]

空集合的 inf 为无穷，release 已超窗则不再产生事件。路径连续且 x>0，所以任何有限命中都有 `tau_k>a_k`。这一递归是同一个非预见可测路径函数，**不把 mu 填进路径函数本身**。

相应计数及原子事件测度为

\[
N_T(w)=\sum_k1_{\{\tau_k\le T\}},\qquad
\mathcal N(w,A)=\sum_{\tau_k\le T}1_A(\tau_k).
\]

命中时刻与 deterministic delay 的递归给可测 stopping times，因此对每个 Borel 集 A，`N(w,A)` 可测。这个构造不要求不同日历起点的 free excursion 同分布；mu 非常数时通常没有这种同分布性。

### 计数上界恰为 ceil(T/r)

由每次 free excursion 的严格正持续时间，

\[
\tau_k>(k-1)r.
\]

若 `tau_k<=T`，则 `(k-1)r<T`，因而 `k<=ceil(T/r)`。所以

\[
0\le N_T\le K:=\lceil T/r\rceil.
\]

特别当 T/r 为整数 m 时，最多 m 次，而不是 m+1 次；第一事件不在 0 发生是这一点的关键。`x=0`、允许零时 cascade 或 `r=0` 均不属于这套有界计数论证。T=0 时 K=0，结论退化为零。

## 2. 全日历 Girsanov 与物理 reset 模型

令

\[
L_\mu=
\exp\left\{\frac1\sigma\int_0^T\mu(t)\,dW_t
-\frac1{2\sigma^2}\|\mu\|_2^2\right\},
\qquad dP_\mu=L_\mu\,dP_0.
\]

mu 确定且平方可积，使指数鞅期望为 1；两概率 law 在有限窗上等价。在 P_mu 下

\[
W_t^\mu=W_t-\sigma^{-1}\int_0^t\mu(s)ds
\]

是 Brownian motion。因此同一个路径函数在活跃区间 `[a_k,t]` 上满足

\[
x+\sigma(W_t-W_{a_k})
=x+\int_{a_k}^t\mu(s)ds
+\sigma(W_t^\mu-W_{a_k}^\mu),
\]

正是所定义的日历漂移 free excursion。release 是随机 stopping time，不影响这个路径恒等式。暂停期中的 canonical Brownian 路径仍存在，但其增量在下一次从 release 值相减时被忽略。

所以全日历似然包括暂停期间的 score 也合法；它给统一路径 law 的变换，不需要偷偷把 score 积分范围改成参数依赖的随机活跃集合。较大的日历范数可能使界保守，但不是错误。另一方面，若 drift 是有限随机 cell 相互反馈产生的随机过程，就已经超出这里确定性 Cameron–Martin 参数族的合同。

## 3. 计数期望的真正 Fréchet 导数

定义 `M_T(mu)=E_mu N_T`。给定确定方向 `h in L²[0,T]`，记

\[
I_h^\mu=\sigma^{-1}\int_0^Th(t)\,dW_t^\mu,
\qquad v_h=\|h\|_2^2/\sigma^2.
\]

在 P_mu 下，该 score 是均值 0、方差 v_h 的 Gaussian 变量，且

\[
\frac{dP_{\mu+h}}{dP_\mu}
=\exp(I_h^\mu-v_h/2).
\]

这给方向导数候选 `E_mu[N_T I_h]`，但还须验证 Fréchet 余项，不能只写形式的微分与期望交换。令

\[
R_h=\exp(I_h-v_h/2)-1-I_h.
\]

利用 Gaussian 指数矩，可以逐项得到

\[
E_\mu R_h=0,\qquad
E_\mu R_h^2=e^{v_h}-1-v_h.
\]

因为 `|N_T-K/2|<=K/2`，有

\[
\left|M_T(\mu+h)-M_T(\mu)-E_\mu[N_TI_h]\right|
\le\frac K2\sqrt{e^{v_h}-1-v_h}
=O(\|h\|_2^2).
\]

余项与方向形状无关，只依赖 L² 范数，因此确为 Fréchet 导数，不只是逐方向 Gâteaux 极限：

\[
DM_T(\mu)[h]=E_\mu[N_TI_h^\mu].
\]

又因 `E I_h=0`、`Var(N_T)<=K²/4`，

\[
|DM_T(\mu)[h]|
\le\frac K{2\sigma}\|h\|_2.
\]

因而沿 mu 之间的线段积分还给全局 Lipschitz 界 `|M(mu)-M(nu)|<=K||mu-nu||_2/(2 sigma)`。该常数适用于固定 sigma、x、r、T 的确定漂移族，不是这些其他参数的导数界。

## 4. 期望事件测度：TV 导数与可测性

通过逐集合定义

\[
\Xi_\mu(A)=E_\mu\mathcal N(A)
\]

得到有限正 Borel 测度。对可测 `|f|<=1`，

\[
\int f\,d\Xi_\mu=E_\mu\sum_{\tau_k\le T}f(\tau_k).
\]

下文 TV 是 signed-measure 总变差范数

\[
\|\nu\|_{\rm TV}=\sup_{|f|\le1}\left|\int f\,d\nu\right|,
\]

不是只对集合取 supremum 的 probability-distance 约定。定义 signed measure

\[
D\Xi_\mu[h](A)=E_\mu[\mathcal N(A)I_h^\mu].
\]

有界计数与 `E|I_h|<infinity` 保证可数可加。因为 `|sum_k f(tau_k)|<=K`，

\[
\|D\Xi_\mu[h]\|_{\rm TV}
\le K E|I_h|
\le\frac K\sigma\|h\|_2.
\]

同样，余项为逐集合加权路径测度，并有

\[
\|\Xi_{\mu+h}-\Xi_\mu-D\Xi_\mu[h]\|_{\rm TV}
\le K E|R_h|
\le K\sqrt{e^{v_h}-1-v_h}
=O(\|h\|_2^2).
\]

所以这是到有限 signed-measure 空间的 TV Fréchet 可微，而非仅对每个固定集合分别求导。标量总计数的 `1/2` 来自 `[0,K]` 范围；一般 signed test function 的路径和可取 `[-K,K]`，不能把这个 `1/2` 无条件移到 TV 范数界。

**这里不需要原子随机测度在 TV Banach 空间中 Bochner 可测。** 连续分布的随机 Dirac 测度在 TV 距离下形成不可数分离族，强可测性不能默许。逐集合/测试函数与加权 measure-kernel 构造已经足够定义期望、导数和上述 TV 余项；没有使用该额外假设。

## 5. 事件测度、均值通量、强度和路径梯度

上述结论首先是期望事件测度与固定窗期望计数的导数。若需要密度，可以另外得到一个准确但较弱的说法：零漂移首达时间具有密度，强 Markov 性与固定 r 使后续到达时间是其卷积加确定平移，所以 Xi_0 对日历 Lebesgue 测度绝对连续。P_mu 与 P_0 等价，故 Xi_mu 同样绝对连续；`D Xi_mu[h]` 也对 Xi_mu 绝对连续。因此可选 a.e. 定义的 L¹ 均值通量 `j_mu`，上述 TV 可微等价于密度映射的 L¹ 可微。

仅凭上述 L²/TV 论证，不提供每个 t 上的 j_mu(t) 及其方向导数，也不提供连续、逐点有界或点态数值误差。`d M_t/dt=j_mu(t)` 只在相应的 a.e. 意义下直接成立。作者第7节另改用连续输入的上确界范数，独立微分 Volterra 方程取得更强的连续密度输入导数；这与本节限制相容，不是从 TV 界直接跳到点态结论。

更不能把均值通量自动叫作原随机计数过程在完整 Brownian/state filtration 下的条件强度。连续路径首达时刻是可预告的，条件 compensator 的结构依赖所用 filtration；期望测度的日历密度本身没有证明存在某个 `lambda_t dt` 型条件 compensator。

最后，`E[N_T I_h]` 是 likelihood/score 导数，不是 `E[d N_T/d mu]`。计数与首达路径函数不需要、也没有在本证明中取得逐路径经典导数。这不是可直接对硬事件路径执行 autograd 的证明，不是已实现的梯度估计器，也不提供训练样本复杂度或训练加速结果。

## 6. 导数连续性与确定人口反馈

为使用参数化固定点理论，仅有每点 Fréchet 导数还不够；需要 C¹。该性质可由同一似然直接核对。设方向增量 g，`v_g=||g||²/sigma²`，则

\[
D\Xi_{\mu+g}[h]-D\Xi_\mu[h]
=E_\mu\left[\mathcal N\left\{(L_g-1)I_h
-L_g\langle g,h\rangle/\sigma^2\right\}\right]
\]

按逐集合理解，因而

\[
\|D\Xi_{\mu+g}[h]-D\Xi_\mu[h]\|_{\rm TV}
\le K\left[\sqrt{e^{v_g}-1}\frac{\|h\|_2}{\sigma}
+\frac{\|g\|_2\|h\|_2}{\sigma^2}\right].
\]

右端在 `g->0` 时为 `o(1)||h||_2`。这证明固定路径参数下的导数算子范数连续。

考虑有限人口类型 i 的**确定性均值模型**

\[
\mu_i(t)=a_i(t)+\sum_jW_{ij}
\int_{[0,t]}k_{ij}(t-s)\,\Xi_{\mu_j}(ds),
\]

按作者合同，a_i 属于 C¹，W 有限，sigma_j、x_j、r_j 固定正值，`k_ij in C¹` 且 `k_ij(0)=0`。工作空间为连续漂移，取最大类型的上确界范数。令 `B_ij,T=sup_{0<=s<=T}|k_ij(s)|`，由 `||h||_2<=sqrt(T)||h||_infinity`，反馈映射全局 Lipschitz 常数不超过

\[
L=\max_i\sum_j|W_{ij}|B_{ij,T}K_j(T)\sqrt T/\sigma_j.
\]

有限事件总质量使反馈部分有界。事件测度及其导数绝对连续、k(0)=0 又使滤波输出为 C¹，所以映射确实把连续函数空间映到自身。L<1 时 Banach 压缩给唯一有限窗确定漂移，且可以使用逆 `I-D_mu F` 的收敛 Neumann 级数。

该模型使用的是期望事件 measure，属于所定义的确定人口均值闭环。它没有证明有限个随机 cell 的真实边际 law 满足同一方程；随机耦合一般携带相关性和随机输入，不能用每个边际的期望事件测度替代而不另作闭合证明。

## 7. 全局 L 不小时的短窗续接

假设 `k_ij in C¹[0,T]` 且 `k_ij(0)=0`。选 deterministic 小段长度 `delta<min_j r_j`。对两个在 `[0,a]` 有相同漂移前缀的候选，只改变后续 `[a,a+delta]` 的漂移。

过去事件是前缀可测量，后段 score 的条件均值为零，所以过去事件 measure 对这种 **suffix 方向** 的导数为零。段内每条路径最多一个新事件；无论段首还在 refractory，还是已有任意活跃位置，这一点都由事件间至少 r 的间隔保证。因此对新事件 measure，上一节的 K 可换成 1。

在 t 属于该段时，新事件卷积只使用 lag 不超过 delta 的 kernel。令

\[
B_\delta=\max_{ij}\sup_{0\le s\le\delta}|k_{ij}(s)|
\le\delta\max_{ij}\|k'_{ij}\|_\infty.
\]

段内漂移映射的充分压缩常数为

\[
\ell_\delta\le\max_i\sum_j|W_{ij}|
B_\delta\sqrt\delta/\sigma_j.
\]

它趋于零，可选择统一小段使 `ell_delta<1`，然后用有限多个小段覆盖 T。尾段较短时仍适用同一上界。各段唯一解连成唯一有限窗确定漂移；段首 state/age 的共同分布由已解前缀隐含确定，不需要假设它是一次新鲜独立 reset。

这既不要求全窗 L<1，也不把段内压缩误称为全时域统一稳定性。全窗逆的条件数或参数敏感性仍可能随时长、权重和 kernel 增大。

### 参数切向不能丢掉前缀

按作者第8.4节，a、W 对参数共同 C¹，而 kernel、sigma、x、r 固定，反馈映射共同 C¹。分段线性化中，当前段的未知 suffix 切向由 `(I-D_suffix F)` 的局部逆求出；**此前已解前缀的切向是非零已知 forcing，必须保留。** “过去项导数为零”只对同前缀的 suffix 变化成立，不适用于改变 a/W 后整个前缀也变化的全局方向。

有限段的这种因果下三角递推给局部参数可微和有界线性逆。它不能仅凭上述固定路径 Girsanov 推导，自动扩展为 sigma、x、r、移动边界或 reset 规则的导数；这些变化改变了被加权的路径函数，需要另行证明。

## 8. 作者其余关键构造与单调性反例

### 8.1 两时刻核、密度与守恒

首达 Fortet 分解使用的是首次触界之后仍继续演化的自由过程终点事件。系数只依赖日历时间，所以对触界时刻条件化后使用 `m_mu(v,t)` 正确；不能仅用总窗平均漂移替换整个路径条件。

作者由该分解先取得 L¹ 首达密度，再将核写成 `1/2+(k-1/2)` 并微分，得到二类 Volterra 方程。独立核对了源项 `g=2 partial_t P` 与核 `ell=-2 partial_t k` 的符号、时间幂次及 sigma 系数。弱奇异界

\[
|\ell(v,t)|\le\frac{3\|\mu\|_\infty}{\sigma\sqrt{2\pi}}(t-v)^{-1/2}
\]

成立；其迭代的 Gamma 分母界同时支持连续空间存在与 L¹ 唯一性识别。于是即使源项 g 有负值，求得的解仍是实际非负首达密度，而不是把 g 本身错误当作概率密度。

连续的是加权核 `sqrt(t-v) ell(v,t)`，原核不在普通闭三角连续空间；作者已正确区分。连续输入范数下的 g、加权核及其 Fréchet 导数，由固定 x>0 的对角 Gaussian 衰减和有界平均算子控制。因此其第7节的强密度导数是独立的连续空间结论，有相应证明路径。

非自治 renewal 的有限和来自每次算子作用至少推迟 r，而非恒漂移的距离可加。`R^ceil(T/r)=0` 包括整数边缘，后者剩余积分域为零测集。初始无事件 cohort 加唯一最后事件的分解给质量 1，活动/不应期的流出流入抵消；没有静默重新归一化，也没有每个窗口重置全部人口。

年龄 hazard 的陈述明确只针对观察事件历史的 filtration，因此不与第5节对完整 Brownian/state filtration 的限制冲突。活动密度的边界通量式也以边界迹存在为条件；更基本的事件核定义没有依赖未经证明的经典边界迹。

### 8.2 点态漂移反单调性确实失效

作者反例取 `x=r=1, T=21/10`。零噪声构造的两漂移只在最早 `[0,1/10]` 不同，且始终 `mu_minus<=mu_plus`。逐段积分给出：

| 路径 | 首次命中 | release | 其后关键状态 | 窗内计数 |
| --- | --- | --- | --- | ---: |
| 较低漂移 | 1/10 | 11/10 | 正漂移段使距离从 1 增至 9；末尾负漂移仅降至 7 | 1 |
| 较高漂移 | 9/10 | 19/10 | release 后在负漂移 -10 下于 2 再命中 | 2 |

这里的关键不是一次 excursion 的比较失败，而是较早事件改变了不应期跳过哪一段后续输入。所有命中横穿边界，较高漂移的末次命中距 T 有正间隔，较低漂移的活动未命中部分也有正安全余量。

共同非负光滑 mollifier 配合保持顺序的常值端点延拓，保留两漂移的点态顺序。充分小的平滑使累计漂移一致接近原构造，有限次 reset 的横穿与未命中余量保证上述计数稳定；可得到固定有界 C-infinity 漂移，而不是只停留在分段不连续例子。

再对这两个固定光滑漂移取共同 Brownian 路径，`sup|sigma W|->0` 几乎必然。release 时间随先前横穿命中连续变化，其后的噪声增量仍受 `2 sup|sigma W|` 控制；有限步递归保持计数趋于 1、2。每条路径始终有 `N_T<=3`，故有界收敛推出：存在严格正且足够小的共同 sigma，使

\[
E_{\mu_-}N_T<E_{\mu_+}N_T,
\qquad\mu_-\le\mu_+.
\]

因此这个存在性反例没有把零噪声结果冒充固定正扩散模型；正 sigma 是最后一步的真实数学结论。但它没有给出一个已执行或已算定的数值 sigma，不应添加这种实验表述。

这一结果阻止把恒漂移标量的单调反解直接推广到任意时变输入权重。它不否定某些另行证明的特殊输入族可能单调，也不由导数存在自动推出一般目标可达、逆唯一或权重编辑保持性。

## 9. 审阅判断与尚未取得的结果

| 对象 | 独立判断 | 仍不能声称 |
| --- | --- | --- |
| 固定 x、sigma、r 下的统一 reset 路径函数 | 合法，暂停期不破坏全日历变测度 | 参数依赖路径函数可无条件共用同一 score |
| `K=ceil(T/r)` 与端点 | 严格正 excursion 时间保证，整数端点无多余事件 | x=0 cascade 或 r=0 使用同一有限界 |
| L² 漂移到期望计数 | Fréchet C¹、显式余项及 `K/(2 sigma)` 界成立 | 单路径硬触界可直接 BP |
| L² 漂移到期望事件测度 | TV C¹ 与 `K/sigma` 界成立；无 Bochner 强可测假设 | 随机原子 measure 在 TV 下逐路径可微 |
| 连续输入到连续首达/renewal 密度 | 作者另行 Volterra 推导成立 | 仅凭 L²/TV 就有点态或任意时间阶光滑 |
| 因果平滑的确定人口反馈 | 全窗充分小增益与短段续接成立 | 有限随机 cell 边际精确闭合、全时域统一条件数 |
| a/W 固定点参数导数 | 共同 C¹、保留前缀切向时成立 | 自动获得 x/sigma/r 或移动边界导数 |
| 一般时变输入的计数单调性 | 作者的反例成立 | 复用恒漂移唯一反解或普适闭式权重解 |
| 数值与训练 | 本次没有执行 | 稳定求解器、浮点误差包络、低方差估计或训练优势 |

本审阅不新增数值资格计数，不改变既有 568 项 renewal 实验，也不把有限窗的函数空间结论扩大成一般长期半阶尾或全时间正谱表示。作者对此保留的开放项与其已经证明的范围一致。
