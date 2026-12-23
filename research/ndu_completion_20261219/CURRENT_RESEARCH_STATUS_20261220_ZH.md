# Encoder、联合生成过程与全局 NDU：当前研究状态 V5.2

更新日期：2026-12-22（America/New_York）。本页将实际结果、数学范围和仍在推进的工作集中列出；完整历史、旧负结果与原始证据保留在[总报告](OUTPUT_PORTFOLIO_AUDIT_ZH.md)。

## 1. 当前判断

以 encoder 初始化联合生成状态，以 HeptaNeuron 的真实状态动力学推进输出，再由同一个全局 NDU 选择生成、精修、继续或停止，在思想和可计算建模上可行。本轮已把固定 H 的实际三细胞 HCSN 解析伴随连接到有预算、有输出反馈的动态组合，并通过完整坐标数值资格。真实自然四模态训练和生产闭环尚未完成。

Merton 类比提供状态、资源、行动、终端条件和动态规划结构。输出内容不是可线性加总的金融资产；实际动作菜单、相关生成核、完成与同步条件、不可逆提交和真实费用必须进入模型。原仿射 NDU、终端 entropic CE 和一般递归 driver 各保留自己的身份。

## 2. 最新主线和本分支

本次最新主线只读核对固定为 `23e0dfc0007d8579609af6abdda0094b18ec610e`。它比 `ccaabb0d4453510bca6dafca8fc5385127727dab` 向前3个提交、21个路径，均位于 research/tools 的 HCSN 范围；没有 codex-rs 改动，本次桥接绑定的四份 HCSN 源也未变化。[固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/ccaabb0d4453510bca6dafca8fc5385127727dab...23e0dfc0007d8579609af6abdda0094b18ec610e)

这3个提交新增五种子真实任务方案、概率网络稳定性条件和局部谱诊断。默认参数未通过极保守的全局充分条件；8个已报告局部数值例的切空间谱半径约0.955，且存在暂态放大。它们属于另一作者的主线记录阅读，未并入本分支执行次数。[主线稳定性结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/23e0dfc0007d8579609af6abdda0094b18ec610e/tools/hcsn/fixed_upper_stability_20261222/README.md)

主线五种子 pilot 已有固定协议与源，所读 README 没有完整真实训练结果；不能由发布协议推定已完成25个臂。[主线 pilot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/23e0dfc0007d8579609af6abdda0094b18ec610e/tools/hcsn/fixed_upper_pilot_20261222/README.md)

PR #8660 仍为 open，结果持续推送到 research/ndu-completion-control-20261219-ec2b。PR 的旧 base.sha 是比较基准快照，不能当作实时 main。没有根据它做逆向恢复、覆盖主线或合并 HIA 分支。

## 3. 本轮新增实际结果

|工作|实际范围|结论|
|---|---|---|
|HCSN→动态组合|107参数＋5编码坐标，3个β，共336梯度比较|全部通过，最大绝对误差2.2676285401493682e−11；零优化更新|
|分层完成策略|32配置、806联合原子、360 masks、3,060 score坐标|6,494项检查通过；后验配额、完整score与最后一步完成责任已逐项核对|
|配额抽样与完成|63配置、963 masks、5,175梯度坐标|7,188数值比较通过；189固定uniform路径、64完成链、16拒绝及3反例另列|
|半马尔可夫风险前沿|120案例、1,752检查|实际退出0；模型时钟、风险承诺和有限策略范围单独记录|
|OCE相关抽样训练|新种子7103/8207/9301，9 fits、5,400更新、691,200路径|LHS相对IID零baseline的CE5两负一正；三对训练循环均更慢|

这些运行与历史选中路径9 fits属于不同固定协议，不合并为同一批训练或独立测试样本。[HCSN原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ed6416ae14191ab14c100bff5dfc03af2fc02b54/research/ndu_completion_20261219/hcsn_dynamic_portfolio_results_20261222)；[分层完成](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47ffc24c49ff4c908c7d19455f476b664dda28d7/research/ndu_completion_20261219/hierarchical_completion_results_20261222)；[配额资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ef8a64d8d5c0581875bbeffba9302d1eb0c5a26/research/ndu_completion_20261219/cardinality_policy_20261222)；[半马尔可夫](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e5ce4fff82e8e77c7f09bd1c808447b6cea82a20/research/ndu_completion_20261219/semi_markov_risk_frontier_20261222)。

### HCSN 接线究竟验证了什么

第一步 HCSN 同时产生真实神经状态与 Call/Risk 特征，策略选择联合生成或先后生成两个输出；后续输入真实依赖先前输出、行动和剩余预算。完整反传包括路径收益导数、策略概率导数、跨步状态伴随和内容反馈。上游72参数、策略21参数、读出14参数均核对，没有把概率风险倾斜权重当物理抽样律。

β=0、1、5 的价值分别为0.8841655992774968、0.8840939210675324、0.8838107916032507。实际225次完整有限分布前向、675个 HCSN 单步、12,150次标量逆解；科学窗口2.390839467秒、外层2.711665193秒。差分前向和基准反向工作量不同，不能将时间相除称训练提速。

两个输出是标量资格对象，五维编码是固定测试输入。没有加载自然文字、声音、图片或视频 decoder；一般递归 NDU 仍须原 driver 与对应伴随。[实现、推导及固定协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fd40f1606d677345e0d249c08fb425fa67e44ba7/research/ndu_completion_20261219/hcsn_dynamic_portfolio_20261222)

### 九组训练的负结果与信用分配缺口

LHS zero − IID zero 的 CE5 差依次为 −0.0020277667746064765、+0.0024351181791064658、−0.0008900124978931112；循环耗时比分别1.052495385、1.038327870、1.032695405。全部9组只用既有512训练输入，没有新增holdout，也没有测定本轮梯度方差。[全部终点和费用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b6ac20123565dd519523d95cd93793d40286453e/research/ndu_portfolio_risk_20261221/coupled_selected_results_20261222/RESULTS_ZH.md)

8207_lhs_zero 只有18/22张量改变。保存记录诊断进一步发现：189条TI路径的最终文本全部错误，图像质量被原联合奖励的正确文本指示量乘为零；四个image_refiner张量初末字节和零动量一致。此诊断实际0模型调用、0梯度重放、0优化更新，原 RESULT SHA256 a8941d5f3eef664a84b2c187aeeddae9af7de7f4db5562a99cc54b4b5c6b479a。

旧六fit与新九fit的真实初始CE5都是0.6122295669368385。此前摘要中的0.6122395669368385是笔误，不是费用变化；旧原结果SHA256为93f7e8044ed34c1f366767382f6c1efda03a4be2e3b0a973aa1644238280f650。 [保存诊断及15组初值来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1dcddcb5d3a4411d2ede4b8a859bb1e5ae0ada8/research/ndu_portfolio_risk_20261221/image_credit_diagnosis_20261222/RESULTS_ZH.md)

后继方法保留原联合奖励，对正确文本对应的真实后续actor状态与图像分支做条件展开，保留费用项、prefix score和critic部分梯度。理想分类概率与有限中点格点的实际概率分成两个profile；不能把后者的均值保持称作消除了旧格点偏差。候选实现、全梯度与成本比较继续推进，尚不把推导写成已获得训练增益。

## 4. 真实模型与运行资源

Omni固定全量checkpoint路线已执行两次真实Colab尝试。R1因CPython子进程审计链拒绝退出；R2修复该调用链后在Torch入口与RECORD不一致处退出。两次均科学exit1，均0模型forward、0权重分片GET，均已实际release。失败原件与完整终态保留。[R1/R2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/55d6c67043826f40e69694718a07153352286cb5/research/ndu_completion_20261219/omni_full_checkpoint_failures_20261222)

下一候选在首次import前完整验证官方wheel，逐文件核对原Torch，建立新owned目录中的官方入口与只读复用；原provider与RECORD不改，原128MiB新文件限制保留。所有依赖准备、完整4分片、推理与保存仍属于同一3600秒预算。此时A2源码仅完成静态审阅，native闭包与R3执行尚未完成。

固定Omni仍不提供本任务所需视频闭环。Cosmos等四模态候选已做来源与硬件范围研究，但没有下载或运行；desktop RTX4060实测总显存8188MiB，不能把官方12GB/128GB主机offload记录当作此机资格。更大骨干不自动解决联合NDU训练、模态同步或新holdout评价。

Colab/Kaggle通过HeptaRuntime按实际状态使用；Kaggle当前所读三候选为HTTP_ERROR，Colab已有本任务真实执行。小规模CPU数值资格使用可用ROG，不将其称GPU训练或长期实验。

## 5. 生产代码与 HIA

已发布的evaluation provider修改在固定生产基线上实际336 PASS、6原有skip，退出0；该结果不继承给后续invocation/freshness修改或最新main。[固定验证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14142da60fa9afb8219b1cede812667c21f8f153/research/ndu_completion_20261219/evaluation_provider_validation_282018167c22)

新的invocation deadline与有界blocking I/O修改已发布。首轮测试编译失败的两处源码已修复；后两轮实际终态为cancelled/143，调用者未知，不能改写为超时或测试通过。新desktop隔离源码接收与构建继续执行；只有实际完成原gate后才闭合该项。[失败、取消与日志](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35b6ecf421e0f30021ce2db58fdf4eff24345486/research/ndu_completion_20261219/invocation_freshness_validation_20261222)

HIA适合承担已定型的状态、预算、完成菜单、采样合同、数值算子及伴随。已有75-worker旧量化actor路径比guarded NumPy快10.1231%，但比direct F64慢16.5656%、比static T慢44.9784%；不是全模型加速。所读direct-linux-x86_64 profile的整数／布尔接口仍不足以直接承接本轮NumPy/SciPy HCSN。完整语言能力与具体backend profile不能混为一谈。

## 6. 原目标的剩余闭合条件

|阻碍|具体下一步及完成依据|
|---|---|
|全量真实骨干|完成R3依赖闭包、四原分片全SHA、全键匹配和固定真实文本请求；再接音频／图片／视频及同步完成合同|
|原目标下可学习的信用分配|正确文本条件展开的完整模型／critic梯度资格、实际方差与额外费用、固定对照训练；保留负结果|
|一般递归NDU|将真实生成转移和原driver、偏好形成、状态／参数伴随连接；终端CE资格不能替代|
|生产消费者|invocation/freshness原门禁、七owner真实输入、完整采用／回滚与最新主线required checks|
|真实费用和HIA|覆盖encoder、生成、codec、规划、验证、提交与云资源；同精度、同质量、同输入比较实际完整路径|
|独立泛化与风险|固定未曝光自然多模态任务和评价单位，校准真实尾部law、critic误差与训练后版本变化|

## 7. 持久化和执行事实

新源码按阶段自动推送GitHub并全文读回。HCSN完整21成员原件42,600B已随结果发布；九fit完整原件与65,130,784B归档仍保存在ROG。本地workspace发生离线与回滚，已丢失的下载临时件不冒称仍在本地；没有因此重跑已完成训练。

Library更新实际遇到HTTP400 library_storage_limit_exceeded；已确认旧Library总报告不是本页最新版。新结果以GitHub固定提交和远端原件为准。没有创建小时续研任务，也没有用固定20小时空跑代替研究。实际工作时长、累计检查数和全局研究目标分别记录，不宣称已持续20小时或全部blocker闭合。
