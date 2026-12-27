# 控制稳定性独立片段

本包已完成源码/数学推导并冻结，只有2份Python的AST/compile和213项身份/静态检查；0候选导入、0代数案例执行、0新模型/native/H/Git调用。旧源码、旧真实结果和现有阈值均未改。

核心结论：

1. 固定策略负CE对真实Q全局单调、1-Lipschitz。策略随Q改变时必须保留logits链。
2. 同一个真实Q且logits=b+aQ时，完整bar为 `(a/eta)*prior+(1-a/eta)*tilted`。`0<=a<=eta`给全域单调；a>eta只能另证共同有限盒或接受更大的Lipschitz常数。
3. a=eta且均匀bias时，复合值恰为 `LSE(eta Q)/eta-log(n)/eta`，是特定smoothmax。真实critic预测Qhat不等于真实Q时不可套用。
4. 真正 `sup_pi CE_eta(pi,Q)-tau*KL(pi||pi0)` 的驻点满足自洽指数条件，通常不等于softmax(eta Q)。给出了精确切空间曲率阈值和全域严格凹充分门；数学最优值的稳定性与任意插入策略的稳定性分开。
5. 共同域C0门成立时，固定策略或已证单调控制可按lambda=20/21的macrostep组合；没有该条件时给显式L或保持未证。有限时域误差公式只接有来源的统一局部误差。
6. 自由学习rho/kappa/A可在输出不变时提高自评分；建议冻结utility映射训练控制，或把偏好校准作为独立外层新版本。冻结映射不等于删去其原状态链。

文件入口：`THEORY_ZH.md` 为完整推导；`TRAINING_INTERFACE_ZH.md` 为当前源码映射与费用位置；`source/control_certificates.py` 是可调用的有界Fraction代数实现；`source/proposed_cases.py` 给未来固定8语义组、12正返回请求和4拒绝请求。完整once runner尚未实现，未来执行须由root另行冻结和授权，不能把这里的AST当作资格通过。

前一纯pullback唯一实际的独立回读在相邻目录 `runtime_hia_full_ndu_pullback_actual_peer_v1`：2,619全档成员、2,592 typed records、89/80/9与22保存FD端点关系无确定不符。P06/P07结果只是本片说明的有限实例，没有升级为向量/native/encoder或完整IEEE证明。
