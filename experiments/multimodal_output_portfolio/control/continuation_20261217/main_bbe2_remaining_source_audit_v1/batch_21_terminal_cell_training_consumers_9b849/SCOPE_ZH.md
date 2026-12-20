# Batch21 范围与证据合同

固定仓库 TrillionniumFoundation/hepta-private-ci，main 源快照 9b849ab60cb26677831b3fcac409317093e9585e、tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。12,636 是原树 blob 文件枚举数，不是全仓语义审计完成数。

本批严格采用 Batch20 NEXT_SCOPE_PLAN（Git 341c0bd52f2fed54e30907642e81bc783f117e4a）的 50 个未读原路径，共 677,629 B、19,069 行。全部原 blob 正常全文取得并与本地字节核对；122 个完整可见段组成每文件无缺口、无重复的全文覆盖。b21r065（cell_tests.rs 401–600）和 b21r066（601–845）所在输出因上下文容量被截断，两个请求范围全部记零信用；b21r067（401–550）、b21r068（551–700）、b21r069（701–845）完整补齐。

本批开始时 ROOT 正式接受 943 路径，Batch20 的 993 还是候选前置。期间 ROOT 以正常 e81ebb / 1191 checks 接受 Batch20；本代理又正常全文读取 ROOT_REVIEW Git d92166904060ad11e89e7393031071db6889e47b。冻结前置为正式 993；本批候选并集为 1043，等待 ROOT 独立接受。原 SELECTION 中历史状态保持原字节，不能用当前状态覆盖历史。

另外 6 个已经接受的 production 源仅补读 17 个精确范围，用于 encoder/head/NDU/训练发布消费链交叉核对；全部为零新增路径信用。完整 fetched bytes 作为原字节证据保存，不能因为取得全文而宣称本次又做一次全文件审阅。READ_PROGRESS_024/042 是各阶段不可变检查点，不改写为最终状态。

本批限普通功能正确性、资源 owner 生命周期、学习样本与数值参数消费者、恢复合同及测试含义。没有执行或导入项目源、AST、编译、测试、模型、科学、H/native；没有创建 Git tree/commit/ref。元数据脚本只核对字节、hash、行段、集合和清单，不能产生语义阅读信用。既有签名库只按正常接口语义核对，未进行密码学分析或攻防复现。

沿用既有路径分类算法：本批 45 个 test_or_test_support_source、5 个 implementation_candidate。后者包括名称未命中历史测试分类规则的 cross_owner_terminal_test_evaluation/fixture/owners 三个 fixture helper；不能把 5 个候选分类等同于 5 个生产实现。分类算法保持不变，具体语义以逐文件摘要为准。

下一批是 47 个尚未覆盖的 hepta-shadow-qualification Rust 文件，加 3 个 artifact owner/current-view 测试，合计 50 路径、385,992 B。仅固定身份，语义信用为零。本批 sources/ 是审计原字节副本，不是可编译完整 checkout。ROOT 后续实施普通修复须先核当前 preimage，并按 AGENTS 使用 just test、just fmt；只有依赖变更才追加 just bazel-lock-update 与 MODULE.bazel.lock。
