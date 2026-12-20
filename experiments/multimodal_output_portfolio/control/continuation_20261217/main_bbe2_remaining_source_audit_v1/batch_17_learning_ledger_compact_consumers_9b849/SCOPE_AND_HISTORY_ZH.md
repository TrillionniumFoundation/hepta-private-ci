# Batch17 范围与证据边界

固定源提交为 `9b849ab60cb26677831b3fcac409317093e9585e`，根树为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本批继承 Batch16 的 NEXT_SCOPE_PLAN.json 原字节（Git `a0baa0cde2e321a101b85744acdb1e5a7d68942c`）；其中当时的 pending 字样是历史记录，未覆盖改写。当前前置接受状态由本批正常全文获取的 ROOT_REVIEW.json（Git `32085a107b1ae1eaccd89c9dfa57c3b2bc88033b`）确定：ROOT 已独立接收 793 条路径、941 项元数据检查正常。

本批 50 条路径全部不在前置 793 条中，原 Git blob 已正常完整获取并落地核字节，共 937,346 字节、25,565 行。140 个完整可见阅读段覆盖每个源文件的第 1 行至末行。b17r059 显示截断，信用为零；同一区间在 b17r060 完整重读。阅读、字节获取与元数据验证分别记录，不能相互替代。

50 件中按沿用分类有 39 个 implementation_candidate 与 11 个 test_or_test_support_source，均属于 Hepta 子树。843 是本批完成后的候选累计覆盖；ROOT 独立接收前，正式接受计数仍为 793。固定树共有 12,636 个文件，因此本交付不声称全仓审计完成。新的 NEXT_SCOPE_PLAN 仅冻结下一组身份，全部未读、零信用。

本批仅执行标准库元数据整理、哈希/原字节比对、JSON 与阅读账本检查，以及 Git 不可变 blob 创建和全文读取。没有运行仓库源码、测试、模型、科学实验或 H 操作，没有生成 tree/commit、更新 ref、部署补丁或修改数据库。原始源码、上一批交付及原失败/UNKNOWN 记录保持原字节。代码中的签名与摘要只按既有库的正常集成和序列化合同阅读，没有进行密码分析或攻防复现。

新发现与上一批的对应关系在 REPORT_ZH.md 和 CROSS_CHAIN_FINDINGS.json 中逐项标明：F17-01 是不同位置的资源工作集问题；F17-02 是已有训练/加载边界的新增消费者证据；F17-03 是待澄清的接口语义；F17-04 是已由现有测试合同排除的缺陷猜测。已有 F16-01/F16-02 不在本批重新计数。

所有交付文件保存在 Library 项目例外目录。源文件的完整全文与 identity 在 sources/ 和 RAW_SOURCE_REFERENCES.json；文件内容的普通 Git 全文回读证明由 PAYLOAD_MANIFEST、GIT_READBACK_EVIDENCE 和 DELIVERY 提供。元数据 PASS 不是 Rust 构建、测试或生产验收通过。
