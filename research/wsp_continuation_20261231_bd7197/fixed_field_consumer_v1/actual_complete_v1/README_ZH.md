# 固定字段消费者：实际原件保全与保存整数记录复核

本包记录已经完成的唯一消费者运行 `1a2d42a323e-5600-372d`。本轮只回收原件、核对保存字节和整数记录；没有再次调用 C.score、模型、优化器、原生内核或 H 进程。

## 已确认的完成范围

原始输出为 24 个文件、2,032,198 B。完整 RESULT 为 172,596 B，SHA256 `6afce08fa1c4c3f644559c1078a73d573e9798abd9a241f562d4b525a4f7ebc3`。外部原始记录确认 succeeded、exit 0、输出 complete/durable、terminal publication confirmed，未超时。内部 owner 记录一个 child，已 WNOWAIT 观察并 reap。

完整私包为 `Fixed_Field_Consumer_Complete_Actual_v1.private.zip`：904,624 B，SHA256 `fdcc63cf9451b59bb41e9db7336e997dd8c3c0063089c7cc899055f30ba899b8`，156 个成员。包含 24 原输出、Root 原观察和意图、5 个原控制文件、774,192 B 原 ENV、固定版本分块/接收回执、Root 首读 RESULT 前缀及两补块。归档前后全部来源字节相同，所有 ZIP CRC 和成员字节比较通过。Library v0 保存成功，原本地文件的 Library ID/version xattrs 已实读核对。公开文件不携带原 capability URI 或 nonce；它们保留在私包。

原科学源码仍绑定既有不可变树 `6b858c1481cd27520bc3060c6df3aa58f72cc387`，source freeze SHA256 `874d1f15a072d21e07568f92303e430154b20b7f792cc547d698b14f8bc25dfe`。本包没有重新复制完整运行时二进制；保全的是原 ENV/runtime admission 和运行前后记录。

## 保存整数记录的独立核对

从保存的 action、label、payoff JSONL 逐项验证了 5,632 个 payoff 相等式，核对 8 个 TRAIN 方法总计与 80 个 family-method 总计均等于 RESULT，并确认 64 个镜像 flow 分成 32 个 seed pair，每对恰有 mirror ±1。未重新计算任何 F64 点积或 score，未另取历史参考数组。原报告的 1,920 次历史 score bit-parity、708 个保护动作检查及更多细分统计仍作为 producer 原记录保存；本次不把它们改称全套独立数值重算。

两种 representation 的 TRAIN 全体计数相同：

| 字段 | 正确数 / 384 |
|---|---:|
| parent | 324 |
| nonnegative_residual（当前） | 346 |
| fixed_recovered | 346 |
| mixed_sign_control | 348 |

原始主设计 ORIGINAL_JOINT 的已暴露诊断：

| 族 | parent | 当前 | fixed_recovered | mixed-sign |
|---|---:|---:|---:|---:|
| high-hazard | 24/32 | 22/32 | 22/32 | 24/32 |
| IID | 20/32 | 22/32 | 22/32 | 22/32 |

两种 representation 都给出上述主设计计数。每族只有 16 个独立 seed pair，32 个 flow 是镜像相关的。恢复字段相对当前字段没有分类动作改变；该结果不是新质量改进。384 行仍是 TRAIN，64 flow 已暴露，不能称 fresh holdout。原分数没有概率校准，本任务没有计算 Brier/NLL、ACT/ESCALATE、金融收益或 NDU，也没有生产采用。

## 保全历史与边界

首次本地打包源追加遇到共享盘 ENOSPC，留下一个 4,096 B 未执行截断草稿；原草稿已纳入私包。连接恢复后 tmpfs 丢失，但 24 原输出仍在持久目录。原 ENV 从已有本地 admission ZIP 的 `original/ENVIRONMENT.json` 恢复，SHA256 完全相同，没有重读远端块。三次本地接收命令曾返回 session ID，均以原 session 取得 exit 0；没有重启接收命令或重取对应块。此前单独 admission ZIP 的上传仍保留原不确定结果，本轮没有重试它。

原输出清单与 SHA 见 ORIGINAL_OUTPUT_MANIFEST；安全结果投影见 SAVED_OUTPUT_SUMMARY；归档终态见 CUSTODY_TERMINAL.public。pack_complete_custody.py 是新保全源，已在唯一执行前存为不可变 Git blob；其有限整数检查仅消费保存文件。
