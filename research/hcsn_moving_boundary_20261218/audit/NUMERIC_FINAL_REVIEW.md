# numeric_v2 只读终审

## 结论与审查范围

当前已保存的结果与冻结协议、源文件及内部原始数值一致。69 条案例完整保留，69/69 的最终资格检查通过。四个分辨率共 276 次尝试中，271 次接受，5 次 64 节点尝试被概率质量检查拒绝，记录没有被删除或改写成成功。

这是对结果文件的独立只读审阅：重新计算了已保存数组的差值、误差汇总、资格条件与概率区间，核对源身份和历史输入。没有重新运行求积、Torch、梯度实验或 Monte Carlo。不能把这次审阅称为一次新的独立随机实验。

结果文件 SHA-256：`694005d09b6b8ebd492e51813a981c2c2e4aef1269e0669d9e0bc9e035e36fde`。执行记录完成于 `2026-12-18T06:46:34.460318+00:00`，记录耗时 27.144570884 秒。

## 冻结协议与覆盖

- 当前 `protocol.json` 的 SHA-256 为 `05abb4db36444fd4fd5f7f27c8af17b79fd8e5cfba1733e870d6e96b08e0a9a1`，与第一阶段已发布提交 `29f9d0e1c874292be625e4f4ef93beccbbc1ca04` 中的文件完全一致。
- 结果中 5 个源 SHA-256 与当前 `moving_boundary.py`、`torch_boundary.py`、`qualify.py`、`protocol.json`、`historical_cases.json` 全部一致。运行器在开始和结束都核对源身份。
- 案例名称和顺序恰好为 `flat/rise/fall/cell0/cell1` 与 `fresh_00` 至 `fresh_63`，无缺失、重复或额外案例。
- 五个历史案例的全部模型输入、旧求积区间和旧 Monte Carlo 参照与固定 `historical_cases.json` 一致。
- 使用冻结 seed `181218` 单独重新生成了 64 条新案例的输入，逐字段与保存结果完全相等；2/4/8/16 个区间的案例数分别为 25/12/14/13。只生成输入，没有重新运行风险求解。
- 每条记录完整包含 64、128、256、384 节点尝试，cutoff=4、discount=.7；最终资格由 256 和 384 节点决定。
- 数值梯度的目标是 **F+0.37G**，梯度向量按全部边界节点、初始状态、漂移、扩散排列。不能把这组 69 案例梯度结果表述为分别对 F 和 G 的独立逐通道检验。

## 重新核对的最大值

| 指标 | 已保存数组重新计算的最大值 | 解释 |
|---|---:|---|
| 256→384 的 F/S/G 值变化 | `3.5704772471945034e-13` | 固定 U 下的求积细化诊断 |
| 256→384 的梯度变化 | `1.0134115768778429e-12` | F+.37G 梯度的细化诊断 |
| 最终 NumPy/Torch 值差 | `2.220446049250313e-16` | 两份实现相容，仍共享解析公式及求积网格 |
| 最终未分配质量绝对值 | `3.998244513248039e-8` | 最大案例 fresh_31；包含截断遗漏 |
| 最终 Gaussian endpoint tail bound | `5.406128302616081e-8` | 尾部预算；不是浮点求积误差上界 |
| 中心差分与反向梯度差 | `1.531077487015864e-10` | 8 条路径，共 68 坐标，步长 1e-6 |
| 新 bridge 采样与最终求积差 | `0.001815933070116127` | 均在同时 Hoeffding 半宽内 |
| 平移方向梯度残差 | `5.551115123125783e-17` | 保存梯度的独立代数一致性核对 |

69 个案例最终两网格均接受，数值差、梯度差、跨实现值差和质量预算条件均由原始数组重新计算通过。五条历史求积区间与五条历史 Monte Carlo 比较也通过。

这里 **不能把 3.57e-13 的网格变化解释为风险概率总误差**：U=4 下的截断遗漏质量可达约 4.00e-8；浮点求积还没有严格误差上界。原 README 已正确区分精确截断积分和数值求积，但汇总时也应保留这一区分。

## 新采样和失败记录

新 bridge 实验是 8 次新采样，路径为五条历史路径加 `fresh_00/fresh_01/fresh_02`，不是八条新生成的路径。每组 131072 条，合计 1048576 条；seed 顺序为 182218 至 182225。同时 Hoeffding 半宽 `0.0060768068746481175` 对应 family alpha=.001。旧历史 bridge 结果仅作历史对照。

被拒绝的 64 节点案例为 `fresh_12/fresh_15/fresh_26/fresh_32/fresh_53`。报错均为 NumPy 概率质量不一致；这些尝试在进入 Torch 阶段之前已退出，不能称为这五次粗网格的 NumPy/Torch 双实现检验。

`numeric_v1_failure.json` 保留了前次最终 JSON 序列化失败、源提交、exit=1、未保存完整原始数值以及耗时未知（null）。没有把未知耗时记为零，也没有把重复运行当作独立统计样本。该失败收据 SHA-256 为 `e3e249cbcf8f6da69fc87ff2f077a41728090eb064892ec701dccbc368b3c290`。

## README 必要措辞修改建议

当前句子 “the finite-grid map is smooth” 对理想精确核有限求积公式成立，但实际代码包含 `erfcx` 渐近式切换、初始停止分支、算术域和质量拒绝。建议替换相关段落为：

> For positive initial distance, positive segment lengths and nonzero diffusion, the finite quadrature formula built from exact kernels is smooth in its knots, A0, mu and sigma. The implementation uses guarded FP64 evaluation and piecewise analytic approximations; autograd applies the tensor chain rule on the evaluated branch. No global smoothness guarantee is made across approximation switches, initial contact or rejection boundaries. Spatial refinement must qualify the continuous-integral approximation, and changing the time-knot count is outside this derivative contract.

另建议将 “This prevents an optimizer from exploiting an unresolved narrow Gaussian” 改为：

> These guards reject the observed unresolved narrow-Gaussian failures. They do not certify every accepted quadrature result or rule out all other numerical errors.

这样保留理论光滑性结论与本轮验证结果，同时不把实现条件隐去。
