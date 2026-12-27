# 条件反链检查器：测试源静审

全文只读审阅 `test_conditional_plan.py`，11,630 B，SHA256 `9c9c76bc8e7ca3aaafb3a99eca5d59d1616afc1d3e4c9ae1becf244bf732c6ce`。对照模块 `872e6b262c287cb97316b669e87e1a5e7e3dae19225b703c9ae22d36fd51f448` 及证明 `dbfd04f7f99d0be9a7803f91e2373364a6e123fd012a1d93b6775d778aa89d10`。本审阅没有 import 测试、构造菜单、调用 checker/oracle 或执行 unittest；没有新 PMF 或模型计算。

未发现测试算术、预声明调用计数或范围上的阻断。

- 按代码路径计数为 10 个方法、71 次 checker 调用，预期 22 次返回、49 次 ContractError。此为静态计数；正式运行必须记录实际前缀，不能在异常终止时沿用完整计划数。
- 三个主要成功/反例的手写差值与证明一致。固定 η 的松弛案例正确保留 19；阈值改变案例的实际 CVaR 改善与单 η 安全门不通过可以同时成立，没有把充分条件当必要条件。
- 独立 oracle 用最坏 loss 的概率质量积分并拆分边界原子，不调用被测 η-min 逻辑。相同 loss、不同 calls 的原子排序不会改变该积分。固定八个分布覆盖边界质量、部分原子、负 CVaR、相同 loss 多原子和极端单原子。
- 四个反链动作计划从独立根部 chance 混合构造 PMF，再对照候选；同时核节点顺序不变性。零占用和空计划都不能获得严格增益。所有返回均核 decision/adoption 为 None，来源、图、参数实现、生产与模型质量标志全部为 false。
- 49 项拒绝覆盖 reach/residual 的必要一致性、PMF 规范及数值类型、action/node/selection 合同、rational/节点/原子总量界。33 节点、513 原子和 aggregate 4097 原子的边界方向正确。输入保存检查不依赖在 checker 内部回写预期值。

reach_sum 过大与负 residual 的拒绝只证明给定记录违反必要条件。测试没有图边输入，也不能认证一般反链、实际 occupancy、后缀 law 或保护区；正式资格应继续使用“条件记录算术”措辞。该来源限制与测试里反复检查的 false/null 标志一致。

尚未审阅正式运行 driver、资源协议、Fraction 序列化及输入前后门；该层仍须单独冻结和审阅。本报告不是测试已执行或通过的回执。
