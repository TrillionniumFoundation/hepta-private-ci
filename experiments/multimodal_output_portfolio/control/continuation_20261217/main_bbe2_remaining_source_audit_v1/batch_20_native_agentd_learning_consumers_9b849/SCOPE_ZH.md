# Batch20 范围与证据合同

固定仓库 TrillionniumFoundation/hepta-private-ci，main 快照 9b849ab60cb26677831b3fcac409317093e9585e，tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。原全树元数据含 12,636 个 blob 文件。该总数是清单枚举，不是全仓语义审计完成。

本批唯一 50 路径来自 Batch19 NEXT_SCOPE_PLAN，Git 1dddc3d49d7cd932ab6eeda65b376398c4ea5bc3。50 件原源共 749,409 B、20,529 行，全部正常 Git 全文取得并核本地原字节，按 119 个完整可见片段审阅。b20r040 的 1–250 行输出被截断，整段记零信用，再由 b20r041 的 1–125 行及 b20r042 的 126–250 行补齐。b20r081 请求末端为 1600，源实际 EOF 为 1411，账本仅计 1351–1411，不把 EOF 边界写成截断或不存在的行。

启动本批时 ROOT 尚正式接受 893，Batch19 的 943 仅为候选前置。随后 ROOT 正常接收 Batch19，951 checks，回执 5658dec400e6c43cc55337f7e4da0b37694b7bde，本代理又正常全文读取了该回执。冻结时正式基线是 943，本批候选并集是 993；ROOT 独立接受前不能称 993 已正式接受。原 SELECTION 保留产生时的历史状态，不覆盖旧字段。

两件旧已接受文件 state.rs、runtime.rs 只补读当前 composition 范围，8 个可见范围均为零新增覆盖。原 blob 全文正常取得用于身份/行界限核对；不能把仅获取全文当成这次重新全文语义阅读。下一批 50 路径、677,629 B 只准备原身份，语义信用为零。

本批工作限于普通功能正确性、数据与模型消费者接线、运行时恢复和测试含义。没有导入或执行仓库源，没有 AST、编译、模型、项目测试、科学实验、H/native 调用或 Git ref/tree/commit 写入。标准库脚本只生成/核验元数据、字节、行段和集合；Git 操作限正常只读及不可变 blob 创建后全文回读。既有签名库只核正常 API 消费语义，没有密码学分析或利用行为。

SOURCE_READ_NOTES 与 SOURCE_REVIEW_MATRIX 给出每件完整源的语义摘要；CROSS_CHAIN_FINDINGS 区分新功能缺陷、已有正面实现与测试证据边界。源码中的测试断言不是本批测试通过结果。完整覆盖要求是每件原源的所有行都可见，不因 include/mod 声明给其他文件信用。冻结后不改旧原文；如发现勘误应增补独立文件。

本批不应用生产补丁。后续 ROOT 若实施建议，应核当前 checkout preimage，使用 AGENTS 指定的 just test、just fmt。依赖修改还需 just bazel-lock-update 与 MODULE.bazel.lock。本批没有可执行 Rust 全 checkout 或构建通过的新回执；库内 sources/ 是审计原字节副本，不得当完整工作副本。
