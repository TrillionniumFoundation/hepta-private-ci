# Prompt factor tests 模块连接提案

原提交 9b849ab60cb26677831b3fcac409317093e9585e；原文件 codex-rs/hepta-kg/src/prompt_factor.rs；原 Git blob 7b2b4468dc1095a257d2d910569d12c9d282d420。

本批完整读了 owning prompt_factor.rs、根 lib.rs、generation.rs、root lib_tests.rs 和既有 prompt_factor_tests.rs。既有三项 prompt-factor tests 没有在这些实际模块声明中连接；Rust 不会仅因 src/ 下有一个 *_tests.rs 文件就自动编译它。

候选只追加 cfg(test)、明确路径和子模块声明三行，外加一个分隔空行。原 218 行生产文件逐字保留，三项现有测试文件不改。测试子模块可按既有 super::* 使用 owner 私有成员。没有新增冗余测试或修改算法。

这是未应用、未编译、未执行的静态提案。ROOT 可在其现有受控 Rust 环境中验证这三项原有 tests 被发现并通过，再决定合并。三个旧测试的内容已经全文审阅，但此处不能宣称它们此前或新增连接后通过。

metadata 验证将检查：原件 blob 精确相符；候选等于原件加唯一固定后缀；去掉该后缀可逐字还原原件；现有测试文件不变；diff 只产生四行追加。科学执行包、预算、候选算法和 Git ref 均未改变。
