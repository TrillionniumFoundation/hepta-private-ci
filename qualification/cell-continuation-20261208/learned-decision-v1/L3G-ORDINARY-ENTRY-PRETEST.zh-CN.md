# L3g：普通 learned research CLI 入口

状态仍为 PRETEST。这个阶段只实现调用链与解码测试，没有执行新任务、抽样、模型 forward、训练或 native gate。旧普通 shadow 命令不变；新命令不属于正式 qualified selection。

## 精确入口

已有 binary `hepta-learning-research ABS_REQUEST_JSON EXPECTED_REQUEST_SHA256 ABS_NEW_PUBLIC_RECEIPT_JSON` 增加封闭 operation `learned_research_program`，schema 为 `hepta.learned-research-program-command.v1`。仍要求完整原请求 SHA、新 receipt、真实已创建 namespace 的独立 pin。参数仍使用既有 `process` 与 `task` 格式；`task.memory.mode` 只允许 `existing`。

新增 `decision` 包含：

- `candidate`：原 gen2 payload/readout/full_manifest/native_dataset 四个外部精确 SHA，以及原 `maximum_source_bytes`、`maximum_source_elapsed_micros`。它们只选择要读取的原件，不授予 CURRENT 或采用。
- `source_session`：显式新 session ID 与 ≤120 秒原上限。
- `predecessor`：`null` 时只走既有严格初始 rev1→rev2；非空则必须给真实上一 session ID、完整 PREPARED 原签名 intent SHA 与原 RETURN SHA，走既有历史出处核验和实际最新 SQL successor。失效/撤回/部分完成/错误前驱拒绝，没有回退 rev1。
- `model_use_lease_id` 与 `model_use_lifetime_ms`：新的 typed learned-decision ModelUse，原 ≤60 秒。旧 shadow/ranking lease 不可替代。无用户可调 epsilon、qualified bool、候选删减或重抽开关。

## 正常调度顺序

打开原 Memory/Artifact、逐完整字节冷读 root+gen2 并核四 pins；创建新任务 intent；在 forward 前冻结完整公开任务、行为规则与新代码摘要，并由实际 Generator 签原计划。之后仅一次真实 features 调用。重 I/O/forward 在新来源签名之前，所有原成本仍保留。

新 Evaluator 签来源会话，实际 Replay owner append 精确新 policy revision，再发独立 ModelUse。相同 cached features 上算完整新 head 的两条风险及 authored 0.5 基线；一次 OS u32 得到完整 μ 与同 word 对照；实际 Generator→Decision ACK→新 FinalUse→所选 left/right 程序→独立 Observer/Outcome→完整 native reception，均经过前面 L1–L3f 的原门。

每个阶段的原返回先进入内存报告，再做 create-only 归档；失败停止后续动作，不能重抽/重签/重放。实际程序已完成但来源 postcheck 失败时仍可记录其历史 Outcome，整命令 completion 仍失败。UNKNOWN 不生成二元事实。最终报告、每阶段原件、native reception 和全部后检查都保留。

本入口支持 gen2 两完整祖先，未把 gen3 偷换成 V1。事实样本只能用于随后单独冻结的研究协议；不从这次运行产生 scientific N 或 qualification。是否真的调用 learned head、μ 是否改变、实际动作是否不同、任务效用是否改善、是否达到采用门是不同结论。正式 gate 与新 cohort 执行由根端在源码/协议冻结后安排。

新增 CLI decode-only 测试：`unix::learned_decoding_tests::learned_command_keeps_explicit_original_or_successor_source_and_no_rule_override`。其 authored 路径不被打开，没有 owner/clock/grant/模型正例声明。
