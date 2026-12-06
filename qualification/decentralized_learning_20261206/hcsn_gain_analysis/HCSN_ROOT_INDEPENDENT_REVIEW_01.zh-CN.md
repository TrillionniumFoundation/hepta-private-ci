# HCSN 增益与异步条件的独立复核（root，2026-12-06）

## 已读对象

本复核只读源码、数学推导和固定参数，不运行 HCSN、不生成样本、不拟合、不打开新的 holdout。

- HCSN_BLOCK_GAIN_PROOF_02.zh-CN.md，SHA256 d9cc51662e1c80b9879bc977fa5c2e7a46b3c0460e91033e1d5396a1e606c383。
- HCSN_DELAY_SPARSE_ADDENDUM_01.zh-CN.md，SHA256 0660e2c9e1cf73ec0aca0cb903de6930df28dab414cdd169c2c6b503e26451f6。
- HCSN_COMMON_NORM_ASYNC_01.zh-CN.md，SHA256 0fffa2d720e1a480c00999d04f2b83476b3e5413fc7846791d0bfebd32bf640b。

源码来自 hepta-private-ci@951e6f06b6b5a0595a3714df7767426f8e71c546。model.py、deployment_precision/backend.py 已完整阅读；dynamic_flux_qualification/study.py 的 geometry/rates 相关块已读；hx_reset_bridge/study.py 已取得完整固定字节，复核其 SUPPORT、TRUTH 与引用关系，未将未读的价格/拟合代码列为本次独立复核范围。四源码 SHA256 以被复核 v2 的身份表为准。

## 数学结论

1. 原模型扩展状态的两 age 行向 active reset 和另一 age 的映射不同。两 age 当前消息相同而一步输出支撑不交，构成完整单纯形上一步严格 TV 收缩的反例。该反例不宣称实际训练轨迹发散。

2. Q 的列和为负的底部离开率。R=(I-hQ)^(-1) 与 f=h down0 e0ᵀR 满足 [R;f] 列随机。扩展 A 的列随机性依赖 reset 的概率条件。实际固定 reset 常量为 (1/4,1/2,1/4)，geometry(26) 对应零基索引 (2,7,12)，因此这个版本的 reset 条件可核实。

3. B(-z)=B(z)+z 与 B'(z)<0 给出 -1<B'(z)<0；相邻双向率的导数绝对值之和等于 kappa。逆矩阵导数、R 的 L1 非扩张及 f'=-1ᵀR' 给出 beta=2h kappa。1/325 仅是指定精确十进制实数参考的值，不能直接作为 FP32 证书。

4. Neumann 正路径项可逐项下界 R。有限路径、正率和共同 lambda 产生严格正 L；两步 active 行分别为 R1R0、R1r、r，故 b_j=min(r_j,(Lr)_j,min_k(L²)_jk) 是所有列的共同下界。epsilon=sum b_j 支持两步零质量收缩。这是充分条件，极小 epsilon 不能解释为实用收敛速度。

5. 沿同一参考驱动序列作两次 telescoping 后，正确两步矩阵为 (1-epsilon)I+2 beta C+beta² C²，C_ij=osc(F w_ij)。rho(C) 的非负矩阵讨论和 DAG 的对角谱结论成立；大单向边仍可造成巨大瞬态及范数条件数。

6. 延迟补充按原 tick 建立历史窗口，不把两步索引误当原 tick。其 D+2 历史窗口、(2+g)扰动常数及固定初始历史的前提均被保留。这里比较同一消息/调度序列，不推出不同稀疏发送策略和密集发送策略的输出相同。

7. 共同零质量范数 max(TV(z),rho^(-1) sup_u TV(A(u)z)) 是范数，且 TV<=*<=TV/rho。任意两步积收缩与 rho²>=1-epsilon 给出每步 rho 收缩。选择 rho=1-epsilon/2 不需根号且满足条件。驱动敏感度必须同步放大 beta/rho，最终 q*=rho+beta c/rho；未遗漏这一代价。

8. 部分更新在相同调度、每 B tick 公平更新、消息年龄至多 D 的合同下，等待 B+D tick 后旧历史全部离开，给出窗口收缩。公平性和延迟上界仍须实际运行时执行。

9. FP32 误差通常含非零质量分量。质量与零质量分解正确；仅单步质量误差上界一般得到线性累计，不能套用零质量收缩地板。Thomas residual 的组合 active/event L1 界成立，但实际 rates、乘加、参考域和重归一化算法是否改变模型均仍需独立处理。

## 复核结论与未闭合项

以上是**源码绑定的条件实数证明通过静态复核**。它没有给出当前父体通过稳定性证书的数值结果，没有证明实际 FP32 的长期质量守恒，也没有证明学习有用性、授权或 Chain 贡献。实际 interval rates、显式 epsilon、父体 C、共同 v/q、调度及数值共同域仍应逐项交付和检验。后续数值否定或过于保守的结果必须保留，不得用该静态复核覆盖。
