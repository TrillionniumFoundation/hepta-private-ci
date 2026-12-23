# 原有限历史图独立静态复核

范围：全文只读 joint_history_graph.py，228行/10020B，SHA256 97c4af77b758410493eedfd316062e630941750a25523515a6632757eec22214。实际读取5c8f6d/0；没有import、图构造、区间求值、策略求解或数值检查。
参照是原 finite_ndu.py ffd10b2e3201f4377cf5b5244a902cb4cb77da24c7d18b5cb4bdc8c7f1951709，以及已静审的 b8db19f9 区间原语、8aeabba2 全图界原语。

结论：未见确定的公式、历史映射、预算或梯度/最优值混用错误。

- 全历史保留公开 action/sign；每次按原资源费用减少预算。25节点/12动作核与预算3的结构递推一致；没有以概率零删分支。
- physical_best按最早positive text，否则seed；at most one image。其适用依据是独立整域margin，而非当前点数值相等。match_original_physics另对原程序全部历史核实际分支、预算与候选顺序。
- seed、候选质量、组合STOP、spent资源项、encoder及feedback项都逐项保留；概率伸缩使用1−2·C(.15)，未将中间运算预折叠为C(.7)。
- original_policy/validate_policy要求完整历史键、合法action及实际available delivery；fixed_value按同一映射传播Jet或Bound，不替换成新点最优动作。
- PointAlgebra包含七坐标共享链；DomainAlgebra用同一盒的原坐标导数范数，不假定重复child独立。
- optimal_value只读取各Jet的value并使用独立value-only event fold，STOP/动作采用max lower/max upper，未返回argmax梯度；monotone continuation保证此包围有效。
- 对区间依赖产生的保守过宽没有裁剪：child域、固定根宽度、停滞等仍可失败。没有因全图真实值域正确而放宽实际计算域门。

caller仍须验证共同域/原三个case、固定driver mask、实际新旧策略映射、λ与物理P的报告、提案舍入及所有开销。此报告不审尚未收到的step driver、外层/运行时，不是数值资格通过。原源未改。
