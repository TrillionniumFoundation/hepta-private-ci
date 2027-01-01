# 完整收益 NDU：L²/W₂ 界与条件验收接口

本包严格整理已存在的完整收益 L² 引理，证明非退化概率空间上的最优全域常数 κ=√(1+β²Δ) 与有限方差域常数 κ_V=√(1+β²V/(1+V/Δ))，保留退化例外，并给出 W₂、完整父子误差扣减、费用/Reset/信息结构和自适应选择的条件。

## 内容

- THEOREM_AND_ACCEPTANCE_ZH.md：主证明、尖锐性与两动作反例。
- HIA_RATIONAL_INTERFACE_ZH.md：有理 κ̄ 比较、整数容量、原生接入边界。
- source/rational_acceptance.py：无 I/O、无 SDK 的纯整数参考定义，尚未导入或执行。
- PROPOSED_FINITE_CASES.json：16 个固定、未执行的测试输入及人工代数预期。
- TEST_PROTOCOL.proposed.json：未来有限标准库对照的预算与前置要求。
- SOURCE_BINDINGS.json、STATUS.json、SOURCE_FREEZE.json：来源、执行零计数和原字身份。

κ̄ 的全域比较为 k²c²e≥ℓ²(c²e+b²d)，局部模式另核有限方差域公式。输入分量限定 u64 magnitude，所有设计表达式在 512 位 magnitude 内。这个容量证明与 Python 定义不是实际 HIA 实现资格。

所有实际 payoff ε、数值/统计 η 和方差域依据仍未建立；actual_task_covered=false，scientific_execution_admitted=false。当前负 Brier、digest、小 logit 或权重编辑没有因此获得完整收益提升结论。AlwaysRestore 原权限不变。

预期测试结果不等于实际结果。未来执行须另冻 runner/环境、独立审阅、Root 单次准入；本包没有进程请求或可执行 admission。Git 只创建不可变对象，不改 refs。
