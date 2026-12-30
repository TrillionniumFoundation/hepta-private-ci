# R19 的来源、已有结论与本次增量

日期：2026-12-14（America/New_York）。以下身份用于复核事实来源；本包不复制历史大数据或训练源码。GitHub 文本读取用于查阅旧报告，未将文本接口返回当作历史运行字节。可执行数值提取另对六份实际 JSON 的 SHA256 做强制核验。

## 已有推导：不计为本次新发现

| 来源 | 旧工作已经完成 | R19 仅增加什么 |
| --- | --- | --- |
| R17-contract | 固定 setup/query 的严格整数 break-even、全费用范围、CPU 与延迟区分 | 完整准入与实际恢复／fallback 的逐路径分解 |
| R17-literature | 可复用程序发现成本 F 与执行成本 R 的 N 次摊销、异质求和 | 多级缓存与版本更新率，避免把用户数当兼容复用数 |
| R17-growth | 固定特征下充分统计按样本并集决定、分片不增加信息、采用需真实效用与完整费用 | 用户、版本、复制数的联合费用临界面 |
| R17-circuit | 边际成功率不能识别跨 cell 依赖和回退代价、耦合边界 | 相同通过率／平均 BP 成本但正负收益相反的编辑账本实例 |
| R15-edit | 真实本机双进程字节与时间、条件带宽前沿、同质量门槛 | 不重做网络前沿；只列它未识别的生产网络、版本和部署项 |
| R15-refit、utility | 小型 BP／编辑后 BP 的训练与决策成本，误发代价改变效用 | 保留这些已有 BP 点，不虚称“没有 BP 实测”；不给它们补造全生命周期成本 |
| R15-protected | 保护子空间自由度和整数恢复；保护可阻止新写入 | 将可行质量与完整准入概率连接到成本条件 |
| R15-transfer | 固定质量门槛下不同算法进入／退出前沿，无合格配置的门槛 | 明确空合格基线集合不能变成编辑的虚假无限优势 |
| R15-scale | 更多样本来源与更多逻辑节点不同，净载荷随分片数量增长 | 扩张时版本率与安装实例数的乘积，而非重复分片定理 |
| R15-design、account、parallel | 风险账本不能重置，依赖影响功效，更多 cell 不等于更多物理资源 | 一个明确 fresh protection 政策的两臂差异费用；不冒充新风险分配或吞吐证明 |
| R18-WeightCode | 固定程序机制、保护／偏置可行域、至少 15131+旧例数的逻辑前向行计数 | 将搜索、执行、保护、版本复用放进同一成本分账，不重跑程序 |

## 公开研究来源

### WeightCode-v2

[WeightCode: Installing New Capabilities into Neural Networks via Weight-Space Programming，v2](https://arxiv.org/html/2611.25476v2)，本次实际打开并核对 §3.1、§3.2、§4.3、§4.4 和 Discussion。引用只用于界定程序发现、重跑和当前网络状态，不引用该论文的速度数字来替代 Hepta 的未测成本。

论文将写候选／检查的会话和在兼容网络上重新测量／重跑程序分开；重跑仍使用目标网络的权重和数据。先前编辑会改变后续程序需要保护的计算。此处没有从这些陈述推出任意模型兼容或 foundation model 已复现。

## R15 的固定 Git 来源

仓库 [TrillionniumFoundation/hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci)。
读取 ref：f223871b6cc767ee04fb70d2653eef5f101117fe。
共同目录：qualification/decentralized-cell-learning-r15-20261213。
目录 tree：a78a60b54504fe42a955c5c0c91219fb46a76296，389 项，truncated=false。

### R15-edit

[edit/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/edit/README.zh-CN.md)，Git blob e63ac82a93d300f53c91d1d28cf7ac763348b966。本机 raw64 与 delta16 的完整流不同费用、输入准备排除项与条件串行网络模型原样保留；不把最低字节、最快方案和最高质量拼成一个不存在的配置。

### R15-refit

[refit/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/refit/README.zh-CN.md)，Git blob 82471ae0a6d09354f0cfcb8e4005428db620dc6a。
随机 16 轮与门控编辑后 4 轮的三种子训练 CPU 中位数 4.559、2.668 秒；历史首选准确率 68.27%、68.44%。两臂都训练全部权重；这不是完全无 BP 的比较。没有预登记等效容忍量，误发不同，网络／撤回／底座成本不能从训练 CPU 推得。

### R15-utility

[utility/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/utility/README.zh-CN.md)，Git blob 2ab98ef2fca11a504ad4c32bdf9dfae7765ebcc0。另一轮外训与阈值选择成本使用自己的计时；不与 refit 的另一轮时间交叉作比。

### R15-protected

[protected/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/protected/README.zh-CN.md)，Git blob 7d6824f94989002e686e861d03566c92d6234b88。原完整保护的整数恢复与 LLL 工作不能视为已计入其他训练速度比。

### R15-transfer

[transfer/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/transfer/README.zh-CN.md)，Git blob f8042c392c1e4858701b6089f9b7b25ffbdf74f5。灰度解析 91.88%／434.01 ms、BP64 91.80%／761.38 ms、BP128 92.86%／1623.37 ms 是历史训练比较；90% 门槛下随机冻结隐藏层 90.45%／16.87 ms 更便宜；94%／95% 无合格点。它们不是同质量正式等效试验。

### R15-scale

[scale/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f223871b6cc767ee04fb70d2653eef5f101117fe/qualification/decentralized-cell-learning-r15-20261213/scale/README.zh-CN.md)，Git blob 02d7f0b10edfb7dff340ece63485a1a5c2b11892。相同行分到 1／4／32 个逻辑节点得到相同模型，上传净载荷 7,254／29,016／232,128 字节，没有测实际网络／调度收益。

R15 的 design、account、parallel 也已查读：功效对依赖和条件假设敏感，风险账本不能反复使用；同一物理并行资源并非多 cell 独有。对应源码路径及读取身份记录于 SOURCE_EVIDENCE.json。

## R17/R18 的本次本地读取身份

以下文件在 scratch 尚可用时完成原件读取与 SHA256 核对；数值提取再次核验。
路径是当时的研究工作树路径，发布布局可以另供输入映射，哈希不可变。

| 来源 ID | 当时路径 | SHA256 |
| --- | --- | --- |
| R17-contract | r17_root/INTEGRATION_CONTRACT.md | d2be077278006568d860c251f59fbf02bd8c821445eae7afaaf0b2d20ac482d9 |
| R17-literature | r17_root/LITERATURE_DECEMBER_UPDATE.zh-CN.md | a321ca2960a14462b0a92b5c70c0bf053c229f7720f2cc6089582475f8fcb0c1 |
| R17-growth | r17_growth/README.zh-CN.md | 6706f18c2da520a26dbdb83c33a1c9dc32db7a1ffa538b6754c370f032e798a3 |
| R17-circuit | r17_circuit/THEORY.zh-CN.md | 242bf98beeff8a1692b980984c202b26cdafbce48f7d787614dfba6184c2aed3 |
| R18-WeightCode | r18_weightcode/THEORY.zh-CN.md | f603f2c792801a728f37a8c1d3a24038b4fafa59f877505b23010203db06cc71 |
| R17-fast-report | r17_fast/README.md | f253dfa3116efd4a3453eebc4cf0ed6bea3bf63216891609be061870299ddba2 |
| R17-direct-report | r17_direct/README.md | 7950cb43e014142368c5e447f93bf6d67a3a63145695ce9ec463646b49b7c3bb |
| R18-sparse-report | r18_sparse/README.zh-CN.md | 4ca21f06ba34024b89b102f9b2e5006843d782cdf7109463aa885150847bc4a4 |

六份可执行提取输入的 SHA 在 PROTOCOL.md 与 INPUTS.json 中固定。报告表格引用的量均可由这些原件得到，不重新运行旧模型，也不以新假设值替代未观测量。
