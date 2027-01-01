# 固定 law 组合误差迁移：v2 独立审查

**v2 通过。** 绑定原件5959B、SHA256 6df969499ce3434e2bad1fe60a82b6be68561795783f714a10784fb8e8c24e66。原v1的5124B原件单独保留，不回填其审查状态。所有工作均为源码文字及纯数学审查，没有样本、协方差估计、矩阵分解、求解器、模型或参数修改。

## 已关闭的取得性缺口

v1在费用存在时使用真实最优点，却没有明确保证取得。紧凸域与凸费用本身不足：W=[0,1]，mu=-1，Sigma=1，beta=Delta=1，取c(0)=1而c(w>0)=0。该费用凸但不下半连续；净F(0)=-1，而正w处F=-w+1-sqrt(1+w²)趋于0，sup不取得。这里仅给符号反例，未运行数值。

v2正确作了两项区分：

- 全局差改成 sup_W F-F(w_hat)<=eta+2e，对任意w先界定再取sup，不需要存在w_star。
- 稳定性距离界单独要求真实最优取得。无费用时连续性+紧性足够；有限下半连续费用使净目标上半连续，在紧域取得。凸费用还保留强凹常数。

## 逐条误差链

rho'(v)=beta/[2sqrt(1+v/Delta)]在v>=0上介于0和beta/2。两协方差PSD使两个方差及其间线段位于有效域，因此均值Cauchy–Schwarz和协方差算子范数给出

e=R e_mu+(beta R²/2)e_Sigma+e_cost。

这不依赖正定性或最小特征值，允许奇异协方差。若做PSD投影，必须用投影后矩阵对真实Sigma的总误差，不能无证明沿用投影前数字。

对同一个可行域中的w_hat，估计目标差eta与两端统一误差相加，得到真实sup差eta+2e。近似求解器目标若另有统一误差e_num，使用eta_num+2e_num有效；数值可行性误差不包含在这个标量目标差里。

编译到实际执行组合时，写d=w_tilde-w_hat：
均值差不超过||mu||||d||；方差差为2dᵀSigma w_hat+dᵀSigma d，不超过||Sigma||op(2R e_w+e_w²)。再乘beta/2并加均值项，即原e_compile。有适用的路径无关Lipschitz费用时再加L_c e_w。两点都要真实可行；量化距离小不能替代simplex、仓位或杠杆条件，也不能把任意神经权重Frobenius差当作执行组合差。

总差eta+2e+e_compile成立，但每项必须针对同一law和费用定义。候选下界严格高于旧策略上界才证明改善；区间重叠为未确定。求解次优性和候选绝对估计误差不是同一类量，不应重复计入。

## 强凹常数和距离

beta>0、Sigma正定时，前稿Hessian界和s<=s_max给出

-H>=m_F I，m_F=beta lambda_min(Sigma)/s_max³。

对取得的w_star，二次增长界和distance<=sqrt(2B/m_F)正确。不可微凸费用也可以不依赖环境次梯度存在性来证明：对(1-t)w_star+t w应用强凹性，利用w_star最大，除以t，再令t趋零，直接得到gap>=m_F||w-w_star||²/2。凸费用不会削弱该常数。

beta=0或奇异Sigma不能凭本公式得到正的全空间常数；若只有可行差子空间正定，必须明确其对应界。

## 适用边界

所有e_mu、e_Sigma、e_cost、eta、e_num、e_w与映射常数是待实际验证的确定性前提。本审查没有把有限数据自动变成这些界，也没有赋予Pocket新的金融联合收益law或真实组合桥接。

严格递增g逆变换保序；若相关域g'>=m_g>0，F绝对误差到U最多除以m_g，原例1.015正确。它不传递目标凹性。

机器审查见INDEPENDENT_ERROR_TRANSFER_REVIEW.v2.json；原v1/v2全文各自置于source_v1和source_v2，所有SHA在FILE_MANIFEST.json。宿主offline期间只保全immutable Git对象，不宣称已新增本地文件或Library版本。
