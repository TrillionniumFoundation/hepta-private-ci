# 从重复正投影的方差偏置到连续时间生成元

## 0. 对象、依据和未执行范围

本文是纯证明与下一步可执行合同，新增科学实验、参数搜索、金融核、Gaussian、ODE、积分和优化调用均为 0。它不改动正重心面板的源码、参数或误差门，也不重新运行其失败案例。

依据为已发布固定提交 9ce173ce79e0dc88171858e138f1937c68f43a9e 的 state_barycentric_20261230_r4：唯一 12 例面板中 21/36 检查点通过 split 门，15/36 失败；五个 fine 最终点的实际误差下界严格大于 0.01。全部原数据、原包和保存数据复核均在那里保留。这里不把某个理想化机制直接当作该有限网格误差的完整归因。

以下固定 \(D=\sigma^2/2>0\)、常漂移 \(\mu\)、格距 \(\delta>0\)。正插值、矩匹配 birth-death 链、phase-type 级联和 Poisson 均匀化均作为基础数学工具使用，不以这些工具本身认领全新网络。

## 1. 固定格、正概率、保均值的最小附加方差

**命题 1。** 固定实数格点集合中，\(l<u\) 相邻，中间没有格点。若随机变量 \(Y\) 只取该格点集的值、\(\mathbb EY=x\in[l,u]\)，且有有限二阶矩，则
\[
 \operatorname{Var}(Y)\ge(x-l)(u-x).                    \tag{1}
\]
等号当且仅当 \(Y\) 几乎处处取于 \(\{l,u\}\)；在端点可退化为单点。

**证明。** 每个允许的格点 \(y\) 满足 \((y-l)(y-u)\ge0\)。取期望并代入均值，
\[
 \mathbb EY^2-(l+u)x+lu\ge0.
\]
减去 \(x^2\) 即得 (1)。若取等号，非负变量 \((Y-l)(Y-u)\) 必须几乎处处为零，因此只能支持于两端。均值再唯一确定
\[
 P(Y=l)=\frac{u-x}{u-l},\qquad
 P(Y=u)=\frac{x-l}{u-l}.                                \tag{2}
\]
这就是正线性 hat 投影。二阶矩无限时下界以扩展实数意义仍平凡成立。证毕。

因此，在这三个同时固定的条件——正概率、固定格点、精确保均值——之内，换另一种投影不能消掉格内非节点处的附加方差；hat 已经是最小者。该结论不涵盖带符号权重、移动格点或不保均值的操作。实际保存矩阵还含边界、吸收尾和有限精度，不能把 (1) 不加区分地施加到其 cemetery 状态。

## 2. 全线均匀格上的精确一步公式

设一步先取真实 Gaussian 增量
\[
 Z=\mu\Delta+\sqrt{2D\Delta}\,\xi,\qquad \xi\sim N(0,1),
\]
起点为格点，再按 (2) 投影到 \(\delta\mathbb Z\)。给定连续落点 \(y\)，令
\(r=\{y/\delta\}\in[0,1)\)。投影的条件均值误差为零，条件方差为
\[
 V(y)=\delta^2r(1-r).                                   \tag{3}
\]
全方差公式给出投影后一步
\[
 \mathbb E\widehat Z=\mu\Delta,\qquad
 \operatorname{Var}(\widehat Z)=2D\Delta+\mathbb EV(Z).   \tag{4}
\]

周期 Bernoulli 多项式的绝对收敛 Fourier 展开可直接由分部积分两次得到：
\[
 r(1-r)=\frac16-\frac1{\pi^2}
                  \sum_{k\ge1}\frac{\cos(2\pi kr)}{k^2}.
\]
其绝对可和性允许与期望交换；Gaussian 特征函数于是给出
\[
 \mathbb EV(Z)=\frac{\delta^2}{6}
 -\frac{\delta^2}{\pi^2}\sum_{k\ge1}
 \frac{\exp(-4\pi^2k^2D\Delta/\delta^2)
       \cos(2\pi k\mu\Delta/\delta)}{k^2}.               \tag{5}
\]
定义这一全线过程的额外方差率
\[
 D_{\rm extra}:=\frac{\mathbb EV(Z)}{2\Delta}.
\]
令 \(a=4\pi^2D\Delta/\delta^2\)，则
\[
 \left|\frac{D_{\rm extra}}{\delta^2/(12\Delta)}-1\right|
 \le \frac6{\pi^2}\sum_{k\ge1}\frac{e^{-ak^2}}{k^2}
 \le e^{-a}.                                           \tag{6}
\]
最后一步仅用 \(k^2\ge1\) 和 \(\sum k^{-2}=\pi^2/6\)。

常系数和均匀全线格使每个离散步具有相同、平移不变的增量分布；故这些步骤构成独立增量随机游走。经过 \(n\) 步，其均值仍是 \(n\mu\Delta\)，方差精确为 \(2n\Delta(D+D_{\rm extra})\)。这不是单纯的方差上界。

对旧面板的名义格距和步长，\(D=8/25\)：

| 名义格距、步长 | 额外 \(D\) 的主项 | 相对 \(D\) 的主项 | 主项相对误差上界 |
|---|---:|---:|---:|
| \(\delta=1/8,\Delta=1/20\) | \(5/192\) | \(125/1536\)，约 8.138% | \(e^{-512\pi^2/125}\) |
| \(\delta=1/16,\Delta=1/40\) | \(5/384\) | \(125/3072\)，约 4.069% | \(e^{-1024\pi^2/125}\) |

例如第一行的严格意思是 \(D_{\rm extra}=(5/192)(1+\varepsilon)\)、\(|\varepsilon|\le e^{-512\pi^2/125}\)，并非删去 Fourier 修正后的精确相等。

**适用边界。** 实际面板包含额外锚点、正的最小代表、左右边界、被杀死核、不应期年龄和 dyadic 存储，均不满足全线均匀格假设。表格诊断一种结构机制，不能量化归因实际误差的全部比例，也不能用它改写五个已保存的真实失败。

### 2.1 为什么只缩小时间步也可能更差

固定 \(\delta\) 而 \(\Delta\downarrow0\)。由 \(V(y)\le\delta|y|\)，并对
\(Z/\sqrt\Delta=\sqrt{2D}\xi+\mu\sqrt\Delta\) 用支配收敛，
\[
 \frac{\mathbb EV(Z)}{\sqrt\Delta}
 \longrightarrow \delta\sqrt{2D}\,\mathbb E|\xi|
 =2\delta\sqrt{D/\pi}.
\]
因此 \(D_{\rm extra}\sim\delta\sqrt{D/(\pi\Delta)}\)，而不是趋于零。

若 \(\Delta=c\delta^2\)、\(c>0\) 固定并令 \(\delta\downarrow0\)，则
\[
 D_{\rm extra}\longrightarrow
 \frac1{2c}\mathbb E\!\left[
   \{\sqrt{2Dc}\xi\}\bigl(1-\{\sqrt{2Dc}\xi\}\bigr)\right]>0. \tag{7}
\]
严格正性来自非退化 Gaussian 不集中于整数。这说明该理想模型在固定 diffusive 比例下会保留非零方差偏置。一个消除此机制的充分缩放是 \(\delta^2/\Delta\to0\)，但它本身没有解决边界、年龄和总成本。当前半距半步的主项只减半，不能由局部二阶插值直接宣称全局二阶。

## 3. 连续时间 birth-death 生成元

在无界均匀格取
\[
 r_+=\frac D{\delta^2}+\frac{\mu}{2\delta},\qquad
 r_-=\frac D{\delta^2}-\frac{\mu}{2\delta}.               \tag{8}
\]
准入条件为 \(|\mu|\delta\le2D\)，使两个率非负。作用于测试函数，
\[
 Q_\delta f(x)=r_+[f(x+\delta)-f(x)]
                    +r_-[f(x-\delta)-f(x)].
\]
直接计算
\[
 Q_\delta x=\mu,\qquad
 Q_\delta x^2=2\mu x+2D.                                \tag{9}
\]
总跳率 \(\nu=r_++r_-=2D/\delta^2\) 有限，因而是非爆炸 compound-Poisson 格点过程：每次跳 \(\pm\delta\)，概率 \(r_\pm/\nu\)。由 Poisson 随机和，
\[
 \mathbb EX_t=x_0+\mu t,\qquad
 \operatorname{Var}(X_t)=2Dt.                            \tag{10}
\]
这里没有每隔 \(\Delta\) 先扩散、再投影所产生的额外项。空间过程仍是离散近似；匹配前两矩不等于匹配 Gaussian 全分布或首达分布。

若 \(f\in C^4([x-\delta,x+\delta])\)，中心差分的积分余项给出
\[
 |Q_\delta f-(Df''+\mu f')|(x)
 \le\frac{D\delta^2}{12}\|f^{(4)}\|_\infty
       +\frac{|\mu|\delta^2}{6}\|f^{(3)}\|_\infty.       \tag{11}
\]
这是内部 stencil 的局部一致性。吸收边界会改变可用函数域；不能把 (9) 当作被吸收过程的全局矩恒等式，更不能把 (11) 直接升级为首达或累计事件的全局二阶误差。

## 4. 下吸收、重置和确定不应期

选 \(R=(N+1)\delta\)，活动节点 \(x_i=i\delta\)、\(1\le i\le N\)。到 0 计一次事件，到 \(R\) 是有限窗截断的失败吸收。令 \(T_\delta\) 为活动子生成矩阵，\(t_0,t_R\) 分别是下、上出口率列：
\[
 T_\delta{\bf1}+t_0+t_R=0.                              \tag{12}
\]
均匀格的 \(t_0\) 仅在首节点取 \(r_-\)，\(t_R\) 仅在末节点取 \(r_+\)。不能把 \(-T_\delta{\bf1}\) 当作 \(t_0\)：那会把上尾吸收回注成发放。

初始活动分布为概率行向量 \(\alpha_x\)，每次下吸收后的重置活动分布为 \(\alpha_a\)，均不含边界原子。距离在节点时取单点，否则一次性的正插值另付几何误差。每次事件后先冻结确定时间 \(h>0\)，再进入 \(\alpha_a\)；释放本身不计事件。

### 4.1 第 n 次下吸收的活动时间级联

对 \(n\ge1\)，构造 \(nN\) 维上块三角子生成矩阵
\[
 B_n=
 \begin{pmatrix}
 T_\delta&t_0\alpha_a&0&\cdots&0\\
 0&T_\delta&t_0\alpha_a&\cdots&0\\
 \vdots&&\ddots&\ddots&\vdots\\
 0&\cdots&0&T_\delta&t_0\alpha_a\\
 0&\cdots&0&0&T_\delta
 \end{pmatrix}.                                        \tag{13}
\]
令 \(b_n=\operatorname{col}(0,\ldots,0,t_0)\)、\(c_n=\operatorname{col}(t_R,\ldots,t_R)\)。
于是 \(B_n{\bf1}+b_n+c_n=0\)。末块下出口进入 success；任何块上出口进入 failure。加入两吸收状态后，
\[
 \mathcal Q_n=
 \begin{pmatrix}B_n&b_n&c_n\\0&0&0\\0&0&0\end{pmatrix}. \tag{14}
\]
初态仅在首块，记 \(\bar\alpha_x=(\alpha_x,0,\ldots,0,0,0)\)；\(e_s\) 是 success 指示列。第 n 次下吸收的活动时间 CDF 为
\[
 F_n^\delta(u)=\bar\alpha_x e^{u\mathcal Q_n}e_s
 =\int_0^u(\alpha_x,0,\ldots,0)e^{sB_n}b_n\,ds.          \tag{15}
\]
对 \(u\le0\) 定义为 0；无初始边界原子保证零点连续。

证明是逐块的转移率核对：第 \(j<n\) 块下吸收率 \(t_0\) 与新分布 \(\alpha_a\) 的外积正是下一块的转移；末块下流量的积分是 success 质量。上出口不回注。正率和零行和使 (14) 成为真实有限状态 Markov 生成矩阵，因而 (15) 是真实次概率首达 CDF。

### 4.2 确定 h 用时间平移，而非指数等待近似

固定自治系数、固定 reset 规则和 fresh active 初态下，
\[
 S_n=\tau_1+\cdots+\tau_n+(n-1)h,                       \tag{16}
\]
其中首段由 \(\alpha_x\) 决定，后段由 \(\alpha_a\) 决定；上出口失败后相应等待取无穷。独立重置与强 Markov 性给出
\[
 P(N(t)\ge n)=F_n^\delta(t-(n-1)h),\qquad
 M_\delta(t)=\sum_{\substack{n\ge1\\t-(n-1)h>0}}
 F_n^\delta(t-(n-1)h).                                  \tag{17}
\]
零时间项为零，不需数值求值。对 \(h=1/5,t\le6/5\)，最多保留 \(n=1,\ldots,6\)，即 \(k=n-1\le5\)。这里没有将确定 h 改成 exponential 或 Erlang。

若初始 refractory age 为 \(s\in[0,h)\)，先等待 \(h-s\)，再从 \(\alpha_a\) 开始，故
\[
 M_{\delta,\mathrm{ref}}(s,t)
 ={\bf1}_{t>h-s}M_{\delta,a}(t-(h-s)).                   \tag{18}
\]
初始年龄有限测度按此式线性积分。旧 mixed 初态因此仍为
\[
 \tfrac12M_{\delta,1/4}(t)+\tfrac14M_{\delta,5/4}(t)
 +\tfrac14M_{\delta,a}(t-1/10),
\]
非正时间项取零。

**闭合范围。** (13) 是活动时钟下的 phase-type 级联，(17) 是固定系数有限窗的确定延迟恒等式。它不把确定不应期变成有限维、日历时间齐次 CTMC。一般在线系统仍需年龄分布或延迟历史；时变系数、输入、reset 或移动边界不能复用同一 \(B_n\)。本合同也不把有限项证明扩展到 \(h=0\)。

## 5. 正权均匀化只给点态概率包围

取 \(\nu\ge\max_i(-\mathcal Q_{n,ii})>0\)，\(P_n=I+\mathcal Q_n/\nu\)，则 \(P_n\) 非负且每行和为 1。当前均匀常系数可取 \(\nu=2D/\delta^2\)。对 \(z=\nu u\ge0\)，
\[
 e^{u\mathcal Q_n}
 =e^{-z}\sum_{j=0}^{\infty}\frac{z^j}{j!}P_n^j.          \tag{19}
\]
每个 \(q_j=\bar\alpha_xP_n^je_s\in[0,1]\)。因此
\[
 L_K=e^{-z}\sum_{j=0}^{K}\frac{z^j}{j!}q_j,\qquad
 L_K\le F_n^\delta(u)\le L_K+\tau_K(z),                 \tag{20}
\]
其中 \(\tau_K=P(\operatorname{Poisson}(z)>K)\)。若 \(z<K+2\)，相邻项比值上界给出
\[
 \tau_K(z)\le
 \frac{e^{-z}z^{K+1}}{(K+1)!}\frac1{1-z/(K+2)}.          \tag{21}
\]
指数、权重和乘加的数值误差另加；普通高精度点值不能充当区间。

**有限正权和不自动是 CDF。** 固定有限 K 时，\(L_K(u)\) 在大 u 可以下降并趋零，而真实 success CDF 可以趋向正数。逐点非负不蕴含全时间单调。实现应对每个真实 \(F_n^\delta(u)\) 作 (20) 的点态外包，再按 (17) 有限求和，不把截断和当概率测度去卷积。

### 5.1 同一个存储前向的数值账本

假设实际存储 \(\widehat P\) 非负次随机，每行绝对差和至多 \(\epsilon_P\)，实存初态 \(\widehat\alpha\) 也是非负次概率向量，初态 \(L^1\) 误差为 \(\epsilon_\alpha\)。有序望远镜给
\[
 \|P^j-\widehat P^j\|_\infty\le j\epsilon_P.
\]
Poisson 权重绝对误差和为 \(\epsilon_w\)，实际稀疏乘加相对同一精确存储多项式的误差有界为 \(\epsilon_{\rm arith}\)，则一个充分点态账本是
\[
 \epsilon_{\rm value}\le
 \tau_K(z)+\epsilon_\alpha+z\epsilon_P+
 \epsilon_w+\epsilon_{\rm arith}.                       \tag{22}
\]
这里用到 \(\sum_{j=0}^K j e^{-z}z^j/j!\le z\)。正性、行和、权重误差和舍入界都是明确前提，不能用裁切点值替代。几何上的初始距离投影误差与单纯的存储误差 \(\epsilon_\alpha\) 也必须区分。

将各 n 的 (22) 相加即可包围 (17)。增广 success 状态允许直接计算而无需矩阵逆；判断必须绑定实际存储矩阵、实际权重和同一个前向。

## 6. 空间误差、角点和初始投影仍须闭合

令 \(F_x^R\) 为真实 Brownian 从 x 出发、先在 0 吸收而未先到 R 的 CDF；令 \(F_{\delta,\alpha_x}^R\) 为对应 CTMC 第一事件 CDF。假设已证明整个有限窗的
\[
 \sup_{0\le u\le T}|F_x^R(u)-F_{\delta,\alpha_x}^R(u)|
 \le\epsilon_x,\qquad
 \sup_{0\le u\le T}|F_a^R(u)-F_{\delta,\alpha_a}^R(u)|
 \le\epsilon_a.                                        \tag{23}
\]
这些是真实次概率 CDF，故 Stieltjes 卷积对 CDF 上确界误差不扩张。第 n 次事件的差不超过
\(\epsilon_x+(n-1)\epsilon_a\)。若有效项数为 J，
\[
 |M_{\mathrm{BM},R}(x,t)-M_{\delta,R}(x,t)|
 \le J\epsilon_x+\frac{J(J-1)}2\epsilon_a.               \tag{24}
\]
J=6 时即 \(6\epsilon_x+15\epsilon_a\)。初始 refractory 成分按 (18) 的延迟和其权重分别计费。

式 (23) 目前是待证明的空间逼近合同，不是由 39 个离散真值点推得的结论。局部 (11) 也不够：首达 CDF 在初始－吸收边界角点不满足一个统一的 \(C^4\) 界；粗暴地对所有空间点取上确界会产生不可积的短时高阶导数。未来需要边界 barrier、带杀死核的加权余项积分或其他有效整体估计，不能把发散积分直接写成 \(O(\delta^2)\)。

对内部相邻正节点 l,u，一次初始 hat 投影有条件界
\[
 \left|F_x^R(t)-\sum_i\alpha_{x,i}F_{x_i}^R(t)\right|
 \le \frac{(x-l)(u-x)}2
       \sup_{y\in[l,u]}|\partial_{yy}F_y^R(t)|,       \tag{25}
\]
只在所用导数界实际成立时使用。初态只投影一次；reset 每事件投影一次，故后者出现在 (24) 的重复项中，不是每个任意日历步投影。

若初态投影给 0 正质量，会制造原正距 Brownian 在零时刻没有的发放原子；reset 投到 0 也会改变释放后的即时事件。必须拒绝这类输入或明确计入原子误差，不能套 (25) 宣称一致小误差。对恰在正节点的距离，初始几何误差为零，但动态空间误差仍不为零。

### 6.1 吸收尾只向正确对象收费

旧证明的 \(M_{\mathrm{BM}}(R,T)\) 是 Brownian 半轴过程从 R 的累计事件上界，不能直接拿它当 CTMC 的尾界。可采用
\[
 \mathrm{BM\ half\!-\!line}\longrightarrow
 \mathrm{BM\ killed\ at\ }R\longrightarrow
 \mathrm{CTMC\ killed\ at\ }R.
\]
第一步通过两过程第一次上撞 R 前的一致耦合和强 Markov 性，只付一次 \(M_{\mathrm{BM}}(R,T)\)。结合 (20)、(24) 得条件合同
\[
 |M_{\mathrm{BM}}(x,t)-\widehat M_{\delta,R}(x,t)|
 \le M_{\mathrm{BM}}(R,T)
 +J\epsilon_x+\frac{J(J-1)}2\epsilon_a
 +\sum_{n=1}^J\epsilon_{\mathrm{value},n}.                \tag{26}
\]
这不是把上尾永久死亡当成真实半轴神经元。对归一化初始混合分布，第一次上撞质量总和至多 1，尾项仍可只收费一次；其余项按成分权重计算。

### 6.2 参数梯度和在线闭合没有自动随之解决

固定网格与支撑内，常率矩阵的参数导数可研究同一指数前向的变分式。但 off-grid hat 权重在穿越节点时通常仅分段可微；金融边界改变安全距离时，不能把这一接口冒称全域光滑。随参数改变网格、Poisson 截断阶、有效项数或尾域的规则也须明确。

本文只给固定自治参数的有限窗累计事件对象。没有证明瞬时 J 的误差、全空间参数梯度、训练全模态模型的成本或优越性，也没有把原先的连续 ODE 训练桥直接移植给这个新算子。

## 7. 成本结构和下一最小合同

均匀 nearest-neighbor \(T_\delta\) 为三对角。若 reset 支撑不超过两节点，则 (14) 的非零元数为 \(O(nN)\)，不必形成稠密矩阵指数。第 n 项保留 \(K_n+1\) 个 Poisson 项时：

- 一个前向或后向向量作用需 \(O(nN K_n)\) 次稀疏算术；
- 最大工作向量为 \(O(JN)\)，若保留每个中间向量作审计，存储则增长到 \(O(N\sum_n nK_n)\)；
- 全部有效项的主工作量是 \(O(N\sum_n nK_n)\)，不能把 n-hit 级联视为常数成本；
- \(K_n\) 由 \(z_n=\nu(t-(n-1)h)\) 和事前尾预算决定。细化空间使 \(\nu\propto\delta^{-2}\) 增长；
- Poisson 权重可能下溢，特别是直接从 \(e^{-z_n}\) 开始递推时。必须选有证明的范围算法，并计入权重／舍入误差，不能将下溢零当严格下界已足够。

下一最小比较可以沿用原三漂移、两个初态、三个观察时刻，以及原 39 个已保存参考区间。使用它们仅需读取原数据，不能新增全节点真值表。格距、是否精确对齐所有初始/reset 锚点、右端截断、Poisson 精度、总体误差门、资源上限和失败保存方式，应在新执行前另行冻结。

若只做这 36 个观察点的数值对照，它最多提供该固定面板证据。要宣称空间误差合同闭合，还必须补上 (23) 或等价的有效整体控制。若需要在线完整状态、任意时变输入或金融参数的平滑链式导数，也须另立合同。

## 8. 静态审阅范围

source_model 完成 (1)–(26) 的自足推导与对象核对。theta_interface 独立静核了最小方差证明、仅下出口回注的 nth-hit 级联和确定 h 的时间平移，新增实验为 0。有限 Poisson 和不自动是 CDF、Brownian 尾界不能直接移给 CTMC 的限制已在正文单列。

这份纯理论给出可实现方向和明确误差接口，不构成一个已运行、已达到原精度门、已接全部训练链的 CTMC 实现。原重心失败结果保留原样。
