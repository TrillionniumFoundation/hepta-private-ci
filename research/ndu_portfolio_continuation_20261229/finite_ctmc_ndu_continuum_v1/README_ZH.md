# 有限 CTMC 的联合矩 NDU 连续时间界

本阶段完成的是条件明确的数学推导和独立源码审阅。没有求解 ODE，没有生成 CTMC 样本，也没有调用模型、原生核或训练。原理论稿与候选清单中尚待审阅的状态作为历史原字节保留；其后两份独立审阅已完成。

## 固定问题与结论

理论针对固定有限状态集合、每状态有限非空动作集合、固定时间齐次生成元 \(Q^a\)，以及明确的确定性可测 Markov 反馈。它使用特定联合矩 profile：
\[
T_\Delta^aY=H_\Delta^{-1}\!\left[\mathbb E_aY-\beta\Delta
  \left(\sqrt{1+\operatorname{Var}_a(Y)/\Delta}-1\right)+\Delta r^a\right],
\quad
H_\Delta(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u .
\]
其假设包括 \(\rho>\lambda\ge0\)、\(\beta M\le1\)、\(G\in[-M,0]^N\)、\(-R\le r_i^a\le0\)，以及
\(R\le\rho M-\lambda\log\cosh M\)。生成元和参数在时间网格细化时保持固定。

在这些前提下，原稿证明了共同不变盒、有限时域唯一解、可测最优反馈，以及离散备份的单调性和
\(C_\Delta=[1+(\rho-\lambda)\Delta]^{-1}\) 收缩。对 \(P_\Delta=I+\Delta Q\)，当 \(\Delta\bar q\le1\) 时，
\[
\mathbb E_i^aY=y_i+\Delta s_i^a(y),\qquad
\operatorname{Var}_i^a(Y)/\Delta=\Gamma_i^a(y)-\Delta[s_i^a(y)]^2 .
\]
有限步长的负修正项完整保留；把它删掉会改变离散问题。

原稿给出显式 \(B,L,A,K_1,K\) 常数，并证明固定有限问题的完整值误差
\[
E_\Delta=K\Delta^2\frac{1-C_\Delta^H}{1-C_\Delta}=O(\Delta)
\]
及所选完整策略的连续时间初态损失
\(\min\{M,\gamma+2E_\Delta\}\)。这里 \(\gamma\) 是离散完整策略损失界；局部动作间隙不能替代它。逐区间固定的反馈表仍根据跳跃后的当前状态选择动作。

## 置信度与反馈补充

[原稿独立审阅](review/INDEPENDENT_REVIEW_V1.json) 提出两处非阻断澄清；[补充稿](CONFIDENCE_AND_MEASURABLE_FEEDBACK_ADDENDUM_V1_ZH.md) 与[补充独审](review/ADDENDUM_REVIEW_V1.json) 明确闭合它们。

固定单网格置信度 \(1-\alpha\) 下的上界消失，不能单独推出依概率收敛。对网格序列，补充明确要求 \(\alpha_m\to0\)，并保留充分样本标度
\(n_m\Delta_m^2/\log(8J_m/\alpha_m)\to\infty\)。可求和的失败概率在共同概率空间上给出相应几乎处处结论；同时覆盖还须显式分配总置信预算。数值成功筛选的概率与未报告失败的损失定义另行处理，不把成功条件下的覆盖率默认为原覆盖率。

可测反馈的比较通过共同盒外的截断延拓、绝对连续正部最大差、几乎处处微分不等式与 Gronwall 给出，不要求反馈随时间可微。这些补充不修改原算子或常数。

## 与当前实现的边界

现有 H36 的确定性服务阶段图不是保持 \(Q\) 固定的 \(I+\Delta Q\) 细化族。本理论没有重命名其原误差门、改写旧实验结果或证明自然 HCSN 跳跃率。一般连续状态只得到所列局部一致性；完整 PDE 收敛、强制 reset 边界和瞬时干预仍需各自条件。

这里的最优反馈结论只覆盖上述固定有限控制问题，不是任意神经效用生成元、随机混合策略或神经参数全局最优结论。在线编码可用信息、状态抽象、转移率标定、真实质量与完整 setup/物理成本仍须独立证明和测量。

## 原件与身份

[完整原理论](THEORY_SOURCE_ONLY_V1_ZH.md) 保持 14,794 B，SHA256 为 e62b0308818763c4d1fb1c224b2e237f911370c4c639362b0fd0d3990d9ca4d5；补充保持 4,069 B，SHA256 为 0ee3ace5e5e8d9f8f88387e18caac71124b5bb2076f0220cbb073d28d6a10bfb。协议、两份候选清单和两份独审按原字节归档。文献仅保留原稿中的来源链接，未复制外部 PDF。发布清单逐项绑定原件、快照、字节数、SHA256 与 Git 对象身份。
