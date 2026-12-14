# 301 个 HIA 名称冻结引用：内容与执行证据补审

本补审把原来只记名称和 SHA 的 301 个引用补齐到精确 commit、根树、关键路径和实际源码。输入仍为原清点的 [reserved_hia_refs.csv.gz](../inventory/reserved_hia_refs.csv.gz) 与 [current.tsv](../inventory/current.tsv)，未混入快照之后浮动分支的新内容。本任务没有检出、修改或推送任何 HIA 引用，没有执行被审 HIA 程序或重跑这些头的训练、基准任务。

**HIA 已有实际计算源码和历史原生组件资格证据。本次补审仍未证明默认 Agentd 的完整 Cell 学习闭环、PopulationSparseV2 多群体状态的持久 journal、七类自发分化或 RSI 已完成。** 已存在的 CellGenerationV2 journal/continuation 和 RuntimeBindingV2 分别有其协议范围；不将它们误列为缺失对象。源码生成、机器码执行、真实调用者、持久所有权与学习效果分别核对。

执行机制详见 [native_execution_review.md](native_execution_review.md)；研究结果、受控 improver 比较及 RSI 声明边界详见 [research_claims.md](research_claims.md)。

## 1. 固定分母与实读量

| 项目 | 结果 |
|---|---:|
| 名称包含 `hia` 的冻结引用，大小写不敏感 | 301 |
| 不同 commit / 不同根树 | 298 / 295 |
| 按不同根树累计递归路径位置 | 3,032,248 |
| 全树不同路径 | 25,137 |
| 最终规则选中的树/路径位置 | 236,613 |
| 选中的不同路径 / 不同 blob | 5,768 / 6,441 |
| 原 21 个关键路径的存在或缺失绑定格 | 6,321 |
| 含 `.hepta` / 含 `.hia` 文件的头 | 259 / 1 |
| 两种扩展名的不同路径 / 不同 blob | 58 / 67 |
| 67 个语言源码 blob 的字节 / 换行定义行数 | 2,130,122 / 38,916 |

259 个 `.hepta` 头与 1 个 `.hia` 头没有重叠。剩余 41 个头没有这两个扩展名，其中仍有由 Python 生成 HIA 内核的 Q24/Cell 研究路径，不能以扩展名缺失推断没有 HIA 计算。

主选择集按显式扩展名实读了 **5,343 个不同文本/代码/配置 blob、84,101,063 字节、1,709,933 个换行定义行**。补充原始报告、调用边、对照表和一个小型历史归档后，全部阅读清单去重为 **6,188 个不同 Git blob、118,814,110 字节**；去重前清单为 6,193 行。总量包含归档容器字节，不把容器及其解压内容重复算成新的 Git blob。

上述是对象、路径和字节覆盖量；人工语义审阅范围在两份专题报告中逐项列明。没有声称对全部 118 MB 内容作逐行正确性证明，也没有把读取量算成新的实验量。依据：[inventory_summary.json](inventory_summary.json)、[source_read_summary.json](source_read_summary.json)、[verification.json](verification.json)、[language_catalog.csv](language_catalog.csv)。

## 2. 路径选择规则与追加来源

[rebuild.py](rebuild.py) 对全部 295 棵不同根树执行完整递归 `git ls-tree`，再按下列规则建立精确绑定。标签表示选择理由，不是能力分类：

1. 全部 `.hia`、`.hepta`，以及路径含 `cell`、`role`、`native`、`hia` 的位置。
2. 原清点的 21 个关键路径。
3. `codex-rs/hepta-{neuron,intelligence,plasticity,runtime,cns,agentd}/` 全部内容。
4. 与 `hepta`、`hia`、`cell` 或 `research/` 路径有关的 README、claim、algorithm-status 文档。
5. 显式补入 `docs/evidence/CLAIMS.json`、整个 `docs/learning/` 和 `docs/modules/learning.*`。

第 5 项解释了初步数字与最终数字的差别：初步为 228,336 个位置、5,739 个路径、6,380 个 blob；补入学习文档后成为当前 236,613、5,768、6,441，增加 29 个不同路径、61 个不同 blob。301 个输入引用及其 commit 没有改变。

大表 [selected_paths.csv.xz](selected_paths.csv.xz) 使用确定性 XZ/CRC64/preset 6 压缩；其 CSV 未压缩字节与最初 gzip 表完全相同。原 gzip、新 XZ 和未压缩 CSV 的长度及 SHA-256 均记于 [selected_paths_encoding.json](selected_paths_encoding.json)。其他小表保持原有确定性 gzip。

主选择集的实读扩展名记录在 `source_read_summary.json`；没有自动读取的模型、归档或二进制仍保留路径身份。两位独立审阅者从完整树表补查无上述词的实际报告、数据定义和调用者，独立记账：

| 补充范围 | 证据 |
|---|---|
| 819 个研究 path/blob 对，811 个不同 blob | [路径](supplemental_research_paths.csv.gz)、[字节](supplemental_research_blobs.csv.gz)、[回执](supplemental_research_receipt.json) |
| EVOLVE 对照、协议及递归资格材料，13 个不同 blob | [路径](supplemental_evolve_paths.csv.gz)、[字节](supplemental_evolve_blobs.csv.gz)、[回执](supplemental_evolve_receipt.json) |
| Circuit host、共同收缩条件与 improver 实现，11 个不同 blob | [路径](supplemental_followup_paths.csv.gz)、[字节](supplemental_followup_blobs.csv.gz)、[回执](supplemental_followup_receipt.json) |
| Cargo/宿主调用边、原始计时、数据源、pilot contrast 与 row4 归档 | [supplemental_sources.json](supplemental_sources.json) |

三个补充表共 930 个 ref/path 格，另有 15 条定点来源记录；各组可以共享 blob，最终总量按 Git 身份去重。

## 3. 合并后的全引用覆盖

原 5,495 个非 HIA 名称头与此次 301 个头，合并为全部 **5,796 个冻结头、5,638 个不同 commit、5,600 个不同根树**。两组共享 2 个 commit、3 棵根树，因此不能直接相加唯一对象数。原 21 路径共 **121,716 个绑定格**。

| 精确路径 | 此 301 头 | 全 5,796 头 |
|---|---:|---:|
| `codex-rs/hepta-neuron/src/cell.rs` | 4 | 2,558 |
| `codex-rs/hepta-neuron/src/cell_roles.rs` | 0 | 30 |
| `codex-rs/hepta-intelligence/src/cell_circuit_route.rs` | 0 | 194 |
| `codex-rs/hepta-agentd/src/terminal_host.rs` | 0 | 2 |
| `codex-rs/hepta-agentd/src/shared_terminal_replay.rs` | 0 | 2 |
| `codex-rs/hepta-agentd/src/cell_split_owner.rs` | 18 | 910 |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | 0 | 195 |
| `codex-rs/hepta-neuron/src/head_learning_contract.rs` | 0 | 190 |
| `codex-rs/hepta-neuron/src/weight_edit.rs` | 0 | 191 |

全分母中，七类定义路径与路由路径同头出现为 2；七类定义与 `terminal_host.rs` 同头出现为 0；三条共同出现为 0。这只是精确路径共存，不能推断编译、调用可达或生产集成通过。其他名称及生成器能力另作内容核查。

原非 HIA 头继承既有绑定，此次新增 HIA 子集为本次实读；没有将继承绑定改称本次重读全部非 HIA 源码。完整表：[combined_coverage.json](combined_coverage.json)、[combined_key_presence.csv](combined_key_presence.csv)、[combined_key_coexistence.csv](combined_key_coexistence.csv)。

## 4. 源码中的能力声明保留了什么边界

`hia/` 组件包含文本、UTF-8、补丁、解析、时间及协议状态等实际计算；配套生成、静态链接、Rust 边界和历史资格记录不能概括为“只有包装”。`joint_module_roles.json` 的 module role 则区分选入生产的工具组件与保留 oracle 等职责，不是七类神经 Cell 的分化定义。

67 个语言源码包含 9 个额外版本，差异并非都是机械改名，入口参数、可信字符串模式和协议形态需分别审查。函数与内部调用结构覆盖、人工深读及原生回执范围详见执行报告。

本补审解析全部相关元数据版本，保留缺失键原状：

| 元数据 | 不同 blob 数 | 原文件直接给出的关键事实 |
|---|---:|---|
| `hia/migration.json` | 34 | `whole_codex_rewritten`、`production_dispatch_migrated` 全为 `false` |
| `hia/verification.json` | 36 | 上述两项及 `legacy_source_retired` 全为 `false`；`opt_in_production_callers_verified` 为 6 个 `true`、29 个 `false`、1 个缺失 |
| `hia/joint_module_roles.json` | 9 | `current_build_or_runtime_executed` 为 3 个 `true`、6 个 `false` |
| `hia/toolchain.json` | 39 | 编译器、目标及模块组合按各自精确版本绑定 |

这些是历史源码中的声明，本轮没有重跑其 CI。整体迁移仍未完成，不抹去组件执行事实；组件资格也不代表当前树、默认发布、跨平台和完整产品均通过。逐字段来源及计数见 [capability_flags.csv.gz](capability_flags.csv.gz)、[capability_flag_counts.json](capability_flag_counts.json)。

Cell/Q24 生成器、联合资格、row4 条件核和受控 improver pilot 属于不同证据层。已有受控改进器比较应如实报告，不写成“从未执行”；其实际效果、对照和外推边界须同时保留，不能仅凭执行存在便宣称 RSI。两份专题报告记录具体来源与验收限制。

## 5. 核验链与复建

先用 `GIT_NO_LAZY_FETCH=1` 检查既有对象库；298 个精确 commit 当时均缺失。随后在独立 bare 审计库按精确 SHA 只读 fetch，使用 `--depth=1 --filter=blob:none --no-tags --no-write-fetch-head`。请求和完成记录：[acquisition_request.json](acquisition_request.json)、[acquisition_receipt.json](acquisition_receipt.json)。

每个 commit 和根树对象重新计算 Git SHA-1 和内容 SHA-256，每棵完整 NUL 分隔树表留摘要，每个实读 blob 重新验证 Git 身份、长度和 SHA-256。文本读取及追加对象请求分别记于 [blob_acquisition_initial.json](blob_acquisition_initial.json)、[blob_acquisition.json](blob_acquisition.json)。这些是取得证据的回执，不是执行 HIA 的回执。

复建应使用独立输出目录，保留本次历史读取记录。工具分别为 [rebuild.py](rebuild.py)、[read_sources.py](read_sources.py)、[read_supplement.py](read_supplement.py)、[summarize_metadata.py](summarize_metadata.py)、[verify_inventory.py](verify_inventory.py)；各自 `--help` 列明输入缓存及输出参数。补充读取可直接使用已发布的 `*_paths.csv.gz` 复核精确引用，而非追随浮动分支。

`verification.json` 的 `passed` 仅表示清点完整性条件通过，明确记录 `source_execution=false`、`runtime_or_learning_qualification=false`。没有在本补审新运行 HIA、Rust、训练或基准实验。

最终按 AGENTS 执行了仓库 `just fmt`，回执见 [format-receipt.json](format-receipt.json)：调用时基底为 `403107189d280147b6ff771d0e8d8cb374234c83`，实际命令退出 0，46 个变更输入的字节在调用前后相同。仓库 [format.py](../../../scripts/format.py) 的 Python formatter 只接管 `sdk/python/`、`scripts/` 和 `.github/`；本次 `research/` 下的五个审计脚本及文档没有被选入语言 formatter，因此原始输出为 `No changed files need formatting`。该记录证明按现有规则调用了必需的 gate，不宣称 Ruff/Rustfmt 已格式化这些脚本；未修改格式规则，也未在 fmt 后运行测试。

最终文件长度、SHA-256 和 Git blob 身份由 [manifest.json](manifest.json) 冻结，包含两份独立语义报告的最终版本。

范围是指定 301 个冻结头，不含全部历史提交、Git LFS 后端和未明确补读的外部资产。缺失的历史证据链接保留为未核实；外部编译器、模型与运行环境不以源码声明代替资格验证。本次补审完善 HIA 内容覆盖，后续生产接入仍须单独验证真实调用链、故障恢复与学习效果。
