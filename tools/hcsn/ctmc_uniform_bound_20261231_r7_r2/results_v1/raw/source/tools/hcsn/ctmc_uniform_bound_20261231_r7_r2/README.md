# 固定正锚点全时间误差核：逆根实现修订

旧R7唯一执行在复根三次幂的矩形包围求逆处拒绝；完整失败、静态定位及成本在 ../ctmc_uniform_bound_20261231_r7/RESULTS_ZH.md 与 FAILURE_EXPRESSION_ZH.md。

本新目录仅将模型的根导数改成“先逆后乘”；原算术核与qualifier字节继承。数学对象、q=1/2、Ω=4096、原误差门、48位、180秒和全部请求上限不变。当前源仅AST/身份冻结，科学0，未声称全时间界通过。

- THEORY_ZH.md：原完整推导及版本2的包含性证明。
- PROTOCOL_ZH.md：新请求身份、旧失败归属和不变的唯一面板合同。
- model.py：两种根的同一解析jet，避免高次幂矩形再次求逆。
- arithmetic.py / qualify.py：原字节继承。
- SOURCE_MANIFEST.json / STATIC_CHECK.json：准确身份、纯AST准备与最小diff。

源码审核通过仍不等于执行放行。最终独立包装、payload及实际资源合同需另冻结审核；任何UNKNOWN只恢复原身份。
