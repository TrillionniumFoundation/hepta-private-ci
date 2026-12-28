# PFT定理与输入—输出权重逆问题的对应

固定审读版本：[hepta-papers 8ff02764](https://github.com/TrillionniumFoundation/hepta-papers/tree/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/source)。本次完整阅读02_framework、03_analysis，并核对02_inherited_theory的全局可解性、单调值、martingale闭合、sharp-limit证明，以及01_proofs的有限Bellman与adjoint证明。此范围不是全论文每条证明的重新核验。

| 对象 | 初值 | 终值/边界 | 其他必要信息 |
|---|---|---|---|
| 完整训练状态X=(U,M,C) | 权重、优化器记忆、抽样上下文 | 完整训练过程得到X_N | 更新Psi、条件抽样分布、训练动作 |
| 未来成本V | 向后递推求出 | Phi(X_N) | stage/terminal cost、transition kernels |
| 标量fully coupled递归族 | 给定标量u | calY_T=0 | 指定b/f/sigma族、控制与coercivity |

prompt不自动给出X_0的权重与optimizer memory，solution不自动给出Phi、D Phi或calY_T。

原文标量递归族的noise为eta(y)sigma_u−kappa z。其全局唯一性要求A0=q_u−k_R||R'||>0及B0>D0²/(2A0)+E0²/(2kappa)。证明比较同一控制下的状态，以sigmoid单调性和Young不等式建立严格交叉能量估计。给定该族及边界后才能推出唯一三元组；sharp-limit的强收敛同样针对该族。它不是任意Transformer从token端点到全参数的唯一逆映射。

新增非凸终端两解反例不否定上述有条件定理；它证明不能省略系数、单调性与边界假设。应用到实际训练需要逐一闭合：

1. 从真实loss、完整optimizer更新与抽样构造动力学，或直接使用有限步Psi。
2. 检查输出可达性与逆像，明确额外的最小改动/协方差选择原则。
3. 给出实际D Psi、D Phi或可替代的受限解析结构，计入hidden提取、求解、保护与验证成本。
4. 参数提交后验证未见质量，并独立比较端到端训练资源。

原文有限adjoint是精确复合求导规则，并讨论反向微分；FBSDE术语本身不消除微分/优化成本。已完成直接线性头确实不调用backprop，同时使用了固定backbone、完整hidden、线性输出与有限H/P/D约束。其端点成功及缓存风险下降不能代替未见NLL/NDU证据。

当前peer实验分解的是明确的强凸固定特征目标，其条件收敛与两host数据流不能推广为全层LLM训练或独立共识。HIA承担计算实现，也不会补回观测中缺失的识别信息。
