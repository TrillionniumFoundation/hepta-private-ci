# Fixed-C 305 保存汇总的独立只读复核

结论：原汇总完整覆盖305，全部已审计且候选均记录 OPTIMAL，但逐根冻结研究门失败。**sign-proof false 不代表 IID/OOD 算术平均收益为负**：8 个保存的 IID/OOD×law×E6/R3 平均根收益全部为精确正数。原 source RESULT 965992 B，SHA `e218675191339e20c990476a74c2396ba7a0c69fc182dcc729d5a223c6f4e6ad` 已按原字复核。本审阅没有导入科学模块、读取实际图、重跑 Actor/LP/DP/provider，或重算跨世界精确和。

## 门的含义

`gate_without_aggregate_denominators` 在全逐根非回退成立时，用“全项非负且至少一项为正”等价判定某 split 的正均值。保存的 `positive_mean_proved=false` 是该充分推断前提失败，并不是负均值证明。本次全逐根非回退本身为 false，因此冻结整体门确实失败；8 个可用精确正均值不能修复这个失败。

| 原保存分组 | 世界数 | learned root gate | independent root gate |
|---|---:|---:|---:|
| all | 305 | 239 | 235 |
| group:development177 | 177 | 141 | 140 |
| group:new_confirmation64 | 64 | 47 | 44 |
| group:previous_validation64 | 64 | 51 | 51 |
| split:iid | 136 | 103 | 104 |
| split:old | 1 | 0 | 0 |
| split:ood | 136 | 108 | 105 |
| split:train | 16 | 15 | 14 |
| split:validation | 16 | 13 | 12 |

这些是原分组名称，本次读取不是新增世界或新的未见验证；总来源是1批原Colab16世界加19批真实本地进程289世界，不能称全部正式Colab结果。

## 8 个原保存的精确正均值

下表为原 exact 字符串的16位十进制显示近似；符号直接核原字符串，门不使用近似。

| split | law | baseline | mean root gain（显示近似） |
|---|---|---|---:|
| iid | learned | e6 | 0.02509832954796264 |
| iid | learned | r3 | 0.05215588965922901 |
| iid | independent | e6 | 0.02456660495629644 |
| iid | independent | r3 | 0.05121846458543918 |
| ood | learned | e6 | 0.05271239436295996 |
| ood | learned | r3 | 0.06394725381709476 |
| ood | independent | e6 | 0.05597568420786311 |
| ood | independent | r3 | 0.06779052752425014 |

## 66 个 own-law 失败的严格解释

learned/own 239通过，所以66失败。相对E6和R3的CVaR worse counts都为0；因此在原root gate定义下，这66个全部属于至少一个基准的**均值回退**，不是风险超约束或候选不存在。E6负根65、R3负根57，按并集66可推出两者都负56、只对E6负9、只对R3负1。该推导仅用保存计数和固定门定义，没有重新读图或选择坏case。

若原 finite-eta 覆盖与各候选全族最优性确经原witness验证，那么这些世界中，当前固定C信息策略、相同终端控制族与相同own风险上限下的最大均值仍低于至少一个baseline；可据此排除这个受限族同时通过该世界的两基准均值门。**单凭本汇总中的OPTIMAL标签不能独立替代完整eta/dual覆盖证明**；该源码与witness闭包由neuron线程另核。更不能推广到改Continuation策略、改变观测/表示、不同风险合同、实际147/196参数族或真实交易模型不可能。

independent root gate为235，失败70；它相对E6/R3各有11个CVaR变差根，不能只由均值负根计数重建风险与均值失败的交集。与C相比，两law都0正/108负/197零，并且108个CVaR改善、0变差；这清楚体现本族以部分均值换风险的已保存结果，不是普遍能力提升。

## 精确统计与unsupported

原17项 `aggregate_accumulator_bit_cap` unsupported 全保留。它们是跨世界可选分数和的固定位帽拒绝，不是per-root值丢失，不是NaN，也不构成通过门。全305的部分平均收益和 pooled price不支持，不能补成0或从其他组近似拼装“精确”结论。原all-root common price ceiling已保存为负的配置，在零增量价即有负根；对该既定候选加非负额外成本不能消掉负根。不推断未知物理成本或新的全局NDU数值。

保存work counts为Actor0、Bellman-maxDP0、新eta搜索0、新world0，610 history forwards、1220 history policy audits、1044 saved eta witness checks、305 sealed candidate JSON decodes。这些是实际305事件的原计数；本复核没有产生这些调用。per-world CVaR的算术平均仍不等于pooled混合分布CVaR。

## 额外投影失败原样留存

为从ROG取得小摘要，唯一只读H `1a29c35a658-d253-7f56` 在预写stdout64KiB门失败，durable exit1、stdout0、stderr144 B。原源4725 B SHA `857475f1925bc2a097c2fcd3620b68a21839ee03d5ed8fc7f05a4f426ff8d51c`、协议、请求和终态都保留；没有重跑该H。其2CPU/4guard/8supervisor只是限额，失败前未输出CPU快照，不能冒称已测实际CPU消耗。

随后仅使用neuron已回收的同SHA本地原字做本说明和精简字段投影；没有重新下载、重新执行原投影程序、扩大原输出门或改变原305记录。`CONCISE_SAVED_FIELDS.json` 保留所有分组的三baseline计数、统计状态/来源hash与显示近似，显示近似不参与任何研究门。
