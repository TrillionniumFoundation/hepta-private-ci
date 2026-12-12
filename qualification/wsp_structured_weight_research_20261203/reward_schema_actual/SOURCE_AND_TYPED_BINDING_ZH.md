# 真实成交奖励的只读契约与最小类型适配

本方案尚未读取当前奖励 episode。它先固定一次低成本观察的范围，再根据真实原件判断可证明的经济绑定。已完成的 NDU Rust pathcrate 测试验证了库接入与原证书轨迹；它没有为这些金融记录授予模型身份或交易权限。

## 1. 原源已经确定的数据链

actual ACT08082 job 所绑定的 `resident_rewards.py` 从原 OMS JSONL、会计 period 和原行为归因 exports 构造奖励。每个 episode 使用实际成交的数量、方向、价格、报告为 USD 的佣金，持仓回到零时才关闭。费用不全、费用冲突、未确认结算、开仓输入未绑定或行为主体不一致，会阻止学习信用。记录仍保留实际经济观察；负收益不因未归因而被隐藏。

`resident.py::sync_rewards` 在 SQLite 事务中保存 `rewards`、`execution_rewards` 和两个 active ID 集合，再发布 `control/rewards-status.json`；每个执行奖励另有 `control/execution-rewards/<reward_id>.json` 不可变副本。`write_status` 的 historical counter 来自 `SELECT count(*) FROM rewards`，5/2 则来自 active ID 集合长度。历史累计表行数不等于同一当前策略的样本数。

本次采用已保存 JSON 原件，**不打开 `scheduler.sqlite`，不执行上述 SQL，不接触其 WAL/SHM，也不调用 reward producer**。因此既有 460 只能保持为调度器报告的历史 counter；新的独立核验针对一次完整当前 rewards-status 及其全部逐条副本。

## 2. 一次读取的确切范围

固定读取 status、rewards-status、period 三个路径，再根据同一个 rewards-status 中的全部 reward ID 读取最多 16 个逐条副本。上限为 5 MiB 原始数据、10 CPU 秒、30 墙钟秒；不因读取失败或数量变化换一次快照。旧观察的 5/2/460 是背景，不是接受新数据的筛选门。

每个文件使用只读、禁止最终符号链接的文件描述符，并检查路径/描述符的版本元组。每份实际 raw bytes 和 SHA 都保存。完成后再次检查每个原路径的独立版本；这仍不构成跨文件原子快照。控制状态与奖励快照的同步时刻不相等时，只报告两个时点，不能将其主动拼成一个数据库事务。原件可能在检查之后变化；结果只描述本次读取的版本。

`COMPLETE_READONLY_OBSERVATION` 仅表示按预算完整观察并保存。内部算术一致性、原件末尾版本稳定性、上游来源验证分别列字段，不因完成读取而自动为真。失败记录保留已读前缀、原退出码和成本；没有自动扩大上限或第二次读取。

## 3. 可以独立核对什么

奖励 ID 使用原 `integrity.py` 的规范 JSON：排序键、紧凑分隔符、禁止 NaN，并保留默认 ASCII 转义。episode ID 使用原 period/instrument/有序 commands 表达式。必须同时核 reward-status 的可学习数组是所有执行奖励的逐字内容子集，且恰等于记录中声明 eligible 的集合。

数量、价格、佣金以保存标量的精确有理数含义重算。字符串 decimal 不经过 float；原数字若是 F64，则按该存储数的精确二进制值解释。这样可核持仓归零、逐笔现金、佣金与净额。如果原 Decimal 有限精度运算与这些精确表达式不一致，必须明确报告差异，不能四舍五入掩盖。佣金不全时不补造净额。亏损、未绑定和未结算的记录全部保留。

这些等式只能证明保存的证据内部相容。复制过来的 settled 标志不构成再次结算证明，source_prefix 的哈希字符串不等于本轮重新核过该前缀，behavior_model_id 也不单独证明 Laya ACT 曾发出该开仓行为。本轮不读原 request prefix，所以不会越过这一界限。

## 4. 到 NDU typed profile 的最小适配

第一步适配对象应是 `ObservedClosedExecutionMoney`，至少含 period 身份、instrument、currency、quantity scope、原 reward/episode/execution/command ID、精确 gross/fee/net、证据版本和排除费用。它只表达已经观察到的一段闭合成交会计记录。

输入/行为绑定须另设级别：`ProducerClaimedBinding` 保存原声明，`VerifiedOriginalRequestBinding` 要求之后独立核过原请求前缀、唯一 request、prompt/hash/行为模型及命令链。本轮最多获得前者。两者都不能自动成为 `OnPolicyActEffect`；该级别还需 ACT 建议到实际执行的因果链、替代动作的识别条件与相应实验设计。不能让一个含义不明的 `reward: f64` 绕过这些区别。

现有 Rust 证书的模型身份继续为 `Unbound` 或明确的调用者所给身份，不能由奖励金额重算升级。原十进制货币也不能无声当作 Q32：分母通常不是 2 的幂。若未来要消费 Q32，必须独立声明币种/缩放和向外取整区间，并将量化误差传播到价值门；或者另用精确有理数 profile。旧 F64 图、Q32 证书和真实 USD 三者当前没有自动等价关系。

## 5. 能识别的量与仍缺的量

原件若通过内部核验，可得到这组实际闭合成交的 gross、实际报告佣金、net，以及记录存在的时间字段。它不包含融资、税和未报告费用。它允许检查是否有同一行为策略、同一数量/币种范围及原输入身份，不能据此估计从未执行的 ACT、ESCALATE、WAIT 的反事实收益。

ACT40 的目标仍是冻结父答案的正确性；外部策略的交易 episode 不是这 40 个二元标签的自然延伸。只有原始输入/请求/prompt 与行为身份的独立精确 join 才能讨论二者是否对应，即使 join 成功也不代表当前 ACT 对交易收益具有因果作用。本轮不偷连 ID，也不生成伪经济标签。

`financial_value_data.py` 给出的实际另一路是 EUR.USD、25,000 数量、同一行为模型/producer 的净 USD 标签，除以 100 供冻结 Laya 的独立 768→1 readout。`financial_value_train.py` 的 16 步 SGD 不更新 ACT/scorer，且明确不是 policy gradient、不是未来效果验证。本轮不执行这条训练路径，也不将其历史工程记录当作 ACT 端到端收益。

完整 NDU 控制还需要动作到后续状态/时刻的转移 law、continuation、观察/计算/执行成本、reset 的操作含义、合法动作与干预范围。flat-to-flat 会计边界仅说明这段持仓关闭，不能推出 Hepta Neuron 内部 renewal/reset 或市场其他状态也重置。当前只有实际发生的部分轨迹，不能填补整张反事实价值图。

## 6. 下一步只由本次证据决定绑定缺口

完成此一次读取后，输出逐字段绑定矩阵：内部算术、原始请求、外部行为身份、时间语义、ACT40 join、NDU law/成本分别是 verified、producer-claimed 或 unavailable。后续最小 adapter 可以先对第一类提供纯证据解析 API，其余层保持显式未绑定；不增加模型执行、优化器、交易或 canonical owner 能力。

所有原始金额、行为和执行记录仅保存于完整私有证据。发布子集只含源代码、schema、计数、哈希和这些适用边界。
