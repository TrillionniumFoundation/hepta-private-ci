# 已失败监督basis的固定TRAIN损失分解

只读本轮完整TRAIN和封存参数/预测。全部8配置固定，原输出尺度不变；
不读取任何future数组，不产生新候选、输入或标签。没有新的fit、
SVD、QR、encoder状态步；原监督计算的成本不删除。此处对标签进行
算术诊断，不称0监督工作。

每配置固定4个已保存预测：provisional_full、SVD压缩初始预测、
最终refit的26维head、原CV-PCA。将物理预测和原TRAIN目标都除以
原output_scale，按两dt、4成员、64时间行计算两族/逐输出MSE。

令e=Y−full，delta=full−initial，则
  risk_initial−risk_full = mean(delta²)+2mean(e·delta)。
全部交叉项和算术余项保存。报告risk_final−risk_initial与
risk_final/risk_oldCV，不能把refit降低TRAIN误差当成future泛化。
同一物理标签的dt复制不是新增独立监督。

从原stored W/s/c/Q重建共同单位M和每population残余系数R_i。
实际delta_i=Z_i R_i，转换回同一原output_scale后，完整保存
8×8×4的K_ij=mean(delta_i delta_j)：
总压缩预测差平方=sum_ij K_ij；
within=sum_i K_ii；cross=sum_(i≠j)K_ij。
不假设population独立，不裁掉负cross，不把cross强行归零。
验证sum_i delta_i等于原封存full−initial。

另在provisional目标归一化单位下比较系数tail与状态加权损失：
  actual=mean ||Σ_i Z_iR_i||²；
  isotropic=(mean||concat Z_i||²/224)·Σ_i||R_i||²_F。
isotropic只是各坐标同方差且无相关时的参考量，不是实际统计假设。
报告actual/isotropic、系数tail占比及原逐样本范数界；不从结果
调整rho、rank、通道RMS或重新训练任何basis。

相同原数据重新算共同通道RMS与M，必须逐bit吻合原存储；
8次full TRAIN head与8次压缩初始head矩阵计算只作重构核验，
完整计作16个诊断线性求值，非0计算也非新的future预测。
差值容差2e−10·(1+参考最大值)，原风险分解恒等式同门。
完整参数/数组/source pins、读取字节和wall/RSS保存。

32个标签残差数组、65536个标量标签残差项（8配置×4arms×512×4）
明确计费；cross复用这些残差。只读的标量汇总/重构不增加独立
science N。原失败H0/4、ordinary0/4、原5已观察+1UNKNOWN、
UNANCHORED、retention NOT_ASSESSED、adoption HOLD保持。
不新增future；诊断结果只决定后续假说是否有必要。

