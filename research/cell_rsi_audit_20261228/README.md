# Hepta Cell 与 RSI：2026-12-28 全仓截面审计和实现增量

研究日期按 America/New_York 计。固定主线 `6f9c1d5adba582098378573a56cee66a112c15ec`；重点研究分支 `research/seven-cell-robust-credit-f6484b50` 固定到 `f564ad396e3142fa306b6a40305c6c24b33f539d`。新增交付分支 `research/cell-rsi-20261228-6b832395`。

## 对三个核心问题的回答

**可以把 Cell 建成 Hepta 的基本执行、学习和演化单位；现有代码已具备相当一部分基础。当前实证不支持已经实现一般 RSI，更不支持全面超过现存 Agent。** 判断 RSI 必须看到改进器自身在相同父代、同样可见信息和总预算下，持续提高后续新任务的学习效率。参数改变、规则被改写、生成多代版本和工程加速是不同成果，需要分别计量。

**建议统一 Cell 生命周期与 ABI，保留多个互补核模板及七个功能族。** 一个共享接口可以承载语义表征、时序动力、精确检索或规则。接口统一不要求所有角色共用同一权重和更新规则。当前七族、11 角色、17 个允许绑定、实例数量、执行分区数是不同概念。增加实例和分化表型应由共享干扰、可见路由信号及独立任务净收益决定，生物学没有给出软件必须恰为七类的定理。

**现有 framework 可继续承载，优先重构宿主接线、状态与角色/核绑定以及学习数据契约。** 保留已经实现的持久 owner、证据来源、预算、权限、撤销、独立评价和恢复机制。研究分支的 typed kernel、role seal、混合日志和信用队列值得整合，不能重复把它们当作尚未实现。完整 HIA 数值/学习后端与生产普通请求闭环仍须单独验收。

完整论证及条件性证明见 [ARCHITECTURE_AND_THEORY.md](ARCHITECTURE_AND_THEORY.md)，逐族研发出口见 [SEVEN_CELLS.md](SEVEN_CELLS.md)。

## 审计覆盖与边界

本轮重新从固定 main 枚举全部 Git tree、读取 blob 并做有界文本扫描，保留可复查清单。使用前轮 `inventory.py`，没有把旧清单直接当作当前结果。

|项目|本轮数量|
|---|---:|
|tracked entries|22,563|
|blob 总字节|392,412,443|
|UTF-8、无 NUL、至多 4 MiB 的文本文件|21,859|
|扫描文本字节|244,002,055|
|二进制或超出文本阈值条目|704|
|cell/HCSN/HIA/plasticity/self-improvement 相关命中文件|2,725|
|远端 branch head 快照|6,059|

主要目录 codex-rs 10,424、research 8,970、tools 1,402、qualification 683。源码后缀包括 Rust 6,975、Python 2,800、HIA 30、hiaasm 1（基线时）。这些数量不能换算为能力完成度或 HIA 迁移百分比。所有路径扫描不等于逐行语义审阅了 6,059 个分支的全部历史。

[清单摘要](inventory/SUMMARY.json)、[完整路径及对象分片清单](inventory/TRACKED_FILES.parts.json)、[相关文本](inventory/RELEVANT_TEXT.jsonl.gz)、[远端 heads](inventory/REMOTE_HEADS.tsv.gz)。完整清单按 manifest 顺序拼接后与原 gzip 字节相同，解压得到全部 22,563 条记录；分片遵守现有 512,000 字节 blob 上限。重点精读 Cell/Agentd/owner/plasticity/host-invocation/HCSN/native 链路，以及最新七细胞研究代码与 REG125–REG130 的关键结论。

## 必须纠正的版本判断

七细胞分支相对前轮审计的 `7488adebb05bac1311e23cb5fd7c03a99655972e` 前进了 **327 个提交**。早期 PRESENT.md 和前轮主线缺口保留其历史意义，不能代表当前分支。

|能力|固定 main|最新研究分支|
|---|---|---|
|Cell 语义角色|11 个描述角色及度量/分化契约|7 个 CellFamilyV1 与真实 `bind_role`、role seal、已提交决策度量绑定|
|可替换状态核|`CellDefinitionV1.native` 固定 SparseConfig|`CellDefinitionV1<K>`、sealed typed kernel/checkpoint、Sparse/Temporal 混合分区|
|信用与训练队列|生命周期及普通学习 façade；生产调用主要缺失|Credit/HistoricalCredit/TrainBound/TrainForecast 实际进入有界队列|
|七分区执行|已有生命周期/owner 基础|有真实 CellPopulation/Agentd 决策接点；早期七分区都是 Sparse，不能冒充七种异构算法|
|普通生产入口|runner/provider 半组合会拒绝 canonical 请求|受控签名 A/B/C/冷读链已运行；默认 CLI 仍缺独立授权 host 组合|
|Rust 资格|本轮针对所改源码重新运行标准 gate|分支 REG119 报告 478 pass、13 默认 skip；这是该源版本的历史回执，不转用于本轮代码|

关键实现固定链接与 blob SHA 在 [SOURCES.json](SOURCES.json)。检查结构、签名、内容身份和实际因果收益必须分开；有 role seal 不意味着角色产生了智能能力，有签署信用也不自动识别因果贡献。

## 最新实验对 RSI 判断的约束

以下来自固定研究分支的源码/报告审阅，不冒称本轮重跑：

- REG125 八代：双层继承在实际 C 上 3250/4160，冻结零代 3225，逐代直接候选 3260，强 ExtraTrees 3265。相对零代有所改善，仍不足以证明超过强基线。
- REG125_TIE：外层份额始终未跨过三票多数决策的边界；继承外层与重置外层在所有被比较位置完全相同。替换 B/C 标签也无法识别外层继承优势。这是改进器未改变决策面的问题。
- REG129：固定已见的 6720 条记录，精确无放回重分 B/C。双层继承期望正确数 3268.692，ExtraTrees 3273.407，差 −4.715736。该诊断不是新的盲测，也不是两个独立重新采样总体的一般定理。
- 最新服务成本配对的均值约 10.587→9.318 秒，8 个批次均超过 4 秒；首次到 B 前均值 5.183 秒。仅优化末端某个数值核或事后扣除付款时间，不能自动关闭原 16 路/4 秒交付门。
- REG130 提出按批生成只读空库模板、各路独立私有复制的比较，仍保留完整初始化、传输、签收和冷读成本。计划本身不记为已完成结果。

因此应先确保新改进器有可改变输出的表示能力、获得合法且有用的反馈，并把外部强基线纳入同信息同成本比较。没有必要为“再运行更多代”重复一个已被证明动作等价的外层。

## 本轮已经落地的增量

### T4 原始 HIA 源码恢复

`native_reference/prepare.py` 读取的 `kernel.hiaasm` 在主线缺失，实际运行得到 FileNotFoundError。已从原提交 `ba07f07097de1d64331057398fdab0dce1e9a08f` 恢复 4205 字节源文件，SHA-256 `e18fc0e6fd7a068e556eed8a10db67a82705880eb37b2671d4d13ffc3f85fa27`。原 SOURCE_LOCK 的 14 个成员、prepare/qualifier 和保留 ELF 均未更改。

恢复验证通过：生成 protocol/workload 与原始冻结字节相同；10,337 次原生返回精确匹配，126 个非法输入子进程按原合同终止，0 mismatch。整个恢复回归约 2.505 秒，不是新训练。已推送 `7d0424b577efd7af7eda8ba06b625cc2ca92fcd9`。见 [恢复来源与回执](../cell_system_review_20261227/t4/source/native_reference/recovery_20261228/README.md)。

### HIA 原生 φ 与指数差商

新增 [`native_phi_20261228`](../../tools/hcsn/native_phi_20261228/THEORY.md)，解决零输入、相等率和近等率的稳定系数计算。对 Q24 表示的 x∈[0,16]，机器码内计算 `φ(x)=∫₀¹exp(−tx)dt` 及 `D(a,b)=exp(−min(a,b))*φ(|a−b|)`，无需直接将两个接近的指数相减再除以小率差。

Q30 输出包含真值的区间；全输入算法证明给出 φ 宽度至多 102 words、D 至多 294 words，并界定 u64 不溢出；对角线返回与原 exp 核相同的区间。算法证明与编译器到机器码的全输入精化证明不同，后者未在本轮建立。

新 ELF SHA-256 `94c4e1eacb98f6313dc9f16b5f0792dfec1ed5fb038c13078c62cbb053d25488`。实际 8,849 次新核返回，另 6 项非法输入拒绝；有理数夹逼、对角线和边界检查保留。连接原 renewal ELF 后，三条 64 步轨迹有 384 次状态核返回并实际回灌，最大观测误差约 8.95917e−7。规定通道/时长范围上，独立推导支持无限步误差上界 `434125/(12*2^30)<3.37e−5`。通道准备、区间组合和评价仍在 Python，未修改生产模型或训练。

根审阅程序独立重建全部 8,849/384 返回配对、192 步系数、状态和误差递推。完整日志最大 D 宽度为 **186**；原 grid 报告的 182 仅覆盖 grid，不含 bridge。两者均小于 294。首轮审阅器未处理最后 terminal 记录的失败保留，修正解析后通过，没有重复硬件执行。见 [NATIVE_PHI_REVIEW.json](validation/NATIVE_PHI_REVIEW.json)。

### 完整通道输入的 HIA cell 数值更新

后续新增 [`native_cell_step_20261228`](../../tools/hcsn/native_cell_step_20261228/THEORY.md)，将上一步仍由 Python 组装的系数移入 HIA。入口只有 Q24 的 call、put、hit、duration 和打包的边界／ready 状态，共五个 u64；倒数、指数及差商、稳态、耦合、保守系数和两状态更新都在原生入口内完成。通道仍由外部准备，适用域为三个通道与两状态都在 [0,1]、时长在 [1/20,1]。这是明确范围内的完整 cell 数值步，不是完整模态编码器、梯度图或学习器。

新的 ELF 为 34,592 字节，SHA-256 `a6a995138ea1b7f8243a3bbd0bac96292a1b4f58e8dde83593e309a7da931f9d`。首次编译成功后冻结源，执行 2,599 个单步输入和六条 64 步真实状态回灌，共 2,983 次新入口返回；另运行原桥 1,152 次系数核和 768 次状态核返回，总计 4,903 次有效返回。17 例有理数包含性检查通过；10 个非法输入到达原生检查并 SIGABRT。科学包装器实际约 5.437 秒，内部资格程序约 5.254 秒，二者计时范围不同。

独立推导给出五个最终系数的 Q30 误差预算 319、133、393、319、321，单步统一误差至多 `877/2^30`。整数系数保留单位正方形不变性，收缩率至多 `122/125`，从相同初始表示出发，无限步误差至多 `109625/(3*2^30)`，约 3.404e−5。测得单步最大误差 2.88278e−7、六条轨迹最大误差 6.92201e−6，两条执行路线最大状态差为 `3/2^24`，不声称与旧桥位相同。

根审阅器不导入实现模块、不重新执行硬件，独立复算整数系数和状态，重放全部 4,903 次保存的实际返回；对 17 个输入另用 81／80 阶精确有理 Taylor 上下界复核实函数包含性。所有公开分片恢复后与原科学字节相同。见 [完整原生入口证据](native_cell_step/README.md) 与 [独立完整回放](validation/NATIVE_CELL_STEP_FULL_REVIEW.json)。

### Agentd 部分就绪时的准入修复

定位到真实状态变更缺口：塑性请求和部分 run 推进入口只核查了局部启动条件。已让它们复用现有 `automation_admission_ready`，同时检查关键持久存储、撤销流、必要端口、准入开关、服务可用性和生命周期；保留已有 run 的查询、取消和协调。四种缺失条件下，参数／拓扑请求经真实 owner 队列拒绝，五个相关持久文件字节不变；RunStart、RunAttachContext、RunMarkDispatched 同样拒绝推进。

七个 Rust 源文件已推送 `663628cea91a5e3cb97e5d025392bc716f03c0e1`。首次 focused build 暴露新测试中的未声明断言导入，修正后四项必要回归通过；第一次完整 gate 321 pass／3 fail／6 skip，三个失败来自本候选 CLI 尚未构建。随后从同一源码构建实际 CLI，标准 `just test -p codex-hepta-agentd --locked` 得到 **324 pass／0 fail／6 原有 skip**；`just fix` 与 `just fmt` 成功。全部失败和成功日志、JUnit 与格式化前后源身份均保留，未用外部旧 CLI 替代候选，也未删除失败用例。见 [readiness/README.md](readiness/README.md)。

源码正确性和主线集成仍分开核查。固定 main 已有一项文档政策冲突：原始 `QUALIFICATION_STATUS.json` 被路径规则禁止，同时旧 manifest 和验证器固定其原名／字节。此次没有改白名单、分类器或历史证据来使检查变绿；精确来源链及合规迁移要求见 [DOCUMENT_GATE_BASELINE.md](validation/DOCUMENT_GATE_BASELINE.md)。

### 普通入口的实际宿主组合出口

进一步精读 17 份研究分支源码与 4 份 main owner 基础实现，确认可复用 `with_published_committed_intelligence_v1(runner, open)`，由真实宿主按原 RunStart 打开 `{request, inputs, cell, evaluation}`，再组合产品策略、共享 terminal 和 panel learning host。该构造内部已经安装 runner，不能在当前 CLI 的 runner 安装之后再重复调用。当前 CLI 的 authority 三参数和 `--evidence-trust-file` 也不等于向 runner 注入 `ActivatedLearningTrustV1`。

尚未绑定的材料包括真实独立评价端、当前 root 签发的信任分发、Replay 许可、artifact writer lease、唯一 ledger／witness 及六个实际学习阶段适配器。它们同时涉及适配代码与宿主资源，补一个 provider 调用不能替代这些材料。这里只断言此次所审阅普通入口未绑定，不断言所有外部部署均不存在资源。未用 fixture 或自行签发信任构造表面闭环。

复用原 `reg127_entry.py` 对冻结 main 的 6 个文件运行 6 项内存 mutation 检查，对固定研究快照的 9 个文件运行 10 项检查，均 exit 0；这是源配置检测器的运行结果，不是 daemon 生产闭环。完整八步接线顺序、十层资源归属与代码／材料差别见 [HOST_COMPOSITION.md](validation/HOST_COMPOSITION.md)，精确输入与输出见 [ENTRY_CONFIGURATION_CHECKS.json](validation/ENTRY_CONFIGURATION_CHECKS.json)。

## 共享 stem 的实际实验、记忆瓶颈与原消费器复现

本轮新增的是与现有 `direct_stem` 输入合同直接绑定的诊断：采用原 `DirectProgram("smoke")` 的 37,212 个 F32 参数、两层宽度 64 的状态核，以及原构建器、加载器和检查后的前向接口。问题是：当两条历史的当前 observation 完全相同、正确决策却依赖早期线索时，共享表征是否还提供足够信息。相同配对共享噪声、查询和幅度，只有历史 cue 的符号不同；任何方法都不能读取配对编号、另一成员或真实标签。研究代码、证明条件和种子见 [METHOD.md](stem_aliasing/METHOD.md)。

原实验保留四项任务与六种表征的全部 24 项结果：当前观测、最近四步均值、全流均值、首线索 latch、真实时序 hidden，以及在查询处重置的 hidden。每项任务使用 64 个训练对和 128 个测试对，共 512 个训练例、1,024 个测试例，完整流累计 39,552 个事件。各任务重新拟合读出，所以跨窗口和新任务的比较是表征可解码性检查，不能叫零样本迁移。首线索 latch 是明确加入持久状态的任务知情构造；它是信息充分性的对照，不能据此宣称等成本架构优势。测试对内相关，独立抽样单位是 pair。

在声明的噪声模型下，完整历史的最优期望分类错误率为 0.125，当前输入已合并相反历史时为 0.5；对应最优 Brier 风险为 0.109375 与 0.25。证明依赖条件分布和可见信息边界，不依赖某种分类器。有限样本的观察准确率可以超过 0.875，不违反期望下界。当前观测与查询重置均达到随机错误率；原时序 hidden 在开发任务为 0.4267578125，其他任务仍接近随机。所有负结果都保留，不能将“能携带 state”直接写成“已学会长期记忆”。

随后只用开发任务追加因果定位：固定间隔 2 的训练数据，以同一额外开发流的前缀检查间隔 0 至 128，记录两层边界、ready、输出和最终 hidden。原权重、同一权重升为 F64、时间偏置减 2／减 6、输出增益乘 16，共产生 495 项阶段观测和 180 项固定读出结果。这个分析已经看过原来的未来任务结果，**不是新的盲测**；没有选择最好的候选后抹掉其他结果，也没有部署修改后的权重。

关键发现是，原 state 和残差在相同间隔 2 上能达到 0.125 下界，直接 hidden 却为 0.376953；间隔改为 4，前两者也降到 0.5。说明短窗口确有可用信息，但读出的长度校准不稳定。到间隔 96，两层 state 仍有约 4.2e-5／3.1e-5 的配对差异，hidden 只剩约 3e-8。间隔 128 的 F64 hidden 差异约 7.75e-10，已小于该轨迹 F32 对 F64 的约 1e-7 数值差。不过，非重置条件下没有观测到所有配对完全重合，不能把“难以稳定读出”升级为“信息已经全部消失”。慢化和放大候选同样没有解决跨长度分类失败。

条件推导进一步解释限制：第一层在 cue 后输入相同时，状态差遵循原三角仿射递推。由 `dt≥0.05`、ready 衰减率至少 0.5，得到幅度上界 `exp(-0.025n)`，最慢允许的 e-fold 时间为 40 个事件。第二层的输入受第一层历史影响，不能直接套用同一证明；这也不是有限长度分类风险定理。工程上应优先明确状态续接与重置、绑定模型及事件位置，再检验独立记忆读出和长度不变性；需要长期保持时，应另立可验证的 write/hold 或外部状态合同。详见 [CAUSAL_METHOD.md](stem_aliasing/CAUSAL_METHOD.md)。

真实执行分三层记账。Colab 走完同一 request 的 evaluate→plan→execute→inspect→collect，因 `COLAB_RUNTIME_NOT_TASK_OWNED` 拒绝，runtime/kernel 提交均为零；只释放本任务预约，未接管或释放外部 runtime。随后 ROG NumPy 与本地的原 24 项和新增诊断数值一致。为完成原消费器验证，在独立环境安装官方 CPU Torch 2.5.1+cpu、NumPy 2.1.3，下载 200,539,114 字节、展开 754,856,279 字节，合计低于 2 GiB；安装耗时 128.929 秒，剩余磁盘 58.7 GB，高于预留 25 GiB。没有下载模型或改变系统包。

ROG 原 Torch 加载并核验全部参数后实际执行，原实验耗时 3.678 秒、峰值 RSS 527 MB，因果诊断 2.119 秒，整个科学包装器 6.018 秒。hidden、七个 head 和所有 state 的跨后端 parity 最大差 2.98e-7。另用原 Torch 做四次前向的分块续接：hidden 最大差 7.45e-9，state 最大差 1.19e-7；查询重置的配对则精确相同。这关闭了本范围的原消费器与数值续接复现项，不能代替 session 身份、七族任务能力或 RSI 的验收。

这次没有训练共享干细胞本身：所有源权重保持既定解析构造，只拟合声明过的任务读出；权重干预仅在独立副本做开发诊断。因而最值得推进的是三项分开的验收：先确认历史进入状态且不会被调用方误丢弃，再确认任务所需信息在不同窗口仍能稳定解码，最后才评价学习规则能否改进未来任务。前两项成功并不推出第三项。真实递归状态每条序列为 1,024 字节，快窗口、全流统计及显式 latch 的保留信息和容量也不同；现有结果没有做等计算、等内存的优越性证明。后续实验应将状态增长、读出训练、反馈取得和检查成本共同计入预算，而不是只比较一次前向耗时。

跨后端差异也完整保留：原 24 项中，顺序敏感任务的时序读出错误率在 Torch 为 0.4970703125、NumPy 为 0.5，只差一个样本的 clean decision；原实验最大 Brier 差为 2.38e-12。新增 180 项期望分类错误率全部相同，但 Brier 最大差达 0.002244，不能声称所有指标一致。原始科学输出、源码／输入哈希、精确字节回收和生命周期见 [环境报告](stem_aliasing/ENVIRONMENT_REPRODUCTION.md)、[跨环境比较](stem_aliasing/rog/cross_environment_comparison.json)及[公开回执](stem_aliasing/rog/PUBLIC_EXECUTION_RECEIPT.json)。账号和端点日志仅在忽略的 private 目录，公开文件以 [PUBLIC_FILES.json](stem_aliasing/PUBLIC_FILES.json) 为准。

## 最新神经科学如何改变七细胞与干细胞选择

以下八份一手来源已列入 [SOURCES.json](SOURCES.json)。表中分别标注生物观测、计算模型和软件实验；最后一栏是待检验的 Hepta 工程假设，不能反向写成论文已经验证的软件设计。2026 年工作按已核实的公开日期列出，局部误差论文是已接受、提前公开版本。这里只做定向研究核查，不宣称穷尽神经科学文献。

|一手研究与日期|生物结果或计算证据|对七族选择的可检验软件假设|
|---|---|---|
|[Two parallel neural ectoderm progenitors](https://www.nature.com/articles/s41593-026-02433-7)，Nature Neuroscience，2026-09-18|小鼠谱系追踪与人多能细胞分化支持前／后两类早期神经外胚层祖细胞，具有不同谱系限制。|统一 Cell 生命周期和 ABI，同时允许语义、时序、检索／规则等不同核模板；按迁移和干扰实验选择共享程度。不能据此规定软件恰好两种干细胞或七种后代。|
|[Cerebellum-like sensory prediction connectome](https://www.nature.com/articles/s41586-026-10690-6)，Nature，2026-09-02|电鱼类小脑连接组、记录约束模型提示，多层连接和局部可塑性协作完成可预测感觉的抵消。|PERC 保存原始证据，PRED 输出预期及残差，CTRL／ACT 参与闭环；比较真实残差、打乱残差和无反馈控制，检查 LEARN 的信用信号是否有因果收益。|
|[Local errors through excitation/inhibition imbalance](https://www.nature.com/articles/s41467-026-79423-7)，Nature Communications，2026-12-08|计算模型提出定向抑制反馈打破局部兴奋／抑制平衡，以传送针对性的误差信号；不是 Hepta 已完成学习的证据。|LEARN 组合局部 eligibility 与全局调制，VERIFY 检查反馈来源、时效及受益；应比较定向、全局广播和打乱反馈，不能把有签名信用等同于正确因果归因。|
|[Plastic astrocyte networks](https://www.nature.com/articles/s41586-026-10426-6)，Nature，2026-04-22|清醒小鼠示踪显示，星形胶质网络选择性连接脑区，并在感觉剥夺后重组，拓扑可与神经元网络不同。|在快速任务消息图之外，检验较慢的资源／可塑性调制图；由 CTRL 和 LEARN 先承载并测其收益，不因“胶质”名称自动增加第八族。|
|[Orthogonalized hippocampal state machine](https://www.nature.com/articles/s41586-024-08548-w)，Nature，2025-02-12|小鼠海马长期成像显示，相似感觉但任务状态不同的表征逐渐分离；隐状态模型解释部分学习轨迹。|MEM 与 PRED 应区分 observation 和历史推断状态；以相同当前观测、不同历史的配对任务验收。本轮 stem 诊断是相关工程检查，并非复现生物机制。|
|[Loss of plasticity in deep continual learning](https://www.nature.com/articles/s41586-024-07711-7)，Nature，2024|人工网络持续学习实验观察可塑性下降；对少量低使用单元进行更新的算法在所测任务中维持学习能力。|LEARN 分别测旧知识保持和新任务学习速度；将选择性更新与保留全部、随机重置、从头训练比较，MEM／VERIFY 记录代价和回退，不将“能分裂细胞”直接记为改善。|
|[Lifetime tuning and continual RL](https://proceedings.mlr.press/v267/mesbahi25a.html)，ICML 2025|含实验的位置论文指出，用完整部署寿命调参会掩盖持续学习算法之间的差别。|VERIFY 隔离开发和后续未见任务，CTRL 固定总预算，LEARN 在冻结后评价可塑性；已经看过的未来任务只作诊断，不能换名再次充当盲测。|
|[Darwin Gödel Machine](https://openreview.net/pdf?id=pUpzQZTvGY)，ICLR 2026|软件 agent 修改自身代码，以编程基准筛选并保留候选档案；论文没有演示基础模型重训练或普适 RSI 证明。|把代码自修改 agent 纳入外部基线；分别测 ACT 的执行能力、LEARN 的改进器变化和 VERIFY 的独立未来任务收益，档案扩张或代数增加本身不算 RSI。|

据此保留 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 七个功能族作为当前可审计分工。生物学推动的是多尺度状态、异构核、局部学习与全局调制的组合，而不是确定一个神奇细胞数。新增类型应由现有角色／核绑定无法表达的合同、稳定的干扰模式及独立收益来触发；同一族可以有多个实例和状态表型。下一步应让七族共同通过有历史歧义、反馈延迟、分布变化和预算约束的闭环任务，再讨论扩大分化数量。
