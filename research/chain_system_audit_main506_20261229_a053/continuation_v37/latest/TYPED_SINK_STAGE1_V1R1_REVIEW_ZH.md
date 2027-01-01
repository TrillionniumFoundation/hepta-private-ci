# Typed sink V1R1：两个存活 owner 的身份拒绝回归补强（SOURCE_ONLY）

## 修改结论

本轮只修改原 typed_identity_rejections_and_invalid_delivery_do_not_enter_append 测试，形成 **单文件 +17 / −1** 的修订。四个生产文件、原 sink 测试模块的三行 linkage，以及其余三个具名 typed 测试全部保持 V1 原字节。原 empty Weak、binding mismatch 和 invalid delivery 控制继续保留；测试方法总数仍为四。

原 V1 的源码 Page、91 成员 ZIP、Library version 0 及其 51 文件冻结包均未改写。V1R1 使用独立目录、独立报告、窄 diff 和完整 after。新归档将原 V1 ZIP 作为 parent_v1/ 中的原样成员保存，不把它当成 R1 的新源码变化。

## 独审发现的真实覆盖缺口

原 OwnerMismatch 负例只把 intent.original_writer 改为 Weak::new()。正确实现对其执行 Weak::ptr_eq 会拒绝；错误实现若仅检查 upgrade() 是否失败，也会拒绝。因此旧负例不能区分“是否同一原 writer”与“是否仍有某个 writer 存活”。

新用例使用两个独立的原 sink() fixture。A 是原测试已建立的 sink；B 通过明确的 super::sink() 建立，避免局部变量 sink 遮蔽函数。两个 fixture 各自使用独立临时目录、ledger 和 witness，没有在生产调用链中创建第二 writer，也没有对同一文件再开一个 writer。

新用例按以下顺序声明验收：

1. 保存 A 和 B 两组原 ledger/witness 的完整字节。
2. 明确断言两个 learning Arc 的分配不同，且二者原 ledger binding 相同。
3. 仅从 A 正常 prepare 合法 intent，使用原 owner()、request_id 85 和合法 observation；不篡改这个 intent 的 Weak 或 binding。
4. 将该合法 intent 传给 B 的 append_prepared。
5. 要求返回 OwnerMismatch，并分别核对 A 和 B 的两组完整文件字节不变。
6. 继续原 empty Weak、binding mismatch 和 invalid delivery 控制。

A 在调用之后仍用于原负例，B 在调用时作为 receiver 存活，两个临时目录也保留到测试结束；因此 intent 对 A 的 Weak 不是空 Weak，也没有被故意变成失效引用。不同 Arc 分配与相同 binding 使新用例针对分配身份：如果错误实现只接受任何可 upgrade 的 Weak，它会越过错误的 owner 检查，且不能依靠 binding mismatch 伪装成正确拒绝。这里没有执行错误变体，也没有把这段静态区分论证称为实际 mutation test。

## 原件与修订身份

- 固定来源仍为 shared f011f614ad0b60f0bea0e71ac86bfcc0fab27747 与 history efb0264b69a792a16ed1e86c64c652ae34dbe606 的已审单一组合，未追随可变 main。
- 原 typed 测试：8,755 B，SHA256 434ae1bd4dcbb52d21a2d12508fc6b511e55156f3f082d59eafb683bdeab2d2f。
- R1 完整 after：9,634 B，SHA256 6d236af66730485af252058db2fb24a1af35036dfe8984d82e6f660b47f7e514。
- 原 fixture 完整正文来自固定 f011 的 cognitive_retrieval_learning_tests.rs，保留其原签名测试夹具、原文件创建及原 binding。来源与完整正文随包保留。
- 旧注释中的“no second writer”改为仅说明既有 empty-Weak 控制修改私有测试 intent，避免新增独立 fixture 后出现不准确的全局表述。除这条注释及新增用例块外，旧测试正文可逐字逆向恢复。

原 V1 包：[完整源码 Page](https://chatgpt.com/space/page_79d3ff3c99788191ac2ed1658934ddf2)。固定 fixture：[f011 原测试文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/cognitive_retrieval_learning_tests.rs)。

## 已完成与未完成

已完成的 11 项检查仅为字符串／hunk 机械核对：旧 pin 相符、仅指定测试体变化、其余三个测试正文全同、逆修订可恢复完整 V1、窄 patch 可重建完整 after、限定 super::sink()、相同 binding／不同分配断言、A prepare→B append 的准确调用方向、两组文件不变断言、旧负例仍保留及四个测试名不变。完整结果随包，不把这些检查计为 Rust 测试。

根协调者报告 V1 曾取得 tool 8039f2 的实际 git init/check/apply 成功，并核 15 个 resolved 文件同字节；**该结果只属于 V1**。本轮没有运行 Git，未取得 R1 的 git apply 结果，更没有 Rust 编译、格式化或测试结果。

新 R1 保持 SOURCE_ONLY：Rust 0、formatter 0、测试 0、H 0、Owner/Provider 0、Git 0。原 typed sink 对完整 error/receipt 的保存合同以及 core/wrapper/State 尚未接入的边界不变。后续仍需原工程门验证本测试的实际类型、文件行为和拒绝结果；此次补强不授予使用许可，不新增协议、wire、生产预算或后续层实现。
