# 在线账本唯一正式运行审阅

源码提交 6f2d4f50121334659dd5a2ebfbc78f61d3e0fe7c、清单 SHA 5cde80c1a5fad68c0d3720d6fea5db8ebf58aa390eda36c5b31365558218ec3e 发布后按协议执行一次。权威终态 exit 0、无超时、无重试。冻结源与门未改。

**300/300 检查通过，8 组、19 个真实 spawn 子进程。** 八个预定 os._exit(71) 均实际触达并留 marker；没有删掉失败或重跑。模型、训练、新真实面板读取全为零。

| 组 | 结果 |
|---|---|
| 风险预占竞争 | B=1，两项各3/5同时登记，仅一项取得额度 |
| η预占竞争 | Eta=1/10，两项各3/50，仅一项获准；取消不退款 |
| bank CAS | 两项各2/5预占，一个提交、另一个stale；active=2/5，reserved=4/5，重新登记不能重复花余额 |
| 同operation并发 | 两次登记/两次完成仅一次收费、一个successor和同一回执；改计划/评估身份拒绝 |
| 精确额度与身份 | 1/10+1/5精确占满3/10；额外10^-100风险或η仍拒绝；六类身份、bank/support及有理格式通过 |
| 失败与批次 | 失败评估、坏载荷、abort不退预算；延迟commit被栅栏阻止；两cell批次一次完整提交 |
| 八个崩溃边界 | 未提交事务完整撤销，先前预占保留；确认丢失后查询同一ID/hash，无盲重放 |
| 并发读者 | 未提交时完整旧bank，提交后完整新bank，旧revision不可变 |

独立 Fraction 求和、规范 JSON 摘要和完整状态转储检查预算、连续 reservation revision、committed 子集、snapshot链、计划/回执及payload摘要；integrity_check和foreign_key_check通过。STATE_DUMPS保留失败终态及全部合成计划。

程序wall 1.204122508秒，parent CPU 0.089292505秒，已回收child CPU 0.995525秒。wall在末尾JSON/状态转储写出前取样；执行回执另覆盖监管。此数据不是网络训练性能。

RESULTS.json 47567B，SHA 503541b2835181888acbb9a5d70b566a4ff7aace6c51024c12716d3073839ca4；STATE_DUMPS.json 247984B，SHA bbdd48223054e78f00cdd03f84205db2d80a285870c604bc236bf7f0bd2df427；原PUBLIC_ARTIFACTS SHA 3c632d7f4fe9323474e74ba2ed4fcbea60e1e051481be88d88f2f3e15cca91a2。EXECUTION.json为脱敏权威回执，私有原件和数据库另存。

只闭合合成单主机提交一致性。passed布尔、assessment SHA与300项检查都不证明外部风险评估正确；条件有效性、未偷看数据、实际μ/class/backbone对应关系仍是前提。CONTRACT_SCOPE_ADDENDUM_ZH.md明确γ130须连接原模型的finite F32 hidden/center域，不能扩展到任意F64 hidden；原冻结文稿及实验保留。生产owner/adopter桥接、分布式共识、真实多owner学习、广覆盖效用和训练提速仍未闭合。
