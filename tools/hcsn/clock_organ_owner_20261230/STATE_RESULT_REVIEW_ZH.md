# 持久组合器完整状态：独立事后复核

## 1. 结论与绑定

**已归档的连续执行、三段恢复及故障恢复链在完整状态和回执范围内通过独立复核。** 这是对唯一正式运行原始记录的核对，不是第二次模型实验。独立脚本只使用 Python 标准库：新 owner 导入、Stem 前向、新样本均为零；没有修改冻结实现、协议或原始结果。

正式协议提交：`221562eb2de129fc513cae91e96b9c840f1ee4aa`。

| 文件 | SHA256 |
|---|---|
| 原始 QUALIFICATION.json | bf70e86ae044723e1ee80fb3903d8c49cc6734bd9abb882b534eefe42ad189ea |
| 原始 DIRECT_REFERENCE.json | 1e7f3554b5f8405f96002aea74ac667e0d2dbc56329abbb1d5a95d21c75d9780 |
| 独立 state_result_review.py | 8b906d5f708ddc4fe52bf0cd856dfb33da07857fdf09e202165c4d3ccc1f1190 |
| 独立 STATE_RESULT_REVIEW.json | 69dc549dde64d917ca6cd26c1f457331d8edfbab16d48fa91347c9e533798f50 |

原始目录是 `/dev/shm/hepta-hcsn-127ab2eff1ed/hcsn-clock-owner-first-run`。正式收据记录 Python 3.12.16、NumPy 2.3.5、SQLite 3.55.0、x86_64；两个 core 的 runtime_id 均为 `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0`。身份字段与直接参考、各完整 checkpoint、保存回执及数据库 metadata 交叉核对。源码发布与 116 次物理调用的独立执行账由另一事后审阅负责，本报告不重复运行或扩大该试验。

## 2. 实际读取及比较范围

结构化读取了 29 个 JSON、JSONL 或数据库文件；对 50 个正式原始文件计算审阅前后摘要，字节保持不变。检查包括 25 个直接参考 payload/checkpoint、19 份子进程 stdout 中实际存在的结果、6 个 SQLite 主库，以及正式/部分检查清单。

完成 19,998 项有限检查，其中 1,595 次为无数值容差的规范 JSON 比较。47 份完整 checkpoint 实例包括 25 份直接参考、16 份成功子进程结果快照和 6 个数据库最终状态；其中有重复前沿，不应当成 47 条独立任务轨迹。阶段实例为 PENDING 16、READY 23、CLOSED 8。直接参考自身是 12 次 forecast、12 次 observe 和 1 次 query。

完整比较覆盖两 core 的 b/ready/theta、cursor/time/receipt、margins、EWMA/decays、两 gate 的对数权重及累计损失、12 个 HMM 的固定候选顺序、log_odds、对数权重与累计损失、last/total、observations、closed、pending 和顶层 12 方法累计损失。并非仅比较最终分类、某个 margin 或聚合分数。

## 3. 连续、分段和故障恢复的完整一致性

| 路径 | 可独立读取的完整证据 | 结果 |
|---|---|---|
| 连续 owner | 25 个完整回执、最终完整 checkpoint、25 条数据库事件 | 全部 payload 等于直接参考；每条事件的 state SHA 对应同序号完整参考 checkpoint |
| 三个新进程 | `[0,4)`、`[4,9)`、`[9,12)` 的回执及各段结束快照 | 拼接的 25 个回执等于连续 owner；中间 n=4、n=9 和最终状态均完整相等 |
| 故障恢复链 | 前缀、已提交 forecast、重试 observe、已提交但回执丢失后的重取、尾部及 query 重取 | 重组的 25 个完整回执等于连续 owner；已存恢复快照及最后数据库状态相等 |
| 输入副本控制 | alias.sqlite 中 n=1 的完整 PENDING 和三条事件 | 等于直接参考对应前沿，保存输入语义未被调用者后改数组替换 |

连续、分段、故障链三库最终均为 revision=25、observations=12、CLOSED、无 pending、两个 core cursor/time=13、committed forward_calls=26；完整最终状态摘要均为：

```text
9a64855a6c687a4a24de84e695b648d30ebf9a8fd34085244265053aecb775c3
```

6 个数据库均以 `mode=ro&immutable=1` 打开，先要求 WAL 不存在或零字节。事件连续性、回执摘要、最后事件 state SHA、session state SHA 和 owner 身份一致。`corrupt.sqlite` 是协议特意保存的 checksum 负例：零摘要确实与内容不符；本审阅按负例确认它，没有把它误报成有效恢复库。race 库的字段与前沿得到检查；竞争调度、胜者输入和物理工作账在另一独立审阅中处理。

## 4. pending、累计损失和 query 的独立算术核对

对 16 份 PENDING 实例，以保存的旧 margin/EWMA、gate log_weights、HMM log_odds 和候选网格独立计算固定概率映射与混合公式。检查全部私有 experts/weights/mixture、HMM prior_log_odds/log_plus/log_minus/mixture_log，以及全部公开概率。没有调用冻结类的 predict、restore 或 step，也没有重算 renewal。

12 个实际 observe 的损失分别由先前保存的概率和实际观测符号重算；顶层累计值按原保存损失累加精确相等。gate 与顶层重复累计值精确一致；HMM log-domain 和 probability-domain 累计路径的最大差为 `1.7763568394002505e-15`。从累计专家损失计算的 HMM 后验与保存值最大差为 `5.329070518200751e-15`。

query 前后，gate/HMM、候选次序、累计损失、last/total 和 observation count 不变；两个 core 与 EWMA 进行原协议规定的零输入 query 更新。最终 payload 的完整 core states 和 online_state 与 checkpoint 一致。这里核对已保存状态及读出关系，不重新执行 query 前向。

标量重算在执行前固定绝对诊断容差 `2e-12`；所有实际误差均不超过 `5.329070518200751e-15`。pending 公开概率最大差为 `1.6653345369377348e-16`，固定 profile 的存储 margin 标量读出检查差为 0。这个容差只用于独立标准库算术与原 NumPy 算术的有限对照；跨进程完整记录比较没有使用该容差，也不据此声称全域 IEEE 误差证明。

## 5. 崩溃窗口中能够与不能独立复读的内容

原 harness 在 forecast 提交后、observe 提交前 SIGKILL 后确实执行了完整 snapshot 比较，正式检查 `pending_restored_without_prefix_forward` 和 `sigkill_rolled_back_event_and_full_state` 均记录为 true。这两次临时 snapshot 的完整正文没有另存成独立文件。

事后可以独立读取直接参考对应的完整 pending、故障前保存的 forecast 回执及 state SHA、故障标记、重试后完整状态和后续所有回执，也能确认提交后回执丢失标记中的 state SHA 等于最终保存的同事件回执。然而，不能把这些关联证据表述成“独立 reviewer 已逐字段复读那两份未归档的临时 snapshot”。即时比较通过与事后可读范围在这里分开记录，不通过追加一次模型实验补造首次运行证据。

正式收据给出 116 次真实 core 返回，其中包括提交前死亡而未进入 committed frontier 的 2 次。最终 checkpoint 的 26 次只是各完整语义链的计数，不覆盖全部测试成本。重放回执的零新增调用须结合原 stdout 遥测与独立调用账解释。

## 6. 原始文件与结论边界

早先第一次 `mode=ro` schema 探查可能产生事后的空 `continuous.sqlite-wal` 和 32,768-byte `continuous.sqlite-shm`。它们是读 SQLite 的辅助文件，不是首次实验产物；脚本明确排除它们，只核对 50 个正式文件，审阅前后这些文件摘要均未变化。此次正式独立脚本使用 immutable 只读方式，没有删除、写入或修补原始数据库。

本结果闭合的是固定版本、固定 runtime、固定机械序列中的完整中途恢复和相关状态一致性。它不证明任意外部构造状态具有真实历史，不验证断电/主机重启持久性、敌手整库回滚、跨平台逐位恢复或无限运行，也不新增语义任务能力、设备权限或持久自编辑采用。完整状态能够恢复，是后续长任务执行所需的一项工程条件；通用 foundation model 或 RSI 仍不能由此推出。

独立复核可用归档后的原始目录重放，仍不运行模型：

```bash
python3 tools/hcsn/clock_organ_owner_20261230/state_result_review.py --raw <RAW_DIRECTORY> --output <NEW_REVIEW_JSON>
```
