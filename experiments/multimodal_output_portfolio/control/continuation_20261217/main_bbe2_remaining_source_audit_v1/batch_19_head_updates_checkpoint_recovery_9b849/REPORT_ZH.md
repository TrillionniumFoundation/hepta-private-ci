# Batch19：数值 head、训练样本与 checkpoint 恢复链审阅

## 结论和覆盖

固定提交为 `9b849ab60cb26677831b3fcac409317093e9585e`，本批 50 个原文件、552,781 字节、15,485 行已经逐段完整阅读。64 段计入语义覆盖；被截断的 `b19r055` 完全不计，`b19r056–057` 补齐同一原文件的 1501–1800 行。原源 Git/SHA/size、完整阅读段、逐文件语义笔记分别保留。

ROOT 已正式接受前 893 个路径，本批候选并集为 943，等待 ROOT 独立验收。全仓固定清单仍是 12,636 个文件；这里没有声称全仓已审完。所有新增源来自上一批冻结的 NEXT_SCOPE_PLAN，没有用搜索命中或取得 blob 代替完整阅读。旧批交叉引用不重复计数。

本批确认了两项普通功能缺口：显式停止未清 canonical restart claim，和某些进程所有权安装前的错误返回缺少保留到退出观测的 owner。它们均为静态结论，没有复现、生产改动或测试运行。数值部分的结论更细：仓库确有小型真实训练、参数序列化和 native forward 的实现，但训练协调器中的一些“成功”测试由合成 receipt 驱动，不能连带证明生产全模态训练已经接通。现有一个冻结 shadow readout 评估还明确保存了劣于 baseline 的结果，必须保留。

## 1. 哪些路径真的处理数值参数

| 链路 | 源码中真实执行的数值步骤 | 本批证据的限制 |
|---|---|---|
| memory_cell_lab | 32 维固定 hashed-word 特征；小型 f64 低秩 tanh 模型；两个 4 类 softmax head 的 SGD；f64 bits bundle 编码、落盘、重新解码 | qualification example；不是全模态 encoder，不训练 NDU；本批未运行 |
| memory_cell transfer | 新进程只接收 bundle/clean query；解码参数并校当前 revocation，再生成输出 | 测试定义支持独立消费边界，不能写成当前已执行 |
| MemoryCellArtifact / ModelPort | Q12 tensor 解析、推理及 runtime tick；冷恢复后重新从同一 bundle 构造 port | runtime journal/witness 恢复不等于训练参数或 optimizer 恢复 |
| native task head | LE-f32 参数加载，f64 累加、GELU、gate/residual/temperature；3073 维 feature 身份 | zero-state-only / shadow-only / deny-all 的原资格保持 |
| HCSN pen phase | 固定 16 维 pen 输入和 2664 个 f32 参数的小型时间模型 | 非图像/声音/视频通用 encoder；冻结参考不等于新训练 |
| weight_edit / head contract | 有约束的局部数值编辑候选、充分统计量/合并与绑定合同 | 不自动安装训练结果，也不证明生产消费者已使用 |

上述正面证据来自 memory_cell_lab 主例及 data/model/transfer 源、memory_model_tests、task_head_native_tests、hcsn_pen_phase、head_learning_contract_tests 和 weight_edit_tests 的完整阅读。逐文件精确 pin 和行范围在 SOURCE_READ_NOTES.json / SOURCE_REVIEW_MATRIX_ZH.md。交叉结论 F19-03 与 F19-06 固定了对应原 blob。

memory_cell_lab 的参数数目和计算预算明确限定：rank=8 的小模型有 320 参数，Select 只做候选 admission，训练只使用 Train。其 operation meter 是实现约定的操作估算，不是测量 FLOPs。build_observations 生成受控编译题并调用编译器的代码属于实验数据 producer；本批没有运行，不能称线上真实反馈，也不能把冻结时间切分当作真实未来日历评估。faults.rs 是独立 lineage/filesystem 模型，并未因名字包含 memory/checkpoint 就成为该神经权重保存链。

ROOT 另行完整接收旧 827,123 参数 checkpoint 是已有对象的字节验收。这里没有把它记为本批训练或新参数产生。

## 2. 哪些成功记录仍只是 fixture

F19-04 对应 hcsn_candidate_tests 与 learning_iteration_*：前者测试 payload 明写 synthetic tensor checkpoint/task-BP fixture；后者的 support 人工构造各阶段成功 receipt，使用固定 step/time/artifact 值，并没有调用 trainer、模型 evaluator 或实际下一次推理消费者。它们可以验证协议类型、owner 边界、冻结范围、拒绝条件和 no-update 的返回值。

这里有值得保留的正确约束：TaskLossBackprop 不能被 NduCredit 或 EligibilityModulation 冒充；NoUpdate 保留旧模型，并使用独立 RetainedModelNextUse receipt；Cell/Organ scope 与 BaseRelease 的归属不同。将这些合同接到真实训练是后续工作，不能删除合同来让一条“成功”路径更容易通过。

PFT 参数 shard storage 有真实小型 f32/f64 字节读取、owner/cold receipt/budget 校验；另一个近 Pythia 尺寸的 streaming 测试用 GeneratedReader 生成零数据，证明分块读取行为而非真实权重质量。单次 read buffer 界不等于全系统 RSS 界。

cell_worker_tests 的 activations_committed 测试计数对应 request drain，并非该测试真的执行一个模型 activation；native capture 的物理 settle 也由 fixture 主动触发。它们应与已有数值 model port 正例分别说明。

## 3. 负结果和资格约束不能被吞掉

F19-05 的冻结 shadow readout 测试保留 48 行样本上的预期 MSE：

| 测试期望 | MSE |
|---|---:|
| trained head | 0.043619512098774745 |
| baseline | 0.026641954926823152 |

误差越低越好，因此这里的 head 结果更差。该源码同时可验证 native 与保存的 Torch 输出一致；数值一致性与质量提升是两个不同断言。本批没有重新计算分数。hcsn_qvi_trained_predictions 的开发样本/重复微型输入和正确条数也只是保存的测试期望，不是本批新测量或独立 holdout。

所有 zero-state / shadow-only / deny-all、当前 revocation、feature identity 和 present-feature 检查保持。它们不能因需要全模态演示而被当作可省略的障碍。

## 4. F19-01：停止的持久语义尚未完成

本批补齐了上一批保留的调用链：

- control.rs 70–119 的 stop_slot/kill_slot 只把 slot.restart_pending 清成 false；没有完成 canonical main restart claim。
- 同文件 121–168 的 restart_slot 会先持久 claim，再根据 lifecycle 调 drain_slot 或 stop_slot。因此无条件在 stop_slot 加 complete_restart 会破坏内部 restart。
- restart_budget.rs 105–112 才是将 durable pending 清除并保留 attempts 的原语；139–169 恢复仍 pending 的 claim。
- supervisor.rs 82–105 在进程恢复后加载 restart budget；recovery.rs 69–92 在 runtime 缺失时把 durable claim 再投影为待重启。
- tick.rs 300–352 的精确退出 finalization 处理 lease/lifecycle/exit witness，不清该 canonical claim。
- supervisor_tests.rs 1738–1830 的 paired stop/kill 回归只观察同一个 supervisor 实例，没有之后冷开 supervisor。

因此“当前 snapshot.restart_pending=false”不能保证恢复之后不再把旧 claim 排队。这是普通取消持久化问题；本批不做网络触发或进程复现。固定基准另有已交付的 F18-01 preflight/with_slot 缺陷，它可能阻止某个之后 replacement 实际启动，因此这里不把静态排队缺口写成已观察到的实际进程启动。

修复方向是只对经过原控制准入的显式取消持久完成 claim，保留已耗 attempts、窗口、release admission、lease/generation 和 signed-recovery 门。内部 restart 对旧进程的停止必须保留自己的新 claim。REGRESSION_PLAN_ZH.md 给出四组窄普通回归；本批没有改原件。

## 5. F19-02：spawn 后错误返回仍需所有权收尾

recovery.rs 148–190 的先后顺序是 spawn、构造 lease、write_lease、最后安装 slot.runtime。write_lease 失败时只 best-effort kill，忽略其返回，随后标记 Failed 并返回。此时当次 slot 尚未保留 process handle。

实际 unix_process.rs 103–116 的 stop/kill 只发 signal，未观察精确 exit。Unix driver 本身在 spawn 后建立 health probe/pipe 的部分错误路径也只请求 kill 后返回。这里不能依据 kill 请求或 registry Failed 推出 child 已停止，也不能依据测试专用 DaemonChild 的 Drop kill+wait 推出生产 managed process 有同样保证。

同一 recovery.rs 中，generic Adoption::Adopted 分支的 Failed/Stopped 也在安装 runtime 前执行 fallible termination；应给这些 API 错误返回补所有权回归。真实 Unix adoption 仍要求精确身份/健康 handshake，不能为进入测试而放松它，也不能从 generic 分支推断某次真实 Unix 故障发生。

这一发现不同于已存在的 exit_finalization_tests：后者已经精确观察 exit 后，用 retained witness 处理 unlink/registry 写入重试，保证不重复 poll/signal，且明确只是 constructed cuts，不是假称断电试验。新问题位于 lease/owner publication 前。最小方案应为该阶段保留独立 cleanup owner/state，承认 lease 尚未确定发布，直到终止得到观测；不能直接复用要求已持久 lease 的 strict removal 证明。

## 6. 已排除的疑问和持续保持的边界

曾对 AutomaticRollbackStarting 进入 Running 后、terminal transaction 未写完的窗口提出疑问。旧批 tick.rs 269–283 明确在 fresh exact healthy observation 下，再调用 release_became_healthy，且同时处理 TargetStarting 和 AutomaticRollbackStarting。该特定疑问已静态排除，作为 F19-08 non-finding 留存，不为了增加问题数而继续报告缺陷。

signed intent 恢复测试也明确拒绝仅凭 target 恰好一致推断 signed commit；必须有完整 transaction 与 authority 对账。native control 的 UNKNOWN 仍占 slot，cancel request 不等于 terminal，late actual usage 仍记账。process_deadline_exit_tests 保持 ExitedPendingLogs 的正确含义：执行退出已知，只剩诊断尾流，不能把它重新归为执行 timeout。

daemon_product.rs 只有单个 agent 的 roster 用例，不覆盖上一批 F18-02 的高基数 frame 容量问题；因此不重复登记，也不把单节点测试称为已关闭 F18-02。本批未调用任何 endpoint。

## 7. 对全模态 NDU 目标的实际含义

这些源给出了可以复用的组成部分：限定数值 head、参数加载、runtime 状态恢复、训练样本/候选协议和有界资源记录。仍需明确实现并验收 encoder 数值输出到状态、共享 policy/head forward、NDU/任务损失反向更新、真实参数 checkpoint、现行生产 loader 和下一次合法推理之间的同一数据链。

本批没有证明上述全链已经接通，也没有把实验室 cross-entropy 训练改称 NDU 训练。把纯文本 synthetic payload 填入 tensor receipt 只能验证协议。后续真实数值集成必须以实际保存参数和实际 forward 数值验收，并保持原资格、当前 revocation、数据切分和资源预算。

下一批已经准备 50 个未读路径，重点为 native head examples、agentd pen/learning/credit/runtime 消费者及相关普通功能回归。NEXT_SCOPE_PLAN 的 pin/size 准备不带任何语义信用。项目执行与发布均由 ROOT 单独完成。
