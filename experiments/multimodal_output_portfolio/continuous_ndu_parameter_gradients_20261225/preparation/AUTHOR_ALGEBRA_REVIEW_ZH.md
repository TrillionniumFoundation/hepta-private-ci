# 作者代数复核记录

这是新文稿的作者静态复核，不是独立 peer 审读，也不是数值资格。root 和 peer 是否审完由各自后续收据决定。本轮模型、求解器、数据、差分和训练调用均为 0。

逐式核对范围：

1. 同一个固定 A>0 给 beta=2A；Itô 的 beta*A*U|Z|² 与 beta²*U|Z|²/2 抵消，变换后 driver 的三项分别为 -rho*u*logu、-kappa*u*(logu)^3/beta²、-beta*r*u。统一屏障允许使用邻域内不活跃的平滑延拓。
2. Fu 含 logu 的 +1，以及 cubic 导数的 +3(logu)²。参数源项是固定 U 的系数全导数；状态/策略导数来自真实闭环前向切向。
3. 信用过程 D 的漂移是 -(rho+3*kappa*Y²)D，噪声为 -beta*DZ；其有界性与 Z 的 H² 使期望质量恒等式合法。终端质量通常小于 1，不误写成外部 CE 概率。
4. 物理伴随的 Itô 交叉项产生 q^T*Sigma_theta，和所有 Sigma_x 链；不把扩散参数的变化改写成漂移 likelihood score。
5. 原 Y/Z 的反变换微分包含 Lambda*dotU/(beta*U²)；高阶矩用于产品收敛。全局标量 beta(theta) 的单独附录还包含 terminal 的 -dotbeta*g、F_beta、Y 的第二项和 Z 的额外 beta 项；state-dependent A 仍排除。
6. 外部矩导数为 -eta E[exp(-eta R)dotR]；CE 导数是归一化权重。主目标最大化而矩约束不大于门时，L=J-lambda(M-B)，违反约束的 dual 更新增加 lambda。
7. 近似界分别控制 terminal、driver、a/b/xi 的误差；正 U 下界在反变换梯度界中明确。只有值误差不保证梯度误差。人口 law 与经验回归误差未混称。
8. 可见过滤、固定条件目标、root context 聚合、基线是否固定与费用时点均单独声明；没有向 policy 提供隐藏 target。HJB/承诺控制只作条件接口，不声称可行类或最优性已求得。

来源复核：已用 h_file_info 只读重新核对 [C] 的 34570B/f2ef9644 与 [PCE] 的 28202B/06284006 原文字节身份。primary literature 使用 Pardoux 作者讲义和 Briand–Confortola 作者 arXiv；未从第三方摘要推导项目成立。

此收据只记录数学和文本范围，不替代后续完整独立审阅。保存和 ZIP 操作是静态交付，不计作科学执行。
