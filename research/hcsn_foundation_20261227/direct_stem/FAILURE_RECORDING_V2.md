# 资格报告 v2：失败记录实现与实际集成

## 结论和范围

本次新增 `failure_recording.py` 和 12 项 CPU/NumPy 故障注入测试，并把通过独立审阅的补丁接入当前 v2 qualifier。历史 commit `9f30703313a5e8f9f50860792524c18e8f3fc642` 和 Pocket4 冻结 `source` 副本保留 v1；当前源码与独立 `source_v2` 副本使用 v2。权重、协议、冻结输入、头编辑目标和数值门槛均未修改。`qualifier_v2_failure_recording.patch` 保留最初审阅提案，当前实施与实际 CPU 集成结果见文末。

v1 的三档成功执行不因本记录机制改进而变成失败；这个改进解决的是以后失败运行的证据留存。三档成功结果的数值结论仍应引用原始运行报告及对应 raw artifacts。

## 可复用接口

`finalize_run(report_path, artifacts_dir, report, raw_arrays, exception=None, traceback_text=None)` 保存已积累数组，然后写入最终 JSON。调用方先独占一个新的运行路径；现有 JSON 只能是 `status=running` 的占位，已完成或已失败的最终报告拒绝覆盖。

`record_run(...)` 提供 context manager：普通异常和第一次 `KeyboardInterrupt` 会先触发最终记录，再重新抛出原异常。报告写入也失败时，原异常增加记录失败说明，交由外层监督程序处理。

`diagnostic_only(comparison, description=...)` 仅增加 `gate_scope=diagnostic_only` 和 `included_in_overall_passed=false`。它不改比较结果、容差、数值检查或整体通过条件。

## 保存语义

- 数值检查和调用方的 `passed` 不重新计算；运行异常或证据记录错误会将执行状态置为失败，原检查结果仍保留。
- 原始数组保留 dtype、shape 和浮点位模式，包括 NaN payload、正负无穷和负零；不转换为零、null 或其他占位数值。
- JSON 中的非有限测量用显式对象保存，例如 `{"__hcsn_nonfinite_float__":"NaN"}`、`+Infinity` 和 `-Infinity`。最终序列化仍使用 `allow_nan=False`。
- NPZ 每个成员用 NumPy 标准 `.npy` 格式写入，禁止 pickle。`file`、`allow_pickle` 之类数组名称不会与 NumPy 函数关键字冲突。
- 写入使用同目录临时文件、文件 fsync 和原子替换。压缩器或 NPZ 写入异常时，尝试在新的 fallback 子目录逐数组保存 `.npy`；保存失败的条目及 traceback 明确进入报告。
- 一个 object 数组或非法名称不会抹掉其他合法数值数组；无效条目标为记录失败。已完成结果和已有 raw archive 不覆盖。

保证有明确前提：输出存储可写、Python 进程还能执行收尾代码。SIGKILL、主机消失、断电、保存时第二次中断、整个目的存储不可写等情形，必须由外层监督和持久存储解决。测试明确验证最终 JSON 目的路径不可写时会抛出错误，已经保存的 raw 仍存在；不会谎报报告已保存。

## 实际验证

`FAILURE_RECORDING_TEST_RESULTS.json` 记录 Python、NumPy、平台、完整测试名、源码 SHA256、日志和耗时。12 项测试全部通过，覆盖：

1. 累积输入和 hidden 后注入 RuntimeError，JSON 包含失败状态、原 traceback 和已有 raw。
2. 嵌套 NaN/Inf 严格 JSON 编码；原始 F32 非规范 NaN payload 和负零逐位恢复。
3. 注入压缩器故障，逐数组 fallback 完整保存，最终 JSON 明确失败。
4. 主运行异常叠加压缩器异常，主异常及次级记录异常都保留。
5. 首次 KeyboardInterrupt 记录后重新抛出。
6. object 数组拒绝，同时保留其他数值证据。
7. CPU/GPU 诊断比较失败不改变原有成功数值 gate。
8. 原来失败的数值 gate 不被记录器改成成功。
9. 已完成报告和 raw 不可覆盖。
10. 不可 JSON 序列化的诊断对象和循环引用明确标记。
11. 与 NumPy 关键字同名的数组仍能无损保存。
12. 最终 JSON 目的不可写时显式报错，raw 已保存证据不丢失。

## v2 最小接入与独立补丁审阅

补丁只涉及 `qualify.py` 的记录时机、诊断标签、结果 schema，以及 `qualification_helpers.py` 对新增 helper 的 source pin。已有数值赋权文件和冻结协议没有补丁。

输入生成后立即记录；每次 forward 完成后立即把数组加入 raw，包括已完成的 streaming step。所有已有 raw 在成功、普通异常或首次中断后统一保存，首次中断在记录完成后继续抛出。CPU/GPU 比较显式标成诊断。成本字段明确区分收尾前的执行成本和单列的 raw 序列化耗时，避免移动写入位置后沿用错误的计时边界。

`V2_PATCH_VALIDATION.json` 记录两项自动检查：

- `git apply --check` 对固定 v1 源副本通过；没有实际应用到历史源文件。
- 所有 `report['checks']` 赋值的 AST 完全一致；所有 `execute`、`frozen_inputs_v1`、`protected_head_candidate`、`qualify_small_block`、`forward_checked` 调用 AST 完全一致。

这两个检查证明本提案未通过改容差、改输入或删数值 gate 获取通过。它们不替代未来 v2 接入后的集成验证，也不要求为已经成功、证据完整的 v1 重新做三档 GPU 测试。

## 实施与实际 CPU 集成

根任务已将本提案应用到当前源码，qualify.py SHA256 为 b441e4694b039f1a382c34c55cb661222c758b3019b1e3bfd4b8a7188558341b。冻结 v1 和历史三档结果未修改。

在 Pocket4 独立 source_v2 副本执行了两个真实 CPU 路径：完整 smoke 正常通过；实际 CPU 前向后注入 RuntimeError，同时在测量中注入 NaN，失败报告仍保存 inputs、hidden、state 和七个 head 共十个 raw arrays，traceback 完整、NaN 明示为合法 JSON 标签。回执的实际远端路径为 `qualification_v2/integration_result.json`；原始成功和失败报告一并保存。没有重跑三档 GPU 或改变模型、输入和数值门槛。


## 2026-12-27 补审：历史原件取回与新的 recorder 验证

本次独立补审从实际 `qualification_v2/` 目录取回上述历史 CPU 成功、注入失败和集成三份 JSON、两个 NPZ，以及 13 份实际源码／协议；它们此前未包含于本目录的 Git 发布 ZIP。取回包与逐数组、源码身份核验现保存在 [HCSN_V2_RETRIEVED_ORIGINALS.zip](../../cell_system_review_20261227/continuation_f8053/hcsn_qualification_v2/HCSN_V2_RETRIEVED_ORIGINALS.zip)，详细边界见 [独立补审](../../cell_system_review_20261227/continuation_f8053/hcsn_qualification_v2/REVIEW_HCSN_20BE_ERRATA_AND_V2_ZH.md)。这次取回不是新的模型执行。

历史 12 项单元测试日志没有随本次原件取回。另针对 Git 固定 `20be00585afe3f97c1dcabce32d63e714f314b15` 的同一份 `failure_recording.py` 与 `test_failure_recording.py`，本轮完成了新的 CPU/NumPy 验证：12 项通过，无失败或跳过。新验证的 [RESULT.json](../../cell_system_review_20261227/continuation_f8053/hcsn_qualification_v2/fresh_recording_tests/RESULT.json)、[完整日志](../../cell_system_review_20261227/continuation_f8053/hcsn_qualification_v2/fresh_recording_tests/tests.log) 与 [有界运行器](../../cell_system_review_20261227/continuation_f8053/hcsn_qualification_v2/recheck_failure_recording_tests.py) 单独存档；不将它们表述成找回旧日志或重跑三档 GPU。

