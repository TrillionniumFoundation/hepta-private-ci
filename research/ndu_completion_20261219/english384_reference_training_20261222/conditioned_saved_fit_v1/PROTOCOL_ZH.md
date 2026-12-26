# 保存数据上的 English384 critic 稳定拟合后继

## 目标与已有事实

本入口只重拟合原 f=0 参考实验的 critic。原实验 H1a2b44c649a-d253-34b2d 完成了一次构造、640 次 forward 和三种固定拟合；技术 H0 不代表质量通过。原 learned/P0 在 calibration 的全部根状态都裁到四个 +4 并 tie-abstain，旧权重、200 步记录、teacher、calibration/test 和负结论全部保留。

旧步长 1/8 在原控制坐标和偏置构成的一个子空间已经过大。精确 Q24 Rayleigh 下界大于16，所以 eta×lambda_max 大于2。这个结论不借 calibration 调参，也不要求猜测 NumPy 的误差方向。约束投影可能把发散变成边界振荡，不能据此声称一定趋于无穷。原 L1 径向缩放不是欧氏 L1 球投影；两项都是拟合方法问题，不能通过改 tie 或放宽 clip 解决。

## 固定拟合数学

训练目标、每列 legal mask、各列分母、ridge、384+384+32 输入、偏置、约束内缩65535/65536、Q24 量化、效用乘64、clip 与 selector 全部不变。只替换 critic 的 fit_kernel；task/P 的旧函数和原 reference 默认入口仍保留。

对每列 j，以 z=(x,1)、n_j 为该列合法样本数，使用精确上界
Lbar_j = 2 sum_legal ||z||²/n_j + 2/1024。
偏置进入 z 能量，但不收 ridge。步长为不超过1/Lbar_j的最大二进制幂，完全从 fit 输入决定。固定200步，无回退、重试、早停或按 calibration 选参。

