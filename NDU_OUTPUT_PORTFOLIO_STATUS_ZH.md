# NDU 多模态输出组合：R15 研究、实现与实际验证

## 当前结论

**encoder → 受控生成初值 → 全局递归 NDU → 动态输出资源分配，在数学上可以构成一致的训练与推理框架。当前仓库已实现有限四输出生成、递归价值与共享参数伴随；实际共同质量可行点 θF 仍未取得，完整基础模型训练和生产运行时接线仍在推进。**

本轮完成了原 R4 内部有理数故障的修复与真实定向回归，随后重新完成48次质量VJP、2304个收缩、一次LP和原三个步长的实际生成。三个候选都是93/96，但均未通过原quarter H/S接受条件，未采用新权重。冷验v2在模型运行前发现旧producer输入SHA常量；原失败保留，两行修复和独立审阅后，新cold-v3完成全部三点冷重算，完整原件一致。固定仓库正式审计新增50路径，累计2993/12636；B61的50路径报告已收到，尚未计入正式覆盖。F57原bazel锁和fmt门通过，desktop上的fix作业被取消；同一固定源码与四份后像已完整重建到ROG，原fix命令正在运行。

本次研究分支增量以1bcb29a0a94b7c9ecd5905cf1753fce95ea4cb5c为父。R14全文作为历史保留，本页更新当前结论；静态审阅、实际执行、冷重算和正式接受分别给出证据。没有创建按小时续研任务，也没有以单个作业持续时间冒充持续研究时长。

## 1. 原构想怎样成为一个精确定义的问题

设输入x包含文字、声音、图片和视频，初态为X₀=Eφ(x)。状态X需要包含各模态已有内容、共享语义、后续生成所需上下文、剩余计算和时限预算。控制同时包含生成或修订哪个过程、何时停止，以及允许并行时各过程获得的资源份额。受控转移为Xₜ₊₁=Tθ(Xₜ,aₜ,ξₜ)，终端值评价实际联合输出和费用。

离散递归可以写成
\[
V_T=G,\qquad
V_t(x,b)=\sup_{a\in\mathcal A(x,b)}
\mathcal R_{t,a}\!\left[V_{t+1}(X',b-c(x,a))\right].
\]
这里预算是状态，输出之间的共同随机性必须进入同一转移分布；质量、格式、延迟等要求应明确为可容许控制或终端约束。训练优化φ、θ及策略/价值参数；推理固定已训练模型，根据当前状态与预算重新选择动作。这个区别决定了“解一次Merton公式”不能替代共享神经网络的训练。

Merton提供动态预算与相关风险的建模结构；递归效用研究提供时间一致性及相应Bellman/HJB条件。连续极限需有正确的时间缩放，STOP、reset、token和资源配额的离散跳变需保留。项目已有continuous_time_ndu_scaling_v2理论及20条确定性轨迹、4092步的有限验证；当前固定最多两次refine的媒体模型尚未接入h→0的连续网格。

参考：[Merton (1971), Journal of Economic Theory](https://www.sfu.ca/~kkasa/Merton_71.pdf)；[Duffie and Epstein (1992), Econometrica](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。它们支持建模原理，不提供本仓库共享θ的全局最优性结论。

### 动作概率q与输出资源份额w

当前actor的q是四类refine加STOP的分类动作概率，每条终端仍含四份输出。它不是同时投入四种生成过程的资源组合w。若只随机选择一个具有固定后续收益Yₐ的动作，则
\[
\mathrm{CE}(Y_A)
=\sum_a q_a(\mu_a-\gamma v_a)-\gamma\operatorname{Var}_q(\mu_a)
\le \max_a(\mu_a-\gamma v_a).
\]
这说明自由动作单纯形下仅靠随机混合不会自动产生Merton式分散收益。该结论有共同信息、干预分布固定等前提；仓库共享θ、q下限、公共别名及原96约束不能直接由它消除。

若实际同时分配w并获得wᵀY，方差为wᵀΣw，才直接体现输出间协方差与资源分散。即使最优w是状态的确定函数，也仍可同时分配多个过程。因此下一实现应明示q控制离散选择、w控制同时资源投入，允许两者共同出现，并使用同一实际成本和联合质量评估。见[源码语义与有限命题](experiments/multimodal_output_portfolio/control/continuation_20261217/actor_portfolio_semantics_v1/REPORT_ZH.md)。

## 2. 已有模型与尚缺接线

研究模型有827123个参数、16块；四个受保护块共291920参数。输入仍是四组768维embedding及mask，未执行原始四模态encoder联合训练。真实模型先生成文字、图片、音频、视频，再最多进行两次模态修订或STOP。有限树有9个actor节点、73条叶路径及76份载荷；终端联合质量为sum(q)/8+min(q)/2，并按原合同扣费用。模态编号始终为0文字、1图片、2音频、3视频。

共享参数的joint F32 primal/F64 adjoint链已经实现。终端质量通道与raw-weight策略通道共同通过head、实际锚定反馈、flow、后继head/policy传播；同一公共节点汇合伴随。这个连续lift为提议方向提供导数，真实F32、codec、Q32、Hamilton配额及公共分区仍逐候选重建。

共同θF后的三臂比较可复用collector、共同basis收缩与目标LP精确弱对偶检查。最小剩余接口是合格seed与通用radius适配、三个无elastic变量的目标LP、同一θF出发的九候选driver、72棵独立冷树及角色选择器。mean、NDU、resource三角色应共享数据、方向预算和候选步长；NDU提升必须比较真实联合净收益上的递归NDU，不能以恢复阶段H/S下降代替。

F64产物账也已明确：72条完整VJP、三条均值向量和16个forward容器合计554639496字节；加三条方向和九checkpoint后为604266876字节，尚未包括媒体、JSON和冷验。旧512MiB总帽不足，需要完整的新预算。该差额已单独记录，不覆盖原F32历史。

见[共同目标实现接线审计](experiments/multimodal_output_portfolio/control/continuation_20261217/common_theta_connection_audit_v1/CURRENT_IMPLEMENTATION_AUDIT_ZH.md)。生产侧MP1/ActionValue、Rust恢复及消息接口与研究数值模型仍缺真实权重加载、在线critic、输出单位和端到端互操作；消息支持本身不能替代这些接口。

## 3. 原R4故障、最小修复和实际回归

原producer作业1a299bcff98-d253-4e08正常到达exit1，非取消、非超时。它完成48次新VJP和2304个矩阵收缩，但在进入LP前将内部120/1024送入要求最简外部编码的parser；另一内部整数比构造存在同类问题。原失败保持为未完成固定菜单，未产新候选。

修复仅使内部整数比先构造有理数，再按规范形式编码；外部严格parser保持。定向回归作业1a299d57b6e-d253-5059正常exit0，实际调用原model构造的三个控制分支，重建195×97 LP系统，独立比较19305乘项、576字段、135内部整数比边界，四个非法外部pair仍被拒绝。没有新Torch、VJP、LP优化或媒体生成。ROOT另核只改变48个数值相等的内部pair，所有其余结构相同。

见[原失败](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_v1/root_actual/RESULT.json)、[回归原件](experiments/multimodal_output_portfolio/control/continuation_20261217/video_null_internal_ratio_regression_v1/root_actual/RESULT.json)及[ROOT接受](experiments/multimodal_output_portfolio/control/continuation_20261217/video_null_internal_ratio_regression_v1/root_actual/ROOT_ACCEPTANCE.json)。

## 4. R4 v2完成的真实实验

producer-v2作业1a299e2fb33-d253-51d9正常exit0、输出完整持久化。固定菜单为48条新F64质量VJP、2304收缩、一次LP、一个方向、原步长1、1/2、1/4；共24棵树、1824份媒体和288质量位置。全cgroup CPU112.015829秒，墙时125.607350514秒，自身峰值RSS457818112字节。原180CPU/240墙时及发布预算保持。

| 步长 | 原质量门通过 | 最大缺口H | 相对原θ₀参数平方距离 | 原quarter过滤器 |
| --- | ---: | --- | --- | --- |
| 1 | 93/96 | 11431/409101926400 | 16429744201583901592175469159413916419 / 1361129467683753853853498429727072845824 | 拒绝 |
| 1/2 | 93/96 | 12949/409101926400 | 4146699073852291179977819140775158531 / 1361129467683753853853498429727072845824 | 拒绝 |
| 1/4 | 93/96 | 12949/409101926400 | 1075938000258414306951904544936108803 / 1361129467683753853853498429727072845824 | 拒绝 |

三个候选均保持原cell及partition。每个候选选定支持816词，实际只有17词发生新写入；其余参数从既定full93提议点原字复制。full改善了未采用full93的H，但仍大于已接受quarter的H≈1.2793277531e-8，所以不能采用。原quarter继续只作为恢复比较参照；θF=null，objective training arms=0，adoption=false。

更关键的是：保存模型的精确primal/dual缺口同为正数
71597391795354402233 / 3684862566583184160246988800。
“模型检查通过”表示候选不超过其原elastic上界，并不表示零缺口。当前受限48列/L1模型自身仍没有达到共同线性可行，不能把全部失败归因于codec舍入；这个下界也不能扩大为原神经网络问题不可行。

完整basis显示16×17约束rank16/nullity1；48列是同一17词方向在不同视频位置上的互不交支持。原L1解只使用一个位置。下一方法正在推导允许分散系数的新有限方向集合，同时保持原96κ、原θ₀总半径1/8、box与保护块；尚无新实际结果。

见[v2实际结果](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_v2/root_actual/RESULT.json)、[精确模型检查](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_v2/root_actual/PARENT_EXACT_MODEL_CHECK.json)、[完整basis](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_v2/root_actual/FRESH_BASIS_AND_MATRIX.json)。137个生产payload共400156365字节；本提交保留源码、核心结果与完整清单，不宣称全部400MB均已进入Git。

## 5. 冷验身份故障与新完整重算

cold-v2作业1a299eda2fa-d253-5295正常exit1，非取消、非超时；错误为frozen producer input。失败发生于模型进入前，零tree、零decode、零VJP。原因是源码常量仍绑定旧producer INPUT SHA，即使外部模板已正确更新。旧peer没有覆盖这处消费者，这一遗漏也保留。

新cold-v3只改两行：独立cold目录及producer INPUT SHA。两个实际消费点、11helper硬针、20producer源码身份、三实际原件与inline bootstrap已重新审阅。ROOT核完整正反源码差分及具体INPUT最小变更，16件331070字节完成惰性stage，原producer/失败目录不改。新cold作业1a299faaa17-d253-53bc正常exit0，完整重载三checkpoint、重建24树和1824媒体、重算288质量；全部archive、端点、完整有理评估、不变性报告及原选择记录逐字一致。全cgroup CPU68.280789秒、墙时80.686435621秒、自身峰值RSS390336512字节。ROOT核原生终态、输入与原件身份，接受这次完整冷重算；它不另行重证VJP/Gram/LP。三个候选仍均未被接受，θF=null。

见[失败原件](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_cold_v2/root_actual/RESULT.json)、[修复及遗漏记录](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_cold_v3_identity_repair/REPAIR_REVIEW_ZH.md)、[独立peer](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_cold_v3_identity_repair/N_PEER_REVIEW_ZH.md)和[完整冷验接受](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_null_tail_cold_v3/root_actual/ROOT_ACCEPTANCE.json)。

## 6. HIA用途及实际范围

HIA已有局部NDU inverse原生实现：F(u)=9u/8+u³/64、CE=mean−variance/4，非负Q16域。18固定例、1304独立有理数检查、36次VM与36次native均一致；原3blocks/284ops，实际ELF21912字节，adopted=false。

它可以用于状态推进、预算检查、离散路由、局部效用、权重应用和回滚等数值内核。当前还需全树带符号域、tensor/设备执行、伴随、原始encoder和实际净成本验证。局部正确性不等于全HIA基础模型或训练加速已完成。完整原件见R14保留的hia_local_cubic64_managed_v2目录。

## 7. 全仓审计及普通功能验证

正式固定审计提交仍为9b849ab60cb26677831b3fcac409317093e9585e，树87bc796d1993c52fb13ebd1a45edd7b0cc446af2。B60新增50路径、578791字节、16453行。代理逐段阅读后，ROOT验证完整原字节、168有效区间、两条截断历史零信用、固定树及唯一并集，正式2993/12636，剩余9643，分类未决217。B61已交50路径859642字节23975行，ROOT尚未接受，不能计成3043。

B60定位AGENTS.md字节预算在lossy UTF8后可能因replacement扩张越界；候选修复及有限回归源已准备，尚待独立审阅和原生门。B61定位线程恢复读取错误被.ok().flatten()折成不存在，可能跳过元数据合并；其修复与来源核仍在跟进。这些是可修的实际工程缺口；文本记忆或会话恢复本身不是数值权重训练。

F57事务式memory导入修复的原bazel-lock-update和fmt门已正常通过。fmt仅24版式hunk，ROOT完整核对。desktop原fix作业1a299c84da0-d253-4f4d被取消，exit143、非超时；没有完成构建，不归因给未知动作方。取消后四源及七上下文保持。

为接续验证，ROOT从固定树导出全部12636文件及1671子树的14065个唯一Git对象，72,429,680字节pack完整SHA一致地传到已配置ROG，重建同一提交和四份格式化后像，七上下文逐件匹配。两个已验证V8依赖也完整迁移。ROG使用原1.96.0工具链和相同just fix -p codex-external-agent-migration，作业1a299fa0b88-d253-53ab正在运行。后续原clippy和crate tests仍待执行；全源码传输不增加语义审计信用。

见[B60正式报告](experiments/multimodal_output_portfolio/control/continuation_20261217/main_bbe2_remaining_source_audit_v1/batch_60_history_media_protocol_ndu_bridge_9b849/REPORT_ZH.md)、[正式覆盖](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r15/COVERAGE_INDEX.json)及[F57 ROG重建原件](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_rog/RECONSTRUCTION.json)。

## 8. 接下来闭合什么

| 目标 | 当前有证据的结果 | 尚缺结果 |
| --- | --- | --- |
| 共同质量可行性 | R3有接受quarter；R4 v2三点实际完成 | 一点原96门、参数与完整cold全部通过 |
| NDU训练收益 | joint伴随、common collector/收缩/目标检查器 | 同一θF上的三角色九候选、真实收益及强mean对照 |
| 多输出组合控制 | 四输出与refine/STOP、递归风险 | 同时资源份额w、费用/协方差/物理转移的统一实现与比较 |
| 原始全模态训练 | 预编码bank与827123参数小模型 | 四模态encoder联合训练、数据规模与泛化 |
| 推理部署 | target-free研究生成器；独立产品端口 | 在线critic、真实latency、checkpoint/数值协议互操作 |
| HIA | 局部inverse VM/native一致 | 全树/tensor/设备/导数/端到端成本 |
| 工程可靠性 | 既有HNMF19/19、browser90/90、MEM-1 13/13；F57前两门 | F57后续原生门、F49构建、F60/F61修复 |
| 全仓覆盖 | 固定2993/12636 | 9643路径及当前main差异完整移交 |

优先云资源的最新实际重查仍为：Colab认证及T4资格正常，但现有runtime需显式绑定，ready=false；Kaggle三个已配置账号HTTP_ERROR、ready=false。当前普通入口45CPU/60墙时、4MiB单件/8MiB输入与本轮完整梯度和菜单不匹配。独立原生fallback已明确记录，未把云运行写成成功。继续依据每轮实际结果推进推导、实现和实验，所有原目标按各自证据闭合。
