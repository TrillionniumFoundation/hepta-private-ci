# 神经 critic 无凹性保证时的全局输出分配

状态：纸面推导，尚无本包求解器实际。本文接续已独立审阅的训练桥接稿
TRAINING_AND_INFERENCE_BRIDGE_ZH.md，SHA256
41d6f8d91cd0891201117773f619729651c56c5f9acf4861d5da4d612444efbd。
它补充 R=C-D 不一定正定的情况，不修改原目标、不增加训练正则。

## 1. 原问题和可解性

固定一个控制状态及同一 critic jet，考虑

\[
F(a)=r^Ta-\tfrac12a^TRa-\beta(\sqrt{1+\|z_0+La\|^2}-1),
\quad a\in K,\quad\beta\ge0. \tag{1}
\]

R 只要求对称；K 为非空紧多面体，首个实现可取 K=Delta_4。
连续性保证最大值存在，但最大点可能不唯一。下文给原 F 的全局值误差，
不把局部 KKT 或小梯度当全局完成。
若真实 Hamiltonian 并非 (1)，其逐动作代理误差 epsilon_S 仍需单独控制。

## 2. 无需特征值求解的曲率上界

取有理数

\[
\kappa=\max\{0,\max_i(\sum_{j\ne i}|R_{ij}|-R_{ii})\}. \tag{2}
\]

由 2|x_i x_j|<=x_i²+x_j²，x^TRx>=-kappa||x||²。
写 z=z0+La、s=sqrt(1+||z||²)，则

\[
\nabla^2F=-R-\beta L^T(I/s-zz^T/s^3)L\preceq\kappa I. \tag{3}
\]

括号矩阵半正定。沿 c 到 a 的线段积分二阶导数，得

\[
F(a)\le F(c)+\nabla F(c)^T(a-c)+\tfrac\kappa2\|a-c\|^2. \tag{4}
\]

kappa 仅用于上界，式 (1) 的 R 和费用未改变。不能直接把 R 改成
R+kappa I 后部署其最优点；那一般是另一个目标。

## 3. 点值、共同风险乘子与向外算术

取 Q=2^b。对 x=1+||z(c)||²>=1，保存
sL=floor(Q sqrt(x))/Q，若 sL²=x 则 sU=sL，否则 sU=sL+1/Q。
独立核验者只核两侧平方、格点及相邻性，不重新构根。
令 base=r^Tc-c^TRc/2、u=L^Tz(c)，则

\[
F_L(c)=base-\beta(s_U-1),\quad F_U(c)=base-\beta(s_L-1), \tag{5}
\]
\[
t_L=\beta/s_U\le t=\beta/s\le t_U=\beta/s_L,
\quad \nabla F(c)=r-Rc-tu. \tag{6}
\]

sL>=1。对任意有理 d，保持同一个标量 t 得

\[
\nabla F(c)^Td\le(r-Rc)^Td-\min(t_Lu^Td,t_Uu^Td). \tag{7}
\]

beta=0 时值和梯度精确有理，根区间不增加值误差。

## 4. 一个 cell 的完整上界

令 D=conv(v1,...,vk)、k<=4，所有顶点在 K 内，c 取有理重心。
式 (4) 右端在 a 上凸，故其在 D 的最大值不超过各顶点中的最大值。
结合 (5)—(7)，

\[
U_D=F_U(c)+\max_v\{(r-Rc)^T(v-c)
 -\min(t_Lu^T(v-c),t_Uu^T(v-c))
 +\tfrac\kappa2\|v-c\|^2\} \tag{8}
\]

满足 sup_D F<=U_D。证明用凸组合和凸性，退化 simplex 也成立。
保存 c、z、u、根端点、F 区间以及每个顶点的全部上界项；
只有一个 U_D 摘要不能独立核验。多中心可取合法上界的 min，首实现只用重心。

## 5. 二分与全局停止

Delta_4 初始只有四个标准基顶点组成的一个 cell；四顶点另外求值。
每次选择活动 U_D 最大的 cell，等值按创建顺序。用精确平方距离选最长边
vi,vj，等长按索引；取 m=(vi+vj)/2，一个孩子以 m 替换 vi，另一个替换 vj。

覆盖证明：对任意凸系数，若 lambda_i<=lambda_j，把
lambda_i vi+lambda_j vj 改写为 2lambda_i m+(lambda_j-lambda_i)vj；
反向情形对应另一个孩子。两孩子均在父 cell 内，其并覆盖父 cell，
无需仿射独立。

保存每个已评价可行点的 F_L。令 B 为最大下界，a_best 为固定顺序首次取得
该下界的点，故 B<=F(a_best)<=F*。U_D<=B 的 cell 可剪枝，但保留原件和理由。
B 只升不降，所以以后仍可证明该 cell 不含比当前下界更大的值。

\[
U=\max(B,\max_{D\ active}U_D),\qquad
0\le F^*-F(a_{best})\le U-B. \tag{9}
\]

空活动集合取 U=B。归纳覆盖和每项剪枝证明 (9)。只有 U-B<=epsilon
才称达到精度。实现只有在一次 refinement 完成后的边界，因 split 数或工作 deadline
停止时才正常保存 [B,U] 和 HOLD。位宽拒绝、emit 失败或中途硬终止
只留下完整已写前缀，缺 final 就不是完整覆盖证书。不能删除失败 cell
后仍声称覆盖完整。saved 核验遵循精度、split cap、deadline 的顺序；
deadline 触发的真实时钟来源由外层另证，不由 reader 自己的时钟替代。

## 6. 收敛的自含几何证明

四顶点 cell 至多六条边，初始直径 D0，取 rho=9/10。
当前最长边长度 l>rho D0 时，新中点到任何其它顶点 w 满足

\[
\|m-w\|^2=\tfrac12(\|v_i-w\|^2+\|v_j-w\|^2)-l^2/4
\le D_0^2-l^2/4<319D_0^2/400<\rho^2D_0^2. \tag{10}
\]

到被保留端点的距离 l/2 也小于 rho D0。沿任意孩子路径，每次删除至少
一条超过 rho D0 的旧边，且不新增长边。至多六次后直径<=rho D0；
若中途已经达到此界，则更早。深度 n 的后继直径因而至多
rho^floor(n/6) D0。零直径 cell 只需其点值区间，不再二分。

对于 K subset Delta_4，设

\[
G=\|r\|_\infty+\max_i\sum_j|R_{ij}|+
       2\beta\max_i\sum_j|L_{ji}|. \tag{11}
\]

因 sU/sL<=1+1/Q<=2，式 (6) 两端梯度每坐标绝对值<=G。
四维中 ||v-c||1<=2||v-c||2<=2 diam(D)，所以

\[
U_D-F_L(c)\le\beta/Q+2G\operatorname{diam}(D)
                  +\tfrac\kappa2\operatorname{diam}(D)^2. \tag{12}
\]

给定 epsilon>0，先取 b 使 beta/Q<=epsilon/3，再取有限 n 使后两项之和
<=2epsilon/3。每个深度达到 n 的 cell 都有 U_D-B<=epsilon，因为其中心
已经加入下界。若当前全局 gap 仍大于 epsilon，所选最大上界 cell 的深度
必小于 n；该深度前只有有限个二叉树节点。因此无资源帽时有限步达到精度。

固定 Q96 不是任意精度的保证。若 beta/Q96 过大，必须预登记更高精度或 HOLD。
该有限步上界可以指数增长，不提供高维神经问题的高效全局算法承诺。

## 7. 线性预算的接入

若 K 仿射维数<=3，且已完整获得其全部顶点 V，则每一点可写为至多四个
顶点的凸组合。证明：超过维数加一的正系数增广向量 (v,1) 线性相关；
沿依赖关系移动系数保持组合点与系数和，直到某正项为零，反复消去。

所以所有四顶点子集的凸包覆盖 K；不足四个顶点时取全部。覆盖允许重叠。
顶点表必须附完整原约束的全部顶点覆盖证明，不能只核列表中每点可行。
general-polytope 稿的独立约束基枚举可作为这个步骤的基础；它尚未执行的
部分不因本文而变成实际。K 不包含于 Delta_4 时重新给 (11) 的坐标界，
局部上界 (8) 仍成立。

## 8. 保存核验和实验要求

独立 checker 不导入 producer，不新求最优点。它核点值根的平方/相邻性、
base/z/u/kappa、每项 Taylor 上界、完整父子中点和最长边、incumbent 更新、
剪枝理由、最终活动集、所选点可行性与真实停止原因。R 的对称性严格准入。

首批有限参考应包括 R=-I、r=0、beta=0 的精确全局值1/2/四个顶点；
相关风险和非零 z0 的不定 R；已知强凹问题与旧 solver 的交叉包围；
错平方、漏 cell、错中点、错剪枝和提前宣布精度的拒绝控制。
这些是待执行设计，本稿没有虚构实际数值。

## 9. 训练、推理和 HIA

式 (9) 给固定状态的 epsilon_A。真实 Hamiltonian 的统一代理误差
epsilon_S 加入后，动作缺口<=epsilon_A+2epsilon_S；critic 残差、终值误差、
条件律与状态误差仍分别传播到完整策略性能界。

强凹且支持稳定时可以用已推导的 KKT JVP/VJP；非凹多最优点不能默认存在
单值经典 Jacobian。更新仍需固定分支和原目标接受门，局部 Hessian 逆不能
冒充全局导数。本文不主张消除 encoder、动力学或 decoder 的训练路径。

点值、四维上界和有限 cell 管理可成为 HIA 算子，但向外除法/平方根、
浮点和 GPU 的实际资格需要独立验证；已有 f64 失败保持原状态。
本篇提供一个不要求任意神经 critic 都给正定 R 的求解路径，端到端成本、
全状态覆盖和自然多模态训练收益仍需各自实验。
