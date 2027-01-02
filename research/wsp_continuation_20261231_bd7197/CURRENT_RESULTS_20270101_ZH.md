# Hepta Neuron / HeptaTrader Weight-Space Programming — 当前结果 R32

**两份实际保存的 F32 权重补丁已通过独立精确复核：各自满足全部 379 条原约束，冻结的 48 个旧权重字保持逐位一致，且两份补丁在三个固定权重成本指标上都低于原锚点。** 这关闭了两份具体保存字段的可行性与成本核验。原 C.score 下游质量比较按另一份冻结协议推进，不能提前写成能力或交易收益提升。

本轮还实际执行了 48 案例 HIA guard 的首次正式资格流程，定位到原生调用参数准备契约不一致导致的拒绝。失败完整保管，R2 源码独审通过，39 份源文件已物化，新 19 函数 Core 已真实生成、外部退出 0。新的资格验证单独验收。

同参数域同目标的直接编辑/BP、完整金融状态与动态 NDU、新确认数据、通用 HIA 规划及回滚仍有未闭合项。生产采用和真实交易调用为 0。全部 blocker 与实际持续 20 小时工作完成均未登记为 true。用户日期采用 America/New_York，报告日期为 2027-01-01；原始进程记录保留 UTC。

## 1. 实际结果及边界

| 项目 | 本轮观察 | 结论范围 |
|---|---|---|
| 保存 KKT→F32 字段 | 精确核验 384 个 F32 字；锚点与两个字段共 1137 条检查 | 两个具体 payload 各 379 条约束通过，无新求解或候选生成 |
| 权重成本 | 三个目标及六个相对锚点的精确差值均改善 | 固定权重成本下降，尚非任务质量或净收益 |
| 首次 HIA guard | 2 次编译、96 次 VM 返回，原生准备接口契约拒绝，整体 exit1 | 原失败保留；接受计数零不等于物理工作量零 |
| Guard R2 | 52 份源/运输文件独审；39 份实际物化；一次 author 生成同一 Core | 修复来源与实际生成核实；新的 VM/native 资格继续 |
| Colab 对称控制 | 正常分配/绑定，上传后读回校验 OSError，云端终态未知 | 仍沿原身份诊断，无有效数值结果 |
| Pocket4 | 控制器 HOLD；24 小时窗口无开放区间，collect 未调用 | 服务 active 不等于训练；成熟样本数未知不等于零 |
| 数据/执行通路 | feed16 次均 SOCKET_CONNECT_FAILED；execution 自动重启、exit6 | 独立管线故障，不能用重训修复 |

证据：[保存字段实际核验](primary12_private_colab_v1/hcsn_saved_fields_verifier_v1/actual_complete/)、[原生失败](native_guard48_v1/first_qualification_actual_failure/)、[R2 源码独审](native_guard48_v1/finite_source_independent_review_r2/)、[R2 实际生成](native_guard48_v1/r2_source_generation_actual/)、[Pocket4 诊断](pocket_current_identity_v12/hold_and_capture_diagnosis/)。

## 2. 两份实际 F32 补丁

原 KKT→F32 r2 整体仍为 FAILED：最终运行时一致性检查失败。此次只使用已保存的两个 payload 和原约束独立核验，没有重复求解、采样或生成候选。

| 固定指标 | 原锚点 | L1 字段 | L2 字段 |
|---|---:|---:|---:|
| posterior linear L1 | 0.1136833770090367 | 0.1096640373807365 | 0.1113570576093928 |
| ½ aᵀHa | 0.000393344987608454 | 0.000350983634724477 | 0.000341322146516298 |
| 物理 posterior L2 squared | 0.000786689975216907 | 0.000701967269448953 | 0.000682644293032596 |

小数仅供阅读，原结果保留精确有理数。原总预算为4，总 L1 成本分别为0.5665910205558265、0.5625716809275263、0.5642647011561826。两份补丁改变28/32个F32字，对应7/8个系数，旧48字不变。

独立 verifier 真实执行于本地 executor，exit0，最终 fsync 后 elapsed 0.727270756秒；17份输入共3,742,830字节、26份源码核对，87个运行时文件前后不变。没有把它标成 Colab 或 H 远端执行。完整包93份原文件、95个ZIP成员已存 Library。

新消费者源码及独立审查冻结：1408次新 C.score，2112条旧分数复用，708个保护动作观察。70项是7种方法对×5设计×2家族的汇总，仍只有32个独立seed pair。预测封存之前仅消费TRAIN特征/id/split及设计身份，之后才解码标签与旧分数；原1920项不重算。实际运行需匹配 NumPy2.3.5，并完整保存整个新目录与失败。

此前八字段5632次C.score不是这两个新字段的结果：TRAIN324→346，IID20→22，高风险24→22，恢复字段与当前字段决策相同。现有证据没有支持跨类别统一提升。

## 3. 同域直接编辑与 BP

新增的结构结论已从原标签、原约束与保存动作逐行核实：354个受保护动作中332正确、22错误，错误全部来自dynamic_old_sign；另30行current正确14。在最终物理guard确实保持同一动作的条件下，任意同域编辑或BP最多正确332+30=362/384，至少22错被合同锁住。当前346/384最多还可增加16个正确，未证明上界可达。原zero-q parent为324/384，不能与current混称。原margin严格正，零分数不提供例外；连续点仍须最终F32验收。该界仅针对原TRAIN，详见[完整证明与保存数据核验](fixed_field_protected_accuracy_bound_v1/THEOREM_AND_EVIDENCE_ZH.md)。


12维主对照直接推进，无需等待24维镜像对称控制。主问题固定同384条TRAIN、同特征/目标、λ=1/256、原379约束和旧48字。新协议提议一次dense QP与128次全批梯度及128次真实同域投影，统计构建、求解、投影和目标评估均计费。精确可行点保留有理表示，不能未经检查将它round成“可行F64”。固定的F32路径与原字回退分别记录；新科学预算仍需对应实现与审查。

公开ALTER既有固定问题：初始目标411.5628648754296，闭式编辑0.7052909052168512，256步dense GD 0.8231131985746583，256步固定BA-GD 0.9989170019114042。其保存数组与211项算术已独审，没有再跑512次更新。该固定公开问题的优势不能外推为HeptaTrader全任务优势。

## 4. HIA 原生资格：从真实失败修复

官方 SDK 将原生案例准备成 function/arguments/expected，expected 来自同次 baseline VM 的官方观测投影。旧研究侧 Boundary.profile 要求它等于未准备的48案例，16个不支持案例原本没有expected，因此发生 FORTY_EIGHT_FIXED_CALLS 拒绝。没有修改官方SDK、案例或判定标准来消除失败。

失败关闭目录完整保管71文件、2,880,562字节；SDK日志是32个连续完整JSON对象，不能按一行一条读取。最终私有包1,548,459字节，SHA256 3cdd2943f006aba5ae7f80a2ec96fca911b2c27bdc1220ff2a6fd043b729659a，已存Library。v1整体失败保留。

R2分别绑定原始VM案例和完整prepared原生案例，检查前记录调用尝试，四个完整runner返回对象先持久化再投影和连接。原author、48案例、8宿主拒绝、算术oracle、资源限制及官方SDK不变。32个完整oracle案例保持独立；16个不支持案例仍只作拒绝/差分，不从baseline投影制造算术oracle。

实际stage：H 1a2d4821814-5600-3eb4，exit0，39文件12AST。实际生成：H 1a2d484c12f-5600-3eec，exit0，author1、SDK/VM/native0。Core331253字节，SHA256 2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d。实际派生Core已由独立审查六块同版本完整读回；正式metadata为H1a2d493d45a-5600-3fa5、exit0。R2资格H1a2d4974782-5600-3fe9也已获外部exit0/full/durable/terminal；固定96VM/96native计数及完整返回保管正在独立复核。

此前单一固定候选587 install/restore、582范数/591104配对检查继续有效。它们与本次有限guard资格均不能替代任意checkpoint的通用规划、真实708行保护域或完整回滚系统。

## 5. Pocket4：数据、状态与权重分别定位

当前HOLD原因已从部署源码确认：既定24小时窗口无开放区间。计划需36,365,000毫秒，另有660,000毫秒训练/分派及120,000毫秒前置时间。resident guard在collect之前返回，成熟样本数量仍未知。

当次内存8,179,458,048字节低于8GiB门槛，PSI avg60=0.28高于0.1，另有资源阻断。八份部署源码/配置哈希相符，纽约日历逻辑匹配，没有证据支持跳过日历或资源条件。源码日历下一正常窗口起点为纽约时间2027-01-03 17:15；这只说明现程序日历输出。

16次feed失败均为socket连接错误。当前purpose-scoped服务观察为execution activating/auto-restart、exit6、MainPID0；gateway active不等于业务ready。已有日志链为execution invalid→gateway readiness timeout→tools.sock missing。历史E5只在12月25日快照得到证明，不套用于当前故障。

四份配置模型文件仍与原研究固定对象一致。当前收益记录缺完整费用、模型行为身份和成熟标签，不能用于净收益验收。后续新样本须由正常通路产生，绑定checkpoint、状态、动作、费用、停止/重置与成熟标签。

## 6. 最新主线与端到端接口

发布前观察main已前进至ff7a0dc462821bdfc168728f29168cc189846fab，新增部分列入后续接口审查。本节深审固定到da321d218b4bb5444322873aa05080b9a8cb50c5，限Gaussian causal forecast R2原生记录及独立保存审查。上游报告46次native、40个不同输入：6正例各重复一次，33输入拒绝，1数值拒绝；没有新状态转移、观测拟合或交易。

t64概率0.030334306143773093超出旧fee-aware ACT支持域[1/8,7/8]。这是明确的跨层域不匹配：forecast数值正确仍可被ACT拒绝。扩域须单独验证，不能把概率裁剪进旧区间来宣称修好；该新实例也不能解释全部更早的Pocket ESCALATE。

| 链路 | 尚需真实接线和验证 |
|---|---|
| 状态/Belief | 特征时间、cursor、联合后验、模型身份；不能各切片独立归一化 |
| First-Passage/Reset | 停止边界、survival、命中事件、reset分布及后继预算；终点符号概率不等于首达 |
| Call/Put | 两通道真实payoff与费用；ACT/ESCALATE本身不是金融Call/Put |
| Continuation Q | 同条件律、后续策略和成本；终点分类分数不是动态续持价值 |
| NDU | 全局目标、单位、成本位置与策略类；局部成本下降单独验收 |
| 编辑生命周期 | 当前checkpoint身份、受限patch、独立行为验证、失败恢复及真实消费 |

共同H逆变换的已审结论仍有效：共同递增逆变换保持单目标排序，但不保持任意配对差的驻点；U之后扣成本时KKT含H′(U)∇C，不能偷换为F−C的优化问题。完整金融对象和跨模态全成本仍未绑定。

## 7. 最新 WSP 与 REA

已重新核对 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)、[A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)、[From Diagnosis to Repair](https://arxiv.org/abs/2612.14947) 及 [ALTER官方项目](https://lzrbit.github.io/ALTER/)。它们支持基于具体结构定位与编程修改的研究路线，不能由标题推导GPT读取任意权重即可普遍提升。ALTER包含先训练LoRA，公开闭式组件与完整agent方法分别报告。

**纠正R31对REA的归类：用户所指是 [Reverse Engineer Anything](https://github.com/morluto/rea)，不是尚未取得隐藏checkpoint的WSP论文。** 固定来源ec47190da03da0f7022cb23c2f8bcf3c95c120a9。应借鉴agent选工具、保留原始与规范化观测、分页、显式覆盖范围和失败恢复。原“REA作者隐藏模型复现”合并blocker已更正。

Hepta已有model inspect/read/session及HIA inspect/candidate/verify/emit/evaluate/adopt/rollback等接口，需要围绕真实checkpoint和内部状态图连成系统。部分现存解析器与权重工具仍为Rust，不能凭MCP工具名声称完成全HIA。具体对应和来源绑定见 [最新研究复核](latest_research_update_r32/)。

## 8. 计算资源与原身份恢复

本轮优先经HeptaRuntime正常Colab/Kaggle路由：三个Kaggle账户返回401；Colab qiqian的活跃任务需显式绑定，sunfo忙，tomas在正常评估及plan两次观察中可用。新的对称控制按正常profile分配、绑定并提交一次。

任务wsp-bd719729-fixed-field-saved-symmetry-v1，provider key hc-2943215d7048f15464e2397e26b12e17610ace4d，现为RECONCILIATION_REQUIRED/stopped=false。原stage日志把OSError定位到上传后的archive_readback_verify，未见science_wrapper_execute入口。它与较早EWMA未知任务是不同身份，均未以换key、账号、扩大限制或强制释放来关闭。

旧diagnose-inputs只支持Kaggle/qiqian，本案Colab/tomas返回ORIGINAL_ROW_SCOPE_INVALID，是诊断入口不适用，不是新的上传失败证据。正式stage-inspect外部exit0，四个原对象本次均ABSENT_THIS_READ；接口明确不推断历史未执行，不改变任务终态，也未授权释放或重提。正常取消请求已按原身份发出；其H作业1a2d49cf55e-5600-4041当前launch_unknown，尚不能声称取消意图已落地或云端已停止。继续按原H/job身份取证。没有为满足时长启动空跑或每小时续研计划。

## 9. 当前 blocker

| blocker | 状态 | 继续执行的判别性工作 |
|---|---|---|
| 两份保存F32的可行性与成本 | 已关闭，限具体payload | 原C.score消费者实测 |
| 同域直接编辑/BP | 12维协议已封，实现继续 | 同目标、全部求解/梯度/投影成本 |
| HIA Guard48 | v1失败保管；R2派生/metadata通过且资格外部exit0 | 固定计数、完整返回与运行保管复核 |
| Pocket4数据与净收益 | 日历HOLD与socket故障已区分，未关闭 | 正常管线恢复及新成熟队列 |
| FPT/Reset、Call/Put、Continuation、NDU | 局部理论/实现有进展，端到端未关闭 | 同状态、条件律、成本、动作时间、后继策略 |
| 原云端未知任务 | 未关闭 | 原身份观察、正常停止及清理回执 |
| 通用原生WSP agent | 工具与单候选生命周期部分已有 | 内部图、规划、真实消费者、独立验证与回滚 |

每次形成可核验增量即自动提交GitHub，失败与样本暴露属性同时保留。完整证据身份在ARTIFACT_MANIFEST.json；CURRENT_EVIDENCE_STATUS.json保留各轮历史与当前机器可读状态。私有原始数据和日志归档存Library，公共仓库只收源码、合成结果与必要聚合。
