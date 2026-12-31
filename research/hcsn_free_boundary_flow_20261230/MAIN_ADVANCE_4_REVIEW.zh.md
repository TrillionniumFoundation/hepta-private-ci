# 第四次 main 增量：NDU 条件、干细胞加载与原生接口范围

日期：2026-12-30。固定比较 `7435d71a6b4ddadefcfc86b7418a1c4568552e59` → `cbb73c85bbee1fc699976cb714ede78dcd5d0a9b`，后者树为 `ca488911ba2b63e90f63235d729e9e20b5cf5ca6`。本次是已有源码、理论和保存结果的审阅，没有重跑其科学实验。

## 1. 覆盖与整合依据

GitHub 固定端点比较返回36个提交、195件文件变动，包含192件新增、3件修改、0件删除；195低于300件比较列表上限。三件修改均在 `tools/hcsn/direct_stem_20261227/`：`consumer.py`、`program.py` 和 `hia_renewal/native_renewal.py`。与本轮在提交 `1b59258800f63a19262f7328f73658d6dac1dc9d` 已发布的202条路径取交集为零。

内容审阅17件，共2,122,736字节，全部原始内容重算Git blob身份相符。其中12件全文、4件JSON结构化字段、1件源码区段。大JSON的逐张量和逐事件正文没有被称作全量逐行审阅；原生包装器只审阅源码身份、实际导入准入、执行前检查与比较路径。其余178件只作路径/状态/blob元数据覆盖。完整明细见 [MAIN_ADVANCE_4_MANIFEST.json](MAIN_ADVANCE_4_MANIFEST.json)。这次没有重算最新全仓总字节，也没有把原始30,551件文件的盘点当作当前整仓内容审阅。

新增内容主要包括条件校准、encoder状态充分性、有限状态跳过程NDU、混合生成元、已知目标复制，以及direct-stem版本兼容与加载资格。全部195条主分支改动可作为原树保留；本任务继续只增加自己的研究文件和已声明工作流。

## 2. 输入信息必须持续存在于完整状态

全文审阅 [ENCODER_STATE_SUFFICIENCY_V3_ZH.md](../ndu_portfolio_continuation_20261229/encoder_state_sufficiency_v1/ENCODER_STATE_SUFFICIENCY_V3_ZH.md)。它把两个容易混淆的命题分开：固定输入下的动力学收缩，与不同输入之间的信息可辨识性。

若encoder只改变一个快速初态，而之后驱动相同，同驱收缩会逐渐抹去输入差异。一个能长期执行任务的cell应保存持续环境状态 E、上下文 C、预算、belief、输出进度、版本等足以决定后续转移与支付的信息；也可以令输入持续进入平衡点或驱动。仅把输入塞进初值并证明稳定，不足以证明任务记忆。

这与本轮有限反馈证明兼容：同驱初态稳定性有用，但不能自动变成跨任务辨识能力。我们的两cell闭环固定了金融读出和外部驱动；其收缩实验没有证明编码器具有语义充分性。V3还给出持续输入的解析平衡依赖，但没有新的全模态能力实验。

## 3. NDU 的唯一解不自动保证动态规划正确

全文审阅 [FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md](../ndu_portfolio_continuation_20261229/finite_state_jump_ndu_v1/FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md) 与 [HCSN_HYBRID_GENERATOR_NDU_V2_ZH.md](../ndu_portfolio_continuation_20261229/hybrid_generator_ndu_v1/HCSN_HYBRID_GENERATOR_NDU_V2_ZH.md)。有限状态结果明确依赖有限动作、非负跳率、合法闭合值域、成本界、折扣和继续值的单调性。对声明的值域 [-M,0]，βM≤1 是保证继续值单调的一项充分条件。标量隐式方程具有唯一根，不足以推出上游策略对下游继续值保持偏序；仓库给出了反例。

有限跳过程的Euler概率步为 I+δQ，需要非负概率。一步方差的精确展开是

\[
\operatorname{Var}(V(X_{t+\delta})\mid X_t=i)/\delta
=\Gamma(V)_i-\delta(QV)_i^2,
\quad
\Gamma(V)_i=\sum_jq_{ij}(V_j-V_i)^2.
\]

在文中闭合区间与收缩条件下，可得到值ODE的存在、唯一性、偏序和有限时间O(δ)离散误差；它不保证最优动作标签在离散与连续问题中逐点相同。若每一步近似备份误差为η，要把累计误差在δ→0时压下去，最坏情形需要η=o(δ)，固定数值容差不自动具有连续极限。

混合生成元的方差项同时包含扩散部分 ∇VᵀA∇V 和跳跃部分。若跳变伴随随机或状态相关事件费用k，净跳变应是 V(reset)−V−k，其平方进入二阶项；只在均值里减费用会漏掉交叉项和费用波动。确定性首达边界的强制重置也不能当作有限Poisson强度。

另一个有实质意义的尺度结论针对强制首达边界的一次性重置：若该次重置的物理耗时δ趋零、β固定且净continuation统一有界，那么βδ(√(1+Var/δ)−1)趋零，边界备份只保留相应期望。若希望该瞬时事件仍有非零风险罚项，必须另定正的事件步长或事件聚合器。这不表示内部生成元的风险消失：内部Var=δΓ+o(δ)，把整步价值增量除以δ后，风险仍为β(√(1+Γ)−1)。零时间边界备份与内部每单位时间生成元是两个对象。局部生成元一致性仍不是一般连续状态HCSN的全局viscosity/最优控制证明。

这些理论支持在声明域内连接解析神经动力学与NDU控制，也进一步要求HCSN实现保存费用、动作时刻、完整状态和时钟约定。本次审阅没有新增价值迭代或实际任务实验。文件名V2而正文局部仍写V1/待审的编辑状态应按冻结稿来源理解；本文不改写其他任务的历史文本。

## 4. 条件校准必须使用与编辑独立的观测

全文审阅 [CONDITIONAL_CALIBRATION_THEOREM_V1_ZH.md](../ndu_portfolio_continuation_20261229/conditional_calibration_v1/CONDITIONAL_CALIBRATION_THEOREM_V1_ZH.md)。其结论针对先固定的模型、有限完整计划K和状态划分C，然后取得独立校准样本；该稿具体传播终端随机、此前确定continuation的计划值，不直接覆盖任意随机中间观察下的自适应策略类。设每个cell有n_c条样本、支付跨度D，则其给出的统一均值与方差误差形式为

\[
e_c=\sqrt{\frac{\log(4CK/\zeta)}{2n_c}},\quad
\epsilon_\mu=D\min(1,e_c),\quad
\epsilon_v=D^2\min(1/4,3e_c).
\]

经过包括setup在内的N+1层逆变换，价值误差乘上各层逆映射Lipschitz常数之积。计划费用误差也必须按它所在的层传播。选优相对于已固定候选类的后悔界为至多两倍最大评价误差，加求解余量；不能省略setup层，也不能把搜索后选出的计划当作事前固定。

对多模态联合目标，需要保留跨模态协方差。压缩状态的总变差偏差若未知就不能设为零。若同一校准集被反复用来编辑权重或挑选表示，原固定模型的独立样本条件已经改变，需要新的独立数据或覆盖自适应选择的统一控制。

因此仓库已有train bank、四个开发请求、以及本轮曾暴露的validation/test缓存，不能仅改名就成为该定理的新独立校准集。这直接约束“直接编辑一定改善全局NDU”的表述：本轮末层编辑训练值改善是真实记录，但其泛化反例仍保留。

## 5. 已知目标复制是必须进入比较的合法动作

全文审阅 [KNOWN_TARGET_COPY_DOMINANCE_V3_ZH.md](../ndu_portfolio_continuation_20261229/known_target_copy_dominance_v1/KNOWN_TARGET_COPY_DOMINANCE_V3_ZH.md)。当任务要求重建已可见的image3，直接复制是可行基线；未来video4–7不属于已知目标，不能同样复制未来真值。

如果替换为copy后保持其余状态转移和后续合法动作，并使该段误差与费用都不增加，那么在继续值单调的NDU域内，可以逐层传播支配关系。文中显式计入8层生成逆映射和1层setup，不能少算一层。历史十项catalog遗漏copy，导致四个情景均选image1/video4的结论没有覆盖这一强基线；加入copy+video后原选项净值较差。这个观察来自保存数据的重计，本文不把它算作新的模型前向。

这与本轮语音实验中“零输出在64个validation和64个test样本上逐例胜过四个非零候选”是同类方法学信号：任务目标、输入可见性和廉价合法基线必须先定清楚，解析算子自身正确不会阻止目标或比较集被弱基线误导。两件研究对象和数据不同，不能合并为一个新的独立实验。

## 6. B01 修复的是当前版本加载、恢复与身份

全文审阅B01 [README_ZH.md](../ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/README_ZH.md)、发布范围、工具README、`consumer.py`、`program.py`、`source_profiles.py` 及 [CONSUMER_IMPORT_SCOPE_V1_ZH.md](../ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/source_history/qualification_v2/CONSUMER_IMPORT_SCOPE_V1_ZH.md)。对四件大型JSON读取状态、实际工作量、比较、资源、恢复与准入字段，没有重复运行它们。

当前运行profile是 `direct-renewal-stable-gap-3e9df1af-v2`，model SHA256为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。历史 `direct-renewal-normalized-143a05e-v1` 身份继续保留；当前版本通过不能替历史checkpoint背书，保存结果明确 `historical_payload_qualified=false`、不主张跨profile逐位等价。

| 保存结果中的实际工作 | 数量/范围 |
|---|---:|
| F32完整前向 | 6 |
| Linear进入次数 / 稠密MAC | 96 / 1,830,400 |
| cell坐标更新 | 6,400 |
| 逻辑返回tensor字节 | 30,688 |
| 参数 / tensor | 37,212 / 32 |
| 实际loader / 赋值标量 | 4 / 148,848 |
| 解析构造 / 参数导出 | 1 / 1 |
| 拒绝案例 | 25 |
| backward / optimizer / native数值调用 | 0 / 0 / 0 |

环境是Python3.12.3、NumPy2.3.5、Torch2.9.1+cpu、CPU float32、单线程。原始冷加载与导出后冷加载逐位一致；并行扫描最大state差约1.78814e-7，在原先固定的atol=2e-4、rtol=2e-5门内。新子进程恢复的保存对比差为零，子进程只读suffix，未重新调用prefix生成器；这是输入reader覆盖，明确不是OS文件系统隔离或生产owner恢复。源码、参数和CPU RNG的前后身份均记录。

根审查保存的科学过程3.364846秒、带外层驱动3.500458秒，和内部QUALIFICATION字段2.252603秒具有嵌套范围，不相加。MAC计数排除非线性、import、IO与hash。原结果只报告每进程资源观测，aggregate cgroup enforcement未成立；不能从有rlimit推断整个子进程树已有总资源强制限制。私有142件成员不属于公开上传范围。

`program.py` 的解析赋权以DCT-II等固定结构构造数值probe与七类接口。它不是经过语义能力验证的foundation model，七个head名称不等于七类能力已训练完成。

## 7. 实际导入准入与 HIA 应如何衔接

`consumer.load_direct_stem` 没有自由选择source_root的参数；它在同一个完整冻结包中先验证profile和盘上config/model，再相对导入。新进程、单个完整包、无源码热替换或人工改父包path，是其明确前提。在这个范围内，不能仅因它没有执行跨根HIA接口的额外缓存检查，就断言正常同包加载存在已证实缺陷。

可选HIA比较入口允许另一个source_root，因此额外检查缓存父包所有path、file，实际config/model的file与spec.origin，以及两项目标函数的module、code filename和从冻结源编译所得CodeType。准入在NativeRenewal构造之前执行，比较前再检查；不清缓存或重贴身份。B01实际覆盖同profile文件在另一个根而缓存父包仍在原根的拒绝，新增0次native数值调用，也没有恶意同进程篡改防护的主张。

仓库已有Q24 affine native状态推进器。其文件开头明确：只有二态affine转移是native，矩阵投影、channels、指数和系数准备仍外部。不能因此写成HIA完全没有数值核；同样不能把局部Q24推进或本次0 native的加载资格升级为本轮F64 Brownian续发算子已HIA原生。

本轮自己的HIA工作应保持具体接口：先验证公开Core/runtime是否能表达所需操作，再对一个任务自有权重缓冲区实施条件写入和逐字节回放。金融边界求根、F64 exp/log/erfc、稠密线性代数与完整网络均需要各自的语义、降低、误差与成本验证。

## 8. 对本轮闭合状态的影响

这次main增量提供了更明确的任务状态、NDU单调性与校准条件，以及可复核的当前版本加载修复。它没有消除本轮保留的语音零输出反例，也没有给出新的强SNN/Transformer质量优势。我们的固定窗续发算子、两cell反馈与精确受限编辑结果继续按各自协议判断；时变驱动的真实首达重置、随机有限cell的联合分布闭合、语义充分表示、独立校准和端到端成本仍不能由这些归档结果自动推出。

后续整合固定以本次cbb73c85端点为主分支父提交，保留其全部改动和本任务全部历史失败；GitHub必需检查仍以PR实时状态为准。本报告没有称仓库门禁已通过，没有部署候选checkpoint，也没有新增科学运行。
