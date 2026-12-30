# 历史实验对干细胞架构的支持与反证

**优先采用双状态 renewal 作为共享时序基座，独立保存版本化角色读出和可回滚的专用子体。** [候选族复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/ARCHITECTURE_FAMILIES_ZH.md#L5-L18)给出的理由是接口、冻结输入下的可推进性与实物基础。现有消融还不足以按同预算任务收益把它排成全局第一。对精确事实查询，已有同信息字典能复现全部路径。对语音，简单时序对照仍有竞争力。若用大幅改写后的专用子体直接替代通用父代，还缺少旧能力保护证据。

## 证据范围

按[固定清单](history_inventory_ZH.md)顺序核对 4,167 / 4,167 个 Git 对象，含 4,056 份 Markdown 和 111 份辅助源码，共 32,105,401 字节，代表定位涉及 108 个尖端。UTF-8 解码失败 0 项。在 1,255 份文档中找到 5,049 个按文档与目的路径去重的相对记录链接，同尖端差异索引匹配 4,797 个，指向 3,992 个不同对象。匹配只核对链接所指对象的定位，未据此断言原始实验通过。

文中区分三层证据。带链接的历史实验数字来自原作者报告。这里重算了表内差值、加总和少数数值见证，核对了 PFT 原求解文件的身份。下文另有独立合成穷举与条件推导。未执行历史程序、下载新语料、重新训练、使用设备或验证生产权限。

## 先看能否改变任务结果

| 路线 | 支持证据 | 反证与采用边界 |
|---|---|---|
| [直接赋权小干细胞](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/README.md#L1-L32) | 1,144 个读出系数，4 个双状态通道、12 个记忆状态、11 个角色头。CPU 按明确公式写入系数，HIA 负责若干数值核 | 输入已是风险、证据、进度、不确定性、预算和时间。没有从原始感官自动推得这些量。分支和选头只能证明接口 |
| [无数据 HIA 首行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_learn_weight_hia_20261229/README_ZH.md#L16-L32) | 三档 F32 文件分别为 4,100、8,196、10,244 字节。各除以 4 并扣除一个偏置，正好是 1,024、2,048、2,560 个读出系数。12 槽总质量为 2⁴⁸，整除余下的 4 单位逐一分给前四槽 | 改写 PRED 首行及偏置，投影误差界没有覆盖后续全部层。不能把逻辑主干规模当成此次新增知识量 |
| [共享预算与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_stem_budget_20261229/README_BUDGET_ZH.md#L3-L13) | 两步乘三档，重新加总得到 3,200,929,960 次逻辑稠密乘加、748 次仿射调用、184 次原生状态推进。三档首步中断后均有恢复记录 | 最大档每步乘加约为最小档 9.89 倍。[另一组预算消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/dense_integration/DENSE_INTEGRATION_REPORT_ZH.md#L5-L35)里每档 96 个时点，完整主体与仅语义通道相对参考均零动作差异。两份报告使用不同父体，不合并成单一性能试验 |
| [Rust Cell 交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_handoff_20261229/README.md#L3-L22) | 相同父代产生原权重、读出改写、改写后复位三个后继。四档合计 12 个后继、32 次提交和 32 次重放。复位会改变主干状态 | 改写与未改写的同状态分支首帧仅改变零起算第 8 个读出。测试端口给出固定候选，所有分支只能暂缓，无自动采纳或外部动作 |
| [局部与全域近似](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_field_reduction_20261229/README_ZH.md#L64-L78) | 个别平衡点附近可以使用低维切线近似 | 对仿射替代，三点必须满足 F(v)+F(−v)=2F(0)。将原文 0.1B 首步 MEM 三个显示值代入，最大绝对误差至少约 0.025444，超过 0.01。不能把这点推广到任意非线性小模型 |
| [异构多 Cell 成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/452bdc162b5f4543e9b4c0204a658b54456eb142/tools/hcsn/identified_content_r13_20261101/native/HETEROGENEOUS_CELLS_ZH.md#L3-L7) | 对不同生成矩阵、每 Cell 116 个状态的 1、16、64、256 个实例做过八步数值核验 | 256 个实例分两个进程，单进程上限仍为 128。初始化加八步推进的原生 CPU 成本是缓存 NumPy 对照的 1.74–2.20 倍。该成本属于此生成元实现 |
| [支持保持与时间锚定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b35dc241271a111c27b1a5fea72ad0112b43cd1a/tools/hcsn/support_retention_r16_20261101/REPORT_ZH.md#L1-L9) | 历史已拟合模型上的压缩候选通过四项 0.01 非劣界，持久质量和时钟数组从 1,288 字节降到 296 字节，复算减幅 77.02% | 完整工作内存不在该计数内，CPU 成本门和原收益门仍未通过。没有依据据此认定直接编辑节省总训练成本 |
| [预测增量头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/prediction_residual_phase/README_ZH.md#L5-L27) | 对持续值基线，100M 已编辑主体标准化 MSE 下降 6.254%，原始 MSE 下降 0.628% | 标准化 MAE 上升 6.148%。对相同选头流程下的初始化主体，标准化 MSE 仅降 0.0666%。使用训练时间折选择，不能算纯知识赋权 |
| [新录音跨人测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_spoken_graph_20261229/fresh/README_ZH.md#L3-L25) | 0.1B、0.5B、1B 三折各得 269/360，原始模型 193 | 同预算双 EMA 也是 269，完整 DTW 是 276。0.1B 相对 DTW 修复 20、退化 27。只有 6 名说话人，旧开发集趋势未在新查询中保持 |
| [HIA 字节迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_hialex_transfer_20261229/README_ZH.md#L5-L24) | 候选在两仓对 PPM-C、PPM-D 的文件等权均值均改善 | 第二仓仅 17/32 和 19/32 文件改善，均低于 24。两仓候选损失比结构与 PPM 各半分别高 0.218336 和 0.285289 nats/byte。[在线择权](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_hialex_online_20261229/README_ZH.md#L3-L9)复用旧数据，只能作为探索 |

### 分化带来的真实取舍

[六图同装](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_sixgraphs_20261229/README_ZH.md#L3-L35)的六行任务表加总为 14,599 行。0.1B、0.5B、1B 单次布局分别正确 661、3,855、10,645 行。最大的单次布局容纳 21,967 个单值键。将 0.1B 的四套地址改为单套并允许最多四跳复用，槽位从 6,144 增至 24,576，覆盖相同的 21,967 键。循环子体、1B 单次版和全图字典各得 10,645 正确、1 错误、3,953 未答。

这次有效的是**共享地址和重复调用**。9,313 个不同程序合计 23,243 个单跳前向，每个程序约 2.496 次。每跳重置双状态，只传递实体段和下一关系。缩小参数的代价是更多调用，不能把该结果解释为隐状态跨跳记忆获益。该子体清除了大块原控制投影，必须把父代时序能力和子代图查询分别验收。原文另报取消来源隔离后发生跨图实体混入，支持保留来源与命名空间。

## 哪些反馈必须重跑

[四代事实补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_fact_feedback_20261229/README_ZH.md#L9-L46)每代新增 12、7、6、4 个键。每键写 196 个匹配和偏置位置、128 个值位置，共 9,396 个 F32 位置。结构化与英文净分增加 54 和 56，初代一次首缺并集也得到同样的 29 个键和分数。此处的收益来自补充事实。

在[随后四图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_pathquestion_20261229/README_ZH.md#L13-L45)中，冻结初代只能看见第一处缺失。前一跳补齐后，后代有机会看见第二处缺失。四图迁移合计 4,735 行，分数依次为初代 154、第一代 445、第二代 800、第三代 884、第四代 884。报告指出四代所有物理路径均可由同样规则的字典复现。原评分器的分隔符错误和更正过程也在[同一记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_pathquestion_20261229/README_ZH.md#L47-L51)保留。

| 迁移图 | 行数 | 第四代减冻结初代提议 | 第四代减等写量对照 |
|---|---:|---:|---:|
| PQ 两跳 | 918 | +15 | −90 |
| PQ 三跳 | 2,550 | +402 | +218 |
| PQL 两跳 | 762 | +8 | +6 |
| PQL 三跳 | 505 | +14 | +14 |
| 总计 | 4,735 | +439 | +148 |

**复算的敏感性。** 相对等写量，四图按图等权平均净分增加 0.005762。去掉 PQ 三跳，余下三图总计减少 70，等权平均减少 0.020814。该移除属于事后敏感性分析。它说明优势集中，不能当成新的独立试验。

**有限轮数命题。** 假设查询集合固定，每条最多 H 跳，地址由当前实体和当前关系确定。旧映射优先，外部来源对缺失键要么给出固定唯一值，要么永久不可用。每轮针对同一快照，同时加入各查询首个缺失且可用的键。容量充足，验收不拒绝，不删除也不改变旧键。

给出全部旧键和可用来源的并集，让每个查询走到结束或第一个永久不可用的位置，记沿途使用的新增键并集为 C。只增不改保证每次提议都位于上述路径上。若某条路径还缺可用键，每轮必加入其最靠前的一个，因此至多 H 个有效轮次便补完 C。若首轮已覆盖 C，再运行无新增键。若尚未覆盖 C，至少有一条路径将暴露新的可用键。这个条件决定能否找到新地址，不能保证这些地址能改善迁移任务。遇到容量裁剪、冲突投票、改写旧值或停用提案时，证明不再适用。

**本轮独立有限核验。** 两个实体、两种关系共有四个键。每键有五种状态，包含不可用、两种旧值、两种外部可用值。穷举 625 张表。起点任选、长度为 2 或 3 的查询共 24 条，每次选不同的两条，共 172,500 个配置。需要 0、1、2、3 个有效轮次的配置依次为 49,652、91,016、30,008、1,824 个。所有终态与按需读取的直接表相同。31,832 个配置必须多轮才能按给定规则补齐。这不是实际任务的发生率，也不涉及更新规则本身的学习。

[跨仓两轮权重编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_evolve_20261229/README.md#L28-L43)还提供了另一个检验。B 组的仓均召回比上一代高 6.45 个百分点，比父代高 7.14 个百分点，但相对父代按样本少对 1 条。若一个仓的提升恰为 50 个百分点，按表中保留两位小数的均值，剩余六仓平均差约 −0.0033 个百分点，舍入不确定度约 ±0.0117 个百分点。仅用最近反馈重建也得到逐位相同的权重。需将“使用了反馈”“需要多轮发现”“继承了更优编辑机制”分开验收。

## PFT 更适合作为写入与保护约束

1. [四步资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88414dda04443897def179754779aecdca6f0296/qualification/hcsn_closure_20261124/PFT_FOURSTEP_ZH.md#L3-L16)讨论的是冻结特征及线性二次目标，实际 A→B 候选仍被保持门拒绝。[三层有限编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_audit_20261219/stationary_reset_qvi/multilayer_edit_v1/MULTILAYER_RESULTS_ZH.md#L1-L12)的四个测试中只有两个非零有效编辑，另两个验证满秩强制零改动与违反保护会漂移。检查全部通过不能当作四次成功写入。
2. [图度量 v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/v2/GRAPH_EDIT_V2_REPORT_ZH.md#L3-L17)先生成真实存储数组，再按实际权重减去父代的精确有理差检验二次型。已重核[审阅记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/v2/ROOT_REVIEW_ZH.md#L3-L17)中的求解器 SHA-256 与同尖端 Git 对象一致。另用标准库将 binary64 的 10⁻³⁰⁰、10⁻²⁰、10⁻¹⁸⁰ 转为精确有理数，复算得度量乘增量平方为正且超过半径平方，但转成 binary64 后为零。只看中间浮点范数会放过超限改动。
3. [NDU 端点反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_parameter_field_ndu_20261229/README_ZH.md#L95-L105)保护 14 维空间中除第 6 维以外的 13 个基方向。两个端点的第 6 分量均为 1。给该坐标加 1/16 会让旧端点平方损失增加 1/256，重复 16 次累积偏移为 1。把旧端点加入保护集后矩阵满秩，非零线性改动不可达。若仍要求新值，需新增能区分端点的特征或改变目标。
4. [累计验收方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/sequential_preserved_edit_20261227/README.md#L8-L42)将增量限制在旧特征矩阵 K 的零空间，显式检查投影后不可达的残差、实际 KΔ 和改动半径。数值秩阈值可能放宽保护。它与[已核对的实现](history_python_ZH.md)对应，需由调用者提供目标及评价器。
5. [独立保护迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_guard_confirm_20261229/README_ZH.md#L20-L61)在 A 的 77 个终点都能保持赢家，但三档在 B 的 82 个终点改选 10、17、14 个，在 37 个未见终点改选 8、15、13 个。90% 保持门最多允许 8 和 3 个。六个子判定全部超标。[原事后方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_guard_merge_20261229/README_ZH.md#L1-L6)与[条件不可行下界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_guard_confirm_20261229/A_BOUND_ZH.md#L3-L12)均不能替代该迁移失败。终点改选衡量合同变化，未测真实意图分类准确率。

## Theta 的适用域

[24 组未知正谱](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_theta_hidden_20261229/README_ZH.md#L25-L60)的可见观测用于求解，属于条件化读出编辑。按报告显示值重算，正谱相对有符号 ridge 的 SSE 比为平滑组 1.624、粗糙组 0.428、总体 0.575。仅看区间内插值，24 行没有一行获胜。其误差平方和虽小，仍约为 ridge 的 2,854 倍。不能以总体平均替换分组反证，也不能从合成日期外推真实传感器收益。

[整数前缀编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_theta_prefix_20261229/README_ZH.md#L7-L27)针对排序后的单调核和两个锚。给定质量守恒且前缀和误差为 E，分部求和将读出误差写成各前缀误差乘相邻特征差之和，因而绝对值至多为 E 乘特征总变差。对 [0,1] 单调列，总变差至多为 1。任意无序递归状态未必如此。在同组 8,192 个日期中，前缀优化相对上次两项配平的最大偏移与目标 SSE 分别减少 91.64% 和 52.66%。前者是相对选中浮点行的偏移，后者针对同一合成目标。

[双谱时钟与噪声分析](theta_probe_ZH.md)进一步说明，两个快模态在某些时钟上完全混叠。额外测量若不能改变可观察的信息，就不应继续增加相同的读出试验。需要保存实际时刻、检查量化后的可辨性，并在旧锚、真实任务与廉价替代上单独验证。

## 复现与误报边界

按[队列生成器](history_evidence.py)和[历史清单](history_inventory_ZH.md)固定输入。CACHE 按 Git ID 提供原始字节，另需同一索引中的 PFT 求解器对象。否则不应声称已经复核求解器身份。默认要求全部入列对象，指定正整数可复核前缀。下列命令复现本报告版本。

~~~sh
python3 -I -B history_text.py "$TEXT_QUEUE" "$CACHE" "$INDEX_JSONL" /tmp/recheck_text.json --limit 4167
cmp /tmp/recheck_text.json history_text.json
~~~

[脚本](history_text.py)与[索引](history_text.json)的 witnesses 采用从 1 起算的队列序号、主题号和行区间。主题号从 0 起算，依次对应 topic_keys。行区间仅定位首次出现的术语或局部数字加比较、正向词、限制词、留出词。Markdown 正文排除围栏代码，表格逐行、段落至多六行，最近标题可提供局部语境。辅助源码仅供定位。否定、引用、别名和多项对照可能造成误命中。链接在同一尖端差异索引中未匹配，可能因为对应文件和基线相同，不能直接判为缺失。未输出语料和文档原句。
