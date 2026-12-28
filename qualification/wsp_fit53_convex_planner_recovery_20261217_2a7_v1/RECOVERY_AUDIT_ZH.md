# 凸权重规划证明与只读恢复审计

本阶段完成的是数学推导、旧证据分类和当前主线范围核对。没有新增候选、训练、Actor、策略价值 DP、世界抽样或 alpha。本包的数值计数来自恢复原件后的一次新只读执行；原来丢失的分类输出没有被冒名重建。

## 两次执行身份

故障前工具输出曾报告 20 文件、619,467 B 的只读分类，耗时约 0.024 秒。其 SUMMARY、READ_LEDGER 和原分类源码未从原环境恢复。保留的 `EXACT_CONVEX_SUBDOMAINS_DRAFT_ZH.md` 和 `RECONSTRUCTED_OBSERVED_COUNTS.json` 明确属于草稿与转录，不具有原始输出身份。

随后主代理从 Library 恢复原 161 世界完整包：69,732,150 B，SHA `abbd17fa389f1b155f0a89b744cd80b877b3df20fa2bc81ff662df6f501d7dce`。恢复位置为 desktop `/tmp/hepta-reachable-root-repair-2a7-v1`。恢复操作逐项核验 2,383 个科学 manifest 文件，保留全部原字节；本分类程序不另称自己重哈希了整个 ZIP。

新分类源码 `source/recover_classification.py` 的 SHA 为 `a6422da4bb99d3e610c323d7a618eae1402959f5c0c526b6e52ff947d00365ee`。desktop job 为 `1a28730e93c-774e-4218`，输出位于 `/tmp/wsp2a7-math-offline-recovery/recovery_read_v1`。它核对主代理恢复回执 SHA `061b52aba42aca3fdd4c14731be7672bbfd236a21e9b16ed2e6bb95156750c9b`，读取同一批 20 个已封存文件、619,467 B，并对 17 个源码/系数/约束原件逐项核原科学 manifest。其余三个声明文件有独立固定 SHA。恢复回执本身另外读取；20 文件计数指科学声明及分类输入。

此次结果为 `PASS_REPRODUCED_OBSERVED_COUNTS`，新只读耗时 0.097602606 秒。没有导入原模型模块，Actor/solver/训练/new world/entropy/value DP 全为零。分类只消费已保存的精确 H/mask 键和系数元数据，不重新构建 hidden，也不产生策略。

## 实际计数与含义

| 比较类型 | 六个已完成问题中的出现数 | 不同精确行数 |
|---|---:|---:|
| 原本精确仿射 | 236 | 52 |
| STOP/终止通道解析阈值 | 40 | 10 |
| 终止通道胜 Q，已证明正确符号域 | 14 | 4 |
| Q 胜终止通道，已证明正确符号域 | 6 | 1 |
| Q 胜终止通道，符号未证 | 206 | 47 |
| Q 胜终止通道，错误符号的非凸真实行 | 6 | 1 |
| 合计 | 508 | 115 |

这些约束涉及 31 个不同精确 hidden/mask 组；累计组数为 138。另有 276 条双边 trust 约束和 6 条半径约束，总数 790。60 条旧保守比较可以在相应符号域使用精确凸表达；另 6 条非凸真实行可用更紧的可靠切线内近似。20 条相反终止比较被更强的 STOP 阈值蕴含；不能将改写数量视为独立有效约束数量或质量增益。

六个实际问题的最大绝对 trust 端点为精确分数 `763963445125299937329742171/309485009821345068724781056`，约 2.468499025417449，确在既有 |B|≤64 oracle 范围内。通用实现仍须逐查询验证域，不能只检查参考点。

## 数学与执行边界

主报告给出实数终止阈值、正确符号域上的凸表示、严格非凸反例和三层内近似包含关系；一般 dual-gap 稿给出保留闭凸域的 1-强凸 Lagrangian 残差下界。精确区间端点及非凸反例均在新 `SYMBOLIC_CERTIFICATES.json`。

符号实数阈值换成有限有理数上端点后，可以保留可靠性；没有额外余量证明时，不能继续无条件宣称包含全部旧可行集。F32 权重存储和原 FP64 sigmoid/矩阵乘法不是符号实数执行。最小 head 范数、根收益和实际计算成本也不同。本阶段尚未用这些新规则求解，更没有报告质量或算力改善。

当前 main 的源级范围另列在 `main_scope`：截至其固定核验时点，Neuron/NDU 子树相对旧审查点没有净变化；当前 166 参数 HCSNQ001 与历史 fit53 的 4,324 参数、196 head 不同。本文不把历史 fit53 科学结果扩写到当前 166 参数模型。

## 可追溯交付

- 本版主报告：`EXACT_CONVEX_SUBDOMAINS_ZH.md`。
- 一般对偶证明与后继规则：`GENERAL_CONVEX_DUAL_GAP_ZH.md`、`HIA_PLANNER_SUCCESSOR_RULES_ZH.md`；仍属未执行的新规划器设计。
- 恢复结果：`recovery_read_v1/RESULT.json`，SHA `82b7d3ffea00d6d3d042d54970552baaed911007326bba0425b59d127e6960d7`。
- 输出 manifest：`recovery_read_v1/OUTPUT_MANIFEST.json`，SHA `d94feb68dca47f91c259ad43f93b520b9bdfd2e80894b35a3536c77cbc262adc`。
- 逐行私有分类：`recovery_read_v1/CLASSIFICATIONS.private.json.gz`，13,739 B，SHA `e4c47a3155bef54237f5c7362003edffd4d4f76025755f41e09ada7f30af7165`；不上传 Git。

完整包沿用原 Library 项更新为 v1；v0 草稿 SHA `f509d68ab9433ddaeac39c14d56d90995d92a8b5562e72f711c3e7bad0f39519` 及旧文件原字节保留。本阶段恢复和运输不能计为新的科学成功。
