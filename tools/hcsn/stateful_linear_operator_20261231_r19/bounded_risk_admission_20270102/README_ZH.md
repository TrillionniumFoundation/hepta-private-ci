# 有界多 Cell 风险准入与动作投影

本模块保留 HCSN 的首达、固定 reset、不应期和绝对截止，补充动作幅度约束下的风险可行性判定。候选使用 Python 标准库，独立数值参考使用 mpmath 1.3.0。

## 功能

`bounded_risk_floor.py` 对 1–128 个 Cell、每 Cell 至多 8 个未来命中计算完整 renewal 计数律与共享非负整数资源的越界概率。固定 reset/等待规则、独立活动 Brownian 噪声以及矩形动作约束下，所有适应控制（包括跨 Cell 耦合控制）的最小越界风险由每个活动 Cell 恒取其允许上限 +U 达到。这个结论判定风险可行性；+U 不保证原费用最优。

`outward_decimal.py` 使用显式向下/向上 Decimal 运算、Machin π、erf 的带符号 Taylor 积分余项和 erfcx 的带符号分部积分余项。高精度参考点值只用于独立复核，不替代向外区间。`classify_budget` 返回 feasible、infeasible 或 numerically_unresolved，不把无法分清的边界强行通过。

`risk_projection.py` 精确求解盒与一条半空间的加权最小平方偏离动作，并验证有理 KKT 条件。用于固定原风险场时，还须证明全可达域的单侧生成元条件及 hit/release/末端迹；一点投影不自动获得连续策略资格。

## 冻结与运行身份

`SOURCE_FREEZE.json` 绑定 6 份科学输入。`PROTOCOL.json` 在首次完整面板前冻结 22 风险案例、40 投影案例、15 拒绝条件和 11 erfc 边界案例。参考对小图完整联合枚举，对大图使用未饱和完整资源多项式；QP 参考枚举所有 active sets。

首次本地运行实际输出 1,514 项通过、0 失败，wall 2.2387707469897578 秒、CPU 2.225613511 秒，Python 3.12.16 / mpmath 1.3.0。随后执行器重置清空了该次未外存的原结果目录。这些数值仅保留为已观察摘要；原 RESULT/CHECKS 没有恢复，也不根据摘要回造。6 份科学源从保存云包装内的原 ZIP 逐字恢复，全部 SHA256 匹配，恢复本身没有重跑科学。独立后继运行必须使用自己的原件与终态。

原输入 ZIP SHA256 为 `0050e6b044ebb135177f79ba581fae5c535fc6cf104a24c0c658e69e421c1dc6`。`colab_entry.py` 保留同一输入，并在子 Python 设置、读回 CPU 120 秒和地址空间 512 MiB 限额；子过程 wall 100 秒。运行包装的发布不代表 Colab 已执行。

```bash
python tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/qualify.py --output /absolute/new/results
```

输出目录必须不存在。运行器不会生成或改变 freeze。

## 决策示例与剩余范围

固定双 Cell：β=.2、D=.5、x=.6、T=.75、r=1、U=1、权重 [1,1]、预算 1，最小风险约为 .07528151614605874224；.07 在该幅度族不可达，.08 可达。浮点输入按原二进制值解释，β−U 在有理域先精确计算。

此处的风险是连续数学模型中的风险。实际动作/观察回执、持久 owner、HIA 原生消费、未知环境的部分观察、外部费用与新任务收益仍须各自验收。本模块不宣布 B7 或全部 HCSN blocker 已闭合。
