# 固定校准 profile → 研究 CellOwner：独立结果复核

## 结论

**PASS。** 本轮关闭了固定 MEM/GRU 组合上的校准读出进入 Python 研究 owner 的接入缺口：无标签输入和候选先固定，独立 EVAL 后真实采纳，旧请求保留原组合，新请求使用新 head，随后在真正新启动的进程恢复并执行新的推理步骤。

正式源码来自 `ee3002d960606abb8ab7ff57e0961e7bbcbac128`。外部 `ROOT_SOURCE_FREEZE` pin 为 `c74ca05440c730a1685a159d7589a9d7cd649375527da8a479d8f1c19bcd7451`。两模式各四阶段首次运行均退出 0，独立复核再次核对了 104 个冻结源文件和调用者提供的八个结果 pin。

本复核没有导入实现模块，没有再次调用模型，没有生成新标签，也没有读取旧 confirmation。评分从保留的 logits/labels 独立重算；状态直接从 SQLite 以只读且 immutable 的方式读取。详见 `check_retained.py`、两份 `*-review-v1.json` 和 `REVIEW.json`。

## 实际准入结果

| 模式 | 新样本 | 固定 alpha | source 平均 NLL | candidate 平均 NLL | uniform NLL | 结果 |
|---|---:|---:|---:|---:|---:|---|
| 独立功能夹具 | 128 | 0.25 | 1.0321296720 | 0.5672014115 | 0.6931471806 | ADOPTED |
| 固定原研究 profile 导入 | 256 | 0.13972117744220622 | 0.8083915598 | 0.6704247273 | 0.6931471806 | ADOPTED |

两个模式的每张 panel 均满足已发布的门槛；NLL、Brier、error 的独立重算最大差异为 0。导入模式四张 candidate NLL 分别为 0.6852493709、0.6545893658、0.6907895921、0.6510705804。

导入模式的 Brier 从 0.2783680701 降至 0.2389517065；source 和 candidate 的平均分类错误率均为 0.44921875。功能夹具的分类错误率同样保持 0.25。这里的改进是概率置信度校准，不是新增判别信息。以上是一个预先固定 case 的新 admission panels，不能替代先前整个 cohort 的统计结论。

## 真实 owner 状态与失败路径

SQLite 真实消费的观察键分别是原来的 **2 批和 4 批**，对应 128、256 个样本；不是把样本数冒充独立 owner 观察事件数。Qualification 的源身份、候选身份、独立 EVALUATION digest 三者均精确对应。只有 `calibration` 的当前逻辑 epoch 从 0 变为 1，另外六个冻结占位保持原身份。

旧请求继续绑定 alpha=1 的源组合，其步骤数从 warm 后的 1 变为 cold 后的 2，样本计数从 2 变为 4。新请求绑定新候选，从零状态执行一次 cold step，样本计数为 2。原采纳分区依现有规则重置；这不是跨模型迁移 GRU 活流隐态。

每种模式都实际执行并保留五类拒绝：缺少 host admission、错误 EVAL digest、uniform 未达到严格门槛、同 step ID 改变输入、loader 将新候选代入旧请求。拒绝前后状态摘要和源模型调用成本一致。一次 warm 重放和两次 cold 重放的完整返回回执均与原回执相等，未增加模型调用、owner intent 或执行 attempt。

本轮两个被选候选均被接受，因此没有把 selected-candidate 的 HOLD 完整分支宣称为实际跑过。已实际检验的是上述五类拒绝，包括真正未通过评价的 uniform。条件 HOLD 分支属于已完成的源码审阅范围。

## 原 profile 与冷恢复来源

独立检查重新核对原研究的 101 个源码 pin、原 candidate/calibration 两个 seal、固定 `2026122081 / rho_index=0 / coupled8-selected` 的身份及 alpha。新目录中的 MEM 和 GRU checkpoint 分别为 440、14,661 字节，与原封存文件逐字节 SHA256 相同。没有替换模型或重新拟合 alpha。结果保存在 `original-profile-review-v1.json`。

八个外层 launch 记录提供真实 argv、独立启动时段、退出码、stdout/stderr hash、结果 pin 与源码 pin。命令执行环境的可见 PID 均为 5，不能用 PID 去重判断冷启动。本复核联合使用外层独立子进程记录、原模型 checkpoint 恢复和已保留非零旧请求状态的继续执行。

## 成本与范围

功能夹具完成 22 次 MEM/GRU operator 调用，合计 655,788 dense MAC；导入模式完成 38 次，合计 1,303,980 MAC。两者包含真实 1→2 局部 head 的 2 MAC/行，零权重列也计入。原 owner work units 仍按输入字节与局部槽位收费，实际余额和每份回执一致。

四阶段外层耗时合计约 2.624 秒和 3.576 秒，覆盖 Python 启动、恢复、校验、I/O 与退出。MAC 不包含散列、非线性、数组验证和系统开销；没有将这些数字包装成硬件 FLOPs 或效率优势。

本切片只涉及一个 VERIFY 名下的校准读出实例和固定 MEM/GRU provider；独立 EVAL 负责 admission。其余六个谱系仍为冻结占位。它不证明 Rust Agentd 接入、动态 source 更新后的重新校准、七种已学习能力、真实 agent 任务优势或 RSI。也没有把本轮准入继承为原 raw old-guard 的资格。

## 工程记录

运行源和正式工件没有被复核程序改写。磁盘耗尽导致外部 checker 的初次写入截断，未执行的片段保存在 `check_retained.partial-enospc.txt`；只清理了本任务已用完的 Ruff 工具目录，随后在 `/tmp` 重建并运行检查器，再按 SHA256 拷回本目录。Ruff、ROG 重建测试、同步和清理记录均继续保留。
