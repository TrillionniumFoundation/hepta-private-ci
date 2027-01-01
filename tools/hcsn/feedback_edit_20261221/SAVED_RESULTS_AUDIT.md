# v4 保存结果独立审计

一致性核验通过：14,394 项检查，0 个意外不一致。本轮只读取已保存的数组、checkpoint、源码和执行记录，没有再次运行模型、训练、回归、编译器或 owner。

**四个负因子都通过 fit 选择规则；选中的 −1 使 development 指标退步。** 一致性通过和 fit 接受，不等于整体任务质量改善。

## 真实任务结果

原始 fit 基线复用父归档的256例保存预测，CE 0.8309538351994306，195正确。它不是 v4 新跑的基线。

| 因子 τ | 独立重算 fit CE | 相对原始 CE 降低 | 正确数 / 256 | 原规则 |
| ---: | ---: | ---: | ---: | --- |
| -1 | 0.8307883245565142 | 0.000165510643 | 195 | 通过 |
| -0.5 | 0.8308599032431843 | 0.000093931956 | 195 | 通过 |
| -0.25 | 0.8309040680913740 | 0.000049767108 | 195 | 通过 |
| -0.125 | 0.8309282504799476 | 0.000025584719 | 195 | 通过 |

按冻结规则选择 τ = −1，最终 checkpoint 逐字节等于 probe_0。所有候选 fit 正确数都为195，改善仅体现在 CE。最终1495例 development 只评估一次：

| 指标 | 父归档原始 raw | v4 最终 | 改变 |
| --- | ---: | ---: | ---: |
| CE | 0.8831986418328498 | 0.8836217731406164 | +0.000423131308 |
| 正确数 | 1135 | 1133 | -2 |
| Accuracy | 0.759197324415 | 0.757859531773 | -0.001337792642 |

development 有 7 个预测变化：正确变错误 4 个，错误变正确 2 个；全部变化样本编号留在 JSON。这1495例已经曝光，不能称独立 test。本次选择未使用 development 指标，官方 test 未读取。

结果支持继承方向上的局部 fit CE 改善，不支持整体任务质量提升或训练加速。继承方向生成阶段使用过解析输出 CE 信息，完整方法并非全流程无导数。

## 身份、复用和参数路径

结果 ZIP 为 1,525,931 字节，SHA256：

c3790a2486cf44fe75feb8bacf1beb2d21b905d2ecb3f900777c803459a26897

全部 99 个归档成员与冻结 execution 文件逐字节一致。结果 ZIP 明示省略可恢复的 worker、5999 fit 输入和完整 v3 ZIP；这些均在22成员的 INPUTS.zip 中核对，未把结果 ZIP 误称全部输入自包含。输入 ZIP SHA256：44a44accad365e8afa0b9e6776ccc315ab697c06fbef54a98f1db837afba90dd。

父 ZIP 为 f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73。12个单独 pin 成员、17个实际使用的父快照成员、raw166参数、candidate3系数及 fit 索引/标签均核实。原始 raw 与已观察的 +1 各256行 logits、固定头关系、CE和正确数重新计算。二者均无新增 forward。

worker 与原 v3 execution 保留的二进制逐字节一致，SHA256为 0da3cf15ee72baf9d3dbc1d620ea530c30fa2dc72a3288dce1d35f2c00a14675。父 ZIP 本身未包含该编译产物；其哈希由父 input receipt 封存。provenance 中原 compile/input receipts 与父归档完全相同；当前源码符合已封存身份，无新编译。审计脚本首次误把父二进制当成 ZIP 成员，遇缺项即停止；随后更正为上述真实来源，未改变任何科学输入/输出。

四候选都从原始 raw 出发，保存的系数表满足 c_raw + τD，gain有限并满足原下界。四个候选和最终 checkpoint 均恰好改变32个允许坐标，134冻结参数及其中90个head参数逐位不变；softplus系数映射也按保存值核对。没有新回归、目标构造、正因子或隐藏追加点。

## 完整查询总账

10次调用依次为四组 patch/features，再 inspect/evaluate。ledger、单独receipt、stdout和摘要全部一致；exit0、计数已知、stderr为空。features仅读取四个候选，唯一evaluate在选择后。

| 新工作 | 数量 |
| --- | ---: |
| patch | 4 |
| fit forward | 1024 |
| 最终 development forward | 1495 |
| omitted-trace forward 总数 | 2519 |
| retained forward、forced step/law/phase、reachability | 全部0 |
| 新 body BP/JVP/VJP、回归 | 全部0 |

四份新fit共1024行、最终1495行development、父原始1495行development及父两份256行fit保存数据均逐行检查，合计4526行。人口律、时序轨迹与mass内部量未重放；native内部摘要不冒充独立模型复现。

## 时间与父成本

| 时间项 | 秒 |
| --- | ---: |
| v4 进程 wall | 16.409220390000 |
| v4 进程 CPU | 8.345582000000 |
| owner 含主结果写入 | 15.642759900000 |
| 10次worker owner wall合计 | 13.065219532000 |
| owner至选择完成 | 9.279454271000 |
| 最终development owner | 6.353873150000 |
| executor至最终receipt/archive前 | 16.732749716000 |
| archive wall | 2.932387250000 |
| executor含归档 | 19.671796413000 |

这些是嵌套时钟，不相加。executor观察的children_max_rss_kib为 31564，不是独立训练峰值资格测试。

父三次v3尝试的已知phase wall为 20.556275356999 秒，CPU为 33.859486000000 秒。v2 inverse/baseline和两次父失败引用完整保留。第二次失败原EXECUTION.json确实截断；原字节未修复，只核完整phases数组和recovery记录。该次完整recovery/archive耗时及从头累计elapsed仍为未知，不按0处理。复用方向与预测的生成成本没有消失。

该执行使用当前workspace CPU及封存worker，没有远端训练或新编译。缺少匹配墙钟或time-to-quality对照，且development退步，不能声称提速或质量资格通过。production_activation仍为false。详细来源、候选差异、预测变化、完整文件索引及成本见同目录SAVED_RESULTS_AUDIT.json。
