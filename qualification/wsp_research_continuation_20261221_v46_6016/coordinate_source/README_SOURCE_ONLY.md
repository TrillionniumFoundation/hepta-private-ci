# 坐标56策略族与固定law价值：源码准备

此目录包含完整数学方法、两个新数学后端、两份逐字复用的已资格F32辅助源码及四份原Actor/value来源。

新函数尚未执行或import；没有读取实际H/V、计算阈值、生成新权重、调用Actor、DP、reference或native。没有可执行科学protocol、完整数据manifest、场地预算或唯一argv。

- exact_affine_policy_cells.py只证明显式的精确有理仿射抽象，不接受未证明单调的BLAS黑盒。
- exact_incremental_fixed_law.py给出固定有限DAG上的完整与增量精确DP；调用它们将产生新的DP工作，当前为0。
- actual NumPy全族最优仍需运算图单调性或全域动作包围，不能从理想公式、一次profile、保存H或最终单点匹配自动取得。
- 完整策略段、同分单点、原46686/R4/box、固定common law、所有保护条件和失败前缀均不得省略。

目录仅供根任务独立静审与后续有限合同准备。旧support≤1真实通过、旧线段和八轮拒绝、三臂质量结果均保持原身份。
