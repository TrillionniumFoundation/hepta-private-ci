# 完整目录索引与实际阅读范围：固定 main / research 更新

## 1. 本次结论

正常 Git 单次观察的 main 仍是 45f4d808197b04a6a68ba4b2ac3d6f0c80944573，与上次已审 main 完全相同；本次没有新的 main 提交差异，因此未重复读取其生产源码正文。
research 固定为 3f02a829ce4b78320e3522fcd696dba3e8b4c19b，root tree f1f986683df1e5dda88e9bb87cc5e9b0003ddcc8。后续 ROOT 新提交不包含在本快照内。

完整目录身份核对已经完成；全仓语义审计没有完成。完整路径清单、文件名检索、字节取回、差分阅读、全文静态阅读、工程测试和真实业务运行各自保留独立范围。没有用注册表、spec、设计稿或 CI 绿灯替代生产调用链证明。

## 2. 原“12k 文件”与当前完整目录

| 固定版本 | blob 路径 | 子目录路径 | 根 tree |
|---|---:|---:|---|
| 原 ce719c539b3b2e59be459aae7286c18f57cb0709 | 12,586 | 1,669 | 136946ea9b237acca8ecf1e116fe6f58ac5871d7 |
| 后续 8e49e8b6d8ce994d898e19e336b2aa9c6884374c | 12,592 | 1,669 | 2ea60c716cdbfd5256d71743032ac3156d1bb718 |
| 当前 main 45f4d808197b04a6a68ba4b2ac3d6f0c80944573 | 12,595 | 1,669 | 4a1d67ec7de0c76cc397ceb4a740cfb01ff53fd8 |
| 本次 research 3f02a829ce4b78320e3522fcd696dba3e8b4c19b | 20,368 | 2,682 | f1f986683df1e5dda88e9bb87cc5e9b0003ddcc8 |

原完整 inventory ab92a94aa129459b45d45fc3e88a5a2851f5bbdc 与旧 8e49 文件索引 6160add88d60e5b36e6b0e07563e3f0ca31c9c4a 已实际完整取回；从各自所有叶路径、mode、Git object ID 独立重建到上述历史根 SHA，不仅沿用旧报告的文件数。
当前 main 的 14,264 个目录/文件条目与 research 的 23,050 个条目均完整列出。每棵树各有一个 symlink、零 submodule；普通文件分别为 12,594 和 20,367。Git blob size 元数据和分别为 176,183,843 B 与 1,083,322,723 B；它们不是 checkout、内存或下载开销的测量。

本次 520 个唯一 tree 响应对象全部 truncated=false。504 次有界子树查询、当前根对象和 15 份此前已发布同 SHA tree 原件组成闭包；逐目录按 Git 的规范 mode/name/NUL/二进制对象 ID 与目录排序重建 SHA。
main 的 1,670 个目录（含根）、research 的 2,683 个目录（含根）共 4,353 项全部匹配。独立 CHECKS 另有 444 个纯数据谓词通过；历史两根另核。
规范化全部条目已分片发布，目录/API 来源索引和重建方法一并保留。不是每个原 API response 都另建一份 Git blob；未上传原 response 的 computed identity 在来源索引中明确，不冒称可 fetch 原文。
自有 JS 纯数据 helper 初次因 strict eval 作用域出现 treeHash 未定义，未发候选或 Git 请求；改为同函数作用域后完成两历史根核验，错误与修正原样在 DATA_HELPER_CORRECTION.json。

## 3. 版本差异的确切含义

从旧 8e49 inventory 到当前 main 有 16 个文件差异：13 modified、3 added。三新增为 provider_turn_tests.rs、risk_budget.rs、risk_budget_tests.rs；其余涉及 Agentd/automation/control-plane/evidence/infer-worker-host/intelligence-eval。这是历史索引的差账，不能写成本次相对已审 45f4 的新改动。
当前 main 与 research 的非 tree 路径差共有 7,986 项：7,818 added、123 modified、45 removed。按顶层为 .github 35、codex-rs 212、docs 1、experiments 7,738。
两分支并非“当前 main 加单一补丁”的关系。完整差账保留双方 mode/blob/size，不能因研究文件更多而直接覆盖 main，也不能把 7,738 个实验/原件/审阅归档路径称作新增生产实现。

## 4. 阅读覆盖只按精确路径与版本认定

本包归并 21 个具名 ledger/peer 来源，共 1,060 条阅读或字节检索观察；去重后记录了 253 个有全文阅读证据的 path+blob 版本。原 8e49 账的 55 个全文、4 个部分读取、5 个具名协作阅读保留原范围，未将它们写成原全仓 12k 全文。
该目录化归并包含原 53 件账、后续 43 件宽审、当前 Cell API 消费者账、Route A 设计/实码 peer、carry 与 Z 坐标桥 peer。它不是所有历史小补丁 peer 的完备总账；没有记录不等于无人曾读。

| 当前精确版本的分类 | main | research |
|---|---:|---:|
| 具名账含全文阅读证据 | 222 | 203 |
| 只有精确版本部分阅读证据 | 11 | 13 |
| 完整取字节、字面检索或元数据阅读，但未证明全文语义 | 296 | 348 |
| 同路径旧版本全文已读，当前不同且无更强记录 | 3 | 10 |
| 本次具名账没有该精确版本的全文记录 | 12,063 | 19,794 |

各行互斥，合计分别等于完整 blob 路径数。优先级是当前全文、当前部分、当前取字节/元数据、历史全文失配、无具名记录；另保每项历史全文 IDs，不会因归类为当前检索而隐藏旧版本失配。
这些全文数包括文档、Cargo/构建文件与说明：research 的 203 中，按路径名称分类仅 133 个为“非 test 名 Rust”，17 个为 test/support 名 Rust，1 个 example，其他为文档、构建及说明等；非 test 名文件也可能含嵌入测试，不据文件名保证全部是生产代码。
425 件 Cell API 原字检索、64 件 ledger 工程输入取回、旧 54 件词法扫描均没有被提升为全文语义审阅。carry peer 只全文读 stage/runner/core/新 tests，lib 与旧测试父文件仍按选段记；Z peer 的 graph-shadow 符号扫描也未变成全文。
所有未列在 COVERAGE_EXCEPTIONS 的 inventory blob paths，默认是“本具名账没有全文记录”。这给出了完整可枚举的未覆盖集合，而不是只挑几个目录展示。

## 5. 优先生产范围及下一实际审阅

以下只列本账可证明的全文覆盖与总 Rust 路径，完整剩余路径和精确 blob 在 PRIORITY_READING_SCOPE.json；数字不是 crate 功能通过率。

| crate | Rust 路径 | 当前全文记录 |
|---|---:|---:|
| hepta-neuron | 103 | 40 |
| hepta-ndu | 54 | 30 |
| hepta-agentd | 187 | 35 |
| hepta-control-plane | 61 | 1 |
| hepta-infer-core | 21 | 5 |
| hepta-infer-worker-host | 39 | 12 |
| hepta-intelligence | 44 | 9 |
| hepta-learning-ledger | 46 | 4 |
| hepta-bellman-operator | 30 | 3 |

实际接续应先检查是否已有未归并的专门 peer，再补其剩余正文，避免重复旧门或把已审补丁重新算新发现。优先次序：

1. 当前 infer-core 的 sequence_feature_v3 55bf53df54f361d91877c7ebfe34b2fc3a21019d、shared_feature_v2 82617b24b7e136e11ec88c6a68a9efd7f91f475b、lib 6088afa2f93ef10cef2377306f905363227a226a，与已有全文旧版本不同；先重建研究分支自己的来源/消费者差分，再决定是否需要补全正文。
2. sequence_feature_cache_v4 cb4338a7112950054bee14671dbcfcf65f7878a8、native_capture_journal 92a50ff703961ec3f454c9351d5bc96109d63929、infer-core cell_batch fa8bbe165f0d400599e60715e0d00088c0e2468d 在本账没有全文记录，直接关系实际特征、缓存、调用/恢复证据，应优先于新增描述性文档。
3. Neuron cell_batch d47cc06e2e35ae1ebdc63c82674b6fc70e07c004 仍是部分阅读；它不能因单 Cell 双错误修复已审而自动继承批处理所有失败语义。
4. Group 5557036931785474c250d74253cac1226d8104fe、cell_circuit_route fb5986c9de97e1a3f2b24b7363a44b9e8cd76d3e 已有全文账，宜沿真实 candidate 构造与 Group 选择消费继续，而不是反复读取 getter 或把 trace 携带称作评分接线。
5. main 的 model_worker 7404e20f3871aee3540f78aa822352a93d28b121 与 model_worker_shared_v2 8592ed601e6cd70f1cc61b021c30c0f5ab036462 在本账仍只对应旧版本全文。main 本轮未变，不需重跑旧 main delta；后续读这些精确版本时应标新增全文范围，不凭旧研究分支实现推断其行为。

本轮未新增生产正确性缺陷，也没有准备未经源码证实的修复。已有 bounds/坐标修复、成本未知和 producer 权限等结论继续按各自代码与回执界定，不由目录状态推出。

## 6. Route A、HIA 与实际工程状态分离

在本次固定 research 树，route_a_cell.rs 与其新 tests 路径仍不存在，sparse/head/lib 还是原前像；已全文独审的五源候选保持候选身份，不把其候选 blob 与当前 tree 混并。之后 ROOT 应用时可用本账精确重基，当前表不提前认领已入生产。
本 repo 的 HIA plans、mapping、spec 与报告归档只是相应文件。本轮没有再次观察外部 Hepta/HIA main；旧外部14源 ledger 2a3ea64c7df8506d5be5d20a04db32af4999232b 不并入此仓分母，也不能据本仓资料更新认定 native loop/signed lowering 已运行。

一次正常 CI 状态观察已独立保存为 e74acbbf1e2f03536a22191a87a588a96bfa76f2：645 原 run pending，5fb 原 run in_progress；没有再次轮询、重试、取消或改预算。
Z run 50455357053 后按 ROOT 提供的完整 ZIP 完成独立验收 d1c0c706a6e04e37d52492106456e5531a545646：固定428e whole NDU 155/155、四 required 唯一成功，XML/nextest均0skip，test/fix/fmt exit0；五阶段原字不变、final patch空。它不覆盖后来 carry/Route A 或其他 crate。

本 inventory 工作只正常 Git 读取/create_blob和纯数据处理，没有 H/AST/模型/测试/formatter/ref 操作。中途另获 ROOT 明确授权运行了一次自有 ZIP 纯数据接收器；该动作单独记在 Z 交付，不混成源码或科学执行。
