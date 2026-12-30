# R357 两篇数学稿独立同行复核

## 结论与范围

对固定原稿 d928aa23d4b50cf841b32e34f2f338571f316b01（条件联合律、M1–M9）及 c05b9c7c7272efcc6b0911ca4e6c0d3018d1dedb（扩散极限、C1–C3）逐式复核后，未发现 M1–M9 的误差系数、C1 的方差缩放、C2–C3 的障碍符号或完整协方差项需要修改。

有两处应在发布前明确：

1. **扩散稿 §6 的近似递推还必须留在误差界覆盖的 continuation 域内。** 仅在合法输入上有单步误差 \(\varepsilon_h=o(h)\)，不能控制一个已经离域的后继。下文给出一状态、零风险、零费用的精确反例，并给出投影到原不变盒的最小补正。这个缺项不否定 §5 的精确转移网格收敛。
2. **M8 的“最优 selector 是合法最优反馈”需要区分 Bellman 最优与实际交付。** 无限期中，优势为零时一直继续可以每步都达到 Bellman 最大值，却永不 STOP。有限期在终端强制 STOP；无限期在零优势处规定 STOP，则有限状态下可以直接用 M6–M7 证明有限期望决策次数。

另有一个非阻断的表述加强：奇偶联合律反例已经否定“全部一二阶矩决定任意非线性 continuation”。若要把“两个 NDU 不同”明确解释为本稿带 STOP 锚定的整个 backup，也应给出不会把差异截成同一个 STOP 值的 incumbent。下文给出 \(g=-1\) 的具体选择。

本报告只做纸面推导、原文读取及内容身份核验。没有执行 PDE、SDE、模型、采样、参考入口、NDU 求根、优化器或任何 H 请求；没有修改两份原稿或普通 Git refs。反例中的分数是解析展示，不是新增计算实验。E+ 已完成的 saved-only 审阅另有完整交付，不与本稿的数学范围混同。

## 1. 固定对象与已读范围

| 原稿 | 完整 Git blob | 字节数 | SHA256 |
|---|---|---:|---|
| 条件核 / encoder | d928aa23d4b50cf841b32e34f2f338571f316b01 | 9202 | 6fb2afdf24c5d0b9cd70fcba7eef7d1fd3d61b8097c26999837ce69a4399db11 |
| 连续扩散 / STOP | c05b9c7c7272efcc6b0911ca4e6c0d3018d1dedb | 12068 | 31ab80b37edda1d3e61db28c5b3bd29811d4537dda7d2c9b5239b9141b5311ee |

两件均全文读取、UTF-8 长度及 SHA256 接合。M1–M9、C1–C3、比较、扩盒、终端、实现误差、跳跃与 first-passage 各节均在本次范围内。原文所述既有实验只是范围声明；本次没有重新验证其实际产物，也没有用这些历史实验代替数学假设。

两篇使用的是 STOP 锚定偏好
\[
g+\psi_\delta(R_{\delta,P}(V)-g-c),\qquad
\psi_\delta(x)=\max\{0,H_\delta^{-1}(x)\}.
\]
它与不锚定的 \(H_\delta^{-1}(R-c)\) 是不同目标。以下核验始终保持前者；不存在把新目标回写到旧实验的操作。

## 2. 共同基本引理：风险权重、STOP 和压缩系数

令 \(Y_\theta=Y+\theta D\)，整条线段的值均在同一长度至多 \(B\) 的区间。记
\[
m_\theta=E Y_\theta,\qquad
s_\theta=\sqrt{1+\operatorname{Var}(Y_\theta)/\delta}.
\]
对固定条件概率律，直接微分得到
\[
\frac{d}{d\theta}R_{\delta,P}(Y_\theta)
=E\!\left[
\left(1-\beta\frac{Y_\theta-m_\theta}{s_\theta}\right)D
\right].
\]
括号内的权重密度均值为 1；当 \(\beta B\le1\) 时非负。因此：

- \(Y\le Z\) 且二者属于这个共同盒时，\(R(Y)\le R(Z)\)；
- 沿二者线段积分，\(|R(Y)-R(Z)|\le\|Y-Z\|_\infty\)；
- 常数平移满足 \(R(Y+\xi)=R(Y)+\xi\)。

第二点无需把一个端点先平移出合法盒再调用单调性；直接对共同盒内的线段积分即可。这里“固定律”不可删：不能把随 \(\theta\) 改变的转移核或参数误差藏进同一个方向导数。

\(H_\delta'(A)=1+\delta\rho+\delta\lambda\tanh A\)。在整个实线上它至少为 \(1+\delta(\rho-\lambda)>0\)，所以逆存在。但本稿更强的
\[
\operatorname{Lip}(\psi_\delta)\le(1+\delta\rho)^{-1}
\]
来自 STOP 截断：负输入分支恒为零；正输入对应 \(A\ge0\)，因而 \(\tanh A\ge0\)。不能把该常数无条件用于未截断、负优势处的逆函数。

若 \(V\in[g,0]\)，则 \(R(V)\le EV\le0\)。继续分支为正时，写 \(r=R(V)-g-c>0\)，有 \(A=H_\delta^{-1}(r)\ge0\) 且 \(H_\delta(A)\ge A\)，于是
\[
g+A\le g+r=R(V)-c\le0.
\]
STOP 分支给下界 \(g\)。因此精确算子是 \(\mathcal D=\{g\le V\le0\}\) 上的自映射，且统一压缩系数为
\[
\alpha=(1+\delta_{\min}\rho)^{-1}.
\]
这同时核对了 M1–M9 的 Banach 域和扩散稿逐时层的稳定性。共同合法动作、合法 STOP、非负总费用及相同 profile 是这些结论的实质前提。

## 3. M1–M5：条件核、费用、固定点与动作约简

### 3.1 M1 的 TV 常数成立

TV 取 \(\sup_A|P(A)-Q(A)|\)，并非总绝对质量差。对值域长度 \(B\) 的固定函数，期望差界为 \(B\varepsilon\)。

方差恒等式
\[
\operatorname{Var}_P(V)=\min_{a\in[-B,0]}E_P(V-a)^2
\]
正确，因为极小点 \(a=E_PV\) 仍在区间内。每个平方函数落在 \([0,B^2]\)，故两个关于同一紧区间的极小值相差至多 \(B^2\varepsilon\)。不需要分别估计二阶矩与均值平方，也没有漏掉额外的系数 2。

有理化风险平方根给
\[
\delta|\sqrt{1+v_P/\delta}-\sqrt{1+v_Q/\delta}|
=\frac{|v_P-v_Q|}{\sqrt{1+v_P/\delta}+\sqrt{1+v_Q/\delta}}
\le\frac12 B^2\varepsilon.
\]
所以 \(L_B=B+\beta B^2/2\) 对全部 \(\delta>0\) 一致。该结论需要完整条件核的 TV 控制，不能由当前有限 frozen critics 的矩区间推出。

### 3.2 M2 的 Hausdorff 量词正确

对任一真核选一个邻近模型核给出一个方向；交换两个集合再给另一方向。由于集合非空紧、有限状态上的风险连续，距离与极小可取得；即使改成未取得的 inf，也可用任意小逼近误差再取极限。

两侧比较必须保留同一个状态、动作、STOP、持续时间及偏好参数。费用差 \(\chi\) 是总费用误差，不是未乘持续时间的费率误差。扣费用后经 \(\psi\)、再经 inf/max，得到
\[
e_T=\alpha(L_B\varepsilon+\chi).
\]
不要求、不应推断极小核一定在一个概率多面体的顶点。风险对概率律并非一般的线性目标。

原稿关于额外 score 误差 \(\zeta\) 和最终逆/截断误差 \(\xi\) 的扩展
\(\alpha(L_B\varepsilon+\chi+\zeta)+\xi\)
是合法的充分界；其同时要求全域一致误差及返回值仍在 \(\mathcal D\)，这一限定应在扩散稿 §6 同样保留。

### 3.3 M3–M4 正确

用精确算子压缩和统一算子差，
\[
\|V^\star-\widehat V^\star\|
\le\alpha\|V^\star-\widehat V^\star\|+e_T.
\]
共同初值时逐步误差满足 \(e_{n+1}\le\alpha e_n+e_T\)。若 \(\widetilde V\in\mathcal D\) 且模型 residual 至多 \(r\)，则真 residual 至多 \(r+e_T\)。三式分别得到原 M3、有限步几何和及 M4，没有额外策略性能结论。

### 3.4 M5 是受限 STOP 问题的值界

在 \(\widehat V^\star\) 处选择模型最大动作，保留该动作和 STOP，故模型受限算子仍固定 \(\widehat V^\star\)。对受限问题重复 M2–M3 后，两次误差相加为 \(2e_T/(1-\alpha)\)。

真实受限算子逐点不超过真实完整算子；从共同下界 \(g\) 迭代，再取压缩极限，得到真实受限最优值不超过完整最优值。这证明了原 M5 的非负差和上界。

这不是“固定一个任何时候都执行该动作的策略”的界。原稿 §3 已明确保留 STOP，范围写法正确；这里不需要另加一个虚假的策略评价资格。

## 4. M6–M7：近似势函数与真实交付

M6 给每个真实允许的条件核
\[
E_P\widetilde V-g-c
\ge R_{\delta,P}(\widetilde V)-g-c
\ge H_\delta(\widetilde A)-\eta.
\]
减去 \(\widetilde V=g+\widetilde A\) 得
\[
E_P\widetilde V(S')-\widetilde V(s)
\ge\delta\rho\widetilde A+
\delta\lambda\log\cosh\widetilde A+c-\eta
\ge\kappa>0.
\]
此处 \(\beta,\lambda,c\ge0\) 和继续时 \(\widetilde A\ge a_0\) 均被使用。

设 \(\tau\) 为第一次选择 STOP 之前的继续行动次数。对每个 \(j<\tau\)，条件于真实公开历史应用上述漂移；乘 \(\mathbf1_{\{j<\tau\}}\)，对 \(j=0,\ldots,n-1\) 求和取期望：
\[
\kappa E(\tau\wedge n)
\le E\widetilde V(S_{\tau\wedge n})-\widetilde V(S_0)
\le B.
\]
这里每个有限停止和都合法，不先假设 \(\tau\) 可积。单调收敛得到 M7。结论是决策次数；若还要秒数，须有实际可核的单步时长上界，之后才能乘该上界。费用和模型误差不能从 M6 中省略。

## 5. M8–M9 与一个必须明确的 selector 规则

### 5.1 算子与值函数部分成立

对任一压缩函数 \(v\)，\(Jv=v\circ\phi\) 的均值与方差只依赖 \(\phi_\#P\)。同一 fiber 上的 STOP、动作标签、费用、时钟一致，且完整推前核集合相同，故 M8 逐点成立。history/action 矩形性与可拼接性保证这种逐状态核集合对应所声明的递归控制问题；如果真实模型另有跨期共用、不可重选的隐藏参数约束，不能用当前 rectangular 集合替换。

\(\phi\) 满射到 \(\phi(\mathcal S)\)，所以 \(J\) 保持 sup 范数。有限期以共同终端 \(g\) 归纳；无限期提升压缩固定点并用完整算子的唯一性。M9 则只需把压缩模型固定点提升到完整合法盒，使用完整算子的压缩性和一次交织误差。真实完整最优值本身不必先假设可以压缩。

### 5.2 无限期 Bellman 平局不自动交付

原 M8 后的“压缩状态上的最优 selector 也是完整问题的合法最优反馈”，若被读作已经保证物理 STOP，需要补规则。

反例：一个状态，一个继续自环；\(g=-1,c=\beta=\lambda=0,\rho>0,\delta>0\)。对 \(v\in[-1,0]\)，
\[
Tv=-1+\max\left(0,\frac{v+1}{1+\delta\rho}\right),
\quad V^\star=-1.
\]
在 \(V^\star\) 处，STOP 与继续均达到最大值。总选继续的 selector 满足 Bellman 平局，却有 \(\tau=\infty\)，不能据此声称交付过输出。

最小补正：

- 有限 horizon 保留终端强制 STOP；
- 无限期规定 \(V^\star=g\) 时选择 STOP；
- 只在 \(V^\star-g>0\) 时选择达到最大值的继续动作。

由于状态有限，如存在继续状态，
\(a_\star=\min\{V^\star(s)-g(s):V^\star(s)>g(s)\}>0\)。
正优势处所选最大动作满足 M6 且 \(\eta=0\)，因此
\[
E\tau\le B/(\delta_{\min}\rho a_\star).
\]
若没有继续状态，则立即 STOP。这样把 Bellman 最优、合法反馈和实际停止三者接在一起；M8/M9 的公式不变。

### 5.3 一二阶矩反例的锚定版本

奇偶三位分布的全部一、二阶矩与原文一致，非线性
\(V=-\mathbf1_{\{111\}}\)
在两律下的均值/方差分别为 \(0,0\) 与 \(-1/4,3/16\)。加入独立公平第四位并移位，不改变这一识别失败。

若 incumbent 取 \(g=0\)，STOP 可以将两个负 continuation 差异都截为零。因此，原文“两个 NDU 不同”宜明确首先指风险 backup，或加入一个锚定参数选择：取根 \(g=-1,c=0,\lambda=\beta=0,\delta\rho=1\)，则 \(H_\delta(A)=2A\)，完整锚定值分别为
\[
-1+\tfrac12=-\tfrac12,\qquad
-1+\tfrac38=-\tfrac58.
\]
这严格展示同全部模态一二阶矩也不能决定该动态 backup。它不反对对固定线性暴露仅用均值/协方差计算本风险。

## 6. 扩散稿 C1–C3：矩缩放与障碍的独立核验

### 6.1 Itô 展开足以支持 C1

在紧环面上取一个局部周期提升。对有界 \(C^{1,2}\) 测试函数和固定短步动作，写
\[
\varphi(t+h,X_{t+h})-\varphi(t,x)=A_h+M_h,
\]
\[
A_h=\int_t^{t+h}(\varphi_t+\mathcal L^a\varphi)(r,X_r)\,dr,\qquad
M_h=\int_t^{t+h}D\varphi(r,X_r)^\top\sigma(r,X_r,a)\,dW_r.
\]
有界系数及连续导数在紧域上一致连续，所以
\[
EA_h=h(\varphi_t+\mathcal L^a\varphi)(t,x)+o(h),
\quad E M_h^2=h|\sigma^\top D\varphi(t,x)|^2+o(h).
\]
又有 \(\operatorname{Var}A_h=O(h^2)\)，交叉项至多 \(O(h^{3/2})=o(h)\)。这给出原稿的均值与方差展开，且有限动作、紧时空使余项一致。无需把漂移积分误当成确定量。

\[
\operatorname{Var}(\varphi_{next})/h
=|\sigma^\top D\varphi|^2+o(1)
\]
代入平方根后，风险仍是 \(h\) 量级，得到 C1。这里没有多出来的 \(1/2\)，也不能省略方差除以 \(h\) 的缩放。

完整协方差确实由
\[
|\sigma^\top D\varphi|^2
=D\varphi^\top(\sigma\sigma^\top)D\varphi
\]
进入风险。举一个局部 jet：同一 Brownian 驱动下 \(\sigma=(1,1)^\top\)、梯度 \((1,-1)\)，真实该项为零；若擅自去掉协方差只保留两个边际方差，则变成 2。这是一项解析的接口反例，说明逐模态风险求和不等于当前目标。

### 6.2 C2 的 STOP 残差与 C3 符号正确

由于动作有限且 \(\psi_h\) 递增，
\[
\max_a\psi_h(s_a)=\psi_h(\max_a s_a).
\]
令 \(A=V-g\)。若 \(A>0\)，必须有 \(H_h(A)=\max_a s_a\)；若 \(A=0\)，必须有 \(\max_a s_a\le0\)。这与原
\[
\min\{A,[H_h(A)-\max_a s_a]/h\}=0
\]
完全等价。

将 C1 代入，\(A=\varphi-g\) 的零阶项取消，留下
\[
-\varphi_t-\max_a\left[
\mathcal L^a\varphi-\rho(\varphi-g)
-\lambda\log\cosh(\varphi-g)
-\beta(\sqrt{1+|\sigma^\top D\varphi|^2}-1)-c_a
\right].
\]
因此 C2–C3 的 min、时间导数、费用和风险符号一致。

当前对 \(v\) 的写法只要求 \(g\) 连续/空间 Lipschitz，不需要 \(g_t,Dg,D^2g\)。只有另行给 \(g\) 足够光滑性，才能把方程改写成优势 \(A=v-g\) 的微分方程；不能在目前假设下形式求导后再声称等价的经典方程。

## 7. 比较原理：原条件可以闭合，需按其结构使用

令 PDE 的非时间部分为
\[
F(t,x,r,p,X)=\min_a\left\{
-b_a\cdot p-\tfrac12\operatorname{tr}(a_aX)
+\rho(r-g)+\lambda\log\cosh(r-g)
+\beta(\sqrt{1+|\sigma_a^\top p|^2}-1)+c_a
\right\},
\quad a_a=\sigma_a\sigma_a^\top.
\]

具体结构核验如下：

1. 对 \(r\) 的单调斜率至少 \(\rho-\lambda>0\)，对 \(X\) 退化椭圆。障碍项本身也递增。
2. 空间 doubling 取 \(p=k(x-y)\)。风险的空间差由
\[
\beta|\sqrt{1+|\sigma_x^\top p|^2}-\sqrt{1+|\sigma_y^\top p|^2}|
\le\beta L_\sigma k|x-y|^2
\]
控制。这里比较使用同一时间，不把仅时间连续误用成 \(k\) 倍时间 Lipschitz。
3. 相容矩阵 jets 下，扩散项由 \(Ck\|\sigma_x-\sigma_y\|^2\) 控制；漂移空间差同阶。\(g,c\) 的剩余项由统一空间模数控制。
4. 若 subsolution 减 supersolution 在极限有严格正差，后者的障碍不等式和 \(g\) 连续性保证前者的接触点处于继续区。因此可以在该点使用 PDE 不等式，而非把两个障碍分支混减。
5. 严格时间惩罚及有序终端排除初始时间接触；倒置时间后，标准抛物 jets 比较给出矛盾。环面避免了未声明的空间边界条件。

这些是对本 Hamiltonian 的结构核对。所需抛物比较工具见 Crandall–Ishii–Lions 原刊 pp.48–49 的 Theorems 8.2/8.3；本次独立读取了两页正文和页面图像，而非仅网页摘要。[CIL]

该比较不要求 \(\sigma\sigma^\top\) 正定，也不使用 \(\sigma^{-1}\)。有限动作、统一空间 Lipschitz、连续终端/障碍和共同有界类不可删。如果换成一般控制集，需要相应紧性/统一性；如果换成跳跃或 reset 边界，必须重新验证相应的非局部/边界比较。

## 8. 扩盒、一致性和终端：补足可执行的证明细节

### 8.1 受限盒单调性不能直接冒充全空间单调性

一般单调格式定理要求在相应测试/比较函数类上有单调性，并且一致性允许小常数偏移。Barles–Souganidis 原刊 §2 的假设 (2.2)–(2.5)、Theorem 2.1 及其证明明确包含这些步骤；本次读取了原刊 pp.275–276 的完整相关页面。[BS]

本稿采用 \(\beta B<1\)，可以选固定 \(\eta>0\) 使
\[
\beta(B+2\eta)<1.
\]
这为下面的局部证明提供了足够余量，故未发现此处需要增强模型假设。

### 8.2 接触测试函数可留在扩盒

取上半松弛极限的严格局部上接触，接触值属于 \([-B,0]\)。缩小邻域后，使测试函数局部落在 \([-B-\eta/4,\eta/4]\)。在更外侧光滑接到常数 \(\eta/2\)，可令它在局部 annulus 中只向上修改，并在远处严格高于全部网格值。这样可将局部接触选择成全局网格最大点。

下接触类似，向下接到 \(-B-\eta/2\)。严格局部接触和外部余量使接触点仍收敛到原点；接触附近的全部 jets 未改变。随后由接触点定义的常数偏移 \(\xi_h\to0\)，使修改后的测试函数加 \(\xi_h\) 与真实网格值在当前点相等，并在下一层保持比较次序。对小 \(h\)，所有参与风险比较的值仍在 \([-B-\eta,\eta]\)。

这一步是受限盒版本半松弛论证的关键。不能选一个远处任意高的测试函数，再未经核对就引用原 \(\beta B\) 单调门。

### 8.3 \(\xi/h\) 确实相消

风险平移等变给 \(R_h(\varphi_{next}+\xi)=R_h(\varphi_{next})+\xi\)。所以归一化残差中的额外项恰为
\[
\frac{H_h(A+\xi)-H_h(A)-\xi}{h}
=\rho\xi+\lambda[\log\cosh(A+\xi)-\log\cosh A].
\]
其绝对值不超过 \((\rho+\lambda)|\xi|\)，与 \(\xi/h\) 无关。障碍项只多 \(\xi\)，也随 \(\xi\to0\) 消失。这是精确恒等式，不需要假设 \(\xi=o(h)\)。

### 8.4 修改远处测试函数不会污染局部一致性

有界漂移/扩散给一步位移四阶矩 \(O(h^2)\)。在固定接触邻域外的概率因此为 \(O(h^2)\)。两个有界测试函数只在该处不同，则均值及二阶矩差为 \(O(h^2)\)，方差差亦为 \(O(h^2)\)。

风险对方差的 Lipschitz 常数不超过 \(\beta/2\)，不含 \(1/h\)。因此 risk 值差仍为 \(O(h^2)\)，进入残差后除以 \(h\) 为 \(O(h)\to0\)。这说明光滑扩盒修改与原局部 jet 的 C1–C2 一致性相容。

在最大接触点，下一层真实值不大于平移测试函数；残差对 continuation 反单调，故测试残差不大于零。最小接触点方向相反。结合上一节的常数平移一致性，得到相应 sub/supersolution。这里只使用固定短步动作，未宣称该一步 Taylor 展开已覆盖短步内部重新观察并改变动作的策略。

### 8.5 终端界成立

精确值满足
\[
T_hV\le \max\{g,\max_a E_aV\},
\]
因为风险/费用非负扣减，且正优势反解不超过正部。迭代右侧可由普通受控最优停止值支配；每个剩余 horizon 内的分段适应控制仍有统一有界系数。

对任意剩余总时长 \(\tau\)，BDG 型二阶/一阶估计给
\[
E\sup_{r\le\tau}|X_{t+r}-x|
\le C(\sqrt{\tau}+\tau).
\]
故
\[
0\le V_n^h(x)-g(t_n,x)
\le\omega_g(\tau)+C(\sqrt{\tau}+\tau).
\]
此界比较的是实际总时长，而非把“剩余步数乘一个不明 duration”当作时钟。它保证半松弛极限在 \(t=T\) 取共同终端 \(g(T,\cdot)\)。

因此，在原紧环面/有限动作/固定短步 SDE/严格单调余量等条件下，原稿 §5 的精确时间网格收敛论证可以闭合：稳定、上述 sub/supersolution、终端和比较给共同连续极限，紧时空上得到一致收敛。这里没有假设离散非线性 NDU 算子具有精确半群性质，也没有宣称任意非单调神经近似或 HIA 二进制自动继承它。

## 9. §6 的实际缺项：合法输入误差并不保证后继仍合法

### 9.1 反例

固定一个状态、\(g=-1\)，\(c=\beta=\lambda=0\)，\(\rho>0\)。精确算子为
\[
T_h(u)=-1+\max\left(0,\frac{u+1}{1+\rho h}\right),
\quad u\in[-1,0].
\]
精确终端及每一步值均为 \(-1\)。

定义近似算子
\[
\widehat T_h(u)=
\begin{cases}
T_h(u)-h^2,&u\in[-1,0],\\
-2,&u\notin[-1,0].
\end{cases}
\]
它在全部合法 continuation 上满足
\(\sup_{u\in[-1,0]}|\widehat T_h(u)-T_h(u)|=h^2=o(h)\)。

但是从同一终端 \(-1\) 开始，第一步为 \(-1-h^2\)，第二步为 \(-2\)。第二步误差为 1，并非原几何式给出的 \(h^2(1+\alpha_h)\)。因此，若“在合法 continuation 上有误差界”没有同时约束近似迭代本身，原 §6 的累计界不成立。该反例不用风险、不用求根误差、不用不同模型或随机数据。

### 9.2 最小修正和证明

令各时层合法盒
\[
\mathcal D_n=\{f:g(t_n,\cdot)\le f\le0\}.
\]
增加条件：近似算子 \(\widetilde T_{h,n}\) 将
\(\mathcal D_{n+1}\) 映到 \(\mathcal D_n\)，并且在前者上统一满足单步误差 \(\varepsilon_h\)。

一个明确的充分实现是把原近似输出投影为
\[
\Pi_n f=\max\{g(t_n,\cdot),\min(0,f)\},\qquad
\widetilde T_{h,n}=\Pi_n\widehat T_{h,n}.
\]
\(\Pi_n\) 在 sup 范数下非扩张，且固定每个精确输出。因此原合法输入上的误差界仍然成立，所有近似后继均合法。对共同终端，
\[
e_n\le\varepsilon_h+\alpha_h e_{n+1},\qquad e_N=0,
\]
从而得到原稿的几何和。又
\[
(1-\alpha_h)^{-1}=\frac{1+\rho h}{\rho h},
\]
所以 \(\varepsilon_h=o(h)\) 足以使累计误差消失。该补正不改精确模型；若实际实现没有这样的投影或其他不变域证明，就不得把此条件视为已经满足。

若终端本身另有误差，应另加
\(\alpha_h^{N-n}e_N\)。若误差给在归一化 Bellman residual 而非单步值空间，需要针对该残差/障碍分支另行换算，不能直接把同一数代入。

## 10. TV / Wasserstein、jump 与 first-passage 范围

### 10.1 W1 代替 TV 的条件正确

原子近似与具有密度的扩散律可能在 TV 上互相奇异；这不否定其弱收敛。对统一 \(L\)-Lipschitz 且值在 \([-B,0]\) 的 continuation，任一耦合给均值差 \(LW_1\)。平方函数
\((V-a)^2\) 的 Lipschitz 常数至多 \(2BL\)，再取共同区间上的最小，得到方差差 \(2BLW_1\) 和风险差
\[
L(1+\beta B)W_1.
\]
原文保留了“统一 Lipschitz 类”的限制，正确。不能据此宣称覆盖整个有界盒，或未经证明就把某个训练 critic 的正则性推广到所有网格值。

### 10.2 jump 只给了所声明的矩一致性

在有界强度的有限活动、不补偿 jump 表示及相应良定/连续条件下，漂移生成元增加一阶跳差，方差率增加跳差平方积分。一次跳跃的 \(O(h)\) 概率确实使该平方项保留在极限风险中。

这里没有继承局部 PDE 的比较与网格收敛；非局部比较、控制核连续性和相应边界需要另证。原稿已经正确限制了这一范围。

### 10.3 first-passage reset 不能用任意独立 Poisson 代替

原稿列出的停止资格、reset 映射、费用、耗时、reset 后 incumbent 和非爆炸条件是必要接口。边界关系
\(\max\{g,v(Rx)-k\}\)
只能用于其所说的“允许 STOP 或立即确定性 reset 并扣同口径总费用”的语义；有 holding time、强制 reset、随机 reset 或连续自由干预时，不能沿用该公式。原稿没有声称已闭合这些一般情形，本审阅也不扩大范围。

## 11. 逐项结论表

| 项目 | 独立结论 | 发布动作 |
|---|---|---|
| M1 TV / 方差 / scaled-risk 常数 | 成立，完整条件律与共同值域不可少 | 原式保留 |
| M2 Hausdorff / 费用 | 两向量词与 \(\alpha\) 正确 | 保留全域及不变盒条件 |
| M3 / M4 | 固定点、有限步、residual 系数正确 | 原式保留 |
| M5 | 受限动作且保留 STOP 的值界成立 | 不改称任意冻结策略性能 |
| M6 / M7 | 逐真实历史漂移与有限期望决策次数成立 | 物理秒数另计 |
| M8 | 交织与值相等成立 | 补无限期零优势 STOP selector |
| M9 | 近似提升成立 | 不删共同合法动作 / 时钟 / STOP |
| 奇偶矩反例 | 原矩与非线性 continuation 结论成立 | 可加 \(g=-1\) 锚定例 |
| C1 | 均值、方差率、风险一阶系数正确 | 保持完整协方差 |
| C2 / C3 | min 障碍和全部符号正确 | 不形式微分仅 Lipschitz 的 \(g\) |
| 比较原理 | 给定结构条件可闭合 | 保留紧环面与有限动作等前提 |
| 扩盒 / \(\xi/h\) | 可闭合，精确取消成立 | 本报告补足局部化步骤 |
| 终端与精确网格 | 终端一致性及半松弛结论成立 | 不扩大为任意机器近似 |
| §6 实现累计误差 | 原文字缺近似递推不变域 | 加自映射或明确投影 |
| W1 / jump / reset | 各自限定范围正确 | 不借用未证一般结论 |

## 12. 原始文献读取与后续接口

[CIL] M. G. Crandall, H. Ishii, P.-L. Lions, *User's Guide to Viscosity Solutions of Second Order Partial Differential Equations*, Bulletin of the AMS 27(1), 1–67 (1992), DOI [10.1090/S0273-0979-1992-00266-5](https://doi.org/10.1090/S0273-0979-1992-00266-5)。本次读取 [原文 PDF](https://www.math.stonybrook.edu/~blaine/UsersGuide.pdf) pp.48–49 的比较定理/抛物 jets 及证明起段。

[BS] G. Barles, P. E. Souganidis, *Convergence of approximation schemes for fully nonlinear second order equations*, Asymptotic Analysis 4(3), 271–283 (1991), DOI [10.3233/ASY-1991-4305](https://doi.org/10.3233/ASY-1991-4305)。本次读取 [原文 PDF](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf) pp.275–276 的全套假设、Theorem 2.1 及半松弛证明。所引用的是原刊正文，不以搜索摘要代替定理。

未来若实现该模型，最小审阅接口应明确：精确/近似算子是哪一个目标；各时层 continuation 域；投影或其他域保持证据；完整协方差和 clock/费用单位；终端/STOP tie 规则；单步值误差相对 \(h\) 的量级；空间/核近似所在的函数类。上述是条件化实现合同，不是一个新的已执行实验菜单。本报告不提供或启动新的 PDE/SDE 数值验证，也不借旧有限科学资格宣布新的连续模型已经通过。
