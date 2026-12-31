# 历史分支中的源代码、数值记录与新增研究

**本轮选型保持输入条件化的双状态核。** 用其表示可衰减的事件状态，用有来源和代次的稀疏权重表示需要逐项更正的事实。单条事实更改会影响哪些答案，取决于实际寻址和路径依赖。局部写入的物理大小无法给出语义影响边界。没有全局最优性或通用能力结论。

## 范围与独立核对

[先前列出的分支](../history_audit/HEADS.tsv)固定了 264 个相关头。沿当时的 12 类入口扫描 [725 个不同树对象](../history_audit/CHILDREN.tsv)。本轮不再限制为文档。仍未覆盖未命名入口、入口的三个独立根文件、任意历史祖先或不可见仓库。与主线和早先文档有大量重叠，不能相加。

- 首次通过 GitHub 逐树读取递归结果，按内容对象去重。另将相同树的原始内容取到一个空的 Git 对象库，逐项核对根树标识、递归项目数。第二条路径不检出文件，重新计算排序和分组。两份有序清单的每个字节相同。共 183,608 个树内项，162,733 次文件出现，46,476 个唯一 blob。[INDEX.json](INDEX.json) 给出三个清单的摘要。顺序按子树清单、树内 Git 路径和首个后缀归类。SIZE 文件只记录按对象 ID 排序后的预期大小和类号。
- 另取原始文件对象，逐件核对声明类型、大小、Git 头加未压缩字节构成的 ID，再记 SHA-256。只对无 NUL 的严格 UTF-8 文件搜索 22 类主题。不运行这些代码，不解包文档中的二进制，不用关键词替代方法评估。完整对象校验和原始 TSV 只保留在复核环境，发布可重建的程序与整表摘要。
- [源代码类](SOURCE.json) 10,500 个，79,394,207 字节。[文档和数据类](DATA.json) 25,288 个，539,126,722 字节。两类全部可读。[其余类](OTHER.json) 10,688 个、4,190,081,937 字节。其中 564 个可读，7,392,000 字节，276 个主题命中。三组实际未压缩对象共 4,808,602,866 字节，36,352 个可读文本、625,912,929 字节，26,400 个至少命中一类。10,124 个不满足严格文本条件的对象只核对身份、大小和摘要，未作语义判读。
- 第一次用 Git 批量查询缺失树时超时。改为每组最多 100 个树直接请求，再作独立比对。改动不涉及清单或主题词。其余类所有批次到齐后，末尾的整组元数据检查超过 120 秒。在隔离裸库对 115 个包构建 multi-pack-index，随后用 scan.py 对全部对象逐项重读验证。复核命令为整组元数据检查留出 1,800 秒，仍以实际逐字节验证为准。

| 命中项，可重叠 | 代码 | 文档与数据 |
|---|---:|---:|
| 任一关键词组 | 7,877 | 18,247 |
| 直接改写、闭式等 | 350 | 1,230 |
| HIA 或定点等 | 1,498 | 2,854 |
| θ 记忆或正谱 | 30 | 145 |
| 参数场 | 125 | 355 |
| 指定运行时接口标识 | 129 | 91 |
| 改写、θ、参数场、神经元或细胞、RSI 五组同时出现 | 1 | 8 |
| 运行时标识和手填或无梯度标记 | 0 | 4 |

## 交叉检查为什么改变验收方法

唯一五类同现的代码为 renewal_organ_20261229/history_text.py，本身是材料清点程序。四项接口与手填同现的材料包括同一 [RR-SNN V4 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c440d2baff9c2befaef3ea96148b77f2ae3582b6/research/rrsnn_v4/REPORT.zh-CN.md)和[模板](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c440d2baff9c2befaef3ea96148b77f2ae3582b6/research/rrsnn_v4/REPORT_TEMPLATE.zh-CN.md)。该项目完成检查点和正式评估，但报告明确拒绝该候选晋级。另两项为[规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_rsi_stem_20261227/audit/main_74e9f8c_followup/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)及[构造产物准入说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/DIRECT_CONSTRUCTION_ADMISSION_ZH.md)。后者区分普通后继不能换共享基座、未变部分可以克隆，以及后续单独完成的冷加载。因此后继实验必须确认真实参数所有者和使用方，不能从命中数推断端到端实现。

[架构专项审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/ARCHITECTURE_AUDIT_ZH.md)把事件骨干、低预算策略、已知动力学控制和首达分布区分开。[证据汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_evidence_20261228/PROGRESS_ZH.md)在四路选择推荐小型双时钟，对需要完整头部和首层改写的场合采用小档全宽模型。[两态设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa872689f89d696e7b8da4b7a3a2803a63984a36/tools/hcsn/renewal_organ_20261229/ARCHITECTURE_ZH.md)与[θ 的正谱界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa872689f89d696e7b8da4b7a3a2803a63984a36/tools/hcsn/renewal_organ_20261229/THEORY_ZH.md)分别约束事件和低通回放。两种方法均不能凭衰减状态保证任意久远记录的精确复原。当前据此将长期事实存为可冲突、可撤回的有类型行，短期读出另由时钟更新。

## 本日增量

[两次读取](BRANCHES.tsv)从 2026-12-30 17:18:37 UTC 到 18:50:00 UTC。逐个比较 265 个含 HCSN 的分支头，变化四个，排除本实验分支的自增量。对其余三个沿不同子树递归比较，未接受 GitHub 截断的目录页。共 536 个变化路径，无删除，79 个 Markdown 和 457 个其他文本。首遍按 GitHub 对象标识和 UTF-8 文本计 6,457,068 字节。按目标对象去重后，[第二条路径](MOVES.json)核对 535 个不同 blob，6,455,934 字节。增量原始输入不并入前述 725 个子树的计数。以下是对外部提交的审阅，单独说明实际复跑。

| 范围 | 原头 → 新头 | 新增 | 更改 | 读取字节 |
|---|---|---:|---:|---:|
| 移动端 | 3c6601d57 → 67fb8de31 | 55 | 15 | 1,743,353 |
| 语义基座 | ef178f919 → bc3e1dfd8 | 236 | 2 | 2,054,041 |
| 时序器官 | 97b046b48 → 1602f81f4 | 226 | 2 | 2,659,674 |

- [017 构建说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67fb8de3137f1a30db3263fd12be750036d8225f/tools/hcsn/mobile_razr_20261227/BUILD_017.md)要求冻结 016 JAR，编译五个家族并复用其余字节。不能从 Java 源文件数推断已经可以独立构建或已经安装。
- [四语意图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc3e1dfd8f0a6e769f32ffa89d62ead19ee01909/tools/hcsn/grounded_stem_20261230/MASSIVE_RESULTS_ZH.md)同时正确 777/2,974，一致非空的 887 组里 110 组同时错。[同任务保留](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc3e1dfd8f0a6e769f32ffa89d62ead19ee01909/tools/hcsn/grounded_stem_20261230/ROLE_INTENT_RESULTS_ZH.md)显示 BANKING77 限定四类从 126 到 128，分母 160，CLINC 却从 1,842 到 1,719，分母 3,000。[操作系数改写](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc3e1dfd8f0a6e769f32ffa89d62ead19ee01909/tools/hcsn/grounded_stem_20261230/BIND_RESULTS_ZH.md)实际改变 48 个数值，另 51 类出现 30 个额外错分。因此不把投票的一致性、物理回读成功、跨来源其中一组提升视作发布门。
- [第六组语音](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1602f81f481a6ffb55f9b751929f290f7c4794a5/tools/hcsn/renewal_organ_20261229/results/filmsixth/SIXTH_RESULTS_ZH.md)联合正确 690 到 692，改对 4、改错 2，分母 768。集合正确 681 到 682。块置换双侧尾概率分别为 0.6875 和 1。[五代读头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1602f81f481a6ffb55f9b751929f290f7c4794a5/tools/hcsn/renewal_organ_20261229/VOICE_NATIVE_ZH.md)有 49×375 的 F32 关系矩阵，还需要原声学权重、主体定位与图，不能把这一小块当作完整语音模型。
- [编译恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1602f81f481a6ffb55f9b751929f290f7c4794a5/tools/hcsn/renewal_organ_20261229/results/hiarestore/HIA_RESTORE_ZH.md)给出 75 个依赖的范围。已利用这份清单在[独立的动作程序](../action_native/README_ZH.md)上编译、链接、比较原生调用。该复跑不包含外部语音、设备及意图模型。

## 主线后续取样

截至 2026-12-30 19:32 UTC，主线从 [db55ef2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db55ef2e792dd03a86b890ce6ad3e177fbaa083f) 前进到 [8f76f94](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8f76f94205906ce70aeb6d8c558cb5b1524d609b)。相同递归差分法只见一棵新增的[三成员计算选择子树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/)。该组共 666 个文件、24,237,822 字节，按标识排重的 [614 个对象](MAINEXT.json)均已按原始字节验证，合计 22,846,453 字节，全部无 NUL 且能解为 UTF-8。HCSN 相关命中 59、HIA 相关 4。没有发现默认执行路径的变化。这里只在增量内部排重，未与所有历史对象做差。

[该组公开记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/README_ZH.md)有 25 次神经前向、1,600 个事件和 243 个封存后的参考标量。两次原生尝试中，一次在已计工作后发生持久化失败，另一次失败的总工作未知。普通 one_native 分支未覆盖。该记录支持一个固定窗口的功能判定。不能用未测成本为零的假设推导吞吐优势或净值改善。此处未运行上游程序，也未载入原生私有资产。

## 后续分支复查

2026-12-30 20:09:48 至 20:11:38 UTC 再次逐头读取 265 个含 HCSN 的分支，无缺项。相对 18:50 UTC 的采样，除本研究分支外仅下两项变化。合计 364 个不同目标对象，47 个 Markdown 和 317 个其他文本，两条取数路径的总字节数均为 4,270,362。原始对象的 [扫描记录](MOVES2.json)有 193 个任一主题命中。下列为审阅外部工作的结论，未替代本分支复验。

- 语义基座 bc3e1dfd8 到 e588eeac4，158 个新增、2 个改动。[闹钟服务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e588eeac47fb557a75d06c545816419341d9cbd7/tools/hcsn/grounded_stem_20261230/ALARM_RESULTS_ZH.md)三语共四块未达到其交付门，同信息的独立规则各块效用更高。[库存任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e588eeac47fb557a75d06c545816419341d9cbd7/tools/hcsn/grounded_stem_20261230/mobile_next_quantity_report.md)修复了相对增加和绝对设值的特征混同，回归例从 41 分别变成 45 和 4。已用旧失败样例，因此不计为新独立验证。
- 时序器官 1602f81f4 到 e374ddf6b，202 个新增、2 个改动。[两列并存](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e374ddf6bc4c022cd9ee9cd7e706740fbbd6311a/tools/hcsn/renewal_organ_20261229/PROCESS_FULL_ZH.md)在三档完整模型保留词码和过程门，三档均对 4,096 个有序组合取整正确。0.1B、0.5B、1B 这项 CPU 前向分别为 30.49、128.65、237.57 秒。新增物理坐标不能换算成相同数量的独立知识。输入特征由外层选择。
- [HIA v9 的双词时序编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e374ddf6bc4c022cd9ee9cd7e706740fbbd6311a/tools/hcsn/renewal_organ_20261229/results/temporal/TEMPORAL_EDIT_ZH.md)直接计算 4,096 个编辑掩码的可行性。保护其他 4,093 个地址时，单头无解，限定代价的双头有三个最优解。[九室访问史](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e374ddf6bc4c022cd9ee9cd7e706740fbbd6311a/tools/hcsn/renewal_organ_20261229/results/room9/ROOM_NATIVE_ZH.md)以编号表达有限访问次序。[设备复演](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e374ddf6bc4c022cd9ee9cd7e706740fbbd6311a/tools/hcsn/renewal_organ_20261229/results/storyapp/STORY_DEVICE_ZH.md)的 Java 重算支持桌面和 Android 测试环境的问答回放、改写与恢复，不是端上完整大张量推理。相关实验未赋予本模型通用端侧操作资格。

## 12 月 30 日 21:04 至 21:08 UTC 复查

对 265 个相关分支头逐项重读，无缺失或删除。自上次记录后，除本研究分支外，两个分支发生变化。共 164 条变动路径，164 个独立对象共 3,079,511 字节，[82 个命中主题](MOVES3.json)。编号 0 的基座实验新增 67 条，编号 1 的时序器官有 96 条新增、1 条修改。process_gates.bin 按字节可通过严格文本检查，不能据此认定它的内容是自然语言。主线从 8f76f94 到 fc44989 另有 145 条新增路径，去重为 131 个对象共 1,057,851 字节，[62 个命中主题](MAINEXT2.json)。此处对变化对象核验并阅读主张，分支数值来源是原始报告，没有独立复跑其全部代码。

- 基座分支从 e588eeac 到 16e13cc0。[同尾和远距对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16e13cc0939079c3fe8534cd7dea3d1b2ccdb158/tools/hcsn/grounded_stem_20261230/hia_compare.md)中，三头全 KV、最近时间槽、先清空的双轨记忆及 12 位状态机在 864 条混合和 1,441 条同尾输入上均全对。双速率 θ 加分钟槽只有 560/864。这里更需要精确持久的授权上下文。[官方对话测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16e13cc0939079c3fe8534cd7dea3d1b2ccdb158/tools/hcsn/grounded_stem_20261230/TURN_TEST_ZH.md)覆盖 4,201 段共 42,297 用户轮。相对 full，主候选在 1,139 个目标轮改对 27 处，丢掉 45 处。[隔离 Android 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16e13cc0939079c3fe8534cd7dea3d1b2ccdb158/tools/hcsn/grounded_stem_20261230/mobile_alarm_run_report.md)应有 12 个正确闹钟，实际创建 0 个。受控正确输入下的创建能力无法替代上游预测。
- 时序器官从 e374ddf6 到 418674ba。[六路全张量读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/418674ba6372d4b5aafc58d0eb06e56f475350bb/tools/hcsn/renewal_organ_20261229/PROCESS_SIX_ZH.md)三档每列在同一组 4,096 个地址上均重现整数语义，丢失历史导致两路新增列各错 62 次。不同语义门各自的输入仍需选择。[独立 ProPara 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/418674ba6372d4b5aafc58d0eb06e56f475350bb/tools/hcsn/renewal_organ_20261229/results/propara/PROPARA_TEST_SCORE_ZH.md)的 causal_live 对 1,483 格中的 788 格作对，214 条轨迹仅 7 条全对。相较 short 额外答对 6 格、丢掉 4 格。该分支的联合门未通过。
- 主线的[压缩与策略损失](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/encoder_control_reduction_v1/ENCODER_CONTROL_REDUCTION_V1_ZH.md)要求同一编码保留可行动作、转移、终值和费用。只保留平均动态不足以保证最优控制。[状态与费用灵敏度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/hcsn_cost_reset_sensitivity_v1/HCSN_COST_RESET_SENSITIVITY_V1_ZH.md)区分确定的平均事件计数、输入工作量、图像特征，给出固定分支和横截重置等条件下的导数。本研究的事件时长也不当作宿主耗时，编辑后的真实任务收益另计。这些新稿属于推导范围，不能换算成已通过的设备和模型评测。

## 12 月 30 日 21:58 UTC 分支复查

重新枚举并读取 [265 个研究分支](HEADS2158.tsv)，旧分支名无缺失。主线仍为 fc44989。排除当前实验分支后，相对 21:04，三支共有 [521 条变化路径](CHANGED2158.tsv)，505 项新增、16 项修改。不同路径的内容复用后共 502 个对象、5,797,818 字节。逐项按 Git 原始字节读回并存入独立空对象库，所有长度和内容标识吻合。相同检索程序的 [22 个主题命中 254 个对象](MOVES4.json)，只有 1 个同时命中直接编辑、θ、参数场、Neuron 或 Cell、RSI 这五组词。全体可以解码不代表文件都是自然语言。历史分支的结果从对应报告读取，本轮没有独立确认那些宿主上的全部实测。下列三项影响了基座的验收方法。

- 0 号分支从 67fb8de3 到 63eaf703，新增 59、修改 11。[移动端 018](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63eaf70380de813e1f229815273d5f68a5910ea5/tools/hcsn/mobile_razr_20261227/README_ZH.md) 报告的是 4,092 个参数，输入 32、状态 64、动作 28。移动端运行时和模型能力要分开记。该小策略无法证明已部署十亿参数的基座或任意应用通用策略。
- 1 号分支从 16e13cc0 到 d683e5e1，新增 192、修改 2。[五个角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d683e5e154691f896c0d337d4aebc636ddfa5066/tools/hcsn/grounded_stem_20261230/HIA_STACK_ZH.md)在 100,824,092 个标量上事先扩出 15 列，再改 31 个位置，1,017 个冷启动地址的 955 列均经核对。实际未受保护区域另有 8,056 项变化。[跨服务题](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d683e5e154691f896c0d337d4aebc636ddfa5066/tools/hcsn/grounded_stem_20261230/SCOPE_RESULTS_ZH.md) 72 条中只有 47 条五个字段均对，[Android 框架重放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d683e5e154691f896c0d337d4aebc636ddfa5066/tools/hcsn/grounded_stem_20261230/mobile_scope_report.md) 在 12 项模拟许可中创建 9 件并撤回。更难的[跨轮预订](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d683e5e154691f896c0d337d4aebc636ddfa5066/tools/hcsn/grounded_stem_20261230/BOOKING_NEXT_RESULTS_ZH.md) 144 题中动作位对 98 题，联合只对 36 题。64 个获准场景实际只提议 18 次，其中 8 次错参。只判是否动作不能验证语义。
- 2 号分支从 418674ba 到 2c073a03，新增 254、修改 3。[事实状态覆盖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c073a03f46461212fcaa3fa3bbd9fea2e395007/tools/hcsn/renewal_organ_20261229/results/propara/PROPARA_TEST_COVERAGE_ZH.md) 检查 42 个版本，697 个错误里 370 个在该格的所有输出里都没有正确值。[编辑中途](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c073a03f46461212fcaa3fa3bbd9fea2e395007/tools/hcsn/renewal_organ_20261229/results/openpi/OPENPI_BOUNDARY_ZH.md)存在 31 个先打开后又关闭的地址。仅核对起点和终点漏看改变。沿用本实验的逐版观察、在途请求固定版本和每个合法候选的独立检查。[原生表读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c073a03f46461212fcaa3fa3bbd9fea2e395007/tools/hcsn/renewal_organ_20261229/results/openpi/OPENPI_NATIVE_ZH.md) 有 28,672 项相同，但不能把这种离散等价核算成全部稠密张量都执行过。

## 22:29 UTC 的变动

本次 [265 个分支头](HEADS2229.tsv) 均取到提交号。排除本研究在现有分支上的推进，另有三支改变 [284 个路径](CHANGED2229.tsv)，其中新增 278 项、替换 6 项。共 [284 个不同对象](DELTA5.tsv)，合计 3,338,764 字节。逐个核对 UTF-8 字节长度和 Git blob ID。22 主题逐项重查有 141 个对象命中。设备断线期间这一组改用 ECMAScript 匹配，Unicode 字母、数字及下划线为词界约定。换行、单词边界和大小写细节可能与 Python 有别，单列 [掩码](V8_2229.tsv) 与 [计数](V8_2229.json)，没有把不同算法的摘要冒认相同。相同观察窗内新增的本研究资料不计作独立佐证。下列为相邻研究分支的公开记录，未一并独立复跑。

- [手机 018](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731e8c9db82fe59a2c6b9e4b38d8f2fbbe701fda/tools/hcsn/mobile_razr_20261227/ACCEPTANCE_018_20261230_ZH.md) 有实机观察连续性改变后停手的记录。实机业务 NPU 对照与跨步完成仍待验。文档变动没有重发权重。
- [BiToD](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a3d3a7f0a6cfbb910f250636196fe044390610a/tools/hcsn/grounded_stem_20261230/VENUE_TEST_ZH.md) 的 821 个预订调用中，准确提议 610 个，33 个错参、176 个漏提、2 个有歧义。无调用轮 8,265 个，未发生误提。639 段涉及调用的对话中 456 段全对。未通过分语言晋级门。相同分支的人声数字归一化也令完整多模板命中从 88/100 变为 73/100。
- [因果比较流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39fdff775fdb531172bbbb73d34064e260a8d8ab/tools/hcsn/renewal_organ_20261229/results/stream/HISTORY_STREAM_ZH.md) 的 Q24 双态相对去耦仅获很小收益，7/8 单时标在两仓的文件等权对数损失都更低。OpenPI 复核发现新增 19 个主体提议中 6 个主体正确，位置核心没有新增正确。这些负结果要求区分提议、时序、完整参数和端到端验收。

## 核对方式

在本目录使用空的临时对象库，Linux 上的 Git、Python 3.12。需要访问固定公开 Git 对象。耗时和空间主要取决于要读的组。脚本拒绝大小变化、重复输入和覆盖不同结果。下列示例使用 Bash。DELTA.tsv 的末列是来源分支编号，首三组的末列是后缀类。增量去重采用最后一个分支的编号，不影响内容核对。

~~~sh
set -euo pipefail
w=$(mktemp -d)
python3 -B index.py "$w/tree.git" "$w/lists" | cmp - INDEX.json
git init -q --bare "$w/blob.git"
mkdir "$w/derived"
for g in SOURCE DATA OTHER; do
  python3 -B packs.py "$w/blob.git" "$w/lists/$g.tsv"
  git -C "$w/blob.git" multi-pack-index write
  python3 -B scan.py "$w/blob.git" "$w/derived/$g" "$w/lists/$g.tsv"
  cmp "$w/derived/$g.json" "$g.json"
done
python3 -B packs.py "$w/blob.git" DELTA.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MOVES" DELTA.tsv
cmp "$w/derived/MOVES.json" MOVES.json
python3 -B packs.py "$w/blob.git" MAIN1932.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MAINEXT" MAIN1932.tsv
cmp "$w/derived/MAINEXT.json" MAINEXT.json
python3 -B packs.py "$w/blob.git" DELTA2.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MOVES2" DELTA2.tsv
cmp "$w/derived/MOVES2.json" MOVES2.json
python3 -B packs.py "$w/blob.git" DELTA3.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MOVES3" DELTA3.tsv
cmp "$w/derived/MOVES3.json" MOVES3.json
python3 -B packs.py "$w/blob.git" MAIN2107.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MAINEXT2" MAIN2107.tsv
cmp "$w/derived/MAINEXT2.json" MAINEXT2.json
python3 -B packs.py "$w/blob.git" DELTA4.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MOVES4" DELTA4.tsv
cmp "$w/derived/MOVES4.json" MOVES4.json
python3 -B packs.py "$w/blob.git" DELTA5.tsv
python3 -B scan.py "$w/blob.git" "$w/derived/MOVES5" DELTA5.tsv
~~~

### 2026-12-30 23:17 UTC 增量

对 22:29 快照重新取得 265 个匹配分支的 head。排除本研究分支本身，两个分支分别改变 86、105 个路径。逐条核对 [191 个对象](DELTA6.tsv) 的 UTF-8 字节数与 Git 对象 ID，共 1,985,294 字节，100 个命中至少一个主题。[路径变化](CHANGED2317.tsv) 及 [逐对象主题掩码](V8_2317.tsv) 与 [汇总](V8_2317.json) 可交叉核验。快照按分支先后读取，不能视为跨分支原子时刻。独立于此前编号的增量，累计量应按对象去重。脚本也可以按前文流程将 DELTA6.tsv 交给 packs.py 与 scan.py，两个语言运行时的 Unicode 词界实现不保证完全相同。

针对架构选择，复核下列同仓新证据，以下数字来自对应分支的实验记录，本次只核对源文件。

* grounded_stem 的 lifetime_results 在两份留出、21,661 次系统发言上降低了四组平均对数损失和 Brier 分数。三组的十箱校准误差仍是全局计数更小。分区 F32 读回和增量回放没有运行整个 0.1B 模型。不能把单独读出收益归因于全宽时域层。
* 同分支 field_merge 在同投影、同激励历史且后续目标分量恒等传递时，允许把指定读出移到末端。实际部署须同时检查历史一致、浮点归约次序与旁路是否反馈。precision_hold 在置换组反多花 560 位，说明只汇总四组会掩盖退化。
* renewal_organ 的 OpenPI 全宽 CPU 复核覆盖三个规模，七个读出改变 164,955 / 415,835 / 663,131 个标量，旧传感分数各 9,600 项未变。但第二次改动在正式留出没有改变任务输出，第一次新增 19 个事件也没有正确主体与位置组合。应同时度量权重改动、读出变化、下游真效用三件事。
* 这批证据支持在下一轮分裂时优先验证可独立停用的局部读出，保持原始对照并逐文件检查。没有证明所有历史或所有任务上的不退化。

### 主线 23:48 UTC 增量

从 fc44989 到 [4aa4c14](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4aa4c1411d19313149cc4f67e4ec3a8383fe1ce8) 对比整棵树，共 [42 条新增路径](MAIN_CHANGED2348.tsv)，无删除或改写。逐个核对 [42 个对象](MAIN2348.tsv) 的 Git ID、长度与 UTF-8 内容，共 328,811 字节。[22 个对象](V8_MAIN2348.json) 命中至少一个主题，18 个命中 HCSN。这里按 main 跟踪，独立于分支名带 HCSN 的集合。

- physical_kernel_transfer_theory_v1 要求分清实际环境生成分布与预测模型。一次证据同时生成文字、音频和触觉标记时，不可当三份独立证据相乘。本分支已知同源替换的反例不能靠重放多个下游信号消除。
- belief_mass_adjoint_v2 把归一化前的联合质量与条件化之后的后验区分开。含零支持的路径不能只凭独立归一化的近似就赋予正的控制价值。离线执行契约和整套环境响应目前尚未联合验证。
- ctmc_uniformization_transfer_v1 针对有限状态生成元，另需显式处理费用、失败及溢出。它不是已有双状态均值核的无条件等价物。未决标签几何附记也指出连续凸包到目标的距离可能小于实际离散补全集的距离。本分支 [离散投影反例](../stream_allowance/README_ZH.md) 采用不同目标，但同样要区分连续解和可实现的整数行。
- 这些是推导或审稿材料，本次没有把它们计为实机训练或新增任务成绩。

### 23:58 至 23:59 UTC 的分支复核

重读名称匹配的 [265 个分支头](HEADS2359.tsv)。排除当前研究分支自身后，两支分别有 117、102 项变化，共计 [219 条路径](CHANGED2359.tsv)。逐个重算 [219 个对象](DELTA7.tsv) 的类型长度头和内容标识，全部匹配。总计 2,383,167 字节，可用 UTF-8 检索，[111 个命中主题](V8_2359.json)。下列数值从新文件读得，没有重跑其他研究分支的实验。

- grounded_stem 的三轮前瞻反馈试验中，半衰方案在 15 个窗口内仅一个通过，无一领域连续三代通过。另一份整段回馈混合器允许读每轮完成后的真实标签。不能将两者的结论合并成无反馈持续提升。
- renewal_organ 的 Blocks 训练轨迹中，改写后命中由 1,010 升至 1,036，终盘全对由 26 升至 30，但碰撞同时从 255 升到 262。终盘成功没有消除中间动作风险。
- 同分支 OpenPI 的桌面与事务程序在定向抽取的 24 页中，英语原句实际展示了 15 项，严格正确 3 项，合成明确修订展示的 21 项全部正确。自然语言任务仍不能由受控语法演示替代。另一份位置试验中，ground 门拒答后仍有旧值可读的 151 项，旧核心值错了 137 项。回答为空时必须清除给执行者的当前值，显式回看历史与执行权限分离。本分支的 [离线控制层](../web_desk/ui.mjs) 在文本变化或切题时清除旧音频和旧名称。

### 2026-12-31 00:16 UTC 分支增量

[复读 265 个头](HEADS0016.tsv)。扣除本分支，三支变化路径 [6、72、75](CHANGED0016.tsv)，153 个不同的 [Git 对象](DELTA8.tsv) 共 2,004,298 字节，均验证 Git 长度及内容，并完成 [22 主题检索](V8_0016.json)，80 个有所命中。以下引用这些分支的报告，本轮没有独立重跑它们的硬件与基准。

- 集成分支据失败日志将研究证据的 BUILD.json 等数据从 Starlark 格式化输入里分开，报告 34 项测试通过，完整 hosted CI 另验。不能由局部测试宣布整仓集成。
- grounded_stem 的联合实体 0.1B 将关系地址和知识、光学、五域与旧角色装在一个权重版本里。明确区分单事件复位与连续历史。其 World 旧拒答案例即使补齐原有锚与输出表能触达的候选，最多 105/536，低于 108 条门槛。独立州府关系的 50 条正反查全过，另一套反向首府问答只有 143/224。跨域历史选择 rollback 在 15 窗中 4 次通过，无一领域连过三代。累计遗憾界成立时仍可有 10/15 窗质量未通过。
- renewal_organ 在 SQA 训练材料连续六次提高逐题正确总数，同时六次均未保住全部旧正确。它还把 24 个 OpenPI 任务在 Calc 形成的 264 行状态交给专用 Android 测试应用，检验登记、重开和撤销，93 次拒答不显示旧值。这是受控状态接力。自然语言在桌面解释，移动端不重推，也未由此验证普通手机跨应用执行。
- 本分支 [1B 的操作选择](../story_revise/PLAN_ZH.md) 进一步将权重冻结、未编辑地址保护、历史反馈、新来源收益分开核对。若历史保护通过而跨来源失败，不能把同一指标的历史增长替代独立消费证据。

### 2026-12-31 00:32 UTC 主线增量

从 4aa4c14 至 [150d867](HEADSM0032.tsv) 的 [75 个新增路径](CHANGEDM0032.tsv)中，有 [59 个不同对象](DELTA9.tsv)，共 444,583 字节。全部核验 Git 身份并按 UTF-8 检索，26 个命中 [本审计主题](V8_M0032.json)。这里记录材料的性质，不把资格计划的样本数记入通过项。

- 联合概率质量敏感性草稿提出固定的有理数方向矩检查和位宽预检，候选调用 26 次与独立参考 8 次仍是计划。
- 有限联合信念更新第二版描述了 28 例资格协议和状态、动作与观测的输入界面。内容中没有已完成的编码器及闭环实测。对 [自编辑](../story_revise/README_ZH.md) 而言，不能把旧题成绩当成新题条件分布已知。
- 稀有变化矩的时钟草稿以精确 CTMC 半群末状态替代欧拉近似。概率核有限时点相等和中间路径代价相等需要分开验证。[本分支的独立有限时钟检验](../field_clock/README_ZH.md)考察联合观测与撤回。它不能替代主线新协议的资格实验。

### 2026-12-31 01:02 UTC 动态主线和三个分支

从 6,445 个分支引用重新筛出 265 个名称含 HCSN 的分支，另取主线。[本轮头](HEADS0102.tsv)与 00:16 的分支、00:32 的主线比较。排除本研究分支后，有[四个净变化组](CHANGED0102.tsv)，依次变化 64、231、133 和 206 个路径。按对象身份去重后，重新读取并验证 [618 个内容对象](DELTA10.tsv)，共 18,057,025 字节。617 个文本中 267 个命中[22 类主题](V8_0102.json)，[位掩码](V8_0102.tsv)按此前顺序。唯一非文本是实际 NPZ，按二进制核对。引用快照各自独立，不能把多轮增量数直接加到旧存量。

- 九态集成研究固定两细胞三相位、常外部输入的 CTMC。候选误差、Poisson 尾与原生编译准备包含静态审查。这里只确认本次提取材料的阶段，不替代远端资格判定。
- [主线 leased stem](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230)给出 37,380 个 F32 参数及 30 个 F64 记忆参数、15 模正谱、事实槽与持久版本。另核对固定的八个上游依赖，在本地用交付 NPZ 跑原生 HIA 的 24 事件，9,024 次调用，输出和终态与报告匹配。最终动作只读取事实槽、缺失标志和常量，精确状态机同分。我们[联合版](../confluence/README_ZH.md)的 0 轴表示来源，主线是已识别的回执，不能按相同的 32 维布局直接对接。
- [grounded 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/211595a900880d4b2dec93ba187bcf51313bd612/tools/hcsn/grounded_stem_20261230)给出 28 位、12 级延迟的有条件误差界。按层码存储和按帧推进延迟线是两种不同的状态合同。该分支扩充旧关系表后，旧的整体摘要验证失败，按关系枚举也会读到额外 128 条。分配空行前要同时验证读取范围和版本视图。
- [renewal 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/145db63b393c6b0c9493fcab290d2a1e0e56e860/tools/hcsn/renewal_organ_20261229)报告 SQA 的 1,809 段中全对数由 286 到 301，同时丢失 5 段原正确。只保留上一问也有 301 段全对。另一份 195 案例的合成手机研究中，单加过期位的最优上界仍是 183，加入资源不足位后上界 195。与同信息优先级规则比较未见独有收益。上述两支仍为报告级复核。
