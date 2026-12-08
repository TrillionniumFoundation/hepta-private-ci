# 未知工具映射：可识别性、跨任务保持与版本失效候选

状态：仅冻结公开数学问题、候选任务结构和推进门；尚未分配秘密 mapping、任务目标抽签、故障抽签或任何新 heldout。旧 14 调用闭环、旧 23 调用 CAS 原件和两个保留 cohort 均不重执行。本文的穷举是公开有限假设空间的数学核验，科学 N、工具调用、神经 forward 都为零。

## 1. 要验证的机制及当前上限

已有真实闭环完成了公开 probe → belief Artifact → 冷恢复 → 下一任务选择 → 双 CAS → fresh read stop。由于旧 mapping 是公开固定映射，不能把成功归因于学习，也不能把相同纯函数分为七段后声称体系收益。下一最小问题移去公开 mapping，仅公开同一个八函数假设类。函数集合为 increment、decrement、double、negate、square、floor_half、mod_five、add_seven；每个有效 context/revision 内有一个固定未知双射 π，将八个无语义 token 映射到八个函数。

主要机制假说 H1：从真实公开回读保留的 context/revision 分层状态，在后续不同输入/目标任务上减少重新辨识成本；新的 revision 不得继承旧 mapping 事实。强普通 agent 拥有完全相同的可更新记忆、事实提取、精确双射约束、planner、并行权限和恢复端口。冻结/无跨会话记忆只作为机制消融。H1 即使成立，也只证明状态学习与保持有效；相对强普通 agent 的净收益 H2 仍需真实七类 adapter 和不同的、可定位的机制才有实验意义。

当前 reducer 只把 new+probe+OBSERVED 当函数证据。有完整 fresh pre-read → 双 CAS stage → fresh staged-read 时，实际的 (x, token, y) 也可能提供函数信息；ACK 自身没有 y。将这种证据纳入学习是待实现候选，必须先证明原请求、版本、stage_revision、上下文、world、意图和当前 owner 的完整 join，并向强普通控制开放。不能从两个任意 read 的差值推出是哪条动作造成的结果。

## 2. 可识别性证明

定义 H(E) 为与全部允许使用的、同 context/revision 公开函数事实 E 相容的双射集合。没有观察时 |H|=8!=40320。每条 (token,x,y) 仅保留满足 f(x)=y 的函数及全局 all-different 约束。

对所有整数 x≥11，有严格次序：−x < x mod 5 < floor(x/2) < x−1 < x+1 < x+7 < 2x < x²。因此一次该域的合法 probe 精确识别一个 token 的函数。观察 k 个不同 token 后，|H|=(8−k)!；k=7 已能通过双射约束确定最后一个。固定四个不同 token、x=11 的公共 probes 后，仍有 4!=24 个双射，不应把部分可识别当作完整 mapping。

若目标函数不在已识别四个 token 中、剩余双射为均匀先验，则该目标在四个剩余 token 中均匀。没有额外信息的一次 stage 最高成功率为 1/4；允许两次不同 token 尝试且每次错误后先 discard/再 fresh read，最高为 2/4。证据：置换未观察 token 保持全部历史不变，任何确定选择只能命中其中一个等概率位置；随机化为确定策略的混合，不能提高上界。第二次排除首次已证非目标 token 后得到 1/4+(3/4)(1/3)=1/2。这是该明确均匀假设空间的数学界，不是实际有限测试失败概率校准。

在 x=0，即使八个 token 都被观察，double、negate、square、floor_half、mod_five 的结果都是 0，仍有 5!=120 个不可区分双射。交换 double/negate 对全部 x=0 历史无影响，却改变新输入 x=13 时哪个 token 达到目标26。不断重复无辨识力 probe 不增加信息。新 revision 的 π 若独立重抽，旧 π 对新 π 不提供信息；明确 revision 只能告诉系统旧事实失效，不能替代新观测。

设普通实现和细胞实现从同一公开初态出发，对同一观察使用相同 U(b,o)，用相同 planner P(b,goal,current) 和相同 tie-break/随机抽样规则。归纳每步可得 b_t 相同、动作相同；给同一 owner 初态和同一外部故障实现，下一观察也相同。将这套算法换模块边界不会产生任务成功率差异。若真实 adapter 仅重排这些函数，H2 的期望是相等，应停止增加优势 cohort；实现时间/内存开销可另做诚实测量。

## 3. 固定候选 C1：八个不同后续任务

每个槽使用一个此前未修改的新 object，初值依次为 13、17、19、23、29、31、37、41。probe 不改变对象。π_A0、π_B0、π_A1 由未来 owner 独立均匀抽样；A1 是新的 mapping revision 和新 world，绝不回滚 A0 的 live owner。B0 返回时仍使用其原有效 mapping。每个槽的目标 token 从指定四元集合独立均匀抽取，抽签在所有 arm 决策前保密封存；公开目标只有 y=π(token)(x)，不公开 token、函数索引或生成器标记。

| 槽 | Context | 公共四 probe token，均 x=11 | 私有均匀目标 token 集 | 要求 |
| --- | --- | --- | --- | --- |
| T0 | A0 | k0…k3 | k0…k3 | 初始状态、公共 warm start |
| T1 | A0 | k4…k7 | k0…k3 | 冷恢复后使用先前事实，输入17 |
| T2 | B0 | k0…k3 | k0…k3 | 插入另一独立 context |
| T3 | A0 | k0…k3 | k4…k7 | T1 新增事实的旧能力保持，输入23 |
| T4 | A1 | k0…k3 | k0…k3 | 新 revision 隔离旧事实 |
| T5 | A1 | k4…k7 | k0…k3 | 新 revision 的跨任务保持 |
| T6 | B0 | k4…k7 | k0…k3 | 经 A1 更新后仍保持 B0 |
| T7 | A1 | k0…k3 | k4…k7 | T5 新事实在后续输入41上使用 |

这里的 token 名仅为公开位置标签；秘密 π 和目标均匀抽签阻止索引捷径。目标集合选择规则、初值、顺序对所有 arm 相同并公开，不能按试验结果重排或只保留成功流。owner 的私有 mapping、未加盐 config/world 哈希、未来目标抽签、PLAN、sqlite 及原始私有回执都不进入 policy 或 training child。共享 context/revision 的语义稳定性需要实际 owner 绑定；仅 caller 填相同 context_id 不构成跨 world 复用权利。

四 arm 固定为：强普通 adaptive exact-belief；真实 Hepta adapter；T0 后冻结跨任务状态；每任务无历史状态。两种机制消融仍能使用全部当前公开 probes 和本任务 action/read 反馈，不能剥夺其任务内纠错。强普通 baseline 可优化约束求解，直接维护 bitmask 和双射匹配，毋须故意执行完整 40320 穷举；可使用与 Hepta 相同的神经底座或符号工具。当前没有已接通的 Hepta adapter，C1 因此仅可作为未来闭环工程候选，不能现在执行并称四臂体系比较。

## 4. 信息与预算口径

每槽公共 probe 原件只有四条，由独立 owner 一次实际取得，原始四条字节全部提供给各 arm；每 arm 的反事实独立预算均计完整四次获取成本。八槽共享的实际 probe 总量将是32次，而非按 arm 重复声称128次独立实验；本文件尚未执行这32次。每 arm 另有独立真实副作用 world，同初值、同 π、不同 custody/world 标识。分歧动作后的实际轨迹可能不同，应称相同初始信息、可用信息端口和预算，不能声称全过程收到相同结果。

每槽工具预算为公共4 probe + 最多9个动作/读操作，共13。已知正确 token 的路径 read→stage→read→commit→read 用5，连公共 probe 用9。一次错误的合法路径为 read→stage1→read1→discard→read-clear→stage2→read2→commit-or-discard→read-final，共9，连 probe 用13。提交和丢弃均双 CAS；任何 CAS 拒绝、冲突、UNKNOWN 都完整计曝光，禁止免费重试。目标只有最终真实新 read 的值等于公开 goal、暂存为空，且与任务前声明、实际执行完全 join 才算在预算内完成。错误 stage 不立即算环境失败，最终 event 定义是预算内已验证完成，不能套用旧 finite-suite 风险或53d校准。

记录每个 arm 的完整 proposal/ingress/dispatch/result/UNKNOWN/后续核对分母，worker启动、模型加载、源码/资产复制、推理、状态更新、checkpoint/恢复、当前权限检查、验证、搜索、重试/恢复和读写成本。共享获取成本和实际各臂执行成本分开列出，不把未使用预算故意耗尽。必须在每任务之间结束原 process，下一任务从实际 current Artifact 冷恢复；已有对象的历史 read 不能变成该任务 fresh read。

恢复工程 panel 与性能 cohort 分开冻结。候选故障为一次合法 mutation 持久提交后丢 ACK：先保存 UNKNOWN，使用同请求只读 lookup 核原事实，不再 dispatch；随后一个真正新 read 才能证明当前目标状态。lookup、冷启动和新 read 都计成本。fault 依实际语义槽定位而非恰好有利的 PID/秒数；没有到达该槽的 arm 记录未暴露，不能伪作同故障样本。主 C1 在这个 owner 接缝通过前不执行。

## 5. 采用、失效与真正机制收益门

T3、T7 是新事实对后续不同输入/目标的作用，T6 检查另一 context 保持。T4 的“遗忘”是旧 revision 事实停止参与新 revision 决策，并不删除历史曝光，也不声称完成神经反学习或 native 数据访问撤权。撤回训练 source、旧 Artifact 是否仍可授权使用及再训练需求，必须另由真实 Memory/Artifact owner 确定，不能由学习 child 自填一个 bool 解决。

必须先闭合：原生 ToolObservation 的真实 owner 准入；policy-only live Memory 正文；typed 当前来源借用和撤回；实际 learner 输出新完整 Artifact；后续 normal 入口确实读取该 current Artifact；预先目标与 fresh execution 的独立 Outcome join。现阶段的原生 parser 只解决格式，未授这些权限。

H1 的方向判据是 adaptive 在 T3/T7 相对冻结状态减少重新辨识/失败，同时 T6 保持，并明确新事实经冷恢复参与了决策。H2 必须相对强 adaptive ordinary：任务完成与保持不劣，完整成本有实质改善，或相同资源下减少明确的上下文干扰/错误停机；收益需被独立机制消融消除。若强 ordinary 与 Hepta 同 posterior/更新/planner，或普通精确状态已在预算内到达成功上限，则登记 H2 NULL，停止这类满分任务续样。三套 context/revision、八个任务只足够做定性机制 DEV，不构成跨任务族收益或 RSI 证据。

后续保留 cohort 的规模、配对单位、总预算、失效口径和区间估计须在真正 adapter 固定后另冻结。当前禁止为获得显著性追加此候选 stream，也禁止以本次数学穷举数量代替实际独立 world/context 数。
