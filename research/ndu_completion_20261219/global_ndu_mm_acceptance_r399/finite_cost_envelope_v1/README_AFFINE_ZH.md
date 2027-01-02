# 连续输出组合的精确候选核

此模块接收固定联合情景中的真实仿射终值模型 Y = offset + weights · returns，为给定的 simplex 权重返回 NDU 区间和相对于整个连续 simplex 最优值的差上界。它用于独立检查求解器候选；候选搜索由调用者承担。

## 使用

与既有 finite_cost_envelope.py 放在同一目录，使用 Python 3。精确输入均为 fractions.Fraction，情景与权重使用 tuple：

~~~python
from fractions import Fraction as F
from affine_simplex import AffineSimplexRequest, Scenario, bound_affine_simplex

scenarios = tuple(
    Scenario(str(z), F(1, 2), F(0),
             (F(19, 40) + F(z, 4), F(2, 5) - F(z, 4)))
    for z in (-1, 1)
)
request = AffineSimplexRequest(
    "paired-two-scenario-v1", F(1), F(1, 16),
    (F(7, 8), F(1, 8)), scenarios, exact_risk_root=F(5, 4)
)
result = bound_affine_simplex(request, journal={})
assert result["ndu_interval"] == (F(9, 20), F(9, 20))
assert result["regret_upper"] == 0
~~~

省略 exact_risk_root 时，使用整数平方根产生向外的二进制有理区间。精确根见证必须通过平方等式；错误见证会拒绝。beta 为零时使用精确线性均值分支。

## 保留的含义

情景中的 offset 可以包含共同随机费用，归约保留 Cov(returns_i, Y)。两个输出的独立边际不能替代同情景配对数据；随机挑选一个输出也不是同一仿射 law。

输入上限为 16 维、256 个正概率情景；概率和权重均须精确归一。每个准入及运算结果 Fraction 的约分分子/分母至多 256 bits。结果位宽拒绝前的临时加减分子可达 513 bits，乘除可达 512 bits。根缩放整数至多 384 bits。

成功路径的 checked arithmetic 次数为：beta=0 时 n(6d+5)+5d+4；beta>0 时 n(6d+5)+10d+14。因此最大 26,030 次，小于共享 50,000 门。isqrt 至多一次；这些计数不代表全部机器操作或实际费用。保留 journal 的全部计算前缀，外层调用者负责其序列化与持久保存。

physical_law_admitted、paid_cost_admitted、physical_affine_execution_admitted 保持 false。exact_optimality 只表示输入声明的有限 law 上的连续类结论。真实评价还需独立费用资料、合法信息和统计误差控制。

## 已运行的功能测试

test_affine_simplex.py 的 11 项测试已实际全部通过；原始意图、结果和完整双流随源码提交。包括有理数全局最优例、共同随机费用、负协方差的根区间方向、连续类差、非二进制精确根、随机选择差异、非法输入及算术溢出前缀。65 点 Decimal 网格是有限诊断，连续最优差由证明支持。

正常本地功能命令：在本目录执行 python -B -m unittest -v test_affine_simplex。此次记录使用固定隔离解释器、1 CPU、256 MiB 地址空间和 10/15 秒 CPU 限额，模型与 provider 调用均为零。

证明与独立审阅见 ../affine_output_portfolio_v1/。共享算术源保持原 c9f3edb940b6136a35278e0c152815491f4a7a1d55bc24b41f85b7517f9db415，不复制另一个算术实现。
