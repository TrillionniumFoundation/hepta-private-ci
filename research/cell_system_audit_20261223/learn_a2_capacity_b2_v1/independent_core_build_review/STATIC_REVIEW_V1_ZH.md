# B2 容量改版：运行核心与构建入口独立静态复核

## 结论和范围

结论为 **GO_STATIC_WITH_LIMITS**。在已读六个运行/依赖模块、两份容量/计费附录、四个 Pocket 构建准备脚本及完整差分中，未发现新增的确定性阻断。这个结论允许根代理继续审定独立阶段 GO，不是构建成功、有限资格成功或正式研究运行许可。

本次没有导入候选 Python、调用 Cargo/Reader/HIA、运行资格、读取正式 T/V/E payload 或修改候选源码。Python 容量 helper 由本审阅者实现，故不将它纳入“独立审阅”结论；由根代理另审。完整读取的原件与身份另见 REVIEW_INPUTS_V1.json。

## 1. 实际改动集合

ROG 核心根为 /home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v1。SOURCE_MANIFEST_B2.json 为 18744 B / a0235c57aae45bb69aa18f39b6da9b116cd72c6e0354da1aca935c40dc6e84e7。

对照原 73 条 B1 清单与 77 条 B2 清单，原路径没有删除：5 个已有文件变化，另加 storage_contract.py、两份 B2 合同和原 B1 清单副本。五个变化是 prospective_accounting.py、reference_loader.py、runtime_measure.py、science_gate.py 和 ledger_schema.py。没有数值优化器、训练协调器、数据分片、Q/K、候选数量、选择阈值、原成本账逻辑、E 协调器或终态写出的改动。

runtime_measure.py 逐字只将 LIMIT_OUTPUT 从 128 MiB 改成 512 MiB；ledger_schema.py 同样仅改一个容量常数。reference_loader.py 只替换新 ledger_schema 的固定 SHA。原 cost_ledger.py 9428 B / 50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b 保持。

Pocket A2 的新执行源清单为 44996 B / 636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1。对照原 175 条与新 178 条清单，唯一原文件变化是 contract.rs；另加三份父清单/差分/谱系文档。其余 17 个 Rust 源和含 58 个产品引用的 REFERENCE_PINS_V6.json 不变。本审阅者还直接将原 V9 contract.rs 与新文件全文相比较，精确差异只有：
`pub const MAX_OUTPUT: u64 = 128 * 1024 * 1024;`
改为
`pub const MAX_OUTPUT: u64 = 512 * 1024 * 1024;`。

这里对其余 17/58 的判断是已冻结清单身份比较；新构建前 common_b2.guards 会再逐文件核当前实际 checkout，不能把本次清单比较说成新二进制已经构建或执行。

## 2. 容量与科学口径

新容量是原 unit 根下递归 regular-file st_size 的合计，包含原有累积记录；不是每次 invocation 独享 512 MiB，也不是物理写入、持续峰值、RSS 或磁盘预留。A2 的 131072 目录项计数、各单文件上限、160 MiB 资产复制总量、2 GiB 科学进程树限制均保持。

STORAGE_B2 明确所有 7 臂 × 8 seed 使用同一 512 MiB 上限；1200 秒、56 分母、无重试、旧 lease、E 开放、方法和阈值不变。主机可用空间 36 GiB 以及额外运维空间是后续主机准入条件，当前观察不等于预留；512 MiB 能否容纳完整实际运行仍需保留真实运行结果，不能从容量估计推定必定闭合。

这是在原 B1 已运行部分训练/验证后，根据留存容量失败作出的显式预算放宽。代码将 formal_training_or_V_E_utility_observed 改为 True，并单列 prior_B1_E_released=False、capacity_only_revision=True 和原失败 pin，避免继续声称尚未观察任何开发效用。它没有恢复 B1 原运行或改称 B1 成功；不能说原 128 MiB 预注册预算未变。

ACCOUNTING_B2 保留 fixed_assets_prospective_B1：实际新 origin 后 setup、复制、依赖加载、科学调用、验证和科学留存计费；历史总 active_ns 继续 null，raw-to-result 完整条件继续 false。historical() 的旧 UNKNOWN、非穷尽性、失败保留检查没有弱化。不能由这次容量修订宣称全历史成本相等。

## 3. 新二进制与旧资格的区分

science_gate 改成 B2 inputs/GO schema，要求新 storage_contract、旧失败原件和精确 source/input/资产/计费 pin；旧 B1 GO 不能自动准入。admit_storage 只允许声明的 128→512 MiB 单项 override，并保留 56、1200 秒、2 GiB、131072 项及不删除/不压缩原件、不恢复 B1 的检查。

qualified_a2 明确要求新的 B2 qualification wrapper 成功，其 source_manifest_sha256 与 binary_sha256 必须同时等于本次 config 指向的候选；整体子进程和截止门必须成功。它另外读取固定 SHA 的原 V9 qualification，核原 source/binary 与旧 30 phase / 133 Reader，作为父结果，绝不把这两个历史计数写成新运行。

新谱系要求唯一 Rust 路径、17 个未改源、58 个产品引用及精确常数字面量替换。新资格独立要求 6 个实际 A2 子进程、2 个成功 invocation、4 个预期拒绝、17 Reader、0 native、0 unknown Reader 上界、0 正式数据，以及 Python 容量组 PASS。字段不足或原件非成功均不能通过该门。

计划中的六进程含旧 V9 二进制在旧上限 +1 上的一次零 Reader 对照；这也必须作为本次新探针计数。它不是重跑原 V9 30/133 名册，其余两个成功调用才产生新二进制的 train16 + owned1 共 17 Reader。门代码不能代替原件核查；完整有限资格 runner、独立 retained checker 和实际结果仍需单独冻结、审查与 GO，本次没有替它们宣布通过。

## 4. 四个构建脚本

四脚本全部完整读取，RUNNERS_MANIFEST_B2.json 为 1228 B / 07b74ecfc565e6d367817468ada0062f66ed80aa330e78f7273b113418612687，逐项对应实际读取字节。

- common_b2：固定产品 head 555b6055d7ff17abf1e503821dd95f9839213511 / tree ca426884ddc476d3f5e091b69c0751b9f1121537；源清单、18 个未追踪新例子、所有产品引用、已物化 build inputs、runner 和工具/环境均有实际身份门。未审 override 只报告键名。无隐式升级 Cargo.lock。
- prepare_b2：独立新 checkout 和 evidence，原 head 的 no-checkout sparse worktree；明确带 .cargo/.config/docs/modules 和 UI build 前置；原始 Git 命令 stdout/stderr/returncode 全留存。只安装 18 个不存在的新例子，核原 17 R1 产物与全部受保护 build inputs；没有模型或编译调用。
- observe_tools_b2：只读取 Rust 1.96.0、Cargo/nextest/just 版本、真实可执行字节及实际 Cargo config；新环境不由旧资格背书。检查后还需 root 绑定这份实际 observation 才能 build。
- build_b2：root 精确 build GO 和共享 target 释放确认后，只运行一次 --locked cargo build；BEGIN create-only 阻断重试，编译后再核源码和引用，才复制独立 binary 并核字节相同。非零编译或身份失败会保留原日志及失败结果，不能产生可用的成功二进制资格。

完整 RUNNERS_V9_TO_B2.diff 的新执行逻辑仅增加 build observed interval：从 main 入口、guards、原编译、二进制复制到 BUILD_RESULT 留存。文案明确 bootstrap 和最后 interval receipt 写出不在其中，physical bytes 与全历史 total 仍 unknown，不能把父子嵌套计时相加。其他差异是明确 B2 路径、版本和身份。

构建资源与科学单元资源必须区分：此冻结 plan 的构建是 1 Cargo job、最多 2 CPU、4 GiB、5400 秒、nice 5；准备和只读工具观察有各自独立界。该工程构建预算不是把正式 study 的单 CPU / 2 GiB / 1200 秒提高。单次 Cargo 的外层 wall/进程树终止依赖实际 h 请求和权威终态；run() 本身没有额外 subprocess timeout，不能仅凭 Python 内层状态推定所有子进程已结束。

## 5. 直接集成核查与限制

额外只读 study_entry/study_setup 及 study_driver 的 E 相关分支，未发现新 B2 fields/schema 被旧调用方硬编码拒绝的冲突。entry 先 header、原 runtime owner 与 initial_shared，再资产物化，随后才完整 qualified_a2；这保证新 binary/qualification 的实际路径可在复制后检查。旧 b1 命名的 start/scope 文件表示保留 B1 计费口径，不覆盖新 inputs/GO 的 B2 身份。

E 路径仍在全部 112 原终态后检查未闭成本、同一 56 分母的 gross+shared 预算，记录 E_RELEASE 后还核写出这份记录消耗的时间，才实际释放 E。相关 coordinator/terminal/math 源在 B1→B2 清单中未变；本次没有重新运行它们。

没有把静态审查扩大为以下结论：新 binary 已合格、512 MiB 对所有实际单元必足、旧失败已消失、未知历史成本已补齐、相同计算预算上的效用优势、任务学习成功或 RSI。后续每个阶段仍须精确绑定新 source/binary/runner 以及原始终态；失败保留，不自动重试或重命名旧结果。

本次只有文件读取、静态文本/清单比较和新增本审阅报告：0 Python 候选导入，0 Cargo，0 Reader，0 HIA/native，0 数值资格，0 正式数据，0 Git ref 修改。
