# Native parameter owner 独立只读复核器

本目录在正式科学源胶囊之外。五个 Python 模块不 import `hepta_cells`、`hepta_pred1` 或 `loop_*`，不加载 native 库、不生成训练或评价目标；SQLite 用 `mode=ro&immutable=1` 打开，并要求没有遗留 WAL。复核输出必须是新的独立目录；失败结果保留，不覆盖旧记录。

## 两项复核

`owner_readonly_check.py` 对 V2 做完整 owner 一致性检查：外部 source/INDEX/EVALUATION/ADMISSION/COLD 和四份 PROCESS pin；四个内核生命周期与启动前/结束记录一致；三案实际 SQLite 中的 64 条原始观察、session 时钟、payload/receipt 字节及 native LS 输入；仅 ADOPT 消费 exact 64；HOLD/NoUpdate 不增管理 generation/epoch；旧/新请求身份、真实冷状态、12 份完整 retry 和零重复 native 调用。它依据原始 native 输出字节核参数身份，不把构造成功当质量证据。独立数值 oracle 由另一份复核承担。

运行时提供 `--root`、`--source-root`、`--source-manifest`、`--source-pin`、`--index-pin`、`--evaluation-pin`、`--admission-pin`、`--cold-pin`、新的 `--output`，以及四项 `--process-pin prepare=SHA`、`evaluate=SHA`、`admit=SHA`、`cold=SHA`。这些 SHA 由 root 在执行后独立封存，不以复核器现读文件自授信任。成功后输出不可变 `RESULT.json`，记录源码 SHA、所有科学文件读前/读后 SHA、完整成本及实际 kernel identity。

`owner_replay_comparison.py` 在 V2 owner 复核通过后，接收 `--v1-root`、`--v2-root`、`--v1-ready`、`--v1-ready-pin`、`--v2-review`、`--v2-review-pin`、新的 `--output`。V1-ready 是 `native_parameter_owner/stage-c-process-v2/SOURCE_READY.json`，SHA `dd2e11e65acdd1cd3dbd1e1b410275b62603d19b2df0764dc71886b600d4fa7d`，包含第一次执行四份 PROCESS 的外部 pin。比较器要求原 V1 冷失败及零冷调用仍保留；逐字节核相同数值协议、source 工件、全部 LS buffer/输出与 24 份评价目标，逐值核所有 640 个评价预测与原决定。候选参数相同，但 lineage 绑定真实 owner 回执，测得成本变化可使工件身份改变。

合并账从两个实际执行记录求和。计划应为 V1 838 + V2 844 = 1682 次 BE、两轮合计 6 次 LS、1152 次目标计算；唯一 case/role/episode/step 目标标识仍为 576，序列内各步不冒充独立样本。比较不构成新独立确认。

## 静态收口与保存的失败

`CHECKER_SOURCE_READY_V2.json` 保存五模块最终静态 pins；AST 与 Ruff 0.17.8 已通过。在该记录创建时，复核器尚未执行，数据库读取、模型调用、新目标均为零。磁盘写满造成的未执行草稿截断保留在 `owner_replay_comparison.ENOSPC.txt`（8192 字节）；静态失败和恢复日志均保留。这个源外工具故障没有修改任何科学源或科学结果。最终实际执行状态以后续独立 RESULT 为准。
