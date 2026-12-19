# 递归 NDU、多输出生成与实际执行：当前状态

## 2026-12-18：Natural36 全部原件已核验，原数组指标复算通过

本节更新 Natural36 当前回收状态，下方带时间的历史记录保留。固定研究快照 `1623d7d57460810f42101669b00e70ed435f0f16` 已有完整 11 件、5,469,231 B 原件；逐 Git blob、原 manifest 的 bytes/SHA256、四个 NPZ 的 CRC 与 `allow_pickle=False` 全数组读取均通过。`outputs.npz` 完整 2,945,275 B。旧“仅 5 件／outputs 只有前缀”对该快照已过时；原下载/上传失败没有被删除或改写。

[只读数组复核](real_backbone/muni_natural_features/posthoc_review_20261218/README_ZH.md)与[紧凑原始身份/结果 JSON](real_backbone/muni_natural_features/posthoc_review_20261218/REVIEW.json)已按实际 science admission 绑定原 `run_quality` 与指标源。615 个 outputs 数组完整读取，其中 41 个生成/基线数组作为输入、574 个派生指标重算；138 个 paired 数组及原 JSON 汇总重算通过。1,264 项比较最大绝对误差 9.992007221626409e−16。没有模型 forward、RNG、训练、H 访问或新科学样本。

原质量结论保持有限：matched 的 7→25 步 raw cosine 平均增益仅 mean 约 0.000106585 / sampled 约 0.000083978，第三噪声两者均下降；R@1 均为 1。7 步 MSE 高于标准化零基线，25 步低于该基线。1/7/25 各自从同一初噪声积分到 u=1，12 组的首次更新状态已不同，不能视为一条轨迹前缀或直接用作在线 STOP action values。shared-prefix 所需的持久 cursor、明确 terminal rule、真实费用和同状态条件值接口见复核文档，未启动新模型作业。

本次闭合的是 Natural36 原件回收和派生指标核查；旧 Colab 18-cell 原件、实际四模态生成、critic/learner 改进和完整生产接线仍按各自证据推进。

## 2026-12-17 22:50 纽约：联合接口、真实自然特征实验与条件改进理论

本节是本次最新状态；下方按时间保留的历史段落不回写。最新实际结论：encoder 初始化受控多模态 forward、以递归 NDU 优化动作／停止／预算，是一个可严格定义的研究与实现方向；当前仓库已经有可运行的算术、受限控制与真实图像特征链，但尚未得到四模态端到端训练的质量优势、共享神经参数全局最优或全部生产接线完成的证据。所有负结果和未知执行状态继续保留。

### 全仓清点与实际开发进度

固定 main 为 `8e49e8b6d8ce994d898e19e336b2aa9c6884374c`。全树 12,592 路径、239 Cargo 文件逐件解析、190 workspace 成员（52 Hepta）、3,483 声明依赖边和 1,534 Hepta Rust 路径已清点；模块审阅包含 55 件完整文件（608,824 B／13,194 行）与明确局部范围，不宣称 12,592 文件逐行语义审计。详见 [workspace audit](continuation_20261217/workspace_module_inventory_8e49/)；原始账本和可重复检查随 87041347 发布。

已读链中存在实际 Rust SGD、NumPy Adam/MiniLM、PyTorch joint/GRU/SSM、ridge 与原生路径，不能把仓库统称为 fixture。现有 WorldModel 的均值与后继边际摘要符合风险中性语义；未找到已读消费者将其误接成非线性 NDU 的事实。生产 CellUpdatePort 普通构造与完整消费者接线仍有缺口。SOURCE_BINDINGS 的 cognitive.store 文字与 canonical true 不一致已作一行修复 c0b8feeb，未改变旗标、Rust 或 schema。

### 理论：一般 NDU、编码状态与共同模型／策略改进

[canonical bridge](continuation_20261217/)保留原一般递归 NDU 的 y/z 依赖。固定 eta 的 entropic 目标是一个可严格处理的子类，不能替代整个一般 BSDE driver。正 partition、价值和 BSDE 的噪声系数使用不同语义；非线性价值也不能只依赖平均收益及后继边际。

[联合模型／策略改进](continuation_20261217/JOINT_MODEL_POLICY_IMPROVEMENT_ZH.md)已发布 95baa960。在共同历史空间、固定外部评价与费用、单调有限时域算子下，新模型残差为 T1 V0−V0；差值展开使用新 law 的访问分布和非负 secant 权重，并显式包含 terminal 漂移。仅在旧模型的 Q 上提高策略，不足以证明 encoder／generator 一起改变后变好。小 encoder 参数位移也不自动给出小转移分布误差。完整回滚或对真实新 kernel 的误差控制是部署条件。

[跨文档审阅](continuation_20261217/CROSS_MODEL_THEORY_REVIEW_ZH.md)与精确来源索引已推 2436d003。共同信息状态、隐藏过去费用的指数权重、STOP 的随机完成 law、预算费用与训练评价标尺必须贯通。统一控制误差条件下的 2E+sum(tau) 后悔界，仍不等于共享 85 参数类能表达逐状态最优策略。

### 递归梯度与联合经验原子：实际验收

递归两阶段参考程序的原结果已推 c8df6972：5 组、28 个精确导数、64 历史、4 策略、12 logit 有限差分、5 扩展及 12 拒绝检查通过。正确伴随必须带 g_y 的递归传递；一般 y 依赖的 NDU 不能直接照搬固定 eta 目标的梯度。

[等位移实际比较](global_ndu_20261216/recursive_two_stage/matched_step/results/mac_20261217_v1/)已推 049d1d0e。原相同学习率下，正确方向增益约 0.0000953081，遗漏方向约 0.0001402219，后者更大这一事实完整保留。按相同原概率 L2 位移比较，正确方向高出约 2.07648e−7，严格下界 2.28755e−8。另一个明确构造的共享一维参数类，正确方向提高而遗漏方向降低；它说明机制可能发生，不外推为当前自然模型普遍收益。

[JointAtom 原实际结果](continuation_20261217/joint_observation_reference/results/mac_20261217_v1/)已推 8d5c6faf：原 10 件 65,639 B 与四源身份完整核验，权威 exit 0；3 组／9 backup／11 准确原因拒绝通过。child CPU 0.127834 秒、RSS 23,592,960 B，进程组已消失。接口保留原六字段观测及精确经验联合概率，验证同边际不同耦合导致非线性排序反转。它目前是研究参考接口，没有替代生产 Rust API，也未证明总体 kernel 误差或一般 BSDE 后端。

### 真实图像特征实验：36 组已完成，收益有限

原 desktop job `1a286f5a904-774e-3f92` 已权威 exit 0，无超时。36 计划、288 个生成行及 40 基线行；792 batch／6,336 sample NFE，1,083,095,433,216 MAC。原执行约 153.108 秒，CPU 121.981 秒，峰值 RSS 1,801,265,152 B。固定 8 图、3 噪声、两 posterior、matched/cyclic context 与 1/7/25 步；没有训练、像素生成或四模态输出。此三噪声不是独立图像样本。

| matched posterior | 1 步 MSE | 7 步 MSE | 25 步 MSE | 7 步 raw cosine | 25 步 raw cosine |
|---|---:|---:|---:|---:|---:|
| mean latent | 7.534132 | 1.050456 | 0.972217 | 0.887361 | 0.887468 |
| sampled latent | 7.494114 | 1.086307 | 1.008881 | 0.881295 | 0.881379 |

标准化零基线 MSE=1.029228；一步明显较差。7→25 的 batch NFE 从 14 到 50，matched R1 均为 1；cosine 平均增益很小，第三噪声下两 posterior 均下降。cyclic 的原目标 R1 为 0、移动条件目标排名为 1。所有 seed 与负比较保留，未事后选指标复合分数或挑 seed。

[接线语义审阅](real_backbone/muni_natural_features/NATURAL36_WIRING_SEMANTICS_AUDIT_ZH.md)已推 15d39e7b：未发现 raw CLIP／标准化／后验／CFG／反标准化的具体错位。MSE 在标准化空间，cosine 先逆 affine。mean posterior 仍有 decoder 噪声，不等于生成输出的条件均值。1／7／25 是各自从同一初噪声走到 u=1 的完整网格，不能当作同一在线轨迹前缀或直接作为 STOP action values。

[原 JSON 分析与图](real_backbone/muni_natural_features/desktop_portability_20261217/posthoc_review/)已发布 ed2dafc0／674f68f2。原 11 件产物总 5,469,231 B；当前 5 件小原件已入 Git（a3c2531f），其余六件继续按原 version/SHA 分块取回。outputs.npz 已核连续前缀 1,572,840 B，不能当作完整 NPZ。另一次 readonly 数组核对的原 job 仍 launch_unknown，未以重放伪造成功。

### 受限候选、原生 HIA 与格式

固定 lambda500／85 参数候选的联合子树实际结果已推 2696b94c：16 提示、448 LP、896 extrema、22,176 leaves，无 RNG、训练或新增 CDF；normalized partition 区间 [0.9847339786,1.0016501993]，CE 改善区间 [−0.00235548463,0.02197678106] 仍跨零。accepted=false，理想 law 上尚无严格正收益，更不能替代实际 F64 sampler 误差证明。

有理 HIA 173-op 的真实 830 native + 830 VM 验证已通过，完整 ZIP／ELF／原始 u64 协议证据推 e0bfba12。新 2,304 TT action-value native/VM consumer 的 run50206482207，截至 03:50 UTC 仍 queued；只触发一次，没有把排队写成执行通过或新增重复运行。

实际仓库 `just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e` 在代码 head674f68f2 执行 exit0，582 个变更路径逐件物化、匹配 Git，执行前后干净；证据推 87f41b3c。原 formatter 没有选中需格式化路径，不覆盖 research Python／Markdown／JSON 等不归它管理的内容；没有用这个结果代替 Python 静审和实际测试。

### 云恢复与当前开放项

Colab／Kaggle 优先路径实际检查过。当前部署的 research profile 子进程 RLIMIT_FSIZE=128 MiB，而本自然诊断的 MUNI／CLIP 权重约 1.315／0.933 GB，未找到可准入缓存／输入引用；没有修改 profile 或切换账号绕过。desktop 为已经准入的真实 CPU fallback。原部署源码与范围推 48e9f615。

原 Colab request `ndu-generator-step-projection-20261216-attempt2` 的远端科学任务曾报告 terminal0/stopped，但计划 19 件 529,038,200 B 原件仍未完整恢复，18-cell 质量结果不验收。旧未知 collector 的正式后续启动 fence 现已确认，future_original_launch_fenced=true；历史仍 unknown，未重放旧身份。原回执与限制已推 2436d003，继续正常 inspect/collect 恢复。

开放项是实际四模态 generation/terminal scorer/费用闭环、可部署共同状态与联合 law、真实 critic 误差及共享 learner 改进、候选严格正号和 F64 误差、TT新原生原件、原Colab及Natural数组原件完整恢复。上面的分项进展不相加成这些项目全部通过。未创建按小时续研任务；未把下载、排队或会话中断计成连续主动推导时长。

## 2026-12-17 19:20 纽约：控制推导已发布，输出容量与依赖失败分别修复

[实现合同](continuation_20261217/NDU_OUTPUT_PORTFOLIO_IMPLEMENTATION_ZH.md)与[误差到后悔界](continuation_20261217/CONTROL_ERROR_CHAIN_ZH.md)已推d36fef2f。合同明确encoder控制充分状态、受控forward、STOP与随机decoder费用、一般递归NDU与固定eta指数子类、概率分布上的有界赔率优化、Merton局部二次解、训练梯度和HIA接口。完整history可作控制状态；隐藏过去费用需要保留指数权重与未来的相关性。baseline须与对应时刻score配对。

在明确的统一误差和共同可行动作假设下，证明真实控制后悔界为2E+sum(tau)。联合转移TV误差delta与收益宽度D产生log(1+delta*(exp(eta*D)-1))/eta项；量化及局部求解误差只计入tau。另给出小encoder MSE仍损失控制信息、同均值/协方差仍使指数目标排序反转的精确反例。当前模型尚未给出上述统一误差常数，条件定理不计作部署验收。

[main8e49调用审计](continuation_20261217/MAIN_CELL_NDU_INTEGRATION_8e49_ZH.md)已推c7efab33，20源阅读范围逐项列出。数学源新增六文件全文与PAPER_TRACEABILITY三个NDU条目/source_lock核读。Cell已有实际稀疏动作及owner调度；同状态action-value producer、受控生成kernel、联合quality与生产stochastic selector仍需接通。全树清点不等于全部源码逐行审计。

### 联合子树实际失败

[joint v1原件](global_ndu_20261216/policy_only_training/bounded_class_partition/joint_subtree_tightening/results/mac_v1_failure_20261217/)已推b77ab245。stage实际exit0、11源165462B匹配；calc job1a2867fe94b-774e-39c5实际exit1、whole0.437264542秒。第一个完整prompt记录超过原64KiB序列化上限，没有prompt文件或最终数值。冻结serializer本来就是compact JSON；改进须采用可逆编码保留全部primal，不提高64KiB/1MiB child/2MiB task/60秒。七件原文件与八份原H观察完整保留，CDF尝试0、child已reap且group absent。此前608 LP的一维结果仍是最新成功数值，CE区间跨0、accepted=false。

### 原生和自然准备

有理数HIA独立CI在c48dc9df仅触发一次：run50186452758/job154772329627，最近仍queued，未取得新173op执行结果。旧R20/R21的830 native+830 VM成功保持原身份。新组额外覆盖超过2^53的奇数u64返回值及严格十进制字符串协议。

42源staging原终态已恢复：job1a286598d75-774e-3747实际exit0、42文件597103B，原件推2da49e9b。旧Torch恢复job1a286569b8f-774e-3715确认timed_out/exit124，3547B原日志、140232704B停止前缀独立SHA和原观察推cb2f8be9；自身final receipt尚未取得，没有安装成功。

父监督v2与显式新resolver/installer已完成根审和独审，推3a774849/be53f762。v2 job1a28684181f-774e-3a17已由普通H实际启动，digest be5d7cc33826d31250b863d36232201bb348375a4d03a4dda592bbab3d34d69a；原1800/H1830、512MiB/CPU100/nice15不变。父独立监控网络子进程、1740秒命令截止后预留清理/复哈希/发布时间，旧前缀只读。新resolver与installer虽已部署，须等待实际完整wheel、最终receipt和Hexit0才运行。

12资产原job1a2865fce6c-774e-379d最后成功观察仍running，最近status读取报SSH关闭，未重放。36科学计划仍未执行。主执行环境再次返回unavailable；继续使用现有普通Git/H通道。Colab/Kaggle仍优先，尚无新的可准入云入口证据。

未设置小时续研任务，也未把下载或排队计作主动研究20小时。全模态质量、共享参数全局最优、F64 sampler、原Colab大文件恢复和实际生产接线继续保留为未闭合项。

## 2026-12-17 18:36 纽约：一维收紧和原生执行的实际结果

### 数学与科学结果

encoder初始化受控生成过程、再以递归NDU选择动作/停止/预算配置，是可以严格定义并实现的方向。自然全模态质量、受限85维类净收益、实际F64 sampler误差与一般全局最优仍按各自证据推进。

[一维联合质量实际收紧](global_ndu_20261216/policy_only_training/bounded_class_partition/one_dimensional_tightening/results/mac_20261217/)已推6ad969ed：job1a286558fde-774e-3701 exit0，16提示/608 LP/0新增CDF/0训练，whole .713528166秒。原lambda500候选、网格、物理law、TTT与全局尾项保持。normalized partition由TTT的[.8762187484,1.1101054735]收紧为[.9630522142,1.0232720078]，宽度再减约74%；CE增益[-.03286477693,.05378235478]仍跨0，**inconclusive、accepted=false、F64_sampler_error_verified=false**。target0四个提示仍贡献主要宽度，正在针对其依赖及单元内变化推导。

33件原文件1067213B直接完整回收，bytes/SHA/Git逐件匹配，包含16个prompt、结果、父子回执、清单、source snapshots和日志。新task1372539B低于2MiB；旧18输入5218212B单独保留并由父子before/after核验。child CPU .564779秒、RSS37502976B；Mac未强制AS/cgroup或单核affinity，回执明确false。

前一[TTT结果](global_ndu_20261216/policy_only_training/bounded_class_partition/ttt_pair_tightening/results/mac_20261217/)为464 LP/whole .56262575秒；[coarse v2](global_ndu_20261216/policy_only_training/bounded_class_partition/coarse_run_02/results/mac_20261217/)为12208 CDF/whole4.34235825秒。各原件和原失败保留，没有换seed或重训覆盖。

### HIA与费用归一化

[R20/R21实际原生原件](global_ndu_20261216/bounded_odds_selector/native_verification/results/actions_50179761732/)已推9dabfa57。run50179761732/job154749239452/sourcefd4a4932实际成功：830次ctypes机器码调用与830次真实VM返回全部匹配精确Fraction oracle；760有效/70无效案例、24显式ratio ties、15宿主拒绝，全部172 VM ticks。parent whole6.054328369秒、总观察CPU5.876518秒、child RSS30908416B；单核/CPU20/21/AS256MiB/cleanup2秒保持，唯一child已回收且进程组不存在。

五件原文件847128B完整日志分块恢复并核SHA/Git。原artifact17175127765有127件/985340B，root未下载完整ZIP或ELF本体。先前run50176610830的LD_LIBRARY_PATH检查失败与child_launches=0原件保留；新步骤仅清空本步骤LD_LIBRARY_PATH/LD_PRELOAD，原检查未放松。实际just fmt覆盖fd4a4932，不覆盖更晚新源；实验Python不归该formatter。

[Rational赔率桥](global_ndu_20261216/bounded_odds_selector/RATIONAL_ODDS_BRIDGE_ZH.md)证明20085/1000 < exp(3) < 20086/1000，局部赔率误差常数为400/58011131 < 1/145000。新[173-op HIA实现](global_ndu_20261216/bounded_odds_selector/rational_v1/)和独立oracle已推dbfb7720并完整静审。输出可超过2^53，采用严格十进制字符串保留u64；新native组正在准备，不借用旧组执行结果。

[费用势函数归一化](global_ndu_20261216/policy_only_training/BUDGET_POTENTIAL_NORMALIZATION_ZH.md)用Y=exp(-eta*rho*b)Z逐步抵消费用，b包含未付decoder reserve；当前理想B14/rho .01的root因子为exp(.098)。有限核非扩张与误差传播已有推导；F64费用/sampler、gamma≠1和自然媒体质量仍需各自桥接。170/173op均超过旧64op SafeCore范围；有限病例通过不构成全输入机器精化或全模型训练证明。

### 自然图像36计划

[desktop普通主机实现](real_backbone/muni_natural_features/desktop_portability_20261217/)已发布。原依赖job1a28643a517-774e-35d2实际创建venv，固定Torch2.14.1+cpu下载在360秒准备窗口失败；最终3479B回执及原日志已推adecb0b0，没有安装或科学调用。两个67880960B文件是相同前缀，不是完整wheel。未知只读metadata请求已正常retire设置future fence，历史执行仍unknown，未重放。

[新显式恢复](real_backbone/muni_natural_features/desktop_portability_20261217/followup_transport/)已推41ef98ed；job1a286569b8f-774e-3715实际开始，只读核旧失败回执/旧前缀，复制到新目录后从准确offset继续公开HTTPS Range。完整固定SHA和独立复哈希通过后才读取真实METADATA。whole1800秒为公开数据准备；原科学120/300/360秒不变。最近读到两个Range成功、72075264/196253677B；未取得完整wheel或安装成功。

42源stager已推d347f19d。完整source_stage.json记录complete=true、42文件597103B逐项匹配、elapsed .270020527秒；实际512MiB cgroup/CPU100/affinity[0]/nice15，import/forward为0。原job status/read最近SSH超时，暂确认原准备回执，待原id终态复核；不重放staging。12固定资产和依赖续接在审阅，36项科学评价尚未执行。

Colab/Kaggle仍优先；当前工具入口和已查正常位置尚未找到可准入的新云任务通道。既有Kaggle/Colab失败、ROG断连及原Colab529MB科学结果缺失没有因此关闭。

### 主线审计和原负结果

[23:00 UTC主线原件](continuation_20261217/upstream_snapshot_2300/)已推3e9793dd。Hepta main189e32e、Runtime main2df89bb。Runtime原audited run50156245395实际117项native集成、11/11 cold、1330/1330 language通过，绑定Hepta21328c9，不能代称最新两仓配对。Hepta selected-proof run50167588185的96原文件完整解码核hash，16关键原件与96身份清单归档；其范围仅two-u32 literal/wrapping add/sub/return，不覆盖本173op selector。默认源码catalog12项与当前部署工具表分别对账。

[teacher只读审计](global_ndu_20261216/policy_only_training/posthoc_review/actions_readonly_20261217/results/actions_50170476194/)完成原108文件/2576轨迹/85梯度/62冻结坐标检查；candidate−incumbent utility约+.000394715、candidate−static约−.065367958、accepted=false保留。没有RNG/重训/轨迹重放；数值诊断不是F64 backward逐位证明。

固定main67a1b2ad、原12586文件树清点、54源重点审计和后续13关键变动均有固定来源。清点不等于逐行审完所有文件和分支。自然全模态质量、共享参数可实现的全局最优、实际数值/统计接受和HIA全张量运行仍开放。继续主动推导、实现、实验和Git发布；外部中断不计主动时长，未宣称连续20小时或全部blocker关闭。

## 2026-12-17 17:08 纽约：数值原语已通过，完整计算先修复跨进程计时

[primitive实际原件](global_ndu_20261216/policy_only_training/bounded_class_partition/primitive_verification/results/mac_20261217/)已推368e2218：五组全过，childCPU1.22555秒/RSS24395776B，全部14manifest成员和17原text文件回取核hash。它不替代候选完整价值计算。

随后固定coarse第一次调用job1a286093e1a-774e-321f在0.164126208秒内exit1，原错误是child拒绝父进程绝对monotonic deadline，尚未创建calculation或载入数学模块。[失败原件](global_ndu_20261216/policy_only_training/bounded_class_partition/coarse_run_01/results/mac_20261217/)保留。已核CPython3.9.6的Apple源有进程内t0，不能跨解释器比较这个绝对值；修复只传remaining duration，parent原240秒全phase权威窗口及180/181CPU保持。候选、网格、公式、样本均不改；目前仍无候选完整积分判号。

priority窄修已在c8595781触发新run50167243240，截至最近读取仍queued。原失败与scope20全过结论保持。首轮teacher原ZIP独立posthoc wrapper正在按950629B原制品准备，未重训。

## 2026-12-17 16:53 纽约：原 priority 内层错误已恢复

[原恢复日志及13件完整原成员](continuation_20261217/step_projection_recovery/priority_transport/results/recovery_50151721572/)已经推送。恢复run50151721572实际success，核验原2794076B ZIP；新完整恢复artifact17166946516为5169321B。原I1–I5 failure原因定位为两个fixture组重复创建root/success，触发FileExistsError；不是模型或资源超时。原scope组20项（5正向/15拒绝）全部通过，仍仅是合成接口范围。修复代码91bd4fef仅改一行夹具命名与对应pin，并经独立静审；本次新trigger冻结15源/149053B，在原5/6 CPU、256MiB AS、whole10秒与cleanup2秒内只验证受影响的五组。源与协议逐件匹配；不重跑已通过的scope/T1–T8，不改原失败结论。

## 2026-12-17 16:44 纽约：首次训练成功退出，但未取得目标收益

[首轮原日志与结果](global_ndu_20261216/policy_only_training/results/actions_50148127313/)已取得。run50148127313/job154638181071在固定75efa615源上执行了512条训练、一次更新、candidate与incumbent各1024条fresh评价、16次真实static STOP；实际执行发生在21:34 UTC，root于21:41首次读取数值。原job全部steps成功，原artifact17166970556为950629B、108-file上传，SHA4364a898bd901874fcf77c94ce4043328ed8a84369b6cd4bfcc8ea497faf7059。

| 实际描述统计 | Incumbent | Candidate | Static STOP |
| --- | ---: | ---: | ---: |
| mean quality | .7591493298882879 | .7597908184215111 | .7953921243924478 |
| mean complete cost | .10687500000000001 | .10690429687500003 | .04 |
| mean utility | .5209133912527438 | .5213081062490933 | .5866760644788783 |
| descriptive CE plug-in | .6479464659111015 | .6485678466360659 | .7553921243924477 |

**Candidate仅比incumbent的utility均值高0.0003947149963494965，比static低0.06536795822978506。** 原两个下界均为负，paired numeric error为null，accepted=false。这里闭合的是首次训练和完整评价的实际运行；总体改善、自然媒体收益与全局最优并未闭合。原负结果不删除，不用补训或换seed覆盖。

当前已归档原645行日志及明确标记的log-derived summary；原ZIP内部参数、梯度、完整轨迹和资源receipt尚待独立posthoc读取。不能以外层约11秒的日志间隔代替child CPU/RSS回执。此前已固定的lambda500解析候选独立于本次SGD候选，严格coarse积分尚在准备，未读取结果后修改其参数或网格。

21:40附近对其他主线的新读取也更新了HIA状态：Hepta为dc7c2d68440cc030426054e19665b6f20a85290a，Runtime为2df89bbe46897e5de35e67a1c95d46047f260afc。Runtime默认源码catalog现为12工具并含hia_slot_status，旧C703族仍11；此前源缺项已在该新默认源闭合。当前会话工具表仍未出现该工具，不能把源码合入视为本会话部署成功。Hepta新增v5模块编译器及工作区开发源；本次文件差异清单没有新增浮点超越函数、tensor或GPU算子。

Runtime原07dc候选返回五个PR workflow全部success；新main的Runtime CI与Audited仍in_progress。Hepta新main formal workflow成功、Core-only仍in_progress。具体旧测试数量不转记到新head。原priority只读取回run50151721572仍queued，原I1–I5内层错误待恢复。

## 2026-12-17 16:32 纽约：真实标量验证与受限策略价值计算

本次更新基于21:32 UTC附近的实际观测。更早各节按原时点保留；本节区分已执行数值检查、已审源码、尚排队的训练与未得到的科学收益。

### 原始精确标量验证已实际通过并完整推送

[Mac 原件与说明](global_ndu_20261216/policy_only_training/exact_scalar_verification/results/mac_20261217/)来自唯一 job 1a285d81cfe-774e-2fce，源提交4c874fea，结果归档提交d10f4eab。五组全过：50个Decimal参照、唯一2064-word cohort、2048配对索引、3个符号case、6个F64词及36个拒绝case。子进程CPU0.622804秒、峰值RSS24264704B，外层exit0且原进程组已消失。14个manifest payload重新构建的Git哈希逐一匹配；72994B文件按同一版本分两段取回后再次核whole-file身份。全阶段保留495695B。

该结果是固定合成数值工程验证，实际训练/actor/RNG次数均0，所有统计接受字段false。没有以合成正差值替代teacher收益。

### 受限85维类已得到可执行的严格价值计算

[有界候选构造](global_ndu_20261216/policy_only_training/BOUNDED_TEACHER_CONSTRUCTION_ZH.md)给出lambda=500的33个非零系数，仍在原85维策略类内；62个非策略参数冻结。[正分箱推导与源码](global_ndu_20261216/policy_only_training/bounded_class_partition/)进一步把预算树归约为28个动作骨架、129个正因子项，连续维数分类17/10/1。

新代码已完整静审：固定80位有向Decimal四则、带余项的Gaussian CDF、整输入gap区间的转移质量、共同row-mass线性约束及全局聚合。首次数值计划只用原heldout16和一个固定coarse网格，12208个CDF区间调用上限；不读取teacher训练制品、不改候选、不自动加密网格。静态baseline的16个回报相同，才允许这里的无权normalized mixture。

截至本节，**该候选价值积分尚未执行，尚无正收益判号**。下一步先完成新数值原语的有限工程检查和完整资源包装，再执行已冻结的一次区间计算。若区间跨1，保留inconclusive。原理想实数law与实际F64 sampler仍分别处理。

[下一profile范围推导](global_ndu_20261216/policy_only_training/NEXT_PROFILE_VALUE_BOUNDS_ZH.md)利用预算证明至多访问两个channel，并得理想完整回报2141/8100 < R < 1838/2025；候选dyadic范围[1/4,15/16]有明确余量。这个范围没有替换原试验lower word或d797统计模块。统一F64误差与失败totalization仍是使用新范围的条件。

### 两条原始任务继续按原身份对账

- 首次训练run50148127313/job154638181071/attempt1：最新读取仍queued、无steps，未观察安装或训练执行。
- 原priority制品只读取回run50151721572/job154650868988/attempt1：最新读取仍queued。它锚定原run50141019854的2794076B ZIP，只恢复原件，不重跑I1–I5或科学试验。
- 原priority I1–I5 integration step的具体内层错误仍等待上述制品；外层failure已经保留。
- ROG原容量未知身份的最新正常retire仍返回retirement_unknown、无future fence；没有重放原检查。随后已知task根目录的普通只读listing也返回SSH255、connection closed，没有获得文件清点或可安全删除列表。
- 主工作区exec-server502仍未恢复。Mac工程验证成功不等同Colab/Kaggle新分配；自然资产准入、缺失Colab数据、真实自然多模态质量及HIA完整张量执行的原缺口继续保留。

## 2026-12-17 15:27 纽约：新增源码、理论与首次训练

当前更新基于20:27 UTC附近的实际观测。以下是新增状态；后面的13:49及更早记录按原时点保留。本轮继续主动推导、修复、实验与Git发布，没有创建周期续研任务；外部中断不计主动研究时长，没有宣称已持续20小时或全部缺口闭合。

### 当前结论与主线进度

encoder把输入映射到受控生成初值、再以递归NDU选择生成动作、停止和预算分配，在明确状态、联合转移、外部质量与费用后可以实现。现有代码已打通有限随机算子、策略score、完整收费及若干原生控制接口；自然全模态质量、通用训练优势和全模型最优性仍需实际证据。

最新完成源码审计的main固定为 `67a1b2ad50ae25c87a956fc859de7487fde573db`。相对ce719基线增加47个提交、21文件净变化，相对215ae增加44个提交、15文件净变化；这些变化集中于eval制品、trusted-host holdout、测试、cell-split和监督回收，不构成新的自然多模态生成训练结果。相关13个关键pin已逐件读取，见[主线模态审计](continuation_20261217/current_main_modality_source_audit.json)。原14,255节点/12,586文件全树清点与54源重点审计继续有效于各自固定head；清点不等于对所有文件与分支逐行审完。

### 第一轮真实policy-only训练已触发

新[一次训练入口](global_ndu_20261216/policy_only_training/)已在提交 `75efa615069a17bffe373022acec822e7348e7e3` 触发一次；[run50148127313](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50148127313)、job154638181071、attempt1，目前queued。queued不是已运行或已取得结果。

冻结范围：

- 147参数中的85策略坐标训练一次，其余62坐标冻结；固定外部one-hot teacher、gamma=1、eta=.7、LR1。
- 16×32=512训练轨迹；候选持久化后才建立新的评价随机输入。
- incumbent与candidate各16×64=1024条完整轨迹；另有16次真实static STOP调用，总计划2576次。static不虚构policy调用。
- 固定源26件/242663B，原inner15件逐项一致；11个CPU wheel全部按原URL/SHA固定，Python3.12.16、NumPy2.4.6、Torch2.14.1+cpu。
- 原科学300秒、1CPU、1GiB观测RSS拒绝阈值保持；该RSS阈值不称作硬地址空间上限。外层330秒不扩大科学预算。
- 保存随机输入、完整返回轨迹、梯度、参数、费用、负结果及失败前缀。没有自动重试或通过改seed/样本/阈值选择有利结果。

[执行合同](global_ndu_20261216/policy_only_training/EXECUTION_PROTOCOL_ZH.md)、[资源终审](global_ndu_20261216/policy_only_training/actions_runtime_independent_review.json)、[科学范围终审](global_ndu_20261216/policy_only_training/actions_scientific_scope_independent_review.json)已推送。目标是首次实际训练与fresh评价，不把完成运行等同净收益；原数值误差条件未知时accepted仍为false。

### 新的数学与真实媒体接口结论

| 已发表推进 | 具体结论 | 仍待解决 |
| --- | --- | --- |
| [teacher控制非平凡性](global_ndu_20261216/policy_only_training/TEACHER_CONTROL_NONTRIVIALITY_ZH.md) | 冻结外部目标后，存在先target refine、再收费STOP的可测控制；相对真实static STOP的理想CE余量大于397712507/32000000000 | 这个确定witness不直接属于当前bounded softmax类；不是一次SGD的收益证明 |
| [策略类动作泄漏](global_ndu_20261216/policy_only_training/POLICY_CLASS_LEAKAGE_ZH.md) | logits=1.5*tanh时，五动作状态对任何指定动作的偏离概率至少4/(exp(3)+4)，约16.6075%；不能靠放大raw权重消除 | 新teacher受限85维类的真实最优值与首次更新收益 |
| [全局policy-only光滑性](global_ndu_20261216/policy_only_training/POLICY_ONLY_GLOBAL_SMOOTHNESS_ZH.md) | 固定物理law和完整费用下，score鞅给无参数维数因子的梯度/Hessian界；当前teacher可用更紧payoff幅宽 | LR1不在给出的统一充分步长界内；这不是对LR1失败的证明，统计/数值梯度误差也未由此关闭 |
| [原轨迹梯度重建](global_ndu_20261216/policy_only_training/TRACE_SCORE_RECONSTRUCTION_ZH.md) | 固定history只累计一次selected policy score，显式STOP计一次；不重复加物理law score | 实际训练制品未取得，尚无该轮后验数值结果 |
| [真实媒体动作合同](continuation_20261217/REAL_MEDIA_ACTION_CONTRACT_ZH.md) | 已读官方MUNI固定9文件：raw encoders、feature生成器、renderer必须分别计费；audio feature是一次MMSE backbone，不是audio flow；所查配置无video route | 真实下游质量/费用误差、自然生成与视频实现 |
| [最新方法源与取舍](continuation_20261217/METHODS_UPDATE_ZH.md) | 按正式MUNI、MPCFlow等作者来源区分共享latent、测试时控制和额外solver成本 | 引入新论文不替代本项目真实持出收益 |

MUNI官方固定head581bcab的171节点清点不是全仓逐行审阅；本次完整读取9个关键文件。对随机最终decoder，正确终端值应保留质量、decoder费用与各模态的共同随机性。若同一可达终端集合上真实/代理终端值统一差不超过epsilon，且代理控制delta次优，则真实regret不超过2epsilon+delta；尚未测得这个统一epsilon，8张图的cosine不能充当它。

### HIA当前能力已经重新核实

[最新HIA源码与CI审计](continuation_20261217/hia_current_main_capabilities/)绑定Hepta main8e31166与runtime main4c68a0c。当前语言清点为**16种类型、54个操作**；v9缓冲区接口、5种Core目标后端和相关真实CI均有具体来源。已经验证的原生整数预算、STOP、准入和账本核可以继续使用。

当前所查语言/ABI未提供已准入的F64 exp/log/erfc、tensor/GPU和autodiff接口；binary64转换不能代称这些数学算子。Hepta工具表12项、runtime工具表11项存在hia_slot_status缺项，已记录。成功的历史exact-pair CI对应另一个runtime head，不能代称当前两仓配对部署已通过。

### 工程原件、执行资源和剩余阻断

[原priority接口run50141019854](continuation_20261217/step_projection_recovery/priority_transport/results/actions_50141019854/)实际完成：仓库fmt、依赖安装、scoped接口step、inventory和upload成功；I1–I5 integration step失败。原job完整日志已推，内层具体失败还须原ZIP中的receipt/verification/stderr定位。不能把失败概括成所有I1–I5 case均失败，也不能只凭step成功代替scope原件复核。

原ZIP为2794076B、SHA256 0b1c9674d422d015094729220d4905c05aab849d9c6224e15e07d0e4b520ceed。Mac正常reader实际exit1，原回执显示网络timeout；未重跑gate。AI MAX正常metadata读取已成功，但随后一次替代artifact读取launch_unknown，原目录缺失；正常retire-unobserved已设置future fence，历史执行仍unknown。该替代请求还误用了已过期的转存URL，root已记录遗漏；URL过期不解释launch_unknown，也不证明ZIP损坏。正在准备GitHub内部只读取原artifact的通道。

ROG原ENOSPC和两条未知source-stage/容量身份仍分别保留，未改权限、journal或旧任务历史。Mac正常Python3.9.6和HeptaRuntime程序已发现，两个常见安装位置没有hepta-compute；AI MAX正常Python3.14.4与约7.97GB可用空间已实读，两个常见位置也没有该CLI。这些位置观察不证明全机未安装。desktop/pocket4本次正常health失败，未尝试账号或网络绕行。原Kaggle三个HTTP_ERROR和Colab assignments=[]仍是各自原时点观测，没有被编造成新的云分配。

正在并行推进：取回priority失败原件并只修复具体原因；完成首次teacher训练及原件后验；在明确的自然资产/依赖准入下完成36计划；进一步证明受限控制类与实际浮点程序的目标关系。原Colab缺失529MB科学数据、真实自然质量、联合OOD、Hepta相对强基线优势、一般NDU及HIA完整张量执行仍开放。每项按自己的证据关闭，不以累计通过的工程检查数替代原目标。

## 2026-12-17 13:49 纽约：较早状态快照

以下保留当时内容。与上述新增观察冲突时，以各自更晚且对应同一对象的原始证据为准。

状态整理时间：2026-12-17 18:49:29 UTC。one-hit/clock修复后的六组、优先传输八组、自然发布十二例、fixed-clock联合score四组均已实际通过并完整推送；各自原失败与适用范围保留。首命中联合score、reset路径、moving-clock边界及Fisher界已推导。MUNI完整权重已恢复并核SHA，但自然36计划尚未执行。原19源staging与一次后续只读容量检查均启动未知；正常文件写入已明确返回ENOSPC，尚无statvfs/inode结果或历史因果定位。主工作区又报告offline，文字推导、源码静审与Git发布继续；外部中断不计主动研究，未声明20小时或全部缺口完成。

### 研究结论与仓库基线

多模态 encoder 初始化受控生成过程，再由递归 NDU 选择 refinement、停止和资源配置，是可严格定义并实现的方向。控制对象是联合输出质量的变化及算力动作；不同模态使用各自 decoder，在同一已标定效用尺度上比较。训练优化 encoder、transition、decoder 与策略参数，推理则在固定权重下选择动作。

固定主树 `ce719c539b3b2e59be459aae7286c18f57cb0709` 完整清点 14,255 个树节点、12,586 个文件，再审查相关 NDU、Stem、Neuron、反馈、Bellman 与训练源。清点不是逐行审过全部文件或全部分支的声明。基线主树没有 .hia/.hepta 文件；运行时 HIA 能力另有实际查询证据。

[54 源码模态边界审计](continuation_20261216/modality_order_boundary_audit.json) 未发现现有 MP1/feedback 数组无映射地传入 rollout bitmask 的调用。未来连接需按模态名称转换。07:03:40 UTC 观测 main 已到 `215ae819345d0211b512edcbfbe59a03176ee4b8`；相对基线增加六个 eval 文件、752 行，未直接改动上述研究接口。[完整增量](continuation_20261217/upstream_delta_215ae.json) 单独保存，旧 head 的 CI 不覆盖新增测试。随后 main 到 `07c9e395975298ac25d63885cd376c6a5548d489`，相对215ae有20个提交、3个文件的树差异；已完整读其 compare patch，内容为 cell-split journal 的 final-entry no-follow/reparse/ordinary-file检查及测试，见[新增差异](continuation_20261217/upstream_delta_07c9.json)。这次增量检查不冒充三个文件的全部逐行审计，1d09的CI也不覆盖其后main变化。

随后实际 main 到 `76b8786461a4e63ea1aca1c279d16a79f3677e2b`；相对07c9严格前进12个提交，净变更只有 `hepta-learning-artifacts/src/test_support.rs` 的7增2删。完整patch已读：Unix临时测试目录显式0700权限，非Unix编译条件保留。见[原compare](continuation_20261217/upstream_delta_76b.json)。它未改NDU或生成器；18:22:46 UTC再次读取main仍为同一76b。没有用旧CI冒充这个主树的新测试结果。

当前仓内有限 Q32 递归、外部价值表驱动的反馈、共享 Stem/Q24 构造和预算/STOP 已存在，尚需组成经过真实自然媒体训练验证的系统。先前实际观察到的HIA profile为整数/bool标量、无float/exp/log/erfc且self_hosted=false，这只约束该已观察版本。此次只读describe刷新返回保留的x230旧operation；沿其原job读到exit127，原因是所配置旧Python路径缺失，未取得新的语言能力清单。可先使用已验证的准入/账本/STOP接口，不能把旧profile或本次失败外推为所有新HIA版本的能力。见[仓库审计](continuation_20261216/repository_audit.md)、[HIA接口](global_ndu_20261216/HIA_RUNTIME_ZH.md)、[本次原观察](global_ndu_20261216/hia_partition_gate/results/describe_observation_20261217/README.md)。

### 推导、源码与实际验证

| 内容 | 实际证据 | 解决的问题与范围 |
| --- | --- | --- |
| 全局目标、联合 score、嵌套偏差、控制约束 | [技术补遗](global_ndu_20261216/TECHNICAL_NOTE_ZH.md)，8 组 Fraction | 共享噪声计一次；cross-fit 的能力边界；归一化不是 QP；局部大步反例 |
| distinct-index 矩与有限优化 | [6 组验收](global_ndu_20261216/polynomial_moments/README.md)、[6 条优化轨迹](global_ndu_20261216/polynomial_moments/CONTROL_MECHANISM.md) | 固定多项式无偏估计；same-batch/cross-fit 偏差保留；有限目标真最优约 .20638949 |
| bounded CE、有限二阶矩 | [30 例](global_ndu_20261216/controlled_ce_approximation/README.md)、[36 例](global_ndu_20261216/controlled_ce_variance/README.md) | 显式截断与 1/M 方差；随机实现不自动单调 |
| 策略价值误差与采样预算 | [7 组 regret](global_ndu_20261216/recursive_policy_regret/README.md)、[7 例 80/120 位分配](global_ndu_20261216/ce_sampling_budget/README.md) | critic、模型、动作遗漏与采样分别计入；每精度枚举 9,858 向量；不等成本贪心反例 |
| 一阶 reset / cotangent | [原 bridge 实际回执](continuation_20261216/torch_engineering_observed.json)、[cotangent 原件](global_ndu_20261216/polynomial_cotangent/ENGINEERING_RESULT_20261217.md) | 8 组 bridge、9 组 Torch cotangent、30 CE 案例实际通过；一阶接口 |
| 单步完整神经 CE 图 | [5 组实际结果](global_ndu_20261216/polynomial_cotangent/CONTROLLED_CE_ENGINEERING_RESULT_20261217.md) | 18/18 参数梯度非零，0.3898 秒；完整 ZIP/source pins 已核 |
| 轨迹展平与根效用 | [证明和 6 组实际有限树](global_ndu_20261216/trajectory_ce_flattening/README.md) | 匹配风险/折扣后消去嵌套分叉；保留跨 prompt 目标排序反转 |
| 三步联合神经图 | [实际 CPU 结果](global_ndu_20261216/trajectory_partition/ENGINEERING_RESULT_20261217.md) | run49996098646 success；5组/0.6142秒；23参数三种eta均非零；重组最大差4.164e-17 |
| 四通道可学习动作与 STOP | [147参数实际原件](global_ndu_20261216/budgeted_action_reference/results/actor_engineering_20261217/README_ZH.md) | 原run50015443036通过：12×147完整VJP、72LR差分、44域拒绝+2高阶拒绝；8条完整账本；完整58成员ZIP/21源码pin已核 |
| 固定环境风险策略改进 | [完整证明](global_ndu_20261216/risk_sensitive_policy_improvement/README.md)、[7组实际结果](global_ndu_20261216/risk_sensitive_policy_improvement/RUN_01_ZH.md) | 正权重 performance difference、Gibbs/KL、投影/估计误差和rho最优性界；单次外层0.1176秒 |
| 风险信息状态 | [完整证明](global_ndu_20261216/risk_sensitive_belief/README.md)、[四组单次实际结果](global_ndu_20261216/risk_sensitive_belief/RUN_01_ZH.md) | 隐藏中间奖励反例、条件滤波分母、倾斜质量与新策略占用；4/4通过，0.1161秒 |
| 默认参考目标退化 | [严格全状态界](global_ndu_20261216/budgeted_action_reference/OBJECTIVE_DEGENERACY_ZH.md) | 冻结decoder下refinement比立即STOP至少差0.031615；学习四个bias可抬自评分；不是训练收益 |
| 极小 eta | [证明/API/40项实际验收](global_ndu_20261216/tiny_eta_profile/RESULTS.md) | 精确有理偏差预算保留 eta=1e-200；值误差不替代梯度误差 |
| 状态与模型核扰动 | [TV/W1 模量与部署界](global_ndu_20261216/CE_KERNEL_STATE_ABSTRACTION_ZH.md) | 区分固定law非扩张与分布敏感性，明确uniform状态、动作与critic条件 |
| gap/Fisher/完整矩接合 | [7组gap代数](global_ndu_20261216/gap_structure/README.md)、[6组半无界Fisher](global_ndu_20261216/reset_fisher_moments/README.md) | rank-one 1/g奇异方向；原固定clock count/gap观察的共享barrier后续Jg=0；首步softplus控制；未截断负电压四次包络 |
| 直接 gap 浮点 reference | [40项独立高精度验收](renewal/initial_gap_20261217/README.md) | 精确比较已表示 crossing 输入，终 gap 一次舍入；120/180位独立密度/score；首轮timeout保留 |
| Merton 条件高斯特例 | [推导与两例实际高精度结果](global_ndu_20261216/merton_gaussian_ce/README.md) | 明确精确QP条件；同均值方差的非高斯最优组合仍可不同 |
| 带资源重置控制 | [完整推导](renewal/BUDGETED_RESET_CONTROL_ZH.md) | 正policy费用形成有限预算rank；joint事件/时间/状态kernel；PDE边界、残差与连续控制极限分开 |
| 有噪声联合终端选择 | [联合控制补充](global_ndu_20261216/zip_rc_joint_controller/) | 条件指数矩、共同隐藏质量、预测误差、MSE与独立label重复的具体条件；未新增科学数据 |
| 原科学数据独立读取器 | [22项工程验收](neural/step_projection/science_auditor_20261217/README.md) | 固定18格原选择协议，重算质量、U、轨迹和账本；尚未在缺失的原数据上执行 |

147 参数图具有 encoder、四个共享 barrier/gap 通道、五动作 masked softmax、四个读出头和 decoder reserve。learned STOP、预算强制终止与 horizon 终止分别记账；只有选中通道推进。独立gate在61c6aac单次触发并实际通过；子进程2.052615099秒、RSS352739328字节。最大VJP差1.1102230246251565e-16、最大LR差分差1.7130574736512472e-11。固定21源码pin、1CPU/4GiB/120秒、隐藏workflow和完整ZIP均已核；无训练、GPU或总体期望结论。原件重下载只恢复同一artifact，没有重跑actor。

策略改进的单次七组 oracle 已完整保存：旧 partition 19/16，一次 Gibbs 改进后134/135，有限树最优3/4；正确正权重差−421/2160与错误普通occupancy−23/135明确不同。共享参数投影的平均loss下降仍可能让root目标变差，反例保留。当前定理固定生成环境，只更新策略；147参数模型中对应policy slice42:127，其余部分联合训练需重新评价环境与目标。

部分可观测证明和四组oracle已推：已观察的阶段费用加充分状态可使用普通后验；隐藏中间奖励则可能需要风险加权后验。正确更新区分physical观察分母与参考测度，质量不从价值或性能差分中消失。四组唯一实际运行0.116143秒、1CPU/256MiB/10秒，Decimal80/120差1.536e-79以下；未训练或重复执行。近似filter/critic/control到root regret的[完整证明](global_ndu_20261216/risk_sensitive_belief/LEARNED_FILTER_REGRET_ZH.md)现已通过双重全文静审：真实新策略的风险质量加权误差，经log界进入根CE；不把有限粒子当作TV收敛。该证明没有新增实验。

默认decoder的20个系数给出全状态质量上下界，因此在原费用和gamma=.9下，一次refinement的最佳可能未来仍比立即learned STOP至少差0.031615；bounded logits又不能表示确定STOP。全147维若优化内部G，四个decoder bias存在不改动作law即可抬分的方向。原模型保留为工程和解析负对照；实际训练须声明固定外部target/score和非平凡可达收益，不能把自评分提升当输出质量。

### 新增自然控制接口与 NDU 语义

[自然策略训练推导](global_ndu_20261216/finish_hazard_reference/NATURAL_POLICY_TRAINING_ZH.md)
给出同一 paid field 构造 CONTINUE 和 FINISH 的候选、完整停止概率、条件动作枚举梯度、
joint-root与平均每prompt CE的不同归一化、固定bank经验目标与新鲜world估计的区别。
FINISH仍完成剩余区间，离线全候选成本与在线早停成本分别计账。

[NDU语义与递推说明](global_ndu_20261216/finish_hazard_reference/NDU_SCOPE_AND_BACKUP_ZH.md)
已对照ECTA定义、NDU-RL和FBSDE源：当前action/world联合CE，与先对每动作算CE再线性平均不同。
受限共享策略、entropy或bounded logits下，两者的最优选择不能混同。
Brownian熵风险BSDE和一般非线性NDU分别需要自己的假设；不能用一个根效用变换替代全部递归算子。

[FINISH源码和gate](global_ndu_20261216/finish_hazard_reference/GATE_PROTOCOL.md)
在 `9dfea12208a53375df33c4f9e173c7a408de56f1` 单次触发；
原run50085041044/job154415671402已成功。实际6组、12组8坐标完整梯度、240差分与27拒绝通过，
子进程2.292985960秒、RSS331677696字节，所属进程组已消失。
独立读取同一原ZIP后，以终端概率的直接乘积微分核验全部坐标，最大差3.469446951953614e-17；
最大保存差分差2.506689300574294e-11。完整54成员、17源码pin与原ZIP已核，
见[实际原件](global_ndu_20261216/finish_hazard_reference/actual_20261217/README.md)。
这是固定有限world的工程结果，没有真实MUNI调用或自然训练。

MUNI paid-field、FINISH执行器和独立验证器已完成全文静审，严格区分两次CFG backbone调用、
实际offline bank成本、在线policy费用、强制终止与真实完成到u=1。
唯一工程run50100629981在`ccb16d202710bc5c0472ba4ca3afd6782049a9f6`实际通过：
5组、202次适配器侧affine probe dispatch、15域拒绝；4个paid profiles、10个field案例、
15条online终端路径、5条非退化强制路径及8份失败记录保留。原gate wall2.497432654秒，
CPU2.313665秒、RSS343777280字节；最大affine误差1.4901161193847656e-8。
原完整206543字节ZIP（55成员/18源码pin，含隐藏workflow）、全部日志与资源记录见
[实际归档](global_ndu_20261216/finish_hazard_reference/results/original_euler_20261217/README.md)。
单次只读artifact核验wall0.325309935秒，无Torch/模型/数值gate重跑；它检查原JSON谓词和字节身份，
不冒充第二个独立数值实现。实际仓库fmt和git diff均exit0，owner显示无待格式文件，非Ruff覆盖声明。

[FastFlow接口与误差推导](global_ndu_20261216/fastflow_admission/)
保留官方代码源为空的观察，给出state-dependent场下固定x时间二阶导条件的精确反例、
离散Gronwall残差界及CE误差传递。T=3/8/32三例Fraction oracle单次通过，
外层0.0560秒；这不是FastFlow自然模型复现或普适失败结论。

### HIA 原生停止判定

新 `budget_partition_gate` 保留6个u64输入、5种判定；其 Core 无内存借用、循环或外部调用。
已得到精确Core到最终ELF的独立模型lowering refinement结果；
Z3 4.15.4检查非空caller前提及4项unsat义务，仍明确依赖caller、loader、
Python模型和solver可信假设，不声称整门语言或完整硬件ISA已经证明。

原133312字节measurement已完整恢复，40个唯一边界输入逐字保留u64；
每臂40次native和40次VM，合计80/80全部一致，4个runner均确认终止。
两臂使用同一份13728字节ELF，因此outcome=unchanged；
没有速度或净收益结论，没有adopt。外部partition bounds的真实性仍由调用者保证。
[完整measurement、ELF和refinement原件](global_ndu_20261216/hia_partition_gate/results/native_gate_20261217/README_ZH.md)已归档。
完整费用账本和小收据还在回收，原任务身份见[连续状态](continuation_20261217/CONTINUATION_STATE.json)。

新[外向量化器](global_ndu_20261216/hia_partition_gate/quantization_bridge/)已单次实际通过：
3168独立格点、10数值边界、3锐度例、25拒绝和9ABI例；0.541349568秒、RSS13568KiB、
1CPU/256MiB/10秒，原stdout与资源/源码回执已推。
它把合法实数partition界转为保守u64，不能替外部producer证明界真实性。
1401个格点可判定，183个已有分离但量化后未判定的例子都小于一个量化单位；
code4不等于存在更优可行策略。

[STOP界推导](global_ndu_20261216/hia_partition_gate/STOP_BOUND_PRODUCERS_ZH.md)
给出全FINISH前缀凸组合、所有未知target上的cosine差界、同root STOP归一化、
真实未付费用margin、随机未来乐观包络、静态Gaussian特例及数值/模型误差条件。
[有理几何producer](global_ndu_20261216/hia_partition_gate/geometry_producer/)
用Fraction与整数平方根实现有限bank界，首次固定cohort已经实际通过：7组、32拒绝、
wall0.167671143秒、CPU0.147087秒、RSS15360KiB，1CPU/256MiB/10秒；
[原始结果](global_ndu_20261216/hia_partition_gate/geometry_producer/results/original_20261217/README.md)
保留完整源/输出/资源记录。实际ABI fixture为[5,3,2,65,68,0]，未执行native gate；
external admission仍未完成，不能自动把bounds_valid设为1。
MUNI真实权重的有用半径、F32包络与付费部署收益尚未建立。

[one-hit/clock联合接口](renewal/one_hit_clock_20261217/README.md)实现单标量固定mode的首次命中、独立条件命中时间、survival端点、终端优先级和Fraction段账本。首次运行在16个分位数后触发computed CDF lost bracket monotonicity，原exit1/未timeout及[完整失败原件](renewal/one_hit_clock_20261217/results/run_01_rejected/README.md)保留。五行修复只在原残差与括区宽度条件已全部满足时提前停止，不改CDF、容差或cohort。修复后唯一运行六组全部通过：18分位数、3存活、2辅助未来丢弃、4优先级、1变mode序列及27拒绝；wall0.937767225秒，CPU0.885797秒，RSS30130176字节，组已消失。最大独立条件CDF残差3.610942728e-13，见[修复原件](renewal/one_hit_clock_20261217/results/run_02_repair/README.md)。仍无全域libm界、真实时间成本enclosure或相关多neuron停止分布完成声明。

[联合score证明](renewal/one_hit_clock_20261217/FIXED_CLOCK_SCORE_ZH.md)给出hit与survival共同观察空间、分支score的CDF导数相消、I_mu,mu=E[D]/sigma²、局部Fisher界、g²I_gg趋于2和softplus的条件性尺度控制。hit后的gap=b保留J_b，survival固定U后同barrier的gap路径为0；可变clock采用r=s/h时同时保留密度Jacobian与payoff时间路径，不能遗漏移动支撑边界。最小[fixed-clock接口](renewal/one_hit_clock_20261217/FIXED_CLOCK_SCORE_API_ZH.md)复用冻结n=0核。唯一四组验收已实际通过：独立积分/恒等式误差最大1.443289932e-15，48个score差分最大2.459105808e-9，广播VJP及两段路径差分最大5.764583255e-11；hit后gap导数为-0.858004811729，错误detach会给+1。CPU0.277574秒、RSS26890240字节，组已消失，所有源不变；回执内wall0.322046587秒在最终回执写入前采样，末端deadline检查通过，未虚构写后的精确wall。见[完整原件](renewal/one_hit_clock_20261217/fixed_clock_score_results/first_20261217/README.md)。没有RNG、采样器或模型训练；解析law仍不等同F64反演程序law。


### 原 Colab 科学报告完成，原数据尚不可复算

原请求 `ndu-generator-step-projection-20261215-v1` 的未提交transport已正常退休。
attempt2沿同一源码运行一次，SHA256 `6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`；
原Colab T4科学阶段303.253993574秒，provider succeeded/exit0，科学进程组已停止。
这些原记录没有被改写成已取得独立科学比较。

支持的现有账号非交互授权已实际成功，钥匙串旧阻断已改变。
沿同一原job重新读取时，适配器返回retained及IntegrityError；已核原安装adapter与公开源SHA完全相同，
故不能把该错误直接归因于ZIP内容损坏。
一次新的独立cache verifier实际exit1、未超时，源码前后相同：
21个provider文件声明529,038,644字节，仍只有两个日志444字节，17 ZIP与2 JSON均缺失。
原三个metadata锚与21项身份一致；没有在缺失数据上执行科学reader。

正常 `manage reconcile` 返回 `FIXED_RUNTIME_NOT_FOUND`。
已完整读取当前manager64212字节/SHA02d144…：这个错误同时覆盖零个或多个endpoint匹配，
所以仅能断言未能唯一定位原runtime，尚不能从该单错误宣称远端文件已销毁。
同原job外层status的SSH失败原件保留。旧只读inventory请求后来得到原job目录缺失的权威观察，
经正常retire-unobserved接口fence，仍保留historical execution unknown；没有改写为从未执行。
新的只读inventory在17:14:29 UTC成功：assignments=[]，当前运行实例数0，标准T4 eligible=true。
该当前观察不证明旧文件何时或为何消失，也不补出科学数据或旧release回执。
见[当前inventory](neural/step_projection/transport_20261216/attempt2/observations_20261217/CURRENT_INVENTORY_1714.json)与[原恢复观测](neural/step_projection/transport_20261216/attempt2/observations_20261217/OBSERVATION.json)。

当前manager的unstarted-absence接口仅适用于其原未执行scope，不能套到已实际运行的attempt2。
未手改journal、credentials、权限或释放记录。原512MiB回收合同和支持的task TMPDIR保持；
之前实际32MiB写/fsync/read/hash通过只证明该临时路径可用，不解释全部旧OSError。

18项selection checkpoint仍须在读heldout前按原协议冻结；准备好的22项工程科学reader没有读过缺失原件。
正常router collection与owned runtime release均未认证。
下一轮[前瞻回收方案](neural/step_projection/recovery_plan_20261217/PROSPECTIVE_MATERIALIZATION_ZH.md)
已绑定原167科学文件与14 provenance文件、17原始输入、18格selection协议；
4个原字节core aliases先交付，固定24 ZIP、256KiB chunks及512MiB总合同不变。
95/131/167文件层的能力分别标明，完整tier需原inner-manifest关联。writer/reader首次固定八组验收已通过：181个合成文件逐字节往返，core/primary/finite/full为4/95/131/167；已验证core先于index恢复、尾部未完成时保留已完成文件、5项传输拒绝与9项域拒绝。原wall1.725531310秒、CPU1.679952秒、RSS28684KiB，组已消失，16源/参考身份不变。见[实际原件](continuation_20261217/step_projection_recovery/priority_transport/results/first_20261217/README.md)。这是传输工程结果。新的[provider包装器](continuation_20261217/step_projection_recovery/priority_transport/WRAPPER_INTEGRATION_ZH.md)和[按scope数值审计](continuation_20261217/step_projection_recovery/priority_transport/SCOPED_SCIENCE_AUDIT_ZH.md)已完成全文/差异独立静审并推送，新增小接口门尚未执行。wrapper使用普通copy原子镜像，30个真实work占位先于prepare，保留65/480/555/590/600秒合同和单次2秒cleanup观察；未知source组不打包。primary/finite/full分别要求95/131/167件和原完整166项manifest；core只报告4个原JSON，不冒充科学数值。原10函数及finite8statement AST不变；未读过缺失科学数组，没有第三次科学运行。
同job status先填CAS、独立核全字节/科学结果，再正常collect与release；不以质量必须提高作为释放条件。
尚未启动第三次科学训练，也未用新传输清单替换旧缺失原件。

### 自然图像 feature pilot 与当前资产恢复

CLIP v4完整932,768,134字节文件当前存在、SHA匹配，[原件记录](real_backbone/muni_natural_quality/audit/clip_recovery_20261217/canonical_clip_recovery_v4.json)已推。本轮没有重下CLIP。原CPU环境metadata是Python3.14.4/Torch2.14.1+cpu，实际import仍由独立admission确认。

MUNI原1,315,848,919字节checkpoint在本轮开始时缓存缺失，当前已恢复完整。v1/v2/v3在网络中断后分别保留97,517,568、612,368,384、797,966,336字节。v3实际935.207秒、exit4；v4拿到正确8MiB分段响应后在首个大块返回前超时，实际136.9245秒、exit4、supervisor未超时、没有新增字节。全部失败保持原件。

[v5源码与原launch](real_backbone/muni_natural_quality/audit/muni_range_recovery_20261217_v5/)
的原job `1a28499384d-774e-2614` 已实际exit4、未触发supervisor timeout：
1733.938141秒中新增223,635,623字节，九次transport interruption耗尽八次有界恢复。
完整33073字节restoration.json已恢复；原stdout53780字节与该文件不同，未假称全stdout已归档。
保留prefix1,021,601,959字节/SHA `a6fef2689e9c6e853462d54433c661b5f34d8bc779033558babf5acdd9365076`。

[v6源码与完整实际回执](real_backbone/muni_checkpoint/recovery_20261217_v6/README_COMPLETED.md)
的唯一原job `1a284d2087c-774e-28e0` 已实际成功，exit0、未timeout。
从锁定prefix继续294246960字节，141个2MiB逻辑HTTP206 range、0次恢复；
wall1342.645825113秒、CPU2.991191027秒、RSS27951104字节。
独立file_info全文件SHA匹配 `067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523`，
canonical文件1315848919字节已原子发布。101231字节完整restoration.json已按版本分两块核验并归档；
未把未分页完的原stdout冒充完整归档，也未在恢复阶段加载模型或forward。

原自然v2的18份完整源码与合同现已按原字节恢复到[muni_natural_features](real_backbone/muni_natural_features/README.md)，每份SHA/Git身份和Python AST已实际核验。八张照片、stats与既有成功inventory继续使用原合同；固定36计划、3seed、mean/sampled、matched/shifted、1/7/25步Euler，300s/360s/4GiB CPU，资产完整后先admission再执行。当前没有本轮自然forward结果。另已依据实际PyTorch源码修复CPU精度准入：显式highest及MKLDNN matmul/conv IEEE，避免只关CUDA TF32却允许CPU reduced precision；实际依赖/资产admission仍待执行。identity-copy目标可直接取得，该试验是自然feature机制pilot，不等于像素生成、持出泛化或NDU控制最优性。

17:43:13 UTC正常Kaggle evaluate已实际完成，三个登记候选均HTTP_ERROR/ready=false；
默认authenticated=false字段不足以判断凭据失效。实际安装Kaggle私有输入总cap64MiB，
Colab注册private stage32MiB、runner文件写cap≤128MiB；本次未观察到已准入完整大权重云cache。
[新只读准入证据](real_backbone/muni_natural_quality/audit/cloud_readiness_20261217/CLOUD_READINESS.json)
保留原入口/源与实际结果。继续原CPUreference路径，原36plans和300/360/120秒合同不变。
首跑前最终result/manifest与admission写盘计时已修复，冻结的8+4个故障案例首次实际全部通过；post-receipt wall0.172282721秒，CPU0.15461秒，RSS15872KiB，组已消失。34个原文件共107034字节完整保留，验证记录SHA98c2dae184ef91a19bd50721e51d3c0f24be861fee65bfe3579515910c2b37f3，见[发布故障验收](real_backbone/muni_natural_features/publication_20261217/results/first_20261217/README.md)。该验收没有Torch或模型调用。

19份最终源共142649字节已封存在Git，保持15项原字节并更新run/admit/protocol和precision helper。新的[CPU运行合同](real_backbone/muni_natural_features/cpu_reference_20261217/RUNBOOK.md)保留120/300/360秒、4GiB和单线程，并在任何科学import前落实单CPU affinity/nice15。原远端source stage请求1a285340b86-774e-2b4a返回launch_unknown；当前原job目录及新stage receipt缺失，历史config SHA保持，host health正常。相同请求仅reused原identity；两次正常retire-unobserved仍retirement_unknown/future fence=null。全部[原观察](real_backbone/muni_natural_features/cpu_reference_20261217/source_stage_attempt1/README.md)已推，没有改runtime历史或权限；150KiB stdin直接置入单argv的猜测已被已读Rust stdin-pipe路径排除。随后正常create-only小文件写入明确返回ENOSPC，旧Ruff缓存目录已不存在；目录读取两次SSH255、账号override路径被接口拒绝。唯一新的只读容量job1a2854ffefd-774e-2c0e也launch_unknown且远端job目录不存在，故尚无可用容量、inode或可删文件清单；没有清理文件或更改既有runtime历史/权限。详见[原存储观察](real_backbone/muni_natural_features/cpu_reference_20261217/storage_recovery_20261217/README.md)。ENOSPC可能解释新目录创建失败，但不证明原未知作业的历史。依赖/资产admission及真正forward尚未执行。

### 原生CI和实际格式入口

[旧head完整四片原件](audit/native_scope_20261217/README.md)已入ref：`8c87ca2b` 上196packages的20,872个实际可辨识测试身份互斥，20,871通过、1失败，四条命令均未超原3600秒。原shard0独占全工作区导致的超时证据仍保留。78项scope与33项真实native fixture通过，不把空桶原生失败改成成功。

唯一失败是正常workspace feature合流下V8 linked sandbox=true、本地forwarding feature=false的旧错误等同断言。三文件78行修复保留feature阳性要求及制品true/false期望。旧17216的architecture在event base与live merge不同后真实拒绝，失败原件保留。已把精确main215ae的六文件增量合入原生分支为`1d09b070c5e15400890483171d53275154f5d289`，双parent/树审计见[对齐记录](audit/native_scope_20261217/main_alignment/README.md)。原head1d09的四个native分片现已全部成功：5302+5086+5221+5269=20878通过；其中一个原有retry最终通过，flaky记录保留。33个native fixture也通过。architecture50012982284的base-merge/source-head/required三项成功，cargo-deny与rust-ci required成功。blocking50012982639的总required仍失败：若干Bazel/SDK工作达到既有时限而未完成，Windows shard2在60分钟后取消；部分xcode-27 lane没有分配runner。canary50012982272的10个失败原日志均为BuildBuddy RemoteExecutionCapabilitiesException/UNAVAILABLE、exit37，未到编译/测试断言，另4项取消。ci-v8在现有配置中明确选择RBE，不能错误地当作native白名单漏项修复。未跳过测试、放宽期限或重跑这些原CI。

[当前1d09完整原件](audit/native_scope_20261217/head_1d09/README.md)已归档：20,878个通过标识两两互斥，53/53 optimizer测试含6/6 covariance与7/7 portfolio全部实际通过；旧单独covariance job仍保留unobserved历史。原artifact只读复核另以-I -B明确optimize=0重核一次，0.668115589秒，输出与旧归档逐字节一致。原首次失败、flaky及Bazel/SDK取消完整日志均保留；整体required仍未绿。

[纯格式门原件](audit/format_20261217/README.md)证明run50000893140在`bb1b3bcf`实际执行just1.51.0的仓库fmt入口与git diff，均exit0。仓库owner选择没有命中experiments Python，不能称为Ruff全格式化。原99,136B ZIP保留原样，32/33源码pin在ZIP，隐藏workflow漏传项另从精确Git对象补存；后续actor gate明确包含隐藏文件。actor原gate已再次实际调用fmt和git diff，均exit0，仍明确输出owner范围没有待格式文件；它不覆盖后续新源码。FINISH gate也已实际执行仓库fmt并exit0，明确没有命中的changed files，不能等同全Python格式化。新Euler原gate已实际执行同一仓库格式入口并exit0，仍不扩称experiments Python全覆盖。

### 下一步依赖与质量判断

下一步直接接合现147参数actor的policy-only更新：85策略参数、62冻结参数；固定共同history和动作后，转移law对策略参数的条件score为零，避免重复计分。恒定eta的终端entropic子类、平均prompt CE与pooled transformed utility必须分开，外部固定质量与真实STOP费用仍是学习前提。工作区恢复后只执行新增wrapper/scope的窄接口门；ROG正常存储恢复后先对账原stage和只读容量job，确认原stage future fence，再落实19源、CPU准入与首次36计划forward。HIA仍待恢复原账本剩余页。
one-hit修复六组、优先传输八组、自然发布十二项原件已完整推送，不重复这些已通过的验收。
Euler与geometry原件已闭合，不重复运行。原Colab数据缺失和legacy release缺口仍按原身份记录；新科学只在明确前瞻合同下启动。后续训练优先固定缺失模态外部质量、合法信息状态、准确encoder特征空间与真实NFE/费用，再做匹配预算的强基线、联合正确与独立OOD；默认内部G抬分和STOP退化不充当训练收益。

历史负结果继续保留：Hepta/ordinary小生成器IID共同正确8.203125%/8.072917%，factor监督4.947917%/4.850260%，共同OOD为0；raw输入MLP IID86.5885%/OOD11.2305%。这些结果指向表示和联合生成缺口。一般递归NDU的训练全局最优、真实状态充分性、浮点/GPU/HIA误差和自然质量仍需对应证据。

## 2026-12-14 至 15 历史记录

以下按原始时点保留，用于审计历史结论、实验和失败。与当前执行状态冲突时，以上本轮观测为准。

本页于 2026-12-15 05:48 UTC（纽约 2026-12-15 00:48）恢复接续更新，用于接续 [早期完整审计](AUDIT_ZH.md)，不覆盖或改写已冻结的旧实验。研究正在推进；本页不是“所有 blocker 已关闭”或“已运行20小时”的声明。没有创建每小时续研自动任务。源码、原始数组、失败收据、独立复算和实际推送分别保留。

## 2026-12-15 恢复接续：科学完成与交付范围

已直接读回远端第二十四批 7926896ab2d42d2070abda1d01a15ce7090387d6，较第二十三批严格前进1个提交，149个文件；原大包 push 的HTTP408失败不再代表当前远端未交付。18条真实生成器训练、112个原科学成员、21.85MB独立根状态重放和冻结count law五物理参数VJP均已在该提交内。旧失败收据和原数值保持。中断时间没有计作主动研究时长。

本次先提交已冻结并审阅的 [联合law八参数梯度](renewal/JOINT_LAW_VJP_ZH.md)、[实际结果](renewal/JOINT_VJP_RESULTS_ZH.md)、[运行收据](renewal/joint_vjp_runtime_receipt.json) 与 [Core桥接推导](renewal/CORE_LAW_BRIDGE_ZH.md)。原唯一科学作业已于上一轮成功；本次没有重跑。ROG读取暂时超时，故这次小文件提交尚不包含 `joint_vjp_results/analysis.json`、`summary.json`、`partial.json`、`artifact-manifest.json` 或 `joint_vjp_preflight.json` 的原始字节。它们的精确大小、hash及待交付范围见 [交付清单](renewal/joint_vjp_results/README.md)。原RESULTS文档的“完整数据保留”指已完成并保存在ROG的原数据，不等于此刻这些成员已进入Git ref。

已冻结源码Git blob及SHA256全核，两个Python文件通过静态语法解析；当前ROG不可达，因此本次尚未新增 `just fmt` 收据，恢复后继续执行并补原件。第二十四批的原 `just fmt` exit0收据不冒充本次检查。自然媒体质量、连续自适应Core、持出OOD与全局训练最优仍开放。

## 结论与当前最重要的缺口

encoder 初始化多模态生成状态，再以递归 NDU 控制 refinement、停止和计算分配，在明确状态、信息、效用和预算的有限问题中可以实现，也能证明相应最优值存在。当前已经有实际神经 forward、条件风险 Bellman、已收费的可执行控制器，以及真实树上的效用伴随。尚未得到可训练的通用全模态基础模型、Hepta 的普适优势或完整预算下的可部署全局最优策略。

现阶段最应优先解决的是生成的共同语义质量。在本轮12个小型冻结 residual 模型、21条路径的受控干预诊断中，四模态共同正确及共同一致均为0。这里严格限定到该小型合成模型；不能外推为整个 Hepta 项目或所有历史训练都为0。控制器提高合成代理净分，不会自动修复这个缺口。末层直接修复已经实际完成并独立复算：IID共同正确率从0升到约0.46%，OOD仍为0且净分下降。原始输入的解析结构基线约99%共同正确。随后42个因素探针已完成及独立复算：raw MLP的IID共同因素正确约86.59%，冻结z12约36.8%；raw在OOD也降到约11.23%。不能把瓶颈全部归给最后一层，更不能将有限探针失败解释为互信息为0。实际四输出头的三臂训练已在正常Colab T4完成并独立复算，完整初始生成器将IID共同正确提高到约8%，但OOD共同正确仍为0；见2.7节。

## 1. 仓库审计范围与项目既有进展

起始固定主树12,550个blob、5,803个heads快照及40个模块绑定已完整清点，但未逐行审阅所有文件，也未逐分支复现全部实验。2个production登记不能换算为“完成5%”。主线已有共享encoder/stem、NDU规格与有限递归、Hepta状态、MP1预算/反馈owner、Bellman表格原语及限定weight edit，不能说项目只有文档。

本轮持续复核先到 fcc0dc0884ac35ffb1685f84a2d038536606ffb8。最近 c88→fcc 的12个可达提交净改两个Planner文件49行，没有改变神经生成或NDU实现；该增量只做源码检查，没有冒称重跑Windows/Rust测试。见 [最新主线增量](neural/v2/runtime/MAIN_DELTA_FCC.md)。

此后已直接比较 fcc→816c5c27eaa994c0499932df0ee8d903637e74c7：10个可达提交净改两个compaction host/test文件228行，未改NDU或生成器。此项是源码增量审查，不是全Rust回归。PR元数据中的旧base_sha不是主线已回退的证据；本轮另行compare确认该旧值是816的祖先。

2026-12-15又固定主线b71d226f55a5ce627ee138d9e7294d5f001570e6，较816严格前进53个可达提交、净15文件798增70删。已审全部净diff和新增Stem模块：实际增加shared Stem/Q24→Neuron纯构造边界、完整encoder pipeline digest、兼容索引退休/容量计数及收据/测试fixture改进；没有新增真实encoder执行、NDU训练或媒体质量结果。当前边界宽度≤512，768维CLIP/MUNI特征须另行明确投影与量化，不能直接视为已接通。本次28个blob逐字节核SHA，未跑Rust；主线CI尚未取得完整通过结论。[精确主线增量](neural/v2/runtime/MAIN_DELTA_B71_ZH.md)

还直接审阅了 NDU 上游最新理论源及活跃训练分支，而不再只依赖旧摘要。UPA是有条件的价值逼近；当前NDU-RL稿已撤回超出一般RL的严格分离主张；真实Qwen LoRA更新已经存在，但单seed最终正确概率仍很低，强采用确认也没有证明主方法优于近oracle强基线。具体版本、读取范围、未重跑的实验数值与接合约束见 [上游审计](neural/v2/runtime/UPSTREAM_NDU_AUDIT_20261214_ZH.md)。

## 2. 已实际完成的新神经结果

所有下列数值来自小型合成任务，原base每个11,512参数，训练seed只有11/23/37三个；12个core×arm行不是12个独立训练seed。U=.55mean(exp(-loss))+.45prod(exp(-loss))不是人类质量或成功概率。

### 2.1 便宜控制器：IID改善成立，OOD回退仍未建立

新版控制器在冻结生成器上直接求解ridge，改变了昂贵critic的实际费用结构。新数据分离训练、选择、gate及持出test/OOD；旧gate失败后封存的810404/810505没有打开。

| 策略 | IID test相对重新选择的强fixed，12模型均值 | 正模型数 | IID平均MAC |
|---|---:|---:|---:|
| 旧critic | -0.00080172 | 0/12 | 见完整结果 |
| text_open | +0.00083179 | 12/12 | 14,115.02 |
| all_open | +0.00067773 | 12/12 | 15,705.13 |
| text_feedback | +0.00088457 | 12/12 | 14,064.25 |

这是真实执行并扣除查询MAC后的比较，不是事后退还critic费用。独立NumPy审计核对61个清单成员、294,912条策略请求及全部保留账本；浮点64重放argmax没有变化。36个能从原失败ZIP完整恢复的成员与正常transport replay逐字节相同；replay不是新独立trial。

OOD上，text_open和text_feedback相对直接STOP分别平均 -0.00269766、-0.00215597，均12/12为负。all_open/选择后部署的某些均值为正也主要集中于一个训练seed；不能声称可靠OOD回退。反馈与open同时改变特征、函数类及费用，差额不是纯粹的信息价值。见 [完整v2结果](neural/results/control_v2/)。

### 2.2 Critic精确折叠：真实省算，质量和动作保持

既有critic的重复输入块可代数合并。实测12,288条策略轨迹一致，质量及生成动作MAC差为0，独立核对35,596次score查询。IID平均查询MAC少约1,942.319，按固定κ对应净分增加约0.001059293。该结果减少执行矩阵工作，注册参数总数并未降低，也没有以MAC节省冒充墙钟提速。见 [specialization结果](neural/results/critic_specialization/)。

### 2.3 迭代交换与语义代理

同权重下切换latest/initial-only读取，9条不受影响路径严格相同，12条混合路径只允许第二次更新的模态变化。独立重建损失与效用通过；虽然检测到实际输出变化，24个主要组的同时Hoeffding区间均包含0，没有建立语义收益。

固定64模板的因素decoder由另一程序重新实现，4,032次argmin一致。随后固定一个不读输入的训练分布常数基线，OOD均值U约0.54284263，高于Hepta初始输出约0.52773476及ordinary约0.52652181。标签可见、无费用的21路径oracle在三seed平均上仍低于该常数基线，但不声称每个checkpoint/请求都被支配。这个基线是预先声明的后续诊断，不被混入原确认门。

代理U的数学边界、充分正确阈值及“更厌恶风险仍可偏好模糊平均”的反例已写出。共同一致也可能共同错误。见 [intervention结果与分析](neural/results/intervention/)。

### 2.4 末层直接解：IID代理改善，语义和OOD没有闭合

新CPU合同完整运行12组模型，源程序33.150895秒、GNU time墙钟35.50秒，54个产物完整收回。只改四路24→D末层affine共5,200参数，非affine张量哈希不变；拟合的是固定变换目标下λ=.001的残差ridge子问题。它没有直接求解原NDU全局最优参数。

| 新旧模型比较，均12行均值 | IID净效用差 | IID共同正确率（原→修复） | OOD净效用差 | OOD共同正确率 |
|---|---:|---:|---:|---:|
| 同为STOP | +0.04507799 | 0→0.455729% | -0.00418249 | 0 |
| 同一旧fixed路径 | +0.04591832 | 0→0.406901% | -0.02218627 | 0 |
| 双方各自从select重新选最强fixed | +0.04918968 | 0→0.439453% | -0.01455195 | 0 |

最后一行IID为12/12正，OOD为10/12负；不能据代理提升把末层修复写成语义或OOD成功。独立审计重新生成7,168个原数据请求，核对48个ridge解、1,548,288个portfolio、6,193,152次因素argmin、456个神经hook及48组CPU账。F64与原F32有13处近边界argmin差异，完整保存regret/数值比较容限，没有隐藏为零差异。最大U误差2.7315e-7、weight解差3.1131e-13。

审计器曾遇两处实现错误，原失败源码/JSON和无阈值变更的修复收据均保留；没有改科学runner或重训。[CPU原结果与审计](neural/results/decoder_affine_cpu/)

### 2.5 原始输入能恢复信息，尚不能证明encoder保留信息

预冻结的已知64因素字典与噪声模型，对512个IID/512个OOD输入分别识别507/505个正确共享因素，即99.0234%/98.6328%。固定64支持均匀先验用于两种split；没有偷用仅四个OOD标签的先验。60支持版本在OOD共同正确为0，说明支持限制本身影响结论。

这是已知合成结构的解析posterior诊断，不是训练得到的组合泛化，也不是免费基线。字典搜索、RSS、三档噪声积分和CPU/内存费用单列。Q256为事先固定主值；Q64/128/256的MAP全部相同，量化cell积分仍未实现。四输出来自同一因素使agreement=1是结构事实，正确率另核。

独立程序核对5个原清单成员、786,432个似然数值、6,144个posterior决定、4,096个portfolio和12,288个旧模型配对，0个argmax差异。该输入基线和新affine实验的数据seed不同，不能直接把两个百分比差当作因果效应。[原输入证据](neural/results/input_semantics/)

### 2.6 冻结表示探针完成：表示与OOD支持都有缺口

正常Colab Tesla T4实际完成42个线性/MLP探针、84个持出评价、101个原科学成员，科学用时59.012261269秒。三个探针初始化先在同一base seed内平均，训练重复单位仍是三个base seed。

| 表示与读出 | IID共同因素正确率 | OOD共同因素正确率 |
|---|---:|---:|
| raw208 + MLP | 86.58854167% | 11.23046875% |
| Hepta z12 + MLP，三base seed均值 | 36.79470486% | 1.55164931% |
| ordinary z12 + MLP，三base seed均值 | 36.87065972% | 0.70529514% |

raw线性读出IID约82.23%、OOD约8.17%。所有原STOP四输出的共同正确仍为0。known renderer的agreement为1是按同一个因素字典生成的结构事实，不是实际学习的多模态decoder成功。

独立程序核对101个清单成员、7,168个重新生成的输入、43,008个F64根状态、301,056次readout、903,168个因素argmin及全部计算账，argmax差异0。最大根状态差5.8351e-7、logit差3.5892e-6。没有独立重训整个AdamW轨迹；初始化、步数、样本顺序、候选选择因果性和最终数值单独核验。[原始结果与独立分析](neural/results/factor_probe/)

### 2.7 真实三臂训练完成：全初始参数有IID收益，因素辅助未带来更好输出

六个原base分别完成decoder_only、initial_full、initial_full_factor，共18条轨迹；全部候选按冻结规则select后才打开新持出数据。真实运行5,760次AdamW更新、40,176,156,672个dense Linear MAC，Tesla T4科学执行126.086074767秒。仍是三个配对base seed；18条轨迹不是18个独立重复。各臂相同步数而MAC不同。

| Core | decoder_only IID共同正确 | initial_full IID共同正确 | initial_full_factor IID共同正确 | 三臂OOD共同正确 |
|---|---:|---:|---:|---:|
| Hepta | 0.325521% | 8.203125% | 4.947917% | 全部0 |
| ordinary | 0.325521% | 8.072917% | 4.850260% | 全部0 |

initial_full相对decoder_only在三个base seed的IID共同正确均改善；加入因素分类辅助后Hepta三个seed均下降，ordinary两个下降、一个相同。辅助分类准确不能替代真实四输出准确。initial_full的OOD代理U相对decoder_only均值下降约0.02541696（Hepta）及0.02134697（ordinary），没有得到OOD成功或Hepta特异优势。

独立数据/参数重放核对112个原成员、90个候选checkpoint、7,168个重新生成请求、141,312个根状态及565,248次输出因素argmin，F64 argmin差异为0；未重新训练整条AdamW轨迹。原18组权重、训练/选择/持出数组、账本、原manifest及独立21.85MB重放都在第二十四批。[实际结果](neural/results/generator_repair/) · [独立精简汇总](neural/results/generator_repair/analysis/generator_repair_compact_v1.json)

### 2.8 下一干预：真实 AdamW 候选步的主任务保护（源码已冻结，训练未执行）

新三臂保持原初始生成图和20 epochs，比较native、factor和factor_projected；每臂都计算原生/混合的两个AdamW影子候选，momentum、clip、eps及decoupled decay均已进入实际参数步。半空间投影只给出原位置主任务梯度下的局部一阶不增证据，实际有限步loss、共同语义和OOD仍必须测量。两项精确有理数反例已保留：当前辅助梯度为0仍可有历史momentum干扰；负的一阶额外步仍可使有限native loss升高。[冻结协议](neural/step_projection/PROTOCOL.md) · [反例证书](neural/step_projection/OPTIMIZER_COUNTEREXAMPLES_ZH.md)

全部8角色源和独立CPU工程driver已核Git/SHA256/AST；专用无PR分支ca502f6f0f57000fb3dec05e8b4a36b010be0b80创建了一次目标Actions run49482031585。截至本次记录该唯一job152327614144为queued，不能当作Torch语义预检已通过。CPU工程仅检查小张量AdamW/None-zero/投影及两个四样本图，不打开科学checkpoint或12000101等新科学数据；完整训练仍优先正常HeptaRuntime Colab/Kaggle并要求T4同源预检。正式科学产物当前估计约450–500MB，尚需按实际provider合同核验输出和回收上限，不能把此估计当已观测大小。[CPU准备/资源合同](neural/step_projection/ci/WORKFLOW_PROPOSAL.json)

## 3. 递归 NDU 的实际闭合部分

### 3.1 真正的条件递归与同终时结算

实际73节点神经树使用一个请求内不变的60状态隐藏目标、已知posterior及独立生成coin。324个模型×噪声×风险×预算组的Bellman递归与完整可行策略枚举相符，最大差在浮点舍入量级。固定η的tower性质得到核验；变化η时不能拍平成一个终端CE。

原STOP会按停止深度结算隐藏风险，随后冻结固定T的诊断将STOP解释为输出不再变化、等待同一终时结算。这个版本不收新增等待延迟费，是估值诊断。修正引起的某些值变化约0.00135–0.00154，远大于这棵树中小的后续反馈收益，因此两者必须分开。

主要增益来自依输入选择一条预先承诺路径。相对于免费准确的条件open-loop oracle C，未来coin适配的D-C很小；sigma=.20下部分组的平均收益折算为额外查询MAC上限还不到1。该结论只限制超过C后的增量。真实廉价策略B可能低于C，D-B=(D-C)+(C-B)，不能用小D-C证明付费计算普遍无用。

完整原始与固定T结果分别见 [recursive](neural/results/recursive/) 和 [fixed settlement](neural/results/recursive_fixed_settlement/)。枚举器本身每输入297,216 MAC，超过部署预算；不冒充免费在线planner。

### 3.2 实际树上的固定策略伴随

已经对全部10,368个请求策略计算真实递归效用对终端U的导数。6,912个共同η实例的flat-tilt权重一致，最大差4.44e-16；权重非负、总质量1，324个预定方向的有限差分最大误差7.17e-11，物理费用账差0。变化η下，拍平到根η或终端η确实会改变权重。

这关闭的是固定策略、概率律、费用及状态下的dV/dU。[算子](recursive_ndu/recursive_adjoint.py) 和 [实际审计协议](recursive_ndu/NEURAL_ADJOINT_PROTOCOL.md)。

### 3.3 H2真实末层参数链已实际通过

同一固定T策略下，seed11的Hepta/ordinary×latest/initial_only、32请求、三个η profile，共12cells与384请求策略，已经把dV/dU链到真实5,200末层参数。独立NumPy/SciPy重建全部73节点，源Torch CPU核验state，且新逐模态loss与冻结double公式核对；原递归NPZ只有U，没有冒称重放了原loss数组。

预定10方向×2步长的7,680请求检查和240均值检查全保留，最大误差分别1.8631e-11/1.3043e-11。保存全部62,400个均值参数导数，科学程序3.926011秒。目标是32个请求各自条件NDU的算术平均，未再套一个跨请求CE。

这仍是固定policy/posterior/coins下的末层子空间，训练步数0、policy重优化0。这一早期末层子空间不能被写成全模型梯度或质量改进；下面3.4节给出后续完成的完整参数链及有限更新。[H2协议](recursive_ndu/H2_HEAD_VJP_PROTOCOL.md)

### 3.4 全参数VJP、有限真实更新与公开重放

已将固定策略递归目标接到实际16,792个注册参数、67个张量：覆盖encoder、fuse、Core、解析first-passage、原mean-reset、first heads、residual drive/delta和共享状态。12个固定profile保存201,504个均值偏导；69个方向、两个步长，52,992个请求及1,656个均值有限差分全部通过。原F64/独立NumPy的latent误差1.33e-15、U误差3.33e-16；最大有限差分误差分别约1.86e-10/1.16e-10。原初值包装器的no_grad保持；新训练包装器明确恢复该链，未改原历史语义。

在固定叶概率、策略、偏好及费用下，终端效用的真实有限变化d满足：grad J(U)·d−eta_max*osc(d)^2/8 <= J(U+d)−J(U) <= grad J(U)·d。这个界不需要额外乘时间深度，也不声称权重目标全局凹。实际36个独立theta+alpha*g候选保留全部alpha=.01/.05/.1，未选择最佳alpha；36个平均下界均正，实际平均DeltaJ为3.25225e-5至4.15357e-4。但1,152个请求—候选中仍有114个请求下降，不能称逐请求或持出改进。均为同一已打开32请求、固定history policy，没有新heldout或多步优化。

公开输入迁移也已实际重放：从d15 Git对象隔离核13个源、6个family、138个成员（80,640,404 B，其中117个数值成员74,038,970 B），重新执行全部12格。四个NPZ中的104个数组、7,876,892个数值连同容器SHA逐字节相同。旧源与其旧hash门未改；公开入口绑定新的manifest。迁移重放不计为新独立实验。相应新结果按原科学身份持续收仓。[递归算子与合同](recursive_ndu/)

## 4. 新的证明与方法论约束

| 已完成内容 | 具体结论 | 没有由此得到的结论 |
|---|---|---|
| [belief误差参考](recursive_ndu/BELIEF_ZH.md) | 有界效用下CE对TV误差的显式界、有限TV球最坏值与误差传播 | 真实learned belief已满足某个TV半径 |
| [信息与计算价值](recursive_ndu/INFORMATION_VALUE_ZH.md) | 固定η下VOI为零的共同最优动作判据，PI/TV/MI上界；变化η分解信息时序重定价；XOR说明零新增Shannon信息仍可有正计算价值 | 自产self-critic自动取得新的外部证据，或上界器免费 |
| [概率校准](recursive_ndu/RISK_CALIBRATION_ZH.md) | CE_eta(log q)在无限制有限分布上的最优q∝p^(1/(1+η))；明确改变reward可恢复proper性 | 原风险训练默认给出校准posterior，或该变换保留原风险目标 |
| [有限状态与预算](recursive_ndu/MODEL_WELLPOSEDNESS_ZH.md) | 用6个实际checkpoint给出全有限输入实数模型的状态界；有限Bellman值存在；最高预算允许eager4步165路径、deferred6步5461路径 | 两步实验已经全预算最优、机器浮点全域认证或无限时稳定 |
| [四路耦合可识别性](recursive_ndu/COUPLING_IDENTIFIABILITY_ZH.md) | Pε四比特族全部1–3阶边缘相同而四路组合最优动作相反；均值/协方差不足；精确有理数证书确认η8的风险排序反转 | 低阶配对数据可以自动恢复任意四路效用，或未知动态joint law已被识别 |

这些证明和有限数值见证是实际完成的研究工作，不能算成神经训练收益、更多独立seed或真实基础模型实验。风险参数变化时，费用、信息时序与概率训练的语义尤其不能在不同公式间混用。

### 4.1 从命中概率进一步到 reset 联合分布

独立冻结的一维参考已证明即时归零后继续演化的 E N=sum_n H(n*b-v)、E V=v+mu*T-b*E N、计数尾界及同均值不同下一段命中率反例。324格与9个Laplace恒等式均独立数值通过，80万条精确等待时间采样路径保留。另一次独立审阅发现旧Laplace表达在负mu、极小折现时分母消去；v2最小符号分支修复后57格90位验证全部通过，旧9次异常和12次超容差有限值保留，原324/9回归无warning。旧源与结果没有被覆盖。

实际6个Hepta checkpoint的168,192个标量状态随后做了局部诊断，观测前后整个forward逐字节相同。即时reset与原区间末reset电位均值的归一化平均绝对差为1.02%–2.10%，最大13.28%；单区间至少两次命中概率最高5.35%。新均值从未反馈到后续模型，不能把这个差异当作实际语义损失或修复收益。[实际状态诊断](renewal/checkpoint/RESULTS_ZH.md)

新的带符号计数与终值CE保留N,V依赖：C_eta^mu(rN+qV)=q(v+mu*T)−eta*q²*sigma²*T/2+C_eta^(mu−eta*q*sigma²)((r−q*b)N)。576个90位计数对照、48个原漂移最大值/终点双重积分全过，最大差分别4.99e-12/4.08e-12。非线性continuation在最细网格的一步/分步差3.68e-15，均值代入低0.01524。这是冻结系数/固定eta的精确风险特例，截断界没有向外舍入，半群积分只有声明网格的数值收敛证据。[推导](renewal/SIGNED_JOINT_NDU_ZH.md) · [实际结果](renewal/RISK_RESULTS_ZH.md)

law/eta的全导数也已独立90位检查。概率随参数变化必须加入概率律导数；把已学习belief或风险偏好也当作可自由提高分数的参数，会改变问题。固定law的终端效用凹性不意味着神经权重目标凹，也不保证一般混合控制能在多项式时间全局求解。[控制结构](recursive_ndu/CONTROL_LANDSCAPE_ZH.md) · [law梯度](recursive_ndu/LAW_GRADIENT_ZH.md)

### 4.2 固定 gap 的联合 law：一般下游训练接口已实际验证

新状态使用`(N,U=b−V)`的固定支持，并在重建电压时保留`D_b V=1`。这解决了原固定电压 barrier score 在阈值处的发散问题；对采样出的floor直接求导仍会漏掉概率律变化。源码、证明、两项数值极值修订在首科学前冻结，v1未执行，原身份和字节均保留。

v2在恢复后的本地一线程参考环境一次完成：600个90位score差分、48个线性效用八梯度格点、6个非线性效用格点、196,608个联合状态样本与9组Monte Carlo梯度检查全部通过；最大score、线性和非线性梯度误差分别5.46e−12、3.12e−12、2.87e−9。科学2.98756秒，RSS96,595,968B，实际512MiB地址空间和180/181秒CPU、200秒外层限制，warnings/failures为0。原6个科学文件13,314,913B及manifest、preflight和监督回执已按原SHA保存入本次Git提交，没有重新采样。

这是冻结系数随机算子的下游接口及有限数值/统计验证；不是媒体训练收益、严格积分/F64包围或全模型全局最优。早前八参数joint VJP的原件现也已按原SHA完整补交；二者仍是独立科学对象，不相互替代。[完整结果与边界](renewal/RESET_GAP_RESULTS_ZH.md) · [证明](renewal/RESET_GAP_TRAINING_ZH.md) · [原始数据](renewal/reset_gap_results/actual_v2/)

固定gap的原保存数组也完成独立long double重放（实际平台`nmant=63`）：6个manifest原件、8个源绑定、196,608个既有draw及9组梯度/协方差/SE/ESS全核；没有生产sampler/estimator导入或新抽样。独立score最大差8.2261e−15、梯度最大差3.9437e−15，原统计判据一致。这不增加Monte Carlo独立trial数，也不是严格概率界。[原独审源码与回执](renewal/reset_gap_results/audit/)

### 4.3 Fisher 扰动证书与有条件物理量化界

固定 gap 端点 law 已建立 Fisher/Hellinger/TV 路径扰动定理、时间尺度零方向，以及精确 drift 信息量 `I_mu,mu=t/sigma²`。原196,608条样本仅作一次描述性后处理，保存三组完整5×5经验矩阵、逐元素标准误及全部带符号特征值；没有把经验最大特征值当作统一上界，没有新增抽样或模型执行。

后续补充使用 Brownian 路径包络和精确 Fraction，在明确的紧凸物理域上得到 `B_K=136216256131/777924`。如果比较的两组五维物理参数及连线均在该域，每坐标误差至多 `2^-25`，则总变差有严格实数上界 `TV<=13942833/10^12=1.3942833e-5`。sqrt 上包络使用整数/有理数比较，未用浮点显示数冒充严格证书。

这关闭的是该紧域上的解析概率律敏感性上界。真实 encoder 的 feature 误差仍需经过参数 map 证明为五个物理坐标的误差；clipping、权重量化、F64/GPU/HIA 实现误差和语义 reward 范围尚无该合同，不能直接宣称端到端输出误差或质量保证。原主稿及未执行代数初稿也按原字节保留。[主推导与数据](neural/gap_law_fisher/) · [构造性统一包络](neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md)

## 5. 当前继续推进的实验与真实模型接口

**实际四输出生成器修复（已完成）。** 六个base、三臂、18条实际轨迹已经完成，112个原科学成员正常COLLECTED并交付到Git，独立数值重放完成。实际train/select/IID/OOD为990101/990202/990303/990404，4096/1024/1024/1024请求；全部选择epoch20。标准请求 `ndu-generator-repair-20261214-v1` 沿原身份回收，未因传输失败重复科学执行。共同正确与OOD缺口见2.7节；下一方法改进不得事后更换本轮指标、阈值或选择规则。

**冻结reset law梯度（已完成，原件完整交付）。** 五物理参数count VJP的80格、800个90位差分已完整入仓。之后联合N,V风险的8参数VJP一次完成96个count reward/eta格、48个联合格、1,152个90位导数比较，最大误差7.644321094907586e-12；另有128个原漂移联合密度积分导数比较，最大误差2.0589945637361495e-8。真实CPU科学9.58684911893215秒，无新模型训练。四个raw文件及source preflight现已从原ROG路径完整只读取回，24块analysis绑定同一文件version，并核全部原SHA及Git对象后正常补交。没有重跑旧科学。[冻结协议](renewal/JOINT_VJP_PROTOCOL.md) · [当前交付范围](renewal/joint_vjp_results/README.md)

**最终才解码。** 原Kaggle lazy身份仍单独reconcile，未知身份不重复execute。代码/审计合同存在，仍不报GPU结果。[协议](neural/lazy_decoder/PROTOCOL.md)

**实际公开MUNI权重。** 原384个fixture游标测试与128次HIA准入仍作为历史基线。之后正常ROG下载公开固定revision的1,315,848,919字节checkpoint，完整SHA核对成功；两次有界下载失败及正常Range续传成功均保留，不把续传当新科学trial。CPU/mmap清点692个有限float32张量、328,901,888个元素；这里的文本adapter不等于完整Gemma基座。

实际预训练组件已执行四个冻结游标配置（三个encoder mean context下Euler25及image context下Heun7），251个选定张量、243,085,824参数全部严格绑定且前后不变；原上游与游标最终输出逐字节相同，各176次网络batch调用。164次HIA准入里82拒绝、82准入，拒绝前未执行对应网络。独立保存数组审计复核42个数组、82步轨迹和全部账本；首版审计对CFG无条件支路的context层重数写错，失败及依上游修正的成功均保留。

上述是真实预训练权重与数值执行，输入仍是合成feature，既没有自然媒体质量结论，也没有完整文本/音视频renderer或视频模块。下一步按官方精确CLIP ViT-L/14、原mean/std及自然图像输入设计最小feature reconstruction/retrieval合同；cache未确认时不推定存在或缺失，不以同宽encoder替代。新科学训练继续优先Colab/Kaggle。大checkpoint合同不支持时不改云32MiB限制。[真实backbone接口](real_backbone/)

**自然媒体独立审计准备（未执行质量重放）。** 2026-12-15接续时，独立NumPy指标与调用账本审计器已冻结，六组纯定义fixtures通过；没有读取自然输出或新增神经执行。既有CLIP续传作业1a2764ec7c9-10ced-1af13仍等待权威回执，MCP读取超时不能当作失败、缺失或已完成。候选runner的两项记录增强未应用；若旧作业已经执行，将保留其原结果并用独立证据核查，不为补flag重复forward。[恢复与审计合同](real_backbone/muni_natural_quality/audit/RECOVERY_CONTRACT.md)

**独立全产物审计driver（draft）。** 已冻结完整保存数组的非神经重放driver：先拒绝不完整manifest/result，再检查8图预处理、6组噪声及RNG终态、36plans、5baselines、120paired arrays、30summaries、执行账本和原权重hash。发布者独立核Git/SHA256并解析AST；尚缺权威`quality_metrics.py`字段映射、完整源身份及原科学回执，因此driver没有执行、没有宣称自然质量审计完成。候选runner v2仅保存在`audit/candidates/`，未替换ROG原runner。[准备状态](real_backbone/muni_natural_quality/audit/DRIVER_PREPARATION.md)

**可见目标的支配边界（数学结论）。** 在原始目标feature可直接作为合法输出、目标raw范数为正、实数质量分量单调且额外计算成本非负的条件下，identity return逐项支配自然feature自重建生成；正价格与正额外费用时严格占优。因此该pilot可检查预训练组件是否保留输入identity，不能证明正预算NDU生成最优。零范数按原协议记undefined/失败，F64近并列仍需独审；未用尚无的自然forward确认假设。[支配证明与任务设计边界](real_backbone/muni_natural_quality/audit/ACCESSIBLE_TARGET_DOMINANCE.md)

## 6. HIA 的实际位置

HIA已经在严格限定的整数/bool动作选择和查询预算核上完成直接机器码、真实native replay；其中四参数query guard取得限定Core/x86/ELF模型的全输入精化证明。该证明不自动升级另一个11参数signed selector，更不覆盖整个张量训练系统。

合理的近期接合是可复核状态/预算接口、合法动作筛选、固定点选择、未来经单独验证的CE/伴随/线性求解算子。当前发现接口能返回安装manifest，但本轮backend/language/validation详情读取超时；本次没有新增HIA编译或adoption。[本轮发现范围](neural/v2/runtime/hia_current_discovery_scope.json)

HIA是否能带来端到端优势仍须由相应tensor/GPU、内存、数值、反向及计时证据说明。语言不能补足丢失的语义信息，也不能将有条件有限最优解变成未知大模型的全局训练算法。

## 7. 距离原目标仍开放的验收

| Blocker | 当前状态 | 继续关闭所需证据 |
|---|---|---|
| 原始输入→充分任务状态 | 解析字典约99%；raw/z探针已实跑与独立复算，latent读出及OOD明显不足 | 真实输入的条件信息保留、概率校准与持出决策质量 |
| 多输出共同语义 | 三臂初始全参数训练后Hepta IID共同正确8.203125%、ordinary8.072917%；全部OOD仍0 | 共同正确、时序/实体一致性及独立真实媒体评价 |
| 递归价值计算 | 已闭合本有限H2参考及固定T修正 | 未知/学习转移下的误差与部署代价 |
| NDU→真实权重更新 | 全16,792参数VJP及36个有限端点更新通过；仍仅已开32请求 | 新数据上完整固定目标训练、持出语义与OOD改进 |
| 动态控制净收益 | v2 IID改善；OOD、普适优势开放 | 独立训练seed与任务，STOP及强fixed同报，完整费用 |
| 执行优化 | critic代数折叠已实测；lazy待结果 | 同输出/同轨迹、各策略共同优化、同步耗时/显存 |
| 全预算最优性 | 已清点完整动作范围；旧协议明确H2 | 更大范围的准确参照或可验证误差界，计入求解成本 |
| reset随机过程与均值状态 | 冻结count五物理VJP已入仓、联合八参数VJP已实算；固定gap联合score/采样/下游梯度已实际验证并完整入仓，Core桥给出条件 | 自适应/双障碍/相关噪声的完整分布与梯度，训练收益 |
| Hepta特异优势 | 未建立 | 强普通core、相同参数/资源与多任务消融 |
| HIA全模型训练/推理 | 原生核已接入真实MUNI预训练feature组件准入；tensor/完整媒体开放 | 对应真实算子与模型的编译、数值、反向和执行收益 |
| 云任务生命周期 | 大部分实际结果已收回；个别reconciliation/cleanup开放 | 原身份正常inspect/collect/release或权威retirement证据 |

原combined-v2的32MiB归档失败已保留，后续transport replay完整回收且身份不算新试验；原身份被权威inspect标记retired/remote-absent。recursive/specialization原身份在16:56:18 UTC经正常inspect取得assignment_count=0、RETIRED_REMOTE_ABSENT证据，历史输出保留，没有远端修改，也没有冒称此前release callback成功。Colab正常evaluate重新显示三个候选ready且assignment为0；Kaggle lazy未知身份仍单独保留，不得重放。

当前推进顺序由这些证据决定：先把语义生成、真实参数导数和可执行费用打通，再扩大任务/时域；不以长时间空跑、更多同分布噪声或不断换代理分数来宣称接近基础模型。


## 发布状态

恢复时独立读回的完整研究头为7926896ab2d42d2070abda1d01a15ce7090387d6（第二十四批），[PR 8570](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8570)保持draft。本次第二十五批以该提交为父，使用正常fast-forward及expected-head核验发布已冻结joint/Core小文件，原149个文件保持。第一轮大包push失败与后续成功入ref分别记账，不重写历史，不重跑科学。

第二十五批的确切文件范围和未交付原件见 [出版收据](neural/v2/runtime/receipts/batch25_partial_publication.json)。原始1.55MB联合逐格分析、summary、partial、manifest与preflight仍在ROG待恢复读取；本次不冒称已完整入仓。研究继续推进，没有改写主线或合并未经验证的结论。

随后第二十六批只追加自然媒体独立审计的准备源码、定义fixture收据与恢复合同；这不构成自然媒体科学完成。原joint五项交付缺口和本轮格式门仍按上述状态保留，待原ROG身份与原件恢复。

第二十七批补入固定主线b71增量审计、Actions短数学后备的只读调查、自然feature支配论证、未应用的runner候选v2及未执行的全产物审计driver草稿。没有创建或dispatch Actions工作流；本地执行面恢复后继续原短参考路线，投影CPU语义预检的短CI仍仅为准备选项。ROG host_health仍返回MCP timeout，原joint五项原件与格式门仍开放。

第二十八批完整保全固定gap v2原始结果、源码/证明/协议、监督/preflight及未执行v1源码lineage；本次通过Git API逐原件字节构造对象，原3个NPZ未重采样。此包与早前仍待ROG补交的joint八参数结果明确分开。

第二十九批追加固定gap保存draw的独审原件，并将已审定的投影干预源与CPU工程合同收回研究分支。可执行workflow只存在于明确的专用无PR分支；研究分支不新增该workflow。CPU目标run身份保持唯一，结果尚未取得，不以queued冒充执行。

第三十批保存 Fisher 主推导、全部描述性矩阵与精确有理数包络、源绑定及旧版 lineage。CPU 工程预检唯一 run `49482031585` 在 2026-12-15 07:07 UTC 仍为 queued，未观察到执行或结果，没有自动重试。H 同一只读原件读取操作的精确请求重试返回 MCP Internal error，未取得 operation_id；旧 ROG 科学和自然质量状态仍未知。本批没有新科学调度，原 joint 原件与当前 `just fmt` 门仍待恢复。Torch 接口尚在静态准备，未混入既有冻结 CPU workflow。

第三十一批闭合早前八参数 joint VJP 的五项原件交付缺口：1,553,572B analysis、summary、partial、manifest与原7源preflight均已按未修改字节入ref。恢复接续再次权威核验原job succeeded/exit0/durable；传输短断没有触发科学重跑。此前部分交付README保留原版，当前README逐件给出完整原hash。原 `just fmt` 门、投影T4资源准入、自然CLIP身份与其他云生命周期仍按各自实际证据推进。
