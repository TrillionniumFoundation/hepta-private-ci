# 最新主干与跨分支复核

[上一轮](PAIRS.md) · [主干 6676030d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6676030d85cabd2f1ea0a691e264920f0113d78e) · [研究分支 b86cf29a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b86cf29aefc690fa16b4ba7360fdc9ae6735fb30)

2026 年 12 月 26 日美东时间 02:48 获取分支快照。[树核对](tree_followup.json)覆盖 5,905 个分支、5,901 个提交、5,865 个根、96,019 个目录对象和 333,009 个叶标识。九个头变动，无增删。[主干逐对象核对](followup_main.json)覆盖全部 19,906 个文件路径，按路径计 332,974,407 字节，去重后 19,062 个文件对象、327,620,033 字节。对每个对象验证内容标识。197 个变动路径均在 [WSP](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6676030d85cabd2f1ea0a691e264920f0113d78e/research/wsp_continuation_20261225_3b67)，新增 195 个，修改 2 个。Rust 路径仍为 6,970 个。HIA 文件从 25 个增至 29 个，涉及三偏置距离、修补、合格距离与停止阈值。两个距离文件使用相同入口名，不能据文件数推断新模型数量。

[原筛选条件](followup_sources.json)下，对各头[完整重读](followup_read.json)136,299 个不同的文本对象、1,993,906,781 字节，另[核对](followup_supplement.json)因路径别名排除的 114 个公开 Rust 对象、2,040,940 字节。二者与主干对象有重合。未导出历史私有资料，没有逐行人工验证所有分支。文件完整性、声明共存和功能联测各有不同的范围。

[同一棵树上同时出现七项指定 Rust 声明](followup_links.json)仍只检出本研究头一次。主干和 [Rust 集成头](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1c2a0c620116c828661beb79b8717a4bbe6ea7f5)都具有角色、分裂、学习迭代和带学习执行四项，缺少同名的内核、记忆信用和学习归属声明。该集成头另改动 29 个 Rust 路径，涉及控制面、规划、监督与存储。采取前需与同一版学习执行程序联测。名称匹配不能排除等价实现，也不能证明接口已经串接。

## 哪些额外决策值得付费

[复算程序](followup_trade.py) · [输入标识、精确区间与配对结果](followup_trade.json)

读取[航空模拟查询](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3266ce067822694da8c69f22722e51bd135b51fe/research/cell_utility/circuit_transfer/STOP.md)两组 49 种方法的公开汇总，核对正确数、错误按调用数分布、调用数、88 组差值与净分。设一次正确得 1，调用一次花费 $p\in[0,1]$。方法 $i$ 的正确数和调用数为 $c_i,h_i$。对每个 $j$ 求解 $c_i-c_j\ge p(h_i-h_j)$ 再相交，得到 $i$ 可以取得最高总效用的全部价格。此为事后价格敏感性，对任意正价均含并列。新窗口使用相同机场对。

| 窗口 | 低价区间上界 | 中间区间胜者 | 高价区间下界 | 高价胜者 |
|---|---:|---|---:|---|
| 原窗口 2,112 题 | 11/1,501 | `mini/transfer_first` | 20/373 | `step/transfer_first` |
| 组合窗口 3,168 题 | 18/2,159 | `mini/transfer_first` | 179/3,439 | `step/transfer_first` |

低价区间原窗口最优为 `step/prior`，组合窗口有六种并列，包括 `three_direct`。零价有更多并列。外折训练的 `crossfit/transfer_first` 比分步门槛分别多答对 119 和 174 题，多调用 2,365 和 3,646 次。两两持平价分别是 119/2,365 和 87/1,823。但加入其余 47 项后，该外折策略在两个窗口的任何价格都不能达到最高净分。价格 0.1 时两个窗口各有 9 组胜、12 平、67 负。若业务另有最低正确率要求，须先筛可行集再求价差。

[教师切换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a43e42e012bb56d34dec511e0685f23a6102bca/research/cell_utility/neuro_joint/student_teacher_stopping/README.md)使用原有合成面板。我们核实冻结选择摘要，用有理数逐项复算四种情境下 96 项比较、1,536 个面板差值与计数的一致性，同一面板出现在多个比较中。隐藏三组中，四个动态版本的每台期望窗口收益为 0.5212885、0.5208820、0.5209726、0.5211638，均低于固定 244 的 0.5221433 和此前混合的 0.5235275。在同源组，动态快速版本 0.6290947 超过混合 0.6234281。不能用单个分组决定全局策略。这些是聚合记录核对，没有重做该分支的拟合或模拟。

两条分支与[新增训练对](CAUSE.md)指向同一个研究问题。一个子型要对未来任务有净增益，至少要有机会改变后续行动，且改对的价值足以弥补额外成本。下一轮同时保留价格阈值、无更新、固定观测数和同信息的简单模型，分别检查可实现的上界、方法选择误差与部署费用。
