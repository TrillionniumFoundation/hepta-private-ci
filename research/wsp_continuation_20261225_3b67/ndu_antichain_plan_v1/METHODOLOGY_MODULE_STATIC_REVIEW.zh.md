# Conditional antichain checker：独立源码静审

已全文只读审阅 `conditional_plan.py`，10,014 B，SHA256 `872e6b262c287cb97316b669e87e1a5e7e3dae19225b703c9ae22d36fd51f448`，并与已审证明 `dbfd04f7f99d0be9a7803f91e2373364a6e123fd012a1d93b6775d778aa89d10` 对照。没有 import 此模块、调用函数、构造 fixture 或执行任何 PMF、图、Actor、训练及优化器。

## 结论

未发现当前条件算术接口的阻断。

- 原子解码要求 exact int/Fraction、严格正质量、总质量为 1、唯一规范顺序及固定 reward/calls 范围。bool 不能冒充数值或 action。节点字段、菜单动作、所选节点集合和总原子界均明确。
- 基线减去 μ 加权 parent suffix 后逐原子检查非负剩余质量及总量，再加入所选 suffix。零占用不会产生虚假根部影响。候选再通过规范 PMF 门；超过此实现的 512 候选原子界时拒绝属于接口范围，不是数学不可行证明。
- metrics 按完整 joint PMF 的 loss 支持点最小化 η+20 hinge，保留原子质量，未改成局部 CVaR 平均或简单条件尾均值。
- branch 同时核 hinge 替换恒等式、基线 s0 非负、风险差上界和 J 差下界。anchor 不假定为基线最优；其充分门实际包含 s0。所有原菜单支持点的 envelope 取 min risk / max J，与完整候选指标精确相等。
- record_gates 只表示给定记录的 mean/risk/calls/J 条件算术。所有 graph/antichain、参数实施、外部来源及模型质量标志为 false，decision/adoption 为 None；没有从 caller 提供的记录获得发布或回滚权限。

## 保留的外部义务

reach_sum≤1 与非负 residual 只能排除一部分不一致记录，不证明反链。给定 PMF 必须确实等于同一冻结图/law、原策略及所声明动作诱导的条件分布；K 包含共同前缀费用与调用。完整支持的反链外动作保持和真实保存权重实现关系仍需独立建立。原证明及模块 docstring 已明确来源不获认证，本静审也不替代它们。

本结论仅为当前源码及证明静审。尚未审阅正在准备的测试/运行协议，不能记为人工资格已经通过；也不从源码输入的有限 rational 位界推出任意输入的 wall/内存完成保证，实际资格仍应使用预冻结资源门并保留失败。
