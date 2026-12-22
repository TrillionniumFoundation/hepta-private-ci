# OwnC196：固定归档策略的 C_REGRET 精确后处理

日期：2026-12-21。状态：本轮有界后处理已完成；本证据包等待 root 审阅发布。执行者：/root/source_checkpoint。独立数学审阅者：/root/joint_review。根审阅发现的完成标志缺陷及修正单列保留。

## 1. 本次获得了什么

在已经曝光的 305 个 world、7 个已保存候选策略上，本轮完成了 2,135 个候选根值恒等式、305 个 E6 根值恒等式及 2,135 个相对 E6 恒等式的精确有理数核对。读取的是原有动作、占用概率、C/Q/gap 和 legacy value；没有新 Actor、fit、DP、world 或候选策略。逐项核对覆盖 939,477 个候选状态项及 134,211 个 E6 状态项。[结果](outputs/RESULT.json)

新增定位结论是：**在全部 305 个 world 等权平均下，7 个候选的终止动作通道差均为正，继续动作通道差均为负。** direct_joint196 的终止通道为 +0.030385546933，继续通道为 −0.074346807896，相加为相对 E6 的 legacy 期望回报 −0.043961260963。该结果把既有性能下降分解成了有符号、逐 world 可追溯的量。[完整精确聚合](outputs/AGGREGATE_EXACT.json.gz)

此结论仅针对固定 normalized learned/own-C legacy law。通道按**已选择动作的类别**划分；它不是终止参数和继续参数的因果归因，也不是只替换某个模块后的干预收益。两个策略各自使用自己的 occupancy。这里没有独立 law、CVaR、NDU、新 world 泛化或 foundation model 能力结论。[范围补充](protocol/scope-addendum-v1.json) [独立数学审阅](review/SAVED_C_REGRET_MATHEMATICAL_REVIEW_20261221.md)

## 2. 所有候选的相对 E6 分解

每个通道差定义为 E6 regret 减去候选 regret，因此两通道之和等于候选回报减去 E6 回报。正数表示该有符号差对候选有利。下表显示值四舍五入到 12 位小数；完整精确分数在压缩 JSON 的 exact 字段内，显示值不参与恒等式判定。每个 world 等权，不按状态数量加权。

| 候选 | 终止通道差 | 继续通道差 | 候选回报 − E6 回报 | 回报负 / 正 / 零的 world 数 |
|---|---:|---:|---:|---:|
| direct_q147 | +0.024416795966 | -0.076233457443 | -0.051816661477 | 165 / 72 / 68 |
| direct_belief49 | +0.007839682690 | -0.001017407881 | +0.006822274809 | 31 / 43 / 231 |
| direct_joint196 | +0.030385546933 | -0.074346807896 | -0.043961260963 | 166 / 79 / 60 |
| pgd20 | +0.027132759671 | -0.071312836382 | -0.044180076711 | 159 / 73 / 73 |
| pgd100 | +0.029483761323 | -0.077354554129 | -0.047870792807 | 172 / 76 / 57 |
| pgd500 | +0.030385546933 | -0.074346807896 | -0.043961260963 | 166 / 79 / 60 |
| pgd2000 | +0.030385546933 | -0.074346807896 | -0.043961260963 | 166 / 79 / 60 |

来源：[逐 world × arm 精确结果](outputs/PER_WORLD_ARM_EXACT.json.gz)、[精确聚合](outputs/AGGREGATE_EXACT.json.gz)；[显示摘要](outputs/DISPLAY_SUMMARY.json)仅提取已有结果，不是一次新评价。

direct_joint196 有 184 个 world 的继续通道差为负、86 个 world 的终止通道差为负；166 个 world 的总回报差为负。其中 31 个负回报 world 同时具有正终止通道差和负继续通道差，2 个负回报 world 则具有正继续通道差和负终止通道差。因此，不能把总体平均的“终止改善、继续损失”写成每个 world 的共同机制。direct_belief49 的总体均值为正，但仍有 31 个 world 的回报低于 E6，不能据此宣称逐 world 无退化或满足原验收门槛。[同一精确聚合](outputs/AGGREGATE_EXACT.json.gz)

### direct_joint196 的分层必须保留

| 原有分层 | world 数 | 终止通道差 | 继续通道差 | 总回报差 |
|---|---:|---:|---:|---:|
| development177 | 177 | +0.027743895601 | -0.079328900463 | -0.051585004862 |
| previous_validation64 | 64 | +0.040067916299 | -0.086379818555 | -0.046311902257 |
| new_confirmation64 | 64 | +0.028008994531 | -0.048535197479 | -0.020526202948 |
| iid | 136 | -0.008959512043 | -0.044897253393 | -0.053856765436 |
| ood | 136 | +0.074279946816 | -0.103396183762 | -0.029116236947 |
| old | 1 | +0.000000000000 | +0.261961963896 | +0.261961963896 |

development177、previous_validation64、new_confirmation64 是原有队列划分；iid、ood、old 是另一组原标签，不能把两组相加。原标签完整数量为 old 1、train 16、validation 16、iid 136、ood 136，共 305。冻结聚合文件没有单列 train 16 和 validation 16 的组均值，其逐 world 值仍全部保留。**iid 136 的终止和继续两通道均为负**。new_confirmation64 是历史队列名；本轮读取时它已经曝光，不是本轮新鲜验证集。[显示摘要及原标签计数](outputs/DISPLAY_SUMMARY.json)

## 3. 实际数据与固定身份

本轮实际读取并完整计算 SHA256 的原始归档位于 rog：

/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip

归档 152,472,944 bytes，SHA256 为 0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641。内部 ARCHIVE_INDEX.json 为 15,339,331 bytes，SHA256 为 05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553。

索引 schema 是 hepta.immutable-logical-file-cas-archive.v1，含 41,050 个逻辑文件和 20,219 个唯一资产。logical_files 把逻辑路径映射为 bytes/sha256；source_paths 保存历史来源路径；真实字节在 assets/{sha256}。本轮逐项资产访问同时验证字节数和哈希，实际选中并读取 10,985 个逻辑路径，总资产读取字节数 55,382,061。另行读取并校验完整 ZIP 和索引，不能把 55 MB 误写成全部 I/O 成本。[固定输入清单](outputs/FROZEN_SELECTED_INPUTS.json.gz) [已核资产身份](outputs/INPUT_ASSETS_VERIFIED.json.gz)

| 数据 | 归档逻辑路径或映射 | 内容 |
|---|---|---|
| roster | v3/INPUT_MANIFEST.json | 305 world、134,211 状态和原分层 |
| 评价声明 | v3/EVALUATION_DECLARED_INPUTS.json | baseline 原路径与声明身份 |
| C、Q、gap | v3/inputs/cases/{world}/C_OPTIMAL.json.gz | 保存的势函数和动作 Q/gap |
| 图、转移及费用 | v3/inputs/cases/{world}/C_RAW_OWN_GRAPH.json.gz | 保存 learned law；本轮没有重新运行 |
| 候选动作 | v3/applied/{world}/{arm}_ACTIONS.u8 | 每状态完整动作字 |
| 候选 regret | v3/evaluation/{world}/{arm}_C_REGRET.json.gz | summary 与逐状态 terms |
| 候选占用 | v3/evaluation/{world}/{arm}_learned_COMPLETE_PMF.json.gz | occupancy_exact，包括终止决策 |
| 候选旧值 | v3/evaluation/{world}/{arm}_learned_LEGACY_VALUES.json.gz | legacy value |
| E6 动作/占用/旧值 | evaluation_inputs/{index}，经声明与 source_paths 联结 | 同一 law 下的 E6 已保存策略 |

C_REGRET.summary 含 total、terminal、continuation 的 exact/display 和范围字符串；terms 含 state、action、occupancy、gap、contribution。数字 evaluation_inputs 逻辑名也可能对应 gzip 内容，读取器检查 gzip magic。

历史 source_paths 仅为来源记录，不是旧 /tmp 目录当前仍存在的证明；真实当前字节由已校验归档提供。Library 条目及实际观察到的元数据保存在来源记录。本轮没有新物化 Library 大归档，也没有把完整 152 MB 原件复制到本包。[依赖身份](ARCHIVE_DEPENDENCY.json) [原始输入来源观察](provenance/input-provenance-v1.json)

## 4. 数学身份与边界

在固定有限 DAG 上，令 C(s) 为保存势函数。终止动作集合 T={0,4,5}，继续动作为 {1,2,3}。原源码约定：

\[
Q_C(s,a)=
\begin{cases}
r(s,a),&a\in T,\\
\sum_{s'}p(s'|s,a)[C(s')-f(s,a,s')],&a\notin T.
\end{cases}
\]

每策略自身占用为 \(d_\pi(s)\)，包括终止决策；\(g_C(s,a)=C(s)-Q_C(s,a)\)。则

\[
R_C(\pi)=\sum_s d_\pi(s)g_C(s,\pi(s))=C(0)-V_\pi(0).
\]

证明来自占用流量守恒与有限 DAG 望远镜求和：相减策略值和 C/Q 定义得 \(e(s)=g_C(s,\pi(s))+\sum_{s'}P_\pi(s,s')e(s')\)，沿严格递增状态索引的 DAG 展开即得根差。有限结构不需要无限时域收敛假设。C 最优性使 gap 非负并支持 regret 名称，但**根等式本身不能证明 C 最优**；自洽的其他势函数也可以望远镜消去。

按所选动作类别分得 \(R_T,R_K\)，故

\[
\Delta_T+\Delta_K
=(R_{T,E6}-R_{T,\pi})+(R_{K,E6}-R_{K,\pi})
=V_\pi(0)-V_{E6}(0).
\]

E6 与候选各自使用自己的 occupancy。继续 Q 已扣边费用，后处理不再扣一次。终止选择仍有占用和 gap，其 gap 可能非零。零占用状态贡献零，完整动作字仍须合法，处理器不除以 occupancy。

原 canonical PMF 改变终止支付但不改变固定策略和转移，因此能复用 occupancy；根值须取匹配的 legacy value，不能用 canonical mean/CVaR。仅在固定动作和同一转移 law 下可这样复用。[原 value_core](sources/ownc196_original_value_core_95db28a.py) [固定来源原文](sources/ownc196-regret-source-references-v1.json) [完整独立证明](review/SAVED_C_REGRET_MATHEMATICAL_REVIEW_20261221.md)

脚本核对保存的状态/动作轴、合法所选动作、C−Q=gap、occupancy×gap=contribution、regret 与 PMF occupancy 一致、通道和、legacy 根差、E6 相对差与原聚合数值。它没有重新计算 occupancy 流量，没有逐动作重放 Bellman 方程或重证 C 最优性。独立审阅是静态数学和源码审阅，审阅者没有独立重算数值。[v1 脚本](source/ownc196_regret_audit_v1.py) [预定协议](protocol/protocol-v1.json) [范围补充](protocol/scope-addendum-v1.json)

## 5. 执行及成本口径

唯一科学后处理 job 为 1a29b4afc63-d253-6e3a；真正执行 v1 的 SHA256 为 ee00d52b0f1b303a727892a322280e8223e4b796fc4017b95189228ab41013a2。权威状态 succeeded / exit 0，stderr 0 bytes，无超时、取消或日志截断。原七文件包括清单内六个文件及 OUTPUT_MANIFEST 本身。复制到 main 后再核清单内六文件，manifest 自身传输身份另存。[启动收据](provenance/launch-v1.json) [完成状态与完整流](provenance/completion-status-streams-v1.json) [传输身份](provenance/transfer-v1.json)

| 采样点 | CPU 秒 | wall 秒 |
|---|---:|---:|
| RESULT.json 内 | 12.037960059 | 12.79095293697901 |
| 写完最终文件并 fsync 后 stdout | 12.039667140999999 | 12.854141177143902 |

峰值 RSS 136,072 KiB。运行使用一个 CPU affinity，nice 增量 15；CPU soft/hard 限制 240/270 秒、wall 360 秒、地址空间 512 MiB、单文件 16 MiB、输出上限 64 MiB。本表不含此前原实验、来源检查、传输、报告和封包；无新学习不等于零计算。

先前失败/未知观察完整保留：

- 只读库存 job 1a29b3e7ed6-d253-6d36 是 launch_unknown，后按原 request digest 做 unobserved retirement；历史执行结果仍未知，没有用新 key 重放。
- schema 诊断 v1 job 1a29b42365f-d253-6d86 因数字 CAS 名隐藏 gzip 扩展名而 exit 1；按 magic 修正的只读 v2 诊断 1a29b42c721-d253-6d92 exit 0。二者均不是 Actor/fit/DP 或模型实验复跑。

来源：[输入原始状态、流和 schema 观察](provenance/input-provenance-v1.json)。

## 6. v1 完成标志缺陷及最小修正

root 审阅发现 v1 在最终 no-import guard 前设置 completed=true。若随后 guard 抛异常，except 只记录 error 而不重置 completed，可能使含 error 的结果仍 exit 0。本次实际 RESULT 无 error，guard 成功，因此原数值恒等式结果不受这个分支缺陷影响。v1、实际运行身份和原七文件均保持原样。

另保存单行修正：except 首行设置 result['completed']=False。[补丁](source/v2-completion-guard.patch) [科学流水线未执行的 v2](source/ownc196_regret_audit_v2_unexecuted.py)

隔离 job 1a29b4f45ae-d253-6ebf 从两份源码 AST 提取真实 except handler，在独立控制流注入异常，没有执行原 main 或读取科学 archive。结果如下：

| 源与路径 | completed | error 存在 | exit |
|---|---|---|---:|
| v1 成功 | true | false | 0 |
| v1 早期异常 | false | true | 1 |
| v1 晚期异常 | true | true | 0 |
| v2 成功 | true | false | 0 |
| v2 早期异常 | false | true | 1 |
| v2 晚期异常 | false | true | 1 |

隔离验证实际 exit 0，CPU 0.008421 秒、wall 0.018107958 秒（结果写入前采样）。它只验证该控制流修复；**v2 科学流水线没有执行**。v2 仍保留 v1 固定输出路径，未来复用须建立新的冻结事件与输出身份。[隔离结果](provenance/v2-isolated-control-flow-result.json) [实际命令、状态及流](provenance/v2-isolated-control-flow-provenance.json)

## 7. 方法推进与剩余边界

这次将“局部拟合改善而策略退化”推进为完整保存策略的精确回报分解。direct_joint196 的继续通道平均损失超过终止通道平均收益；已保存 PGD 500/2000 给出相同分解。单纯继续缩小这批任务的数值求解误差，不能自动消除这里的已保存策略损失。此判断仅针对该批输出，不能外推为所有权重编辑或 BP 的结论。

终止通道差不等于 belief 参数块效果。冻结 belief 时，继续动作变化也可改变终止位置和到达概率；修改 belief 时，动作比较和后续路径也可变化。iid 两通道同负及逐 world 负例说明，后续目标需明确完整策略回报、旧任务退化与路由占用；所有状态等权局部 MSE 不能单独证明成功。

保存数据可支持下一项有界诊断：在同一 C 下，明确锚点后拆分每状态相对项：

\[
d_0g_0-d_\pi g_\pi=(d_0-d_\pi)g_0+d_\pi(g_0-g_\pi).
\]

第一项以 E6 gap 为锚观察占用变化，第二项以候选占用为锚观察动作 gap 变化。改变锚点会改变两项分配，所以它仍是代数归因，不是模块干预因果效应。本包没有执行这项新诊断、产生新 policy 或更改原验收门槛。模块替换的实际收益须另行声明干预、完整策略评价和新鲜验证范围。

本轮闭合的是“已保存完整策略中，C regret 与相对 E6 回报能否严格对齐，损失分布于哪些动作类别”的有界问题。去中心化规模训练、proof-of-useful-work、Neural Circuit 自组织、语言执行成本及全面替代 BP 的目标仍不由该结果证明。

## 8. 证据导航

[MANIFEST.json](MANIFEST.json) 为包内每个其他文件给出字节数和 SHA256，旁置封包收据给出压缩包身份。[ARCHIVE_DEPENDENCY.json](ARCHIVE_DEPENDENCY.json) 固定原归档和索引身份及真实路径。outputs 保留七个原结果及独立显示视图；source/protocol 保留真正执行的 v1、事前协议、范围补充及未执行 v2；sources 保留固定 95db28a 源码；review 为真实独立审阅；provenance 同时保留成功、失败和未知记录。本包没有把既有原实验报告当成本轮模型实验重跑。
