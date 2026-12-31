# 主仓时钟组合与证据子代

[上一轮固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a98361c9cfc66d26143ece1a7e07e9f56775d89)至[本轮取样](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/50e89500d0c1b33963646dd19b5f794614865ff4)按 Git 树递归差异，325 条新增、3 条替换，无删除。328 个新侧路径共 31,989,318 字节，316 种 Git 对象，逐文件读取并复算 Git blob 和 SHA256。[清单](deltaplus.json)每行依次为路径、旧 Git 号、新 Git 号、字节与 SHA256。未把路径读取计作对应科学结论的复验。语义审阅重点是时钟和证据细胞。

| 组 | 路径数 | 处理范围 |
|---|---:|---|
| 自由边界审计 | 1 | 核对主张与旧版边界 |
| NDU 自然输入 | 230 | 文件完整性，没有另做外部数据结论 |
| 时钟组合 | 60 | 检查概率映射、终端协议和采用要求 |
| 连续证据细胞 | 21 | 冷加载、重新手填、对照原始载荷 |
| 相位网络 | 16 | 读取七坐标等价及积分、验证合同 |

## 能作为本轮基座的部分

[七坐标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50e89500d0c1b33963646dd19b5f794614865ff4/tools/hcsn/phase_network_20261230/FEATURE_CHART_ZH.md)从八个特征中消去固定票息期限，实际两层保留十四个可变坐标。其同轨迹主张以固定参考、共同继续域、解唯一和相同输入初态为前提。F64 边缘准入仍要重检。该部分的敏感性运算不用于本轮写权重。

[两份证据细胞](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/50e89500d0c1b33963646dd19b5f794614865ff4/tools/hcsn/evidence_cell_20261230)都来自直接构造。每个 520 个 F32 槽，四个时钟偏置不同，原负正判别在 PRED、CTRL、ACT 三组上重复。三份相同输出只计一项判断。复用[固定来源](clock_sources.json)和 NumPy 2.3.5 重新生成，对照原快、慢 NPZ 均逐字节相同，实际运行标识 2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0。

[时钟器官](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/50e89500d0c1b33963646dd19b5f794614865ff4/tools/hcsn/clock_organ_20261230)按似然更新观测门，查询再读核心、冻结门值。原文报告 640/768，未知参数 Bayes 为 644/768，程序没有读取真实族号。因 384 对轨迹共享对内噪声，不能当 768 个独立样本。log-loss 对混合器的保证没有规定终端命中或动作收益。原版的[采用要求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50e89500d0c1b33963646dd19b5f794614865ff4/tools/hcsn/clock_organ_20261230/RSI_ACCEPTANCE_ZH.md)仍需要持久提案、独立验收与真实消费者。本分支保留原模型，追加版本单列。不改上游协议和分数。
