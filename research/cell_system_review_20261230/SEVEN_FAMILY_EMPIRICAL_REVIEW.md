# 七族职责与多代学习：固定快照实证审计

审查日期：2026-12-30。固定 main：`2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`。固定 robust-credit：`f564ad396e3142fa306b6a40305c6c24b33f539d`。

**结论：历史材料包含真实模型推理、实际拟合、版本选择、后续使用及部分冷恢复，也有局部预测和工程改进。关键多代试验没有证明改进器持续变强。最新八代结果尤其不是“完全没有收益”：它比冻结路由多答对 25 条；但比同信息强对照少 15 条，且外层速度继承与重置在全部提交动作上严格不可区分。**

这是对已归档文档、JSON 摘要和有限入口源码的历史读取。本次没有重新赋权做数值 probe，没有训练、运行模型、执行 HIA 或重跑测试/实验；没有声称全分支所有结果已复现。以下“通过”“运行”“采用”均指相应历史记录。原作者跨机器复算同一输入的记录不增加独立样本数。

## 1. 两个快照及证据范围

- 固定 main 没有 `research/seven_cell_robust_credit/` 目录。以下该路径下的结果属于固定研究支线，不能直接标为 main 已合并的生产能力。
- `CELL_STATUS.md` 是不断追加的历史综述，其 REG127 所核对的主干为 `a09f6a41`，不是本次 main。不能把其旧分支扫描、测试数或缺失声明直接套到新 main。
- 本次另外读取两固定快照的 Agentd 入口：`src/main.rs` 的 SHA-256 相同，均为 `00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319`。main 的 `config.rs` 默认 `intelligence_invocation_provider=None`；支线还默认 `learning_runtime=None`，并提供显式安装函数。结合 [REG127 入口审查][R127]，默认命令行与显式宿主安装应分开报告。
- 本次按职责整理任务证据。各研究使用的模型、宿主和版本不同，不能将七行拼接成“一套七族神经 Cell 已在同一普通生产请求中完成多代学习”的运行记录。[CELL_STATUS][CELL]

## 2. 逐族证据矩阵

| 族 / 任务对象 | 实际模型或学习器、HIA 职责 | 正结果与负结果 | 版本 / 采用范围 | 对照与成本可比性 | 是否识别改进器增益 |
|---|---|---|---|---|---|
| **PERC：短评输入、来源与标签时序**。UCI Amazon/IMDb/Yelp；Cornell 迁移。[R121]、[R124] | 600 条训练的 TF-IDF 逻辑回归；实际本地 llama-server 运行固定 Qwen2.5-0.5B-Instruct Q4_K_M。模型输出冻结，来源层去重、保留题号、隔离标签。 | REG121 取得 1,296 条双预测；REG124 排重后保留 10,626 条，T 为 1,026 条、后续八代用 9,600 条。协议与真实输入链可用；公开语料可能与预训练重叠，领域标签也不是新学出的感知语义。 | 基模型冻结；没有跨代更新 Qwen 权重。 | 路由共享两侧已付费预测。REG124 整批基础预测 CPU 2,741.140 秒，不能把最终只选一侧的次数当成只运行了一侧。 | **不涉及。** 支持输入与可见性工程，不证明新感知学习器或跨模态能力。 |
| **MEM：地址读出、版本历史、修订和撤销**。[R100]、[R104] / [S100]、[S104] | REG100 实际优化符号余量，L-BFGS-B 更新参数；REG104 用 64 维地址、偏置和六位参数读出，最小范数拟合；HIA 承担整数读出，V6 宿主管来源与版本。 | 128 个新种子都写到 80 行，0 个写到 128 行。REG104 三种读取器各 6,912 次暖读及 6,912 次新进程重开后读取通过，并覆盖修订、冲突、撤销与发布中断。参数记忆容量与权限/来源正确性须分别看。 | REG104 有三个修订版本；每次从合法数据重新拟合，不继承前代权重。冷读阶段是新进程依次重开 48 个作用域，不是每次读请求都新进程。 | REG104 暖读 CPU：精确表 2.302 秒、浮点 5.457 秒、HIA 6.026 秒；冷阶段同样 HIA 更贵。REG100 各方法停止位置不同，成本不能直接作等工作量排名。 | **否。** 有真实参数写入及可恢复读出，未证明替代精确表的净优势，也未识别学习规则继承收益。 |
| **PRED：按单题置信信息在两个冻结分类器间选路**。[R123]、[R124] / [S123]、[S124] | 旧校准 192 条；HIA 边距秩加权，外部对照实际拟合逻辑回归、ExtraTrees、近邻。预测的是应选择哪一方；不是重新训练基础语言模型。 | UCI：HIA 314/389 分歧题、926/1,064 全题，高于固定单分类器的原始正确数，但逻辑回归为 315/389、927/1,064。Cornell：HIA 784/1,026，Qwen 单独 681，树路由 790、逻辑路由 789。两个预定主判断均未通过。 | 固定一次路由 / 迁移；没有跨代采用链。 | 同校准标签与基础输出；未对齐总 CPU。REG123 路由逻辑回归拟合/预测约 4.5–5.8 毫秒，HIA 规则连参考核对、消融等约 408 毫秒，计时工作范围不同。 | **否。** 单题信息和互补预测有价值；不能把该收益归因于 HIA 语言或改进器本身。 |
| **CTRL：真实 Rust 终端头选择 read/Qwen 或 abstain/文本分类器**。[R121] / [S121] | 实际 Agentd 表格头训练和终端选择；真实模型在前置预测阶段运行，测试内部响应受控。HIA `routecut` 在独立计分阶段核对动作公式，未替代 Rust 当时的决定。 | 24/24 组完整完成，11 次切换提议、1 次采用、23 次保持。C 实际 10/24，B 多数 15/24，固定 Qwen 13/24；唯一采用把 C 改错。延伸 245 题复用各组路线，不是另做 245 次终端试验。 | 24 组单次选择，不是 24 代。每组含确认前及关闭后恢复。 | 最多同组 8 个反馈；实际路径另花 264.864 秒子进程 CPU 及恢复成本，对照仅离线计分。未逐秒配平，总成本不会改善已经为负的正确数差。 | **否。** 证实训练—选择—使用链能执行，也揭示候选生成和门控的可达性限制。 |
| **ACT：签名交付、并发恢复、真实本地模型回环**。[R96]、[R118] / [S96]、[S118] | 真实服务/签名测试入口；REG96 相同 16 条合成输入的四对批次；REG118 本地 Qwen 真实生成 READY，函数调用为 0。日历路径使用表格头。 | REG96 128 路均完成 B1/B2/C/冷读，候选均值 10.587→9.318 秒，四对都更快；八批全部未达 4 秒。日历 C 3/8，损失 320，而全读损失 160；只读 READY 是有效 smoke，不是开放行动能力。 | 日历 4 采用、4 保持及 16 次恢复；并发重复批次不构成 128 个独立学习样本。 | REG96 两端各 0.25 CPU、2 GiB、零交换、256 任务，约束明确相同；首次 B 平均已 5.183 秒。Qwen 只读两次没有学习。 | **否。** 工程加速与动作执行有实物，时限及实际业务收益分别失败/未证。 |
| **VERIFY：来源、反馈承诺、使用版本和失败恢复**。[R119]、[R127] / [S119] | 同树包级测试、回执/时序/版本重放、受控角色签署；没有独立第三方机构。 | 478 过、13 跳过是该历史测试树结果。另六批诊断 82 路全部止于首次 B 前；修复提前释放资源后，最后 16 路仍因无效响应帧失败。REG121 归档检查拒绝 888 个变体。 | 测试通过数不能相加成跨版本能力数；角色密钥和测试进程由同一操作者掌控。 | 能验证列明合同和故障路径；独立算法读取同一历史不等于数据独立，缺失签名/临时账本也不能凭摘要补足。 | **不构成。** 提高可追溯性，不自动证明评价正确、任务因果收益或普通服务已装配。 |
| **LEARN：八代 Cornell 路由，内层专家错误与外层学习速度**。[R125] / [S125] | 8 个实际拟合/构造的专家，3 个固定速度 `63/64,7/8,1/2`；继承错误计数，固定外层折扣 `7/8`；HIA 做有界距离和表决，宿主拟合、版本化及选优。基模型冻结。 | 3,250/4,160，胜冻结 3,225；输直接采用 3,260、全 A ExtraTrees 3,265。最终旧题 2,849/3,640，较自身历史加 23，但双清 2,854。主 gate 失败，生产父代保留。 | 8 代，采用第 3、5 代；版本轨迹 `0,0,3,3,5,5,5,5`。属于研究脚本的选版，不是默认 Agentd 连续八代生产学习。 | 同旧校准及逐代 A/B、同基础输出；各路径共用特征、专家和版本，实际费用未严格配平。每台训练 CPU 15.702 / 17.280 秒，另有先付基础推理和选择/冷读费用。 | **外层不可识别。** 清空外层后全部提交动作、选择和保留一致；内层历史有局部收益，但未胜强对照及保留门。 |

## 3. 多代学习不能只看最后一个总分

| 历史试验 | 真实对象 / 学习变化 | 正结果 | 负结果、强基线及采用轨迹 | 改进器识别结论 |
|---|---|---|---|---|
| **Agentd 两轮实拟合**。[AG] | 真实 Agentd/App Server、本地请求、严格两动作表格头；回复和评分键由测试代码固定。 | 两条受控场景均完成两次迭代及两代记录冷读。 | 一条采用→保持，另一条保持→保持；第二轮均是 NoUpdate。后一场景 C2 仍错，没有实测第二次新模型采用。 | 证明工程连续性；同一个固定更新器重拟合两次，不识别改进器升级。 |
| **四代城市时间序列**。[LR]、[LS] | 六个数值预测头、固定候选/适配器、实际 GEPA 0.1.4 查询及有限调度；每代重新拟合，继承惩罚中心。 | 6,039 个后续题，Brier 0.158542 vs GEPA 0.161430，相对降 1.7893%；删任一站后主预测差仍正。原 `lineage_score.json` 为 `forecast=true`。 | 重置保留差额 94.39%；第 2 代输出不变，第 3 代同父本互换的新任务与旧题均退步；`transfer=false`。专用调度胜原 GEPA 进程成本，但给单头相同调度后混合 CPU 比为 1.064–1.101 等，优势不再满足原成本门。 | 有受限预测与调度优势；没有连续继承增益。不能外推为普遍战胜 GEPA 或开放 agent。 |
| **REG108 八代代理档案选择**。[R108] / [S108] | 在已有软件代理结果上学习矩阵和混合权重；外部逻辑回归/ExtraTrees 真拟合，宿主执行搜索，HIA 实际复算混合。没有重新运行当年的原代理任务。 | 主组继承 Brier 0.1222297，好于逻辑回归 0.1282871、树 0.1349390；继承两部分确会改变预测，可做消融。主组 35 个后续决定为 18 改动、17 保持。 | 固定 64 的 Brier 0.1220037 且更便宜，实际成功 30/115 vs 继承 26/115；只清权重也更好。旧题主组退步；题目覆盖未过门。两种原代理预算组必须分开，不合并分数。 | 输出差异可识别，但没有稳定净优势；预测更准不能替代真实选中任务收益。 |
| **REG112 跨来源六代**。[R112] / [S112] | HCAST 拟合/调参、SWAA 留出转移；混合权重和历史矩阵，实际 HIA 混合。第 4、6 代改动，其他保持。 | HCAST 最初旧题 Brier 0.139551→0.113422；生成过与重置不同的中间规则。 | 旧题选择成功 12→10。末代 SWAA 全预测 1，17 组全并列，成功 260/264；逻辑回归达可行上限 264。HCAST 继承 68/96，近邻 73/96；继承 Brier 又劣于清矩。末代与重置完全相同，`accepted=false`。 | 中间机制差异不等于末代能力差异；饱和消除了辨识，强基线达到上限使严格超越不可能。 |
| **REG125 八代短评选路**。[R125] / [S125] | 真实冻结 Qwen + TF-IDF 输出、实际专家拟合、固定双层更新；C 后揭示。 | 两次实际采用各在当前 C 多答对 4 条；最终旧题较自身历史加 23。 | 8 代 2 采用、6 保持；总分低强树模型 15，低直接采用 10，保留低双清 5。 | 外层继承在该试验中严格不可识别；不能把额外 A 标签和专家拟合的收益记给速度继承。 |

“同预算”需要逐项说明。REG108/112 约束了标签、选择器上限和档案访问，不能推出原代理/原模型的历史执行费用相同；REG125 同信息但未逐路径配平 CPU；REG96 是工程资源约束明确相同的比较；四代 GEPA 结果还取决于对照是否获得相同调度优化。上述对照不能互相替代。

## 4. REG125 的关键负结果来自机制，不只是总 pass

每代 360 条 A 分成 224 条 F 和 136 条 L，320 条 B 只做采用判断，520 条 C 最后计分；固定 T 不参与八代。旧校准 192 条不变。A 的候选学习状态即使未被采用也继续保存在研究侧，因此“学习状态继续累积”与“已部署版本采用”是两条历史。[P125]

原始 `reg125_score.json` 的 gate 为：`best=false`、`both=true`、`own_retention=true`、`reset_both=false`、`reset_rate=true`。原始选择检查摘要再次列出同一版本轨迹和 C 分数。仅查看 `both=true` 会漏掉最强对照与保留失败；仅查看 `passed=false` 又会漏掉真实采用和局部保留改善。[S125]、[SC125]

| 路径 | C / 4,160 | 实际采用次数 | 最后旧题 / 3,640 | 最终版本在旧面板的最差变化 |
|---|---:|---:|---:|---:|
| 双层继承 | 3250 | 2 | 2849 | 0 |
| 只清外层速度错误 | 3250 | 2 | 2849 | 0 |
| 双清 | 3241 | 3 | 2854 | −1 |
| 全 A ExtraTrees | 3265 | 3 | 2856 | −2 |
| 冻结第零代 | 3225 | 0 | 2807 | 0 |
| 每代直接采用候选 | 3260 | 每代换入 | 2849 | −5 |

**外层不可识别有输出层面的证据。** 八代末外层误差极差最多 4；最大整数权重为 426,046，小于半数 524,288。三个权重各小于半数时，严格过半表决恒等于普通多数。清空外层不改变内层更新，故任何 B 标签下两组选择历史也相同。`reg125_tie.json` 记录 `strict_win_possible=false`，覆盖 2,048 个专家掩码及 53,760 个跨版本位置；后者重复使用 6,720 个 B/C 题目，不能算成额外独立样本。[T125]

历史文件保存的是专家动作掩码、训练资料、计数和权重，并未将每个树拟合对象或神经网络权重保存成通用模型检查点。其“冷读”按旧专家的冻结动作重建 C，不应扩写成任意新输入上的全模型独立恢复。[R125]

## 5. REG127 / 128 / 129 / 130 分别是什么证据

| 条目 | 固定快照内实际内容 | 结论与限制 |
|---|---|---|
| **REG127** | 对两个明确旧快照的启动路径审查；支线显式配置、真实两轮测试及发布目标组合入口。 | 默认 CLI 不是完整生产学习入口。显式宿主和测试有真实接线，不能说没有任何可用执行路径；也不能把 test pass 当默认部署完成。本次 main/支线入口字节一致，默认 provider 仍空。 |
| **REG128** | 对已冻结 REG125 输出的有限动作空间上界；三速度、非负归一化外层权重最多十张表。归档 JSON 有前向/反向结果。 | 固定 B 门，即使未来全知挑外层，最高 3,257，仍低树模型 3,265；加保留约束最高 3,256。自由采用的 3,286 / 3,278 用到未来 C，仅为诊断上界。不能靠提高现有外层权重精度越过该样本上的限制。[R128]、[S128]、[C128] |
| **REG129** | 在已知 6,720 个 B/C 结果上作均匀无放回重分区的精确条件期望，不重新训练。 | 继承期望 3268.691708，树 3273.407444，仍差 4.715736。直接采用的期望 3268.571429，反而略低于 B 选择；原 C 上直接采用多 10 条不能推出普遍取消 B。该分析不产生新独立测试集，也不能据此为新门调参后宣称泛化。[R129]、[S129] |
| **REG130** | 在该固定 branch 中仅找到 `REG130_PLAN.md`，没有 reg130 结果文件。 | 是无所有者空库模板 R/T 的预登记，要求四批 T 各自 ≤4 秒且保持全部验收。不能列为已运行、已提速或已通过；REG96 与 REG119 的失败仍保留。[R130] |

## 6. 对下一步的实证要求

现有材料支持保留 Cell 的状态、提案、采用/保持、版本和冷恢复接口。下一轮应围绕已经辨识出的具体缺口开展，不能只增加代数或再扫描同一外层权重：

1. **先确保改进器会改变可执行候选。** REG125 的外层处于同一多数表决区域；REG112 的末代饱和消除排序信息。新规则应在标签揭示前展示与重置/冻结对照的可区分输出，再在独立任务评价。
2. **保留强且便宜的基线。** 精确表、单模型、逻辑回归、全 A 树模型、固定 64、直接采用和相同调度对照都改变过结论。相同可见信息不等于总计算费用相同。
3. **把业务收益和恢复成功分开。** CTRL 的 24 组完成、ACT 的 128 路完成以及 VERIFY 的包级通过，都与任务收益或时限失败同时存在。
4. **区分研究候选谱系与生产采用谱系。** REG125 的第 3、5 代采用不是默认 Agentd 两次生产采用；现有 Agentd 两轮实拟合的第二轮均未采用新模型。需要同一实际任务入口、真实评价资源、版本消费与冷恢复证据。
5. **改进器增益仍须同父本互换与外层独立任务。** 四代时间序列已有这种检查且失败，不能用较大的整体预测收益冲销。下一代更新器的任务样本效率、实际净收益和旧能力保留，应与冻结及重置更新器一起计费比较。

## 7. 选取的原始摘要身份

以下为本次从固定 Git 对象读取的 SHA-256，便于区分历史字节与后续修订。没有运行摘要所指向的核验脚本。

| 摘要 | SHA-256 |
|---|---|
| `reg125_score.json` | `5bde2b74d00cd440537e478862938b53bbbf31ae08355ef6f92b5bfa4ce9081e` |
| `reg125_selection_check.json` | `db26cd879b479a85fc9faf19ab9ec4f37fcd5cb45bff93bd3ff2bcbfce6ffdf2` |
| `reg125_tie.json` | `ef2005590a5db6f95af15bc270262fadb437eaab9d363dcd671fc89d081bc9e7` |
| `reg125_cost.json` | `ac426b9c2e6e98051444510c9cfe553f05294e174a87c7b0b413f46e52f13539` |
| `reg108_score.json` | `9c85509545b690314d54672daed8f6abf294c489f3be5d6ef67643d98db5b18e` |
| `reg112_score.json` | `c3fe39f1b0ee138e52ebc4667300289a8694d5b5ecdd118e941bb988bc176263` |
| `reg128_ceiling.json` | `c09e474f6815a38b17e198108bed438ad680159df54af22f9fff656a0ba6f9ec` |
| `reg129_repartition.json` | `72b5006394e1041f8389e019a91fd716265991bbc54a826390d33d8e8fefa793` |
| `lineage_score.json` | `7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85` |

[CELL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/CELL_STATUS.md
[AG]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/AGENTD.md
[LR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/LINEAGE_RESULTS.md
[LS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/LINEAGE_SPLIT.md
[R96]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG96_RESULT.md
[S96]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg96_paired.json
[R100]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG100_RESULTS.md
[S100]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg100_summary.json
[R104]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG104_TYPED.md
[S104]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg104_run.json
[R108]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG108_RESULTS.md
[S108]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg108_score.json
[R112]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG112_TRANSFER.md
[S112]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg112_score.json
[R118]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG118_LOCAL.md
[S118]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg118_review.json
[R119]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG119_PROVIDER.md
[S119]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg119_suite.json
[R121]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG121_RESULT.md
[S121]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg121_score.json
[R123]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG123_RESULT.md
[S123]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg123_score.json
[R124]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG124_RESULT.md
[S124]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg124_transfer.json
[P125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_PLAN.md
[R125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_RESULT.md
[S125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg125_score.json
[SC125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg125_selection_check.json
[T125]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG125_TIE.md
[R127]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG127_ENTRY.md
[R128]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG128_BOUND.md
[S128]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg128_ceiling.json
[C128]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg128_condition.json
[R129]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG129_SPLIT.md
[S129]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg129_repartition.json
[R130]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/REG130_PLAN.md
