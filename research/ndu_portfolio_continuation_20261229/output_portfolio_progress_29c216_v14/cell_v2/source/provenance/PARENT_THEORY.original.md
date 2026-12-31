# 连续参数盒上的 NDU 上界

## 适用对象

本推导针对冻结的 `ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1` 参考问题。物理原语 `physical_model.py` 的 SHA256 为 `2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb`。效用递归采用 gamma=1、h=1/4、beta=1/2、计算单价1/2000和时间单价1/1000；物理原文件保留的 gamma=4/5 不进入这里的效用算子。参数域 Theta=[-1,1]^3，外部请求权重固定为(1/2,1/2)。每条历史最多两次 Flow、一次 Reset；所有直接费用和时间增量不依赖参数。

这是解析推导与后续求解规范。本文件没有启动新参数点计算或真实模型实验，13点注册表仍然只覆盖其有限点集。

## 1. 风险算子的非扩张性与概率敏感度

令 m=sum_i p_i v_i，s=sqrt(1+Var_p(v)/h)。v 已扣除原子后置现金成本。一部风险值为 G(p,v)=m-beta*h*(s-1)。已有全盒界是 p_i>=23/128、span(v)<=W=803/800，故 beta*W<1，signed 形式与本域内 G+ 相同。

对子价值的导数为 q_i=p_i*[1-beta*(v_i-m)/s]。由于 s>=1，q_i>=p_i*(1-beta*W)>0，且 sum_i q_i=1。因此在这个域内，G 对共同现金平移保持等变，对子价值的无穷范数保持1-Lipschitz。

对概率的切向导数可写成 sum_i dp_i*psi_i，其中 psi_i=v_i-beta*(v_i-m)^2/(2*s)，sum_i dp_i=0。固定 m,s 时，映射 v -> v-beta*(v-m)^2/(2*s) 在[min(v),max(v)]上严格递增。因此 psi 的极值在端点，若 D=span(v)，则

span(psi)<=D*(1+beta*D/(2*s))<=M,

M=W*(1+beta*W/2)=3214409/2560000。

于是 |sum_i dp_i*psi_i|<=M*||dp||_1/2。这里保留完整四原子联合分布，没有将共跳律替换成各模态独立分布。

## 2. 固定历史上的物理导数界

导数保持已经发生的离散历史固定；概率变化在 law 项中单独计量。初值 origin_m=raw0_m+theta1*sign_m/32。因此 |partial_1 z_m|<=1/32，partial_2 z_m=0，初值 partial_3 z_m=0。

一次 Flow 为 z'_m=(1-alpha_m)*z_m+alpha_m*e_m，alpha_m 属于[3/32,13/32]，|partial_3 alpha_m|=1/32，e_m 属于{0,1}。于是

|partial_1 z'_m|<=(29/32)*|partial_1 z_m|，

|partial_3 z'_m|<=(29/32)*|partial_3 z_m|+1/32。

最多两次 Flow 后，|partial_3 z_m|<=61/1024。Reset 把动态状态设回 origin，并保留已生成 raw；两种状态都分别满足相应界。初始 raw 不含 theta1；以后 raw 只可能等于某次 Flow 的 z。对 g=-1+sum_m raw_m/4，得到

|partial_1 g|<=1/32，partial_2 g=0，|partial_3 g|<=61/1024。

概率由 t=1/4+(z_r+z_s)/4+theta2/32 及 p_i=Pminus_i+t*Delta_i 构成，|Delta_i|=1/4。在仍允许 Flow 的节点前，最多已经执行一次 Flow，所以该节点 |partial_3 z_m|<=1/32。每个 Flow 因此满足

||partial_1 p||_1<=1/64，||partial_2 p||_1<=1/32，||partial_3 p||_1<=1/64。

所有概率导数的坐标和为零。

## 3. 所有历史策略和最优值的统一界

固定任意完整、非预见历史策略 pi。递归导数由非负且和为一的 q 传播，Reset 仅传递子导数。每条历史最多两次 Flow，因此 law 项累计界分别为 M/64、M/32、M/64。加终端质量导数：

L1=1/32+M/64=8334409/163840000，
L2=M/32=3214409/81920000，
L3=61/1024+M/64=12974409/163840000。

对任意 theta,eta 属于 Theta，有

|J_pi(theta)-J_pi(eta)|<=sum_j L_j*|theta_j-eta_j|。

该递归上界不随完整历史树的节点数倍增，因为传播权重为概率。固定外部请求权重同样保留该界。

在 Theta 上，节点与合法动作集合不变，确定性历史策略组成一个有限集合。所有策略满足同一个界，故 V*(theta)=max_pi J_pi(theta) 也满足此界。允许最优动作在参数变化时切换，不要求在切换点对 max 求导。固定策略梯度和最优值梯度仍然必须分开。

## 4. 连续参数单元上界

设闭盒 C 的中心为 c、半边长为 r_j。中心的完整 Bellman 表给出 V*(c)<=U_c；中心某一重新求值策略给出 J_pi(c)>=L_c。则

sup_{theta in C} V*(theta)<=U_C=U_c+sum_j L_j*r_j。

已有父单元界时可取两者较小值。对覆盖整个 Theta 的叶单元集合，L_best=max_c L_c，U_global=max_C U_C，便有

L_best<=max_{theta in Theta}V*(theta)<=U_global。

只有 U_global-L_best<=epsilon，才能报告该连续参数盒上的 epsilon 最优。13个孤立点的最大值不能替代整个参数域的覆盖。

## 5. 有限执行规范

后续求解器按最大上界优先细分，选择 L_j*r_j 最大的轴，相等按1、2、3顺序。中心是精确有理数；中心值使用冻结的完整 Bellman/own 表和外向区间。复用要求参数、目标 profile、源码完全相同。

只有两个孩子的完整上界均已保全，父单元才能退出覆盖；中途失败则保留父单元。每一步保留全部叶单元、中心可行策略、全局上下界和已发生费用。达到点数、CPU、输出或时间帽时报告当时有效差距，不得宣告 epsilon 完成。

U_C<=L_best+epsilon 的单元可停止细分，但必须保留其上界作为最终覆盖的一部分。优胜者必须是已经完成 own-policy 求值的实际可行对(theta,pi)。维度增长可能造成指数规模；这个三参数参考问题的解析界不自动提供大模型权重空间的有效全局搜索。

## 6. 真实模型的接入边界

以上常数来自明确的参考原语。真实 encoder、HCSN、decoder 必须基于其实际可达状态、权重范围、质量目标、概率模型和费用函数重建统一界。encoder 初值误差、forward 误差、概率/风险预测误差、decoder/质量误差和硬件费用误差分别计量；替换模型名称或把 dense MAC 改写成秒数均不能继承这些常数。

