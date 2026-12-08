# 正常 CLI 特征入口与真实冷恢复检验（PRETEST）

`hepta-learning-research` 新增 operation=features，独立 request schema `hepta.research-frozen-feature-command.v1`。仍以完整原 request SHA 和新 receipt 路径调用。它先用单独保存的 namespace external pin 打开真实原 clock/trust/ledger/witness owner，然后调用新 features-only 实际 Python backend；输入不接受旧 head、校准、标签或 caller CURRENT。

命令需要原 namespace 的 data_directory/custody_directory/expected_pin/clock_policy，以及 mode=execute|recover、完整 process 描述、既有严格 public request 和绝对 attempt。process 精确字段为 python/project_root/assets/assets_sha256/basis/basis_sha256/source_pins/device(cpu|cuda)/maximum_elapsed_ms。

执行会保存完整 `COMPLETE-FEATURE-SOURCE.bin`、完整常量 `AUTHORED-READOUT-ROOT.bin`、精确 `RESEARCH-ORIGINAL.json`。它只使用 basis 初始化零参数，特征数值没有用于初始化；该对象仍无训练/采用权限。所有原 child stdout/stderr/terminal/package 另留原 attempt。namespace 末尾检查失败时，已完成 child 与原件保持，命令先保存含原结果与失败postcheck的receipt，再非零退出，不重跑。

恢复使用 `open_original` 从原私有 basis/package/assets 回读，不需当前开发源码或外部 assets 路径仍存在。原 device/maximum budget 也绑定在 terminal。恢复分支只核原 bytes，不能创建缺失的 capture 或重新forward。

新增明确 opt-in 的普通binary实际检验 `normal_entry_runs_frozen_features_and_cold_recovers_without_legacy_readout`：三个真实CLI进程依次创建全新owner、实际2 Qwen forwards、冷恢复0 forwards；后者有意提供不存在的当前checkout/assets/basis路径，必须只靠原私有复制成功。无假模型替身。需要 `HEPTA_FROZEN_FEATURE_NATIVE_CONFIG` 和其完整 `HEPTA_FROZEN_FEATURE_NATIVE_CONFIG_SHA256`；配置schema为 `hepta.actual-normal-frozen-feature-experiment.v1`，精确fields schema/output/namespace/process/public_request。output必须新绝对目录；process与上述普通命令一致。首次失败的原目录只读保留，不能改成成功或重复同operation。

目前这些Rust新源尚未测试/格式化，尚未创建实际namespace或执行此新合法Qwen请求。它只闭合“正常特征来源入口”的待验证接线；下一阶段继续实际受控程序→Observer/Memory→新native Dataset→Replay/ModelUpdate梯度→Artifact/独立验证→采用与下一任务使用。初始化、源解码或只读恢复不等于这些后续结果。
