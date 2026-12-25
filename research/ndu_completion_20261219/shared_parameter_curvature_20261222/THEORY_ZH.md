# 共享参数递归 NDU 的全链曲率界与一步改进

状态：原始数学推导；尚无本稿有限案例执行。它接续递归 critic 残差界，给出其中仍需单独提供的曲率常数。本文不改变原 NDU 聚合器、生成过程、成本定义或已有实验结果。

## 1. 固定对象和适用域

令原始有限无环计算图按逆拓扑顺序评价。每个内部节点满足

\[
V_h(\theta)=A_h\bigl(\theta,(V_j(\theta))_{j\in C(h)}\bigr),\qquad \theta\in\mathcal D.
\]

这里 \(A_h\) 是原节点的聚合器。它显式依赖的 \(\theta\) 包括策略概率、encoder/状态更新、生成器、成本及 driver 中尚未作为 child 节点展开的全部参数作用。展开为更多 primitive 节点也可以，但同一条依赖不能遗漏或重复计入。共享参数在所有出现位置仍是同一个 \(\theta\)，不假设不同 child 的梯度独立。相同 child 作为两个输入槽出现时须保留两个槽。

\(\mathcal D\subset\mathbb R^p\) 是凸域，\(M\succ0\) 是预先固定的参数度量。定义

\[
\|s\|_M=\sqrt{s^TMs},\quad
\|g\|_{M^{-1}}=\sqrt{g^TM^{-1}g},\quad
\|H\|_{M,\mathrm{op}}=\|M^{-1/2}HM^{-1/2}\|_2.
\]

对每个节点，给出包含所有 \(\theta\in\mathcal D\) 下真实 child 值的凸盒 \(\mathcal V_h\)。要求 \(A_h\) 在 \(\mathcal D\times\mathcal V_h\) 的开邻域为 \(C^2\)，叶值也在参数域邻域为 \(C^2\)。所有下述上界必须在这些共同域上成立，不能以单点导数替代域上界。该条件是有限计算图上的条件，不自动覆盖连续时间 first-passage/reset 算子。

## 2. Primitive 的必要导数界

在每个节点的上述域，取非负常数

\[
\begin{aligned}
d_h&\ge\|A_{h,\theta}\|_{M^{-1}},&
a_{hj}&\ge|A_{h,v_j}|,\\
u_h&\ge\|A_{h,\theta\theta}\|_{M,\mathrm{op}},&
b_{hj}&\ge\|A_{h,\theta v_j}\|_{M^{-1}},&
c_{hij}&\ge|A_{h,v_i v_j}|.
\end{aligned}
\]

这些是绝对导数上界，既不是物理转移概率，也不要求它们的和等于一。非线性 NDU 的隐式分母、概率对参数的依赖，以及状态/生成器对参数的依赖都会进入它们。

对叶 \(\ell\)，给出 \(B_\ell\ge\sup_\mathcal D\|\nabla V_\ell\|_{M^{-1}}\) 和 \(L_\ell\ge\sup_\mathcal D\|\nabla^2V_\ell\|_{M,\mathrm{op}}\)。对内部节点递推

\[
\boxed{B_h=d_h+\sum_j a_{hj}B_j,}
\tag{C1}
\]

\[
\boxed{L_h=u_h+2\sum_j b_{hj}B_j+
\sum_{i,j}c_{hij}B_iB_j+\sum_j a_{hj}L_j.}
\tag{C2}
\]

**命题。** 对所有节点及所有 \(\theta\in\mathcal D\)，真实完整共享参数梯度和 Hessian 分别受 \(B_h,L_h\) 控制。

**证明。** 梯度链式法则给出

\[
\nabla V_h=A_{h,\theta}+\sum_j A_{h,v_j}\nabla V_j.
\]

逐项再微分；令 \(g_j=\nabla V_j\)，得到完整矩阵恒等式

\[
\begin{aligned}
\nabla^2V_h={}&A_{h,\theta\theta}
+\sum_j\left[A_{h,\theta v_j}g_j^T+g_jA_{h,\theta v_j}^T\right]\\
&+\sum_{i,j}A_{h,v_i v_j}g_i g_j^T
+\sum_jA_{h,v_j}\nabla^2V_j.
\end{aligned}
\tag{C3}
\]

对任意向量 \(u,v\)，\(\|uv^T\|_{M,\mathrm{op}}=\|u\|_{M^{-1}}\|v\|_{M^{-1}}\)。归一化矩阵后的三角不等式给出 (C2)，梯度的三角不等式给出 (C1)，沿无环图归纳即证。双重和对所有有序输入槽求和；非对角项已在其中出现两次，不能在整个双重和外再添加一个因子二。共享同一参数不会消去这些交叉项。

## 3. 隐式原 NDU 节点如何产生上述常数

若原节点由 \(F(\theta,v,y)=0\) 定义 \(y=A(\theta,v)\)，先在共同域验证同一个唯一分支、联合 \(C^2\) 和 \(F_y\ge m>0\)。若选用负分支导数，应相应验证统一符号及 \(|F_y|\ge m\)，不能跨越零。

记在同一根分支域上的原方程导数界为

\[
\begin{gathered}
p\ge\|F_\theta\|_{M^{-1}},\quad r_i\ge|F_{v_i}|,
\quad U\ge\|F_{\theta\theta}\|_{M,\mathrm{op}},\\
V_i\ge\|F_{\theta v_i}\|_{M^{-1}},\quad W_{ij}\ge|F_{v_i v_j}|,
\quad K\ge\|F_{\theta y}\|_{M^{-1}},\\
\ell_i\ge|F_{v_i y}|,\qquad T\ge|F_{yy}|.
\end{gathered}
\]

令 \(d=p/m\)、\(a_i=r_i/m\)。可取

\[
\begin{aligned}
u&=(U+2Kd+Td^2)/m,\\
b_i&=(V_i+Ka_i+\ell_i d+Tda_i)/m,\\
c_{ij}&=(W_{ij}+\ell_i a_j+\ell_j a_i+Ta_ia_j)/m.
\end{aligned}
\tag{C4}
\]

推导是 \(A_x=-F_x/F_y\)，以及对任意两个显式输入方向

\[
A_{xy}=-\frac{F_{xy}+F_{xy_{\rm out}}A_y+
F_{yy_{\rm out}}A_x+F_{y_{\rm out}y_{\rm out}}A_xA_y}{F_{y_{\rm out}}}.
\]

这里 \(y_{\rm out}\) 表示隐式输出变量，式中 \(x,y\) 表示两个显式输入方向；将它们分别选为参数方向和 child 坐标，逐项取相应范数得到 (C4)。该写法不要求两类输入独立，且保留 \(F\) 的全部显式参数项。实际实现宜直接使用带输入索引 \(\alpha,\beta\) 的同一恒等式，以免输出变量名与方向名混淆。

## 4. 与 critic 残差界连接

对目标 \(J(\theta)=\sum_k w_kV_{r_k}(\theta)\)，固定 \(w_k\ge0\)，取 \(L=\sum_k w_kL_{r_k}\)。若是一般有符号组合，应使用 \(\sum_k|w_k|L_{r_k}\)。若目标是输入均值，另要求 \(\sum_k w_k=1\)。这一加权只组合原目标，不重写原图内部的非线性递归。

前一残差定理在 \(\theta_0\) 给出实际使用梯度 \(\hat g\) 的误差界

\[
\|\hat g-\nabla J(\theta_0)\|_{M^{-1}}\le\varepsilon.
\]

只要整个线段 \(\theta_0+ts\in\mathcal D\;(0\le t\le1)\)，Taylor 积分余项、(C2) 和对偶范数给出

\[
\boxed{J(\theta_0+s)-J(\theta_0)
\ge\hat g^Ts-\varepsilon\|s\|_M-\tfrac12L\|s\|_M^2.}
\tag{C5}
\]

因而接受条件是 (C5) 右端严格为正，并满足真实参数/计算/输出约束。\(\varepsilon\) 的评价误差、近似 critic 导数误差和 \(L\) 的域上验证不能省略。

若半径 \(\rho>0\) 的完整 \(M\)-球可行且包含于 \(\mathcal D\)，令 \(a=\|\hat g\|_{M^{-1}}-\varepsilon\)。当 \(a>0\) 时，\(\hat g\ne0\)，可取

\[
s=t\frac{M^{-1}\hat g}{\|\hat g\|_{M^{-1}}},\qquad
t=\begin{cases}\min\{\rho,a/L\},&L>0,\\ \rho,&L=0.\end{cases}
\tag{C6}
\]

此时下界为 \(at-Lt^2/2>0\)。若 \(a\le0\)，本充分条件不接纳正步；不把它解释为真实梯度必为零。一般凸可行集合可以求解 (C5) 右端的最大化，其负目标是凸函数；这个子问题的全局最优不等于原始 NDU 的全局最优。

## 5. 域验证、不可微边界与实际实现

可从输入及参数域开始，以向外取整的 primitive 区间像逐层构造真实 child 值包络，再验证导数界和唯一根分支。不能先假设某个小值域，利用该域得到小曲率，最后不检验真实值是否始终留在域内。隐式节点的端点包围及统一分母下界也必须覆盖整个参数步。

若编码器/生成器含 ReLU、max/top-k 或其它分段光滑操作，可在实际步所在的固定分支域使用本文，但须验证分支边界不被穿越。例如在排序前已光滑的 logit 差 \(g\) 上，有 \(g(\theta_0)-\rho\sup\|\nabla g\|_{M^{-1}}>0\) 才能保证该对顺序保持；应给严格误差余量，而不是依赖单点浮点相等。若域穿越不可微边界，应拒绝当前光滑论证或另外建立相应非光滑界。

随机路径选择本身不要求逐条可微；固定有限历史图上的真实平滑概率期望可按完整图处理。整数 q+ 分配则是分段常值/跳变实现，不能直接套 (C3)。需要像原 scalar 实验一样，把平滑参考目标的一步下界通过单独误差界传递给实际离散输出 law。

实际 F64 参数编辑还可能形成零位移或不同于计划的位移。验收必须使用真实提交后的参数差，或显式扣除由参数舍入产生的目标误差；不能把计划 \(s\) 写成硬件实际更新。所有权重恢复、可行性、完整生成成本和实际负项照常记录。

连续时间 reset/first-passage 依赖的图结构、停时分布和边界通量不能由本有限图定理替代。若要把它们作为 primitive，必须另给其参数可微性、分支/边界条件及相应一二阶导数界。本文也不把解析导数计算自动称为免 BP 或训练加速。

## 6. 七个预先固定的手算核对对象

以下只是手算与待执行的精确有理案例，不是实际运行结果。

1. **共享叶交叉项。** \(V_1=V_2=\theta\)、\(A=v_1v_2\)、\(\theta\in[-1,1]\)、\(M=1\)。\(B_1=B_2=1,L_1=L_2=0,c_{12}=c_{21}=1\)。得到 \(L=2\)，等于 \(J''=2\)；漏 child 交叉项会给出错误的零界。
2. **显式参数/状态混合项。** \(v=\theta,A(\theta,v)=\theta v\)，同一参数域。\(b=1\)，其余二阶 primitive 项为零；\(L=2\)。把 encoder/state 视为常量会遗漏这一项。
3. **二维参数度量。** \(J(x,y)=xy\)、\(M=\operatorname{diag}(4,1)\)、\(4x^2+y^2\le1\)。两个叶梯度界为 \(1/2,1\)，取 \(a_1\le1,a_2\le1/2\)，得到 \(B\le1,L\le1\)。真实归一化 Hessian 为 \(\bigl(\begin{smallmatrix}0&1/2\\1/2&0\end{smallmatrix}\bigr)\)，算子范数 \(1/2\)；上界不必等于真实曲率。
4. **隐式分母曲率。** \(y-(v_1+v_2)/2-3y^2/16=0\)，小分支 \(v_i\in[0,1],y\in[0,4/3]\)。\(F_y\ge1/2\)，\(a_i\le1,c_{ij}\le3/4\)。沿共享 \(v_1=v_2=\theta\in[0,1]\)，(C2) 给 \(L\le3\)；直接隐式微分在 \(\theta=1\) 得 \(y''=3\)。
5. **child 本身的曲率。** \(v=\theta^2,A=2v\)、\(\theta\in[-1,1]\)。叶 \(L_v=2\)，故 \(L=4\)，等于真实 \(J''=4\)。漏 \(\sum_j a_jL_j\) 会给出零界。
6. **带 critic 误差的一步。** \(J(\theta)=-(\theta-1)^2\)、\(\theta_0=0,M=1,\rho=1\)，给 \(\hat g=7/4,\varepsilon=1/4,L=2\)。\(a=3/2,t=3/4\)，下界 \(9/16\)，真实改善 \(15/16\)。两者分别记录。
7. **不可微域拒绝。** \(J(\theta)=|\theta|\) 在 \([-1,1]\) 不满足上述光滑条件，不能提交有限 Hessian 界作为本文的有效输入；在 \([1/4,3/4]\) 上则可取 \(L=0\)。此例检查域门，不以有限点差分证明整域光滑。

## 7. 对原研究路线的具体作用

本稿提供了从原 primitive/隐式 NDU 导数，到全共享参数曲率，再到误差受控的一步参数改进的完整条件链。它补充此前仅冻结生成器/状态的 actor 曲率结果。真正端到端原型还须给原 encoder、物理生成过程、first-passage/reset、critic、成本与离散执行的具体界，并实测这些界是否足够紧而能接受有用步长。

原问题是动态输出组合的最优控制；本文的一步局部改进既不证明全局最优，也不证明四模态大型模型已经训练成功。若实际界过松、critic 误差超过梯度信号、参数舍入消去步长或目标变化为负，必须保留该结果，并据其定位瓶颈。
