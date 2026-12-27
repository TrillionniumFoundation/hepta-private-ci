# 固定主线的全仓字节覆盖与研究续审

**已补齐原来无法读取的 2,129 个 research blob；尚未完成全仓语义审计。** 本交付在三个不可变 Git 快照上读取并重算了全部仓库 blob 的身份，随后对七类细胞、NDU、learner、WSP 与最新 HCSN 研究作定向语义审阅。全文读取、结构解析、命题审阅、程序执行和独立科学确认分别记录。第 1–10 节固定在三快照；第 12 节对后续 40 项变更另立增量账本。

本报告是既有 [SOURCE_AUDIT.zh-CN.md](../../cell_system_audit_20261226/SOURCE_AUDIT.zh-CN.md) 的续审，不改写前轮负结果，不将其他分支功能合成“主线已部署”。目录的日期标识沿用任务约定；下列提交身份定义实际审计范围。

## 1. 冻结范围与可复查覆盖

| 快照 | Git commit | 全树 blob 路径 | research 路径 | research 字节 |
|---|---|---:|---:|---:|
| 原冻结主线 | 26eb2d635916be55600fdd1c47cc4d07d24e2805 | 20,586 | 7,203 | 90,304,076 |
| 前轮已审增量终点 | 48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf | 21,076 | 7,693 | 94,627,110 |
| 本轮增量终点 | bf0c17bac93e3cabe991dc5b399316f579554117 | 21,322 | 7,885 | 99,207,547 |

三快照合计有 **20,321 个不同 blob，完整读取 342,466,195 bytes**。每个对象重新计算 Git blob SHA 与 SHA-256；重复路径或跨快照复用不重复计入唯一对象数。原缺失的 2,129 个路径全部恢复，分布为：

- research/wsp_continuation_20261225_3b67：1,508。
- research/wsp_continuation_20261225_e044：307。
- research/wsp_continuation_20261226_e044：314。

这纠正了“缺失的是七细胞源文件”的可能误解。原缺口是三组 WSP 研究对象的本地可访问性问题。其关闭不表示其中每个论断都已被人工验证。

完整证据见 [BYTE_COVERAGE.json](evidence/BYTE_COVERAGE.json)、三个 tree 清单、[完整对象索引分片清单](ARCHIVE_PARTS.json) 和 [prior_missing_recovered.jsonl.gz](evidence/prior_missing_recovered.jsonl.gz)。所有清单由 [inventory.py](inventory.py) 从冻结 Git 对象生成。

### 各层覆盖分别计数

| 本轮工作 | 实际范围 | 不包含的结论 |
|---|---|---|
| 完整字节与对象身份 | 三快照所有 blob，20,321 个不同对象 | 没有遍历全部分支历史，也没有重建被撤出的私有原件 |
| research 机器结构读取 | 4,034 个不同 JSON 对象能由 Python json 解析，1 个失败；1,493 个不同 Python 对象能由 AST 解析 | 不是 schema、类型、行为或证明正确性验收；JSON 解析器也不是严格规范／重复键检查器 |
| 本批全文语义审阅 | 27 个来源全文，包含文档、Rust/Python 与状态 JSON | 不是每条命题重新证明或每个函数重新执行 |
| 定向语义审阅 | 2 个 qualification JSON 的指定字段；cell_role.rs 的 1–170 行 | 未阅读的数组／函数部分不算全文完成 |
| 保留结果绑定复核 | 2 份 HCSN 结果中的 22 条源码／输入 SHA-256 全部匹配冻结树 | 没有重新训练、重放轨迹、测时或生成新质量结果 |
| 独立算术复核 | 两个已述比较／舍入反例，以有理数和整数重算 | 不是整个 Rust crate、随机 FBSDE 或 HIA 证明 |

逐条理由、Git blob、SHA-256、URL 和审阅层级见 [SOURCE_REVIEW_LEDGER.json](evidence/SOURCE_REVIEW_LEDGER.json)。本批研究路径审阅记录为 18 条；最新快照另有 **7,867 个 research 路径没有本批新增语义审阅**，已逐项列入 [REMAINING_RESEARCH.jsonl.gz](evidence/REMAINING_RESEARCH.jsonl.gz)。此前团队已审对象不被抹除，但没有完整的逐文件语义账本就不推算它们的数量。

## 2. 最新 main 改了什么

48370c → bf0c17 的实际 Git diff 为 252 个路径：research 197、tools 55，与 GitHub compare 返回的完整路径集合一致。三个快照均有同一：

- codex-rs tree：0cf15ef38da5904b6c2c99cb7488fc75324a4201。
- docs tree：260290ce61a3d595196c9136aabac0f5369f674d。

因此这段增量没有修改 Rust 产品实现或既有 docs。新增 HCSN／WSP 结果可以推进研究，但不能据此声称主线 self-iteration coordinator、七职责执行绑定、生产 writer 或完整 NDU 已上线。其他工作分支的后来改动需要按各自源码与实际回执另验。

主线 [CellRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-types/src/cell_role.rs) 仍是 11 个语义标签。历史 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 是七个职责族：CTRL 包含 Value/Decision/Planner/Router，Communication 横切；不能把七视为脑生物学的固定类型数，也不能把角色描述类型本身算作已运行的七种能力。

## 3. Stem 与仿生框架：已有合理合同，核心效用仍需验证

[NEURAL_BIOMIMICRY_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/docs/learning/NEURAL_BIOMIMICRY_SPEC.md) 已明确 cell 是有状态、可训练的功能单位，而非生物神经元、独立进程或一个完整 NDU subject。其默认分解为 shared base、organ adapter、cell adapter/head 与私有状态；不同 cell 的问题条件输入仍可能需要各自前向，不能把共享权重等同于免费计算。

规格还明确了三因子、eligibility、侧抑制、homeostasis 和 replay 的候选机制，以及逐项消融、未来时间保留、校准与资源验收。文档 closed 没有把 N0 自动改成 N3。已有 Q32 规则的源码／机器资格也不能替代这些功能效用实验。

[历史 shared-stem 决策记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/docs/design/shared-stem-multimodal-ndu-fastpath.md) 的 421M 是旧候选与容量估算；它自身要求固定相同 head 和预算进行 stem bakeoff。不能把这个历史数字、另一份实际 Laya checkpoint 或一个预编码特征投影混成已选定、已训练的多模态干细胞。

继续沿现有 owner、artifact、数据作用域和恢复机制扩展是可行路线。真正需要补充的是候选自由度、表示／记忆／路由的训练接口与行为验收，不是为了“仿生”复制一套进程、数据库和权限系统。

## 4. HCSN 新进展与不能跨过的边界

### 4.1 实际学习进展存在，但仍是固定的小任务

已核读 [preserved.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/sequential_preserved_edit_20261227/preserved.py)、[tangent.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/forward_tangent_edit_20261227/tangent.py) 和 [compare.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/tools/hcsn/forward_reverse_cost_20261227/compare.py) 全文：

- 顺序编辑器实际求保留设计的零空间，再执行锚点、旧任务与新任务回放；接受时在进程内锁中替换状态。
- 64 步任务使用固定二维输入、6 个共享参数、保留约束后 4 个自由方向，以前向灵敏度和 Gauss–Newton 更新。它仍使用导数。
- tangent.update 返回无状态候选建议，不发布共享模型，也不在每个更新中回放保留轨迹；资格程序另测保留轨迹。
- feature/evaluator 版本字符串与内容摘要是调用者合同。它们不认证一个独立评价主体；不能替代主线采用链。

保留的 35 项资格记录显示 8 次接受更新，实际 SSE 从 4.115007700996051 降至 0.6296927975435112。此处读取并核对了记录和来源绑定，没有重新运行实验。

### 4.2 总损失下降没有证明 Risk 或 NDU 提升

同一原任务的 margin SSE 下降，而 Risk SSE 从约 0.27376 升至 0.51670。报告保留了全部 64 个目标对位于声明点态可达像外的诊断；这是一个可用的反例，说明加总代理损失不能代替每个承担不同职责的输出门。

[TARGET_GEOMETRY_BOUND.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/hcsn_audit_20261227/TARGET_GEOMETRY_BOUND.md) 的界适用于同一固定几何族。若所需风险到固定 margin 可达区间的距离为 δ，风险对 margin 的统一斜率界为 S，则任意可行输出满足：

\[
(m-m_*)^2+(P(m,b)-p_*)^2\geq \frac{\delta^2}{1+S^2}.
\]

这是三角不等式与 Cauchy–Schwarz 的条件推导。保留的约 0.08451644 是 binary64 公式求值，不是新向外区间，也不是已训练参数达到最优的证明。

### 4.3 同任务成本对照没有证明普遍加速

同一任务、相同 PGD/Armijo 对照的 20 项检查及 13 个源绑定在冻结树上成立。两路线各有 23 次候选回放；5 次完整梯度评价中位耗时约 50.269 ms（前向）与 45.555 ms（反向）。单次三更新训练耗时次序反过来，约 1.3120 s 与 1.4056 s；根方程工作量也相差 54 次。

两路线保留相同 Step tape，这不是内存优势实验。应保留这些不同口径，不能只择一个较小计时来宣布前向／无 BP 普遍更快。[RETAINED_RESULT_BINDINGS.json](evidence/RETAINED_RESULT_BINDINGS.json) 保存本次读取与字节验证，不生成新 timing 样本。

## 5. WSP：真实 Actor／原生事务已推进，科学门仍各有结果

### 5.1 旧“未执行”页与后来的执行记录须按时序阅读

[HARD_POLICY_NDU_GEOMETRY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261225_3b67/HARD_POLICY_NDU_GEOMETRY.zh.md) 和 [FRESH_WORLD_NDU_CONFIDENCE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261225_3b67/FRESH_WORLD_NDU_CONFIDENCE.zh.md) 保留了准备时尚未执行的说明。但同快照中后续 [Current Findings](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261225_3b67/Hepta_WSP_Current_Findings_20261226_ZH.md) 已记录：

- 128 个 TRAIN 世界的 887 个三偏置区间；实际父子 Actor 共 2,772 次前向及独立 PMF 对接。
- 候选冻结后的 1,024 对 IID/OOD 世界、8,192 个完整条件 PMF 和 25,384 次 Actor 前向。
- 总体联合质量门为 INCONCLUSIVE；六组 mean 点估计均下降。负的 J 下界表示没有确认，不是证明总体 J 为负。

所以“仍无候选／未运行”的旧句不能作为当前阻塞。当前阻塞是这个固定候选没有通过已声明的质量条件，且已看过的留出不能再次充当 fresh confirmation。本报告没有重新取得并重放每个私有 world 原件；以上是源码、原报告和绑定范围内的复核。

### 5.2 固定参数支持会限制行为族

[SHARED_HEAD_REALIZABILITY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261225_3b67/SHARED_HEAD_REALIZABILITY.zh.md) 的三个阻断机制直接适用于七职责后续实验：

1. 目标比较两侧均不可编辑时，不满足的固定不等式不能靠同一支持上的更多优化改变。
2. 相同可见表示、固定分数和合法 mask 不能由同一个确定读出输出两个不同唯一动作。
3. 即使没有精确碰撞，参数半径也可能不足；弱对偶可对指定目标给出必要编辑预算。

原三偏置族主要改变继续／终止时间，不能任意修正 belief 或终端方向。它在指定 TRAIN 目标中只实现约 2.67% 的抽象策略增益。这是这一族的实现缺口，不是整个网络参数空间的上界。

### 5.3 新的有限共同策略最优性不能移成 RSI 结论

[共同策略结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/common_policy_attainment/COMMON_POLICY_FINDINGS.zh.md) 在两个旧开发上下文、两个固定 law 上，闭合的是相对各 law 父值的最小增益，约 0.10125。其 [common_policy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/common_policy_attainment/attainment/common_policy.py) 完整匹配限定可观察原始字节，未匹配时回到 parent。

这是有限可观察控制函数，0 新世界、0 训练、0 权重修改。报告继承旧全阈值上界而未重跑 DP 定价，并明确另一个绝对 max-min 目标仍有 gap。它对“状态策略→具体共享权重”的实现问题没有自动给出解。

### 5.4 原生控制已接真实数据流，模型数值主体仍在宿主

[NativeSharedRootGraph](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_29b5/native_root_control/native_shared_root.py) 确由 native phase0 决定是否请求候选前向，再由 phase1 决定终端侧；它不是仅调用后丢弃结果。源码同时表明完整表示、encoder 和头仍由继承的宿主实现计算。

保留记录中的 127,458 次原生控制和额外 80 个旧输入／248 组模型组合必须分别计数；前次 32k 模型预测没有在本次原生复放全部重算。六 u64 的 F64 位型排序／有限性逻辑，不是全模型 F64 矩阵或 HCSN 特殊函数原生训练。

## 6. NDU：路径递推、静态风险与随机递归模型不是同一能力

已核读 [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-ndu/src/recursive.rs) 全部 143 行。它处理 1–512 个事件的不可变、标量、零噪声 Q32 路径，反向计算折扣即时效用并投影；中间加法用 i128。它没有动作图搜索、条件期望回归或随机 FBSDE 求解。

[递归 NDU 安全编辑推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/wsp_continuation_20261226_e044/root_theory/RECURSIVE_NDU_SAFE_EDITING.zh.md) 给出的有限图归纳需要各动作算子保持序，并覆盖候选新到达的状态。只保证 generator 对 y 单调不够；含 Z 的条件协方差与步长可以改变有效权重。

本次独立精确算术复核得到该反例：两后继各 1/2，增量 ±1，h=1，f=-2z。将后继值从 (0,0) 提高至 (1,0)，根值却从 0 降至 -1/2；裁剪到 ±1/10 仍下降。另核对 Q32 raw 示例 RTE(1/2)=0、RTE(3/2)=2：输出差 2 大于实数半折扣预测的 1。因此保序、格点非扩张与实数严格折扣收缩必须分别陈述。结果见 [EXACT_SCOPE_CHECKS.json](evidence/EXACT_SCOPE_CHECKS.json)。

静态 J=mean−CVaR/4−calls/100 还只定价声明的任务调用；求解、独立验证、模型推理、失败与传输成本并未全部纳入。完整递归 NDU 及非加性尾部风险不能通过逐任务 J 简单求和获得。

## 7. 针对七职责的下一步接口与真实验收

| 职责族 | 本批材料揭示的机制／失败 | 应进入下一候选接口的量 | 仍需的行为证据 |
|---|---|---|---|
| PERC | 冻结表示碰撞、不可见费用／时间信息 | encoder/feature 身份、输入可见域、支持与碰撞见证 | 改表示／补读取后的原任务泛化；把额外读取成本计入 |
| MEM | 保留约束消耗自由度，局部锚点不能保证自由运行 | 私有状态、保留设计 rank/nullity、状态兼容与实际回放 | 任务切换、延迟读取、真实旧轨迹保留及容量耗尽 |
| PRED | 点态概率、完整 belief、条件 PMF 与真实 law 不同 | 预测对象、时间窗、law 来源、校准及误差界 | 独立未来／任务族，而非同一图内节点充样本 |
| CTRL | 固定偏置族限制行动，局部优势需要保序条件 | 允许动作族、可达支持、共同风险定义、控制／验证成本 | 原 parent、no-read/no-update、同预算强基线与实际完整策略 |
| VERIFY | 内容一致、数值正确与独立科学采用不同 | 冻结评价版本、来源、独立角色、选择次数与失败预算 | VERIFY 细胞不能成为批准其自身改动的独立采用者 |
| ACT | native 控制已经消费，主体和事务仍有宿主分工 | 核的输入／输出、错误码、真实 caller、unknown 与恢复 | 具体核组合到实际调用链；不把整数核扩称全模型原生 |
| LEARN | 零空间／GN/三因子各有不同学习语义 | 实际可改参数、候选生成规则、保留容量、真实回放与总成本 | 多代效用、负迁移、保留和新数据确认；不是只看局部损失 |

已有三因子候选生成不应重复再造。下一轮应让新的学习机制作为显式候选种类接入现有 owner 和独立评估，用其真实学习规则命名；没有 BP 的程序不能标成 TaskLossBackpropagation。

两个容量事实应成为可执行停止条件：

\[
K_g\Delta\Theta=0,\qquad
\dim\ker K_g=d-\operatorname{rank}(K_g).
\]

固定 d 下加入独立保留约束会减少自由度，满列秩时严格非零更新不存在。扩大参数／表示、改变保留合同或遗忘都是新候选问题，不能暗改旧门。

对于固定有限候选集合 \(\mathcal C\)，反复评估或选择仍只产生其中已有行为：

\[
J(c_g)\le \max_{c\in\mathcal C}J(c).
\]

若候选只是排序或查表，同一外部 law 下不出现新的动作表就不产生新的根分布。RSI 的下一步因此应记录“候选方法本身为何增加可实现行为或提高发现效率”，并在相同总预算下验证。结构扩张也只增加搜索空间，不保证找到、泛化或支付自身成本。

## 8. 最新编辑文献的原始来源核验

本批重新打开了以下正式会议原始页面，核对标题、作者／会议信息与摘要范围；没有冒称逐条重证论文全文定理或复跑作者实验。详见 [LITERATURE_VALIDATION.json](evidence/LITERATURE_VALIDATION.json)。

| 原始来源 | 可借鉴内容 | 对本项目的必要限定 |
|---|---|---|
| [BetaEdit，IJCAI 2026](https://ijcai.org/proceedings/2026/508) | 近似零空间泄漏与历史感知顺序编辑 | 不取消满秩严格保留的线性代数限制 |
| [MoEEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html) | 专家更新与路由输入稳定共同约束 | cell head 保留不自动代表整条路由保留 |
| [M-ORE，ICML 2026](https://proceedings.mlr.press/v306/li26ji.html) | 模态分开的局部统计和固定低秩递推编辑 | 单次开销对历史长度为常数不等于对宽度／编码器也为常数 |
| [Memory Savings at What Cost?，ICML 2026](https://proceedings.mlr.press/v306/panchal26a.html) | 对比 BP、checkpointed BP、前向 AD 与零阶方法的完整成本 | 节省激活存储或不用反向扫描不能单独证明更快达标 |

这些机制适合转为 Hepta 的预注册消融；外部论文结果不是 Hepta 的学习效果或原生资格。

## 9. 仍开放的范围与下一批审阅顺序

1. **语义覆盖**：继续按不可变对象审阅剩余研究目录的论证、实现、实际结果和证据链。关键词命中、AST 通过和完整字节读取都不替代这个工作。
2. **原始私有证据**：[PRIVACY_REDACTION_NOTICE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/research/PRIVACY_REDACTION_NOTICE_20261224.md) 明确部分原始包已从当前树移除。公开投影不等于原件；本轮未从历史重建撤出材料。需要时只能通过已授权的私有证据渠道核实。
3. **完整 learner／RSI 产品路径**：固定 main 的状态表仍列真实非测试 self-iteration coordinator、目标主机执行、独立接受和恢复等缺口。后续分支已有实现时应转到该具体版本核验，不能继续引用旧缺口，也不能仅凭研究结果提前关闭。
4. **有效可塑性**：固定 stem/有限 head/有限候选菜单不足以证明无界自改进；应实际测试新表示、状态与可实现候选空间，并保留 no-change 和同预算 parent。
5. **多模态与总体收益**：HCSN 的小合成任务、WSP 的固定 law 和 HIA 的有界核分别有价值，但完整未知任务学习、跨模态对齐、长期信用及成本后净收益仍需各自数据与实验。
6. **数值与运行时**：完整 HCSN 浮点／特殊函数／矩阵训练后端仍开放；已经证明或执行的特定 Q32、位型控制、事务核只按自身 ABI 与模型前提累计。
7. **机器结构异常**：一份历史 mechanism_failed_v1/MECHANISM_RESULT.json 在字段值中途结束，不是合法 JSON。该失败原件保持不变；应由消费方标为不完整，不能补造尾部或纳入有效结果聚合。

下一批优先：WSP 的私有投影绑定与最新新世界质量／支持证明；主线 learner 的候选、独立评估和实际采用边；HCSN 的完整资格脚本与保留原始数组。每批继续更新具体审阅对象和未完成范围，而不是把总路径数包装成已完成的审计行数。

## 10. 复算与证据归属

[review_evidence.py](review_evidence.py) 只读取 Git 对象、核对来源与既有结果绑定，并重算两个明确的整数／有理数反例。它不调用模型、训练器、Rust 或 native 内核。复算命令与输入见 [README.md](README.md)。

完整对象与来源清单有独立 manifest；本轮没有修改被审查仓库源文件，没有覆盖旧结果，也没有移动 Git ref。新增交付可由主协调者在审阅后单独提交。

## 11. 追加：任务分支 blob policy 的真实失败与修复核验

原仓库 checker 使用 base/head 两端点的 A/M、no-renames diff，限额 512,000 bytes，按精确路径应用现有 allowlist。本次使用各 head 的原始 checker、workflow 与 allowlist，只读执行；没有修改任何规则或 ref。科学语义审阅的 30 条来源计数不包含本节另列的 CI 补查。

| 任务 head（base 均为 bf0c17） | 实际检查路径 | 超限对象 | 未允许的超限 | 原 checker 退出码 |
|---|---:|---:|---:|---:|
| 4f4f2a6fc004c292759856d77c8b7f0c7601ef24 | 403 | 1 | 1 | 1 |
| 42a5717d4c79f04160998724c8efb3b3eb366475 | 405 | 1 | 0 | 0 |
| 2c8e5af29ce057a37f27527e502de4d07b3196a3 | 420 | 2 | 0 | 0 |

前两个 head 的唯一超限路径是 research/cell_system_continuation_20261227/t3/cloud/hepta_t3_artifacts.tar.gz，1,625,434 bytes，Git blob 7b560e333a3137a2188ae9c57156545ff2667fd9，SHA-256 15cc4f88227ecaab006ce8c186a1f9206712beced29f6e9c640df1b2dd66d1d8。这两个 head 的归档字节完全相同。42a5717 已按仓库现成规则登记精确路径；checker 与 workflow 源码身份不变。本次通过只表示该版本满足此 CI 项，不代替其他构建或科学门。

完整失败和成功的原输出分别见 [4f4f2a6 RESULT](ci_blob_policy/4f4f2a6/RESULT.json)、[42a5717 RESULT](ci_blob_policy/42a5717/RESULT.json)，同目录保留 STDOUT、STDERR、STEP_SUMMARY 及三份原检查输入。后续提交改变路径或字节时需按新的 head 重新核验。

本审计自己的四个大型机器生成索引以最多 448 KiB 的有序部分交付，完整原件大小、SHA-256 与 Git blob 均保留在 ARCHIVE_PARTS.json；实际重组逐字匹配。本操作不改原科学归档、不改变审计内容，也不添加 allowlist 条目。

2c8e5af 在相同 T3 对象之外增加 research/cell_system_continuation_20261227/t4/v2_local/hepta_t4_artifacts.tar.gz：1,056,481 bytes，Git blob e6ad291923316f8fbdb0460241d6258323b77c41，SHA-256 5e410e3a400945ed8b103cc3b51ca15035a141dc93a7efce0cae549453c0972b。两份原始归档均有该 head 的精确 allowlist 条目；原 checker 实际 exit 0，源码与 workflow 仍未改动。完整回执与原检查输入见 [2c8e5af RESULT](ci_blob_policy/2c8e5af/RESULT.json)。这是本次额外 CI 核验，不增加三快照的全字节覆盖范围。

交付前获知 main 又推进到 0de78184cdf6892155b0ca6e9b15789409c3c99c；该新提交没有作为第四个全树快照重新清点；本次对其 40 项变动的单独补录见第 12 节。

## 12. 后续 0de78184 的单独增量补录：两通道共同下降已有实际记录

本节范围单独冻结为 bf0c17→0de78184cdf6892155b0ca6e9b15789409c3c99c。实际 4 提交、40 个变更路径共 879,043 bytes 全部重新核对 Git blob 与 SHA-256，并与 GitHub compare 路径集合逐项相同；这里不重新宣称第四次全树清点。codex-rs 和 docs 子树仍与 bf0c17 相同。新增对象集中在 HCSN 研究报告和三个独立实验模块。

追加全文审阅 10 个来源：三份 RESULT、三份 THEORY、两份 REVIEW，以及 pareto.py 和 curvature.py。另读取三份 qualification 的结果、来源、保留与历史选择字段，没有逐项重放 NPZ 数组。60 条保留源码／输入摘要及三份 NPZ 字节身份均与 0de78184 匹配。来源、层级、40 项字节清单见 [LATEST_INCREMENT.json](evidence/LATEST_INCREMENT.json)，实际离线复核见 [LATEST_RESULT_BINDINGS.json](evidence/LATEST_RESULT_BINDINGS.json)；脚本为 [review_latest_increment.py](review_latest_increment.py)。本次没有执行模型、求导、矩阵分解或新训练；24/24、24/24、32/32 是三份已存实验各自报告的检查结果。

| 同一可达目标、同一原始权重、各八次接受更新 | 最终 margin SSE | 最终 Risk SSE | 最终总 SSE | 主候选回放 | 主隐式步骤 |
|---|---:|---:|---:|---:|---:|
| 可达目标 + 聚合 Gauss–Newton | 0.2217170476 | 0.0713423069 | 0.2930593545 | 8 | 1,088 |
| 欧氏共同下降 | 3.8926933400 | 0.0357461448 | 3.9284394848 | 61 | 4,480 |
| 共同曲率共同下降 | 3.4423880186 | 0.0301667888 | 3.4725548073 | 8 | 1,088 |

三者初始 margin/Risk SSE 分别是 3.8947498863 与 0.0404243728。新可达目标试验消除了旧目标的点态几何不可达，但聚合 GN 仍令 Risk 上升约 76.48%；故点态不可达不是出现通道冲突的必要条件。控制矩阵的浮点最小二乘残差仍不等于输出误差下界或全局最优性证明。

后两种规则已在保存记录上实现两个通道逐次实际下降，所以不能继续把“尚无双通道下降”列成最新状态。欧氏方法 margin 只下降约 0.0528%，主候选 53 次被拒绝；共同曲率方法 margin 下降约 11.61%、Risk 下降约 25.37%，八次主候选均在 alpha=1 接受。其八个组合系数 **全部为零**，实际选择的是预条件 Risk 梯度端点；记录没有展示非平凡内部凸组合的收益。两个共同下降方案最终总误差仍明显高于聚合 GN，三者不是速度或总拟合优势的同因子消融。

两份实现的关键关系与所述理论相符：在保留坐标中选取梯度线段到零的投影，曲率版本在同一 SPD 度量 M=((JQ)^T(JQ)+lambda I)^{-1} 下选择系数。它用 Cholesky 的 L^{-1}G 列计算系数，再以 M G 构造实际方向，没有误用 M^2 范数。投影不等式只保证可微当前点的共同一阶下降；有限回溯、绝对数值下降阈值、浮点残差和保留范围仍是显式条件。代码要求两个实际自由回放 Armijo／可解析下降门共同通过，失败保持旧参数；这仍是无状态建议接口。

本节的版本结论是：旧负结果保留，新增方法已经对指定合成双通道任务给出真实局部进展。剩余问题应转为共同下降的效果／成本、固定保留约束容量、真实任务和未来数据，而非重复声称缺少任何可行更新。上述结果不关闭生产独立采用、完整非线性 NDU、RSI、全模型 HIA 或一般训练优势的缺口。
