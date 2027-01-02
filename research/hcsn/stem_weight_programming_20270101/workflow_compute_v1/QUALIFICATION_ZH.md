# Workflow 计算预约接线：首轮七项资格

## 结果与范围

固定候选 `8529dd84be33ebec9711d938ce7d1264e15345b9` 的新增七项 Python 集成合同首次执行全部通过：7 passed、0 failed、0 error、0 skipped，进程 exit 0。测试正文耗时 0.398012916 秒；含运行环境及文件身份采集的外层进程耗时 8.160183383 秒。没有重跑原 22 项、11 项或原生 Workflow 九例，没有设备或 GPU 操作。

测试使用已发布的父模型和现有 DurableOwner、BudgetOwner、Cost；不调用模型构造器、编译器、编辑器或分化器。源闭包为实际导入的 14 个 Python 文件，加一份父模型，共 15 文件。Python 为 3.12.16，NumPy 为 2.3.5。冻结记录另包含 287 份已加载模块文件、43 份动态库、Python 可执行文件及 NumPy distribution 元数据的身份。

本结果验证计算预约、故障闭锁及旧 pending 可读的有限合同，不建立跨进程 Workflow 状态恢复，也不表示共享状态或 RSI 总目标完成。

## 真实入口与预约分别计数

| 记录 | 本轮实际值 |
|---|---:|
| 原 Model.step 入口 | 19 |
| 真实 numeric.forward | 19 |
| Python Model.point 双轴读出 | 5 |
| 故障注入 | 4 |
| BudgetOwner.admit 入口 | 21 |
| 成功持久化预约 | 18 |
| 成功预约 neural_calls 总额 | 35 |
| 原 DurableOwner.complete_state 入口 | 15 |

18 笔成功预约由 7 次构造、6 次 observe 和 5 次 feedback 构成；预约额度分别为 1、3、2。这是上界预约，退款固定为零，不把 35 称为真实数值前向次数。Python 的一次 point 调用同时计算两个输出坐标，不能记成两次原生 Point ABI 调用。本轮未加载原生后端，未运行 NativeIntegerCell 或 NativePointHead。

四处人工故障为 point 调用前拒绝、后继 Session start 前拒绝、数据库完成前异常、数据库已完成但返回丢失。后继 start 的注入没有进入原 numeric.forward；point 注入也没有进入原 point 读出。

另记录 9 个不同 BudgetError 对象：3 个额度或操作数拒绝、5 个关闭或重复绑定拒绝、1 个数据库完成后尝试 fail_pending 时的前沿不匹配。这些异常都属于已声明的测试路径；异常传播没有重复计数。

## 七项结果

| 测试方法尾名 | 结果 | numeric.forward | Python point |
|---|---|---:|---:|
| completion_failure_after_commit_stays_closed_without_replay | passed | 3 | 1 |
| completion_failure_before_commit_fails_without_refund | passed | 3 | 1 |
| construction_exhaustion_never_enters_program | passed | 0 | 0 |
| failed_future_start_retains_original_pending_and_prevents_recompute | passed | 3 | 1 |
| point_failure_keeps_charge_and_previous_published_view | passed | 2 | 0 |
| two_consumers_share_one_run_operation_limit | passed | 2 | 0 |
| two_stages_reserve_before_every_program_entry | passed | 6 | 2 |

所有完整方法名、逐项输出、调用事件与异常首次来源见归档内 RESULT.json、PER_TEST.jsonl 和 stderr.log。两个阶段的正常路径同时检查每次原 Program 入口之前，数据库已经处于 pending 且额度已扣；观察、反馈及新 Session 开启不复用 proposal 预算代替 compute 预算。

## 冻结身份和原件

- 基线：`437d56c0805ec85d5fed05106bb9736a6d46b51e`。
- 受测候选：`8529dd84be33ebec9711d938ce7d1264e15345b9`。
- 15 文件来源列表的紧凑、键排序 JSON SHA256：`202afe74ca4f745318ab5d4d5feeec0eba258629dfa1def879c91d8b48852ee0`。测试前后逐字段相同。
- FROZEN_INPUTS.json SHA256：`79beeca381048c96b5ee33b170f0d8ada9f232b81d4695f665c3121bb87ff0b8`。
- qualify.py SHA256：`048167811bd3613cef24bec0d83e269277d2d60862b00b2e56488930eaf0a6ca`。
- stdout.log：284 字节，SHA256 `03b9466d33d871428832a9ce95f1f875ee5cd0d624c9e64ec4e4be6479a96f19`。
- stderr.log：1626 字节，SHA256 `4d692a40b940f95f95ca8a0717b20b33cb2aaa9eada1b643a65e9601bf917f9a`。
- qualification_attempt1.tar.gz：117599 字节，27 个成员、497833 解包字节；SHA256 `89b7887a6f8a29470bac04bca8a275571acb41d9456b47f927e760f9687dc07f`。

归档保留 15 份完整受测输入、冻结记录、实际命令、前后来源与运行时身份、逐项结果、完整 stdout/stderr、退出状态及原始记录器。命令为归档 COMMAND.json 中的绝对 Python 路径运行 `-B qualify.py run`；实际路径由原件保留，没有替换其内容。

## 边界

数据库 receipt 明确标注 compute_receipt_only 和 workflow_resumable=false。consumer 关闭后，Workflow.snapshot 仍可读取上一次正常发布的快照与计算故障状态；新计算、poll、revalidate 和重复 feedback 被阻止。测试中的 DurableOwner 重新打开是同一进程重新创建数据库访问对象，不是完整 Workflow 冷恢复。

本提交只保留首轮受测原件，受测源不变。后续局部格式结果必须另列 source 身份和差分；若最终字节变化，不把本轮结果冒充为格式后重新执行。
