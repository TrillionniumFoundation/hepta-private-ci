# C2-S23 固定源：独立反例搜索与边界复核补充

审查对象保持不变：QUALIFY_C2_S23.py，
51847 B / SHA256 72f19c0c9ef17617f29dc90ec639630328ee80d1351a7837e3aaa14ef822317e，
immutable blob 7d807577e72cfb283319cb3e5f7617b2d9b450ab。

本补充是对固定数学方案与实际源码的再次独立推导/文本审阅。没有执行候选、训练、采样、求根、inverse 或 provider。没有变更菜单、原证明、原源码或任何原件。当前未发现阻塞这个固定菜单的数学错误；下面逐项记录审查结果及不可外推的边界。

## 1. 完整 encoder 链的两种求导路线相等

源码353–361定义实际 E/F/g；377–385定义固定z下的 frozen backup。
对 terminal critic 参数系数记为 k,g，逐outcome有：

\[
D_z\bar U=(k,2k),\qquad
D_\theta\bar U\big|_z=(g,g+k).
\]

实际 encoder 的 \(D_\theta E=2\)，所以：

\[
D_\theta\bar U\big|_z+2D_z\bar U=(g+2k,g+5k).
\]

另一方面，先把 z=x+2theta 代入两条实际 transition，再对
b+kY+gtheta 求导，得到的正是同一个向量。取真实 boundary 的
k=1/4、g=1/8，得到 (5/8,11/8)，对应正文 U_minus/U_plus 的 theta 系数。

因此 source381–382 的 fixed-state K/G backup，接 source448 的 G+2K，
既没有漏 encoder 路径，也没有重复计算 encoder。共享同一个 theta
本身不会产生额外的一阶项；d/dtheta 的所有实际子路径已经展开。

若 g 已经是 total encoder gradient，额外加2K会重复；但本源382的
g+Ftheta*k明确是fixed-z参数导数，所以不发生这种错误。

## 2. 值误差改变 risk 系数，全部在 zeta 中入账

源码433–447对每个输入单独取两项 successor 的最大值误差eV，
并使用全域已定义的 affine boundary/critic 导数误差eK、eG。
这些不是只有值的离散表：E/F/g和frozen affine critic均给出了实际
可微邻域中的函数，所以对移动原子做pathwise微分合法。

对于真实与冻结的terminal值，都有 [-1,0] 值域。中间value线段仍在该凸盒内：
omega=1-(U-mu)/(4r)严格为正，且精确概率平均为1。后者来自
sum p(U-mu)=0的代数恒等式，不是从“数值mean区间碰到1”推断出的性质。

取真实/冻结系数为(d,omega)/(dbar,omegabar)，冻结方向场为Dbar，
则完整差值分解为：

\[
d\,E[\omega(D-Dbar)]
 +(d-dbar)E[\omega Dbar]
 +dbar\,E[(\omega-\omegabar)Dbar].
\]

第一项给true-field传播误差，后两项只使用已知冻结场范数。
在本固定参数下，|d-dbar|<=eV/32、|omega-omegabar|<=eV、
dbar<=1/2，因此后两项合界为17 eV Zbar/32。

空间方向Zbar=2|k|，参数方向Zbar=|g|+|k|。传播项分别为eK和
(eK+eG)/2，吻合source444–447。这里没有把未知true K/G范数代入自身递推，
没有遗漏由mu/r/d共同依赖terminal值而产生的系数变化。

score和根部直接g/c梯度确实为0：两个条件概率固定1/2、root STOP=-1、
cost=0。terminal直接theta导数为1/8，已包含在eG和上述完整Dtheta中，
没有误归零。

## 3. B 的加权误差不需要跨输入独立性

B严格使用source431声明的两个输入及各1/2权重。每个输入均完成
source435–455的完整总体资格；source456才加权，source458再写global证书。

固定分布下：
\[
J_B'=\sum_x\pi_x(G_x+2K_x).
\]
即使不同输入共享相同theta、相同critic权重，其误差完全相关，也有
\[
|\widehat g_B-J_B'|
\le\sum_x\pi_x(|\bar G-G_x|+2|\bar K-K_x|)
\le\sum_x\pi_x(E_G(x)+2E_K(x)).
\]

这只是确定性三角不等式，不依赖独立性或误差抵消。
全体输入误差界在同一完整确定性总体上取得，没有把finite visited subset
冒充全支持，也没有额外概率union要求。

本固定encoder的Jacobian精确为2，误差0，theta二阶导数0。
一般情况下必须增加Jacobian误差项、可能变化的Jacobian范数和外层分布导数；
它们在这里不是被忽略，而是由实际函数和固定law给出精确零或精确常数。
若pi依赖theta，还会出现sum pi'_x J_x；本菜单pi'_x=0。

## 4. 必须保留的目标语义边界

源码486–495实际定义：
\[
J_B(\theta)=\tfrac12J_{-1/64}(\theta)+\tfrac12J_{1/64}(\theta).
\]
这是完整输入分布下的平均条件NDU。每个J_x都经过自己的条件risk和H inverse；
不能将其解释为把四项joint outcomes混在一起后只做一次NDU。

具体地，在theta=0，两个条件均值为 -1/2 +/-3/512，
条件half-difference为31/512、33/512。因此：
\[
E_x[\operatorname{Var}(U|x)]=1025/262144,\quad
\operatorname{Var}_x(E[U|x])=9/262144.
\]
合并joint law的variance为1034/262144，多出了非零的外层均值方差。
而H inverse也不能任意移出输入平均。这是不同的目标，当前S23证书不对
该替代目标作保证。固定原稿/源码已经选择并保持平均条件NDU，所以不需改菜单。

同样，本C2只有root隐式NDU和terminal boundary两个层级，只有一个
非终端NDU backup；它不是两个递归非终端深度的实验。多层递归传播需另证，
不能仅因为保存了root/terminal两个critic就增加递归深度声明。

## 5. 整块rectangle和STOP裕量再次核对

E/F/g展开后：
mu=-1/2+3x/8+theta，h=1/16+x/8+3theta/8。
在|x|<=1/64、|theta|<=1/16，h范围19/512至45/512。
两条U范围分别为[-155/256,-133/256]和[-17/32,-11/32]。
root状态范围[-9/64,9/64]、terminal状态总范围[-25/64,19/32]也与实际映射一致。

sqrt(1+h^2)-1<=h^2/2给出Q>=903191/2097152>0；
Q<=291/512<1。固定root STOP=-1，只有一个continue，所以
A=H inverse(Q)>=4Q/9>=903191/4718592>0是全部非终端选择的统一裕量。
terminal无continuation，只用边界g1；没有遗漏另一个终端STOP/continue判断。

此处下界是整个rectangle的不等式，不是从两个更新端点数值推出。
source386–414记录这些边界；source474–476要求实际线段落入其中。
改变cost后的crossing负例581–586只复用risk，保持无资格；
没有把旧advantage当成新cost的解。

## 6. Hessian不遗漏encoder或同参数交叉项

把完整链先展开后，mu_theta=1、h_theta=3/8，二阶都为0。
因此：
\[
Q_\theta=1-3h/(32\sqrt{1+h^2}),\quad
Q_{\theta\theta}=-9/[256(1+h^2)^{3/2}].
\]
这已经包含同theta同时影响encoder、F_plus和terminal直接项的全部交叉依赖。
若仅对fixed-z目标求Hessian再沿用，系数会不同；本文没有这么做。

由H'至少2、H''介于0和1/4、0<Qtheta<=1：
\[
|J_x''|\le(9/256)/2+(1/4)/2^3=25/512.
\]
固定概率加权后仍成立。不存在需要再加一次encoder曲率的项，因为
此处已经是full-chain的真Jtheta2，而且实际encoder是affine。

该界与source468–480的basepoint误差球职责分开。S23只需当前点梯度球，
余项用整个theta线段的真Hessian；没有假设critic误差球在整段成立。

## 7. 两个物理更新的外推范围和程序顺序

source618–622先完成A/B两份资格，再分别进入run_case。
source508形成proposal，source511才计算true baseline；
source516真实改变物理theta，source517用新theta重新计算E/F/g；
source519比较实际目标差区间和正下界。

run_case在source505分别创建theta=0状态。两次更新属于两个独立目标分布场景，
不是同一个状态连续走到1/8。冻结critic共享不改变这个事实。
source543–546明确拒绝theta变化后复用旧scope。

source470只检查encoder error是否未知；整个fixed程序内部的A/B生产者
固定并证明其为0。proposal消费的是本程序已资格对象，不是通用外部证书
验证API。不能将它抽出后接受任意外部Etheta/Jacobian字段而仍声称同一证明。

完整范围仍是声明finite模型、两个完整fixed输入分布、对应单步和已证rectangle。
不是现实多模态神经encoder、任意多层NDU、连续域critic误差资格或全局参数最优。

## 8. 本次复核的结果与后继

没有发现固定源的加权residual、Jacobian链、STOP裕量或LJ公式需要修正。
原source/blob/menu保持不改。等待正常实际原件后再独立审计数值结果；
本补充不是运行成功证明。数量说明：R362原实际负例12项，本次C2-S23固定候选14项。
