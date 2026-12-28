# Finite public-mark jump verification, source only

主交付为389行自包含中文证明与4个未执行解析回归设计。
它是独立有限marks、有界强度、Lipschitz标量BSDE数学profile，
没有改原canonical、stopped-control、Head VJP或生产代码。

核心区别：
- 一般f_K非零时，jump乘积必须带正因子1+χ；原canonical若f_K=0，Γ可连续。
- 公共生存/Done信息、物理compensator、post-reset停止目标、C/clock/P均显式保留。
- 精确误差是boundary减residual；可行策略上界不自动给共享θ可实现的selector。
- 冻结路径VJP与物理law导数分开，后者含ΣK·λdot，task posterior不能代替环境law。
- 费用采用声明的terminal-cost合同，仅扣一次；变量平移须带补偿费用和K的平移。

四例分别暴露遗漏jump乘子、负乘子导致比较反转、
漏强度梯度/平均Done时间、非法未来mark选择器及重复扣费。
它们只有固定输入与解析期望式，actual全部null，没有可dispatch请求。

SOURCE_STATUS及PRIMARY_SOURCE_READ_LOG列实际读取范围。
Royer publisher只读了工具返回的指定节段；另一publisher打开失败完整保留。
没有复制论文正文，没有把一般BSDE背景称为新原创定理。

建议仓内路径：
research/ndu_completion_20261219/recursive_control_20261222/finite_mark_jump_verification_v1/

本包可供Root全文审阅和后续另行冻结参考；不代表生产已接入或已有训练收益。

Root subsequently read the complete 389-line proof and all eight accompanying members. ROOT_REVIEW.json records independent checks of the multiplier, costs, stopped identity, law derivative, PDE convention and four analytic designs. K uniqueness is understood modulo lambda dt dP-null sets. No mathematical entry or production execution is added by this review.
