# 原硬返回到有限外部 CE oracle：独立只读合同 v2

本包不修改原 G/C 的 64 个成员，也不运行生成器、目标文件、codec、native C0、梯度或参数更新。原 G normal `1a2b565350d-d253-387ab` 仍为 FAILED，原因仍为返回读回时的嵌套 manifest 字段错误。新的来源是另一次已经完成的只读审计 `1a2b574323e-d253-38b30`：19,343 项检查、70 成员归档、1,342 个实际返回、2,514 capture、322 event、2,836 frame。审计只认证保存的返回，没有把原 G 改判成功。本包还需要 root 对自身源码和一次执行的独立授权。

## 一、明确的有限输入

上下文固定为原训练行 8、9，先验各 1/2。每行 21 个终止路径按空路径、4 个一层路径、16 个二层路径排列；每个内部节点的动作 1、2 共 10 个事件概率。路径是 `((action, sign), ...)`，不把数组下标当路径。

投影保留每个 `external_net_reward` 的完整约分 Fraction；此值已经扣除了该路径完整的原外部费用。它不是未扣费 gross，不再增加边费。静态净值来自同 owner 的真实静态硬评分。额外入口费另外保留真实 F64 字 `3f589374bc6a7efa`，其精确实数值是 `3458764513820541/2305843009213693952`；不能替换成名义的 `3/2000`。oracle 在静态和动态的每个指数中都只扣这一个相同的入口费。

`SAVED_PAYOFF_WORDS.json` 来源于所有原返回的完整只读核验。动态树、动态 emission/score、静态 emission/score 的实际 typed locator 和各自 frame/manifest SHA 都保留在新准入返回内。C 自己使用的五份 capture 不包含完整静态分数；本适配器不从那五份信息推造静态对照，而是消费已经审计的八 locator 及其 payoff 导出。

## 二、实际机器字与本 oracle 的实数律

每个 `p_plus_f64_be` 用整数位拆解成为精确有理数，逐字核对导出中的 `p_plus_exact`。负支质量定义为精确的 `1-p`。因此每个事件律严格归一。保留原 p 字；不把 p 量化到 1/256，也不替换原 kernel/采样器。

这是一份独立声明的实数诊断。原机器 CE 使用保存的 F64 log 权重以及平台 exp/log；其路径质量未必精确和为 1。本包不宣称重新求得了那个机器目标，也不把本包的严格区间自动当作该 IEEE 图的全局外包。

## 三、有限动作放宽及上界方向

对固定行和终止路径 h，令 `m_h=exp(-4(net_h-extra))`。二层强制 Emit；在内部节点，把停止矩与两种继续动作的精确事件平均矩记为 `q_0,q_1,q_2`。对于闭集 `pi_a>=1/16, sum pi=1`，最小矩为

`(q_0+q_1+q_2)/16 + (13/16) min(q_0,q_1,q_2)`。

这允许每个上下文、每个历史独立选策略，因而包含固定特征下理想实数 shared actor72 所能表示的策略。但反向包含没有保证；有限 logits/参数盒未必达到闭集顶点。该放宽的 CE 是共享 actor 类的上界，而不是可直接部署的优化结果。

原 oracle 对 exp/log 使用已验证的 96-bit 有理区间，不调用平台 exp/log。对每个 action 的上下界取 min 可包围真正最小值；归一事件加权和以及上下文平均保持包围性。CE 为负 log，比较区间使用 `log(static_moment/dynamic_moment)/4` 的正确端点方向。只有区间上端严格小于零，才证明所有声明理想 actor 策略劣于同 owner 静态。

这不是一般 recursive C0 的 Bellman oracle。root 已另外给出当前保存表的非负值 max 支配证明；该证明与这里更紧的 floor 外部 CE 界各自保留范围，不能用 `CE=NDU` 把二者混同。也不据此宣称自然泛化、连续全参数最优或真实训练改善。

## 四、准入与保全

运行器先核自身 source manifest 与 root 的真实 commit/publication，再运行 8 个固定合成转换案件。实际阶段重新核原 G failed normal 四原件、新只读 successful normal 四原件、独立审计的完整单 ZIP/70 成员 SHA/CRC/EOF、冻结审计源码、7 报告身份、19,343 既有检查、全部计数和 8 locator。原 G 两 ZIP 再做整体 streaming SHA；其成员级/目标次序/硬输出验证明确继承同一已核审计，不重放原帧解码或科学函数。

实际导出自身不授予 oracle 或 C 权限。未授权投影的 `source_kind` 为 `retained_actual_pending_root_composed_admission`，原 oracle 的输入门会拒绝；只有独立 runner 通过 root publication 和完整来源门后，才产生 `admitted_actual_hard_generation`。后者的 provenance 明写“失败原 G 的已保存硬返回”，不是“原 G 成功”。

每个顶层操作先保存完整 REQUEST；实际返回先完整写入/fsync/读回，再检查和进行下一步。错误保存 type/message/traceback；部分写入保留原尾。最终独立 PROCESS、SOURCE_AFTER、完整失败或成功 ZIP/receipt 和 normal 两流都必须共同判断。新输出与原 G/C 均分离，没有自动重试。

## 五、固定小矩阵和预算

8 个合成转换案件：完整两行闭式映射；缺终止节点；重复事件；NaN 概率字；概率字与 Fraction 不同；重复入口费；上下文反序；伪造 G 成功。预期 8 request、1 return、7 拒绝，16 个操作原件。合成案件不调用 oracle exp/log/Bellman，也不读取实际表。

一次正常实际运行的顶层返回矩阵固定为 5：synthetic8、保存证据准入、精确表投影、oracle 输入解码、一次有限 floor 求值。各 5 request/attempt/return/retained，顶层错误 0；另加上述 16 个合成原件。原 oracle 的两行 × 21 动态终止矩及两行静态矩完整保存在结果中；每个内部动作区间也完整返回。

固定 ROG Python3.14 原可执行 SHA，`-I -S -B`，单 normal 90 秒、1 CPU、512 MiB、nice15。工作协作界45秒，CPU软/硬50/55秒，AS512 MiB，单文件及完整 ZIP64 MiB。它是显式新只读数学预算；并非生成器旧预算的修改。源码不采纳新 owner、不重新选择原菜单，实际 C 是否另行执行不由本包决定。

## 六、与生成器改进的关系

若本次有限上界也不及静态，结论只排除固定硬表上的 routing 改善。突破必须改变真实输出、信息或费用。增加 actor 步数不能改变这里固定的终止质量；这正是本诊断要避免的无效优化。生成头的硬边界训练、合法平滑提案及与同预算强静态的比较是独立后续合同，不混入本包。
