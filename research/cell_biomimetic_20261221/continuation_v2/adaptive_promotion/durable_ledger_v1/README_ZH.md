# Durable attempt ledger v1：源与唯一资格入口

本目录把已发布 exact_gate 的全局 alpha 分配接到仓库真实实验 CellOwner。当前源码冻结前仅完成静态阅读、AST 和字节回读；实际运行状态以独立输出目录的原进程记录为准，不能把本 README 视为测试通过证明。

## 阅读顺序

先读 CONTRACT_ZH.md 的范围、状态机和外部条件。bindings.py 绑定原 CellOwner 与 exact_gate；ledger_contract.py 定义固定协议；ledger_store.py 负责同事务 allocation 与恢复一致性；ledger.py 负责批次占用、未知拒绝和 committed-only 恢复；ledger_scoring.py 是实际原 owner 组件。

qualification_support.py 与 qualification_phases.py 是固定功能夹具，check_evidence.py 独立只读核账。RUN.py 默认只校验 source freeze 和打印计划，显式 --run 才执行。freeze_source.py 只做 AST/hash，不导入 ledger 或运行评分。

现有生产配置、canonical Cargo 依赖和既有冻结证据均未修改。研究目录不能自行授予采样、模型更新、selector、activation 或最终使用权限。

## 当前 ROG 暂存布局

源工作区：

/home/qian-qi/hepta-cell-8250-adaptive-ledger-source-v1/workspace

本目录：

/home/qian-qi/hepta-cell-8250-adaptive-ledger-source-v1/workspace/research/cell_biomimetic_20261221/continuation_v2/adaptive_promotion/durable_ledger_v1

DEPENDENCY_INPUTS.json 保存 30 份原仓库文件的字节身份；其中 28 个 hepta_cells 模块是静态依赖闭包，另有原 exact_gate 和 AGENTS.md。不是 28 种新的细胞，也不意味着调用任何 native kernel。全部来源以 SOURCE_FREEZE.json 的实际 entries 为最终准绳。

源在 ROG 写入是因为本轮本地工作区 ENOSPC。该资格需要正常本地 SQLite 文件系统和独立进程，不进行大规模训练或原生推理。原科学实验的 Colab/Kaggle 优先安排由主任务另行记录。

## 运行方式

先由根审阅人读取实际冻结源和合同。SOURCE_FREEZE.json 必须已经由 freeze_source.py 一次生成；以后不能在同一冻结身份下覆盖源。下列 SHA 是占位说明，执行时必须填入原文件真实 SHA256。

默认只校验/计划：

~~~sh
/usr/bin/python3 -B /home/qian-qi/hepta-cell-8250-adaptive-ledger-source-v1/workspace/research/cell_biomimetic_20261221/continuation_v2/adaptive_promotion/durable_ledger_v1/RUN.py \
  --source-freeze-sha ACTUAL_SOURCE_FREEZE_SHA256 \
  --output /home/qian-qi/hepta-cell-8250-adaptive-ledger-qualification-v1
~~~

审阅放行后的唯一实际运行，仅增加 --run。输出目录必须不存在；默认模式不建目录、不开 SQLite、不执行 scorer，也不会联网、安装依赖或推 Git。父进程 argv 是结构化列表，没有 shell 拼接。未知或失败时保留原目录与日志，不自动换目录重试。

如原冻结源实际失败，必须保留该源、输入、失败与成本；需要修复时另建明确版本及 delta，不能把新版本结果替代原失败。h_process_start 应使用单一稳定 idempotency key；断线时查询原 job，不创建第二次执行。

## 固定过程

| 阶段 | 预期退出 | 检验内容 |
|---|---:|---|
| allocate | 71 | 已提交 j=1 与原 owner partition，调用方未完成回复 |
| lost-reply | 72 | 原 reservation 重放；协议变更拒绝；完整 n=32 原 owner 评分已结算，外层尚未 FINAL |
| recover | 0 | 独立进程只读恢复原结果；真实当前 checkpoint 恢复不退 j；更差候选 HOLD；四类坏 batch 拒绝 |
| interrupt | 79 | j=7 第五次 arm 已进入，返回未知 |
| unknown | 0 | 不自动重调、不允许未知 readback；显式 ABANDONED_SPENT 保留 pending |
| concurrent-a / concurrent-b | 各 0 | 两独立进程同 key 只得到一个 j=8 |
| final | 0 | 新候选完整评分；全局编号未重置；容量和目录重置拒绝 |
| lost-history | 0 | 独立副本删一个消费记录后恢复拒绝；不改原库 |

实际期望 8 allocations、197 scorer entries、196 returns、1 unknown return，223 个已知独立命名单位。这里的“单位”是固定功能 ID 数，不是随机独立性证明。正例只是固定整数表满足规则；坏例明确 HOLD，不从 ACK 或函数调用次数推出 adoption。

## 输出与复核

RUN_PLAN.json 在评分前固定计划。process-*.STARTED/RESULT、stdout/stderr 和 PROCESS_RESULTS.json 保存实际 PID、argv、退出、时间与父进程 CPU 观察。3 个非零退出是显式 fault injection，原 returncode 永久保留。

ledger/ 保存真实 SQLite 和初始 anchor；scorer_entries/ 为 create-only、fsync 的真实回调入口证据。所有原 batch、sample claims、错误、原始返回及 nullable 成本在数据库中保留。LEDGER_AUDIT.json 是可读导出，不替代原数据库。

只读 checker 使用 mode=ro&immutable=1，并要求没有未合并 WAL；验证前后原 DB 字节一致。只从保存的整数分数重算 6 个原 exact_gate 规则，不运行候选/基线。CHECKER_PROCESS.json 与 checker 原日志分开保留。RESULT.json 只有该检查成功后才生成；失败写 FAILURE.json。

MANIFEST.json 覆盖全部原件与输入。EVIDENCE.tar.xz 按 manifest 归档并逐成员重新核验；若超过单文件发布上限，按 384 KiB 分片，并核重组完整 SHA。ARCHIVE_VERIFICATION.json 记录该只读校验，其 scorer/native 调用数均为 0。PUBLICATION_MANIFEST.json 只列实际交付件，不自行 push。

## 尚未解决

- 整库及全部 sidecar 同时回滚的外部检测。
- 真实 sampler 来源、稳定单位 ID、确认数据的条件 iid 与未泄漏保证。
- 真实候选模型与 caller digest 的可验证关系及实际任务收益。
- 与生产质量、selection、activation、后续任务消费的正式接线。
- 任意调度、硬件故障与断电下的全模型证明。

这些限制不由 SHA、更多自改次数或本次有限功能通过消除。
