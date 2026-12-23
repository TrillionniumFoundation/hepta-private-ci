# WSP Toolkit 最新论文与公开实验台账核查

核查对象为作者官方仓库 [Exorust/wsp-toolkit](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f)，固定提交 `ca2afba7a241038b22952af3921e6131fb4e285f`。论文为 [Weight-Space Programming Needs a Standard Library](https://arxiv.org/abs/2612.22773)，2026 年 12 月预印本。本次分析直接读取固定提交的论文源文、附录台账、机器摘要和发布的运行文件；不把作者报告的模型运行当成本项目重新执行。

## 可复核的结论

附录有 234 行记录：202 行 PASS、20 行 QUAR、12 行 TIMEOUT。论文所称 222 个已验证运行包括 20 个隔离结果，不等于 222 个任务成功。PASS 也不是任务得分大于零的同义词；它表示台账中的执行核验状态。

发布的 `paper2_master_summary.json` 有 194 行。在 task/model/arm/sample 联合键上，194 行与附录全部对应，分数按附录四位小数舍入后及 verified tool-call 数均一致，没有发现这一交集内的数值冲突。附录其余 40 行由 28 个新增 Astra 完成记录和 12 个超时构成；28 个完成记录中 15 个 PASS、13 个 QUAR。公开机器摘要因此不是完整 222 行结果表。

| 文件口径 | Haiku 5.5 | Sonnet 5.5 | gpt-6-astra | 总计 |
|---|---:|---:|---:|---:|
| 机器摘要 | 74 | 106 | 14 | 194 |
| 附录全部记录，含超时 | 79 | 111 | 44 | 234 |

29 个 `results/runs` 文件中，27 个顶层为任务配置或预构建列表；另外两个文件包含同一组两项 CLI/MCP 冒烟结果，其中一个提供较详细的结果与轨迹。这两项已在 194 行摘要中，不能填补新增 28 个完成结果的机器台账缺口。本解析器原有字段 `rows_with_direct_outcome` 只检查顶层记录，不能用其零值断言嵌套文件没有结果。

## 工具采用率与模型能力必须分开

从附录已完成记录重新计算，有至少一次已验证工具调用的比例为：

| 接口 | 发生已验证调用 / 已完成运行 | 比例 | 这些运行中的 QUAR 数 |
|---|---:|---:|---:|
| CLI | 50 / 54 | 92.5926% | 5 |
| MCP | 35 / 49 | 71.4286% | 2 |
| SDK | 23 / 39 | 58.9744% | 2 |

这些分母衡量工具采用，不是任务成功率。七个 Haiku 的 LOOP 工具运行各有 5–9 次已验证调用，但最终得分全为零，wall 时间在 637.8–1239.9 秒之间。对于 Hepta，工具注册、接口可调用、补丁通过形状检查和端到端策略改善必须分别记录。

Sonnet 在 `TR02-LOOP-003` 的四个 CLI 重复得分为 0、0.0339、0.5508、0.5336，合并均值 0.279575、样本标准差 0.303650。论文明确使用修复后两个重复报告 0.5422，样本标准差 0.012162，n=2。这是不同工具版本的条件结果，不能把两个修复后重复与四个全部重复混为同一估计；也不能仅凭这个版本分组认定结果造假。

## 本项目已经复现与尚未复现的边界

同一固定官方源码的两个数学/提示引导函数、七类原语、9 条 CLI 及 9 个 MCP 工具已经由独立机制线实际执行，并另有 120 行合成机制消融。这些结果见同仓 `research/wsp_toolkit_mechanisms_20261222_a467`。本台账审核没有调用外部模型 API，新增模型运行数为零。

作者使用的 WeightBench 完整运行环境尚未在本项目恢复，故没有完整重做 222 项原论文运行，也没有证明 GPT 能在 Hepta 实际 checkpoint 中自主完成电路定位。合成实验中的目标特征和电路支持是事先给定的，不能拿它们替代定位成本。

对 Hepta 最有价值的是将有明确形状、范数和保护约束的原语加入权重编辑执行层，同时保留实际前向查询、定位、选择和回滚成本。论文的接口组织经验可直接借鉴；最终质量仍须由原 checkpoint 的冻结对照和新样本验证。

## 审核实现与失败记录

`ledger_audit.py` 逐字绑定上述输入的 SHA256；完整输出为 `LEDGER_AUDIT.json`，身份 `034a9bb842abb844dd1f5fc86b55ea83a096cfe63a6eca0456424ea966c872fc`。成功解析耗时 0.014840553 CPU 秒、0.015436174 wall 秒。

第一次解析把超时栏的 `TO` 当作数值而失败，错误、原解析器源码身份和退出状态保存在 `FAILED_PARSE_V1.json`。修复仅改变超时栏解析，保留超时条目，没有删除不利结果或重跑模型。论文源文与作者数据均未修改。

## 主要来源

- [固定论文源文](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/paper/main.tex)
- [固定附录台账](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/paper/appendix_ledger_table.tex)
- [固定机器摘要](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/results/paper2_master_summary.json)
- [固定已发布运行文件](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f/results/runs)
