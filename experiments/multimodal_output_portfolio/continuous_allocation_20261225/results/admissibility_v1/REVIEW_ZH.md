# 连续份额可行性与投影改进：独立只读复核

审阅对象为已冻结 `ADMISSIBILITY_ZH.md`、`verify_admissibility.py` 与其调用的 `allocation.py`，对应源码提交 `bf90514c6b4c5ba890dafd69ae81b6a866b52744`。本次仅阅读源码和核对数学，不重跑 Fraction 或 synthetic 资格，不读取 benchmark、validation 或 confirmation。

## 结论

未发现影响该附录结论的阻断性公式错误。边界目标权重 3/160 构成凸更新，速度界 3/5 给出相对漂移绝对值 11/10；邻率下界 3/2、内部保留率 11/16、端点保留率 63/160 均正确。reset 坐标 [9/2,25/2] 的支持落在 active 格3至14。Bernstein 系数非负且逐列和1，跨格检验正确地把左侧的支持移位一格，再比较0/1/2阶导数，足以证明该 deposit 的实数 C2 接缝。

active 的两端损失分别进入 age 与 escape，age[0] 的移出完整 deposit 回 active，因此实数离散总质量守恒。phase 中 reset−boundary 为正、kappa为正、delta在(0,1)，分母严格正；有限时域复合映射和连续图像/精确十token经验目标因此保持 C2。该论证使用明确的十进制实数常数，不是 IEEE 浮点误差传播证明。检查器比较 float 常量只是实现身份绑定，文档已正确分开。

固定有限数据、normalizer、32ticks和work37，在闭参数盒内，实际 token 奖励位于[-37/2000,1−37/2000]，指数矩统一为正。连续目标在紧盒上达到最大值的论证成立。它不给出找出全局最大值的算法，也不扩大受限可见 actor 类。PNG 量化评价不在这段 C2 证明中。

## 投影算法必须保留的范围

对凸可行域 F，d=proj_F(theta+a*g)−theta 满足 g·d≥||d||²/a。L-Lipschitz 梯度给出的改进下界为(1/a−L/2)||d||²；当0<a≤1/L时得到文档所列下界。连续 Hessian 与紧域保证存在有限L，但没有提供可直接采用的数值L。

实际优化器若冻结 base初态8项，或在固定路线冻结 allocator，则 F 是盒与这些固定坐标的交集。驻点结论应针对 F，不能写成全部853坐标自由变化的盒的一阶条件。固定坐标的位移为0，所以完整梯度与位移的内积和相应证明不变。

回溯的渐近驻点结论要求精确目标/梯度及持续接受、适当步长界等条件。24次proposal耗尽是有限搜索失败或预算停止；它不证明投影梯度为零。浮点的 zero_representable_projected_step 也不等于实数梯度为零或全局最优。新 projected-search 文档和结果需要逐项保留这些限定。

本复核没有给出总体效用、泛化、真实计费收益或自然四模态能力的保证。完整 source SHA 见同目录 JSON。
