# HCSN 历史分支对架构选择的影响

2026 年 12 月 30 日。本文补充 [架构总审计](../ARCHITECTURES_ZH.md)。下面的任务指标来自固定提交的历史报告。本轮重新核对仓库树、原文和算术，未重跑这些历史训练。

**保留双状态事件核作为流式候选，写权重时先检验投影读出，再比较成对隐藏层，最后才考虑多层写入。** 最重要的漏项是既有十亿参数六层 HCSN 的真实负结果。即便具备充足的模型容量，也有理由保留廉价线性路径。对精确首达事件、历史寻址和有限规则分别选择分布、显式存储和可验证程序。没有跨任务都获胜的现成架构证据。

## 分支和文件覆盖

所有命中主题的目录树已返回未截断的递归路径。本表只覆盖约定目录和文件名规则。

| 观测量 | 数量 |
|---|---:|
| 名称含 hcsn 的不同分支及不同头提交 | 264 |
| 12 个一级目录中不同的树对象 | 336 |
| 命中主题的不同子树，已取 / 总数 | 725 / 725 |
| 在约定范围内完成路径清单的分支 | 264 |
| 文档在各分支头的出现次数 | 137,120 |
| 不同路径 / 路径及 blob 组合 / 不同 blob | 4,667 / 4,743 / 4,665 |
| 另取并核对原文的文件 | 26 |

只查询公开的 `TrillionniumFoundation/hepta-private-ci`。名称搜索分页至末页，按 GitHub 分支列表核对精确名称及完整提交 ID。分支随时可移动，头记录组成观测快照，未声称在同一时刻锁定所有引用。逐头读取根目录，以 Git 树对象 ID 去重后查询一级目录，再对命中主题的子树取递归清单。只有返回对象 ID 对应且未截断的树才计入。

- [HEADS.tsv](HEADS.tsv) 存分支与头提交，另列 12 个目录的索引和根状态文件。与前次 263 个分支相比，此次多一个本轮工作分支。
- [ROOTS.tsv](ROOTS.tsv) 和 [CHILDREN.tsv](CHILDREN.tsv) 记录目录及命中路径。`FILES_*.tsv` 存子树内的相对文档路径和 Git blob ID。索引表只有公开路径和元数据。跨分支的相同文件按内容去重，主干中已合入的成果可能出现在许多分支。
- [COVERAGE.json](COVERAGE.json) 给出精确匹配规则、文件摘要与覆盖统计。在列出的 12 个一级目录下，直接子项名称须命中 HCSN、RR-SNN、rollover、theta memory 或 parameter field 的约定拼写，再取目录内指定文档后缀。另计根部 `HEPTA_RESEARCH_STATUS.md`。全文藏在非匹配路径、源码、结构化结果或压缩包中的工作可能缺席，其他仓库、未命名分支、已删除文件和中间提交不在此表范围内。
- [SOURCES.tsv](SOURCES.tsv) 给出本轮另取原文并按原始 UTF-8 字节核对 Git blob 的记录。路径覆盖、原文核对、复现实验是三种不同证据。以下只列与选择有关的发现。

## 影响最大的漏项

### 六层物理网络的十亿参数写入

[CREMA-D 十亿参数 CPU 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_sustained_20261128/billion_edit/RESULTS.md)评估同一初始化家族的 27 个候选，三种子，两档各 4 或 16 个小批次，每批 16 段。完整模型有 1,016,475,200 个参数，其中可写七矩阵共 4,980,736 个，约占 0.49%。投影对照仅写 1,048,576 个。1,147 段开发样本用于选择，1,311 段留出样本来自另外 16 位演员，每段在 72 个固定文本中评分。表中校准使用开发集温度及同一训练类频率先验。此前研究已使用过该群体。

| 写入位置 | 原固定尺度留出 NLL ↓ | 校准留出 NLL ↓ | 校准首选准确率 | 开发与留出 NLL 均达到 4.1 |
|---|---:|---:|---:|---:|
| 六个隐藏矩阵加投影，前馈写入 | 5.2748 | 4.1678 | 5.21% | 0/3 |
| 同位 AdamW 反向传播 | 4.2384 | 4.1522 | 6.28% | 0/3 |
| 只解投影岭回归 | 4.8267 | 4.0649 | 6.38% | 3/3 |
| 打乱隐藏标签再写投影 | 5.2870 | 4.1702 | 5.34% | 0/3 |
| 初始父模型 | 4.2772 | 4.2055 | 3.59% | 0/3 |

校准后，深层前馈写入减仅投影的 NLL 差为 +0.1029，演员配对区间 [+0.0617, +0.1449]。真实与打乱隐藏标签的差为 −0.0024，区间 [−0.0110, +0.0073]。去除类别先验的事后分析仍由投影占优。仅投影在原固定尺度下输给同位反向传播，结论依赖校准协议。这组数据不支持把六个隐藏层的重写都归因于新增知识。它也不能为本轮双状态模型的另一套赋权背书。

- [同系列 T4 执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_sustained_20261128/gpu_billion/RESULTS.md)实际运行十亿参数，20 段中的留出部分只有两段，四种候选均为 0/2，前馈写入的留出 NLL 从 4.33486 恶化至 9.68532。可以证明这次硬件执行，不能估计通用准确率。
- [731,168 参数、全训练集四遍](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_sustained_20261128/full_edit/README.md)给出另一种情形。70,656 个位置接受直接写入后，原始留出 NLL 为 4.90713，优于打乱标签的 5.06199，弱于同位 BP 的 3.81273 和全部参数 BP 的 3.01426。正确监督能进入隐层，但未达到相同质量门。训练样本、参数和预算都不同，不能据两项研究拟合缩放律。
- [另一条十亿参数分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4fe813c380cfa05013a39e770b0b75477c547b3e/qualification/hcsn_cremad_billion_local_20261128/PROTOCOL.md)在该主题目录只有协议，不能用协议中的拟议模型替换实测结果。[严格校验补丁](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d49c92a68531af85219d4779ded3e02bb9dba54/qualification/hcsn_continuous_20261127/paired_catalog/pretrained/STRICT_VALIDATION.md)只验证约束可执行，未运行所涉及的预训练模型。

### 隐藏层的直接构造

[连续边界研究总览](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/README.md)区分冻结状态的读出、物理动力学和任务层拟合。以下具体任务应分别判断。

[PenDigits 谱方向构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/hidden_solve/README.zh-CN.md)是较适合做下一个小型基线的候选。输入是完整笔迹的 16 个坐标及常数。用监督标签解带正则的二次特征回归，再将每类得到的对称矩阵分解为特征方向。每个方向绑定一正一负两个输入权重，送入具有非零曲率的物理边界响应，最后对真实隐层响应重新解岭回归。每类 9 个方向时共有 90 个独立方向、180 个隐藏单元和 3,340 个存储系数。读出拟合依赖训练数据，目标知识来自标签。

| 同组公开回归，共 3,498 条 | 正确数 |
|---|---:|
| 线性岭 / 二次岭 | 2,877 / 3,359 |
| 9 方向物理响应并重新拟合读出 | 3,392 |
| 同等方向换 sigmoid | 3,393 |
| 随机正交方向 / 打乱拟合标签的方向 | 3,382 / 3,327 |
| 17 方向物理响应并重新拟合读出，6,300 个系数 | 3,406 |

冻结物理常数和标准化量没有计入系数。结果支持将监督方向写进隐层，尚未证明双通道优于普通非线性。小步长的对称差分误差与步长平方同阶，量化误差则会被步长平方的倒数放大。可解释的 HIA 定点实现需同时给出步长、曲率、量化和最终判决间隔。

[口语阿拉伯数字](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_boundary_transfer_20261126/nobp/README.md)用 660 条拟合录音和 2,200 条确认录音，两组说话人没有重叠。32 群体冻结随机 HCSN 加有监督岭回归在三种子得到 85.00%、82.32%、85.64%，分别略高于同初始化 HCSN 经 64 步 BP 后的 84.59%、81.18%、84.86%。扁平岭回归已达 89.73%，训练后的 GRU 为 90.32% 至 91.50%。比较同构 BP 不足以支持选型。输入是整句选帧的 MFCC，不能从此推断原始波形上的在线能力。

[SHD 恢复摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12a6419d09f528e13f83b29ad5c75ad645fb2e58/qualification/hcsn_new_boundary_20261127/shd/RECOVERY_RESULTS.md)给出 2,264 条测试录音。两层前馈构造、泄漏轨迹岭回归和时序卷积的逐录音准确率分别为 63.47%、71.69%、74.15%。按说话人等权后分别为 70.86%、77.74%、80.24%。构造方法相对随机物理层提高 23.20 个百分点，仍未达到相对同构 BP 的负两点非劣门槛。另一次冻结读出、只写第二层 512 个突触的语言迁移使德语提高 1.75 点、英语下降 1.48 点，未通过全部父模型门槛。该来源标明原归档未随摘要一并转移，本轮只核对文字和版本。

### 不同版本的参数场、内部词组写入和 θ

- [四坐标参数场架构审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md)把三状态数值子算子和多通道事件基座分开。[同机实测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/research/hcsn_foundation_20261227/RESULTS.md)中 1,438 个参数的紧凑版本和 998,191,653 个参数的细网格都通过固定规则的误差门，单步中位数分别为 241.065 和 913.135 微秒。增加的是格点分辨率与可编辑位置，不能以参数数目推断新增知识。
- [已有首层内部赋权](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_internal_edit_20261228/README.md)把 733 个词组的 4 个读数写到三档事件主干的驱动矩阵。六条路径各恢复 2,932/2,932 个离散目标。首层版在 1,024 个机会动作上每档都无变化，全层版依次改变 3、1、2 个。5,500 个请求宏召回 86.76%，直接相加 87.31%。输入仍需外部词组地址。60 次编辑后逆序做浮点减法，各档有 744,048 至 4,699,534 个位置不能逐字节恢复，从不可变父版本重放则一致。应优先首层隔离、离散读回和父版本重放。
- [151 槽 θ 记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_theta_hidden_20261229/README_ZH.md)中，旧无正则求解在留出日期的平方误差和恶化约 1,690 倍，97.09% 来自区间晚端。后续 24 个隐藏谱任务使用每行 40 个读数和两个锚点。Python 求解后由 HIA 写入和读取，正谱总平方误差和 0.000126288，带符号岭回归 0.000219758。正谱相对旧行 24/24 改善，但对岭回归 13 胜 11 负，平滑组更差，未过分组门。应按快慢区间分层留出，并在相同先验和限幅下比较。
- [独立字节保留试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_byte_retention_20261229/README_ZH.md)中 16 份文本含 294,912 个常规目标。新读出配双状态、单指数和计数器时，作品等权 NLL 分别为 2.859554、2.859460、2.858621。前端较复杂的模型仍需和同一读出的廉价对照比较。
- [移动边界研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6bb277d16ff65ca9af6e193a53b8b6387b49552/research/hcsn_moving_boundary_20261218/HCSN_ARCHITECTURE_AND_TRAINING_ZH.md)把给定未来边界的首达预测、监督学习阈值和给定目标下的最优停止分开。接触条件本身不能证明全局最优，完整多模态设计须另查逐任务执行证据。

本轮另做了一个[六单元乘法构造](READY_PRODUCT_ZH.md)。两层 ready 子方程的稳态严格表示乘积，修改八个首层权重将 $xy$ 改为 $xz$，读出不变。4,913 个三元格点上 561 个锚点保持，4,352 个其余输出均改变。短保持时间会导致明显误差。这项结果只验证子方程上的有限代数任务。

## 与自注意力和替代模型的直接比较

| 问题 | 同组实测 | 决策 |
|---|---|---|
| 三流情感回归 | [MOSI 后续封存试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_sustained_20261128/mosi/RESULTS.md)在既有 BERT、声音和视觉特征上测 31 个视频共 686 个片段。180 CPU 秒档的视频等权 MAE 为前馈 HCSN 1.02560、同构 BP 1.02908、Transformer 1.00490、纯文本前馈 HCSN 0.98488。全流前馈与 Transformer 之差 +0.02071，区间 [−0.04496,+0.08148] | 在 MAE 1.20 门槛，三者端到端上界分别为 19.56、31.56、29.47 秒，全流岭回归只需 15.46 秒。门槛收紧为 1.05 后三者中仅 Transformer 三种子全过。预提取成本未计入，不能声称摆脱 BERT 或三流必优 |
| 量化音视频对 72 条文本评分 | [CREMA-D 全群体小模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_sustained_20261128/gpu_crema/RESULTS.md)固定 78 个更新时，物理模型与 SDPA 的 NLL 为 4.00030 和 3.95239。固定 12 秒优化时间时为 3.76122 和 3.56775，差值演员区间 [+0.08925,+0.29297] | SDPA 是此任务的强对照。时间与更新预算应同时报告。这是闭集检索，无法推出开放生成能力 |
| 短时序分类 | [PenDigits 汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/SEQUENCE.md)和[同预算对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/matched_baselines/FINDINGS.zh-CN.md)在 1,504 次 Adam 更新后，Flow、双接触精确矩、Transformer、GRU 的公开准确率分别为 95.693%、96.045%、96.369%、97.475% | 8 个位置的小型 CPU 实现使用已知公开集，Transformer 可双向访问。应将流式状态开销与任务准确率分开看 |
| 配对识别 | [RAVDESS 同台词和时间负控](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/av_review/DONOR_RESULTS.zh-CN.md)下 Exact 相对线性投影的真实配对正确率低 5.42 点。控制演员、情绪、台词和绝对时间后，预设交互差为 −0.78 点，置换检验 p=0.74354 | 多模态分支应保留跨样本替换、单模态和时间线索负控 |

## 对 Neuron 和 Cell 的后果

1. **按任务保留足够状态。** [群体可观察性摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/qualification/hcsn_continuous_20261127/EVIDENCE.md)中，两个已知矩相同的有限群体，在未来首达事件上仍差 4.94 个百分点。若需求是精确首达预测，应保留相应的分布或已证明充分的统计量。[RR-SNN V4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ebf4904448a37853aafc5533763170983f2dca21/research/rrsnn_v4/REPORT.zh-CN.md) 的 16 个活跃状态加两阶段恢复虽完成 80 个检查点和 960 份评估，相对预先指定 CTRNN 的合成效用差在测试与迁移上分别为 −47.84、−57.32 个百分点。扩充状态也须验证任务价值。
2. **分开内部目标与外部行为。** [自由边界控制器编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/hx_direct_gain_edit/README_RESULTS.md)通过 1,332 项数值检查，混合目标的物理边界拟合误差仍可达 0.37901503。[冻结表征读出比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/evidence/PAIRED_SCIENTIFIC_SUMMARY_SANITIZED.md)中的显式梯度 Newton-CG 仍需优化。任务报告需区分按规则填权重、用标签作解析求解、带优化器的前馈拟合及全部反向传播。
3. **给每次分化定义影响域。** [锚点反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/optical_review/guard/REVIEW.zh-CN.md)中 16 张锚图的 160 个分数最大变化只有约 1.56×10⁻¹⁵，校准正确数持平，外层正确数却从 339/360 下降到 333/360。[组内连续支持门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/optical_review/support/REVIEW.zh-CN.md)可以在互不重叠且每组只访问一次时保护组外原赢家，却无法纠正跨组误判。抬高组内分数还可能增加组外真类的负对数损失。原判决身份、概率质量和可修复范围应各自验证。
4. **把结论限定到实测边界。** 本次没有找到能单靠手写权重证明跨域全模态理解、自由生成、设备任务闭环或自主持续改进的对照。给定命题可直接编译，新的感知知识和新环境反馈仍需独立来源及前瞻性留出评估。

## 离线复核

在本目录执行。默认模式重算每张表的 SHA-256、引用关系、文档计数与每个引用原文的路径和 blob 对应。它不下载文件，也无法单凭清单保证远端引用始终存在。

```sh
python -B verify_index.py
python -B verify_index.py --head ebf490 --find 'billion_edit/RESULTS\.md$'
python -B verify_index.py --find 'hidden_solve/README'
python -B verify_index.py --pending
```

`--pending` 每棵未完成子树列一个公开路径和树 ID，可据此续查。`--git-dir` 后跟已有完整本地仓库路径，可额外用支持 `--no-lazy-fetch` 的 Git 遍历固定对象，核对已记录的树和路径。后者需要具备相应历史对象，当前环境未加载整库，未运行全对象复查。
