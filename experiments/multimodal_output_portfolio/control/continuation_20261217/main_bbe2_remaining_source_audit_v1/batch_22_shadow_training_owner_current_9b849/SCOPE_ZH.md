# Batch22 固定源码范围与执行边界

固定仓库 TrillionniumFoundation/hepta-private-ci，commit 9b849ab60cb26677831b3fcac409317093e9585e，tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。选择文件严格继承 Git 49d5932425b3988cc31da76155b16b147f7c6f64，其原文 SELECTION.json 保留当时正式 993、候选 1043 的状态。ROOT 后续正常回执 b415c570dd4642e9e887ad89f20236d57d014a29 已接受前 1043 路径。

本批完整阅读 50 个此前未覆盖的 Rust 文件、385,992 字节、10,918 行，69 个完整可见段，零截断段、零拒绝段；范围为 47 个 hepta-shadow-qualification 文件和三个 artifact owner 回归文件。另对三个已接受生产源补读七个范围，新增覆盖为零。分类为 22 implementation_candidate 和 28 test_or_test_support_source；分类只是沿用历史路径算法，不将固定 qualification provider 或测试支持解释为训练实现。

交付候选并集为 1093，只有 ROOT 独立验收后才增加正式累计。完整固定树共 12636 文件，故仍有 11543 路径未获本审计系列的完整语义覆盖；不宣称全仓完成。

本批只读取源文本、已有 Git blob、已固定树元数据；允许本地字节/哈希/行段/并集元数据校验和不可变 Git blob 创建/全文回读。未执行项目、测试、模型、优化器、科学实验、H、native、远端进程，也未创建 tree/commit 或修改 ref。既有测试定义与运行成功分开；源代码中的模型拟合调用不等于本批已执行拟合。常规哈希、签名接口仅按调用正确性和资格作用域阅读，未开展密码学分析或攻防复现。

普通功能新增项 F22-01 为驱动取消状态收束；只有最小设计与常规回归需求，没有应用共享生产补丁。owner reader 的 pending-ACK 可见性列为需要明确契约的回归边界，不未经执行或设计确认断言新缺陷。其他已接受发现不重复计数、不提前关闭。
