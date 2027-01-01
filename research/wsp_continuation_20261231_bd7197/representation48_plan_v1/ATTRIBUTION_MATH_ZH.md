# 五设计归因的数学与源接口

**范围：**结果后提出的研究设计与纯推导；未运行本包、未读面板数值。不主张文献新颖。原件依据为 reference/task_model.py、contract.py、clock_model.py、stem_model.py、gaussian.py、family_trace.py 及其 SOURCE_BINDINGS.json 身份。数学解释不改变任何既有字段或已有执行状态。

## A. 先区分信息量和固定 head

令 \(\mathcal I_t\) 为同一可用观察历史，\(\eta_t=P(Z_t=+1\mid\mathcal I_t)\)。二元 0–1 条件风险为：动作 +1 时 \(1-\eta_t\)，动作 −1 时 \(\eta_t\)。所以 Bayes 动作只比较 \(\eta_t\) 与 1/2。对针对 Z 的 proper scoring rule，报告条件分布的边际即是 Bayes 最优；严格 proper 时具有对应的唯一性，允许边界与并列规则。

此结论不等于任何近似 bank 的输出就是 \(\eta_t\)。它也不保证一个固定、受预算约束、读取 48 维特征的 head 会实现 Bayes 规则。它只排除“为了预测当前 Z，完整参数 joint 在信息论上必然优于准确的符号边际”这一错误前提。

本包所测的是后一个实现问题：固定原 old24、固定六字段，分别替换 q 的边际、假设质量与关联。当前 proper-score 只施加在符号边际；head 的任意 score 不被伪装成概率。

## B. 原字 F64 的规范化

把每个保存 F64 当作精确有理数。设原正 joint \(q^O\) 和聚合 Gaussian joint \(q^G\) 的精确总量分别为 \(t_O,t_G>0\)，均在原 1e−12 规范化容差内，而非假定严格等于 1。记：

\[
w^O_k=q^O_{k,+}+q^O_{k,-},\quad
\pi_O=\frac{\sum_kq^O_{k,+}}{t_O},\quad
\pi_G=\frac{\sum_kq^G_{k,+}}{t_G},\quad
\tilde w^G_k=\frac{t_O}{t_G}(q^G_{k,+}+q^G_{k,-}).
\]

于是五设计为：

\[
q^O;\quad
(w^O_k\pi_O,w^O_k(1-\pi_O));\quad
(w^O_k\pi_G,w^O_k(1-\pi_G));\quad
(\tilde w^G_k\pi_G,\tilde w^G_k(1-\pi_G));\quad
\frac{t_O}{t_G}q^G.
\]

四个派生目标都是正向量，精确总量均为 \(t_O\)。在理想域，前两者的符号边际相同，后三者的符号边际也相同。因此其 Bayes 当前 Z 动作及 proper-score 应一致；固定 head 未必如此。坐标舍入到 F64 后的微小不同单独记录，不能悄悄再归一化或裁剪。

原 qO 不重新序列化成新的浮点数值：从原 C.joint 输出转为 Python float tuple 保持 binary64 位。其它四设计各坐标只做一次 float(Fraction)；保存实际 q 词和精确 L1 舍入误差。

## C. 主字段的精确关联恒等式

原 contract.load_fields 逐字检查主字段的两行中心化，以及 posterior 有效行差系数为 \((a_k,-a_k)\)、\(a_k\ge0\)。这些 \(a_k\) 来自**实际 F32 词的精确差**，不是拟合的新超参数。

对任意本设计精确目标 q，令 \(t=\sum q\)、\(r=q/t\)、\(w_k=r_{k,+}+r_{k,-}\)、\(d_k=r_{k,+}-r_{k,-}\)、\(m=\sum_kd_k=E_r Z\)。因为 \(\sum_kw_k=1\)：

\[
\sum_k(d_k-w_km)=m-m=0,
\]
\[
\sum_k a_k(q_{k,+}-q_{k,-})
=t\left[m\sum_ka_kw_k+\sum_ka_k(d_k-w_km)\right].
\]

这正是源码 primary_association_decomposition 所检查的等式。若 \(a_k=a\) 全同，关联项为 \(ta\sum_k(d_k-w_km)=0\)。若 q 是相同总量的独立积，逐个 \(d_k=w_km\)，关联项也为零。

原 q 的总量 t 未严格等于 1 时，漏掉前面的 t 就不再是实际理想线性 score 的精确恒等式。派生 q 舍入后，本包解释的是舍入前精确目标，消费输出误差另外涵盖该舍入；不能把理论恒等式当实际矩阵乘逐位等价。

五个顺序对照分别改变原关联、符号边际、假设质量、Gaussian 关联。任意标量指标的相邻差都能算术地望远镜相加为端点差；这不使 accuracy / NLL 变成 q 的线性函数，也不把沿这条顺序得到的差值变成与路径无关的独立因果贡献。上面的线性关联分解专指 score。哪一步提升只能由全部结果描述，不能按结果删除某一步。

## D. 真正的 joint 聚合与其限制

Gaussian 原状态是 \(q(z,p_i,h_j)\)，共 \(2\times33\times33=2178\) 项。g 把节点对固定映射到最近的旧 binary64 网格中心，定义

\[
q^G_{k,z}=\sum_{(i,j):g(p_i,h_j)=k}q(z,p_i,h_j).
\]

因此符号边际在精确聚合中不变。六个均值/协方差摘要一般不能确定所有这些格内质量，故不能用 summary 重构。source/load_selected_gaussian.py 必须解码完整原 frame 和两份原节点规则；选择器只复制 T64 frame，不执行前向重建。

这个 pushforward 不与旧十二个动力学递推自动交换。格内不同 p/h 在下一步具有不同核；只保存格总量通常不能恢复这些条件结构。固定 law 的一步观察预测例如包含

\[
P(X_{t+1}=+1\mid\mathcal I_t)
=\tfrac12+\tfrac12 E[(2p-1)(1-2h)Z_t\mid\mathcal I_t].
\]

这是对称二态 HMM、先 hazard 后 observation、同一 law 下的表达式，不适用于随意不同 reset 核。它说明未来目标可能使用 joint 里的加权关系，却不说明本次粗分格已充分，也不说明未来停止/价值目标都已实现。

## E. 固定 head 的理想可达区间

令 W 是固定 2×48 字段，行差 \(c=W_1-W_0\)，前 24 维特征 \(\phi\) 固定，\(b=c_{0:24}\cdot\phi\)。在松弛域 \(q_j\ge0,\sum q_j=t\)：

\[
s(q)=b+\sum_jc_{24+j}q_j
\in[b+t\min c_{24:48},\ b+t\max c_{24:48}].
\]

上下端点由对应顶点达到。真实 positive posterior、固定模型和有限历史的可实现集合可能严格更小。因此这个区间只提供外包络；未排除不等于可达。主字段成对 \(\pm a_k\) 时变为 \([b-t\max a,b+t\max a]\)。parent 后 24 列为零，五设计必须给出完全相同的实际 parent score，源码把它当负对照门。

这不是 W 的允许编辑域，不能从固定 W 的排除推断所有预算内 W 都无解。也没有把当前 Z argmax 排除扩大到 Brier/NLL、未来控制或 NDU。

消费端用原 two-row F64 dot。对一次实际输出 \(\hat s\) 与精确目标 s，源码可以精确算出 \(|\hat s-s|\)，其中包含四派生 q 的 F64 舍入和此点的 dot 误差。仅凭这些有限点，不能声称获得所有 q 的统一 readout error bound。理想区间判据必须保持 actual_float_uniform_error_bound_present=false，不能升级实际全域排除。

## F. 值目标与总体量词

本轮仅新增端点实现上的评价：同一 synthetic law、固定 T64、动作不影响后续 law，\(G=1_{\{a=Z_{64}\}}\)，无任何其它成本/收益。故 \(G^2=G\)，总体方差为 \(m-m^2\)。保存样本也满足这个代数恒等式，但样本 m 只是经验比例，不是已知总体期望。

输出符号式 \(F_{\beta,\Delta}=m-\beta\Delta(\sqrt{1+(m-m^2)/\Delta}-1)\)，\(\beta\ge0,\Delta>0\)。本方案不选参数，不运行 NDU 求解器，不从单个经验 accuracy 差推断任意目标下的真实效用改善。完整金融收益若含执行、融资、税费、时变费用或动作干预，需新的完整 law / coupling / reward 合同；当前输入不具备这些条件。

本分析只识别状态到固定 head、动作到这个有限 payoff 的接线。它不证明 current serving binary、Call/Put 融合、First-Passage/Reset、Continuation Q 或生产 owner 已经消费这些新状态。相应实际集成仍由独立的 consumer-route map 与后续源码闭包约束。
