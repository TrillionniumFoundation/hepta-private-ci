# 固定完整 alphabet 的 TV 中心、半径与值梯度

本增量处理 Bellman 行的名义分布由 encoder / transition head 学习时遗漏的中心导数。复用 `../full_alphabet_tv/` 的已冻结完整 alphabet 原问题；不重复 `control_20261214/ndu_moment_gradient.py` 的协方差回归导数。这里的局部连续分布是一个数学接口：Hamilton 计数、整数预算门、保存媒体字节等离散执行映射并不因此变成可微。

## 1. 固定集合的原问题与显式对偶

令有限非空 allowed 集为 $A$，$p\in\Delta_A$，$0\le\delta\le1$，允许 $p_i=0$。整个微分比较中 $A$ 不变；集合外分量恒为零。以下无特别说明的坐标求和均在 $A$ 上。定义

\[
R(p,v,\delta)=\max\{q^\top v:q\in\Delta_A,\ \|q-p\|_1\le2\delta\}.
\]

引入 $t\ge0$，原问题为最大化 $q^\top v$，约束 $q\ge0,\mathbf1^\top q=1,q-t\le p,-q-t\le-p,\mathbf1^\top t\le2\delta$。给前两组不等式乘子 $a,b\ge0$，最后一组乘子 $\lambda\ge0$，等式乘子 $\nu\in\mathbb R$。令 $r=a-b$，消去满足 $a+b\le\lambda$ 的 $a,b$，得到

\[
\boxed{R=\min_{\nu,r,\lambda}
\{\nu+p^\top r+2\delta\lambda:
\lambda\ge0,\ |r_i|\le\lambda,\ \nu+r_i\ge v_i\ (i\in A)\}.}
\]

弱对偶可直接验证：任意可行 $q$ 与对偶三元组满足

\[
q^\top v\le\nu+q^\top r
\le\nu+p^\top r+\|q-p\|_1\|r\|_\infty
\le\nu+p^\top r+2\delta\lambda.
\]

下一节给出达到等号的构造，因此不依赖数值求解器来证明强对偶。

## 2. 一维阈值形式及达到解

记 $m=\max_{i\in A}v_i$。对任意 $\tau\in[\min_A v,m]$，取

\[
\lambda=(m-\tau)/2,\quad\nu=(m+\tau)/2,\quad
r_i=\max(v_i,\tau)-\nu.
\]

这些量对偶可行，目标值为

\[
F(\tau)=\sum_i p_i\max(v_i,\tau)+\delta(m-\tau),
\qquad \boxed{R=\min_\tau F(\tau).}
\]

$F$ 为分段线性凸函数，因此只需枚举不同的 $v_i$；相同最小值取最小阈值只是可复现选择。若最优 $\tau<m$，其左右斜率给出

\[
\sum_{v_i<\tau}p_i\le\delta\le\sum_{v_i\le\tau}p_i.
\]

若 $\tau=m$，只需转走非最大坐标的全部质量。一般令 $d=\min(\delta,\sum_{v_i<m}p_i)$：清空 $v_i<\tau$ 的坐标，再从阈值坐标移走余下的 $d-\sum_{v_i<\tau}p_i$，把总质量 $d$ 加到一个最大值坐标。得到可行 $q$，且 $q^\top v=F(\tau)$。这也覆盖名义零概率、值平局、半径为零及已饱和的情形。最大值平局时目标分配可不唯一。

## 3. 严格活跃面上的普通导数

现限定：所有 allowed 名义概率为正、所有 allowed 值两两不同，且某个非最大值坐标 $k$ 满足

\[
P_<:=\sum_{v_i<v_k}p_i<\delta<P_<+p_k.
\]

最大值坐标为 $j$，阈值 $\tau=v_k$。严格不等式保证附近的排序、清空集合、部分 donor 与 receiver 都不变。解为低于阈值的坐标置零，$q_k=p_k-\delta+P_<$，$q_j=p_j+\delta$，其余高于阈值的坐标保留 $p_i$。在这个相对开区域，直接对上述有限公式微分，或对同一严格原/对偶解应用包络关系，均得

\[
\boxed{dR=q^{*\top}dv+r^{*\top}dp+2\lambda^*d\delta,\qquad\mathbf1^\top dp=0.}
\]

中心梯度只在 simplex 切空间上有意义，给 $r$ 加常数不改变 $r^\top dp$。本文件使用第 2 节的规范对偶代表。若 allowed 上 $p=\operatorname{softmax}(z)$，

\[
\boxed{\frac{\partial R}{\partial z_i}
=p_i\left(r_i-\sum_jp_jr_j\right).}
\]

若模型参数 $\theta$ 同时影响 $p,v,\delta$，链式法则给出 $D_\theta R=q^{*\top}D_\theta v+r^{*\top}D_\theta p+2\lambda^*D_\theta\delta$。该公式仅在上述条件与参数路径可微时成立。软最大参数化只覆盖 allowed simplex 内部；名义零坐标需单独处理可行方向，不能套用除以 $p_i$ 的 score。

下行值 $L(p,u,\delta)=\min_q q^\top u=-R(p,-u,\delta)$。用 $v=-u$ 的上行证书，则

\[
dL=q^{*\top}du-r^{*\top}dp-2\lambda^*d\delta.
\]

因此值向量梯度仍为达到解 $q^*$，中心与半径项反号。半径是覆盖/稳健性合同的一部分；把其梯度用于任意缩小 $\delta$ 并不会保留原覆盖保证。

## 4. 退化点：超梯度与单向导数

固定 $v$ 时 $R$ 是 $(p,\delta)$ 的凹函数。任一最优对偶给全局超梯度：对同一 allowed 上的任意 $p',\delta'$，

\[
R(p',v,\delta')\le R(p,v,\delta)+r^\top(p'-p)+2\lambda(\delta'-\delta).
\]

一维阈值形式是紧区间上一族连续仿射函数的最小值，且系数有界。所谓可行单侧方向 $(h,a)$ 指 $\sum_i h_i=0$，且对所有足够小的 $t>0$ 有 $p+th\in\Delta_A,\delta+ta\in[0,1]$。其方向导数为

\[
R'((p,\delta);h,a)=
\min_{\tau\in\arg\min F}\left[
\sum_i h_i\max(v_i,\tau)+a(m-\tau)\right]
=\min_{\tau\in\arg\min F}(r_\tau^\top h+2\lambda_\tau a).
\]

证明可直接用差商：把基点任一最小阈值代入扰动目标，得到差商上界；沿 $t\downarrow0$ 选择扰动问题的最小阈值，紧性给收敛子列，一致收敛保证其极限是基点最小阈值。由于基点在这些扰动阈值上的目标不小于基点最优值，差商下极限不小于右式。上下界相合。这使用规范最优对偶族，足以给出精确方向导数；不需要宣称任意选出的对偶三元组就是普通梯度。$L$ 对中心/半径是凸函数，符号反转后使用下梯度与最大值。

固定 $p,\delta$ 时 $R$ 对 $v$ 是凸函数，任一最优 $q$ 是全局下梯度；因可行集合紧，$R'_v(v;w)=\max_{q\in\arg\max q^\top v}q^\top w$。改变值向量与中心的联合方向不能在退化点把彼此任意选择的原、对偶梯度简单相加。本实现对未认证的面拒绝返回普通梯度；这不宣称所有被拒点都不可微，例如严格饱和区另有简单导数。

## 5. 必须保留的反例

中心断点：$p=(1-\theta,\theta),v=(0,1),\delta=1/4$，$R=\min(\theta+1/4,1)$。在 $\theta=3/4$，左斜率 1、右斜率 0、中心差分 1/2。原问题最优 $q=(0,1)$ 唯一，但最优对偶允许 $0\le\lambda\le1/2$，中心超梯度 $2\lambda\in[0,1]$。因此原问题解唯一并不足以证明中心可微。半径同样有该断点。

值平局：$p=(1/2,1/2),\delta=1/4,v=(t,0)$，$R=3t/4$ 当 $t>0$，$R=t/4$ 当 $t<0$。零点左右斜率分别 $1/4,3/4$，中心差分 $1/2$ 也不是普通梯度。

零名义概率：$p=(1-\theta,\theta),\theta=0,\delta=1/4,v=(0,1)$。可行右方向导数为 1；最优行已经给名义零坐标分配 $1/4$。allowed 固定时此方向有意义；如果该坐标被移出 allowed，问题本身改变。

## 6. 冻结验证设计与接口边界

冻结后才执行：48 个固定严格活跃面，含 max/min 各 24 个排列；每例 4 个 logit、4 个值、1 个半径坐标，共 432 个中心差分对。扰动 logit 或值时半径保持基点数值，不能重新计算其设计公式。softmax 用 80 位 Decimal 指数转精确有理归一化；这是高精度数值差分，未声称 Decimal 指数给出了机器可验证的实指数区间。

每个基点独立运行原 LP 与显式对偶 LP，另有固定 allowed mask 的两次 LP，共 98 次；数值 LP 不调用阈值证书。差分目标调用上一增量冻结的精确质量转移函数。768 次跨 simplex 顶点/半径的超梯度不等式用有理数精确检查。断点例独立用二状态闭式与旧原问题核对；中心/半径项省略、误用名义期望梯度的负对照必须显式失败。保存全部案例与失败，不筛种子。

这闭合的是有限稳健 Bellman 行中一个具体训练接口。串联多层时还需对固定选定动作和已认证局部面递归传导；动作选择断点、整数执行、未知支持、真实多模态质量误差、共享网络全局最优、一般高维 FBSDE 均没有在本增量中被解决。HIA 可表达证书/梯度及失败状态，但代码生成本身不证明这些数学前提。
