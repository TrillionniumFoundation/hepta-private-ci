# HIA R4：单次预声明的细网格输入归一化

R3核实实际HIA和Core对A/B输入硬限制均为±Q，不是±8Q；8Q只用于中间量。A_scale=1时151个packed系数超界，因此未执行整数参考或native。R4不是修改输入界，而是另立协议，仅把R2的A_scale=2替换为ceil(2^12*maxabs(DAD))/2^12。这个单一确定性映射只依赖TRAIN正常矩阵，不是候选网格、lambda或目标搜索。

沿用R1已冻结普通间隔投影、lambda=2^-12、161×10支持、原变量顺序和R2二次幂Jacobi：D_i=2^(-floor(log2(A_ii)/2+1/2))。A'=DAD、B'=DB、theta=Dz，目标J(Dz)=||XDz-R||F²/n+lambda||Dz||F²；正则严格保留lambda D²。原A/B与D的二次幂变换往返必须相等。

B_scale仍是不小于max(1,||DB||F)的最小二次幂，只依赖RHS。送入内核的是RNE_Q28(A'/A_scale)、RNE_Q28(B'/B_scale)，恢复theta=D*z_native*B_scale/A_scale。Q28输入±Q、pivot>=65536、中间范围±8Q、tol512、六loan及64KiB上限均不变。

源码/协议先冻结，执行一次原整数参考并记录逐pivot/范围/残差轨迹。参考拒绝则停止此固定尝试，不native、不改gate、不重试。仅当完整参考通过，冻结六个owner及预期完整结果后执行一次实际HIA求解。

原生结果逐字匹配参考后，再比较原FP64同目标解和原坐标正常系统stationarity。门槛保持R2：maxabs(theta_native-theta_FP64)<=1e-3*max(1,maxabs(theta_FP64))；缩放stationarity<=1e-6。通过才执行10次F64块复制、完整13tensor重载核对，另11tensor不变，随后两个工件分别执行1495开发行和3498历史行forward，共4完整前向、2次特征生成。历史数据已曝光，无新blind声明或重新选择。

R4不重新拟合或访问TEST来决定缩放，不把已有FP64解喂进identity矩阵，不更改内核/编译器/运行时。原生规划与其他新目标优化研究相互独立。所有条件路径与失败保留；只在全部条件达成时才称为同目标原生规划到完整离线工件回放。
