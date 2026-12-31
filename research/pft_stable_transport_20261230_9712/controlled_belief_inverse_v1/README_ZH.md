# 从停止边界和期望时长编译受控 belief 参数

本目录实现一个明确可解的逆问题。已知二元观察律、固定 mu/sigma/c，且 eta/r 是允许编辑的设计成本坐标时，目标停止边界 b 与期望时长 T 决定严格内部参数。

令 k=2mu/sigma、h(p)=(2p-1)log(p/(1-p))，则 kappa_b=k²/(2h'(b))、d=kappa_b-c、E=2(h(b)-h(prior))/k²、u=E/T。声明的正参数内部域内，可实现的必要充分条件是 d>0 且 u_min<u<u_max；唯一实数解 eta=du/2、r=d/u。THEORY_ZH.md 给出全部域条件、证明、局部导数及边界参数族。单次停止时间不是期望时长；只有 b 没有 T 仍是一族参数。

inverse.py 返回原 Parameters 完整字段和预测量。forward_model.py 是 main118762f1ce142d7b20e46d75e4a69f7a3bc25b55 的原文件逐字副本，原阈值、控制投影与 value 门保持。Root 和 peer 已全文静态审阅理论、逆编译及原前向；Root 还全文审阅最终 checker、协议与 freeze，无声明内部域的静态数学或接线阻断。

四个正例覆盖同边界不同 T、正 c、正速率下界、对称先验；四个拒绝例覆盖成本不可达、速率越界、停止边界和零信号。最多八次 compile、四次 Parameters/solve/evaluate，保存每次完整输出、误差和异常。当前新 roundtrip 尚未执行：本地 executor offline，HeptaRuntime tunnel_client_not_seen。准备状态不会因静态审阅而改成通过。

该构造可以把目标编译为两个 Cell 设计参数，但不识别未知网络历史全权重。设计成本可编辑不等于外部实际费用下降。多 Cell 共享参数、一般观察律、真实任务收益和去中心化效率仍需相应的兼容性与执行验证。
