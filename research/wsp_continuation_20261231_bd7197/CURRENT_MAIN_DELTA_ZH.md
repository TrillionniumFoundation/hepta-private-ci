# 主干定域核对与历史记录

## 2027-01-01 当前增量

最新定域对接见[原文、来源和范围](read_only_main_increment_v4/LATEST_SOURCE_AND_NDU_UPDATE_ZH.md)。PFT/FBSDE固定e9f798，另有完整收益L2源码身份固定e367716；未声称全仓已读。最新count原实验已有48 VM/72 native，本次独审116项元数据，不替代本任务329f的Pocket SDK或实际金融收益。下文保留以前固定快照的审查，不能将其中旧native=0读作当前全仓状态。


审阅日期：2026-12-31。仓库 TrillionniumFoundation/hepta-private-ci。
基线 2b65676c72519ba04e220f21771082f1de91ba4d；固定终点 **014bd327fe8df5fcff06cce6970ba37529949e21**。只读 git rev-list --count BASE..HEAD 确认 **55 个提交**。本文“主线”只指固定终点，不指移动的 main。

**结论：新增研究细化后续实验与采用条件，没有闭合本轮 reconstruction Checkpoint 的状态能力、生产采用或完整原生 WSP。** 本轮仍是十候选中 8/10 通过原开发集非退化门，0/10 在 validation 胜静音，全部禁止生产晋级。其他主线成果不计为本轮新增实验。[协议](PROTOCOL_ZH.md)、[结果](actual/RESULT.json)、[主线账本][ledger]

## 1. 覆盖范围

六份指定文件均按固定 ref 完整阅读，另读相关提交、路径差异、基线目录、后续接受记录、部分 owner 源码和测试源。本次无新样本、模型/LP/训练调用，无 Rust/HIA/云资格，无冻结源码/结果/Git ref 修改。主线数值是读取保存证据，不是本次独立重执行。

| 指定文件 | Git blob | 基线差异与证据 |
| --- | --- | --- |
| [R2_BLOCKER_LEDGER][ledger] | 1f7f930399089f29693096a6d8e69d6750aad33e | 更新；all_original_goals_closed=false |
| [R2_RESEARCH][r2] | 802f2450a7da983af77cd8e565ce83942db80841 | 更新；数学/历史实测/开放项综合 |
| [state_projection README][projection] | 10ac199a8acf3ac0a51b0ff2002a2e6b5dfc2826 | 新路径；12-case 源冻结、未实测 |
| [POSTERIOR_DECISION_THEOREM][posterior-theorem] | 2a69a6dcb078e266f43b60209d81f7bae9e668ee | 新路径；已知混合律决策定理 |
| [ADAPTIVE_RESTART_AND_SEGMENTED_NDU][restart-theory] | 36a84ec149980aee7c730ebf3992b91d9b19d98c | 新路径；条件统计/NDU 定理 |
| [AFFINE_JOINT_OBSERVATION_FLOOR][floor-theory] | d79697c69a6aa3993656a04e1031effcfcd1ccfc | 新路径；整段条件观测下界 |

基线已含 STATE_FLOW、DUAL_CHANNEL_FLOW、48 维 posterior 结果与字段、窗口任务编辑和 FIRST_EVENT_OBSTRUCTION。再次引用/复算不能计作新科学执行。旧模块认识主要来自完整 R2 报告，本次未重审其全部源码。[R2][r2]

后续记录比早期“待审”标题更新：restart 数学 ACCEPTED_SOURCE_WITH_STATED_ASSUMPTIONS，floor ACCEPTED_CONDITIONAL_THEORY_AND_FINITE_DESIGN，restart Rust ACCEPTED_SOURCE_AND_FORMAT_PREPARATION；均不等于科学/原生资格已执行。[restart 接受][restart-review]、[floor 接受][floor-review]、[Rust 接受][restart-source-review]

## 2. 对象不能混合

| 对象 | 实际任务与状态 | 可借用认识 | 不支持的外推 |
| --- | --- | --- | --- |
| 本轮 reconstruction HCSN | CURRENT.original_ndu.pt；固定64维语音特征，仅改末层W/b；图像固定；128原子NDU | 实际编辑、bias、重放恢复 | 不是 Laya、E6、金融自由边界或12-HMM权重定位 |
| 自由边界窗口 HCSN | 首达/reset/不应期；两层20参数；四个暴露控制点 | 状态不足、可达性、严格终点门 | 不是 reconstruction 同名权重 |
| HCSN/EWMA+q | 24原特征+24 posterior；354 TRAIN约束 | 预算可达性、过滤成本 | 两者均获益，不是HCSN独有优势 |
| ProgramCell | 布尔状态、15事件、整数矩阵、first-match | 精确编译、受限编辑、typed owner | 不是连续HCSN或未知语义学习 |
| NDU/restart/morphology | 给定law/误差/漂移/迁移条件 | 数值、来源、预算、采用权分离 | 不提供自然law或生产收益 |

依据为[本轮协议](PROTOCOL_ZH.md)、[R2][r2]、[posterior验证][posterior-validation]、[ProgramCell][program-protocol]。本增量审阅没有重新检查 pocket4 进程或采集 Laya/E6 权重。

## 3. State：闭合全状态不等于有限表示已便宜可用

固定系数闭合状态是活动距离、不应期年龄两个有限测度。Killed kernel、首达回流、延迟 reset 与初始年龄退出给出 Markov 演化、质量守恒和同核 TV 非扩张；相同当前均值、计数或流量不保证相同未来。年龄原子平移还说明 TV 非扩张不自动给出 TV 强连续或参数可微。移动边界、不同核与反馈需额外误差条件。[R2状态流节][r2]

新 projection 包冻结两档网格×三漂移×两初态共12例，显式记年龄格、距离节点、尾质量、dyadic转移和弱误差；时间格合同曾修正。STATIC_CHECK 仅 AST/身份/静态合同，Gaussian_calls、matrix_builds、panel_runs 均0。科学结果须配成功 execution receipt；0.02/0.01事件误差门不是已实测结果。[README][projection]、[静态检查][projection-static]

本轮 bias-only 几乎解释全部直接编辑收益，尚不能唯一归因状态不足、任务目标弱或输出偏置。应先用合法状态干预验证冻结特征的作用，不能凭解析正确继续扩大同类 decoder 训练。[RESULT](actual/RESULT.json)

## 4. Belief：TRAIN已可达，新数据保持仍未执行

### 4.1 已有实际结果及成本

两次保存的 Colab LP 得到 HCSN+q、EWMA+q F32字段，在同一354约束、预算4下，实际 RMS 加权L1改变量分别 **0.4612720851965845**、**0.4686409411232564**。两者 TRAIN 90/128→114/128，修复8指定错误、保留90原正确静态行和256旧动态符号。该结果在本轮基线已存在；新主线补 root 保存字段 Fraction 复核和综合报告。[R2第10.1节][r2]

q 改变字典几何，旧24/25维严格不可达仍成立。q有23连续自由度，24个F64预测状态最低192字节，另计对象/临时数组；共享过滤实际24,576 bank、294,912 hypothesis更新。零BP仍有两次LP优化。弱边际对偶下界与1.1倍缓冲候选不是同一目标，其差不能叫精确最优性gap；q误差证书不包围旧神经特征全链。两种表示均获益，尚不支持HCSN独占优势。[R2][r2]

### 4.2 新定理规定强基线

若12-HMM混合律正确、目标是当前二元状态、信息相同，b=Σ(q_plus−q_minus)，固定平局后 sign(b) 最优；任意d的超额风险 E[|b|·1{d≠sign(b)}]≥0。同历史的HCSN特征不增加条件信息。本次阅读确认此恒等式，但不能外推错设law、未来任务、其他支付/费用或额外训练信息。下一步过滤通常需完整q；保护旧预测也可能保护错误。16个b-only失败不能全算符号冲突，边际不足也可失败。[决策定理][posterior-theorem]

### 4.3 新验证只有冻结源码

posterior_validation 冻结两个字段，六已知合成场景×128镜像seed对，共768对/1536条，零LP/BP/GD；保留unknown-bank及更强过程先验。实际场景含网格外参数、确定时点翻转，模型内disagreement penalty不是真实生成律超额风险。协议逐场景+5/−2百分点门，统计单位seed对；清空fast/slow、q重置合法均匀先验且不重拟合，可分辨bank独自承担的收益。但source-only记录所有seed/core/LP/float-bank/exact-reference调用为0。[协议][posterior-validation]、[状态][posterior-validation-static]

可借用固定字段、合法干预、强基线方法，不能把合成HMM的q放进语音decoder就称修复Belief。主线没有替本轮补未见确认集。

## 5. Reset/Call/Put：先判可达，缓存服从动力学

窗口原编辑h:0.2→约0.185895，计数严格达标、14/14资格通过，四项任务损失却全升。任务对齐编辑h→约0.2142995，四项损失严格上界全降，均值0.023282252522592008→0.02284743236039834，改善1.8676%，13/13通过、保存实验参数。旧不利结果保留，实验ADOPTED不是生产部署。[R2第10节][r2]

同窗口固定x0/漂移/噪声/T，仅改正a/h，首次事件不消失：M(T)≥F(x0,T)>1351/3000=0.450333…>0.43。此坐标族不可能到目标；19有理数检查不是模型试验。改上游/初态/漂移/噪声才是新合同。这不证明本轮decoder不可达，可借用“固定编辑族→可达性→求解”的次序，不对已反证的族反复换seed。[R2][r2]

双通道共享潜在扩散、噪声和交叉协方差，不能按独立观测加倍信息；金融Call-like equity与risk Put-like不是普通欧式put-call parity。Reset作用整个law，物理时间须保持。新增continuous-feedback resolvent提供有条件Green收缩/敏感度/再生reset Laplace/截断设计，但示例Gaussian参数约[−71,1]超出现有native资格[−8,8]；全域正性、误差、验证积分仍开放。固定q discounted resolvent不是有限T CDF/flux。[R2双通道/反馈节][r2]

本轮仅当前缀参数、状态、观测时序全固定时可缓存。改reset、belief、边界、共享通道或反馈须沿真实依赖图失效；只改一个scalar或前缀权重未变，不保证后继有状态轨迹未变。

## 6. NDU：统计与law条件不能被数值门代替

### 6.1 Restart已获数学接受，持久运行仍分开

新定理用停止时刻分段、可预测采样、完整有限outcome字母表，对段内历史条件law平均给time-uniform TV覆盖。每行不可退预算α[j,r]≤α[j]/((r+1)(r+2))，r序列总和1。触发restart的已见结果属旧段，迟到标签保留生成段。不能后选好窗口，也不能将已花完整α的旧序列改名首段返还预算。N=0可以使不确定性变大，重启不是自动改善。[定理][restart-theory]、[21点接受记录][restart-review]

结论依赖物理law漂移界；权重变化不等于环境漂移，未访问行也按全局时钟累计漂移。缺标签不可丢掉，candidate/proxy差异是临时项，未知费用/漂移不能填0。这约束Agent反复试编辑的选择偏差和遗漏成本。[定理][restart-theory]

restart-family Rust已有完整源码包和独立静态审阅：64行、每行≤16结果、128旧段、预算/容量耗尽显式拒绝、整批原子restart。README“待审”落后于后续接受；准确状态是源码已接受、允许格式化/集成准备，compile/tests/provider实际均0。14计划案例、95计划公开调用不是实测。局部clone/快照原子性不是持久CAS、单一生产谱系或防回滚完成。[README][restart-source]、[源码审阅][restart-source-review]、[handoff][restart-handoff]

### 6.2 分段NDU的采用误差账

有限历史树需共同完整状态/动作、固定目标/时钟并覆盖零概率历史。价值盒[−M,0]，βM≤1、ρ>λ≥0及费用不变盒条件下，子价值坐标导数非负，C=1/(1+δ(ρ−λ))。原文符号下：

E[v]=min(M,max_a C·(max_z E[v,a,z]+(M+βM²/2)ε[v,a]+δe_r[v,a]))。

它覆盖每个完整政策；最优政策regret另含两个模型误差与规划误差。采用须在同一当前环境满足：

Jhat_new−Jhat_old > E_new+E_old+ν_new+ν_old。

E支付law/状态/递归/费用，ν支付数值；旧模型历史环境结果须运输到共同当前环境。本次阅读未发现可省略这些前提的推理。[定理第7节][restart-theory]、[接受S15–S19][restart-review]

本轮[Q16审阅](Q16_GATE_REVIEW_ZH.md)只针对已导出均匀128原子law，其保守区间可贡献ν，不能提供真实law的E，也不自动连接观测、模型、owner与采用。固定law上NDU单调/凹不使“权重→状态→核→价值”全链自动凹；inverse-tanh ridge公共球唯一解仍是代理最优，不是原NDU全局最优。

### 6.3 Affine floor补Belief分母，不制造真实概率

同α∈[0,1]仿射插值b、K，固定共同状态与观测语义，qhat_y(α)=(1−α)²A+α(1−α)S+α²C，A/S/C非负。闭段严格正当且仅当A、C均正，min(A,C)/2是保守下界。A=C=1、S=0时中点只1/2；A=C=0、S>0可在内部生新support，不能只用端点判断整段。[floor定理][floor-theory]

dyadic u128范围和Bernstein下界不提供真实law：仍需整段TV误差δ及q_star=min_y floor[y]−δ>0。单点误差、伪计数、clipping不够；posterior误差被1/q_star放大。τ²B_K/8余项依赖真belief仿射、真核全段二阶导界，不证明learned encoder满足。[floor定理][floor-theory]

接受记录保留old_dyadic_q_floor_verified=false、true_q_star=null、natural_calibration=null、native_implementation_qualified=false。可指导未来Belief/Continuation可验证区间，不能为当前checkpoint/市场law填未测正下界。[floor接受][floor-review]

## 7. ProgramCell与owner：接口进展不是全HIA WSP

完整阅读program_cell.rs、cell_journal_readback.rs、cell_journal_eligibility.rs，以及Program eligibility、typed readback、Sparse eligibility测试源。ProgramCell只读受限数值JSON，拒未知字段、固定first-match、检查one-hot/代际/scope/frontier/链/时钟。状态是布尔阈值，Q24接口不等于连续renewal或reconstruction decoder。[Program源码][program-source]

readback保留sealed kernel的真实checkpoint类型，读取当前独立witness下完整acknowledged journal；只读锁排斥writer，pending可读但不重dispatch，不修复未知尾、不推进witness。TemporalV2 split genesis需原source/target和保留身份。快照不是新执行许可。[readback][readback-source]

eligibility从活的原typed owner历史action checkpoint取得，Cell frame anchor与数值digest分开。只接受Sparse/role-Sparse/mixed-Sparse，Temporal/Program不能改名eligibility。monotonic time是checkpoint时间，不是effect commit或反馈到达。测试源覆盖cold reopen、pending、类型错配、anchor混淆和witness漂移。[源码][eligibility-source]、[Sparse测试][eligibility-tests]、[Program拒绝测试][program-eligibility-tests]、[typed测试][typed-readback-tests]

a9b8126b09d74db2e1088917d577de129f082508提交作者记录组合410 tests passed、zero skipped；c193013b…记阶段394、最终410。本文仅引用作者记录，未读完整执行日志或重跑，不升级为本次独立执行/生产结果。[eligibility提交][eligibility-commit]、[readback提交][readback-commit]

新ProgramCell协议四候选各256状态×15事件，另84轨迹；真实repair只改CANCEL列，冷进程读数值产物，不能重编译正确程序冒充编辑。有限全转换+闭包若成立，可归纳任意长合法串；不覆盖真实设备、异步环境、未知编码。协议明确作者尚未跑联合面板；固定目录只有源码/理论/协议，无联合RESULT/qualification。因此不能称3840转换、84轨迹均在Python/HIA/Rust实测。[协议][program-protocol]、[目录][program-tree]

可用接口方向是对象身份→action-time state→编辑域→候选字节→实际消费→恢复。它未证明GPT理解dense电路，也未把Torch隔离恢复变成生产崩溃恢复；Rust/hosted-Python事实须保留。

## 8. 最新morphology：有云端实测，最新算术仍非机器资格

补读固定head末两提交对应的cloud receipt、HIA migration attempt、radius-switch独立报告/理论，均为其他主线研究。

| 保存证据 | 真实范围 | 边界 |
| --- | --- | --- |
| Colab morphology | 15 tests、0 failures，声明比较系统与有限记录 | agentd_qualified=false |
| affine migration HIA | 原x230请求仍UNKNOWN，workload超过文本上限；native cases=0、adopted=false | 保留/观察原身份，不当成功、不重复分配 |
| radius-switch | 本地Fraction/u64独立解释21,087唯一输入、0 mismatch；另1,024组合 | native admitted/executed均false，缺机器/ABI精化 |

来源：[云receipt][morph-receipt]、[attempt][migration-attempt]、[独立报告][radius-review]、[理论][radius-theory]。本次没有调用服务或重算。扩大参考半径使“超额为0”不等于物理误差归零；量化gain、完整延迟史、残差、共同单位、舍入、owner message/epoch/fence仍需证据。这与Q16原则一致：算术好数字不是任务改善。

## 9. 本轮实际结果仍成立

原RESULT SHA-256：64ab7e5fe220a1a56efbd821d42c9315f5b6ef558566513e61c4b75917fec360。环境离线前只读重算匹配；JSON为development_data_previously_exposed=true、pristine_confirmation=false、hia_execution=false、production_weight_adoptions=0，10候选0失败。[RESULT](actual/RESULT.json)

| 暴露test语音MSE | 值 | 解释 |
| --- | ---: | --- |
| parent | 0.0007522147484893147 | 原比较父代 |
| silence | 0.0001626565077991375 | 强退化基线 |
| direct10% | 0.00024907049397334487 | 改善parent，仍输silence |
| bias10% | 0.0002495605570699981 | 接近完整编辑，状态贡献未确立 |
| 原F Adam10%，64步 | 0.00024135857957683135 | 受控臂优于direct，仍输silence；非最强BP |

bias-only降低约为direct降低的99.90%，是固定候选算术比较，不是“状态无用”普遍定理。direct含Gram/eigh约74ms，F Adam10%约505ms，没有墙钟匹配/最强训练基线结论。[协议](PROTOCOL_ZH.md)、[RESULT](actual/RESULT.json)

80条真实候选完整重放和字节恢复只证明缓存/隔离编辑。新确认集、真实owner采用/崩溃恢复属其他层。保留8/10原开发非退化通过；silence是原协议另行报告的强基线，不能事后冒称原硬门再把通过写成执行失败。

| 模块 | 主线实质进展 | 本轮闭合情况 |
| --- | --- | --- |
| 状态 | 全测度闭合、投影源码、posterior干预协议 | 未归因内部状态权重 |
| Reset | 任务方向、首事件下界、feedback条件 | 未编辑本轮reset权重 |
| Call/Put | 共享law/噪声/reset结构 | 未定位本轮双通道因果缺陷 |
| Belief | 48维TRAIN可行、Bayes合同、验证源冻结 | 非本轮语音能力，未见保持未运行 |
| Continuation Q | 有限完整政策误差传播 | 未验证本轮真实条件law/continuation |
| NDU | 数值门可接统计/漂移采用条件 | 固定128原子评价，不是全局权重最优/生产收益 |

依据：[R2][r2]、[posterior][posterior-theorem]、[restart][restart-theory]、[floor][floor-theory]、[本轮结果](actual/RESULT.json)。

## 10. 不改冻结停止规则，细化后续投入条件

本次不增加第11候选、不改TRAIN/dev、阈值或用暴露test选超参，其他主线结果不追认本轮生产采用。下一份未执行合同应使用：

1. 同一表示/坐标族已严格不可达，停止该族重复优化，保存对偶/首事件证据；新状态/坐标另立合同。24/25维失败与48维可行同时保留。
2. 仅消偏置、仍输退化基线，先固定字段做合法状态干预，比较无状态/Bayes与新样本；加步数不等于定位缺陷。
3. 改动力学即重放真实后继路径，缓存按依赖失效，保护列不等于保护所有历史。
4. 采用支付任务、数值、law、统计和资源成本。Q16仅覆盖自身数值项，失败概率不可返还，未知漂移/费用/权限保持未知。
5. Rust测试、HIA算术、Colab数学、真实checkpoint与生产owner分开验收，不能合成一个native passed。

这不是结束研究，而是避免已定位障碍消耗成重复训练。应优先状态归因/未见保持、原模型→完整law→保守门→真实owner证据链；取得具体新证据才关闭对应blocker。主线仍all_original_goals_closed=false、continuous_twenty_hour_claim=false，本文没有依据改true。[总账][ledger]

## 11. 未覆盖项

这不是55提交逐行全仓审查。未重读/执行projection全实现和12例；未逐行审posterior-validation五模块；未重跑LP、整数posterior、窗口、PFT、Gaussian ELF；未逐行审restart四Rust模块与全部依赖；未读全部Cell replay/genesis/effect dispatcher或Rust原始日志；未重跑morphology或观察UNKNOWN新终态；未重查pocket4/Laya/E6。全HIA自托管、全网电路理解、自然泛化、同质量全成本、生产交易收益均未由本文证明。

原计划本地写入在dispatch前因环境离线中止。恢复后/tmp原树缺失，本文按root指定写入workspace持久publication目录，并另备份ROG。这是新审阅文档的交付，不是重写科学程序。原证据身份仍由[源码冻结](SOURCE_FREEZE.json)、[RESULT](actual/RESULT.json)、[诊断冻结](POSTHOC_SOURCE_FREEZE.json)承担。

## 固定主线引用

全部blob/tree引用固定014bd327fe8df5fcff06cce6970ba37529949e21；提交引用用自身SHA。这些是此前/并发主线研究，非本轮bd7197新增科学成果。

[ledger]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/hcsn_free_boundary_audit_20261230/R2_BLOCKER_LEDGER.json
[r2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/hcsn_free_boundary_audit_20261230/R2_RESEARCH_ZH.md
[projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/state_projection_20261230_r3/README_ZH.md
[posterior-theorem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_DECISION_THEOREM_ZH.md
[restart-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/adaptive_restart_calibration_source_v1/ADAPTIVE_RESTART_AND_SEGMENTED_NDU_V1_ZH.md
[floor-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/affine_joint_observation_floor_v1/AFFINE_JOINT_OBSERVATION_FLOOR_V1_ZH.md
[eligibility-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/cell_journal_eligibility.rs
[readback-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/cell_journal_readback.rs
[program-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/program_cell.rs
[program-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/program_cell_20261231/PROTOCOL_ZH.md
[restart-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/adaptive_restart_calibration_source_v1/reviews/ROOT_MATHEMATICAL_REVIEW_V1.json
[floor-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/affine_joint_observation_floor_v1/ROOT_THEORY_ACCEPTANCE_V1.json
[restart-source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/restart_family_source_v1/README_ZH.md
[program-eligibility-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/cell_program_eligibility_tests.rs
[typed-readback-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/cell_typed_readback_tests.rs
[eligibility-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/codex-rs/hepta-neuron/src/cell_journal_eligibility_tests.rs
[restart-source-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/restart_family_source_v1/ROOT_SOURCE_REVIEW_V1.json
[restart-handoff]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/ndu_portfolio_continuation_20261229/restart_family_source_v1/ROOT_PUBLICATION_HANDOFF_V1.json
[projection-static]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/state_projection_20261230_r3/STATIC_CHECK.json
[posterior-validation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md
[posterior-validation-static]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/posterior_validation_20261230_r4/SOURCE_ONLY_CHECK.json
[morph-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/cell_system_review_20261231/cloud_morphology/PUBLIC_RECEIPT.json
[migration-attempt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/cell_system_review_20261231/HIA_MIGRATION_ATTEMPT.json
[radius-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/cell_system_review_20261231/HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json
[radius-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/014bd327fe8df5fcff06cce6970ba37529949e21/research/cell_system_review_20261231/HIA_RADIUS_SWITCH_THEORY_ZH.md
[program-tree]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/014bd327fe8df5fcff06cce6970ba37529949e21/tools/hcsn/program_cell_20261231
[eligibility-commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a9b8126b09d74db2e1088917d577de129f082508
[readback-commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c193013bdcab3e8b08cfb24ab2aa8a64125d6a5f
