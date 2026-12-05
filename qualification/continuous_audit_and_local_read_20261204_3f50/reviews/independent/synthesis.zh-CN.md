# V11 综合草稿独立审查：证据层级、数值条件与当前执行状态

## 1. 审查对象与结论

本审绑定 `REPORT_DRAFT.zh-CN.md` 的 25,442 字节原件，SHA256 为 `93dc5021b6e80276a6938da73a9e6a949b46bc9e842289b493daa280fb6dbbac`，共 216 行。全文已读。原稿不修改、不覆盖；根作者已接受下述四处精度修订，最终发表后继仍须另行绑定实际字节。

**结论：主要科学结论和已核运行事实有据；原稿存在四处应在发表前改正的范围或措辞问题。** 这不是新产品源码的原生资格，也不是整仓正确性证明。本次没有执行项目命令、Cargo、formatter、HIA、模型、第三方代码或新增数学检查。

另有两项必须在最终状态表中保留：Chain candidate 原 8 片的 F1 是确切静态模块路径缺项，后继两路径已单独修正但未编译；新 OneHot 数值库与当前 Worker/Chain 的原 Dual 通路是不同阶段，不能拼成端到端通过。

## 2. 实际阅读范围

本次全文读取综合草稿；重新读取当前两份实际 native receipt 的命令、结果、来源摘要与成本字段，读取 Worker stderr 中全部 8 个 E0432 的完整诊断块；全文读取两个原 cancel 响应和修正后的组合读回，未重新查询或操作远端作业。

重新读取 Chain fresh-entry 完整 receipt 和原 `original-result.json`；只读 V4 composition 的指定身份/计数字段，不重扫 10,376 个投影文件，更没有重读 4 GB Chain 正文。源身份验证与 Rust lane 资格仍分列。

数值与状态边界重新对照 `cell_head_onehot_types.rs` 全文、现存 `STATIC_COST_TABLE.json` 全文，以及 Agentd `local_cell_epoch.rs` 第 1–190 行的实际创建、恢复、封存路径。此前已完成的闭式证明、严格 margin、服务合同 V2、被动学习、多教师、ModelUpdate、Epoch/E1、LocalRead export/consumer 评审按各自固定版本复用；不声称本轮重新全文审过所有这些源码或所有论文。Dust 既有固定源报告已重新全文阅读；没有发起新论文检索。

自动任务暂停数量、此前 GitHub 发表状态和本轮起始时刻在本审中作为根作者的工作记录保留，未借本轮源码/receipt 复核声称重新查询了它们。所有新阅读对象的精确身份、读取方式和范围另列 `READ_SCOPE.json`。

## 3. 发表前需要的四处修订

### R1：源码进入证书路径，不等于证书已经运行通过

原稿 §3.6 第 77 行写“已实现独立 one-hot Schur proposer，并通过原完整参数量化和原整数证书”。在新 solver 和 owner 测试均未运行的上下文中，“通过”会被读成实际验过新候选。

建议写为：“已实现独立 one-hot Schur proposer 的源码，并接入完整参数量化和原整数证书校验路径；该新路径尚未原生执行。”这保留实际实现进展，也不与 §7 的 NOT_RUN 限定冲突。

### R2：信息碰撞的不可能性须保留相同状态和输入的前提

§5 第 114 行的单个确定性 head 命题成立：若仅消费同一个 x，便不能对同一 x 输出两个不同正确标签。将结论扩展到互连 Cell 时，应显式加入“同一固定 snapshot、相同初始状态/历史，且不引入额外输入信息”。

该前提下，确定性节点逐步相同，循环图的每一步状态也相同；随机节点可用同随机源耦合，得到相同输出分布。读取原始文本、不同历史、环境反馈或额外 teacher 信号的路由已改变前提，不能被这一命题否定。该修订不减弱有限信息瓶颈，只防止外推成整个系统永远无法扩展能力。

### R3：未观测权重列不变，不等于未观测类输出不变

§7 第 161 行“无观测列 correction 为零”对应正则化正规方程，是权重列结论。对未观测类 c，n_c=0 且 S_c=0，因此 δw_c=0；但共享 δb 通常不为零。该类的 affine score 仍会改变 δb。

建议显式补充：“无观测列的权重 correction 为零；共享 bias correction 仍可能改变这些类的分数，因此不能取消 Initial 拒绝及原 retention/证书门。”这也避免把 2 个 Initial 类未进入训练误说成其决策一定保持。

### R4：服务曲线的 b、T 不能写成不明确的 b/T

§6 第 130 行应使用“b、T 分别有限且非负”，并保留 R>0、0≤ρ≤R，以及成功验证结果满足指定 FIFO 服务曲线的前提。`b/T 有限` 容易被读作比值，而且没有明确非负域。

原文已经正确区分 CPU 忙碌与成功服务，并保留实际 join/完整输入身份/受控确认延迟。因此此处是条件精度修正，不需要新增运行。

## 4. 需保留的两个源状态边界

### S1：当前 HQLX 只接原 Dual，OneHot 尚不是同一条产品通路

当前 Hepta LocalRead HQLX exporter 和 Chain LocalRead decoder 都固定原 `cell-head-action-only-dual-k-f64-exact-gap-q24-v1`。新的数值库 profile 为 `cell-head-local-read-onehot-schur-f64-exact-gap-q24-v1`。两者的算法身份不同。

新 OneHot proposer、live learner 和 cold evidence 源码的独立进展，不能证明 Worker 已选择该 fitter，也不能证明 HQLX 已合法传输并由 Chain 接受该算法。不能仅替换 metadata 字符串把 OneHot 结果标成原 Dual。最终综合稿应明确保留 Worker 选择、独立 export/decoder 域及真实同源资格的接线缺口。

### S2：candidate F1 是静态缺项，修复也仍是 SOURCE_ONLY

原 candidate8 中 `candidate.rs` 的 LocalRead 分支调用了 `selected::load_local_selected`；实际定义位于兄弟模块 `local_read_selected.rs`，原 `selected.rs` 没有对应声明或 reexport。新测试也出现同一错误路径。

独立后继 `chain-candidate-module-correction-v1` 只修正这两个引用。生产改为 `super::local_read_selected::load_local_selected`；测试改为 `super::super::local_read_selected::load_local_selected`。实际定义 `pub(super)` 的范围足以覆盖这些后代模块；逆替换恢复各自完整前像。两路径 manifest SHA256 `8def457af8982c1a7c0c1fd9015f22e6d098aaf0f90a8d9aea974b0038b817b4`，补丁 `c7b201cc5f91149cd1b22860ac50a95c4d6b146c8ab324c890f1078636b2a79d`。

原始八片保留 HOLD；后继没有编译、formatter 或测试回执。本审没有以静态修复证明整个 candidate 路径可运行。根作者正在另做完整候选语义和合成复核。

## 5. 实际运行记录的独立核对

| 项目 | 本次原件支持的结论 | 不支持的外推 |
| --- | --- | --- |
| 修正后同源双 ELF | 10,337 输入，前后摘要均为 652ab2c6…；原 locked build exit 0，命令墙钟 4.289085441967472 秒 | 不等于 Worker 或后继产品组合通过 |
| 最新完整 Worker 入口 | 同 652ab2c6…；33.47782286792062 秒，Cargo 101；stderr 有 8 个 E0432；无 PASS 记录或测试 summary，原结果未过 | 不能把编译失败写成 8 个运行时测试失败，也不能称测试已通过 |
| 已记录成本 | 当前 receipt 明确记录七条命令合计 2128.632183474954 秒，三次 Worker 合计 822.692668071948 秒 | 不代表整个工作期间 CPU、训练时间、计费或所有进程总成本 |
| Chain fresh source | commit 1966d20f49ba03bec19faa52c93a76f590f9de96；tree 9920486393462e161498322731b566fd3b1eb71b；42,579 文件、4,035,155,702 B，原 verifier 46.638227296061814 秒成功 | 验源明确 `tests_executed_by_identity_check=false`，不是 Rust lane |
| V4 source projection | 元数据记 10,376 文件、108,616,202 B、fe3d74b1…；materialized=false、native=false、current after unknown 未断言 | 不能把投影清单当已安装且新鲜的完整运行来源 |
| 两个原 cancel | 两响应均为 cancel_unknown，status_authoritative=false，termination_confirmed=false，原响应没有原因码 | private job metadata 缺失不证明未执行、已取消或可另 key 重写 |

8 个 E0432 分别是 3 个 `codex_hepta_contracts` 根级 AuthorityLease 家族导入，以及 5 个 `pretty_assertions` 导入缺项。该结果与原稿描述一致。修正源、后续 selected fmt 和原失败须各保留自己的身份；不能将旧 138/397 结果转给新组合。

原 cancel 组合读回 V1 曾把后续 metadata 缺失推成 cancel 原因；V2 正确分开两个观测并保留旧记录。综合稿本段已经使用了正确限定。

## 6. 已核数值与容量边界

闭式公式对应单位权重 SUM、全部 action 权重及 bias 围绕真实 parent 以同 λ 正则的目标；不是未声明的平均目标，也不是把 parent 置零。完整参数只做末次 Q24 量化、用未量化 δb 形成权重、边界失败不 clamp 或换 solver 的表述与此前固定推导一致。

`cell_head_onehot_types.rs` 的实际成本定义保留 feature 检查、乘积、除法和数组 payload 为不同统计量。C=min(n,16) 得 13C+3 乘积、7C+3 除法；proposal 数组 5672 B。原统计 4420n、证书 13065 乘积和 195 平方项、证书数组 150840+192n B 与已保存静态成本表相符。n=1 时原 Dual proposal 数组 4776 B，小于新 5672 B；这正支持原稿不作无条件内存优势或速度主张。

这些是定义域内的逻辑成本，未计入所有 caller-held batch、编码、allocator、teacher 或端到端等待；原稿已经明确不将它们解释成 wall-time、CPU、RSS 或收费。原整数证书、retention、completion 再验证与 teacher 成本可能主导，不能用 proposer 少算推出完整训练比例加速。

严格 margin 的完整 binary-scaled gap、M=0 拒绝、严格小于及 A<2^100 均按此前独立读过的原证明保留。本次未重跑其 448+13 有限检查。

## 7. 两项可选范围润色

Epoch §3.3 的“所有实际异步操作持有 guard”最好限定为“该 LocalCell 路径的实际操作”，避免读成整个 Agentd 或所有宿主任务都已由此机制覆盖。当前明确仅同宿主、无 teacher 在途的窄域结论应保留。

“冷启遇到缺失就 HOLD”应保留真实首次 Starting=1、create-only 新目录/新 frontier 的初始化例外。已存在目录缺文件、后继 generation 缺历史、cold Open/Sealing、不完整记录仍拒绝；不能把缺失视为迁移证明。实际源码在失去 `usable_open` 后才写 Sealing，I/O 或 ACK 不确定不会自动恢复 Open。这两点没有新增源码缺陷。

## 8. 最终接受条件与剩余范围

根作者已接受 R1–R4。最终文稿应绑定新 size/SHA，保留本原稿，并明确 S1/S2 当前状态。按这些修订，本审没有提出新的数学反例或要求新的模型/原生实验。

这份综合报告可以说明已有源实现、静态发现、有限证明、明确失败和待验收条件；它不能关闭生产 trust bootstrap、当前 ModelUpdate 来源、跨仓真实 handoff、独立任务效用、teacher-independent foundation 或长期无限容量。接下来的 handoff 交付仅应是现有真实路径的验收条件，不新增未资格场景来冒充执行闭合。
