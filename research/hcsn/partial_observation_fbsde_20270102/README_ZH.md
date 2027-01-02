# 共享隐藏漂移的 FBSDE 接口与解析重构决定

日期：2027-01-02，America/New_York。范围：公开固定模型的数学推导与独立全文静审。

## 当前已完成

[匹配障碍与反馈修订](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/PARTIAL_OBSERVATION_MATCHING_OBSTRUCTION_ZH.md)的冻结修订稿为 12,406 字节，Git blob `9524c349745f55ff0f00e166080aa1f34892543b`。后继[独立数学审阅](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/PARTIAL_OBSERVATION_MATCHING_STATIC_REVIEW_ZH.md)，blob `4f04c5de35adc9ddd847e51a970ee4d3f0a78633`，已确认两项修订闭合。被审稿开头的“待原审阅者确认”是冻结时点状态；本入口和后继审阅记录最终确认，不改写被审字节。

1. 完整观察的共享静态漂移后验引入物理状态—后验交叉协方差，原物理动作不能直接控制后验方向。一般情形不满足统一 Cole–Hopf 线性化的扩散/控制匹配；可逆坐标变换也不能消去矩阵差。
2. 新声明的终端支付 κp 与非负动作能量给出精确价值 V=κp、零最优动作。删除后验残差的线性期望式具有严格 Jensen 偏差。该反例不承继此前 ε 风险约束，除非另证零动作满足全部约束。
3. 原物理反馈需要同时保留创新鞅系数 Z 和后验方向导数 Vp；有界动作对完整表达投影，使用相应有界问题自身的价值。一般局部支付类不能只凭点态 Z 恢复物理最优动作。
4. 正不应期、首达/reset、共同隐藏环境、真实已执行动作及观察过滤仍属于模型合同。静态证明不提供真实观察来源、设备结果或原 count/pair 费用的普遍改善。

## 架构采用

保留已知参数、满足匹配条件的解析模块；共享后验分支使用正确的分离生成元及额外伴随信息。局部可解析支付作为接口核对，不替代完整 HCSN 的任务资格。后续耦合伴随实现应分别声明必要最优条件、可验证充分条件和边界适用域。

[共享漂移过滤原理论](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/STATIC_DRIFT_OBSERVATION_ZH.md)及其[独立 Colab 数值资格](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/static_drift_colab_v1/RESULT_ZH.md)分别提供模型和有限数值面板；本次数学推导和审阅的科学执行次数均为零。

## 局部耦合伴随与实际执行费用

[完整局部伴随接口](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/LOCAL_COUPLED_ADJOINT_INTERFACE_ZH.md)及其[独立全文静审](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/LOCAL_COUPLED_ADJOINT_STATIC_REVIEW_ZH.md)给出同一共享环境模型的有界 HJB、P/Q/Z 分离、活动/等待模式和原事件价值迹。实际保持或投影动作引入额外 Hessian 项；有界饱和动作的费用差包含非负投影交叉项。全局首达法向条件、解耦场存在和解析可解性继续开放。

## 后验与原风险账本的组合资格

[后验保持 Colab 原结果](../../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/posterior_hold_colab_v1/RESULT_ZH.md)完成唯一科学执行4383/4383，独立保存记录回读5383/5383；九主配置、44完整观察窗口、90成功操作、58拒绝。V1回读遗漏等待索引的原失败保留。实际动作34/36不同于nominal，过滤使用保存的实际动作；零时提前关闭不退款，根风险参数和余额不因观察重设。此有限资格不提供真实设备观察来源或原 count/pair J 改善。
