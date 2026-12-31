# 静态权重进入 guard / reset：事件梯度与一个可直接反解的阈值族

## 1. 对象与来源

本补充接 STATE_TRIGGERED_RESET_SALTATION_ADJOINT_V1_ZH.md，原 blob2b88c52b53eee88074fd75e4ad172a81c8ac571c、22118 B、SHA256 8c58f8e13127478c08e2691027e2175f356411a6e01e4e31affef3f0c0bb900c。Root已全文阅读该稿、全部三个附属JSON，并逐式核对事件时间、费用增广、作用量边界和随机反例。

原稿固定g/R/ℓ；实际可编辑Cell可能将阈值、reset系数或junction费用也作为权重。本补充令静态参数\(\theta\in\mathbb R^p\)进入这些函数，并明确其额外贡献。仍只讨论固定局部模式序列、孤立横截事件、已知光滑动力学、固定T，既不假设Brownian首达可微，也不声称未知模型被端点唯一辨识。

## 2. 参数化事件的完整一阶项

令 \(g(t,q,\theta),R(t,q,\theta),\ell(t,q,\theta)\) 为C¹，使用原稿
\[
n=g_q,\quad \gamma=g_t+n^\top f^-\ne0,\quad A=R_q,\quad
v=f^+-Af^- -R_t,
\]
\[
b_\ell=L^- -L^+ +\ell_t+\ell_q^\top f^-,
\qquad \mu=\frac{(p^+)^\top v+b_\ell}{\gamma}.
\]
\(g_\theta,\ell_\theta\)是p维列向量，\(R_\theta\)为\(n_+\times p\)。所有量在同一名义事件及同一静态θ求值。若控制本身依赖θ，须先固定为已知闭环场或另保留控制变分；不能将其影响默默计作零。

对扰动\((z^-,\delta\theta)\)，事件guard的全微分为
\[
n^\top z^-+\gamma\,\delta\tau+g_\theta^\top\delta\theta=0.
\]
因此
\[
\boxed{\delta\tau=-\frac{n^\top z^-+g_\theta^\top\delta\theta}{\gamma}}. \tag{S1}
\]
reset的全微分与共同参考时间转换给
\[
z^+=Az^-+(Af^-+R_t-f^+)\delta\tau+R_\theta\delta\theta.
\]
代入S1：
\[
\boxed{z^+=Sz^-+B_\theta\delta\theta,\quad
S=A+\frac{vn^\top}{\gamma},\quad
B_\theta=R_\theta+\frac{vg_\theta^\top}{\gamma}}. \tag{S2}
\]
\(B_\theta\)是\(n_+\times p\)矩阵。零reset导数并不使它消失：改变阈值会改变post模式剩余运行时间。

## 3. 单事件显式参数梯度

事件相关的两段积分上/下限及junction费用变分合计
\[
\ell_q^\top z^-+b_\ell\delta\tau+\ell_\theta^\top\delta\theta.
\]
post剩余费用的状态变分为\(-(p^+)^\top z^+\)。把S1–S2代入，\(z^-\)系数恢复原稿的\(-p^-\)，而显式参数项为
\[
\boxed{G_{\theta,\mathrm{event}}
=\ell_\theta-R_\theta^\top p^+-\mu g_\theta}. \tag{S3}
\]
这三项分别来自junction权重、reset权重与触发条件权重，不能仅用\(R_\theta^\top p^+\)代替。推导采用\(H=p^\top f-L,p(T)=-\Psi_q\)，若使用相反的伴随符号须一致转换。

另一个核对方式是把静态θ并入状态，规定\(\dot\theta=0,\theta^+=\theta^-\)。增广guard梯度为\((n,g_\theta)\)，增广reset导数为
\[
\begin{pmatrix}A&R_\theta\\0&I_p\end{pmatrix}.
\]
将原稿的矩形saltation和费用伴随式应用到此增广系统，其θ块给出同一S2–S3。此核对不调用新的数值求解器。

若 \(q_0=q_0(\theta)\)、终端费用也显式依赖θ，有限稳定事件序列的完整梯度为
\[
\boxed{
\nabla_\theta J=
-q_{0,\theta}^{\top}p(t_0)
+\Psi_\theta(q(T),\theta)
+\sum_m\int_{I_m}(L_\theta-f_\theta^\top p)\,dt
+\sum_j(\ell_{\theta,j}-R_{\theta,j}^\top p_j^+-\mu_jg_{\theta,j}).
} \tag{S4}
\]
偏导均在其余变量固定时求；若先吸收已知policy，则使用闭环函数的对应导数。T固定；事件个数和顺序在该扰动域内固定；硬终端约束需改用其乘子边界。S4只给所选光滑分支的灵敏度，不是一般全局权重最优性定理。计算连续伴随、事件导数和根的位置有实际成本，不能因写成boundary condition便计作零。

### 两个直接微分核对

1. 令 \(f^-=1,f^+=2,g=q-\theta,R(q)=q\)，无running/junction费用，\(\Psi(q)=q\)，初值x固定且\(0<\theta-x<T\)。则
\[
q(T)=2T-\theta+2x,\quad \partial_\theta J=-1.
\]
事件处\(p^+=-1,v=1,\mu=-1,g_\theta=-1\)，S3给\(-\mu g_\theta=-1\)。

2. 令 \(f^-=1,f^+=0,g=q-1,R(q,\theta)=\theta q\)，初值x<1且事件在T前，无running/junction费用，\(\Psi(q)=q\)。reset后\(q(T)=\theta\)，真实导数为1。此时\(g_\theta=0,R_\theta=q^-=1,p^+=-1\)，S3给1。

两例均为代数推导，没有执行仿真或梯度测试。

## 4. 一个由端点直接反解Cell阈值的完整子域

已知一维两段恒速动力学
\[
\dot q=a\ (t<\tau),\quad
\dot q=b\ (t>\tau),\quad
g(q,\theta)=q-\theta,\quad R(q)=q,
\]
其中\(a,b>0\)，\(q(0)=x\)，T>0固定。仅有阈值θ可编辑；规定一次事件且\(0<\tau<T\)。

事件时间与输出为
\[
\tau=(\theta-x)/a,\qquad
q(T)=x+bT+(a-b)\tau.
\]
若a≠b，指定终值y可由一个且仅一个允许阈值实现，当且仅当
\[
0<\tau_*=\frac{y-x-bT}{a-b}<T.
\]
满足时直接写出
\[
\boxed{\theta_*=x+a\,\frac{y-x-bT}{a-b}}. \tag{S5}
\]
证明就是代回两个单调流和guard。它给一个明确的正结果：当动力学、模型族及观测都固定，部分Cell权重可以由边界显式构造。因为允许族内可行点唯一，任何正定的一维编辑二次费用也选择此点；不是额外求解了未知动力学。

若a=b，\(q(T)=x+aT\)与阈值无关；y不等于该值时无解，相等时区间内所有θ都可行。此时加入最小改动准则只能选择一个新阈值，不能恢复原阈值。S5分母为零恰对应这项不可识别性，不得数值截断后声称反解仍唯一。

### 多输入共享同一阈值的相容性

若x₁、x₂都满足一次事件条件，同一个θ给
\[
y_2-y_1=(b/a)(x_2-x_1).
\]
这由消去θ直接得到。两组目标若违反该关系，就不能由此同一阈值同时实现，即使各组分别能实现。还必须要求\(\theta\in(x_i,x_i+aT)\)对所有输入同时成立。增加owner数量或独立求两个patch后相加不能改变共享约束。

## 5. 稳定分支、存储和随机范围

S1–S5以已知连续实数动力学为合同。F32阈值、离散step检查、事件根搜索与重触发规则会改变实际事件时间，须单独绑定。尤其在guard边界或grazing附近，事件次序/次数可能变化，S4不涵盖跨分支的有限修改。

对Brownian首达，原稿的value matching及含扩散二阶项的边界条件仍是适用入口；本补充没有把S1或S3推广成通用随机pathwise导数。真实HeptaCell是否实现这类连续流，须由实际源码映射确定。

原稿及本补充均可作为编辑器的数学规格。它们没有运行现有模型、生成新checkpoint或宣称真实任务保持通过。S1–S4及必要条件已获得runtime_reconcile独立公式级符号核对；这不计作对本补充全部文字的独立全文审阅。

