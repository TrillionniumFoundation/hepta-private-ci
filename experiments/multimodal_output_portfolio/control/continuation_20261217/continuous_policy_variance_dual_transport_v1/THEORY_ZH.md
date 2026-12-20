# 952 条固定 variance cut 的零 LP 对偶搬运

状态：静态准备。使用 ROOT 已实际正常执行的 1920 菜单与其 952 条完整 cut；本件没有重算 variance 案例，没有重新求 LP、R、inverse 或模型。只有源码审后 ROOT 按冻结 PROCESS 唯一执行并验收全八件，才会产生新的科学结果。

## 1. 原始对偶符号和范围

变量 x>=0，目标 max c^T x，原系统为 Ex=e、F0 x>=f。c 只有八个根 U 分量，各为1/8。E 有232行，F0有3624行：原2112F、1088 K16切线、424单位上界。维数424不变。

旧原尺度 certificate 已由独立 checker 全量核验，含232个自由 y、3624个非负 z，并满足

d0=E^T y−F0^T z−c>=0，
B0=e^T y−f^T z。

本次仍重新读取并计算所有旧列与 B0，不能只相信一个 valid 布尔。输入同时绑定旧 producer 和旧 independent checker 的完整 y/z 字节，逐项相等后才使用。

## 2. 952 条固定新 cut 只产生非负列余量

原 inner cut 为
S_G+C_tW_G−D_tz_G>=0。

已实际 1920 菜单给
S_G−αL_G+C_tW_G−D_tz_G>=0，
L_G=sum_{physical n∈G}r_nν_n，
r_n=u_parent(n)/2，ν_n>=0。

故新完整矩阵 Fν=F0−A，A>=0，只在952个inner行、32个root refine occupancy列非零，RHS完全不变。所有原232E、2112F、32κ、136根切线、424单位上界都保留。

继续使用旧 y,z，则新列余量

dtemp=E^T y−Fν^T z−c=d0+A^Tz=d0+Δ。

Δ>=0 且除32个root refine列外全为0。源码既通过完整矩阵转置计算 dtemp，又通过物理 L_G 的加权系数独立累计 Δ，然后比较全部424列。

## 3. 原 minmass 行吸收余量并降低 dual 上界

对每个上述 root列 j，原F中已有单位行 x_j>=1/16；记其行号 k(j)。没有新增阈值或约束。把该行 dual multiplier 改为

z'_k(j)=z_k(j)+Δ_j，

其余 z 不变，y不变。因为 Δ_j>=0，全部 z' 仍非负。单位行只影响一列，因此

E^T y−Fν^T z'−c=d0>=0。

对偶目标严格按原RHS变为

Bν=e^T y−f^T z'
  =B0−(1/16)sum_j Δ_j。

只要总 Δ>0，就比 raw B0 严格小。这是完整 dual certificate，不是由近似 primal 推断的上界。代码会重算全部424最终列，要求每列精确等于旧 d0；核全部3624 multiplier非负；并用完整 E/F RHS 重新计算 Bν，核减项恒等式。没有新 clipping、容差或 epsilon 修复。

这里仅吸收 cut 引入的 Δ，不把旧 d0 的其他正余量偷偷用于额外搜索。固定更新恰好32次，零值也保留，不按收益筛选行。

## 4. 新证书覆盖的对象与禁止双重扣减

已正常验证的 ν 对同一整个 P 有效，且修正 inner inverse 输入仍在[0,1]。对任何 u∈P，设 z_G=W_Gg((S_G−αL_G)/W_G)、U_c 为去掉根方差的递归根值。这些真实 floor-relaxed 值满足所有新 cuts和单位上界，所以 Bν 覆盖 sup_P V^ν，从而覆盖原共享 NDU 的最优值。

已有解析 B0−D_inner 也覆盖 sup_P V^ν。因此选用

U_selected=min(Bν, B0−D_inner)。

不能再从 Bν 减 D_inner，否则可能重复扣内层同一项。源码明确禁止这种联接；历史 B0、Jensen/linear 界和旧解析界都保留。是否比已有 B0−D_inner 更强，只能在实际执行后精确比较，不能提前承诺。

本次不加17/221184。该数是固定切线相对相应理想外松弛的网格误差；新 dual 本身已经覆盖整个切线 LP。也不声称新LP求解成功：没有调用任何求解器，更没有证明LP最优或原共享类全局最优。

## 5. 完整有限验收

1. 绑定48个原件，包括四条正常结果链的源码、输入、终态、manifest和全部原字节。先核全部原数据、原质量门、物理group/reach。
2. 重建全部232E、原2112F、旧1088cut和新1088cut；逐条比较实际952 replacements及136原根cut，全部3624 RHS逐一相等。
3. 读取已正常证明的64个 ν，核physical支持和reach，不重算1920 variance。
4. 核旧232 y/3624 z，完整424旧列；核换cut后的424列和完整Δ；固定更新32个原minmass乘子；核424最终列和3624新乘子。
5. 保存完整新 E/F、完整 y/z、新旧所有424列余量、32条更新记录、旧B0和新Bν。不得只保存成功布尔。
6. 保留三profile、三real lower选择的九个差距条目。mean/MV沿用自身原上界，Hamilton16 reference不作continuous class lower。lower区间只复用已正常证据，不新增R。

optimality gap仍是[0,U−lo]；U−[lo,hi]仅是上界与候选值差的区间，不是正的最优gap下界。

## 6. 资源和已知未闭合部分

预算继续25CPU/40wall，seal28/43，CPU30/31、512MiB、单文件1MiB、总产物4MiB、单核、nice>=15、45秒alarm。无模型/优化器依赖，仅标准库。源码不在准备阶段执行、编译、AST或import。异常保留未知前缀，无自动重试。

这个搬运尽可能利用现成的有限证据，成本低，但并不消除between-node variance、root variance或全72节点共享头的表示松弛。当前主gap约0.01731，前一次 inner解析扣减约0.00001166，不能把持续削减局部风险项当作结构性问题已闭合。完成本次搬运之后，进一步主要工作应针对共享参数在全72节点上的共同可实现性；根variance文档保留作严格后继命题，未开新数值菜单。
