# 普通命令的真实软件事务（PRETEST）

新正常命令 `hepta-learning-research ABS_REQUEST_JSON EXPECTED_REQUEST_SHA256 ABS_NEW_PUBLIC_RECEIPT_JSON` 的 operation 为 `program`，schema 为 `hepta.research-frozen-program-command.v1`。它打开原独立 namespace pin，使用与 features 命令相同的明确 process 配置；task 指定原 workload/path/SHA、run/episode/objective、独有新 directory、actor Python/源码根/最多 30 秒 deadline 和 Memory `initialize {lifetime_ms}` 或 `existing`。feature private manifest 必须同时涵盖 feature-only 服务 7 项与原 actor 10 项的并集 11 文件。

入口先 create-only 保存 INTENT，再初始化/冷打开真实 Memory owner；固定计划在模型 forward 前保存。随后实际运行 2 次完整冻结 Qwen features，把完整来源/成本保留，才构造原 namespace 的 Generator、独立 Observer、FinalUse issuer 与真实程序控制器。完整原结果进入原 ledger、Memory 三来源和 NativeOriginalReception。没有旧 readout 数据，也没有仅凭特征变化授予学习或采用。未知结果、独立接收失败或 source postcheck 失败都返回失败完成状态且保留原件，不自动重执行。owner close 在局部消费者释放后进行，下一命令必须冷打开原状态。

本阶段仅实现源码，**未执行 Rust 测试、Qwen 或程序**。新增唯一 opt-in integration：`normal_entry_runs_actual_frozen_program_and_independent_native_outcome`。它要读取 `HEPTA_FROZEN_PROGRAM_NATIVE_CONFIG` 与 `HEPTA_FROZEN_PROGRAM_NATIVE_CONFIG_SHA256`，config schema `hepta.actual-normal-frozen-program-experiment.v1`、字段 `schema/output/namespace/process/task`，task.directory 必须为 output/software-task，memory 必须 initialize。三个真实普通 CLI 进程：create → 2 forwards + 1 selected program → cold open 原 ledger。原配置、命令、stdout/stderr/status 和完整 internal RESULT 全保留。测试不使用 `--run-ignored all`，不重跑历史 Qwen。测试框架总期限需显式覆盖已有 feature 上限 600 秒、actor 30 秒及实际 owner I/O；不得把该总框架期限当产品 lease 延长。

这一门若通过，只是正常入口的实际任务与原生反馈通路。还缺原生 Dataset、Replay/ModelUpdate、readout BCE 更新、原 Artifact 冷恢复、独立采用门和下一任务真正消费新 head，不能称阶段 A 完成。源码/权重/tokenizer/prompt/backend 身份和完整 tensor bytes 被记录；Python/Torch 核心二进制没有全量 SHA，因此也不声称整个 runtime 位级固定。
