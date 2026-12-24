# 七类细胞的现状、反例与下一步

[第 37 个 HIA 核与实测检索](CROSSING_ZH.md)在 PM10 上使 12 站预测损失下降，4 站读取减少，合计少读 64 次，未过九站门槛。

[第五版候选与原分母复验方案](v4/V5_PLAN_ZH.md)把特征读取、增量计费与完整目录扫描放入同一份 90 项清单。112 个模拟阶段只验证接线，不进入科学分母。

[冻结动作的成本](ROUTE_ZH.md)实测跳过 119,150 次方向计算，动作相同。带实际读取时仍未通过比两条静态基线更快的条件。

[十二站时间迁移](DIRECTION_ZH.md)中，方向信息改善了十二站的概率预测。只有八站实际减少逻辑读取，低于九站门槛。即使事先知道答案，现有收缩公式逐叶独立调参仍最多通过八站。

[实际分区读取](LOOKUP_ZH.md)中，在线更新相对冻结基线节省 8 次读取，仍比只读最新记忆多 9 次。两次没有结果的查询保留未决。

[最新分支与七类进展](TIP_UPDATE_ZH.md) · [96 维控制的数值边界](E96_ZH.md) · [时间尺度与反馈延迟](SCALE_ZH.md)

**跨任务结果。** [两代迁移](TRANSFER112_ZH.md)完成 112 次选择，全部保持原参数。96 个实际产生的更新在后续 350 个窗口均比各自父版本差。[分化试验](NICHE_ZH.md)和[首尔迁移](SEOUL_ZH.md)显示，48 份计数不足以保留关键条件。把 96 份计数压到 384 字节后可以逐次精确复现完整分组。[复核方法](TRANSFER_REPRODUCE.md)单列。

**从选择到恢复。** [实际选择器](FORECAST_ZH.md)在同一读集上因原问题的反馈改变了下次准备的动作。[独立进程恢复](FORECAST_COLD_ZH.md)进一步核对了含待定问题的完整状态和五次持久确认。

[新地点预设比较](ENERGY_ZH.md)中，趋势回归从验证第一降至未来 0.20398，输给频率 0.18520。折扣权重为 0.17912。[四个新 HIA 核](DECAY_ZH.md)用 72 字节数值状态复现了 392 次决策。[原件与重建](ENERGY_REPRODUCE.md)单列。

[同一地点的两个问题](SITE_ZH.md)把实际共享编码、两代 HIA/最小二乘候选和跨时间测试放在一起。该配置的读出可以[精确压缩并证明误差下界](SITE_THEORY_ZH.md)。[前一地点](ROOM_ZH.md)发现缺失观测支持，新的强制购买规则未能解决。[现场复核](SITE_REPRODUCE.md)与[36 个原生核检查](REPRODUCE_MORE.md)分开记录。

2026 年 12 月 24 日。本文把[早期清点](README.md)、[机制和论文依据](ARCHITECTURE_ZH.md)与后续实际执行分开。证据范围截止所列提交。

## 哪些结论可以用于架构决策

1. **Cell 可以作为可恢复的决策单元。** 每个实例至少要绑定作用域、输入及可用时间、参数和前驱状态、实际读集、转移函数、费用、待返回的后果以及恢复规则。把这些字段作为可复制的干细胞合同。首选验证对象是现有的 DecisionCell、实际 Reader 和 CJ04 所有者。现阶段无需为每个实例分配一个独立大模型。
2. **保留七类功能，按证据决定实例数。** 初始内核分为数值头、时间动态、持久读写与确定性服务。共享编码后允许配置私有头、时间尺度、容量和信用窗口。在同一可见信息和资源上先比较显式条件路由、不同状态和不同模型。若分支在后续任务上改变不了动作或校准，优先共享。若条件冲突有保留价值，完整保存来源和分支恢复所需的充分统计量。任何一个固定数都没有最优性证明。
3. **保留当前事务主干，在三个接点重构。** 其一是状态布局与版本迁移，其二是跨细胞读取到后果的归因，其三是候选组合、独立评估和原子切换。Agentd 和 Worker 的普通依赖保持单向。在上层注入实现，通过已有参数、工件和日志所有者完成切换。研究程序不能自行授予部署、工具调用或最终评估权限。
4. **尚无真正的强 RSI 证据。** 学习器能提出改动并被下一任务消费；递归改进还要求系统自行修改产生改动的规则，修改后的规则在相同底座、未见任务和全成本预算上持续产生更好的后代。两代变更、更新次数、运行时长、代码覆盖和单次局部下降均无法证明这点。对所有 agent 范式的全称优越性没有明确、可穷尽的比较集合。

## 较早的源码清点与覆盖范围

[再一次逐树复算](TIP_UPDATE_ZH.md)将下列清点扩展到 5,905 个分支。两棵重点源码树的版本未变。

[增量清单](refs_delta.json)与[原清单](refs.tsv.gz)合成截至本研究提交 [a195ff3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a195ff3b646657917a2bc0f3d51df0d91853e368) 时取到的远端分支集合。新增 9 个分支，5 个原分支更换尖端。逐树复算覆盖 **5,903 个分支、5,877 个不同提交、5,841 棵根树、92,141 个树对象、304,221 个不同叶对象 ID**。5,900 个尖端有 Rust，510 个有 HIA，328 个含联合清单的确切文件名，2 个含信用所有者的确切文件名，两者同时出现为 0。文件名只用于定位。见[分支统计](inventory_new.json)和[源文件映射](source_map_new.json)。

| 固定尖端 | Rust 文件 / 物理行 | Python | TypeScript | HIA |
|---|---:|---:|---:|---:|
| [main](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c85ff8b89a7111f5deb37e0c42434ab78dac2026) | 6,970 / 2,708,249 | 1,748 | 717 | 13 |
| [MEM 候选](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089) | 7,113 / 2,740,446 | 1,753 | 717 | 13 |

对这两棵树读取列出的语言文件并解析包关系，对其他分支遍历元数据并深入关键路径。没有逐行人工审阅全部历史、任意二进制、已撤回数据或机密评估集。本分支基于较早的 MEM 开发版本，较新代码使用单独工作区验证。清点对象与本分支实际包含的源码应分别核对。

## 七类细胞分别缺什么

| 职责 | 新证据及适用范围 | 最值得先接的 HIA 工作与验收 |
|---|---|---|
| PERC 感知 | [物理验证](SITE_ZH.md)中 128 个验证窗口、四个头的前向次数由 512 减为 128，实际分数相同。分头执行的预测质量仍有缺口。同一感知输入在新域和不同底座上会改变收益符号。[HCSN 新记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f2c936cab4e5e3b6575f064a06f39f992a40f2f/tools/hcsn/hx_strip_20261224/GROW.md)的双通道筛选准确率为 91.894%，双通道反传为 96.756%，未达到相同质量 | 继续核对真实来源、生产 epoch、过期与撤销。与两次编码和最佳单头比较负迁移、峰值内存与总时延 |
| MEM 记忆 | [13 个独立进程](PROCESS_ZH.md)核对两笔过窗逆序结算及一次未决。 [同一集合的原生精确损失](QUARTER_ZH.md)与[新版全部前缀](PREFIX_HISTORY_ZH.md)确认原固定步会过冲。另一组[未决信用界](PENDING_ZH.md)只在集合和目标固定时成立 | 把不同来源的延迟结果送回其原写入参数。独立重启后重复读零调用，缺件保留未决，活跃依赖不退休。以精确键、均匀回放和同容量的环形缓冲为对照 |
| PRED 预测 | [受限单头](SITE_THEORY_ZH.md)在 211 个固定窗口的 Brier 无法低于 0.09040，简单趋势回归为 0.03699。[笔迹](TRACE_ZH.md)与[活动识别](PARTITION_ZH.md)证明组合状态可精确重建，但手工切换会输。[模拟助手](ACTION_ZH.md)三组均未通过。改成[分支直接学习](BRANCH_ZH.md)后仅一组同时超过两个回归对照 | 固定下一时点目标，先测试按角色分开的强回归，再测 HIA 条件树、时间核和多时域预测。按行动成本和未见任务判定，当前动作模仿单独记账 |
| CTRL 控制 | [占用预测](ROOM_ZH.md)的两步控制器只赢一段，[强制购买](SITE_ZH.md)在新地点恶化。[付费规划](VALUE_ZH.md)已核对 497,295 个有限状态。[上游 NDU V14](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95231d94ba3f89ef27b72b27117e17c71add5c0c/research/ndu_completion_20261219/OUTPUT_PORTFOLIO_PROGRESS_V14_ZH.md)的 96 维候选三组都未同时满足 pixel 和 MAC 约束 | 用 PRED 实际输出和同一信念状态接有限时域控制核。固定基础、加 NDU、细胞、细胞加 NDU 四臂，按实际时间与失败计价。先查最坏约束，再比较平均效用 |
| ACT 执行 | [普通库](OPERATIONS_ZH.md)可在运行中核对迟到回执，完整 Agentd 适配器仍限测试。[SDK 事件适配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2eae15d7da5d16b8dabfd139ec3f9cc346a3acf1/research/cell_utility/host/adapter/LIVE.md)只覆盖受控函数事件。[语言选择实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2eae15d7da5d16b8dabfd139ec3f9cc346a3acf1/research/cell_utility/language/selective/README.md)仍不能可靠处理禁止语义 | 推断动作与正式许可分开。先用一项真实、可读回的局部作用，持久记录唯一请求、目的、允许范围和提交结果，模拟提交前后中断。缺少许可不得产生效果 |
| VERIFY 验证 | [独立重算](site_audit.json)将 528 笔调用绑定到两个训练周期，与真实 Reader 对比 2,802 个分数。[逐次判据](EVIDENCE_ZH.md)让合成试验中的误采用谱系由 126 减至 8，四组净值仍落后于低成本阈值。[状态压缩](LEAF_ZH.md)给出一种可逐项验证的合并条件 | HIA 验证输入身份、分支键、数值、费用和读回。独立选择方与训练方隔离。统计误拒、误收、恢复后的重复效果和全部验证费 |
| LEARN 学习 | [两条学习路线](SITE_ZH.md)四次选择都采用，第二代验证无正例。实际下一批预测胜过两个预设常数但未通过较强对照。[Fashion-MNIST](FASHION_ZH.md)发生一次采用、一次保持。[原学习协调器](OBSERVED_ZH.md)的 7,104 个后续输入到达 UsedByNextTask，冷恢复与 20 份异常副本检查通过。带费损失 0.214741 高于两批拟合阈值 0.210653 | 让真实信用通过训练、评价、选择进入 CURRENT 和普通 Reader。保留真实 NoUpdate、退化拒绝及回滚。再检验改进器交换，任何未来收益不得从读回成功推出 |

## 最接近强 RSI 的检验

[两代改进器](CROSS_ZH.md)改变的是生成校准表的方法。第二代相对第一代在像素底座仅改善 0.000252，在块求和底座反而恶化 0.001513。[分组重排与解析期望](CROSS_VARIANCE_ZH.md)进一步显示后者在 8,192 次重排中没有胜出。固定档案、普通展开和全部枚举最后选择同一程序。另一路[同伴试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2eae15d7da5d16b8dabfd139ec3f9cc346a3acf1/research/cell_utility/neuro_joint/peers/gossip/transfer/README.md)中，硬配对对部分域有用，全连接优化在三个域损失都更低。因此要把**选择的数据、训练的模型、产生候选的改进器、通信拓扑**分别干预。

下一项可证伪判据是把每一代改进器 $I_g$ 分别移到同一组冻结的父模型 $M_j$ 上。先隔离候选训练 A、独立选择 B、真实下一次使用 C、冷恢复 D 和封存未来任务 E。给每臂相同合法输入和全生命周期预算。对每个独立任务块比较 $U_E(I_{g+1}(M_j))-U_E(I_g(M_j))$，另与固定改进器、标准再训练、同开销档案搜索和枚举比较。等待、丢失、验证、失败尝试、保持和退回都计入。不能排除搜索预算或任务分布变化的解释时，保持原方法。该试验要观察系统自身产生并采用的新改进器，人手调整产生的增量须单独列出。

## 正式研究仍有独立缺口

[上游共同计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f306261003a8daa5fb63c5041c59c1d090b150f/research/cell_system_audit_20261223/HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)区分 D0 局部损失、D1–D4 共同宿主、D5 受控两代试验、D6 分化与 D7 改进器。D0 的 [N=1 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f306261003a8daa5fb63c5041c59c1d090b150f/research/cell_system_audit_20261223/mem_conditional_credit_v1/accepted_prefix_public_v1/README_ZH.md)使用另一个父版本和目标，Q48 差值 −532,575,944,704。它与本分支 N=64 的正损失差不矛盾。两边没有自动采用参数。

D5 原 [V4](v4/README.md) 在 56 个方法与种子单元中只完成 44 个，共 88/112 代，0 次采用。8 个基线在同一字段失败，另一阶段超时。[全部 8,053 个费用前缀](v4/PREFIX_ZH.md)、[17 次原生调用阶段](v4/PHASE_ZH.md)与[五个上游宿主模块](v4/WIRING_ZH.md)分别检验了修正和计费机制。人工阶段、回放和旧失败均保留原身份。仍须在新版本上按原预算完整执行真实 Reader、训练、选择和代际结算，满足原释放条件才有一次独立 E。这里未读取 E 或把人工阶段增加到正式分母。

[扩展复核说明](REPRODUCE_MORE.md)给出了构建与重算命令。所有新标量 HIA 核都构建了目标文件和本机动态库、有实际消费者及整数对照。它们使用固定的通用前端。B3 发布物、安装映像、默认 daemon、独立评价方和正式批准仍需单独核对。
