# 联合控制器与模型状态的持久化：20 项实际资格

本阶段的固定 20 条功能记录已在正式 Colab `tomas` 公共 CPU 600 秒合同下完成，全部通过；原始结果已收集，所属 runtime 的释放也得到正式确认。资格使用合成状态字节和真实操作系统进程，验证联合准入、原子完成、崩溃后的可见状态与恢复、重复执行拒绝，以及竞争准入。这是共同状态 owner 的功能资格；本阶段模型调用、原生 NDU 求解与训练更新均为 0。

## 冻结输入和实际结果

科学输入共 14 件：`joint_state_v1` 的 7 个 Python 文件与 3 份协议/证明，以及既有 `durable_state_v1` 的 4 个依赖。原科学冻结清单 SHA256 为 `55affc12d9187ca9fd7dcf50fd244a17bf364b8d7ab267b76ecb4aa33a463978`。公共执行包另外绑定该清单和已资格的独立 subreaper，共 16 件输入；它们在执行前后保持相同字节。

| 观察项 | 实际值 |
| --- | --- |
| 科学记录 | 20 / 20 通过 |
| 组成 | 16 个普通边界、3 个实际退出窗口、1 个含 4 轮竞争的记录 |
| 科学主程序用时 | 6.926945089 秒 |
| 子树监督用时 | 7.124232855 秒 |
| 驱动至两份归档完成 | 7.211446162 秒 |
| Python | 3.13.18 |
| CPU affinity | `[0]` |
| 每进程 `RLIMIT_AS` | 268,435,456 字节，软硬上限相同 |
| 资格主进程峰值 RSS | 22,000 KiB |
| 额外原件/元数据复核 | 26 项通过，未重跑科学 |

峰值 RSS 是资格主进程的观察值；本运输层没有将其称为整个进程树的峰值或总内存硬帽。实际监督合同是 60 秒，资格在案例边界使用 50 秒内部截止，单个 child 等待为 10 秒，特定 barrier 等待为 5 秒。Colab 外层合同仍为 600 秒，公开/私有归档各自采用运输层预声明的 4 MiB 大小检查。

## 固定 20 条记录

| 记录 | 核验的行为 |
| --- | --- |
| `joint_success` | 控制器与模型一起准入、一起完成；两份 successor 与扣账一致 |
| `second_member_budget` | 第二成员预算不足时不留下第一成员的部分准入 |
| `total_operation_limit` | 总管理操作额度不足时整批拒绝 |
| `unavailable_second_action` | 第二成员不可用动作使整批拒绝 |
| `complete_set_identity` | 少成员、乱序与替换 ticket 均拒绝，随后正确集合可完成 |
| `aggregate_storage_netting` | 同一次联合完成按总留存变化结算存储 |
| `storage_rollback` | 超过存储上限时保留旧快照和 pending；已扣准入成本不退还 |
| `stale_epoch` | 恢复已推进 epoch 后，旧 frontier 不能再次准入 |
| `corrupt_later_member` | 后一个成员快照损坏时，不部分推进其他成员 epoch |
| `frozen_membership` | 联合 owner 已开始使用后拒绝临时增加成员 |
| `old_interfaces` | 拒绝不满足共同状态约束的旧单成员接口 |
| `failed_batch_retains_charges` | 批失败保留收费和失败状态，不能免费恢复重试 |
| `close_requires_stopped` | 模型未停止时拒绝只关闭控制器 |
| `stopped_restore_and_close` | 保持停止成员身份、整体恢复后可完成合法关闭 |
| `wrong_later_binding` | 后一个成员 binding 错误时整组恢复拒绝 |
| `replay_and_acknowledge` | 已提交输出可重复读取；ack 幂等且不改变已消耗预算 |
| `after_admit` | 真实退出 65 后保留 pending 与收费，拒绝免费恢复或输出 |
| `mid_commit` | 真实退出 67 回滚未提交的部分写入，读者始终见旧状态对 |
| `after_commit` | 真实退出 69 后，新 PID 恢复已提交的完整组合 |
| `four_concurrent_rounds` | 四轮双进程竞争；每轮仅一个赢家与一次模拟执行 |

三次实际退出的 PID 分别为 3367、3368、3369；提交后恢复 PID 为 3374。四轮竞争总计使用 8 个实际子进程，每轮两个 child 都正常退出，只有获准者执行模拟服务并完成整批。原报告保留每轮结果、收费与状态摘要。

中途提交窗口的观察者是资格父进程使用的独立 SQLite 读事务；没有把它称为第三个操作系统进程。恢复进程通过 owner 的整体恢复 API 取得 payload，`manual_snapshot_restore_reads=0`；随后生成审计摘要会再次查询数据库快照，原字段 `post_restore_summary_reads_database_snapshots=true` 明确保留这一点。

## 进程树和资源生命周期

公共 notebook 入口仅启动独立 OS 驱动。驱动复用 SHA256 `ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403` 的既有 subreaper，实际读取回 `subreaper_readback=true`。本次 leader 正常退出，监督程序确认 `ECHILD` 后才读取、哈希或打包科学产物。原 `SUPERVISOR_RECEIPT.json` 记录 `complete_tree_quiescent=true`、`leader_left_descendants=false`，没有遗留需要收养或终止的后代。

正式 request 为 `ndu-ca8ebade3ce1-joint-state-20261229-v2`，provider owner key 为 `hc-cd869c9345ee342b1fb63f9ea503e3e861aa6c59`，adapter job 为 `fe627d94-72d0-41b6-8ce0-cace61cadbbb`。正式 plan、execute、collect 都有原始命令、输出与权威 H 终态。最终状态 `COLLECTED`，owned release 为 `released`；runtime 分配、kernel 提交、科学提交和释放各记录 1 次尝试。各计数字段属于对应阶段，不能把较早 `submit_local` 的 0 当作最终没有提交。

公开 ZIP 为 42,019 字节，SHA256 `5cb8b2906050127914611b4979f6f3c11fa92f31da9975bc5769706a3bd71b14`；私有合成 fixture ZIP 为 93,814 字节，SHA256 `41eb572d62bd1605aeada88b7f3e60f1575e4964f6d9e2b3f8fe46b59937f220`。两包 CRC 与正式收集身份一致。SQLite、barrier、child 私有记录和原归档保留在受控执行目录，Git 只保存明列的公开源码、报告、日志和身份索引。

## 历史、文件布局与复核入口

`frozen_source/` 保持实际科学入口所用的包布局及 14 件源码/协议，附原冻结清单。`transport/` 保存独立驱动、公共入口模板、固定监督器、运输冻结与静态审阅；`actual/` 保存完整资格、逐条 partial、资源与监督回执、实际日志。`routing/` 保存正式三阶段原件；`tool_receipts/` 保存本请求各阶段的 H 启动/终态。`RETENTION_INDEX.json` 绑定保留在 ROG 的原 ZIP、原始压缩 source/packet 与私有 fixture 身份，避免重复嵌入科学源码或私有 payload。

`history/pre_label_correction_v1/` 是未执行的原候选。唯一修订是区分“恢复时手动读取”与“恢复后的审计查询”，并准确说明中途读者；实际运行绑定修正后的冻结身份。旧字节与修订原因完整保留，不将旧候选记作失败或通过。

实际 `QUALIFICATION.json` 为 36,846 字节，SHA256 `72cdbf7ec07d2220f22c0aef2dd76c7961065dd31b36c03765033b353ee88a31`。它与完整 `CASES.partial.jsonl` 的 20 条对象逐项一致。运行回执 SHA256 `8b3ac3181671bfc59a228ae415c62cac6427a30226a09717a791491361d63fee`；26 项事后原件复核 SHA256 `9d3816893247a02a08f7cf4db5bb3721d3504277b609f23b6e1023d001b576a7`；正式完整生命周期回执 SHA256 `89b0f512be9dcf263085eccda0011d465d6bbe311e0e2e0bb4f15309122d7812`。

## 与总体目标的关系

本阶段为 NDU 控制器状态与模型状态共享提交边界提供了可执行 owner 和实际崩溃/竞争证据。合成字节通过不意味着真实 HCSN Tensor、原生求解器或自然输出质量已经在该共同边界内获得资格；这些需要独立接线与固定实验。这里也没有模拟掉电、跨主机事务或外部接收者的 exactly-once 交付。输出 replay 与本地 ack 的结论仅覆盖本 owner 的本地账本和 outbox 语义。
