# qualification 目录的 HCSN 增量索引

**新增 16,481 个此前未编目的不同文件对象，涉及 17,102 个路径与版本组合。** 这是目录增量。所列对象的 Git 声明大小合计 1,845,055,871 字节，仅下载了目录元数据和选读的文本证据。没有下载模型权重、压缩归档、运行日志或原始视听样本。

## 清点边界

[既有分支映射](../causal_branches_20261229/branches.tsv)中的 253 个固定提交共指向 167 棵 qualification 一级目录树，全部完成清点。其中 162 棵含名称不区分大小写匹配 HCSN 的子目录。22,515 个目录引用去重后有 217 个专题名、406 棵专题树。复用主线已查的两棵和前一轮审计的十棵，新增的 394 棵递归响应都未截断。每批最多五次只读查询。

394 棵树共列出 75,751 条文件记录。按 Git blob 号排除先前已见于[公开主线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd7b07de328be75f9cf33b5c9ad877f31026e529)、[分支专题样本](../causal_survey_20261229/survey.json)或 [tools/hcsn 目录](../causal_branches_20261229/coverage.json)的 33,609 个既有对象后，留下 70,158 条引用，按相对路径和对象号合并后为 16,901 个不同路径的 17,102 个版本。另有根级文件 HCSN_SOURCE_TESTS.md 在 82 棵根树出现，共三版，单列在 [evidence.json](evidence.json) 中。未递归搜索名称不含 HCSN 的其他专题，也未逐个检查全部对象的内容。

## 影响编辑策略的新增证据

### 两层语音编辑能迁移，提速门未过

[原评测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81d9753a4d9f28e24df1321da95f17fa746dbdb0/qualification/hcsn_finite_multilayer_edit_20261128/PRIMARY_RESULTS.md)对已经训练好的父模型使用有标签的支持数据，在线性化后联合更新 16×12 与 12×12 两块矩阵。三个 HCSN 父模型在 3 CPU 秒档均通过原任务保持和两个新说话人组的改善标准。下表是各说话人先平均、再按三种初始化平均的准确率。

| 方法 | 旧 FSDD | AudioMNIST A | AudioMNIST B | 第三来源 C |
|---|---:|---:|---:|---:|
| 保留父模型 | 88.78% | 71.63% | 66.22% | 36.97% |
| 双层前向敏感度写入 | 88.56% | 84.97% | 79.68% | 39.92% |
| 同位置 Adam | 87.33% | 83.72% | 78.43% | 39.06% |
| 声学岭回归修正 | 88.11% | 86.83% | 81.22% | 36.33% |

从[时间配对表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81d9753a4d9f28e24df1321da95f17fa746dbdb0/qualification/hcsn_finite_multilayer_edit_20261128/primary_results/matched.json)复除 22 个有共同档位的时间比，另两项缺少共同端点。双层敏感度方法相对 Adam、L-BFGS 的冷启动时间比分别为 1.049 和 0.970，均高于预定的 0.80 上限。[六个父模型的局部响应记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81d9753a4d9f28e24df1321da95f17fa746dbdb0/qualification/hcsn_finite_multilayer_edit_20261128/REAL_RESPONSE_CHECK.json)在 32 个输入上均报告 288 秩，低于 336 个可写位置。这是保存的局部测量值，本轮未重建 Jacobian。建议用可观测的响应秩和旧任务保持率约束每次写入，单独核算声学特征构建、候选选择和冷推断时间。

### 十亿参数与有效训练量应分开报告

[四臂 CREMA-D 试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d13bd356ab9bff648b1549a0a7c99fee26bfbcbb/qualification/hcsn_sustained_20261128/billion_recovery/README.md)以单种子、CPU BF16、16 次 AdamW 更新比较三种 1,016,475,200 参数模型与约 10.12 亿参数的因果注意力。每个模型共见 256 次片段，其中 249 个不同，按开发集选择第 4 或第 16 步。该实验与此前同规模的局部编辑协议分开记账。

从[原统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d13bd356ab9bff648b1549a0a7c99fee26bfbcbb/qualification/hcsn_sustained_20261128/billion_recovery/original/SUMMARY.json)复算 1,311 个留出样本上的命中数。HCSN 命中 16 个，平滑对照 18 个，LIF 与因果注意力均为 16 个。HCSN 对齐输入 NLL 为 4.27564。[事后频率对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d13bd356ab9bff648b1549a0a7c99fee26bfbcbb/qualification/hcsn_sustained_20261128/billion_recovery/class_prior_matched_batches.json)计数完整的 256 次展示，命中 48 个，NLL 4.26841。HCSN 选中第 4 步，仅看过 64 次展示，同前缀计数器 NLL 4.32600，但仍命中 48 个。指标与训练预算均会改变排序。这个 72 个候选的封闭检索任务不能验证通用语义能力。

### 压缩时不能只保留当前读出

[33 状态可观测性研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efba60cdf5e2fb1ed41c0597e023381f349b017a/qualification/hcsn_reset_identification_20261204/fit53_observability/REPORT.zh.md)给出 12 个受控 READ 分布相同、未来期望不同的信念对。[数值记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efba60cdf5e2fb1ed41c0597e023381f349b017a/qualification/hcsn_reset_identification_20261204/fit53_observability/RESULTS.json)给出的观察矩阵精确秩为 7。18 个目标中六个可由该观察确定，其余十二个存在反例。逐项复算成对期望差，最大为 0.00826036。该结果没有证明这批反例可由实际训练历史达到。对需要跨步恢复的 Cell，应以延迟目标测试检查点是否足够，并保留必要的定时、等待队列和历史状态。[环形年龄队列](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a5522589982f1095925d4029b3dc20fbdf97f6a5/qualification/hcsn_implicit_control_20261208/math_work/fast_age_queue/README.zh-CN.md)在固定等待期内给出等价离散递推。其已完成的 NumPy 检查不能替代端到端实测。

## 使用增量索引

- [topics.tsv](topics.tsv) 每行对应一棵专题树，id 为索引编号，subject 为从零开始的专题号，version 为该专题内部从一开始的版本号。added_file_occurrences 仅统计剔除已知对象后在该树出现的文件数。
- [roots.tsv](roots.tsv) 通过 qualification_tree 与原分支映射连接。versions 中第 subject 个字符按三十六进制解码，零表示不存在。其他值对应 topics.tsv 中同一专题的 version。
- 运行 `python -B check.py` 离线核验两张表、压缩索引和数量。运行 `python -B check.py --list finite_multilayer_edit` 按路径查找。空字符串列出全部。每行给出相对仓库路径和可定位同一内容的树编号。两段 paths 文件只保存新增路径与版本引用，不含文件内容。
- [scores.json](scores.json) 由五份 Git blob 号核验通过的 JSON 复算。本次使用连接器缓存运行 `check.py --cache`。可选 `python -B check.py --scores` 用 GitHub CLI 重新读取五份公开原件。持有历史对象时 `python -B check.py --git REPO` 可逐项恢复 blob 号和字节数，核对全表摘要。本轮未额外运行这两种模式。
