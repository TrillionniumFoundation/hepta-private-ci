# Covariance 准入修复：独立静态审阅

结论：**静态数学审阅通过；本文件不构成 Rust 执行记录。** 已阅读新校验模块、公开入口的前置检查与调用、更新后的测试和 `COVARIANCE_ADMISSION_ZH.md`。未发现能够接受非半正定矩阵的代码路径；说明中的精确性、兼容性和算术范围边界与实现一致。

## 审阅版本

| 文件 | SHA-256 |
|---|---|
| resource_covariance.rs | `d7d1a99a79c48f0a52bb6a367c9acbcf08da3f9c088a38f9649aa4bb3dd28ae6` |
| resource_covariance_tests.rs | `e7400974f43b79d0f1e879bcd717d3da1e7391cbd7ed14eb4d97e55cb740d1b2` |
| resource_portfolio.rs | `79b44e81c6219d868283febe81e1c85895d25167d52f975e5c14cc9eab3d0354` |
| lib.rs | `dc2dab92a5bd535adc716100472408f712805490d03901976cfc74b75c4ca496` |
| COVARIANCE_ADMISSION_ZH.md | `c8dcf80e2a3273407dad08eb8854043208eba61f5d19d55d3a584cc0cda19a10` |

这是加入 4×4 奇异 fixture 和显式 imports 后、后续格式化与 crate gate 前的版本；若格式化改变字节，应由 gate 的源哈希/格式变更记录连接两个版本，不应把本表改说成执行版本。

## 数学与算术复核

公开入口先检查至多 32 个有序唯一 action、非负 variance、规范且唯一的 covariance 端点、非零支持和 profile digest，满足私有函数的输入前提。补全矩阵的所有已声明 pair 后，精确 Cauchy 检查拒绝非法二维边际；它不能代替随后完整矩阵的 PSD 检查。

正 Q32 缩放及除去正公约数均保持 PSD。消元的归纳不变量为 `C = previous * S`，其中 `previous > 0`，S 是已消元正 pivot 坐标对应的 Schur complement。正 pivot 更新后的 C 是新 Schur complement 的正倍数；负 pivot 拒绝。零 pivot 的残余行若非零，则存在负的二阶主子式，故必须拒绝。残余行全零时跳过该坐标，保持 previous 不变，正是正确的缩放规则。

输入 i64 raw 的平方至多 2^126，可精确置于 i128；GCD 的 abs 作用于已提升的 i64 原值，不会碰到 i128::MIN。后续乘减均 checked；previous 仅由正 pivot 更新，不存在零除或 MIN/−1 除法。任何接受结果都经过精确运算；Arithmetic 拒绝不代表矩阵不 PSD。

我提出的额外 fixture 已加入：`[[2,2,0,0],[2,2,0,0],[0,0,3,1],[0,0,1,3]]`。它覆盖 previous=2 后跳过零 pivot，再执行后续非平凡除法；原有 3×3 穷举不能覆盖这个完整序列。21,952 个三维矩阵与全部主子式的对照是独立测试设计，本审阅没有将其计作已运行。

## 必须保留的边界

- 现在 profile 中全部已声明 action 的 pair 都必须存在；原先只在实际 selection 子集中检查完整性。部分矩阵调用方会收到新的拒绝，属于明确的兼容性收紧。
- 新增公开错误变体 `NonPositiveSemidefiniteCovariance`；完整、合法且算术范围内的 profile 序列化和 digest 不变。
- 大整数中间量可能使合法 PSD 矩阵返回 `Arithmetic`。这是有界精确准入，不是对所有 32 阶 i64 输入都完备的 PSD 判定。
- PSD 只核验联合二阶统计量的代数一致性，不能证明估计真实性、迁移校准、后续贪心组合的全局最优性或一般递归 NDU 的时间一致性。

本次未修改源代码、未运行 Rust 编译或测试。实际 `just fmt`、crate tests 和 scoped fix 结果应单独以 `COVARIANCE_GATE_RESULTS.json` 及对应日志为准。未要求为断言呈现引入新的测试依赖。
