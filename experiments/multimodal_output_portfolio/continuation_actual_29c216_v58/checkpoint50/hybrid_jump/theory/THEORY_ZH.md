# 概率约束 NDU 的扩散与有限强度跳跃生成元

状态：数学稿，等待独立审阅及固定有限算术实验。本文未运行模型、求解器或项目函数。本文接续支持集终稿 `47d227d452ab182b8c5339d2bf283eb1f44acbb7bacdb1ef481bf4c5740e1273`，补充纯扩散局部一致性假设不能覆盖的稀有跳跃情形。

## 1. 定义与结论

固定有限正概率 \(\pi_k>0\)，\(\sum_k\pi_k=1\)，有限标量 \(z_k\) 满足 \(\sum_k\pi_kz_k=0\)。记 \(\kappa=\sum_k\pi_kz_k^2\)。固定有限个跳跃类型 \(j=1,\ldots,J\)，名义强度 \(\lambda_j>0\)，跳后价值增量 \(r_j\in\mathbb R\)，\(\Lambda=\sum_j\lambda_j\)。允许 J=0。风险参数 \(\beta\ge0\) 是外生给定参数。

在 \(\sum_k\pi_k\eta_k=0\)、\(\mu_j\ge0\) 下定义

\[
N(\eta,\mu)=\sum_k\pi_k\eta_k^2+\sum_j(\mu_j-\lambda_j)^2/\lambda_j,
\]
\[
\mathcal F_\beta(z,r;\pi,\lambda)=\min_{N\le\beta^2}
\left\{\sum_k\pi_k\eta_kz_k+\sum_j\mu_jr_j+
\beta-\sqrt{\beta^2-N(\eta,\mu)}\right\}.
\tag{1}
\]

当 \(\beta=0\)，唯一可行点为 \(\eta=0,\mu=\lambda\)，所以 \(\mathcal F_0=\sum_j\lambda_jr_j\)。当 \(\beta>0\)，存在唯一最优点且 \(N^*<\beta^2\)。令 \(\tau=\sqrt{\beta^2-N^*}>0\)，则

\[
\eta_k^*=-\tau z_k,\qquad\mu_j^*=\lambda_j(1-\tau r_j)_+.
\tag{2}
\]

对严格正跳跃强度支持集 \(B=\{j:\mu_j^*>0\}\)，令

\[
M_B=\beta^2-\sum_{j\notin B}\lambda_j,\qquad
A_B=1+\kappa+\sum_{j\in B}\lambda_jr_j^2.
\tag{3}
\]

唯一正确支持集满足 \(M_B>0\)，且

\[
\tau=\sqrt{M_B/A_B},\qquad
\mathcal F_\beta=\sum_{j\in B}\lambda_jr_j+\beta-\sqrt{M_BA_B}.
\tag{4}
\]

B 可以为空，因为未跳跃的主体概率仍趋近于一；有限单步算子的完整概率支持集不能为空。两者不可混用。

## 2. 存在性、严格球内与唯一性

可行集包含 \((0,\lambda)\)，且由有限维二次约束有界、闭合，因而紧。连续目标取得最小值。

若最优点满足 \(N=\beta^2\)，向 \((0,\lambda)\) 混合比例 \(\varepsilon>0\)，得到 \(N_\varepsilon=(1-\varepsilon)^2\beta^2\)，非负及零均值约束均保持。线性项变化为 \(O(\varepsilon)\)，平方根项变化为 \(-\beta\sqrt{2\varepsilon-\varepsilon^2}\)，后者在足够小的 \(\varepsilon\) 下严格占优，矛盾。因此最优点严格在球内。

采用坐标 \(\sqrt{\pi_k}\eta_k\)、\((\mu_j-\lambda_j)/\sqrt{\lambda_j}\)，N 成为欧氏范数平方。球内函数 \(-\sqrt{\beta^2-\|x\|^2}\) 的 Hessian 是

\[
I/\tau+xx^\top/\tau^3,
\]

正定。加上线性项并限制到凸可行集后仍严格凸，故最优点唯一。

## 3. KKT 与有理支持判定

零均值约束乘子为 \(\nu\) 时，\(\eta_k\) 一阶条件是 \(z_k+\eta_k/\tau+\nu=0\)。按 \(\pi\) 求平均得 \(\nu=0\)，所以 \(\eta_k=-\tau z_k\)。非负变量的互补条件为

\[
r_j+\frac{\mu_j-\lambda_j}{\lambda_j\tau}-s_j=0,
\quad s_j\ge0,\quad\mu_j\ge0,\quad s_j\mu_j=0.
\]

于是活跃坐标为 \(\mu_j=\lambda_j(1-\tau r_j)>0\)，非活跃坐标满足 \(\tau r_j\ge1\)，证明 (2)。代回 N 得

\[
N^*=\tau^2\left(\kappa+\sum_{j\in B}\lambda_jr_j^2\right)+\sum_{j\notin B}\lambda_j.
\]

结合 \(\tau^2=\beta^2-N^*\) 得 (3)–(4)。反过来，满足这些式子及下面支持条件的候选满足全部 KKT，因凸性就是唯一最优点。

按 r 排序并保留完整并列组。所有非正 r 必须活跃。其余条件为

\[
\begin{array}{ll}
j\in B,\ r_j>0:&M_Br_j^2<A_B,\\
j\notin B:&r_j>0,\quad M_Br_j^2\ge A_B.
\end{array}
\tag{5}
\]

阈值相等意味着零强度，归入非活跃集合；同值组不可拆分。所有候选均为完整值组前缀，包括空前缀，最多 J+1 个。唯一性说明恰有一个候选通过。

对有理输入，\(\kappa,M_B,A_B\) 和 (5) 均为有理量。闭式值只需包围 \(\sqrt{M_BA_B}\)；强度与导数需要另一个 \(\sqrt{M_B/A_B}\)。可沿用 Q96 端点平方与相邻网格检查，读取端不需要构根。本文未预填实际执行结果。

## 4. 有限概率算子的局部一致性

取 h>0 且 \(h\Lambda<1\)，定义完整名义概率

\[
p_k^h=(1-h\Lambda)\pi_k,\qquad p_j^h=h\lambda_j,
\tag{6}
\]

k 与 j 为不相交的主体/跳跃索引。设有限价值数据满足

\[
v_k^h=V+\sqrt h\,z_k+h a_k+o(h),\qquad
v_j^h=V+r_j+o(1),
\tag{7}
\]

各余项对固定有限索引一致。概率约束单步 NDU 为

\[
G_h^+(v^h)=\min_{q\ge0,\,\sum q=1,\,d(q\|p^h)\le h\beta^2}
\left\{q\cdot v^h+h\beta-h\sqrt{\beta^2-d(q\|p^h)/h}\right\}.
\tag{8}
\]

则有

\[
\lim_{h\downarrow0}\frac{G_h^+(v^h)-V}{h}
=\sum_k\pi_k a_k+\mathcal F_\beta(z,r;\pi,\lambda).
\tag{9}
\]

若主体余项为 \(O(h^{3/2})\)，跳跃余项为 \(O(\sqrt h)\)，固定数据下归一化误差为 \(O(\sqrt h)\)，故 (8) 的未归一化余项为 \(O(h^{3/2})\)。常数允许依赖固定参数与有限索引，不主张在风险参数或最小名义强度趋零时统一。

### 4.1 可行域精确变换

对任意完整概率 q，令 \(\mu_j=q_j/h\)，并写

\[
q_k=\pi_k\left(1-h\sum_j\mu_j+\sqrt h\,\eta_k\right),
\qquad\sum_k\pi_k\eta_k=0.
\tag{10}
\]

在总概率为一的约束下，这是双向唯一变换。直接展开得到精确恒等式

\[
\frac{d(q\|p^h)}h=D_h(\eta,\mu)
=\frac{\sum_k\pi_k\eta_k^2+h(\Lambda-\sum_j\mu_j)^2}{1-h\Lambda}
+\sum_j\frac{(\mu_j-\lambda_j)^2}{\lambda_j}.
\tag{11}
\]

还须保留 (10) 中每个括号非负。由于 \(D_h\ge N\)，变换后可行域包含于 (1) 的固定紧域。该紧域上 \(D_h-N=O(h)\)，主体概率括号在足够小 h 时一致严格为正：\(\eta_k\) 和总强度均有统一有限上界。

若 \(\beta>0\)，(1) 唯一最优点有固定正球内余量，所以它在足够小 h 时满足 \(D_h<\beta^2\)。这给出上界所需的真实可行点，不需要裁剪负概率或归一化。若 \(\beta=0\)，(11) 强制 \(\eta=0,\mu=\lambda\)，与名义概率精确一致。

### 4.2 目标夹逼与最优点收敛

由 (7)、(10) 和 \(\sum\pi z=0\)，在固定紧域上一致有

\[
\frac{q\cdot v^h-V}{h}
=\sum_k\pi_k a_k+\sum_k\pi_k\eta_kz_k+\sum_j\mu_jr_j+o(1).
\tag{12}
\]

由于 \(D_h\ge N\)，

\[
\beta-\sqrt{\beta^2-D_h}\ge\beta-\sqrt{\beta^2-N}.
\]

因此在较小可行域取最小值得到 (9) 的下界，误差由 (12) 控制。上界在 (1) 的唯一球内最优点计算；该点的平方根分母有正下界，惩罚差为 \(O(h)\)。结合 (12) 即得极限。加强余项假设后，(12) 误差为 \(O(\sqrt h)\)，给出所述速率。

有限 h 的最优点变换后都在固定紧域内。任一收敛子列的极限，由 (12) 和已证最优值上下界，必须达到 (1) 的最小值。唯一性说明整个序列收敛。因此 \(q_j^{h,*}/h\to\mu_j^*\)，主体零均值扰动收敛到 \(\eta^*\)。极限强度为零不意味着每个有限 h 的对应概率已精确为零。

## 5. 纯扩散与稀有跳跃反例

J=0 时 \(\tau=\beta/\sqrt{1+\kappa}\)，

\[
\mathcal F_\beta=-\beta(\sqrt{1+\kappa}-1),
\]

恢复纯扩散项。所有跳跃均活跃时，

\[
\mathcal F_\beta=\sum_j\lambda_jr_j-
\beta\left(\sqrt{1+\kappa+\sum_j\lambda_jr_j^2}-1\right).
\tag{13}
\]

式 (13) 必须满足所有 \(\tau r_j<1\)，不能脱离此条件用于任意输出增量。

取一个主体原子和一个跳跃原子，\(z=0,\lambda=1,r=1,\beta=2\)。正确支持 B 为空，\(\tau=\sqrt3\)，故 \(\mathcal F_2=2-\sqrt3\)。有限算子取 \(p^h=(1-h,h)\)、\(v^h=(0,1)\)。当 \(0<h\le1/4\)，最优概率为 \((1,0)\)，精确值为

\[
G_h^+/h=2-\sqrt{4-1/(1-h)}\longrightarrow2-\sqrt3.
\tag{14}
\]

其支持条件为 \(4(1-h)^2-(1-h)\ge1\)，在上述区间成立。若错误地允许负概率，均值方差表达式会给出

\[
G_h^{\mathrm{signed}}/h=3-2\sqrt{2-h}\longrightarrow3-2\sqrt2.
\]

两个一阶极限不同，差为 \(2\sqrt2-\sqrt3-1>0\)。概率 O(h)、价值跳跃 O(1) 的稀有事件，其概率非负边界可以保留在一阶生成元中；纯扩散结论不能外推为该边界必然消失。

## 6. 包络导数与支持切换

固定正 \(\beta,\lambda\) 时，唯一最优点连续依赖参数，并局部保持球内正余量。非负约束不随 z、r 改变，故包络导数为

\[
d_z\mathcal F=\sum_k\pi_k\eta_k^*\,dz_k,\quad\sum_k\pi_kdz_k=0,
\qquad\partial_{r_j}\mathcal F=\mu_j^*,
\]
\[
\partial_\beta\mathcal F=1-\beta/\tau,\qquad
\partial_{\lambda_j}\mathcal F=\frac{1-(\mu_j^*/\lambda_j)^2}{2\tau}.
\tag{15}
\]

后一式来自保持独立优化变量 \(\mu\) 固定时的恒等式 \(\partial_\lambda[(\mu-\lambda)^2/\lambda]=1-\mu^2/\lambda^2\)。改变正 \(\lambda\) 时，最优点周围球内目标光滑、非负约束固定，因此包络计算有效。

这些表达式在支持阈值两侧连续：\(\mu=0\) 时，活跃侧强度导数 \(r-\tau r^2/2\) 与非活跃侧 \(1/(2\tau)\) 在 \(\tau r=1\) 处相等，故得到 C1；这不推出二阶光滑。扩散变量采用等价欧氏坐标时，\(\nabla_z\mathcal F=-\tau z\)。固定正 \(\lambda\)，当 \(\beta\downarrow0\) 时所有跳跃最终活跃，右风险导数为

\[
\partial_{\beta+}\mathcal F\big|_0=1-\sqrt{1+\kappa+\sum_j\lambda_jr_j^2}.
\]

固定 \(\pi,\lambda,\beta\) 时，可行域不随 (z,r) 改变，(1) 是一族仿射函数的下确界，故对 (z,r) 凹。它对每个 r 单调，因为 \(\mu_j\ge0\)。z 的相应欧氏/加权范数 Lipschitz 常数可取 \(\beta\)；r 的无穷范数常数可取 \(\Lambda+\beta\sqrt\Lambda\)，由

\[
\sum_j\mu_j\le\Lambda+\sqrt\Lambda\left(\sum_j(\mu_j-\lambda_j)^2/\lambda_j\right)^{1/2}
\]

得到。式 (15) 是极限生成元的导数；本文未交换 h 趋零与参数求导，不把它记作有限算子梯度一致收敛定理。

## 7. 自由优化风险参数的退化

固定生成过程参数时，\(0<\tau\le\beta\)，所以 \(\partial_\beta\mathcal F\le0\)。若 \(\kappa>0\) 或至少一个 r 非零，名义点不是线性项的一阶最优点：扩散零均值方向或正强度内部方向可给严格下降。唯一最优点因而偏离名义点，\(\tau<\beta\)，风险导数严格为负。

若把 \(\beta\in[0,\bar\beta]\) 也当自由变量，并仅最大化同一 NDU，最优选择为 \(\beta=0\)。前稿有限算子有相同现象：固定 p、v、h 且 v 非常值时，\(\partial_\beta G^+=h(1-\beta/\tau)<0\)。风险偏好须外生给定或受独立校准约束；不能把偏好改变算成模型质量提高。固定 v 时关于 h 的偏导，也不是完整前向过程随时间变化后的总导数。

## 8. 多模态控制接口与后续验证

编码器状态须容纳影响未来转移和效用的信息：输入上下文、已输出内容、预算、合法动作及 Reset 后保留的请求记忆。外层控制 a 决定前向潜变量动力学、有限强度跳跃律、计算分配和立即成本；内层 (1) 的 \(\eta,\mu\) 是风险调整下的最小化变量，不能直接当作外层最优输出分配策略。

对光滑测试值函数和固定有限跳跃类型，可取

\[
\overline a=V_t+b_a\cdot\nabla V+\tfrac12\operatorname{tr}(\sigma_a\sigma_a^\top D^2V),
\quad z=\sigma_a^\top\nabla V,\quad r_j=V(t,\Gamma_{a,j}(s))-V(t,s).
\]

式 (9) 给出光滑测试函数上的一步局部一致性。若另有动态规划、比较原理和稳定性条件，候选控制方程将包含 \(\overline a+\mathcal F_\beta\)，以及外层动作极大化、立即成本与折扣项；这些额外全局理论未在本文中假定已证明。

随机有限强度跳跃适用于概率 O(h) 的事件。每步必然产生一个 token，或控制器立即选择的确定性 Reset，不自动满足该假设：前者保留离散 Bellman/事件时间描述，后者保留显式 Reset/干预算子、费用和可达状态。真实 DS 的确定性 Reset 未被本文替换成 Poisson 事件。

后续固定实验应保存有限概率原件、所有候选支持、生成元区间、h 网格上的有限值独立区间和全部失败。覆盖支持切换、并列阈值、正负跳跃、纯扩散、零风险及稀有跳跃反例。实际算术、原生 HIA 浮点和完整多模态训练资格仍未取得。
