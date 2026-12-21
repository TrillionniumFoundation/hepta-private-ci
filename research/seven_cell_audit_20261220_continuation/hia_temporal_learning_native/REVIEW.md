# Native temporal VJP：独立审阅

日期：2026-12-20。对象：首轮 `evidence_v1` 与执行目录 `native-vjp-run-v1` 的源码、构建回执和完整 traces。
本审阅没有修改作者实现或重新执行 native 测试；以保存的原始 buffers 作离线重算。

## 结论与唯一需修正项

V1 的已保存数值结果通过独立离线复核；存在一项应修正的返回类型口径：
`CONTRACT.md`、生成器及构建器声明 `f0 -> u32`，而 `native_runtime.py` 的 ctypes `restype` 是 `c_uint64`。
当前固定 B3 的零扩展使本次记录一致，但调用方应按契约使用 `c_uint32`，避免依赖未声明的返回高位。
作者已将 wrapper 收紧为 `c_uint32`，重新构建并执行同一验收集；独立读回核对见末节。V1 原始结果保留。

## 数学、ABI 和独立性

- 由 `A^T beta=alpha` 独立消元得到 beta；lambda、omega 和外生 drive 的局部链式贡献与实现符号一致。
- 离线重算使用另一段 Fraction 高斯消元程序读取 trace bytes，没有导入作者的 `fraction_reference.py`、生成器或 native library。
- 全部 1,431 行的 staged Q16 六输出与重算整数完全一致；各局部误差界用有理数比较均成立，最大误差与 RESULT 逐项相同。
- `D` 的范围、pullback 分子、参数乘积、验证平方和及舍入偏移的保守上界成立；输出 i32 范围有充分余量。负余数修正实现向下取整，符合 ties-to-positive-infinity。
- 先检查完整 batch 后写输出的控制流明确；已保存的 39 个拒绝均保留全部输入、输出、workspace 与 guards，包括非法末行。
- 缓冲区非别名是调用契约；本 wrapper 实际分配独立 buffers。该结论不扩展为任意别名调用的行为保证。
- 48 组中心差分使用独立 dense solve 和 6 个方向，检查的确是连续模型局部导数；没有对量化映射求精确导数。
- 正时间步最小阻尼产生的收缩余量大于 Q16 向量舍入误差；零时间步精确保留 adjoint，radius-8 的局部闭包论证成立。

## 调用与行数独立汇总

| 部分 | 成功调用 | 数值行 |
|---|---:|---:|
| T/L/O 边界网格 | 245 | 245 |
| state/adjoint 球面轴端点 | 1 | 16 |
| 正负半整数舍入 | 2 | 2 |
| N=512 与反向排列 | 2 | 1,024 |
| 零时间步批次 | 1 | 32 |
| dense-solve 差分 | 48 | 48 |
| 两条轨迹的 reverse | 64 | 64 |
| 合计 | **363** | **1,431** |

拒绝调用为短 header 16、精确长度 6、header 范围 5、非法末行 12，共 **39**；backward 总调用 **402**。
另外 **64** 次 forward 对应两条各 32 步轨迹。所有 before/after 成对、case log 对应、证据摘要和 guards 均核对一致。
差分标量方向为 **288**；shared contribution 的求和发生于 Python host，不是已实现的 HIA 有界累加器。

## 对完成范围的解释

局部界覆盖同一量化 z/alpha/参数输入处的平滑模型 VJP及 staged beta 舍入。
它没有覆盖参数网格转换、外部 adjoint 量化、额外中间 loss 或依赖状态/参数的 drive 的链式项。
轨迹使用实际 forward 保存的 Q24 状态，shadow 在这些状态处计算局部导数并传播 terminal-only adjoint；它不是离散整数轨迹的精确导数。
代码和文档已准确保留这些限定，没有把数值通过写成参数优化、online eligibility、任务净收益或 RSI 成立。
ABI 纳秒计时只包括调用；编译/链接、数据打包、状态管理及训练成本均不能从中推导。

## 后续证据要求

修正 `c_uint32` 后核验新的 source/build/result 身份和同一验收集即可；不要用新版源覆盖 V1 的历史快照。
可选的定向覆盖是 `T=1,L=64,O=0` 且 adjoint 位于半径 8 的轴端点；它强化最小收缩余量的实测覆盖，不是当前闭包证明的缺失假设。
接入 learner 前仍须为共享参数累加器、更新器、每步 loss 与额外链式项另设范围及任务验收。

## V2 修正后的独立读回

- runtime SHA：`c254bfca8022d14d8b8f4808e403ea4780d22f1515d579e0a520ad0fc295112f`。
- SOURCE_MANIFEST SHA：`b02e21160d104a8f329309720ceab96a57f023f1ef2288565009b9e32023c31b`。
- RESULT SHA：`8548f43e45c4f09340474aff7b1ff6b3fc3ae797432a86944eb57591edee31a5`，status=PASS。
- V2 全部 evidence 摘要匹配；剔除调用计时后，V1/V2 所有 trace buffers、status、guards 相同，VALID_CASES 和 TRAJECTORIES 字节相同，backward library 身份相同。
- 唯一 ABI 问题已经关闭。上述离线数值复核因此同样覆盖修正后保存的数值输出；独立审阅者未额外执行 native 调用。
