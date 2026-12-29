# V51 checkpoint03：偏好切口、实际失败与精确配置资格

本快照固定在研究分支 `95e97db25a6b00ca74444da0ee01d5da1c8c63f5` 之后，追加 checkpoint03。此前核心材料、checkpoint01/02 和十个 core controls 的内容保持原字。既有 RUNNING 记录保留，下面明确区分随后收到的终态。

## 实际状态与范围

| 项目 | 保存的实际结果 | 可支持的结论与限制 |
|---|---|---|
| ψ 两切口 | producer `1a2bf581f77-49c7-ed6d` PASS；saved reader `1a2bf61dccc-49c7-ef05` PASS | 原 run 新增两个严格值求解；旧三个角不重算。saved reader 完整读回 310 成员、272 条有序记录，没有新增严格求值。 |
| F placement-v2 | `1a2bf671748-49c7-f029` FAIL，exit 1，receipt wall 1200.924568 s | 显式 CPU3、`/data` 输出、原 1200+180 s。第 8 调用在 audio tower 自注意力的 `F.softplus` 内到期，未完成四模态 F，也没有新输出准入。 |
| iterative J 环境 R2 | 完整 observer FAIL，约 1260.174 s | 第一轮完整 environment 已返回并保留 14 条原记录；重复 after 扫描没有完成。根按明确的时点证据继续准入，不把整个 observer 改成 PASS，producer 原 before/after 检查保留。 |
| iterative J 科学入口 | `1a2bf726a2b-49c7-f2ce` RUNNING 快照 | 精确 508 B CPU23 preexec；原 18000 s 工作、20100 s normal 与 16 GiB 不变。本次没有候选终态、采纳或训练改善。 |
| J saved-reader V1R1 | 安装 PASS，93 文件、60 AST | CPU23 normal 兼容源已安装；reader 尚未执行，不以安装通过代替独立读回。 |
| 原 FULL94 | `1a2be577d33-49c7-c7f3` FAIL，exit 124，stdout/stderr 均 0 | PROCESS 与 FAILED_PREFIX 原件存在；精确路径查询 RESULT、RECEIPT 均 FileNotFoundError。不能声称完整档案、72 lanes 完成或质量结论。 |
| 六案精确 allocation | `1a2bf772a25-49c7-f3f9` PASS，exit 0 | 6 solves、972 面、8 次原 run 独立 KKT、6 comparison、34 记录、120 正条件及 2 个预定损坏拒绝；46795 次计数有理操作。完整原件独立保存检查随后通过。 |

## ψ 归因的解释

原保存实数区间中，净 ΔJ 约 `2.02851499630604e-5`；P0 约 `2.02714775023680e-5`，P1 约 `2.02714777209407e-5`，A0 约 `1.06995413636199e-8`，D0 约 `2.97270075608311e-9`，interaction 约 `2.18572693215e-13`。P1 / 净 ΔJ 约 99.9326%。完整有理端点见原结果与解释文档，以上只是便于阅读的近似。

这是一组固定保存端点的有限切口归因，不是梯度贡献比例，也没有证明偏好变化符合用户效用或应当被优化。纯 ψ 切口的四个 H 结构上不变，并不消除原完整端点中 H_I 的退化；原 J-priority 的 HOLD 不改。固定外生偏好是建议的独立后继 profile，未在本次修改 producer。

- [实际完整结果](01_preference/actual/terminal_decoded/RESULT.json)
- [独立保存读回结果](01_preference/actual/SAVED_RESULT.original.json)
- [解释与后继建议](01_preference/actual_interpretation/REVIEW_AND_NEXT_PROFILE_ZH.md)
- [完整源 ZIP](01_preference/source/SOURCE_ORIGINALS.zip) 与 [源审](01_preference/source_peer/REVIEW_ZH.md)

## F placement-v2 的失败定位

21 份原始性能样本均已保全。`observed_payloads_complete_model_environment_open_begin` 在 3.787116 s；`model_environment_open_complete_four_mode_forward_begin` 在 1188.374364 s。这个 open 区间 Δwall 为 1184.587248 s，ΔCPU 为 102.684535 s，进程 read_bytes 增量为 5545459712 B。末次样本之后仍明确 WorkExpired，未返回第 8 次 model_forward。

这些观测包括原保全与观察器工作，且不是原子采样。read_bytes 是进程记账的存储流量，不是 I/O 时长；main-thread schedstat 也不是全进程等待时间分解。不能将 wall−CPU 统归为 I/O，不能因显式 CPU 与 `/data` 同时改变便宣称其中一个是单一原因。失败 receipt 报告 13717897 B / 119 成员归档，但本轮没有独立下载该完整 ZIP；原完整 stderr、失败堆栈、21 样本和该范围说明都保留。

- [失败 RESULT](02_F_placement/actual/terminal_decoded/RESULT.json)
- [最终 receipt](02_F_placement/actual/terminal_decoded/forward_once_v1.RECEIPT.json)
- [根的阶段审阅](02_F_placement/actual/ROOT_FAILURE_STAGE_REVIEW.json) / [性能摘要](02_F_placement/actual/PERFORMANCE_SUMMARY.actual.json.gz)
- [完整源 ZIP](02_F_placement/source/SOURCE_ORIGINALS.zip) 与 [原 source-only peer](02_F_placement/peer/REVIEW_ZH.md)

## J、FULL94 与 QP 的证据入口

- [环境 R2 完整失败](03_iterative_J/current_and_start/ENVIRONMENT_R2_RESULT.original.json)、[首次时点准入范围](03_iterative_J/current_and_start/ROOT_CONTINUATION_SCOPE.actual.json) 与 [CPU23 实际 START](03_iterative_J/current_and_start/ACTUAL_START.original.json)。14 条原环境记录完整保留；资源值是观察，不是后续资源预留。
- [J reader 完整源码 ZIP](03_iterative_J/saved_reader_source/SOURCE_ORIGINALS.zip)、[协议](03_iterative_J/saved_reader_source/readable/PROTOCOL_ZH.md)、[独立差分审阅](03_iterative_J/saved_reader_peer/REVIEW_ZH.md)。没有本 reader 的实际消费结果。
- [原 FULL94 PROCESS](04_original_FULL94/terminal_decoded/PROCESS.json)、[FAILED_PREFIX](04_original_FULL94/terminal_decoded/FAILED_PREFIX.json) 与 [精确路径存在性原件](04_original_FULL94/TERMINAL_FILES_INFO01.original.json)。work 14400.297330 s 在 `codec.serialize` 的 typed request 保全 / directory fsync 路径到期；native 为 17 commands / 8 contexts 的不完整前缀。这不代表 FULL94 数学或质量拒绝，也不代表缓存后继的结果。
- [QP 实际结果](05_exact_allocation/actual/terminal_decoded/RESULT.json)、[完整 actual ZIP](05_exact_allocation/actual/ACTUAL_ORIGINALS.zip)、[根保存原件验证](05_exact_allocation/actual/ROOT_READBACK_REVIEW.json) 与 [验证源码](05_exact_allocation/actual/VERIFY_SAVED_ORIGINALS.py)。完整 1193983 B ZIP 的 19 运输块、42 外层成员和原字已核；根另核 42 内层源成员、34 ACK/records、972 个原返回面、120 正条件与两个恰一拒绝。根的保存验证没有重新调用 solver 或独立 KKT，8 次 KKT 是原科学 run 内实际发生。
- [QP 完整源 ZIP](05_exact_allocation/source/SOURCE_ORIGINALS.zip)、[理论](05_exact_allocation/source/readable/THEORY_ZH.md)、[资源界](05_exact_allocation/source/readable/STATIC_RESOURCE_ZH.md)、[独立源审](05_exact_allocation/peer/REVIEW_ZH.md)。六案是固定四维有理凹二次资格，不是已训练四模态生成器，也不是 J1 联合两 child 实际实现。

QP 工作 15.141597 s，receipt 16.562522 s，user CPU 0.693898 s、system CPU 0.050428 s、最大 RSS 21676 KiB。结果支持声明输入域内六案的原精确关系；不从六案推出任意问题的性能或产品目标闭合。

## 完整性、索引与发布边界

[INDEX.json.gz](INDEX.json.gz) 给出完整发布路径、原始/存储 bytes、SHA256、Git blob、文本行数与压缩映射。所有 `.gz` 均为完整原字的确定性 gzip，已逐字 roundtrip；没有重排或截断内层 tool-envelope JSON，u64 保持原字。可浏览活跃代码与四份完整来源 ZIP 同时提供。四份源码共 148 次 AST 检查，只解析/编译为代码对象，没有 import 或执行候选函数。

[保存元数据审阅](publication_audit/SAVED_METADATA_REVIEW.json.gz) 完成 1369 项身份、normal、日志、样本与归档关系检查；14 组 normal 分别保留各自的成功、失败或运行中状态。本次 publication 没有 H、模型、codec、目标、科学 reader 或 solver 调用。元数据校验第一次因 GitHub 返回没有 `size` 字段而失败，原脚本和失败回执保留；最终直接以原 base64 字节和已知 pin 核 size/SHA/Git SHA，不把工具缺省字段补造为证据。

[声明](CLAIMS.json.gz) / [排除项](EXCLUSIONS.json) / [既有原字引用](REFERENCE_MAP.json) / [十份 core controls 同步](CORE_CONTROLS_SYNC.json) 共同限制范围。重复运输片可在完整归档与来源清单存在时明确省略；失败、ROOT_REVIEW、原始 normal 与完整关键来源 ZIP 不省略。旧 core controls 十项逐 Git API 原字核同，仅引用，不覆写历史内容。

每个建议发布阶段新增文本不超过 490 行。除 V51 根 README 的明确原字前缀追加以外，路径均只允许不存在或已经是同一 blob；不同内容必须停止合并，不能覆盖。Root 是唯一 tree/commit/ref 写入者；此候选只创建不可变 blob。
