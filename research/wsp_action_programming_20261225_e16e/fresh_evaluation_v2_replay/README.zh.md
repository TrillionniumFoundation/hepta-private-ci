# 显式依赖固定后的同批512世界重放

**一次完成，1026份输出逐字节相同。** 本轮没有新entropy、世界、拟合、参数选择或统计分析。它处理独立审阅发现的具体来源问题：原fresh-v2间接读取 `ndu_ray_search/PROTOCOL.json`，但原INTENT没有记录该文件的预执行pin。

新协议显式固定ray协议SHA `050d8d4e5bf32ee4d23676152bc41211ec511b134dc993d0a195903aba6be552`，并核对scientific协议 `d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe` 和evaluation协议 `816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc`。模型、接口、原source closure、实际加载的reference模块、全部参数与顶层manifest在重放前另存固定回执。

读取同一512个已有图后，使用原Actor、同一12参数标签和3控制重新执行全部动作。随后按两套已有law重算完整PMF。检查采用canonical JSON和mtime0 gzip的完整字节比较，不只是比较最终平均值。

| 重放对象 | 完成数量 |
|---|---:|
| 原Actor及显式表示 | 各233637次 |
| 单状态residual前向 | 3183687次 |
| fee扩展状态 | 244899 |
| 完整去重PMF | 12918 |
| 逐世界action记录 | 512份，逐字节相同 |
| 逐世界PMF记录 | 512份，逐字节相同 |
| action与PMF顶层manifest | 2份，逐字节相同 |

实际消耗218.888919699 CPU秒、402.535276209墙钟秒。墙钟包含与其他本轮任务争用处理器的等待；没有把它改写成CPU成本。受测source、输入回执和所有计数均保留。

重放证明显式固定的实现能产生原保留结果；原过程漏记依赖的历史事实仍保留，不能追溯补造运行前pin。本次不重新抽样，也不将同一批世界称为第三批独立确认。它没有提高总体统计把握度，原96项主统计保持不变。

```sh
python -B run.py --inputs "$FROZEN_INPUT_DESCRIPTOR" --fresh "$COMPLETED_FRESH2_RUN" --output "$NEW_PRIVATE_OUTPUT"
```

重放器对原结果目录只读。任何成员不符都会保存第一项失败身份并终止；不会覆盖原数据或自动调整参数。
