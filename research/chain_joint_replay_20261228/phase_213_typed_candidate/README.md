# Typed Cell 上游资格与联合树复核

**[已验证]** 上游旧测试输入集实际跑过 348 项，348 通过、零跳过、零重试。最终 25 个 Rust 文件中有 24 个与测试时字节相同。另一个文件在测试后调整了函数签名排版并增加一个尾逗号。保存的修整回执明示此后没有再跑测试。

**[未解决 / 纯概念]** 这 348 项不能算作最终提交或联合树的精确同树复测。这里没有联合树的新构建结果，也没有把外部采用、真实推理收益或自动升级记为通过。

## 离线重放

在本目录使用 Python 3.10 或更高版本的标准库执行下列命令。校验器不连接网络，不运行 Rust、模型、项目脚本或云端作业。

~~~sh
sha256sum -c SHA256SUMS
python3 -IB verify.py --check
python3 -IBO verify.py --check
python3 -IBO tests.py
~~~

如保留原来的 stage96 目录，另用 `python3 -IBO verify.py --check --source ..`。来源模式将 60 份本地文件与增量记录、打包字节逐件对齐，对照 25 份最终 Rust 原文逆用已有差异，依次恢复测试版本和研究分支版本，校验 Git 对象、字节数与 SHA-256。读取的依赖为 delta209、delta211、mains209、mains211、new209、new211、typed213、jointproof210/source.zb64 和两份旧联合发布回读。上游最初的主机目录、未经替换的标准错误、内部作业标识和完整测试工作区均未复制。

## 两条 Git 目录计算

|冻结节点|路径与对象|
|---|---|
|4da9b93f → 58ec5767|4 次线性提交，12 个新增文件，均位于 tools。12 件共 148,995 字节。|
|58ec5767 → c45529d0|25 个 Rust 文件，13 改、12 增。|
|58ec5767 → 1466940f|并行的 4 个工作流或数值工具文件，3 增、1 改。|
|两条线合并到 caa24109|合并父序为 1466940f、c45529d0。另计入 19 个研究说明或收据，共 48 件，30 增、18 改，764,756 字节。最终上游树为 6a2e4d0d16f4e5fb5685f8885a53eba2cc39801f。|
|旧联合路径|先从 4da9b93f 应用 2bf7524b 的 3 件和 1de12c0b 的 92 件，旧树为 3d26d7fd8012870b3264e2bae6cbed6284c298ec。随后应用 60 件。|
|新联合路径|从 caa24109 应用相同 95 件，50 增、45 改，与新 60 件路径无交集。|

两条路径的目录重建都得到 **ed62f18655b19db2396a84e7f7caa9297d9fb2e7**。按旧树 22,893 项加 42 个新路径推算 22,935 项。该数为增量推算。三处应分别核对的是完整树、目录及单个文件。25 份最终文件在 c45529d0、合并上游和候选间相同。旧联合改动仍包含 hepta-cell-population 命令的四个文件，整个 hepta-neuron/src 目录并不相同。上游此次未修改 Cargo.toml 和两份工作区锁。95 件带入联合锁，不能把旧上游日志当作已用联合依赖跑过的证据。

## 证据时间与资格边界

以下均为记录中的 2026-12-29 UTC。Git 提交时间和测试记录来自不同系统，顺序不提供独立的可信时间证明。

1. 4da9b93f 的提交时间为 06:52:50。07:01:24 启动 neuron 测试，07:01:47 启动三个消费者的全目标检查，07:03:33 完成。工具路径的四次提交时间为 07:02:14、07:03:14、07:05:51、07:06:49。因此测试不能从记录上归入稍后发布的 58ec5767 整树。
2. 07:10:37 开始修整，07:10:47 执行格式化。c45529d0 记于 07:17:35，平行提交 1466940f 记于 07:19:14，合并 caa24109 记于 07:24:52。
3. 研究源 f564ad39 和基线 b46b15eb 的目录证据已按固定 Git 对象核对。18 件研究原文直接进入测试，7 件经过选择性整合。旧 13 个文件的基线哈希逐件匹配，12 件在基线没有对应路径。上游自述 SOURCE_SELECTION 是临时环境重启后依据已存候选及 Git 对象重新整理的来源清单。它不能证明原丢失清单字节相同。
4. 每个集合按路径排序，将路径、NUL、文件 SHA-256 的十六进制文本和 LF 连接后再做 SHA-256。测试集共 276,100 字节，摘要为 `56ce2e399f13941ca47ffff6e015f4b9b29827bc45b87eb1eb9cbaee00d41bd0`。最终集共 276,107 字节，摘要为 `5c6155de47c6d442316755b6a75a1760670e3b943a08dcf3e6d7fe33e6a98b28`。
5. 两集只差 cell_journal.rs 的 header 参数行。最终文件第 488 行参数后有一个新增尾逗号。原说明里“没有 token 差异”的字面表述过强。按本包的普通词法分割，去掉该逗号后非空白序列一致。这与常规格式化相符，既非 Rust 编译器等价性证明，也不能代替测后版本复跑。更早阶段 A 的 12 个最终引用与 4da9b93f 对齐，其中 historical_credit_tests.rs 的更早测试摘要与阶段 A 终稿有别，已分列。

原执行命令按顺序如下，供追溯历史配置。

~~~sh
just test -p codex-hepta-neuron --locked --retries 0
cargo check -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-hepta-intelligence --all-targets --locked
just fix -p codex-hepta-neuron --locked
just fmt
~~~

前两步均退出 0。第二步提供编译检查证据，未执行三包的业务测试。后两步也均退出 0。合并的测试与编译检查 stderr 有 97 行 warning 前缀，修整流另有 1 行。计数包括汇总行。Nextest 启动记录写明 7 个二进制，实际 PASS 分布于 6 个，库 329 项，shadow readout 7 项，Pen 4 项，QVI 两组 4 和 1 项，plasticity probe 3 项。25 个变更文件中 8 个测试文件可按模块全名对应 38 行 PASS，其中 12 条是旧日志模块已存在的同名测试，另 26 条声明位于新增文件。其余测试在同包执行，不能把 348 全部称为新增覆盖。

## 七族与能力

以下相对 Rust 路径均从 codex-rs/hepta-neuron/src 起算。

|族|通过内部一致性检查可配的专属角色|七分区例中的角色和检查点|
|---|---|---|
|Perception|Representation|Representation / Sparse|
|Memory|MemoryRead|MemoryRead / TemporalTrace|
|Prediction|Predictor|Predictor / TemporalTrace|
|Control|Value、Decision、Planner、Router|Decision / Sparse|
|Action|ActionProposal|ActionProposal / Sparse|
|Verification|Evaluator|Evaluator / Sparse|
|Learning|Plasticity|Plasticity / Sparse|

* **[已实现]** cell_role.rs 第 27、50、128 行定义七族、角色选择及绑定。10 个专属配对加每族均可用的 Communication，共 17 个。绑定还要求 scope、代际、参数包、目标和评估配置一致，并区分证据主体与模块主体。宿主仍负责身份与预算。角色声明本身不授予执行权。
* **[已验证]** cell_role_journal_tests.rs 第 135、242 行对应 17 个配对和重放。cell_mixed_journal_tests.rs 第 10、20、170、197、205 行固定两个 TemporalTrace 槽和五个 Sparse 槽，用 first/next 两步检查历史、读回和 Sparse 对照。作用域为文件夹具和同一测试进程内的重开。没有七个独立模型、独立运营者或真实第三方采用的证据。
* **[已实现]** cell_kernel.rs 第 37、71 行为受限的检查点与内核接口。cell_journal.rs 第 445、454、458 行先重算并比较检查点，再落盘。cell_journal_codec.rs 第 346 行复用提交校验。mixed 对两类检查点分开分派，类型不匹配时拒绝。原 CJ03 与 Sparse 兼容有两条定向测试，覆盖范围限其输入。
* **[已验证]** temporal_trace.rs 的首步直接取输入，后续使用整数计算的时间加权更新。cell_temporal_journal_tests.rs 第 125、173、204、215、244 行使用记录型推理端口，重开后再次请求会读取已有状态，测试检查 DENY_ALL。挂起恢复还覆盖已有推理回读与超期弃权。temporal_trace_tests.rs 的 HIA 名称测试在 Rust 内比对固定摘要，不构成本轮外部 HIA 执行。此处没有运行模型。
* **[理论可行]** 在宽度 1 至 256、正时间常数不超过 86,400,000,000 微秒、严格增加的 u64 时间和输入分量绝对值不超过 2^27 的条件下，后续分量按 `(tau × old + dt × drive) / (tau + dt)` 向零截断。正权重凸组合及截断保持范围，分子绝对值小于 2^92，适合 i128。误差绝对值之和不超过 2^36，适合 i64。该推导仅说明此运算的界，未给出学习效果或全域系统证明。
* **[未解决 / 纯概念]** 跨所有角色的统一学习及生产普通请求采用仍缺闭环证据。cell_types.rs 第 50、101、291 行的泛型默认 Sparse。cell_journal_history.rs 第 59、69、83 行、cell_journal_readback.rs 第 40 行、cell_update.rs 第 68 至 70 行及 runtime_binding.rs 第 66、68、74 行仍使用默认或显式 Sparse。泛型执行、Temporal 记忆、角色指标和可持久化检查点，均不足以证明 Temporal 或 mixed 获得模型学习、升级、授权或收益。需另测真实上游调用者、学习输入与后继版本使用，并保留现有职责边界。

## 文件及复核层次

- names.tsv 按顺序列出 348 个二进制与完整测试名、原 stderr 行号和关联测试文件。source.tsv 对照 25 件的研究源、测试版、终稿与原基线。changes.tsv 列 60 件的路径、Git 对象、长度及摘要。
- proof.zb64 按 Base64、zlib、JSON 解包。streams 保存上游四份 gzip 原件的 Base64。核对 gzip Git blob、压缩与展开字节、两组工作流终态、命令顺序和测试摘要。stdout 原始摘要可直接复核。stderr 仅有发布版，保留 158 和 4 处测试根替换，未尝试还原私有路径。原始长度和摘要来自上游收据。原作业标识与机器字段未额外收入投影。
- github.json 为只读 Git 提交及目录投影。early.json 是 4da9b93f 的 13 个实际旧文件指纹。supplement.json 是 caa24109 上四个额外 Sparse 接口文件的身份、定位行与行摘要。离线可重建 Git 目录、核对路径与指纹，未提供额外文件全文。
- 离线模式复算归档证据，完整来源模式再逐字节读取本地 60 件和构建增量包、逆用 7 个来源差异及 1 个格式差异。未归档原机测试时的 25 文件物理目录和完整推理输入，不能据此回溯证明所有环境参数。此包仅供授权私有研究复核。
