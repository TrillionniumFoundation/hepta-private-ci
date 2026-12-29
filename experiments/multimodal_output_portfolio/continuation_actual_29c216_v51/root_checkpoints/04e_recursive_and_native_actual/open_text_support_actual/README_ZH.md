# 开放文本支持：实际 HOLD 与完整独立保存回读

## 实际结果

开放文本支持实验完成了两个真实付费端点、一次完整联合 VJP 和一次 QP 候选，但两个付费端点的原 J 都低于 Stop。实际选择仍为 Stop，决定为 HOLD，未采纳新 owner。独立保存回读成功，不能把这个成功改写为模型改善。

| 原 IEEE 值 | before | proposed after |
| --- | ---: | ---: |
| paid joint J | 0.6558853681140263 | 0.6558856144726931 |
| 实际选中 J（Stop） | 0.7191079909160465 | 0.7191079909160465 |

保存的 paid J 词分别是 `3fe4fd034fbf3073`、`3fe4fd03d4027773`；选中 J 两次均为 `3fe702eec2e8da9a`。这是一项明确的拒绝结果：付费分支的小幅上升尚不足以胜过可行的停止动作。原来源的 HOLD 原样保留。

## 已闭合的具体实现关系

原 producer 为 `80daa72be78e4c4356a71a9d0766f0647cd32e297782f80cfc7f97d00e4f3545`，实际 job `1a2c0b5b05a-49c7-131fc`。原程序完成 64 次物理 tick、6 个 hard bundle／24 个 payload、3 个 joint C0 forward、1 个 joint C0 pullback、1 个 QP solve 及其核验。它另外完成两次真实的文本 tail forward 与配对 VJP，两个分支的 feature bar 都非零；原四槽的完整数组、400 个状态词、Stop 的完整输出和新支持路径分别保留。

新 reader 源清单为 `49c8c14c6db2f958da6b93b6f5d602ae48bca9b6e5e15dd6ac648fc01a479f8b`。实际 job `1a2c0de52c2-49c7-1384e` 成功退出，输出完整且持久，耗时约 28.292 秒。它读取原完整 61,763,725 字节归档，核每个成员的 SHA/CRC/EOF，通过 18 批、1,101 行报告关系；消费 1,098 个完整 typed graph、3,246 个 CAS 及原因果 ACK，核对输入、完整返回字、对象别名、原参数累加、native 命令与关闭。

新 reader 没有再跑模型、native、codec、目标、exp/log/cubic 或 Torch。它核保存的 QP KKT 见证和精确词点积，没有重跑原 162 面搜索；没有独立重算每项原反向公式或 IEEE 运算。这个独立保存检查的范围与原科学执行分别报告。

## 对后续方法的影响

非零 tail VJP 使原先断开的局部反向路径具备实际证据；它不能代替最终质量改进。下阶段仍须让真实生成端点在同一原效用与费用下通过 Stop 比较，并处理原硬 codec 质量对参数不可微的路径。冻结偏好、条件梯度、hard quality 变化和实际接纳要分别核验。该实验与 e668／4e76 的共享 W 试步具有不同源码和条件，不能直接把其 J 数字串成同一训练曲线。

## 本次交付

`SCOPED_ACTUAL_AND_SOURCE.zip` 保留完整 reader 源 ZIP、根源码/同行复核、原 metadata 与全部当前已收回的请求/启动/状态/日志、RESULT、PROCESS、RECEIPT。完整 raw 归档仍在实际主机，下列 pin 与独立读回结果随包保存；本地限定交付 ZIP 没有冒充两个远端完整原档。

| 对象 | 字节数 | SHA256 |
| --- | ---: | --- |
| 原 producer 归档 | 61763725 | 330354494cd3b44c411fec0bfacfb320d33a2a0e7c5ecd8bbdff2a1b4ea52d26 |
| 新 reader 54 件完整归档 | 10560312 | 4d05577207f8ffa7b0555003cc2279a21c8190e97f11151775872263834a6ac3 |
| 新 reader RESULT | 15573 | 0a67978ea8cbca4708fdeddd8dfdbf47cba72de525ea39772255307fd1975224 |
| 新 reader PROCESS | 1086 | dadd845539c91b324846e31cdd1910a099ebbb12c71b17d39c51556b14110efc |
| 新 reader RECEIPT | 674 | 63ec057517e28abbdc2a461b0ea90ba967c6c40e2bec3aebaf794efc843a15eb |

原日志封套与为旧 reader 提供的唯一原 text 投影同时保留；投影来源明确，没有重写原历史。实际模型改善、全策略最优和外部部署均未由本次 HOLD 推出。
