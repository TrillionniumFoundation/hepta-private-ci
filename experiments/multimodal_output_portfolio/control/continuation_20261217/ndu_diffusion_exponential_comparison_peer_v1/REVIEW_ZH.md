# 扩散型 NDU 指数变换与比较：独立数学审阅

## 1. 审阅结论及范围

固定审阅 ROOT 草稿 Git `8b3661a51f54409f5b2a1f6b5438f8096eb738dd`，14,309 字节，SHA256 `505b228028dd838609a855c76eb2c069eac4d769089eb1ce1dec01fb1a53e13d`。232 个按 LF 分割的文本项已全文读取。本文不修改原稿；没有 H、模型、离散算子、求解器、编译或测试执行，也没有 Git ref 操作。

**结论：指数消项、反应导数及其上界、强边界下的条件比较、STOP 的上障碍方向、平滑小步熵展开和有限强度跳项符号均正确。** 该结果提供扩散连续子问题的条件唯一性，不提供解存在、真实控制模型识别、原离散方案收敛、共享参数最优或质量可行参数的证明。

建议正式正文补三处精确约定，并收紧一处条件表述：

1. 终端型方程的 viscosity 约定应使用退化椭圆的 \(-H[V]=0\)，或直接由时间反转后的 proper 方程定义；不能对具有正扩散 Hessian 符号的 \(H=0\) 生搬“上接触时 \(H\le0\)”。
2. 对仅半连续的 sub/supersolution，比较先表述在 \([0,T)\times\overline\Omega\)；连续解可由极限比较到 \(\tau=T\)。没有终端端点条件时，半连续函数在 \(\tau=T\) 可孤立跳跃。
3. 第6节只含 \(G(X_T)\) 的熵性能公式适用于无退出或不变域的终端问题。若与前文有界域强 Dirichlet 问题识别，须使用 \(T\wedge\tau_\Omega\) 的终端/侧边界一致收益，或明确这是另一个无退出问题。
4. 性能函数的代数变换只要求有界收益；把它识别为所述连续粘性解还须有实际 DPP、局部生成元条件及连续、兼容的边界/终端数据。DPP 这三个字本身不替代这些条件。

这些是范围和定义的必要明确化。未发现需要更改原反应式、风险系数或 STOP 符号的数学错误。

## 2. 精确变换及 viscosity 的正确方向

记
\[
 H[V]=V_t+\sup_a\{\mathcal L^aV-\alpha|\sigma^{aT}DV|^2-\beta V-\gamma V^3\},
 \quad k=2\alpha,\quad Z=e^{-kV}.
\]
这里 \(0<k\le1\)，风险项和生成元必须使用同一 \(\sigma^a\)。从
\[
 DV=-\frac{DZ}{kZ},\qquad
 D^2V=-\frac{D^2Z}{kZ}+\frac{DZ\,DZ^T}{kZ^2}
\]
得到
\[
 \mathcal L^aV-\alpha|\sigma^{aT}DV|^2
 =-\frac{\mathcal L^aZ}{kZ}.
\]
二次项系数为 \(1/(2k)-\alpha/k^2=0\)。因此精确恒等式是
\[
 E[Z]:=Z_t+\inf_a\mathcal L^aZ+q(Z)=-kZ\,H[V],
\]
\[
 q(z)=-\beta z\log z-\frac{\gamma}{k^2}z(\log z)^3.
\]
这是整式变换；三次反应并未消失。负的乘数将动作 sup 改成 inf。只要 \(V\in[0,1]\)，就有 \(Z\in[\ell,1]\)，\(\ell=e^{-k}>0\)，逆变换在邻域内光滑。

**定义上必须保留 PDE 的正确符号。** 对终端型扩散问题，用 \(-H=0\) 的退化椭圆约定：上接触测试满足 \(-H\le0\)，下接触满足 \(-H\ge0\)。对 \(Z\) 同样用 \(-E=0\)，等价于第4节的正向时间 proper 方程。递减的 \(V=-k^{-1}\log Z\) 把 \(Z\) 的下接触变成 \(V\) 的上接触；上式随即给出
\[
 -H[V]\le0\quad\Longrightarrow\quad -E[Z]\ge0.
\]
因此 sub 与 super 互换；两边同时成立时，连续解一一对应。变换两侧的边界次序也随递减函数反向。

这不是对一般 viscosity 方程任意乘负数的许可。例：若把 \(u_t+\tfrac12\Delta u=0\) 错按“上接触时左侧 \(\le0\)”定义，常数光滑解在加正空间二次测试函数后都会失败。原稿的时间反转式(7)已经采用正确符号，只需把前段约定写明，避免读者在(1)、(3)处使用相反的测试定义。

## 3. 反应单调性与全实数数学延拓

设 \(r=-q\)，\(s=-\log z\in[0,k]\)。独立求导得到
\[
 r'(z)=\beta(1-s)+\frac{\gamma}{k^2}s^2(3-s).
\]
当 \(k\le1,\ \beta,\gamma\ge0\) 时，两项非负。又因为
\[
 \frac{d}{ds}\{s^2(3-s)\}=3s(2-s)\ge0\quad(0\le s\le k),
\]
所以
\[
 0\le r'(z)\le\beta+\gamma(3-k)\le\beta+3\gamma.
\]
该上界是合法的一致上界；不要求两个加项在同一个 \(z\) 达到各自最大值。还可直接看到 \(q(z)\ge0,\ q(1)=0\)。

把 \(r\) 在 \(z<\ell\) 和 \(z>1\) 处分别延伸为端点常数，所得 \(\widehat r\) 连续、全局单调不减且全局 Lipschitz。端点不必可微；比较使用连续性和单调性，不要求经典反应导数在拼接点存在。

这个延拓只服务于比较中的测试值和严格化扰动。它不改变允许值域内的 PDE，不修改实际 payoff，也不使原离散均值减方差算子在任意范围内变得单调。原稿对这一点的区分正确。

## 4. 空间结构条件的逐项证明

令 \(\tau=T-t\)，定义
\[
 \mathcal F(\tau,x,z,p,X)=
 \sup_a\{-b^a(T-\tau,x)\cdot p
 -\tfrac12\operatorname{tr}[\sigma^a\sigma^{aT}(T-\tau,x)X]\}
 +\widehat r(z).
\]
取非空紧动作集、固定有限噪声维数、系数连续，且 \(b,\sigma\) 关于 \(x\) 在时间和动作上一致 Lipschitz、在闭柱上一致有界。则 \(\mathcal F\) 连续，对 \(z\) 单调不减，对矩阵 \(X\) 退化椭圆。无需扩散一致非退化。

在双变量半喷射给出的
\[
 \begin{pmatrix}X&0\\0&-Y\end{pmatrix}
 \le3n\begin{pmatrix}I&-I\\-I&I\end{pmatrix},
 \qquad p=n(x-y)
\]
之下，对同一个动作 \(a\)，漂移差为
\[
 (b^a(x)-b^a(y))\cdot p\le L_b n|x-y|^2.
\]
把上述块矩阵不等式分别作用于噪声各列
\((\sigma^a_j(x),\sigma^a_j(y))\)，再求和，得到
\[
 \frac12\operatorname{tr}[
  \sigma^a(x)\sigma^a(x)^TX-\sigma^a(y)\sigma^a(y)^TY]
 \le\frac32n\|\sigma^a(x)-\sigma^a(y)\|_F^2
 \le\frac32L_\sigma^2n|x-y|^2.
\]
利用 \(\sup f_a-\sup g_a\le\sup(f_a-g_a)\)，准确的算子方向是
\[
 \mathcal F(\tau,y,z,p,Y)-\mathcal F(\tau,x,z,p,X)
 \le (L_b+\tfrac32L_\sigma^2)n|x-y|^2.
\]
反应相同值完全抵消。这个界在时间、动作和标量 \(z\) 上一致，满足比较所需的空间模量条件。

本次独立核对了 CIL 原论文的式(3.14)、Example 3.6、Theorem 8.2及其证明开头。8.2 要求连续、proper 及一致空间结构；它没有额外要求椭圆 Theorem 3.3 的严格零阶条件(3.13)。本文下面只使用该框架及抛物半喷射引理，具体结构估计和反应计算如上自行给出。[CIL]

## 5. 条件比较的完整闭环与时间端点

令 \(\Omega\) 为有界开域。把 \(u,w\) 分别定义在 \([0,T)\times\overline\Omega\) 上，要求有界、分别上/下半连续，在内部是
\[
 z_\tau+\mathcal F(\tau,x,z,Dz,D^2z)=0
\]
的 sub/supersolution，并在初始面及侧边界以这些半连续代表或相应极限具有 \(u\le w\) 的强次序。边界取非零值不影响下面论证；不需要把一般边界函数作二阶可微延拓。也不由此证明该强边界可被受控扩散达到。

为排除正最大差，对 \(\varepsilon>0\) 取
\[
 u_\varepsilon(\tau,x)=u(\tau,x)-\frac{\varepsilon}{T-\tau}.
\]
反应单调性和测试函数平移给出
\[
 (u_\varepsilon)_\tau+
 \mathcal F(\tau,x,u_\varepsilon,Du_\varepsilon,D^2u_\varepsilon)
 \le-\frac{\varepsilon}{(T-\tau)^2}
 \le-\frac{\varepsilon}{T^2}
\]
的 viscosity 意义。边界仍有序，且 \(u_\varepsilon-w\to-\infty\) 当 \(\tau\uparrow T\)，一致成立。数学延拓 \(\widehat r\) 使此扰动即使落到 \(\ell\) 以下也仍有定义。

若 \(u_\varepsilon-w\) 某点为正，在
\[
 u_\varepsilon(\tau,x)-w(\tau,y)-\tfrac n2|x-y|^2
\]
的最大点进行同时间双变量比较。紧性、强边界次序和半连续性排除初始面与侧边界；时间严格化排除上端。沿相应子列，
\(n|x-y|^2\to0\)，且比较点仍有 \(u_\varepsilon(\tau,x)>w(\tau,y)\)。抛物半喷射引理给出时间导数 \(a=b\) 及上节矩阵对。sub/super 不等式相减，再用 proper 单调性，得到
\[
 \frac{\varepsilon}{T^2}
 \le \mathcal F(\tau,y,w,p,Y)-
      \mathcal F(\tau,x,u_\varepsilon,p,X)
 \le \mathcal F(\tau,y,w,p,Y)-
      \mathcal F(\tau,x,w,p,X)
 \le Cn|x-y|^2\longrightarrow0,
\]
矛盾。令 \(\varepsilon\downarrow0\) 得 \(u\le w\)。

**时间端点不能省略。** 上述半连续比较是在 \([0,T)\) 上。如果两个解在闭柱连续，当然可令 \(\tau\uparrow T\) 把不等式延伸到 \(T\)，从而得到原连续终端问题从 \(t=0\) 到 \(t=T\) 的唯一性。对任意半连续函数却不能无条件这样延伸：取非负 \(\varphi\in C_c^\infty(\Omega)\)，令 \(u=0\) 对所有 \(\tau<T\)，而 \(u(T,x)=\varphi(x)\)，再令 \(w=0\)。两者在 \(\tau<T\) 满足零反应热方程，具有相同初始和侧边界；\(u\) 上半连续，但在 \(T\) 可以大于 \(w\)。这只是说明定理时间区间要写精确，不否定连续解的唯一性。

常数 \(\ell\) 是 subsolution，常数1是 supersolution。初始和侧边界在 \([\ell,1]\) 内时，比较给出任何已存在连续解仍在该区间，故延拓未改变它满足的原方程。对于 \(\alpha=0\)，单独使用
\[
 u_\tau-\sup_a\mathcal L^au+\beta u+\gamma u^3=0.
\]
反应单调性成立；其全实轴导数未必有全局上界，但比较的空间结构及 proper 条件仍成立，不需要伪造全局 Lipschitz 常数。

## 6. STOP：零集合、测试方向与半喷射分支

原终端型停止方程
\[
 \max\{G_s-V,H[V]\}=0
\]
等价于 \(V\ge G_s,\ H[V]\le0\)，并且至少一项等号。由于 \(Z=e^{-kV}\) 递减且 \(E=-kZ H\)，得到
\[
 Z\le S:=e^{-kG_s},\qquad E[Z]\ge0,
\]
并保持至少一项等号。因此
\[
 \min\{S-Z,E[Z]\}=0.
\]
反转时间后 \(E=-(z_\tau+\mathcal F)\)，等价于
\[
 \max\{z-S,\ z_\tau+\mathcal F\}=0.
\]
这里的 \(S\) 应明确写成 \(S(\tau,x)=e^{-kG_s(T-\tau,x)}\)。原稿的符号和继续/停止分支完全正确。

为了给比较论证封口，假设 \(S\in C([0,T]\times\overline\Omega)\)，边界/终端兼容且 STOP 在此域处处合法。对上障碍 subsolution，零阶障碍不等式给 \(u\le S\)，并同时给 PDE 的 subsolution 不等式。这可由接触测试及其极限获得，不要求 \(u\) 处处可微。

严格化后，在正最大差的双变量点有
\[
 u_\varepsilon(\tau,x)-w(\tau,y)\ge\delta>0,\qquad
 u_\varepsilon(\tau,x)\le S(\tau,x)-\frac{\varepsilon}{T-\tau}.
\]
因 \(x-y\to0\) 且 \(S\) 在闭柱一致连续，对足够大的 \(n\)，
\(w(\tau,y)<S(\tau,y)\)。因此 supersolution 的障碍分支严格为负，迫使其 PDE 分支非负。subsolution 的 PDE 分支一直可用，于是第5节的相同矛盾成立。该论证同时解释了为什么不能在两个不同空间点直接写“正差就有 \(w<S\)”而省略障碍连续性。

这证明指定强边界上障碍问题的至多一个连续解；不证明存在。若实际 STOP 有输出完整性、预算或资格门，应按真实可停止集合建模。不能把部分可停止问题替成此全域障碍。

## 7. 熵性能表征：成立的代数与需要匹配的边界

在 \(\beta=\gamma=0\) 时，反应消失。对每个合法策略，设
\(M_\pi=\mathbb E^\pi[e^{-kY}]\)，其中总终端收益 \(Y\in[0,1]\)，则
\(\ell\le M_\pi\le1\)。负对数连续且递减，故即使最优策略不达到，
\[
 \sup_\pi\{-k^{-1}\log M_\pi\}
 =-k^{-1}\log\inf_\pi M_\pi.
\]
这是性能函数的精确关系。固定策略及同一常数 \(k\) 下，条件熵 CE 满足塔式恒等：
\[
 C_s(C_t(Y))
 =-\frac1k\log\mathbb E_s\!\left[
     \mathbb E_t(e^{-kY})\right]=C_s(Y).
\]
继续时逐状态选择策略还需要合法信息、可测条件化与拼接闭包；固定共享 \(\theta\) 的受限子类不能自动取得该性质。

**有界域识别需要补充。** 若模型在时限内不离开状态域，原式 \(Y=G(X_T)\) 合适。如果比较针对会退出的有界域和侧边界收益 \(g_b\)，则应令
\[
 \rho=T\wedge\tau_\Omega,\qquad
 Y=
 \begin{cases}
   g_b(\tau_\Omega,X_{\tau_\Omega}),&\tau_\Omega<T,\\
   G(X_T),&\tau_\Omega\ge T.
 \end{cases}
\]
角点的重合事件按预先一致的兼容数据定义。随后对同一个 \(Y\) 使用上述熵式，变换的侧边界数据是 \(e^{-kg_b}\)。若不补这一步，单独的 \(G(X_T)\) 表征不能被读成前文任意强 Dirichlet 侧边界的随机表示。

此外，\(\beta=\gamma=0\) 的代数关系对有界可测 \(Y\) 已成立，但“它就是本文连续粘性解”还要求该控制问题实际满足 DPP-to-generator 的条件及相应连续边界/终端兼容性。只有一个抽象 DPP 断言，不能补齐生成元、强边界可达性或价值连续性。原稿可以保留“另行满足”结构，只需明确这些条件。

当 \(\beta\) 或 \(\gamma\) 非零，反应项仍在。本文未将其冒充上述纯终端指数效用，也未从这里推断原隐式递归算子具有现金平移性质。

## 8. 小步展开与罕见跳变：误差阶和符号复核

取 \(X_h=v+\delta_h\)，固定 \(k>0\)，并有原稿的一致界
\(|\delta_h|\le C\sqrt h\)、\(\mathbb E\delta_h=O(h)\)、
\(\mathbb E\delta_h^2=O(h)\)。指数 Taylor 给
\[
 \mathbb E e^{-k\delta_h}
 =1-km_h+\tfrac{k^2}{2}s_h+O(h^{3/2}),
 \quad m_h=\mathbb E\delta_h,\ s_h=\mathbb E\delta_h^2.
\]
因为 \(m_h,s_h=O(h)\)，对数二阶项为 \(O(h^2)\)，从而
\[
 -k^{-1}\log\mathbb E e^{-kX_h}
 =v+m_h-\tfrac k2s_h+O(h^{3/2})
 =\mathbb E X_h-\tfrac k2\operatorname{Var}(X_h)+O(h^{3/2}).
\]
最后一步用了 \(m_h^2=O(h^2)\)。这是 \(O(h^{3/2})\) 的一致局部误差，不应无额外矩条件提高为 \(O(h^2)\)。

对 \(F_h(u)=(1+\beta h)u+\gamma h u^3\)，
\(F'_h(u)\ge1+\beta h>0\)，并且 \(F_h\) 映满实轴。因此全实轴逆的 Lipschitz 常数不超过 \(1/(1+\beta h)\le1\)，原稿式(13)成立。熵 CE 本身由指数/负对数次序及现金平移可知单调和同随机空间的 sup 范数非扩张；对不同概率律则必须另给耦合或分布距离条件，不能把“同律”理解成任意换律。接隐式逆后仍非扩张，但一般失去现金平移。

这些算式只证明指定平滑 stencil 的共同一阶局部生成元。仍未给出数值解族的统一振幅、边界近似、动作逼近、单调稳定方案或控制模型的收敛。不能替换固定 \(h=1\) 的实际目标。

对有限强度事件，概率 \(h\) 跳到 \(v+d\)，其余值 \(v\)，可直接得到
\[
 \mathbb E X_h-\alpha\operatorname{Var}(X_h)
 =v+h(d-\alpha d^2)+\alpha d^2h^2,
\]
\[
 C_k(X_h)
 =v-\frac1k\log[1+h(e^{-kd}-1)]
 =v+\frac h k(1-e^{-kd})+O(h^2).
\]
当 \(\alpha=1/4,d=1/2\) 时，第一个系数 \(7/16\) 正确。第二个是 \(2(1-e^{-1/4})\)，且严格大于 \(7/16\)：由 \(e^{-x}<1-x+x^2/2\) 对 \(x>0\) 即得，不需要任何数值实验。

对强度 \(\lambda\) 和随机 mark，原有限事件项应写成
\[
 \lambda\,\mathbb E\{J-V-\alpha(J-V)^2\}.
\]
这里平方包含事件与无事件分支之间的差，不只是 mark 的条件方差。令
\(R=Z_{\rm after}/Z\)，乘以变换因子 \(-kZ\) 后严格得到
\[
 \lambda Z\,\mathbb E\{\log R+\tfrac12(\log R)^2\}.
\]
指数效用的线性跳生成项则是
\(\lambda Z\,\mathbb E(R-1)\)。原稿的符号正确；若用于随机 mark，须保留该期望和强度。两者只在小幅跳变展开中接近，不能借扩散消项得到有限大跳的精确线性化。无限强度或补偿 Lévy 模型需要重新写其生成元；此处没有扩展比较结论到它们。

## 9. 跨稿记号与最小修订

ROOT 另行指出 canonical HJB/BSDE 接口已用 \(Z\) 表示创新项。为不混淆，建议跨稿合并统一用 \(W=e^{-kV}\)，BSDE 创新仍保留原 \(Z\)，公开分区保留 \(\mathcal P_\eta\)。如果希望保持本稿全部公式原字，至少明确“本稿 \(Z\) 仅为 \(Z_{\exp}\) 的局部简写，不表示 BSDE 创新；跨稿合并改记 \(W\)”。下附最小补丁选择后一种局部记号声明，未改分区符号，也不声称本次重新审阅了 canonical HJB 的全部原文。

本次给出的 patch 是对被审草稿的独立建议后像，包含：记号域声明、proper 约定、半连续比较的半开时间区间、STOP 时间反转后的障碍及闭柱连续性、熵收益的退出边界匹配与识别条件。所有既有数学式、系数、引用和旧草稿身份保留。原稿末尾“peer 尚待完成”的历史句不在补丁里替改；ROOT 可依据本包独立记录审阅完成。

## 10. 仍未闭合的实际问题

该比较结果在明确扩散、固定系数反应、允许值域及强边界下提供“至多一个连续解”。它不使共享 \(\theta\) 的策略集自动具备拼接闭包，不证明 encoder 充分，不覆盖变化公共分区、硬 codec、Q32、Hamilton 或当前固定有限树的精确导数，不关闭实际96质量门，也不提供新的 \(\theta_F\)。

本包只进行全文静态阅读、纸面推导和文本/字节完整性处理；没有新科学样本、运行时间、通过测试或恢复作业的声明。原未知执行和历史失败均未改变。

## 引用与阅读依据

[CIL] Crandall, Ishii and Lions (1992), DOI 10.1090/S0273-0979-1992-00266-5。独立读取其已发表原文：式(3.14)及 Example 3.6（PDF页17–18）、Theorem 8.2、8.3和比较证明（PDF页47–49）；页码为零起的PDF索引，印刷页为18–19、48–50。原文链接：
https://www.math.stonybrook.edu/~blaine/UsersGuide.pdf

本报告对该来源仅引用其结构框架和比较适用条件；上述具体反应导数、算子结构估计、变换、端点反例和随机收益边界匹配均在文内独立给出。未复制论文长段原文。Fleming 文献在原稿仅作背景；本次不以其代替本文计算或比较证明，也未声称阅读全文。

状态：完整独立静态数学审阅；无 H、模型、求解器、测试或 ref 执行。
