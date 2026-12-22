# 固定 dc6 快照：WSP / CoreTab、Twig、REA 与 SCAN BP 独立审阅

审阅日期：2026-12-21，America/New_York。原始执行记录保留 UTC，部分记录已标记为 2026-12-22；这不是新增的一天实验。审阅对象固定为 TrillionniumFoundation/hepta-private-ci 的 dc6deeb06c42da6d304a80c97817fe3ef43f577a。审阅者为 joint_review；没有追随此后的 main，没有修改生产源码、测试、结果或 publisher。

## 1. 审阅结论与证据等级

这批研究提供了三种不同而有用的证据：已知规则可以被编译为小型网络并在真实运行时复现；公开编辑程序可以确定性地产生与作者相同的参数链；在一个公开 SCAN 检查点上，固定的短程 BP 对照确实更新了参数，却没有获得缺失的组合能力。REA 提供的是有边界的文件与声明审计能力，以及可借鉴的证据组织方式。

它们共同支持“把权重编辑作为受约束的候选生成器，交给真实执行、来源检查和固定目标验收”的方向。它们没有证明编辑普遍优于 BP，也没有完成从用户轨迹在线学习、跨 Cell 信用分配、持续多代部署到新 foundation model 的闭环。

| 路线 | 实际发生的工作 | 本次可以接受的结论 | 不能升级为的结论 |
| --- | --- | --- | --- |
| CoreTab churn fixture | 一次真实 Colab CPU 官方 evaluate；6 次 build、5 次 forward、6 次 AUC | 固定规则网络在预声明兼容环境中复现了公开 fixture 的数值与网络身份 | 全论文复现、新 agent 发现规则、无标签学习或普遍 BP 加速 |
| Twig Transformer | ROG 从零重建 46 次 edit、5 次 keep；51 个发布身份逐项符合保存结果 | 编辑语言、参数构造与参数链回放可以确定性地执行 | 已新跑 Transformer 推理、6000 局游戏，或已验证注意力/归一化语义 |
| Twig 离线 checks | 原版 9 个 checker 重新读取公开历史记录 | 已有记录中的统计和断言可重算 | 新独立游戏样本或新的能力提升 |
| SCAN BP | 8 个短程候选、80 次反传/更新；变更模型另一次完整原 NumPy 评分 | 在这个固定目标、监督集、选择器与预算内，局部训练损失下降没有带来组合 exact match 改善 | 作者完整强基线失败、全部 BP 失败、等信息条件下编辑的因果优势 |
| REA / Exploring WSP | 原源、接口、覆盖范围及论文发布物的静态审计 | 可用于设计文件身份、假设、修改、验收与结果证据合同 | Hepta 已接入这些合同，或已独立重现论文性能 |

四个路线的公开入口分别是 [CoreTab][C0]、[Twig][T0]、[SCAN][S0]、[REA / Exploring][R0]。本次没有发现会推翻这些入口已经明确限定的核心结论的阻断性错误。这里的“没有发现”只覆盖下面列明的材料和检查，不代表全仓库、所有二进制或所有执行历史已经被独立认证。

### 1.1 我实际做了什么

本次固定取回 94 份源码、协议、结果、README 和原始执行记录，共 546,406 字节；全部对照 root 的固定 Git 树库存核对 blob、长度和字节身份，清单为 [SOURCE_READBACK_V1.json](SOURCE_READBACK_V1.json)。这份清单证明取回材料的身份，不能自动等同于 94 份文件都做了逐行语义证明。

语义审阅重点是四份完整路线 README；CoreTab 官方 fixture/build、evaluate、network、contract、测试及完整驱动；Twig 完整参数回放驱动、独立输出核验程序和实际执行记录；SCAN 完整 reduced driver、seqgrad 数学实现、scanrefs 的相关生成/支持集/选择合同、独立 readout、全部候选元数据和计数；REA 完整模型 provider、header reader、safetensors reader、model-artifacts 与 reconstruction-coverage 文档及移植设计。REA 的通用 API inventory 文档只读了与身份、覆盖范围、历史证据有关的部分。Exploring 部分读的是该固定快照内的完整原源审计报告与 publication inventory，没有在本次再取回论文全文或重建作者仓库全树。

另以标准库程序对已保存 JSON/JSONL 做了 22 项计数、身份和选择算术交叉核对，全部符合；详见 [EVIDENCE_CROSSCHECK_V1.json](EVIDENCE_CROSSCHECK_V1.json) 和 [audit_saved_records_v1.py](audit_saved_records_v1.py)。它没有运行模型、反传、编译器、Rust 测试或科学实验，也没有重新计算 AUC、模型预测、全部参数字或游戏结果。读取保存的独立核验 receipt 不会被记为本审阅者新做了一遍该核验。

## 2. CoreTab：真实重放成立，解释必须保留规则与数据前提

### 2.1 运行链与实际范围

上游固定为 CORE-COgnitive-softwaRE-Labs/corewsp 的 996acb066e45753a0e597afefd0709a8b194ee98。执行调用一次原版 rounds.evaluate，使用发布的 churn round02 fixture，并要求 full=True。其真实 Colab job 为 525ebf5e-9b77-4128-bd95-1e6c16c09911；保存的远程终态、正式收集记录和结果共同显示科学进程 exit 0，产物被收集，所属 runtime/kernel 随后释放。不能把此前独立的 metadata 探测当作这个科学事件。[执行链与结果][C0]

五折训练再加一次全量 build，共 6 个网络构造，累计 build 输入 16,665 行；验证 forward 5 次、3,333 行；AUC 计算 6 次，其中 pooled AUC 又使用同一批 OOF 预测，所以 AUC 的累计行数为 6,666。这个计数没有创造第二套验证样本。预处理累计 45 个步骤、29,997 个 row-step；保存的 nominal dense product 计数为 99,990。0 optimizer step 和 0 新 agent call 的说法与驱动调用路径一致。[保存结果][C1]

最终全量网络为 9 → 3 ReLU → 1，34 个 Float64 参数、19 个非零参数；上游 size 计数器另报告 pre_values=34。CV AUC 为 0.9267693756411562，pooled AUC 为 0.9097471665472306。保存比较记录中五折 AUC、最终网络 34 个参数字、预处理 canonical JSON 均与公开参考相符。[比较结果][C2]

### 2.2 兼容环境和作者环境不能合并

协议事前选择 OFFICIAL_COMPATIBLE。作者 pin 与本次实际 Python、NumPy、pandas、SciPy、PyArrow 版本不同；本次实际为 Python 3.13.18、NumPy 2.4.6、pandas 2.2.3、SciPy 1.16.3、PyArrow 23.0.1。原始比较代码保留了严格内容检查，而不是因运行结果不符再放宽参考数值。[数值环境][C3]

REFERENCE_COMPARISON 中 upstream_pinned_test_passed=true 是对内容检查的结果，不能脱离 mode_chosen_before_execution 和环境记录显示成“作者锁定环境复现”。入口已经解释了这个边界，故本审阅不将其登记为实现 bug；任何新的总览都应同时展示环境模式。

作者没有发布完整 OOF logits 供逐元素比对。AUC 一致与最终参数字一致不能补出不存在的作者 OOF 向量。因此可以写“公开可比内容符合”，不能写“3,333 个作者 logits 已逐字独立复现”。[比较范围][C2]

### 2.3 这是规则编译和闭式统计，不能等同于无数据学习

fixture 的 build 读取 X 和 y，使用领域规则、标签条件下的阈值/间隔与平滑类别比例生成网络。没有梯度优化器并不等于没有标签、没有统计估计、没有人或上游 agent 的语义先验。静态 contract 检查也不是对任意 Python 程序“绝无拟合行为”的一般证明。

网络的第一个相关隐藏量是 ReLU(2·international_plan + s1 + s2 − 2)。它在 international_plan 门控后形成两个 ramp 的和；数值可超过 1，不能随意称为饱和 Boolean OR。实际预测还依赖完整预处理和输出层，不应把一条可读规则当作全部模型的证明。[原始 fixture][C4]、[原始 forward][C5]

这条路线的可迁移成果是：当假设已经明确、算子语义可表达时，可以把规则及统计量编译成小网络，保存预处理、参数、执行器和比较目标，使其可重放。尚未解决的是从新的用户轨迹发现正确假设、处理与旧规则冲突、控制重复来源，以及在真实 Cell 环境中测量净收益。

### 2.4 成本不能借用成 foundation model 训练速度

保存的科学结果快照 CPU 为 1.575848 秒；包含后续归档/fsync 的 main guard wall 为 1.946608988 秒，runner wall 为 2.530075073 秒，最大 RSS 为 180,348 KiB。驱动用 monotonic 时钟记录 guard elapsed，不能把它当作 CPU 时间。它们对应不同记账边界，不应相加为同一流程的额外时间。实际设置包括单 CPU affinity、线程环境限制和明确 RLIMIT；该云接口没有 1 GiB cgroup 的证据时，不能用请求配置替代实测约束。[完整成本和资源解释][C0]

这个秒级结果没有计入发现规则的上游研究成本，更没有和同目标、同数据、同质量、同硬件的 BP 训练做本次对照。它证明的是这次固定程序的运行成本。

## 3. Twig：参数链真正重建，行为与质量仍然独立

### 3.1 实际生成了什么

上游固定为 k-oconnor/WSPL 的 a6136debe19d6bb1dc52828bebac1597322370e2。ROG 的一次原版 replay.main 从零 bank 开始，完成 46 次 compile_edit、46 次 apply、5 次 keep，并核对 51 个发布的中间/最终 artifact 身份。apply 内部再次调用 plan，因此真实 plan 为 92 次，而非只看外层源码得到的 46 次。保存的计数明确分开了初始计划与 apply 内部重算。[结果和调用范围][T1]

最终 26 个 Float32 数组共 1,479,938 个参数字，38,011 个数值非零，负零为 0；最终 artifact 身份为 196c9b6c4e598830d889d2c12190a4a888a1595d33facb027d00ba02210b69ea。历史 turn 13 的被拒绝 edit 没有完整公开源码，记录明确没有重建该 turn。51 个成功/keep 身份不等于完整重放了所有历史尝试。[发布身份范围][T0]

真实 job 1a29bd0974b-d253-78e4 已保存为 succeeded、exit 0、terminal publication confirmed。外层 receipt、708 字节 stdout、0 字节 stderr 与结果链相互对应。本次参数重建不是仅写了一个计划或展示作者结果。[权威终态][T2]

### 3.2 确定性重建不等于模型执行

这次 parent graph 的类型是 opaque Go transformer v1。驱动实际对参数 bank 进行编译、计划、应用与重建；scientific_forward_calls、games、gradient_steps、optimizer_steps 均为 0。因而它验证了参数构造语义和 artifact 身份，没有验证这些数组如何通过具体 attention、LayerNorm、tokenizer 或推理 runtime 产生策略行为。[完整驱动][T3]

另一个保存的独立核验用标准库从稀疏值、索引和形状恢复 Float32 字节，并核对 packed tensor/artifact 身份；它保留了零值与 signed zero 语义。这是有价值的参数保存/恢复证据。本审阅读了该核验程序和 receipt，没有再次下载其大型最终权重包，也没有重新计算 1,479,938 个参数字。[核验实现][T4]

对 HIA 的启示很具体：编辑程序必须绑定父对象、形状、dtype、旧值/目标值、计划及真实 apply 的资源成本；收到完整 byte-level artifact 之后，仍须通过真正推理路径的行为验收。语法正确、程序可终止、参数身份正确与“修改有用”是四个不同的判断。

### 3.3 公开游戏记录重算没有新增样本

9 个原版离线 checker 成功重算了历史数据，结果明确 new_games=0、neural_forwards=0、new_scientific_outcomes_generated=0。旧 Transformer 的 4081/6000 胜局计数是读回作者记录，不是本次又跑了 6000 局。[离线范围][T5]

保存统计也没有给出所有任务上 Twig 一致胜出：Go 的五个 session 均值为 Python 51.01%、Twig 48.16%；Seaquest 对应均值为 literal 21.4974、Twig 46.9046、Python 46.652。Go 的 leave-one-session 组合中，Twig 更高 7 次、更低 18 次；这 25 个组合复用原 10 个 session，不能当作 25 份独立样本来扩大显著性。[原始 checker 输出][T6]

因此可保留“公开记录可以重算”，不能由这些重算声称新增独立效果、低方差的普遍优势，或 Hepta 平台上的新结果。

### 3.4 成本与数值兼容性

实际环境为 Python 3.14.4、NumPy 2.3.5，作者 NumPy pin 为 1.26.4；允许范围和全部 51 个精确身份校验在运行前声明。参数链兼容成立不等于锁定环境逐项一致。

保存记录给出归档后 CPU 17.967105915 秒、main wall 17.979410782 秒、bootstrap+main 18.098179599 秒、最大 RSS 651,668 KiB。421 条调用事件和两层 plan 计数用于避免漏掉重复工作。原请求中的 CPU/内存配置应与运行期实测分开：unit 被卸载后查询到的默认 infinity 不证明运行中曾有或没有特定限额。[资源与成本边界][T0]

## 4. SCAN：真实 BP 负对照成立，普遍优势结论不成立

### 4.1 资产与监督问题被正确区分

上游固定为 Gen-Verse/Weight-Intelligence 的 297c24db4b63c09a78d3552ac5f90865eaf95c9a，公开实例为 ncc5c260f / addprim_jump，803,975 个 Float32 参数。父模型、65 条 experience、原评分集合和 forward 都以独立身份绑定。归档任务仍用 wrsi schema，当前 builder 用 weightcode schema；驱动没有伪造 active-instance 注册，因此这是固定数学程序的独立驱动，不能叫作原 CLI 全链无修改复现。[资产核验][S1]

原预训练切分有 11,670 行，其中裸 jump 重复 1,467 次；本次只拟合 1 条 jump 经验和 64 条旧命令。父模型在这 65 行上的交叉熵已约为 5.2345097146e−9。它在窄经验集上几乎没有残余损失，但在组合命令上可能仍然失败。一个局部监督目标达到近零并不能推出目标分布上的组合能力，也不能反推出 BP 对更充分监督无效。

### 4.2 实际运行的是哪一种 BP

四个支持集分别为 full 803,975 坐标、embedding+head 3,079 坐标、new-row 128 坐标，以及直接编辑同坐标的 same257。每族两个学习率 0.001、0.01，各 10 步、seed 0、全批量 Adam；共 8 个候选，80 次实际 backward 和 optimizer update。选择规则在父模型与两个候选中最小化“训练 CE、改变坐标数、固定序号”，base 的序号为 −1。[冻结协议][S2]

完整 driver 调用原版 seqgrad.adam_checkpoints。原版 scanrefs 的 SCAN 合同明确 lifted relative-Frobenius norm limit；因此不能把另一个 seqskill generator 的范数投影要求错误套用到这个 SCAN 对照，并据此制造“漏掉原规定裁剪”的 bug。真正的差别是预算、网格、dev oracle 与训练 CE 选择器，入口已明确列出。[原始 SCAN 合同][S3]

保存的候选算术独立交叉检查得到：full、embedding+head、new-row 均选择 base；same257 选择 LR 0.01 的第 10 步，CE 为 4.0882670582e−9，子模型身份为 b8a739d58095a2d6c170b67b76012a68129a470626c72eaacb00795555dd86ce。所有 8 个候选及未选中候选的参数身份、损失仍被保存。[冻结选择][S4]

### 4.3 必须保留失败事件的边界

最初计划的 2,400 更新网格没有完成。外层中断发生在首个完整 300 步轨迹返回之前，原版只在内存计数，精确部分步数已经不可恢复。中断记录保留 null/unknown；“尚无完整候选”不等于“没有执行过任何梯度”。[原网格中断][S5]

后续 reduced 进程确实完成 8 个候选和全部 80 步，但它的训练加原始 final-score 流程仍因预算 alarm 以 returncode=1 结束。其最终 base NumPy forward 是 attempted，未计为 completed。不能用最终总报告的 completed_bounded_short_run_comparison 字段把这次原始进程改写为 exit 0。[最终分阶段结果][S6]

独立并行 readout 在训练尚未全部结束时，只读取已冻结的逐族选择；它明确放宽了原来进程外“全部选完才构造测试”的顺序，并保留了无效重复 base 计算和中断。没有证据表明它向固定 fitter 回传测试分数，但也不能再声称所有进程都遵守原来的全局顺序。[并行 readout 协议][S7]

### 4.4 变更模型确实被另一次完整评分

最终 same257 评分是一个单独冻结、单独启动、exit 0 的事件。执行前逐项核对父模型、257 处旧值/新值、完整子模型、原测试集合和 base 预测缓存，然后在原 desktop NumPy 2.5.4 环境调用原评分器。保存账本含 15 组 begin/complete，累计 3,568 行；本次审阅逐行核了这些计数。没有新增 base forward，没有梯度、更新或候选再选择。[readout 源码][S8]、[逐调用记录][S9]

结果为：

| 模型 | 新组合 exact match | 旧组合 exact match | 结果来源 |
| --- | --- | --- | --- |
| base | 0/2568 | 996/1000 | 同参数、同测试身份的既有缓存 |
| full / embedding+head / new-row 的固定选择结果 | 与 base 相同 | 与 base 相同 | 三族均选 base；没有额外宣称三轮全量推理 |
| same257 的固定训练候选 | 0/2568 | 996/1000 | 新的 15 次完整原 NumPy 前向 |
| 发布的直接 WSP 子模型 | 2563/2568 | 996/1000 | 此前公开程序重放的保存结果；本轮没有重新发现 |

same257 的新组合 token accuracy 从 0.8759410696 降至 0.8737912124。它证明这个已固定的短程局部拟合目标没有带来组合 exact match 收益，不能把七个未完成全量测试的其他候选一概称为质量失败。[最终结果][S6]

### 4.5 同坐标不是等信息、等几何或等目标

直接 WSP 与 same257 改动支持集相同，但 L2 改变量分别为 9.7396017 和 0.0742797，更新方向余弦为 −0.1187274；head.bias 的对应绝对改变量为 9.0942537 与 0.00240159。只控制了可修改位置，没有控制修改幅度。[编辑几何][S10]

直接程序还使用语法知识和模型探测；保存报告列出其历史查询输入与全部 1,000 个旧测试输入、299 个新测试输入相交，而 BP 只拟合 65 个经验标签。未使用测试标签不等于从未接触测试输入，也不等于新的盲测。目标、信息、范数、查询量和选择器差异都使“唯一变化是优化算法”的因果解释不成立。[信息范围与强基线缺口][S0]

作者完整 8 点/族与 dev 选择、规则生成监督、多 seed、多检查点、相同修改幅度的对照仍未完成。这些是推广结论的真实未决条件；它们不是把已声明的小范围实验冒充 bug 的理由。

### 4.6 已知成本、未知成本与数值变化

| 阶段 | 实际记录 | 解释 |
| --- | --- | --- |
| 首轮大网格 | 观察 wall 563.7678 秒；部分 forward/backward/update 数未知 | 不可补记为零，也不可从全成本中删去 |
| denormal 诊断 | 2 次 backward、0 update；开启 flush 前后梯度字节不同 | 独立固定输入诊断；不是额外训练候选 |
| reduced 训练加未完成评分 | wall 421.9612 秒、CPU 317.9942 秒，returncode 1 | 80 步和 8 候选完成，后续评分中断 |
| 原 CPU 事件范围 | 总 wall 1187.7984 秒，小于原 1200 秒预算 | 包含前序部分，不可再与所有子项重复相加 |
| 并行评分中断 | 最后持久值 20 个完成调用 / 4,848 行，21 个尝试 / 5,104 行 | 在途调用终态未知；这些已消耗计算必须保留 |
| same257 新评分 | 进程 wall 42.8375 秒、CPU 42.2056 秒、exit 0 | 完成固定候选评分；结果内更早的计时快照另存 |

CPU 训练显式开启 denormal flush，NumPy 评分没有把该变化隐藏成作者原始锁定环境。两次诊断损失相同，梯度存在极小字节差异；保存记录保留了这一事实。本审阅没有进行新的数值运算来把这种差异转换为普遍稳定性结论。[诊断和失败记录][S11]

因此，这组材料不能产出可信的“编辑比 BP 快多少倍”的端到端比率。分母既不是完成的最强 BP 基线，分子也没有包括语义分析、程序发现和历史模型查询的全部成本。

## 5. REA 与 Exploring WSP：证据合同有价值，语义发现仍是下一层

REA 上游固定为 morluto/rea 的 70d8c2d7903403051cc4e61c282bcb37624488f7。本审阅读了完整 ModelArtifactProvider、ModelHeaderReader 和 SafetensorsHeader。provider 实际检查选择文件/descriptor 状态、格式、shape、dtype、范围和资源预算；full-file 模式流式读取全部内容以得到身份，但不会解释张量值、执行推理或验证模型能力。[provider 原文][R1]、[模型文件合同][R2]

这一区分在实现中是显式字段：tensor_data 为 not-interpreted；只读 header 时 full-file identity 未知；被中断后的部分观察保留已完成声明，但不声称已经完成最终文件身份核验。量化格式的多版本歧义、未知 dtype、未覆盖张量范围也保留 unknown，不能因为文件名看起来像某个模型就补全语义。

同样，reconstruction coverage 需要相应范围的实际证据。一个接口具有同名 handler、某个后继测试成功，或保存过一份全文件 hash，并不证明所有传递依赖、运行路径和效果都已经被覆盖。[coverage 合同][R3]

原移植报告提出 ArtifactBinding、SemanticSlice、Hypothesis、EditPlan、EvaluationBinding、Decision 六类合同，是合理的 Hepta 设计输入；它们是建议，不是已接入生产的 API。四臂 parent / A / B / AB 可以记录交互项 I = V(AB) − V(A) − V(B) + V(parent)，但表达式本身不构成独立实验、因果干预资格或分布外保证。[移植设计][R4]

Exploring WSP 的固定 publication inventory 记录作者指定 commit 只含论文 PDF，原审计也指出 runner、完整输出和若干评估配置不可得。本次只核了快照内的报告和库存，未再次下载论文或运行模型。因此，本审阅不把该报告转述的单模型性能提升认定为新独立复现；它可以帮助提出局部编辑假设，不能填补 Hepta 运行时和新样本的证据空白。[Exploring 原源审计][R5]

## 6. 对用户原目标的具体影响

### 6.1 权重编辑可作一条训练/适配路线，尚无依据整体替换 BP

这四组材料覆盖了不同问题：规则已知时的参数编译、发布编辑脚本的回放、受限监督下的短程优化、模型文件的可追溯观察。没有一组完成从任意用户任务、任意 agent 轨迹自动确定正确局部编辑并持续提高整个系统的过程。

更实际的组合是把候选生成器分开：规则明确的 Cell 可用程序化编辑；固定特征 readout 可用有完整来源统计的闭式/增量方法；表征学习仍可用 BP；都交给同一套父对象、真实来源、效果、资源和部署验收合同。这里是从现有证据推导的工程建议，不是本快照已经落地的功能。

比较训练时间时至少要明确是否包含教师查询、轨迹捕获、假设发现、编辑/拟合、候选选择、验证、发布及推理开销。只报某段 edit 或 solve 的秒数会漏掉产生正确假设和验收它的成本；Twig apply 内部重做 plan 和 SCAN 被取消的调用都表明“源码外层看上去只做一次”不足以记账。

### 6.2 HIA 的价值在可执行、可约束和可复验的编辑合同

Twig 给出了可重放参数修改的实例，CoreTab 给出了规则到确定性网络的实例；REA 展示如何保留未知范围和部分观察。这些可以帮助 HIA 设计以下实质接口：

1. 绑定真实父模型与实际执行器，不用张量名字或 header hash 冒充参数身份。
2. 精确声明读写坐标、旧值/新值、shape、dtype、数值模式和资源上限。
3. 将 prepare/plan 与实际 apply 的重算、取消、失败分开计数。
4. 保存局部假设、其来源与适用域，不能只保存通过的参数。
5. 把结果交给完整推理路径，验证当前 source、行为输出、旧能力保留及部署采用。

语言能保证这些边界更清楚；语言本身不保证假设正确或目标可达，也不使不兼容的 Cell 自动形成有用 Circuit。

### 6.3 Circuit 需要直接测量组合后的价值

这些材料没有新增去中心化用户流量，也没有测到 Cell 数量增加时整个任务收益自动上升。局部预测精度、参数重建或训练损失改善都不能替代组合策略的完整目标。一个 Cell 被路由选择的概率、通信/调用成本、终止/abstain 语义及它对后继行为的影响，都属于组合验收的范围。

因此，将本次成果接入 Circuit 时，最小可交付物仍应是“一个真正安装并可调用的受限子模型，在固定父策略、固定输入来源及完整任务目标上有可追溯结果”。当前研究不替此前生产侧的 published/installed 区分、多代原始 anchor、来源撤回闭包和 runtime owner 作新证明，也不把参数 hash 当作来源继承。

### 6.4 Proof-of-useful-work 要区分做过工作和产生有用工作

CoreTab 的调用账本、Twig 的参数链、SCAN 的 durable attempt/completed 计数，可以证明某段具体计算发生并绑定结果。它们不能单独证明结果对新用户有用、教师输出正确、样本没有重复计奖、来源撤回后仍合法，或部署系统确实使用了这个结果。

对原目标而言，这批材料最直接的价值是加强“工作证据”与“效果证据”的接口。是否有用仍须由事前指定的任务分布、完整成本、来源约束及真实部署输出决定。将原 WSP 历史公开测试成绩直接当作链上 Cell 贡献，会跨过尚未建立的证据层。

## 7. 必须保留的未决项与发布用词

| 项目 | 当前已知 | 仍不能声称 | 合法的下一步范围 |
| --- | --- | --- | --- |
| CoreTab | 固定 fixture 成功，兼容环境 | 作者完整锁定环境、未公开 OOF 字节、新发现规则 | 保存环境模式、可比字段和真实调用边界 |
| Twig | 51 个参数身份与真实重建进程 | 新推理/新游戏、opaque graph 的行为正确 | 接实际执行器后另行资格行为；不改现有成功记录 |
| SCAN 原进程 | reduced 参数完成，原评分进程 exit 1 | 一次全程 exit 0、未知首轮工作为 0 | 总览逐阶段呈现，不吞掉失败或重复成本 |
| SCAN 比较 | 一候选新评分；三族保留 base 的缓存 | 全 BP 失败、等预算/等信息因果比较 | 若今后获授权，预先规定强基线与信息/幅度控制；本次不启动 |
| REA | 文件与声明合同，部分未知范围显式 | 模型语义、部署、Hepta 已完成移植 | 在真实 owner/执行器边界使用证据合同 |
| 原始系统目标 | 可编译候选、可保存工作记录 | 用户越多自动变强、全部 blockers 关闭、新 foundation model 已成 | 按实际来源、组合价值、安装采用逐层闭环 |

没有必要为了得到整齐的 PASS，把历史 FROZEN_NOT_EXECUTED 协议、ASSET_AUDIT 的准备阶段说明、TRAIN_SELECTION_LIMITATION 的原计划或 SAVED_CANDIDATE_VERIFICATION 的评分前 unmeasured 字段改成后来的终态。这些文件是有时间边界的原始材料。正确做法是在入口明确指出后续哪份结果完成了哪项工作，保留原记录。

本审阅没有启动新的云资源、模型、Rust gate 或科学试验。此前 Linux 组合验收的 49 PASS / 1 TERM / 7 未开始属于另一份取消证据包，不因本报告的研究重放成功而获得平台 PASS。后续 §9A/§9B overlay 也不能因此被记为 Linux 已验收。

## 8. 可发布审阅材料

- 本报告：完整独立静态审阅与结论边界。
- SOURCE_READBACK_V1.json：94 个固定 blob、实际字节、SHA256 与路径。
- EVIDENCE_CROSSCHECK_V1.json：22 项保存记录交叉核对及其输入身份。
- audit_saved_records_v1.py：只读取保存 JSON/JSONL 的复核程序。
- sources/：本次固定取回的 94 份关键材料；并非全部 research 增量。
- raw-fetch/、FETCH_PLAN.json、FETCHED_INITIAL.json：实际取回过程与计划范围。

所有“实际实验结果”均指这些固定材料所记录的原执行；本次审阅者只新做了字节身份核验、代码阅读和保存记录的算术一致性检查。

[C0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dc6deeb06c42da6d304a80c97817fe3ef43f577a/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/README.zh.md
[C1]: sources/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/replay/outputs/RESULT.json
[C2]: sources/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/replay/outputs/REFERENCE_COMPARISON.json
[C3]: sources/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/replay/outputs/NUMERIC_PROFILE.json
[C4]: sources/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/inputs/fixture/program.py
[C5]: sources/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1/inputs/source/corewsp/network.py
[T0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dc6deeb06c42da6d304a80c97817fe3ef43f577a/research/wsp_twig_replication_20261221_0b80/README.zh.md
[T1]: sources/research/wsp_twig_replication_20261221_0b80/transformer/RESULT.json
[T2]: sources/research/wsp_twig_replication_20261221_0b80/transformer/ROOT_SCIENCE_STATUS.json
[T3]: sources/research/wsp_twig_replication_20261221_0b80/transformer/run_transformer_once.py
[T4]: sources/research/wsp_twig_replication_20261221_0b80/transformer/verify_collected_outputs.py
[T5]: sources/research/wsp_twig_replication_20261221_0b80/checks/RESULT.json
[T6]: sources/research/wsp_twig_replication_20261221_0b80/checks/stdout.log
[S0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dc6deeb06c42da6d304a80c97817fe3ef43f577a/research/wsp_scan_backprop_comparison_20261221_a467/README.zh-CN.md
[S1]: sources/research/wsp_scan_backprop_comparison_20261221_a467/ASSET_AUDIT.json
[S2]: sources/research/wsp_scan_backprop_comparison_20261221_a467/FROZEN_REDUCED_CPU_PROTOCOL.json
[S3]: sources/research/wsp_scan_backprop_comparison_20261221_a467/upstream/weightcode/baselines/fit/scanrefs.py
[S4]: sources/research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/SELECTION_FROZEN.json
[S5]: sources/research/wsp_scan_backprop_comparison_20261221_a467/CPU_GRID_INTERRUPTION.json
[S6]: sources/research/wsp_scan_backprop_comparison_20261221_a467/FINAL_COMPARISON.json
[S7]: sources/research/wsp_scan_backprop_comparison_20261221_a467/parallel_readout/PROTOCOL.json
[S8]: sources/research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/readout.py
[S9]: sources/research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/FORWARD_LEDGER.jsonl
[S10]: sources/research/wsp_scan_backprop_comparison_20261221_a467/EDIT_GEOMETRY.json
[S11]: sources/research/wsp_scan_backprop_comparison_20261221_a467/DENORMAL_DIAGNOSTIC.json
[R0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dc6deeb06c42da6d304a80c97817fe3ef43f577a/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/README.zh.md
[R1]: sources/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/rea/source/src__model__ModelArtifactProvider.ts
[R2]: sources/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/rea/source/docs__model-artifacts.md
[R3]: sources/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/rea/source/docs__reconstruction-coverage.md
[R4]: sources/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/REA_Hepta_Transfer_Contract_ZH.md
[R5]: sources/research/hepta-wsp-rea-and-exploring-contracts-20261221-0b80-r1/Exploring_WSP_Primary_Audit_ZH.md
