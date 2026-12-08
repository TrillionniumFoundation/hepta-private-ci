# 普通 CLI 的真实新读出训练与冷原件入口（PRETEST）

新增普通 `hepta-learning-research` 命令：

- `operation=train_fresh_readout`，schema `hepta.research-fresh-readout-command.v1`：打开同一真实 namespace 和 readout Memory，只把 pinned 原 reception 里的 Memory id/revision 当定位描述。真实 source、signature、ACK、Dataset、Replay 和 ModelUpdate 都由原 owners 再验证。它没有候选程序执行或 encoder 入口。
- `operation=recover_fresh_readout`：按原 RETURN 摘要只读完整八文件和全部 FP64 参数；复验原 intent、source、lease/admission 原字节关系。它不运行梯度/程序/模型，不授 current 使用权，原 postcheck 失败仍是失败。

原 RETURN 对 root、rows、全 sources、原 lease/dispatch witness、full readout 和 metadata 都记录完整文件摘要。检查实际输出文件与内存原件一致后才完成归档。数值返回存在而归档失败时仍返回原数值结果和明确 archive_error，不自动重复拟合。

新唯一 ignored gate 为 `normal_entry_runs_fresh_native_bce_and_byte_exact_cold_return`。精确配置环境变量为 `HEPTA_FRESH_READOUT_NATIVE_CONFIG` 与 `_SHA256`，配置 schema 为 `hepta.actual-normal-fresh-readout-experiment.v1`，字段 `output, namespace, process, program, training`。它在全部编译完成后创建一个全新 namespace，连续四个普通进程 create→program→train→cold。原 authority/clock window 固定 900000 ms，程序、encoder、Replay、数值与 ModelUpdate 各自原边界不变。整个测试 harness 必须预先给足完整 encoder 最大 600 秒与 owner I/O 的总时限，不能因默认 60 秒截断而重算相同 attempt。

program 固定 output/software-task 并初始化新 Memory；training 固定 output/gradient，显式给 steps、requested_learning_rate、l2、数值/源/ModelUpdate 预算、snapshot/attempt/lease id。root path/digest 与原 reception descriptor 在真正 program 返回后由预定规则直接取得，不根据成功/失败选择样本。仅该原程序提供一条实际二元训练行。

若通过，范围也只是 2 次真实 Qwen 特征 forward、1 次选定程序、指定的新 readout 梯度步和冷参数恢复。它明确 `artifact_current=false`、`next_task_use=false`、N=0、NO_ADOPTION；真正 Artifact publication、当前冷读、未来独立任务验证、保留/成本检查和采用仍是下一阶段。当前没有执行此 gate，也没有新的数值训练结果。
