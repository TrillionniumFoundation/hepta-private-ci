# 无候选训练结果与保留模型的完整学习迭代

## 问题与改动

统计驱动的更新器可能没有可行步长、没有信号、没有实际整数损失下降，或因预算限制而保留原模型。原有 `LearningIterationObservationV1::Training` 要求一个下一代候选；将这些真实结果塞入该字段会制造不存在的新模型。本次在现有协调器中加入 `TrainingRetained` 和 `RetainedModelEvaluation`，使用新编码标签 8、9，保持原有 0–7 标签和字段编码不变。

无候选流程为 Experience → Dataset → TrainingRetained → RetainedModelEvaluation → Selection → RetainedModelNextUse。训练回执之后仍为 InProgress，候选和下一任务 bundle 均为空；只有独立 evaluator 的保留模型评价回执到达，才产生 NoUpdate。现有独立 selector、下一次实际使用 owner、执行范围和前序摘要校验继续适用。已有候选的 Evaluation 与保留模型评价不能交换，保留路径也不能伪装成发生了代际 cutover 的 NextUse。

`TrainingRetained` 绑定当前被选模型、第二阶段数据集快照、非零更新规则以及实际训练步数、时间和产物字节数。计数允许真实零值，但必须小于等于原有预算；即使候选被丢弃，已消耗的工作和产生的临时产物也应计入。固定更新规则在实时记录和快照恢复中都检查。本次没有新增 owner 权限，也没有把调用者提供的数值直接认证为生产环境测量事实。

## 执行证据

基线提交：`22e2aa9fac5d6c4aa230210d52a49c5645db86cc`。ROG 隔离工作区先恢复完整 checkout，再验证六个改动文件的基线字节和九个受测源码快照。

2026-12-30 00:50:03.959596–00:50:10.918208 UTC（纽约时间 2026-12-29 19:50）执行 `just test -p codex-hepta-learning-artifacts --success-output immediate`，退出码 0：**195 项通过、2 项跳过、0 项失败**，一个测试二进制。外层命令耗时 6.945919369 秒，nextest 汇总耗时 2.648 秒；二者为嵌套计时，不能相加。新增五项测试均通过。完整 stdout、stderr、结果回执和九文件受测快照见 `full_tests_v1/`。

两项跳过是基线已有的辅助 worker：`owner_sharded_cold_worker` 和 `owner_host_process_fault_worker`，其源码注释规定由父测试启动。对应 `owner_sharded_ack_is_rechecked_in_a_fresh_process` 与 `owner_host_process_kill_reopen_matrix` 在本次日志中均通过。`SKIP_SOURCE_READ.json` 保留了只读核查原文，包括一次不存在的根 `.config/nextest.toml` 路径查询错误；实际配置位于 `codex-rs/.config/nextest.toml`。本次未改动这些 worker、配置或跳过策略。

五项新增测试覆盖完整六回执流程及到期后的完全相同回执重放；错误模型、数据、规则、owner、零证据和各预算维度的失败原子性；两种评价路径不能交换；冻结规则在实时和恢复时一致；新编码中每个字段影响摘要。流程打印的 `synthetic_receipts=true` 明确表示测试构造回执，不能被解释为生产 owner 或真实任务质量证据。

随后执行 `just fix -p codex-hepta-learning-artifacts`、`just fmt`、`git diff --check`，均退出 0。fix 唯一源码更改是测试中删除 operation_id 的多余 `.clone()`，直接移动后续不再读取的该字段；fmt 仅整理三文件格式。`finish_v1/FORMAT.patch` 保存全部受测版本到最终版本差异，`SOURCE.patch` 保存基线到最终版本差异，`FINAL_SOURCE.zip` 保存实际最终六源。遵照仓库 AGENTS，fix/fmt 后未重复测试；不将受测字节和最终格式化字节混称为完全相同。

## 已解决与剩余边界

本次解决协调器表示与验证“训练后没有候选”的缺口，保留独立评价及选择阶段，避免使用虚假 g+1 bundle。它没有把新坐标更新器接入所有生产数据、owner 或普通 Agentd 调用入口，也没有证明任务收益、七类细胞完整能力或 RSI。零改动、不可行候选和负结果必须继续如实进入后续实验和成本记录。

`DELIVERY.json` 为文件索引；其中源码 SHA256 与 Git blob 标识同时绑定实际字节。独立审查见 `INDEPENDENT_REVIEW.json`。
