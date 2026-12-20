# 联合经验世界模型接口独立静态审阅

审阅者：generation_design。只读源审阅，没有修改 Rust 实现，没有编译或执行测试。
本地 checkout 尚无 `hepta-types` 源目录；构建与完整类型依赖资格须由后续工程验证确认。

## 本次审阅身份

| 文件（均位于 `codex-rs/hepta-bellman-operator/src/`） | SHA256 |
| --- | --- |
| `joint_world_model.rs` | `03ddaf26d873f6a3e25e49e69e00427d2a7263ac70bc068475d69a256df6441a` |
| `joint_world_model_tests.rs` | `221a27adcf5a73f5370e3c7b29ddd26b6a9d95eb4baf1f50cbac5a31832e7e20` |
| `dataset_bound.rs` | `53fc0416b683ae8051a8155ed4b99011d13d5eb9c93cd9bac966e70514be1cc8` |
| `dataset_bound_tests.rs` | `389fd34550b9bb3e8cab78191b7dbb670a36add3a3cfd7690ca6dfb0692b2e07` |
| `lib.rs` | `8c24178dd166c6e5717d73c38430521f57b453632f07890c0f418c79b78621e8` |
| `world_model.rs` | `187d835b25e81fe9b14137d3320f624e2627074aa18a90606aa36d261976bcac` |
| `work_control.rs` | `d938c2796e21ec0e08718fdac97189cd2b97db255ab345b0689bf5748317288d` |

## 结论

没有发现必须修改的静态阻断项。模型私有字段拥有完整样本向量和非空连续 cell；
按 state/action/sample ID 排序后，二分查询取得的切片恰保留原 outcome/next-state 配对。
返回借用的生命周期只绑定模型，没有可变模型出口。每个 cell 的分母在 1 到 16,384 之间，
每行质量为精确的 `1/n`；不需要 Q32 概率舍入，也不会重配两个边际。

原有 row validation 经过现有 controlled fitter 完整复用，包括空数据、数量界、
重复 sample/evidence、outcome 范围和分支界。旧模型 digest 已经绑定原始配对，
新增接口提供保留联合数值 law 的访问能力，不是对旧 digest 的修复。
公开 fit 入口只接收 `VerifiedWorldModelDatasetV2` 与 `WorkControlV1`；
内部未核 wrapper 的 fit 只为 `pub(crate)`。

最终工作计量为原 marginal fit 的 `n+g` 加保留联合行的 `n`，即 `2n+g`。
初始化、旧 fit 后、排序前后、每 256 行及完成点执行协作式 checkpoint，
沿用同一 deadline 和取消标记；这不是 CPU 指令数或可在每条指令中断的硬实时保证。
未完成的局部模型不会返回为成功。

wrapper 文档正确限定为 frozen evidence set membership、唯一性与 receipt 验证，
没有声称重新从 owner 记录推导 state/action/outcome 的语义真实性。
预测保持 synthetic 与 deny-all；新接口没有新增在线选择或事实证据权限。

测试源码覆盖同边际但不同非线性联合值、单后继的 reward 方差、置换不变与精确三分之一、
action cell 分组与不支持输入、`2n+g` 预算及取消、原重复 evidence 验证，
并包含 receipt-bound 公开入口的组合测试。测试能否编译通过尚待真实工程执行。
上述结论仅绑定本表源字节；后续格式化或逻辑修改需要记录新身份和修改范围。
