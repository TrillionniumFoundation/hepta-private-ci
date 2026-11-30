# HCSN 在 hepta-private-ci 的源码、训练与评测审计

截至 2026 年 11 月 29 日纽约时间，默认分支已合入 HCSN 的时钟、任务分发和候选发布协议。可训练的双价格群体网络有独立 PyTorch 实现。正常服务已运行这套网络、其生理预测优于 LIF 或其训练普遍优于注意力与 BP，分别需要不同的验证；目前三个结论均缺少支持。下列引用固定到实验和服务实际使用的提交。

## 仓库覆盖

本轮用 Git 对象标识区分文件路径、唯一内容、分支尖端及独立实验。主分支固定的提交为 `5a56dcd08da438ee17a79e60ba2001e04d3f7db6`，根树为 `3c87cf36144105dbd67bb0efbd3aeaee5cf10f44`。完整递归清单返回 12,538 条非根路径，包括 11,105 个文件路径；去重后有 10,967 份内容共 117,438,118 字节。依据路径、原始 Git 模式、排序和子对象 SHA-1 独立重建了全部 1,434 个目录的树对象，含根。[主分支固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a56dcd08da438ee17a79e60ba2001e04d3f7db6)

从 GitHub 重新下载 18 份历史账与引用分片，核验每片原长、Git SHA-1、SHA-256、重组压缩包和解压账的 SHA-256。前次 11 月 28 日 09:13 ET 取得的引用含 8,412 个分支、13,163 个 PR head/merge 引用和 2,231 个标签；当时的逐内容账覆盖 231,450 份对象，19,657,744,790 字节。当前主分支 10,603 份对象的 SHA 和大小与原件账匹配；余下全部 364 份对象本轮重新下载并逐一计算 Git SHA 和长度，共 10,159,387 字节。另有 61 份旧对象也独立重新取得并验哈希。两次交叉核验覆盖当前主分支全部内容。大型研究分支的模型效果另按封存的分数、对照与研究源文件核对。[历史逐件账的冻结来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a9b045c286ac140ee8bb2511444b67251bc4d20/qualification/hcsn_signed_encoder_20261128/audit/coverage.json)

本轮分页读到 8,237 个不同分支名、7,874 个独立尖端提交；其中名字含 HCSN 的有 931 个，以 research/hcsn 起首的有 580 个。和前次逐项比较，7,997 个分支名及 SHA 一致，7 个同名分支变更，233 个名称出现，408 个名称消失。GitHub 的仓内 HCSN PR 查询在七页返回 677 个不同编号（673 个 open），各页 incomplete_results 均为 false；其中亦有只在描述中提及 HCSN 的修复和集成 PR。机器清单列出本轮深入核查的科学实验及源码版本。分页枚举发生在一个采集时段，所有结论均固定到所列提交。

按提交身份继续追踪全部分支。当前有 240 个尖端未出现在昨日任一 Git 引用，合计 237 棵独立新根树。主分支树已单列重建，其余 236 棵逐目录对照 13 个历史参照根；相同子树按 Git 身份复用，遍历中一次网络中断另行重取、无遗留目录。当前分支尖端比旧对象账新增 6,103 个不同 blob，共 1,420,732,662 字节。这些数字度量分支树所指的对象和长度；逐字节复验的本轮分母单独披露。全体新差树里，带有 har9 名称的改动仍只有登记协议。这次差树也找到后续两篇未被 HCSN 关键字 PR 搜索列出的实际函数头编辑报告。

纽约时间 **18:52:18** 单次读取 Git 服务器完整引用广告，得到 8,238 个分支（其中 932 个名字含 HCSN）、7,500 个 PR head、5,776 个 PR merge、2,231 个标签，合计 15,089 个不同的提交尖端。相对上文分页集合及原历史账，另外核对 298 个提交目标的 296 棵独立根树；205 棵已具覆盖，可独立确认其身份，余下 91 棵逐目录比较，得到额外的 86 份对象，4,042,559 字节，分别逐字节重算 Git SHA-1 和 SHA-256。分页和本次单次采集之间一个 Rust 分支移动，该分支贡献的 72 份新文件全部在更换后的完整树中确认。由此精确得出单次广告的文件差集，**当前引用比昨日逐件账多 6,189 个不同内容对象，共 1,424,775,221 字节**。旧账中 114 个内容对象退出当前引用树。完整原广告 SHA-256 为 d0fb55655e4bdba9ee40cdd87b6eee4c6e75a4a46534f4270b095780d0fc0431。

独立复算的完整分母为 **9,701 棵独立根树、95,960 个目录 Git 对象、237,525 份不同文件，合计 21,079,709,563 字节**，没有 gitlink。以已有证据包第 6 版（整包 SHA-256 为 5a13661e43000d019a83114c233fbe1961241456f9db2fd53c9106b1a7c1172c）复原 08:03 的完整目录差异，按 Git 二进制编码重建并验证当时的 95,231 个目录；本轮对当前广告从根遍历、读取所有缺少的原始目录并验哈希。对当前文件，236,471 份的内容及 SHA-256 可从已验字节的旧表按同一 Git ID 对齐；剩余 1,054 份的 38,098,159 字节全部独立读取，重新核对长度、Git SHA-1 及内容 SHA-256。当前逐件表 SHA-256 为 7f6b548b044f778dc46091a239a90b5675c9c13955770d5be3b4ef389e0b7ffe。203,556 个无 NUL 内容中，19,783 个匹配预先固定的 HCSN、He–Xiong、continuous free boundary 或原论文题名等词项。重复出现的文件按 Git 对象只计一次，压缩包按仓库存储字节计。语义深读和统计复算限于下列所标明的部分。

## 主服务的真实边界

| 主分支组件 | 已有能力 | 进入生产尚需的证据 |
| --- | --- | --- |
| hepta-neuron 的 continuous_time.rs | 对 ValueKernel、PopulationGrid、PopulationAge 定义单调时钟、微秒间隔、次步数、截止和状态摘要。区分真实间隔、预测期与债务期限。 | 数值核的执行、张量持久化与恢复的整链证据。[时钟源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a56dcd08da438ee17a79e60ba2001e04d3f7db6/codex-rs/hepta-neuron/src/continuous_time.rs) |
| hepta-automation 的 HcsnTaskFlowDriver | 在持久化 TaskFlow 效果接口分发启动、取消与恢复查询，将 supervisor 结果编码成回执。 | 真宿主在日常任务安装该驱动、执行具体训练图、自重启恢复并交付同一份权重。[任务分发](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a56dcd08da438ee17a79e60ba2001e04d3f7db6/codex-rs/hepta-automation/src/hcsn_taskflow.rs) |
| hepta-learning-artifacts 的 prepare_hcsn_publication_v1 | 绑定代码、数据、检查点、梯度覆盖、权重及回执摘要。当前规则只接收 TaskLossBackpropagation，查验全部预期可训练参数及真实数值更新，然后由独立所有者发表候选。 | 权重编辑需要独立的规则和资格判据，保留独立评估者的采用或 NoUpdate，再由消费者冷恢复。[发布条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a56dcd08da438ee17a79e60ba2001e04d3f7db6/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs#L95-L170) |

默认分支按内容查 HCSN 命中 12 个路径，包含上述接口、再导出、测试及一份去中心学习研究报告。分别查 HcsnTaskFlowDriver、prepare_hcsn_publication_v1、plan_hcsn_interval_v1、commit_hcsn_batch_v1，各只有相应定义、导出、测试三处命中。研究库包名 hepta_spiking 的默认分支检索返回零。主分支这次常规必需检查成功，postmerge 全平台检查失败；两份回执只说明各自的 CI 判定。[常规必需检查](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46315018671/job/141529296253) · [合并后汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46315018572/job/141527841488)

既有研究包已经接通实际 AgentdNeuronOwner::tick。另行核对既有《HCSN_Free_Boundary_Audit.html》第 6 版第 2964–2972 行。既有研究用 5 条真人语音的 230 个不同 MFCC 帧做连续和全新进程恢复，进行了 460 次真实工作器派发，另有 460 次真实 owner tick，48,300 个 FP64 与 4,600 个 Q24 数值逐位相等，5/5 日志和落盘见证相同。同一文档第 1523–1529 行记录 13 个 ext4/SIGKILL 中断（11 个原游标、2 个新游标）和 33 帧恢复。这证明专用研究入口的执行及冷恢复；普通已部署 daemon 默认启用、独立评估后采用以及真实断电仍有各自的验收条件。

## 研究实现与验证

| 被检验的命题 | 观察 |
| --- | --- |
| 跨层纯边界信号能够训练 | 独立最小实现的每个上层单元只接收前层实际内生边界的对数比，内部保留活跃裕量分布、不应期、股权与货币信用损失。终端头可读最后一层的四类状态。原仓四项测试覆盖价格/壁、吸收核独立积分、流式拼接、有限差分、下层 Adam 更新及断线。当前源码在研究 PR。[网络实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference/hepta_spiking/network.py) · [原回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference/test_reference.py) |
| 六层视听网络能学到有用表征 | CREMA-D 按演员分割，4,984/1,147/1,311 片，5 架构×3 种子，893,606 次更新。按开发集选模，returning、stationary、irreversible、LIF、SDPA 的留出 NLL 为 2.72998、2.73187、2.79798、3.23318、2.97965。returning 对 LIF 差 −0.5032、对 SDPA −0.24967，两组演员 bootstrap 区间均小于零；对 stationary 的差 −0.00189 区间 [−0.16216,+0.14755]，专门的断线消融差 −0.00130 [−0.00987,+0.00663]。六层含普通残差和前馈路径，整体收益不能归因到纯边界。区间条件于已拟合的三个种子、16 位留出演员，未经多重校正。[原训练与封存值](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7273) · [结构核查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa537cf857af196bf71187ba2fe1c858153294e4/qualification/hcsn_recurrent_boundary_20261128/audit/README.zh.md) |
| 训练规模和多模态泛化 | 10.16 亿参数构造中，79.24% 参数位于标准前馈层，19.81% 位于稠密 value/output 投影，每层有 32 个四活跃质量点的群体。面向自由文本生成，RSICD 的开发选择后 CIDEr-D 为 HCSN 0.17512、注意力 0.20337，差 −0.02825 [−0.04139,−0.01538]。因此应分别评价参数规模、物理单元数、生成质量。[结构分解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa537cf857af196bf71187ba2fe1c858153294e4/qualification/hcsn_recurrent_boundary_20261128/audit/README.zh.md) · [生成实验与封存](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7273) |
| 通用文本训练 | WikiText-2 四架构各 1,144,579 参数。三种子两遍完整训练 HCSN、注意力、普通平滑、硬 LIF 平均测试 PPL 分别 397.34、400.06、379.61、393.20。另一次独立种子的十二轮四模型结果 327.28、317.31、312.02、316.89。短训练优势依赖对照与时钟。行内评审的未闭合项涉及 PR 大小与拆分。[原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/README.zh.md) · [评审](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7280#discussion_r4727653325) |
| 原始神经元脉冲 | Allen Ramp 的 8 个供体互异的留出细胞、23 条扫迹、78,474 个 2 ms 时间箱、508 次放电。拟合的双价通量斜率落在 0，双价、仅股权、无价格、逃逸 LIF、相同不应期的常数模型都为 20.782802 nats/s；仅损失通道 20.675295。配对的双价减仅损失为 +0.107506 [0.063426,0.173344]。首发 NLL 双价 21.173846、GLM 10.061906。该留出没有静默扫迹。[原始生理评测及分母](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52b0132983bcb3a68473a249edb10328fdd08635/qualification/hcsn_allen_ramp_20261128/RESULTS.zh.md) |
| 真实加速器上的质量与资源 | 单种子完整 CREMA-D 三模态条件生成在实测 8060S 上使用 60 秒优化时间。HCSN 和 SDPA 分别处理 1,333 万和 1,218 万训练目标，开发选出的留出视频、音频、文字逐词 NLL 分别是 1.56662/0.97266、1.84031/1.76517、0.35196/0.31329。三项质量均由注意力领先。batch=1 的持久状态为 256 B 与 14,400 B，相同口径的总峰值 GPU 张量分配约 92.10 与 92.07 MB。这个固定语料含 12 条脚本，感知输入是低带宽量化码。[实测训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d4c70313ee605140d32f64e1b2db2d4f4776d58/qualification/hcsn_sustained_20261128/trimodal_device/README.md) · [时延与内存](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d4c70313ee605140d32f64e1b2db2d4f4776d58/qualification/hcsn_sustained_20261128/trimodal_device/meter/README.md) |
| UCI HAR 原始九传感器通道 | 对 #7307 的固定尖端、改动清单、讨论与行评审分别核对。该 PR 唯一新增文件为预登记协议。它规定每窗 9×128 原始波形、3 种子、随机物理编码器+岭回归、同头 Adam、两种全权重 Adam、tanh RNN 与因果注意力，共 37,200 秒的四臂主拟合预算。该 PR 没有发布最终准确率。另行核对既有《HCSN_Free_Boundary_Audit.html》第 6 版第 1120–1124 行，原核验档报告了 45 个模型、9 名不同留出者共 2,947 个原始窗的结果：冻结岭读出 70.44%，冷启全参 BP 74.81%，岭热启接全参 BP 85.74%，监督隐层投影接 Newton 81.97%，同表示 L-BFGS 81.98%。这些是此前原核验档的结果，本轮没有在 GitHub 发现其逐窗原件，亦未重跑该研究。较早 #7149 的 561 个发布摘要特征属于另一实验。[九通道协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e00592415e533bb086db99440a7fc08a5a77220/qualification/hcsn_har9_20261128/PROTOCOL.md) · [摘要特征研究](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7149) |

本轮还从原始八个保留供体归档重新读取 208 份成员文件，按原 manifest 核对每件内容散列，直接以逐箱实测放电和预测概率重算八组模型的 NLL、Brier、首发 NLL。双价和四对照逐箱概率完全一致。新增供体影响核查显示，八个供体上都由仅损失通道取得更低的全扫迹 NLL；每次去掉不同一个供体，双价减仅损失通道的均值落在 [+0.077480,+0.118416] nats/s。八个供体上又都由 GLM 取得更低的首发 NLL，去掉一个供体的差值范围是 [+9.05724,+12.43058] nats/扫迹。全扫迹双价减 GLM 的供体均值是 −13.50284；逐供体却有 6/8 为正，中位数 +3.01545。两个极端负差 −91.25675 和 −53.28666 解释了均值与多数供体方向相反。上述范围度量单个小鼠供体的影响，复用既有留出集。复算代码与完整结果见同目录 allen_replay.py 和 allen_replay.json。

## 一条边界线传递了哪种信息

最小实现以 $d_t=W x_t+U m_{t-1}+a r_{t-1}$ 构造当前驱动，其中 $r_{t-1}$ 是前一时刻进入不应期的质量。由源码的定价律，两端本金的壁为 47.64580648 和 87.23722430，中点壁为 67.44151539，故 $g=(B_{hi}-B_{lo})/(2B_0)=0.29352408$。发送值严格等于 $m_t=\log(1+g\tanh d_t)$。在精确实数下，接收方可由 $\operatorname{expm1}(m_t)/g$ 唯一恢复 $\tanh d_t$。因此纯边界线可以传递丰富的原始输入驱动；剪断整条线也切断了与阈值含义无关的驱动信息。若要将任务收益归到双价格动力学，需比较同样传输这条可逆标量编码、保留相同读出而干预漂移或放电反馈的模型。[原始代码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference/hepta_spiking/network.py)

局部导数为 $g(1-\tanh^2 d)/(1+g\tanh d)$。默认合约下在 $d=0,3,5$ 时分别为 0.293524、0.0022413、0.0000412054，表示普通 BP 可穿过该线，同时接收梯度会随驱动饱和。在新复位后，$r_0=m_0=0$，首个发送值只由本层的输入投影决定；股权与损失影响本步漂移、放电，再通过 $r_t$ 改变下一步发送值。最后一层自己的价格和放电读出可以在当前步改变。这一因果顺序直接来自固定实现，描述跨层编码并不等同给整网证明梯度稳定。

## 权重编辑的资格边界

1. **冻结编码器与线性读出。** 真实语音的 RTX 4060 实验中，三个父模型的直接读出与同目标 L-BFGS 都有 42/48 测试及 31/32 保留；只计求解有 37.10× 差距，计入前端、父模型拟合、编辑及验证后为 50.47 对 48.93 秒。另一次从头冻结 HCSN 再做 ridge 的 UCI 语音试验，有同初始化 BP 对照也有更快更准的 MFCC+ridge（89.73%，1.44 秒）。[对照和时间分解](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7149)
2. **实际两侧余弦头的局部改写。** 同一批 72 个标签的三个历史父模型，原标签修复的前向编辑通过 0/3，公平选择增益后完整头 BP 为 2/3。前向方向基底只含真实梯度 0.144%、0.319%、0.390% 的能量；梯度自身的最优秩十六 SVD 却超过 99.96%。低秩存在和不经梯度能找到它是两个可检验命题。目标标签先前已参与训练。[同规则实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0aaf0136d4f126474a3b3bdf5f3320ebdb909179/qualification/wsp_real_labels_20261129/ROUND2_REPORT.md)
   全分支后续对照中，严格无任务导数的统计 LDA 仍为 0/3。使用一个精确任务梯度及 16 个 JVP 并匹配 BP 的原本目标后，一步局部解与 BP128 均通过 2/3，成功的父模型不同。相对 BP，目标 NLL 差 −0.011522 [−0.027720,+0.005091]，保留 NLL 差 +0.028565 [+0.010934,+0.049610]。这一结果支持有限位置的导数辅助编辑，训练费用仅覆盖缓存头的 CPU 操作。[无梯度与精确 JVP 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08a026f4741cbc4fd168185839a5c090b7b69e49/qualification/wsp_real_labels_20261129/ROUND3B_REPORT.md) · [目标匹配后的真实分数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a4e968fdd3e0599e82b8bda377ca0c672bea016/qualification/wsp_real_labels_20261129/ROUND4_REPORT.md)
3. **矩阵几何及加速。** PSD 商空间的 transport-GGN 采用解析梯度并迭代求解。冷进程计入真实特征提取、六阶段训练、部署和评分后，GGN64 为 17/18 个联合门、13.880 秒，BP32 为 18/18、10.235 秒，BP64 为 18/18、21.171 秒。第一个条件同时优于等质量强对照的主张未成立。[完整对照与失败位置](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7326)
4. **全网从零写入。** WikiText-2 同一架构、34 个张量随机初值全部擦除，再用统计量与代数直接写入。三个种子的直接法 PPL 为 733.64、719.51、716.25，等训练词数 BP 为 392.40、401.28、398.33，等训练时间 BP 为 664.42、658.27、693.41。BP 首次观测到相同开发质量分别耗时 2.80、2.79、3.74 秒，直接法为 4.185、3.815、3.821 秒。本次尝试中直接写入既未提高质量，亦未缩短达到同一质量的时间。[逐种子结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/direct/README.zh.md)

研究 PR 的检查状态与数值结果分别记录：#7280、#7284、#7307、#7378 的 CI required 失败、Architecture required 成功；#7282 两者失败。对日常服务，具有独立评估、采用或 NoUpdate、消费及冷恢复的 HCSN 链条仍需实际验收。对架构，最小无旁路网络的独立前向、梯度与断线验证已有；大规模跨域同质量性能、能耗、算力预算与全模型免 BP 的实证门仍开放。


逐一按（目录路径、树 OID）枚举以上 9,701 个根树，共 97,376 个目录路径版本、196,500 个不同文件路径、258,218 个路径与文件 OID 组合，重新汇总出同一批 237,525 个文件对象。对完整路径匹配 har9、uci-har、human activity recognition（不分大小写，接受空格、斜线、点、连字符、下划线），全仓各尖端只有一条匹配路径和一个内容版本，位置为 qualification/hcsn_har9_20261128/PROTOCOL.md。这项检索按文件名和所在路径匹配，压缩包成员及未使用该命名的研究仍需按来源查证。[固定协议内容](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/260780a2df714dd7bc72fa629b4615be433d7d8a/qualification/hcsn_har9_20261128/PROTOCOL.md)

## 完整账的复算方式

同目录 snapshot_evidence.zip 为 144,448 字节，SHA-256 为 ac851a1b946cc96c26636f27d91c7c1431a702493dac453be68a848f373883d8。压缩包内的 fresh_payloads.tsv 逐件列出今天早期原始 SHA-256 账尚未收录的全部 1,054 份文件，保留可取回该件的固定提交、源码路径、Git SHA-1、字节长度、内容 SHA-256、文本与词项位。ref_changes.tsv 对更早已公开分片的固定 Git 广告保存 1,496 行增、删、改，可恢复这次完整广告的每一个字节。anchors.json 单列与结论直接相关的四份源对象。

| 入口 | Git blob SHA-1 |
| --- | --- |
| 主服务时钟与区间规划 | 03b25e51dc4025824b7ad95ad2c66148bda1eb44 |
| 主服务 TaskFlow 启动、查询与取消 | 715208b03a41d42b8e917fbd7519365a9cba34e1 |
| 主服务 BP 候选的发布条件 | 5ac7195eb033144fefe013e6c6d788d5e92cf01c |
| 独立参考实现的神经元和纯边界跨层连接 | c665014b834c968bdfad53c93b301998ac78615f |

**从原始 Git 对象复算。** 从有权读取并含上述冻结提交、树和文件对象的完整本地仓运行下式。工具先用两份旧广告分片与本轮增量复原引用，验证 1,054 个新对象及四个源码锚点对应的提交和路径，逐树重算根下可达内容，再逐文件读原始字节写出总账。文件按 Git OID 排列，压缩前的摘要须为 7f6b548b044f778dc46091a239a90b5675c9c13955770d5be3b4ef389e0b7ffe。该计算需要读取约 21.08 GB 文件字节。

```bash
python verify_snapshot.py --repo /path/to/complete-checkout --write-ledger current-blobs-identity.tsv.gz
```

**复核保存的总账。** 已有完整输出 current-blobs-identity.tsv.gz 时，可提供相同 Git 仓与 --check-ledger 直接复查压缩前指纹、逐件记录、全部统计及四处源码路径。也可提供从旧提交两份分片拼接的原广告 advertisement.tsv.gz，在无完整克隆时独立核验总账指纹、统计、1,054 行收据和四项内容摘要。本轮在保存的 237,525 行上实际执行了后一种全账复核，并在单独的原生 Git 仓检验了完整遍历模式对嵌套树、带注释标签、符号链接和带 NUL 文件的处理。这些操作的结果与前述当前快照的目录重建和内容账交叉核验一同归档。

```bash
python verify_snapshot.py --baseline-advertisement advertisement.tsv.gz --check-ledger current-blobs-identity.tsv.gz
```

[旧广告分片的固定提交与清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a9b045c286ac140ee8bb2511444b67251bc4d20/qualification/hcsn_signed_encoder_20261128/audit/evidence/piece_plan.json)

**由固定归档逐字节恢复原 gzip。** 之前交付的 HCSN_Free_Boundary_Evidence.zip（v6，341,409,036 字节，SHA-256 5a13661e43000d019a83114c233fbe1961241456f9db2fd53c9106b1a7c1172c）内含 08:03 基线的逐件内容总账。restore_ledger.py 校验整个旧包及内部 audit_frontier/whole-history/blobs.tsv.gz 的摘要，用 47,111 字节的 previous_payload_selection.z 选择今天仍可达的 236,471 行，与 snapshot_evidence.zip 包中本轮核验的 1,054 行合并。已实际执行恢复，并与原始输出逐字节比较。生成的是 15,287,997 字节 gzip，SHA-256 f762e3fac3b10750dcbfccce0d01d90ff04621af2c3c616d78e49051afd2ad6b，Git blob SHA-1 e970adc6017e60d10e9303d41771ec2542fc36ec。此方式无网络依赖，源码级全量重验仍可使用上面的 Git 入口。

```bash
python restore_ledger.py HCSN_Free_Boundary_Evidence.zip reconstructed.tsv.gz
```
