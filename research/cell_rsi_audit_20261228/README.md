# Hepta Cell 与 RSI：2026-12-28 全仓截面审计和实现增量

研究日期按 America/New_York 计。固定主线 `6f9c1d5adba582098378573a56cee66a112c15ec`；重点研究分支 `research/seven-cell-robust-credit-f6484b50` 固定到 `f564ad396e3142fa306b6a40305c6c24b33f539d`。新增交付分支 `research/cell-rsi-20261228-6b832395`。

交付期间 main 持续推进，当前已审阅到 `d58520d330c6fe5e2c3a0eb58db904da898f3b6e`。新增主线按五次增量分别审阅 59、38、30、31、22 个文件，合入时保留原始 Git blobs 和 mode；首批见 [UPSTREAM_DELTA.json](validation/UPSTREAM_DELTA.json)，后续精确范围与结果见本文对应章节。原全文清单描述固定科学基线，增量审阅不冒称对每个新树重新完成了全量扫描。

## 对三个核心问题的回答

**可以把 Cell 建成 Hepta 的基本执行、学习和演化单位；现有代码已具备相当一部分基础。当前实证不支持已经实现一般 RSI，更不支持全面超过现存 Agent。** 判断 RSI 必须看到改进器自身在相同父代、同样可见信息和总预算下，持续提高后续新任务的学习效率。参数改变、规则被改写、生成多代版本和工程加速是不同成果，需要分别计量。

**建议统一 Cell 生命周期与 ABI，首先比较两个可学习基座候选：语义／表征基座与连续时序／动力基座，另配确定性的精确记忆适配器，保留七个功能族。** 这是当前可检验的工程起点，尚未证明两个模板最优。一个共享接口可以承载语义表征、时序动力、精确检索或规则。接口统一不要求所有角色共用同一权重和更新规则。当前七族、11 角色、17 个允许绑定、实例数量、执行分区数是不同概念。增加实例和分化表型应由共享干扰、可见路由信号及独立任务净收益决定，生物学没有给出软件必须恰为七类的定理。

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

独立推导给出五个最终系数的 Q30 误差预算 319、133、393、319、321，单步统一误差至多 `877/2^30`。整数系数保留单位正方形不变性，收缩率至多 `122/125`；在两条轨迹接受同一已表示外部输入序列、从相同初始表示出发时，无限步误差至多 `109625/(3*2^30)`，约 3.404e−5。测得单步最大误差 2.88278e−7、六条轨迹最大误差 6.92201e−6，两条执行路线最大状态差为 `3/2^24`，不声称与旧桥位相同。状态反馈、多 Cell 耦合及精确记忆的不同条件见 [NUMERICAL_SCOPE.md](validation/NUMERICAL_SCOPE.md)。

根审阅器不导入实现模块、不重新执行硬件，独立复算整数系数和状态，重放全部 4,903 次保存的实际返回；对 17 个输入另用 81／80 阶精确有理 Taylor 上下界复核实函数包含性。所有公开分片恢复后与原科学字节相同。见 [完整原生入口证据](native_cell_step/PUBLIC_FILES.json) 与 [独立完整回放](validation/NATIVE_CELL_STEP_FULL_REVIEW.json)。

### Agentd 部分就绪时的准入修复

定位到真实状态变更缺口：塑性请求和部分 run 推进入口只核查了局部启动条件。已让它们复用现有 `automation_admission_ready`，同时检查关键持久存储、撤销流、必要端口、准入开关、服务可用性和生命周期；保留已有 run 的查询、取消和协调。四种缺失条件下，参数／拓扑请求经真实 owner 队列拒绝，五个相关持久文件字节不变；RunStart、RunAttachContext、RunMarkDispatched 同样拒绝推进。

七个 Rust 源文件已推送 `663628cea91a5e3cb97e5d025392bc716f03c0e1`。首次 focused build 暴露新测试中的未声明断言导入，修正后四项必要回归通过；第一次完整 gate 321 pass／3 fail／6 skip，三个失败来自本候选 CLI 尚未构建。随后从同一源码构建实际 CLI，标准 `just test -p codex-hepta-agentd --locked` 得到 **324 pass／0 fail／6 原有 skip**；`just fix` 与 `just fmt` 成功。全部失败和成功日志、JUnit 与格式化前后源身份均保留，未用外部旧 CLI 替代候选，也未删除失败用例。见 [readiness/README.md](readiness/README.md)。

源码正确性和主线集成仍分开核查。固定 main 已有一项文档政策冲突：原始 `QUALIFICATION_STATUS.json` 被路径规则禁止，同时旧 manifest 和验证器固定其原名／字节。此次没有改白名单、分类器或历史证据来使检查变绿；精确来源链及合规迁移要求见 [DOCUMENT_GATE_BASELINE.md](validation/DOCUMENT_GATE_BASELINE.md)。

### 历史证据迁移和失败状态修复

后续按固定历史 Git 对象实现了兼容迁移，见 [document_migration/README.md](validation/document_migration/README.md)。当前树移除唯一被路径政策禁止的 732 字节 receipt；原报告、两份 publication manifest、原始 verifier 和科学字节继续在固定历史提交保留。新入口按确切对象只读恢复 552 个文件、10,559,470 字节到临时目录，执行未改写的历史消费者；当前 producer 的 310 个保留输入另行逐字节检查。缺少历史对象会明确失败，不退回当前树，也不自动取网。

最终第 007 轮的 20 项回归全部通过，两个实际历史消费者保持原 61 个归档成员、三组 54／56／54 检查和 25 项 native 证据检查。继承的 `GIT_ALLOW_PROTOCOL=file` 与显式 `protocol.file.allow=always` 在对照中可用，在 resolver 的空协议许可集下被拒绝；原 Git replace、路径穿越、缺对象、输入漂移与部分失败记录检查均保留。

根复核还发现并让旧 006 源码实际复现一个异常路径：原 25 项检查先置成功，末尾字节校验抛错后旧 CLI 仍退出 0。007 修复确保整个验证链任何异常都将 caller 的 `passed` 置 false，保留已有 checks 并重新抛出；同故障在实际 CLI 退出 1。原反例与全部 004–007 尝试均保留，没有将失败回执改成成功。

五份迁移源在测试前后身份一致；源候选的原 development 文档门和 diff 检查通过，policy／分类器／白名单未修改。这里的源候选基于 `a575de73`，最终共同树的文档、blob 与 Rust 门另行记录。迁移没有执行 producer、模型、原生数值核或训练。

### 共同源码的标准 Rust 门与实际 CLI 绑定

合入新增联合 NDU 控制器后的共同源码 `e5015a496f2f9a67975d40cd446439ed45cc4730`，使用未修改的 `just test -p codex-hepta-agentd -p codex-hepta-ndu -p codex-hepta-bellman-operator --locked`，得到 **555 个不同测试通过、0 失败、6 个原 profile skip**：Agentd 331、NDU 159、Bellman 65。源码树和 gate 配置前后相同；文档／证据增量可在相关输入不变时复用此结果，后续 bootstrap 的新源码已另跑自己的 339 项 gate，不能用旧 555 项结果替代。

原证据收集器误读复用 target 内旧 JUnit，因 stale 检查返回 1；实际标准命令已经返回 0，新 JUnit 位于本工作区 Nextest 目录。原失败保留，后续只读找到并核验实际 555 条结果，没有为了收集回执再执行测试。标准命令共 604.723 秒，包含等待其他 owner 的 Cargo cache lock 和编译；实际 Nextest 执行 19.675 秒，两者分别报告。

依赖检查发现当前 CLI 经 native-gateway／runtime／control-plane 实际依赖改动的 NDU，因此另从同一源构建 CLI，实际编译事件和专用复制件均保留。该二进制 SHA-256 为 `d6396519453ab3a75031d2c1435389d8cd68c7f4cae7a4b804ab853e697db949`；显式选用它的三项 terminal capture 检查再次全过。它们是原三项的复查，不能把 555 个不同测试写成 558 个不同测试。构建 225.591 秒，三项检查包装器 2.449 秒。

完整编译／测试日志和源索引分片、失败与恢复、当前 CLI 绑定见 [common_rust_gate/README.md](validation/common_rust_gate/README.md)。根端独立读回完整 JUnit 原字节并重计所有案例、包别和重复集合，见 [COMMON_RUST_ROOT_REVIEW.json](validation/COMMON_RUST_ROOT_REVIEW.json)。这些本地实际结果与 GitHub required checks 的队列状态分别记账。

### 普通入口的实际宿主组合出口

进一步精读 17 份研究分支源码与 4 份 main owner 基础实现，确认固定研究快照已有 `with_published_committed_intelligence_v1(runner, open)`，由宿主按原 RunStart 打开 `{request, inputs, cell, evaluation}`，再组合产品策略、共享 terminal 和 panel learning host。该研究构造内部已经安装 runner，不能在 CLI 的 runner 安装之后再重复调用。后续对共同主线 `e5015a49` 的读取确认，它尚无研究快照的 `intelligence_run_binding.rs`、RunOpen／CommittedRun API；主线可用的是 `with_intelligence_product_runner` 与 `with_intelligence_invocation_provider`。研究接线方案与主线现有 API 必须分开，本轮新增的主线 bootstrap 已基于真实已有类型实现并单独测试，见后文。当前 CLI 的 authority 三参数和 `--evidence-trust-file` 也不等于向 runner 注入 `ActivatedLearningTrustV1`。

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

## 从记忆诊断推进到实际学习与 HIA 执行

### 冻结后测试的写入／保持实验

新增 [memory_hold/README.md](memory_hold/README.md) 将上一轮诊断具体化为两地址的最后写入任务。32 个 F32 输入坐标包括 Q12 payload、地址、标记及干扰项。学习器只用终端连续值标签训练写入门和读出，没有事件类别教师；但输入坐标及查询语义是各方法都可见的结构先验，精确字典对照额外知道标记映射。它不是一般原始音视频／语言学习，也不能因终端标签数相同便宣称所有方法获得同样先验。

训练使用 256 个 episode、6,120 个事件、长度 16–32，七个可训练参数，600 次 Adam 更新。23 个源文件与执行方案在训练前冻结，模型在新评价生成器运行前封存。模型 SHA-256 为 `501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4`。三组新生成分布共 192 个独立基础 episode；八个间隔视图共 512 个查询、1,006,848 个实际处理事件。同一基础 episode 的多个间隔是相关视图，不能当作 512 个独立试验。所有十种方法的 80 行结果及完整预测保留。

|固定方法|干净 overwrite、gap 8193，MSE|污染标记、gap 2049，MSE|
|---|---:|---:|
|软门控与原软读出|0.419518|0.404865|
|同一已学门硬阈值，保留原读出|0.002285|0.701045|
|同一硬门，只有训练集重新拟合读出|约 4.24e−17|0.646933|
|已知标记的经典最后写入字典|0|0.646933|
|识别写入后的运行均值|0.233566|0.285264|

干净任务上，硬保持和训练内读出校准共同解决了本实验的跨长度保留，最大 horizon 输出差为零。保存的 Q12 payload 精确正确，ridge 最终预测仍有约 9.92e−9 的最大绝对误差，不能称其与目标浮点值逐位相同。该方法与正确字典对照基本持平，没有证明优于字典、所有时序模型或 Agent。污染组提供与真实写入相同的可见标记，在 gap 2049 出现 281 个伪写入；精确存储忠实保存了错误内容，均值方法反而更好。这一负结果要求分开设计可信持久事实、带不确定性的 belief 和写入依据，不能把“不遗忘”当成“正确记忆”。

同一隔离 ROG Torch 环境实际训练 3.607 秒、评价 7.082 秒，分别峰值约 303 MB 和 505 MB RSS；没有新增模型下载。纯研究适配器核查 scope、session、artifact、codec、objective、frontier、generation、writer epoch、sequence、time 与 predecessor。10,001 次 HOLD 和 16 项拒绝／恢复检查通过；数值状态为 8 字节，身份元数据另占 JSON 479 字节。该适配器尚未替代生产 owner。

模型冻结后，另用精确 F32 有理权重推导声明的三个带抖动标记盒上的 logit 界，计入输入舍入及有限次 F32 运算：write 全部大于 3.1702，hold 全部小于 −5.2858，query 全部小于 −3.6497。见 [GATE_BOX_BOUNDS.json](memory_hold/GATE_BOX_BOUNDS.json)。这项事后界绑定既定模型与标记合同，不构成新的盲测，也不识别伪造但同样落在 write 盒内的事件。执行依赖实际 sigmoid 保持该阈值关系，未给出 libm 的形式化实现证明。

### 原生精确记忆与学习流的实际回放

新增 [`hmem_step_q12`](../../tools/cells/native_memory_hold_20261228/README.md) 入口，接收两个有符号 Q12 槽、有效位、HOLD／WRITE／RESET、地址和 payload。合法 payload 是整数 −4096…4096；HOLD 直接返回原字；WRITE 只替换指定槽；RESET 将合法前态清零；非法参数返回不能与合法状态混淆的 `UINT64_MAX`。数值入口不承担宿主授权或事件真伪鉴别。

HIA 源为一个函数、七个基本块、71 个操作；ELF 13,720 字节，SHA-256 `9e81caf14af12cf3666e624ea54d3f936d8f065d1e88ba8cdc6ec18c032052aa`。首次编译缺少 mode 属性的失败保留，修正并冻结后，真实执行 **352,724 次**合成资格调用。其中包括 262,144 个单槽全 16 位编码／有效位／槽位组合、65,544 个全合法 payload 写入、6,840 个边界组合、10,000 步实际返回回灌及 8,193 次连续 HOLD。100,176 次合法返回、252,548 次非法拒绝，0 mismatch。单槽穷举时另一槽为空，不能扩写为所有双槽或所有 64 位参数的穷举。

根审阅器以独立的有符号字节解码重放所有 352,724 个原生请求／返回，并核查序列及回灌；见 [NATIVE_MEMORY_HOLD_REVIEW.json](validation/NATIVE_MEMORY_HOLD_REVIEW.json)。这不重复执行机器码。数值 HOLD 的逐位不变证明适用于任意有限个合法、无写入／重置／外部变更的步骤；单位增益和零新增舍入误差与活动状态的严格收缩属于不同合同，见 [NUMERICAL_SCOPE.md](validation/NUMERICAL_SCOPE.md) 及独立审阅。

随后从已封存新实验中每组固定取前四个 episode、每组最大间隔，真实执行另一批 **50,084 次** HIA 调用：49,953 HOLD、119 WRITE、12 RESET。每一步旧状态都来自前一步实际原生返回，跨块及各 session 的 RESET 也保留该前态；0 mismatch。机器码只执行精确记忆更新，门的预测、模型训练和读出仍由声明的 Python/Torch/NumPy 路径完成。

完整三方逐字节绑定将原学习流的 40 字节记录、原生 32 字节请求和 8 字节返回对应起来，核查模型、源冻结、分片、session reset 与最终查询 payload。选中的八个干净 episode 全部保持正确；四个污染 episode 中两个精确保留了错误 payload。该子集用于执行对应性检查，不新增独立评价样本。原始评价回执中当时的 `native_execution_claimed=false` 保留不改，后续证据单独附加，见 [learned_replay_1](native_memory_hold/learned_replay_1/PUBLIC_FILES.json) 与 [posthoc_binding_1](native_memory_hold/learned_replay_1/posthoc_binding_1/README.md)。

### 冻结学习门也进入原生 HIA

后续提交 `b5b702b3f2cde8a1ae232a6ad6e005fcca1e6286` 将同一冻结模型的仿射写入门移入 HIA，见 [native_memory_gate/README.md](native_memory_gate/README.md)。模型 SHA-256 仍是 `501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4`，没有重新训练。原 F32 权重与偏置精确表示为分母 `2^23` 的整数 `(26702118, −26718810, 23670186; −13607653)`；宿主将原 F32 输入按精确最近偶数规则转为 Q24，机器码检验输入域并计算阈值。

全合法域内乘积及部分和的绝对值至多 1,521,672,804,892,672，小于有符号 i64 上限。输入量化造成的实数 logit 误差至多 `38545557/140737488355328`，约 2.739e−7；写入、保持、查询三个声明输入盒的原生分类裕量分别至少 3.170221316、5.285856170、3.649772733。近零处的 F32 sigmoid 舍入另有条件，不能把盒内符号保持扩大成与原 F32 sigmoid 在整个输入域等价。

对原先保存的 12 个 episode，实际执行 50,072 次门控、50,084 次 MEM，再执行 173 次标明用途的门控边界资格，共 **100,329 次新的原生调用**，0 实现／参考不一致。门的实际返回决定 HOLD／WRITE，MEM 的实际返回成为下一步状态；三个完整 MEM 请求／返回日志与上一阶段逐字节相同。八个干净 episode 的最终查询正确；四个污染 episode 仍有两个错误。既有样本的再次执行没有增加独立科学评价样本，精确存储也没有纠正错误写入依据。

GATE ELF 为 13,728 字节，SHA-256 `fad0ead3a978233991058f13e99e0a2f3ea939b86dc81ffeca9b30672165e1ba`；本阶段继续使用前述原始 MEM ELF。实际编译包装耗时 0.474 秒、资格包装耗时 5.182 秒。72 个新增公开文件最大 384,000 字节，原输入、数值输出、Core、ELF 和日志可从分片恢复原字节。四份含私人工作目录的过程／构建元数据采用明确投影，同时记录原始与公开身份；投影文件不能逆推出被移除的私人元数据。

根审阅器独立重算整数权重、最近偶数量化、三个有理区间及全部 **100,329 个保存的请求／返回**，并核查 52 个冻结身份和最终查询，结果通过。该审查不导入实现、不调用 ELF、不新增训练，见 [review_native_memory_gate.py](validation/review_native_memory_gate.py) 和 [NATIVE_MEMORY_GATE_REVIEW.json](validation/NATIVE_MEMORY_GATE_REVIEW.json)。记录中的实际运行使用保留的完整原始布局；公开包中的数值字节保持一致，四份投影元数据的复核必须遵循公开 manifest，不能直接冒称其哈希等于私人原件。

至此，冻结学习门与精确 MEM 更新已在本阶段原生执行。特征及地址／payload 解码、RESET 准入、读出、身份与谱系仍由宿主承担；完整模态 encoder、HIA 训练图、普通 Agentd 接线与污染纠错仍是后续具体任务。

### 公开门控证据的独立重建

[native_memory_gate_public_replay/README.md](native_memory_gate_public_replay/README.md) 从 102 个固定已发布 Git 文件重建全新目录，逐字节恢复 46 个原始科学／执行逻辑文件，另按明确映射保留四个元数据投影。原 v1 审阅器在公开投影上确实出现 build binding 失败，该失败及原源码保持不变；新的公开审阅器分别核查公开字节身份和 manifest 中的原始身份声明，没有把投影文件的哈希冒充私人原件。

真实只读复核覆盖 52 项源／输入身份、全部 100,329 次已保存调用、12 条 gate→MEM→真实状态回灌链和三组相同 MEM 日志。审阅耗时 0.310420 秒，包含恢复、旧审阅器失败及两项篡改拒绝的完整包装器 0.528652 秒；没有新增原生调用、训练或科学样本。

根审查发现旧 Git 物化 helper 虽只调用对象读取，但 partial clone 可隐式取回缺失对象，因此原 `network_fetches=0` 不能当测量结论。新增离线入口以空 Git transport allowlist、禁止 lazy fetch 和 replace refs 等约束读取，实际九项控制全部通过：允许本地 file 协议的正例能恢复缺 blob，受限读取明确失败且对象仍缺失；Git replace 正例会换内容，新入口保持原对象。实际固定 SOURCE_LOCK 的 102 文件／204 次读取成功，空库 CLI 返回失败。旧 helper、SOURCE_LOCK 和科学 run 原字节保留；新入口的来源准备明确通过已授权 GitHub 恢复五个缺失对象，单独记录，不冒充无网络取得来源。详见 [offline_git/README.md](native_memory_gate_public_replay/offline_git/README.md)。

### MEM 的全输入机器精化与同字节回归

新增 [native_memory_refinement/README.md](native_memory_refinement/README.md) 将两槽 Q12 MEM 改写为四个 unsigned 参数、64 ops、单函数单块的入口。第一次 62-op 候选因 `int.shr.checked` 不在独立 checker 的支持域而明确返回 unsupported；原 Core、object、ELF 和失败记录均保留。第二次以掩码后的缩放比较及受限乘法消除移位，并保持原 signed payload 的完整 64 位位串解释、状态有效性与非法输入拒绝行为。

HeptaRuntime 对确切 Core／object／最终 shared ELF 实际执行独立模型检查：调用者前提非空为 SAT，内存越界、SysV 保存状态破坏、缺少终止结果、Core 与最终映像返回／abort／调用者字节不一致四项均为 UNSAT。五份原始 SMT 查询和 Z3 4.15.4 的身份已逐项回收；`producer_reemission_used=false`。新 ELF 为 13,728 字节，SHA-256 `abe825ecd18afd220f421fd3546d763ef774bb611076d4f83b04693519ea7cf3`。

随后实际加载同一新 ELF，以 unsigned ABI 逐条执行旧批次的 **352,724 条请求**：100,176 条合法返回、252,548 条拒绝，0 mismatch；完整请求及返回日志与旧版本保存字节相同。回放与日志同步耗时 2.497325 秒、CPU 2.463320 秒，进程 supervisor 总耗时 6.560 秒。它是新增工程执行，独立科学样本与训练次数仍为 0。模型中的最大观察栈用量为 712 字节，调用者的 16 KiB 活栈假设仍保留。

这个结果关闭了该新 MEM 入口在指定 Core／x86／ELF 模型中的全输入精化项。原 signed ELF 只有代数 ABI 桥接与有限差分回归，其他复杂核也不继承这项证明；Python checker、Z3、模型、实际 loader 和调用环境仍是明确的信任边界。它没有证明学习门的数据来源正确、完整 HIA 健全性或 RSI。

交付审阅还修复了证据核验器的真实问题：首版使用 `assert`，会被 Python `-O` 移除；现全部改为显式拒绝。隔离副本的一字节 SMT 篡改在普通与优化模式下均退出 1，原包两种模式均通过，首版及四个实际控制结果全部保留。根端再次只读核验最终 **115 个清单文件**、5 个查询、源码冻结与完整回归日志通过，未重新执行 ELF 或 solver。

### 原冻结读出进入 HIA

新增 [native_memory_readout/README.md](native_memory_readout/README.md) 完成同一七参数模型的两个读出权重及偏置原生化。51-op、单块 unsigned 入口返回偏置 Q51；对原 Q12 hard state 与 one-hot query，原参数和中间运算均能精确表示，因此解码后保持原 F64 函数，未使用事后 ridge head 或重新训练。

确切 Core／object／最终 ELF 通过独立模型检查：一项 SAT 非空前提、四项 UNSAT 违反查询，`producer_reemission_used=false`。ELF 为 13,728 字节，SHA-256 `11f10cc6319dc452ef3228286a242adce3a875aac48b401b586e96e58f5210de`；验证模型耗时 4.883526 秒。实际随后加载这个映像，完成 **262,443 次调用，0 mismatch**：16,472 个合法结果逐位等于原 F64 读出，245,971 个非法输入拒绝；另有 12 个宿主参数拒绝未调用原生核。

实际循环及日志同步耗时 2.092528 秒、CPU 2.072245 秒、峰值 RSS 18,944 KiB，supervisor 总耗时 4.796 秒。独立保存字节审阅再次核查全部请求／返回、5 份 SMT 查询、源冻结及原 12 个查询，未调用 ELF 或 solver；最终42项文件清单在 Python 优化模式下也通过。源审阅发现的失败路径 query 数误报在首次运行前修复，传输拒绝与恢复单独保留。

同一原始查询子集中，overwrite／dense 两组各4条 payload 正确，污染组仍只有2/4；其原 affine readout 的 MSE 分别为 0.001684446559、0.002388567587、0.687194717549，未把 identity-read 指标替换进来。这里使用此前实际原生回放所保存的最终状态，三核的分阶段执行证据仍需与一次完整组合流水线区分。自然 encoder、HIA 训练、普通 host 接线和错误来源核验继续分别验收。

## 局部信用何时能成为有效学习信号

新增 [credit_identifiability/THEORY.md](credit_identifiability/THEORY.md) 正面处理“全局 NDU 加局部信用是否足以学习”这一缺口。首先构造两个观测上完全相同的环境：A=B 且均匀，环境一 Y=A，环境二 Y=B；在观测分布上都看到 A=B=Y，但干预 do(A=1,B=0) 的结果分别为 1 和 0。因此仅从记录、签名或共现关系不能识别细胞的因果贡献。需要合法随机探索、可识别的结构条件或明确限制的学习目标。

在另一个明确满足条件的有限随机策略模型里，Bernoulli logit score 为 A−p。若环境／其他策略的有关参数保持固定，完整条件期望可交换微分，且奖励没有遗漏的直接参数项，则 `E[R(A−p)]` 正好是相应 logit 梯度。只依赖合法历史的基线不改变其均值。最小二阶矩基线为 `b*=E[RS²]/E[S²]`，偏离该基线的方差增加量为 `E[S²](b−b*)²`。若联合策略、历史分布或成本也依赖该参数，必须把相应 score／直接导数加入，不能从单因子形式推断生产系统无偏。

冻结 600 个有理参数案例，逐例枚举完整四原子总体，以 Python Fraction 完成 1,200 项精确梯度恒等式、4,800 项基线方差与 4,800 项基线均值检查，全部通过，约 0.567 秒。没有 Monte Carlo、模型调用或训练。保留每例完整精确记录，见 [credit_identifiability/RESULT.json](credit_identifiability/RESULT.json)。

分布更改的显式反例同样保留：target p=3/4、behavior p=1/4、R=A 时，未经校正的估计为 1/16，目标及完整重要性校正为 3/16；把比例截到 1 后又变为 1/16，偏差 −1/8。目标有质量但行为无支持时直接拒绝推断。由此可以给 LEARN 的日志合同增加行为概率、目标概率、可见历史、延迟来源及支持条件；这些局部数学结果尚未使当前 Hepta 的全部生产信用自动可识别或无偏。

## 错误写入、历史先验与 VERIFY 的实际信息价值

新增 [write_identifiability/README.md](write_identifiability/README.md) 及 [PROPOSITIONS.md](write_identifiability/PROPOSITIONS.md) 针对已保存的四条污染回放做精确诊断。合法写和伪写使用相同的三维 marker 分布，因此仅看到该 marker 的门不能识别来源；这个结论不覆盖拥有时间、阶段与完整历史信息的消费者。原生成器把合法写限制在前 64 步，已知这一规则可以排除后缀污染，但它是原冻结门没有使用的额外任务知识。

在声明的生成器总体模型下，枚举前缀内所有相容合法写集合，四条回放分别有 1、5、42、42 个相容集合，查询目标分别有 1、2、1、4 个可能值。第二条的两个目标后验恰为 134/137 与 3/137；第三条虽然来源身份有 42 种解释，查询目标却完全相同。VERIFY 应针对会改变当前目标的不确定性，而非把所有身份歧义都视为必须处理的查询错误。

只读既有 8,460 条记录，没有新样本、RNG、训练或原生调用。原硬门载荷 identity-read 的四条 MSE 为 0.638831987977；加入已知阶段规则后，这四条的前缀最后写 MSE 为 0；完整生成器先验的后验均值 MSE 为 0.00003442853342，在这四条上反而略差于简单阶段规则。结果保持原样，未替换原模型的 affine learned readout，也未称为新的盲测优势。根端独立读取校验枚举了 304 个完整身份赋值，并核对第二条的有理闭式，均通过。

若一次性提交判断的合法概率为 q，误拒与误收代价为 C_FN、C_FP，立即风险为 R₀(q)=min(q C_FN,(1−q) C_FP)。新增观测 U 的 VERIFY 只有满足 c_V+E[R₀(q_U)]<R₀(q) 才有净价值；重复运行同一个 marker 分类器不会自动提供来源信息。待审候选、已确认 MEM、后验查询预测和 ACT 权限需要分开。新文稿给出有限期限设计所需的条件、suffix 地址覆盖风险及七族接口；真实来源通道的独立校准仍待实现。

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

## 交付前新增主线及其他分支的进度

新 main 的九个提交包含 56 个新增文件，另改动 Python `AtomicEditor` 的三个文件。编辑器现在绑定真实签发候选、原始信任半径和内部参数快照，在各次评价回调后重新检查候选及 pending/discard 状态，最后提交同一检查对象。它与本轮 Rust 准入修复作用在不同入口。没有 Rust、T4、既有数值核、普通 host、CI 或 blob policy 的变化；原文档门冲突仍需解决。上游 CSV 保留原 CRLF 和对象身份，不经文本重写。

新增 [HAR_RESULT_ZH.md](../hcsn_rollover_review_20261228/HAR_RESULT_ZH.md) 回收已有七臂、三次 run 的 21 次拟合，并做 458 项保存证据核对。HCSN 全模型平均准确率 87.6485%，GRU 87.7616%，Transformer 86.5400%；完整拟合中位时间分别 112.9600、39.6110、36.8572 秒。HCSN 固定主体加 ridge 为 84.3909% 和 6.6309 秒。该结果说明项目已有真实表示训练与比较，也明确没有在此任务建立普遍速度或质量优势；既有 HAR 数据集与三次 seed 不构成全面排序。本轮读取上游原记录，没有将这 21 次拟合重记为本任务新增训练。

上游 [RUNTIME_AND_HIA_ZH.md](../hcsn_rollover_review_20261228/RUNTIME_AND_HIA_ZH.md) 新增一次独立 Colab CPU oracle 的成功回收、产物核验与本任务 runtime 释放。它与本轮 stem 请求的所有权拒绝是不同 request。本轮零 kernel 提交的事实不应扩大成整个项目无法使用 Colab。另一个 413-profile 低折现率参考使用 SciPy 特殊函数与积分，属于独立金融自由边界 oracle，不是本轮 HIA 数值入口。

新主线的 [BRANCH_SCOPE_ZH.md](../hcsn_rollover_review_20261228/BRANCH_SCOPE_ZH.md) 对其他固定 head 的源码与保存证据做了补查：`c56e4c4ea57792e90bbddb841669edbd8410c7cb` 已有 Q27/Q29 指数、sigmoid、RMS、门控、残差及完整稠密两事件比较；`1452730c67aef257712ea090267a82aef66c8fe7` 已有 32 维、最多 4,096 行 K/V 记忆、MEM head 与 HIA 行选择核。它们尚未作为源码随这九个提交并入 main；本轮新增两槽 HOLD 也不应被写成全项目首次出现记忆。下一步应比较现有 KV／Temporal／精确 HOLD 的信息合同、成本和 owner 接入，复用合适实现。当前新增长序列、误差证明和逐次原生回灌有自己的验收范围，不能替代其他分支的全部训练或部署资格。

## 后续主线、组合理论与复核

交付期间 main 又从 `dcf21de7635ae7f295f87748bee040bc49f62bd5` 推进到 `e0ff2d9d2c6f0569d29f87dcfdc4c1da93e0f45d`。新增六个提交、38 个文件，合计 414,121 字节，最大文件 147,407 字节；与当时本轮完整 388 条 PR 差异路径没有交集。已在交付提交 `3a461996c19ba36d87eac93758f940d19622c65c` 通过原始 Git blobs 合入，独立审阅见 [UPSTREAM_DCF21DE_E0FF2D9D_REVIEW.json](validation/UPSTREAM_DCF21DE_E0FF2D9D_REVIEW.json)。该审阅中的队列和文档门状态准确描述其记录的旧 head，后续修复与执行须用后续回执，不能覆盖旧观察。

新增 [initial_state_hcsn_20261228](../../experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md) 已实现观察模态特征到初态、21 条有限停止路径及含路径 law 的总梯度，保留两次 Colab CPU 合成功能／协议资格。原自然 E64 feature bank 尚未定位，因此自然特征训练没有执行。新增 [robust_joint_20261228](../../experiments/multimodal_output_portfolio/robust_joint_20261228/TRAINING_AND_ADMISSION_ZH.md) 在预先声明完整有限联合支撑、不变条件 kernel 和固定目标下，以同一 law 置信事件覆盖合法策略及同 epoch 的自适应选择；任意连续初始化、改变生成条件 law 的更新、未知自然长尾均需要额外条件。这些进展增加了可复用的训练／采用方法，没有自动关闭自然模态能力、普通宿主闭环或一般 RSI。

新增 [MEMORY_ACTIVITY_COMPOSITION.md](validation/MEMORY_ACTIVITY_COMPOSITION.md) 给出精确记忆与活动状态共存时的条件性误差界。若活动误差满足 `E_x(k+1)≤ηE_x(k)+βE_m(k)+ε`、`0≤η<1`，并已有一致的记忆误差上界 `E_m(k)≤M`，则

$$
E_x(k)\le\eta^kE_x(0)+\frac{1-\eta^k}{1-\eta}(\beta M+\epsilon).
$$

HOLD 的增益为 1 并不妨碍上述结论；关键是记忆方向不逐步累加新误差。同初始记忆只给出初始误差为零，后续还须保持操作、地址、已编码 payload 和接纳结果一致，才可令 M=0。若写入来自有误差的活动状态，必须同时满足活动／写入不变预算和门控裕量；异步部分更新也不能直接套用每事件严格收缩。

独立审阅实际读回最终文稿并核对四项修正，见 [MEMORY_ACTIVITY_COMPOSITION_REVIEW.json](validation/MEMORY_ACTIVITY_COMPOSITION_REVIEW.json)。它分开了 validity 与可读零值、连续 payload 与数字字状态、Q24 输入量化与实际 F32 仿射／sigmoid 舍入。新文稿和审阅未新增训练、评价样本或原生调用，也未测得完整 Hepta 网络的耦合常数。

## 最新联合 NDU 控制器与完整有限 law 增量

交付期间 main 再前进到 `6bb85878eed3cacb0e1f11a18efcae0d610e734e`。本轮审阅其五个提交、30 个文件，按原始 Git 对象和 mode 合入；其中九个 Rust 文件、两个规范文件、19 个有限 law 研究文件，共 354,116 字节。对象清单、源码校验和保存结果复核见 [UPSTREAM_E0FF2D9D_6BB85878_REVIEW.json](validation/UPSTREAM_E0FF2D9D_6BB85878_REVIEW.json)。

这次确有新代码接线：[ResearchJointPortfolioV1](../../codex-rs/hepta-agentd/src/research_joint_portfolio.rs) 固定联合模型、continuation、语义声明及 MP1 成本配置，在一次 owner 状态变更之前完成全部合法动作的估值；执行后的 refinement／四输出交付由单独 ack 确认。动作使用命名模态，估值表保留调用方顺序，避免 encoder 与 MP1 的模态序号混淆。这个研究控制器不会安装到普通 Agentd dispatch，返回权限仍为 DENY_ALL，语义摘要是声明而非已认证观测；它不自动提供普通宿主的独立评价、学习信用或采用链。相同 Rust crate 已变化，早先 324 pass 是旧源码结果；后续共同树标准 gate 已得到 555 pass，详细来源与范围见上文。

新增 [dirichlet_joint_20261228](../../experiments/multimodal_output_portfolio/dirichlet_joint_20261228/README_ZH.md) 将二原子方法推进到任意预先声明的完整有限联合支撑，以固定 Dirichlet prior 的 likelihood mixture 控制所有 row 与访问时刻，再求 reverse-KL 球上的 entropic 上下值。证明包含未见原子的质量分配与边界分支；其条件仍要求固定条件 law、完整支撑与预定 prior，F64 实现没有有向舍入的总体误差保证。

根审阅重新计算三份科学源的 SHA-256，并逐字段比较已有本地／Colab 结果，除 runtime 与耗时外完全相等。两端原日志各有八项测试通过；256 条、每条 4,096 次访问的合成序列中保留了三条 coverage 失败，36 个风险条件保留方法的保守机会成本。这些是上游已完成实验的核查，本轮没有将它们重新计成新增训练或实际自然媒体生成。新 README 所链接的独立 C2c 审阅文档在该固定 main 尚返回 NOT_FOUND，已明确记录，未借此宣称额外独立验证完成。

## 有限时域 HCSN 抽样训练与 root 梯度的最新进展

主线从 `6bb85878` 到 `89d163d2` 新增五个提交、31 个文件，合计 873,431 字节，最大 312,355 字节；没有 Rust 变化，与合入前本 PR 的 686 个差异路径无交集。根端逐字节核查 29 个源码／文稿／结果文件、三个原有 HCSN 依赖及完整保存结果；两张图保留原 Git 对象身份，未把看图当数值验证。见 [UPSTREAM_6BB85878_89D163D_REVIEW.json](validation/UPSTREAM_6BB85878_89D163D_REVIEW.json) 与可独立运行的 [保存结果核查器](validation/review_upstream_sampled_training.py)。

新增 [initial_state_hcsn_sampling_20261228](../../experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/README_ZH.md) 已将 HCSN 特征模型接到真实停止路径采样，保留 STOP 的一次概率及 rates 对连续前态的全部梯度。接口接受 H=1…128，本次实际资格运行 H=2、4、32。四种观察模态的 21 条枚举路径与旧图一致；四种梯度模式各 388 条采样路径，全部 29 个参数张量接图，最大参数梯度误差约 2.91434e−16。H=4 上对 128 个 IID 合成输入做了一次真实全参数 SGD 更新，位移范数约 0.000524864。隐藏模态标签的改变不影响 128 条 H=32 请求的生成路径／预测／log law。这里的 128 是请求数，不能写成已经执行 H=128 的资格。

新增 [sampled_root_training_20261228](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/README_ZH.md) 明确区分指数矩梯度、有限批次归一化 root 梯度和随机 reciprocal。固定风险、输入 law、目标与可行集时，指数矩和 log root 成本具有相同极小点，前者可直接使用条件无偏的抽样梯度；优化尺度、外加正则和 weight decay 不能无条件照搬。root 比值在有限批次一般有偏；H=64 的资格模型真梯度约 +0.0434465，单样本比值的精确期望约 −0.0274967，遗漏 score 的总体梯度约 −0.0305830，连更新方向都可能改变。随机 reciprocal 在声明条件下恢复实数无偏，同时保留其随机工作量和方差；硬截止会引入可计算偏差。

原始本地与 Colab 各八项测试、完整 toy 实验均成功；这两次是上游已执行工作，本轮只核对，不重新计数。根端独立遍历所有保存科学字段：固定 theta 的 224 个差异均满足所列相对／绝对 isclose 规则；自适应训练有 488 个差异，355 个超出该规则，最大绝对差约 0.175687。完整四种子运行末端 loss 在两端都改善，遗漏 score 的四条消融都变差，所有单步上升和环境差异保留。它们是两个输入、二项充分统计量的 toy 训练，不是自然 decoder 的 H 次调用，也未建立自然任务优越性。

实际 Colab 组合任务已回收并释放：HCSN 内部资格 7.838 秒，抽样 root 完整资格 10.973 秒，整个 plan／execute／collect 205.440 秒。记录包含完整调度成本，未用核耗时替代它。下一步应把这条已接通的特征域学习图与来源明确的自然 encoder／decoder、实际成本、独立未来任务和 owner 采用链连接，同时另证长时域的导数／方差界。共同支持、微分交换与固定条件 law 仍是各自需要验证的前提；本增量不能替代原生 HIA 全训练或一般 RSI。

## 架构实施次序与尚需建立的结果

逐族的基线源码位置、研究问题和 HIA 验收在 [SEVEN_CELLS.md](SEVEN_CELLS.md)。本轮随后追加的完整数值步、精确记忆、学习门和信用条件以上述冻结执行记录为准；它们已关闭对应的小范围实现／数值核验项，生产整合和一般任务收益仍需如下独立出口。

|顺序|具体工程／研究工作|通过标准及当前状态|
|---|---|---|
|1. 普通宿主闭环|在共同树整合 typed kernel、role seal、真实 committed provider、独立评价端、信任材料和唯一 ledger／witness；复用完整就绪准入。|准入修复和新增主线 Rust 的共同树标准 gate 已得到 555 pass，并以实际重建 CLI 复查终端捕获；新增 bootstrap 的 5 文件冻结已得到 339 pass／0 fail／6 原配置 skip，旧结果不覆盖它。真实普通请求需跑通 outcome→credit→候选→独立比较→采用／保持→下一次使用→冷恢复；宿主组合材料和适配仍未齐全。|
|2. 分离活动状态、精确事实与 belief|将 HCSN 的收缩活动核、HOLD 恒等记忆和不确定性更新分别绑定到同一生命周期 ABI。|数值步与 HOLD 已有原生证据。研究级适配器和七参数标记任务通过相应范围；需接生产 owner、实际任务的写入依据、重启／撤销与错误修正。|
|3. 可学习表征与预测|真实模态 encoder→来源明确的 Cell frame→语义／时序基座→校准预测。HIA 实现投影、状态更新、损失、eligibility 和有限参数增量。|现有七个四维 head 不等于七类通用能力。训练共享基座、真实模态质量、深层信用与完整 HIA 学习图仍开放；将同信息线性、树、精确索引及成熟 Agent 纳入对照。|
|4. 可识别局部学习|记录行为／目标概率、合法历史、延迟、支持域与总成本；把全局 NDU 和局部 teaching signal 分开。|600 个精确有限案例验证了声明公式及反例。生产日志仍需满足这些条件，截断比例、改变目标和未观测反事实不能默认为无偏。|
|5. 改进器本身的收益|同一父代和可见数据下，交叉比较固定／演化模型与固定／演化改进器；开发后冻结，在后续新任务评价。|先证明改进器改变实际决策面，再测未来学习效率、旧知识保持、最坏子组和净效用。现有 REG125/129 没有建立相对强基线的持续优势，固定已见任务不再充当新的最终检验。|
|6. 端到端成本和规模|常驻服务、只读模板及私有状态复制、批处理、跨机恢复；快速任务图与较慢资源／可塑性图分别记账。|维持原 16 路／4 秒及 CPU、内存、持久提交条件。已有实际服务成本仍超门；核的微秒级算术或更多并发实例不能单独关闭这一项。|

数值理论还要求区分整网条件：同一外部输入下的单核误差满足 `E[k+1]≤qE[k]+ε`；状态决定输入时还需输入／策略增益，多个 Cell 则需实际耦合矩阵的加权范数界。精确 HOLD 的增益为 1、数值新增误差为 0，不应强制塞进所有状态严格收缩的假设。独立审阅确认这些条件性推导，见 [NUMERICAL_SCOPE_REVIEW.json](validation/NUMERICAL_SCOPE_REVIEW.json)。

接受候选与宣称 RSI 也有不同统计要求。可在清楚的有界、条件独立及事前比较规则下分配逐次错误预算，防止反复挑选将开发噪声当收益；但这仍需要独立未来任务、可信成本和不被候选修改的评价者。没有一个由角色数量、提交次数、训练时长或单核误差自动推出“全面超越现有 Agent”的结论。

## 已部署服务与普通学习宿主的接线边界

[HOST_DEPLOYMENT_OBSERVATIONS.md](validation/HOST_DEPLOYMENT_OBSERVATIONS.md) 和其原始结构化记录汇总本轮实际只读部署检查。Mac 的 HeptaRuntime controller、x230 的 runtime operator、桌面机的推理 UDS 服务确实在运行；pocket4 的学习来源健康服务在运行，而所检查的 neuron-learning unit 未运行。配置引用的 x230 两处 release 路径已到实际目标机确认存在，不能用 controller 本机的文件不存在来推断远端部署缺失。

现有 HIA acquire／invoke／release 接口可承载数值核，但本轮观察未确认它们已成为普通 Agentd 的 committed invocation provider。十项普通学习接线——身份、当前 owner authority、activated trust、run factory、cell scorer、独立选择评价者、唯一 ledger／witness、Replay、writer lease、六阶段 adapter——尚无完整绑定证据。现有 domain 配置和推理服务提供了可复用材料，其 principal、scope、模型质量和评价独立性需要在实际接口上核验。本轮已增加明确的 bootstrap 组合入口；实际部署绑定继续复用当前生命周期和权限约束；不能用测试 fixture 或临时自签信任填补生产缺口。



## 改进器可识别性、采用界与训练指标接线

新增 [improver_identifiability](improver_identifiability/README.md)：两父代 × 两改进器的四格协议，以及可实际运行的 JSON 记录消费者 `admission.py`。它按真实收益和成本支持推导每个预声明 contrast 的范围，按候选编号和预定 family 权重分配全局 alpha，明确区分独立改进 episode 与固定后代上的多题评价。它不认证输入字符串的运行来源，不替 owner 授予采用权；生成更强 A1、独立未来评价与真实下一代消费仍是实际系统实验的开放出口。

精确有限推导保留四类会使 RSI 结论失效的情形：只有两个对角观察可对应相反的改进器效果；单位收益的四格交互范围为 [-2,2]，在八个独立 ±2 块上错误按宽度 2 采用会把假阳性变成 37/256，而正确宽度得到 1/256；一个随机后代的 64 个完全相关问题不能按 64 个改进 episode 计；把已见评价反馈用于挑选候选无法由之后套用固定候选界修复。收益/成本的条件、固定样本量及全局错误预算均保留，未把既有架构中已正确声明的条件改写成旧实现缺陷。

新增的两点风险例进一步说明评价量必须正确：eta=2，父代恒成本 3/5，候选成本公平取 0 或 1；候选的真实 root cost 更差，但内部一个样本的日志平均显示收益 +1/10。证明使用有限有理 Taylor 上下界，零随机采样。训练的 surrogate 或有限 batch root-cost 日志可以用于优化记录，最终采用若指向总体风险，必须先控制各臂指数矩／风险估计误差。新的 HCSN `train_step` 和 REG125 `learn` 均已按精确源码读取，未否认仓库已有实际训练能力，也未重跑旧任务冒充新盲测。

实际检查为 8 组有限构造、96 个线性顶点、255 个条件均值节点、12 个拒绝契约，耗时约 0.0211 秒。普通 Python 与 `-O` 的合法格式／未知成本拒绝共四次 CLI 调用均记录；零新训练、模型、native 或科学任务样本。公开清单 SHA-256 `40f39359e0c85ca65da2a0a040f4cc9503b34a4993db400108ac6345ee354351` 包含 56 个文件，清单自身另列，最大文件 52,641 字节。根审阅已核对全部公开文件及原始来源身份，并检查新增 root-cost 反例；见 [IMPROVER_ROOT_REVIEW.json](validation/IMPROVER_ROOT_REVIEW.json)。逐族研发入口已同步更新 [SEVEN_CELLS.md](SEVEN_CELLS.md)。


## 新增主线：一般标量 NDU 敏感度与二阶 HCSN

继续审阅主线 `89d163d…d58520d` 的 4 个提交、22 个新增文件，共 155,946 字节，无 Rust 改动。本节保留上游执行归属；root 阅读证明、全部源码和公开结果，并运行只读身份／结果复核，没有重跑其资格实验。

一般 NDU 新出口使用固定原始输入 law、固定 Brownian 参考和有限时域；前向不依赖待解 U/Z，系数满足局部一致 C1、全局 Lipschitz 及八阶矩条件。证明得到四阶解空间的 Fréchet 参数导数，标量伴随乘子同时含 f_U 漂移与 f_Z 随机项。root 核对了切向余项、乘积鞅的平方可积性、正负号和原始输入聚合的链式。该乘子通常不归一化，不能直接当作投资组合概率；固定反馈敏感度也不是最优策略包络。

仿射例对 `(w,b,sigma,alpha,beta,r,g)` 七坐标使用已知解析 U/Z，54 个配置 × 2 输入 = 756 个坐标检查。本地和 Colab 保存的最大伴随积分误差约 6.66e−16，五点差分误差约 1.30418e−12；删除 f_Z 随机伴随因子的负控制误差约 0.4131125。资格内部本地约 1.18546 秒、Colab 约 1.05416 秒；公开 plan/execute/collect 总成本 98.64330 秒。root 重新比较了全部公开结果，25 个科学数值字段有差异，最大 1.48e−13，均符合上游预定容差。没有验证未知非线性 BSDE 求解、自然媒体质量或统一机器误差界。

同时读入 `SecondOrderStem` 与可二次微分的三角更新，保留旧一阶 profile、完整模型状态布局、F32/F64 比较和分块状态回归定义。反向递推与系数梯度在实数三角模型下匹配；浮点重关联仍不保证与串行逐位相同。经典 Hessian 限于光滑分支，hit 接点 C1 但二阶导数跳跃。上游指向 hepta-papers 的 51 项原始资格在 root 本次所读 main 路径返回 404，未取得该原件，故本文不将该数字记作 root 验证通过。现有三个包测试是已读取的可执行定义，未在本轮额外运行。

根只读复核约 0.00889 秒，核对 22 个新增 Git 对象及一份扫描依赖、上游 SHA-256 清单、完整本地／云端差异表和计数勘误。原公共回执的 `kernel_submit_attempts=0` 属 allocate 阶段；追加记录中 bind/release 为 1，原字节保留，不能把早期计数误作最终未提交。见 [UPSTREAM_89D163D_D58520D_REVIEW.json](validation/UPSTREAM_89D163D_D58520D_REVIEW.json) 和可运行只读复核脚本。


## Agentd 显式启动组合：已实现并验证失败原子性

新增 `bootstrap_agentd_intelligence_v1(&mut AgentdConfig, AgentdIntelligenceBootstrapV1)`，实际代码接受现有 deployment authority/verifier、已激活的学习信任、真实 invocation-provider Arc、policy pins、原有学习 sink 和 shared-terminal bootstrap。完整校验后一次安装 runner／provider／policy／terminal 四个 owner；失败不消耗调用方 config，也不替换已存在的 owner。最终 ledger trust digest 与 activated distribution digest 在同一 writer 锁下核对，避免只看相同 verifier 而漏掉不同已激活分发。嵌套的 `require_learning_sink` 经根逐字核对仅做 Arc 身份比较，不重入 writer 锁。

本次修改 5 个 Rust 文件、792 行新增，包含 8 项新测试：正向已有签名准备、相等信任下不同 owner 拒绝、agent/generation 错配、信任错配、晚期构造失败、重复安装、取消等待与释放、相同 verifier 下不同分发拒绝。正式 `just test -p codex-hepta-agentd` 最终 **339 pass／0 fail／6 个默认 skip**，测试段 49.711 秒，含构建的命令总耗时 412.135 秒。第一次尝试 338 项中 332 pass／6 fail 的源码与日志完整保留；修复新测试源 agent 的 Fleet 注册及稳定错误码断言，并改用借用 config 的原子安装。

规定的 `just fix`／`just fmt`／恢复范围后的 `just fmt` 分别 exit 0，耗时约 186.959／0.348／0.220 秒。fix 自动改动的一份无关旧源码已保留完整 diff 与修后原件，并恢复固定 e501 原字节；最终只有 5 个预定文件变化、7 个既有准入文件完全未变。5 文件与通过测试时逐字相同，未因整理证据再次运行旧测试。两次测试和三项质量命令的可观测总成本为 960.720 秒，不包含未测的全部审阅时间。

根审阅另解压两个公开测试日志，按目标和测试名去重，确认第一次 332 pass／6 个失败测试、最终 339 pass／0 fail，并明确核出 8 个新增测试。初次日志解析未覆盖 `TRY n FAIL` 与 binary target 名称，已在发表前修正，源测试未重跑。全部公开日志保留与原始私有日志的不同 hash。当前合入前的整个 `codex-rs` tree 与测试基线 e501 相同，均为 `4db7b2bd534e1a5a1591beccd3c041e89b391c20`；这一 Git 子树核对消除了 compare API 300 文件上限导致的漏看风险。

入口只组合既有 owner，不启动服务、调用 provider、签发新信任、授予 Replay 或 publication。研究分支的 CommittedRun／OpenRun API 没有被冒充已移植；普通部署的实际 provider 和六阶段适配仍需接入。见 [启动组合实现与全部证据](agentd_intelligence_bootstrap/README.md)、[PUBLIC_FILES.json](agentd_intelligence_bootstrap/PUBLIC_FILES.json) 与 [BOOTSTRAP_ROOT_REVIEW.json](validation/BOOTSTRAP_ROOT_REVIEW.json)。
