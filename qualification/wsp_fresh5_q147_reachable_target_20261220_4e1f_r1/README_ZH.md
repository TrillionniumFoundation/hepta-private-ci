# 固定可达路径的 Q147 编辑：保留原失败，同点严格验收通过

唯一候选 `939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff` 在原 F64 Actor 和 exact 价值评价下通过了全部 12 项接受门。49 个已曝光模拟世界、原两套 law、41,184 个 state-law 值相对 576 全部不下降，其中 560 个提高；98 个 world-law 根值中 6 个提高、92 个相同。固定 Fresh5 world1 的两套 law 根值增益约为 independent **0.1242167164**、learned **0.1317238995**。

这项结果使用已曝光世界构造后再验收。它不构成 fresh OOS、真实 Trader 盈利、统一连续 law 保护或生产部署。首次构造事件仍为 `accepted=false`；成功属于完全相同候选的独立验收事件。

## 1. 具体改变与可达路径

原 alias 必要检查事先固定 rank2、world1、state86 的 READ 动作，并保留路径 `0→4→12→37→86`，四步均 WAIT。对 exact H49+legal mask 组，使用已存共同 safe 集及确定性 witness；target/path 五个 key 覆盖普通 witness 规则。只允许 Q147 改变。R3 的 Belief49、上游 W1/b1、既有 representation deletion 和其他 artifact 字段固定。

唯一 LP 保留 parent 半径4/F32内接盒、原19,959比较与16,404信赖约束，加入新充分线性比较。目标是靠近 R3 的参数 L∞ 代理，不是全局 NDU 最优值。固定 witness 是充分内近似；即使失败也不能推出全 Q147 不可行。

## 2. 两条终态分别保留

| 事件 | 实际工作 | 科学终态 |
| --- | --- | --- |
| 原固定目标构造 | 1 LP、1,376迭代、1完整候选、147个 RN-even F32 转换；原36,364和新10,322项 exact 检查通过；0 Actor / 0 DP | `accepted=false`。source pin 多传 locator，在 Actor 前被拒绝 |
| 独立同点验收 | 0 LP、0 RN、0新参数、0新exact；1原Actor、20,592次predict；98次candidate exact DP、41,184次更新 | `accepted=true`。全部门及末尾源/输入/runtime绑定完成 |

接口修复仅一行：向原加载器传每个源文件的 `{bytes,sha256}`。原源码、候选和科学门不变。既存4,448个 witness、10,322条比较只恢复成员/safe/forced元数据，没有重新选择或编译。11个人工接口回归通过，原16个人工数学资格继续按原身份保留。

原 LP 浮点返回有25条极小负 tightened slack，最低约−1.43e−15，在原2^-42数值准入容差内；不把它当 exact 证明。已存储点随后通过两套无负残差 exact 门。原 `reference_objective_not_exceeded_exact=false` 也保留；参考范数上限在首次构造前已明确移出接受门，不声称全部范数下降。

## 3. 全部基线的正、零、负结果

表中符号按 candidate − baseline 的 exact 有理数计。每世界两套 law 不是两个独立样本。旧33中的 train/validation 只是历史名字，均已用于设计。

| 范围 | 基线 | state-law 正／等／负 | world-law 根 正／等／负 |
| --- | --- | --- | --- |
| 全部49 | 576 | 560 / 40,624 / 0 | 6 / 92 / 0 |
| 全部49 | R3 | 592 / 40,592 / 0 | 8 / 90 / 0 |
| 全部49 | parent | 1,490 / 39,566 / 128 | 32 / 66 / 0 |
| 旧33 | 576 | 366 / 26,538 / 0 | 2 / 64 / 0 |
| 旧33 | R3 | 386 / 26,518 / 0 | 4 / 62 / 0 |
| 旧33 | parent | 960 / 25,944 / 0 | 20 / 46 / 0 |
| 已曝光16 | 576 | 194 / 14,086 / 0 | 4 / 28 / 0 |
| 已曝光16 | R3 | 206 / 14,074 / 0 | 4 / 28 / 0 |
| 已曝光16 | parent | 530 / 13,622 / 128 | 12 / 20 / 0 |

对旧 F64 326b 的统计与对576相同，对reference与对R3相同；这是本次具体保存结果，不能推广到其他世界。相对576改变175个动作（旧111、新64），相对R3改变186个动作（旧118、新68）。

旧选定 root/law 对R3仍严格增加约0.0125；新 world1 两 law 对R3/576均严格改善，且实际根值差恰等于此前保存的正概率路径条件下界。没有把一般多动作优势抵消问题概括为不存在。

新16的分层负例和零收益同样保留：IID每套law对576各有87个正state、2个正root；OOD每套law各有10个正state，但8个root全部不变。相对parent仍有128个负state-law（IID14、OOD114）。因此不能把R3/576安全写成parent全状态安全。原旧33 reference硬门通过；新16对reference完整报告并实测不下降，但未倒写首次协议的接受条件。

## 4. 原执行图、身份与成本

12份原Actor源码逐字核验。Belief/logit/mass/bank与STOP/两个终端q共967,824个F64词比较零变化。先完成全部结构与动作门，再验证98套保存law和82,368个R3/576 Bellman等式代入，最后执行候选DP。没有baseline DP、occupancy DP、新world、新seed或网络反向训练。

Q147只是在原事件存成F32可表示数，验收仍使用原F64 Actor。Belief和上游没有转换成全F32网络。代码／输入身份和实际Actor／exact值门均已检查，不能互相替代。

| 独立事件区间 | 完整child CPU(s) | owner至reaped exit wall(s) |
| --- | ---: | ---: |
| 原失败构造 | 33.970952 | 34.765419991 |
| 独立同点验收 | 15.372276 | 15.652134925 |
| 两区间之和 | 49.343228 | 50.417554916 |

child CPU来自owner收回的user+system计数，owner自身CPU另存。区间和不含准备、Library、审阅及事件间等待，不冒充全项目耗时。验收启动前可选 `/usr/bin/time` 缺失产生shell exit127，owner/worker均未启动；实际核marker不存在后直接启动已批准owner一次。该0科学调用工程失败保留；没有虚构外层测时结果。

## 5. 文件与范围

- `AGGREGATE_RESULT_PUBLIC.json` 包含全部分层和基线聚合、exact差、最小值、接受门、输出一致性及调用计数。
- `COST_ACCOUNTING_PUBLIC.json` 分开保存原失败、独立成功和累计成本。
- `MATHEMATICAL_CONTRACT_R2_ZH.md` 为首次构造前数学合同。
- `INDEPENDENT_VALIDATION_METHOD_ZH.md` 和 `MINIMAL_LOADER_INTERFACE.diff` 定义同点验收范围和唯一接口差异。
- `PRIOR_FAILED_*` 保留原失败公开报告原文。
- `source/original_attempt`、`source/validation`、`source/upstream` 为固定源逐字副本，`PUBLIC_MANIFEST.json`记录公开身份。
- 完整私包包含候选、H、raw laws、49世界、原Actor输出、逐状态exact值、两套exact回执、失败、release与完整源/输入/runtime清单。数组和标签不进入公开仓库。

本事件没有更改生产模型、交易状态或原生owner artifact。连续θ混合法验证需要另行冻结数学语义、输入与预算；两个端点成功不能代替全区间结论。没有在本次验收后再调参、换目标或扩预算。
