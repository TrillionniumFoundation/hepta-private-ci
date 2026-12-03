# 一次真实奖励原件检查：完整观察，未获得 ACT 因果信用

唯一 pocket4 只读检查完成，原进程 exit 0。完整计算成本 0.047989 CPU 秒、0.042992 墙钟秒；另有 0.013651 CPU 秒的源码准备。实际读取 69,665 字节、8 个文件，没有打开 SQLite、WAL、OMS、请求前缀，没有模型/训练/交易调用。

保存的 5 个闭合 episode 全部是 BTC.USD，共 32 笔 executions。5 个原 reward/episode ID、全部保存金额的精确有理数重算、flat-to-flat、全部不可变副本与可学习子集都通过。本次两个状态文件声明相同 reward_sync 时刻，5/2 计数相符；每份文件读前后及结束时的独立版本稳定，但这仍不是跨文件原子快照。

其中 3 个 episode 因原开仓输入未绑定而没有模型学习信用；另外 2 个保存了 request/input/forecast/behavior/producer-prefix 声明，并指向同一个声明的行为模型。本轮没有重读原前缀或重新核结算，因此只保留 producer-claimed 等级。

EUR.USD 的组件明确记录 ledger_complete=false，原因是 SUBMITTED_COMMAND_WITHOUT_FILL_OR_ZERO_FILL_PROOF。原 financial_value_data.py 的货币 readout 仍限定 EUR.USD、25,000 数量与 USD，因此当前 2 个 eligible BTC episode 不能直接填入该原训练 profile。此处没有据结果扩大符号或数量范围。

全部保存的执行对象只含 command_id、commission、commission_currency、cumulative_quantity、execution_id、order_id、price、quantity、side，没有事件时间。快照 at_ms 是观察时刻，不能充当 holding_time 或 episode 开闭时刻。融资、税与未报告非执行费用也未计入。历史 460 保持为调度器 counter，不是本轮独立 SQL COUNT，更不代表 460 个当前 Laya 策略样本。

所以这次闭合了当前会计原件的内部一致性与实际 schema，却仍没有 ACT40 输入 join、完整行为因果链、替代动作收益或 NDU continuation/reset law。最小适配只能输出 ObservedClosedExecutionMoney 和 ProducerClaimedBinding，不能给模型提升/交易权限。所有原金额、行为 ID、执行列表仅保留在完整私有包；本目录只发布代码、schema、聚合缺口与 SHA。

PROTOCOL_FROZEN 与 SOURCE_AND_TYPED_BINDING 是执行前原字冻结文稿，其中“尚未读取”指冻结时刻。此次实际状态以 RESULT、FINAL_STDOUT 和 SAFE_SUMMARY 为准。传输中曾有两次 SSH 255，均只对原 job/同版本输出恢复读取，没有科学重跑。
