# HIA R2：同一冻结目标的二次幂对角合同变换

R1 的普通间隔投影、lambda=2^-12、161×10支持与候选选择均冻结。R2不重新拟合、调参或读取测试来确定变换。给定原TRAIN正常系统A=XᵀX/n+lambda I、B=XᵀR/n，固定D_i=2^e_i，e_i=-floor(log2(A_ii)/2+1/2)。D只由正的A对角确定。目标改写为J(Dz)=||XDz-R||F²/n+lambda||Dz||F²，正常系统为DAD z=DB；正则严格为lambda D²。D正且可逆，theta=Dz，实数目标与原问题一一对应。二次幂变换还必须通过全部矩阵/RHS的浮点往返相等检查。

固定A_scale为不小于max(1,maxabs(DAD))的最小二次幂；B_scale为不小于max(1,||DB||F)的最小二次幂。后者只由RHS决定，没有使用已知解选择缩放。编码(DAD)/A_scale、(DB)/B_scale为最近偶数Q28，输出需恢复theta=D z_native B_scale/A_scale。原核的输入域、pivot>=65536、中间范围8Q、tol512、六loan、64KiB上限均保持不变。

源码/输入/协议先冻结；一次原整数参考检查完整系统，记录每个到达的pivot、到达的残差行、最大受限操作数与拒绝位置。若参考拒绝，不执行native，不重试。仅当参考全部通过，固定所有原始owner和预期结果，再执行唯一一次实际HIA求解，保存六个完整returned owner后逐字核验。

成功时在原坐标比较冻结FP64解：maxabs误差<=1e-3*max(1,maxabs(theta_FP64))，原正常系统缩放stationarity<=1e-6。该门槛是明确数值验收而非形式化实数误差证书。记录原矩阵二次型误差、原坐标残差和范数。对齐通过后，10次实际F64 HIA复制生成全13tensor工件，核对其余11tensor；分别对新工件和冻结FP64候选执行1495开发行及3498历史行forward，共4完整前向、2次原特征生成。没有新候选选择、生产发布或新blind声明。

条件计数：参考拒绝=0 native；参考成功=1 native；native及原坐标对齐通过才有10 copy+4 forward。失败均保留。任何替代预条件器必须另立协议，不属此次固定尝试。本阶段与root的新解析交替投影fit研究独立。
