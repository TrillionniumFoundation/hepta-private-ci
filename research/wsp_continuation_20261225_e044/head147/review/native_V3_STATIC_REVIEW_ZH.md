# 原 E6 147 参数真实写回与 v3 静态审查

本审查没有执行 v3 fit、选择或测试，不构成模型质量改进证据。

## 已核实合同

- `checkpoint_edit.py` 只修改原有 `network.w2[0:3,0:48]` 与 `network.b2[0:3]`，147 个 binary64 坐标。非零请求执行实际 F64 加法，再以保存前后浮点数的精确有理差计算预算。零请求保留原词；无实际数值变化时直接返回原 gzip 字节。
- 4177 个受保护网络词和所有其他语义字段均保留。反向恢复需要匹配候选完整 SHA 与原备份 SHA，返回完整 before gzip；没有使用减 delta 近似逆运算。
- 独立真实参数审查 `REAL_PARAMETER_REVIEW.json` 已通过：147 坐标实际写回、20602 个受保护叶子、零/吸收/半 ULP 边界、预算超限拒绝、错候选/错备份拒绝。真实 E6 坐标 `[0,13]` 加 F64 `0.3` 后再减回得到不同旧词，证明 before bits 必须保存。
- v3 fit/select 仅加载删去 `nominal_raw` 的 learner checkpoint，并拒绝已存在 full base/evaluation-law 文件。独立模型 law 在 seal 之后的 full materialization 阶段才进入工作目录，测试随机种子更晚生成。
- v3 `real_actor` 从候选实际 gzip 读取参数，经原 `NumpyPolicy.predict` 重新计算候选动作；缓存范围仅包含受保护且相同的 `represent` 输出。每个物理状态均执行候选原 Actor，3 个固定状态另做无缓存全输出位比较。原 E6 零编辑在所有状态进行 score 位一致核验。
- `w1[:,3]` 原 fee 输入列为零已加入固定域前置断言，允许相同物理状态上的动作复用到不同费用增广状态。该复用不宣称支持任意网络。
- seal 后从完整原 E6 重放同一 recipe、重新生成完整 checkpoint；147 保存词与 learner 候选逐位一致，去掉 nominal 后所有字段用 canonical JSON 比较，能区分正负零。3 个既有 TRAIN 状态上的完整原 Actor 输出再次逐位相同。
- 测试后失败候选只在独立 research staging 文件中用原完整 gzip 回滚，保留不可变候选证据；没有生产 adoption。

## 审查中修复

初始 `full_model == model` / `reduced == learner` Python 数值相等不能区分 `+0.0` 与 `-0.0`。现改成 canonical JSON 相等；同时已明确 fee 输入列零值固定域。

## 范围与剩余资格

v3 统计优劣必须等待冻结协议下的真实 fit/select/materialize/test 及其完整回执。现有 9 次原 Actor 功能资格仅用于确认写回/恢复和固定 TRAIN 状态接口，不用于调参或提升声明。当前 gzip 物化和原 Actor 质量计算仍为 Python；P641 F64 原生参数内核另行资格，不能把已发布 F32/P321 事务称作原 E6 147 参数的原生资格。研究 staging 的恢复并非生产发布事务或通用崩溃恢复承诺。

审查快照：`checkpoint_edit.py` SHA c619d468b039f6e2717a570d661828729a8a18e0c2f2a9b4464693c9ef699a66；`run.py` SHA 74b9ea27b325df7c009ebd49df2dea686b46a6ef4c815f127fc2284d6c2f8c42；`real_actor.py` SHA e58e97d8e78c93454ce8786f0b9b7bbb1cd6e83280cc489abc96be11b3be7ab8。
