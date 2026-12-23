# Encoder、联合生成过程与全局 NDU：当前研究状态 V5.3

更新日期：2026-12-22（America/New_York）。本页集中报告实际结果、推导条件和正在执行的工作；[总报告](OUTPUT_PORTFOLIO_AUDIT_ZH.md)保留历史协议、负结果和原始证据。

## 1. 结论与实现对象

这个方向在数学建模和可执行结构上可行：encoder 初始化联合生成状态，HeptaNeuron 动力学推进状态，策略在同一个全局 NDU 下选择生成、精修、获取反馈、提交与停止。Merton 提供随机控制和资源配置结构；联合质量、同步、不可逆提交及实际成本由生成任务自身定义。

新闭合的环节包括原仿射 NDU 加偏好形成的完整有限程序梯度、共享图像反事实计算的数值资格与三次实际训练，以及有明确假设的一般递归策略改进推导。共享训练少用约13.0066%的所计前向MAC，但同预算质量仍低于旧IID主对照。主要缺口是训练收益、完整真实骨干及自然四模态评价、生产消费者和最终采用。

生成规律、偏好形成、控制策略和价值近似分别建模。提高可改变的内部偏好效用，不保证固定外部任务质量提高；所有训练须同时保留固定外部质量和成本。NDU提供目标与控制结构，语义能力仍须由数据、生成模型及训练过程建立。

## 2. 原始 NDU 与一般递归控制

固定原模型采用共同终点T=2、三条生成路线、真实HCSN状态和内容反馈，以及受控偏好形成。仿射driver包含折扣、物理费用和形成费用；内部终端效用、固定等权外部质量G及扣同费用回报分别记录。[原仿射实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d66676eb5f533825e0225a8fcf4ea39f3bf45d77/research/ndu_completion_20261219/affine_formation_portfolio_20261222)

NDU仓固定main b01d868a33c232981bac6a239258ae0561780a30的OR主文采用仿射driver；Neural Foundations主文已包含对续值非线性的递归目标。仿射是目前已实现的子族。[OR主文](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/main.tex)；[一般递归主文](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/papers/Neural_foundations__ECTA_/source/ECTA.tex)

新的策略改进推导适用于dS=b_a dt+Σ_a dW和标量BSDE dY=−g(t,S,a,Y,Z)dt+Z·dW。基准价值V^F的Hamiltonian必须使用候选动作自己的Z=Σ_aᵀ∇V^F。光滑、可解、导数有界和鞅可积等条件下，策略价值差等于候选路径上带正权的Hamiltonian residual积分期望；一般g_Z引入相应测度变换，仿射情形恢复物理测度下的折扣积分。

统一Hamiltonian误差≤ε时，估计优势≥2ε才保证该条件下的非下降。整数floor打分另计一格取整余量、共同尺度和溢出处理。HIA执行已给分数与阈值，真实ε必须另有依据。V1曾写反误差预算不等式，V2已修正并保留独立复核；真实大模型满足这些假设尚待验证。[推导V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24f1d2316eb56229dbd110c919fc7a0d7a86a6e4/research/ndu_completion_20261219/recursive_control_20261222/RECURSIVE_CONTROL_ZH.md)；[复核与修正](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/551ab23f9829f234e3e86770f531b476af03572b/research/ndu_completion_20261219/recursive_control_20261222/review_v2)

## 3. 原仿射形成控制：876项差分实际通过

| 项目 | 实际结果 |
|---|---:|
| 参数与状态 | 131参数、5输入坐标、u0，3个固定案例 |
| 坐标 / 物理初态方向差分 | 822 / 54，共876 |
| 最大绝对差 | 5.0265834285642924e−11 |
| 完整前向 / HCSN body步 / reverse | 1,761 / 5,283 / 9 |
| 优化更新 | 0 |
| 科学窗口 | 20.530911877秒 |

运行真实退出0；原参数、输入与源码首末身份一致，Popen.wait、ECHILD及35件原件分别保存。三个案例内部价值约0.68404、0.68565、0.68473，属于固定程序观察。两个输出是标量资格对象。[实际结果与全部差分](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4334f112020b7a75944df2f65aeb9f89c867a5f3/research/ndu_completion_20261219/affine_formation_portfolio_20261222/results)

旧actor只直接读取六维神经特征，同x/物理初态下不能直接区分正负u0。新适配器增加三个偏好系数，logits=Wf+b+v·u0；grad_v=u0·logits_bar，原u0 cotangent增加vᵀlogits_bar。零v保持旧前向，同时新参数梯度一般非零。新894差分方案、同初始化两臂训练及全部资格源码已经发布；执行绑定也已完成真实远端读回，新资格已实际通过，接续六fit配对训练。[134参数源码和资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/434de42c590092439881b25943cf6370f59c5c9d/research/ndu_completion_20261219/direct_preference_conditioning_20261222)；[执行绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf4632c59f0a8f9fb1daf5990f4d062f6b3e72c9/research/ndu_completion_20261219/direct_preference_conditioning_20261222/execution/EXECUTION_FREEZE.json)

新134参数资格实际完成840坐标与54初态方向比较，共894；1,799 forward、6 reverse、5,397 body步，3个零v保存面对照及alias/common-shift检查全部通过，0旧模型重跑、0优化更新。外部H与真实Popen.wait均退出0，日志完整且最终ECHILD为空；科学窗口22.5633321988862秒。三路线softmax只在root计算一次，续步补齐缺失输出预先规定，五个formation control才读取各自当时的u。134参数修复初始偏好的直接可见性；中间状态重新选择生成、精修与停止，需要后续独立的可完成菜单和Bellman实现。

## 4. 图像信用分配与共享计算：成本下降，主质量缺口仍在

原训练中错误文本会令联合图像质量项归零。正确文本条件展开保留原联合奖励，计算相应后续actor和图像分支；三次非共享训练共1,800更新、230,400路径。22参数张量全部改变，四个image refiner每步均有非零梯度。[非共享完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7888179e0e8bf0bb073068755033f6352080acde/research/ndu_portfolio_risk_20261221/image_credit_training_results_20261222)

按同一更新内的输入行共享正确文本对应的图像计算，保留live梯度及各prefix独立actor后，额外反事实成本从5216N变为288N+4928M。N是prefix数，M是输入行并集大小，缓存不跨Adam更新。[共享推导与实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e9563d0836b2fa3b7b4861a732edb43bcb48b10a/research/ndu_portfolio_risk_20261221/image_credit_shared_20261222)

资格实际18对案例、396组张量梯度、184组前向数组、43,552检查全部通过；最大前向/梯度绝对差2.220446049250313e−16，75条非零末位差异记录保留。该固定集合的额外反事实MAC少53.2189%，计入全部前向与critic少15.7787%，均不是墙钟提速结论。[资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91f1af24b1f503ff2dd878a3d355aa03231d777a/research/ndu_portfolio_risk_20261221/image_credit_shared_results_20261222)

后继唯一共享三fit已真实退出0，共1,800更新、230,400路径，22参数均改变、四个image张量各600步非零。源、原始初态、Adam、RNG、三seed和600更新均预先固定；旧基线与旧资格未重跑。

| seed | 非共享 / 共享预算内闭合步 | 非共享 CE5−旧IID | 共享 CE5−旧IID | 共享600更新 CE5−旧IID |
|---|---:|---:|---:|---:|
| 7103 | 416 / 480 | −0.01357050714892416 | −0.005792097577424271 | −0.001743928806567263 |
| 8207 | 420 / 482 | −0.01121606278433851 | −0.004400875747434974 | +0.0014430626389474455 |
| 9301 | 419 / 484 | −0.00791133616704498 | −0.005438358673976018 | −0.00016150763929623224 |

前三列采用原IID600的固定前向预算上限，报告其内最后闭合更新前缀；跨预算的首个前向已经付出并单列，不把它隐藏为免费检查。所有fit仍完整运行600步，主端点不等于一次到预算即停的真实墙钟实验。共享方案缩小三个质量差距，但相对旧IID主门仍3/3负；同600更新仍一正两负。

新训练实际前向1,110,801,280MAC，较非共享1,276,879,808少166,078,528（约13.0066%）。各fit的N/M和旧对应fit相同；8207有7步离散叶、2步最终token不同，各fit全部22个最终参数哈希均不同。最大终点指标漂移约1.69e−5，不能称600步浮点逐位等价。新循环约8.974679/8.971078/8.870639秒，旧参考并非同场性能对照，没有建立墙钟加速。

六次完整树诊断另付3,984,359,424MAC，合计前向5,095,160,704MAC；保存费用另列，反向MAC尚未测定。全部仍使用原512训练输入，没有新holdout。原midpoint_q_integrand合同保留；共享改写没有消除有限格点抽样偏差。[共享三fit完整结果及账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a14ceb11c2f26cedbab6d503b296e04e88a1a0e3/research/ndu_portfolio_risk_20261221/image_credit_shared_training_results_20261222)

## 5. 主线与关联 NDU 仓的真实任务结果

主线已刷新到17568f4011b1947a3731dbc764689244b6ef0ac5，相对前次e5514004…新增2提交、150个变更路径。本次按路径分类并读取8份主要说明、容量/构造与HIA理论及五seed head-refit完整组合结果；该增量阅读不等于重新执行或逐行证明全部150项。以下主线结果来自其他作者保留的原件，没有计入本分支新运行；五种子共用128训练/256已曝光开发样本。

| 主线比较 | 开发平均准确率 | 解释 |
|---|---:|---|
| HCSN最后6维 | 51.796875% | 70参数head |
| HCSN历史48维 | 81.328125% | 490参数head |
| reservoir历史48维 | 86.171875% | 同维度/head主要对照 |
| raw-flat40 | 85.546875% | 同一固定数据基线 |

同48维/head490，HCSN−reservoir平均−4.84375个百分点，五对均负；6→48维的提升同时改变head容量。第一seed使用Colab旧collector，其余ROG新collector，时间窗口不能混算。五初始化也不是五个独立数据集。[主线五种子审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/tools/hcsn/fixed_upper_history_probe_20261222/results/AUDIT_FIVE_SEEDS_MIXED_V2_V3_FINAL.json)

另一两状态相位ODE的五种子joint Adam平均31.71875%，冻结特征head拟合38.4375%，reservoir60.9375%。相位ODE不同于原概率/first-passage/reset-queue HCSN；几何、局部RK4差分及周期结果没有替代任务收益。[相位pilot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/tools/hcsn/fixed_upper_phase_pilot_20261222/results/AUDIT_FIVE_PHASE_SEEDS_FINAL_ROG.json)

新增的固定joint body输出头重拟合已完成全部五seed，平均准确率38.59375%，相对原joint增加6.875个百分点；平均开发CE却增加0.042720477680382805。相对原始body的冻结CE端点，准确率仅增0.15625个百分点、CE增加0.3550327544231154。五个fit CE都改善，但表示与泛化问题仍在；seed47的不利CE完整保留。新head优化平均2.885712毫秒只覆盖已给定特征的小矩阵问题，之前的body学习与特征费用仍须计入。原1,908项审核的一项低精度残差比较失败保留，7项高精度补核只解决该差异，没有重拟合。[五seed原件组合核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_head_refit_20261222/results/COMBINED_VERIFICATION_FIVE_HEAD_REFIT_SEEDS.json)

移动边界网络采用(x,v,b)状态、margin/Risk消息和共享旧状态时钟；两层对第八个输入需要真实第九步flush。局部有限算法VJP正确与连续模型梯度已分开验证：接点处梯度误差可不随步数单调下降。静态容量证明则在非零drive增益下把实际算子嵌入经典连续sigmoid逼近族，并能对n个已知锚点显式构造n−1个单元；参考构造的完整成本为O(n²d+nq+n log n)，宽度和权重代价保留。它们给出了可实施的状态和编辑子结构，真实未曝光任务收益仍须验证。[移动网络及flush](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_network_20261222)；[接点细化](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_contacts_20261222)；[静态容量和显式构造](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_capacity_20261222)

NDU最新权重编辑对照中，同质量且至少10%提速的门，相对原始BP为4/12，相对同先验且允许提前停止的BP控制器为0/12；8/12编辑路径支付BP尝试。它支持有条件的方法选择，没有建立普遍取代BP的结论。48个立方递归控制案例是有限程序检查，不是神经训练。[关联研究整合](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/research/ndu_weight_rl_20261214/NDU_RESEARCH_SYNTHESIS_20261222_BE15_ZH.md)

## 6. 完整骨干与 Colab：R5失败位置已具体化

固定Omni全checkpoint路线继续通过HeptaRuntime Colab执行。R5实际验证官方Torch及34个额外官方wheel的内容/RECORD，通过原生版本预检和25个必需模块导入，随后在FunASR链因缺少rapidfuzz退出1；进程已停止，正常release实际完成。[R5失败原件与完整版本计划](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9d98fa8996b74d704c1448da410ba65d056798a4/research/ndu_completion_20261219/omni_full_checkpoint_r5_results_20261222)

实际NVJitlink13.5.79符合官方≥13.0.88且<14范围。25项离线版本回归通过不代表完整模型ABI或推理通过。原始摘要actual_requests/backbone_forwards是null，保持null；明确记录的pre-ready神经前向、优化和文本完成为0。

R6同时处理rapidfuzz、six及完整required-path依赖表，先以固定官方packaging解析器验证依赖和版本，再下载大运行库。全部29件源码、执行和回归文件已发布并逐件回读；27个离线回归已实际退出0，10接受/17拒绝，独立child wait0、完整日志和ECHILD确认，0模型/GPU调用。它检查依赖元数据语义，后续仍须真实native/ABI与全模型通过；原3600秒provider总预算保留。FunASR所选16项required-path依赖递归检查与其余11项仅记录的声明明确分开，没有声称完整FunASR发行包健康。[R6固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/434de42c590092439881b25943cf6370f59c5c9d/research/ndu_completion_20261219/omni_full_checkpoint_text_r6_20261222)；[27回归及真实退出收集入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/434de42c590092439881b25943cf6370f59c5c9d/research/ndu_completion_20261219/omni_full_checkpoint_r6_regression_20261222)

R1/R2已失败并释放；R3的release尝试曾实际退出2，该历史项仍保留；R4因过严NVJitlink约束失败并释放，R5修正官方范围后推进到新依赖位置。后来没有分配的观察不能改写R3当时的release结果。

完整4分片SHA、1,260键装载、固定四文本请求、真实音频/图像/视频及同步完成仍待实际完成。小型CPU资格使用已有ROG固定环境，模型计算优先Colab/Kaggle；Omni本身不自动提供本任务要求的视频闭环。

## 7. HIA与生产集成

旧HIA门控512个真实native案例已经与参考一致，原生调用时间含FFI。更早75-worker完整路径相对guarded NumPy快10.1231%，相对direct F64慢16.5656%、相对static T慢44.9784%；没有全模型加速结论。[固定HIA证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5e966dd014d1d1043dd83d88a930e36f9f1370e2/research/ndu_completion_20261219)

新value selector已有40个SSA操作、6个ABI参数、720固定参考例，按工具上限分成2×360。第一workload原operation处于HIA_OPERATION_UNKNOWN，原host/job目录读取失败，同key重观测仍未定；后继context/verify/emit/evaluate/adopt均未执行。没有换key、host或把未知写成通过。[新选择器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e8a19f976d007ce65cb97e972e9f34f0300e6f93/research/ndu_completion_20261219)

主仓新增Q30边界核是真实HIA原生子算子：402个冻结案例及7×4096=28,672次原生回送调用，与整数参考逐次一致。互补系数确保中间量≤2^60+2^29<2^63及输出盒不变；一般单步舍入误差≤2^−31，状态、目标与系数量化另计。最小非零松弛系数的累计浮点比较差约1.82e−6，仍在其已给递推界内，不能推为零松弛极限一致准确。其独立ELF lowering核验因Safe Core不支持int.mul.checked返回unsupported；原记录保留，没有被有限测试替代。[原生Q30结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/hia_q30_boundary_20261222)

HIA适合已定义的状态、完成菜单、预算、可靠打分门槛和成熟算子。Q30实证增加了边界更新这个可用内核，完整x/v浮点场和伴随尚未原生化。当前具体backend的整数/布尔接口不能直接承接完整NumPy/SciPy HCSN、浮点生成器或GPU训练；语言整体能力、具体backend与实测性能分别评价。该主仓原生作业也不恢复本分支未知selector作业的状态。

旧生产336PASS/6skip仅对原固定代码有效。invocation/freshness后继两次ROG取消143、两次desktop取消−15均未完成原测试，调用原因未知。PR#8660保持开放，源码持续推送；尚未取得本次最终head全部required checks的完成结果。[既有门禁记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35b6ecf421e0f30021ce2db58fdf4eff24345486/research/ndu_completion_20261219/invocation_freshness_validation_20261222)

## 8. 正在闭合的剩余项

| 阻碍 | 当前推进及完成依据 |
|---|---|
| 同预算训练质量 | 分析已完成共享三fit的剩余负差，完善估计器/策略和信用分配；保留全部成本与失败 |
| 偏好与路由直接连接 | 134参数适配器、新894差分、同初始化两臂训练；内部J、固定G和扣费回报并列 |
| 一般递归NDU落地 | 策略改进推导已复核；继续连接真实生成转移、driver、伴随与可检验误差界 |
| 完整真实骨干 | R6依赖闭包后执行原全分片/ABI/文本合同，再接音频、图片、视频和同步完成 |
| 全费用与HIA采用 | 恢复原未知operation，取得实际native验证及采用/回滚；覆盖规划、验证、codec、提交、云资源 |
| 生产门禁 | 完成原invocation/freshness与当前required checks，不能继承旧PASS |
| 未曝光自然任务评价 | 固定新任务、评价单位、联合质量/尾部风险；原512训练和256开发均不冒称新holdout |

## 9. 持久化和执行事实

新代码与结果按小提交自动推送，逐文件全文/Git blob回读；旧完成实验复用原件。Library仍报HTTP400 library_storage_limit_exceeded，新交付以固定Git提交与ROG原件为准。

一次本地ENOSPC已实际记录。只清理总99,929,402B的两件压缩重复文件，删除前确认其完整字节仍在保留外层归档成员；源码、原始结果和dirty checkout未改。失败写入留下的空发布收据已补写并回读，未重跑科学实验。

工作持续推进证明、源码、实际实验和负结果分析；未创建每小时续研任务，未将空跑时长当作研究。尚未宣称全目标闭合或已经达到20小时实际持续运行。
