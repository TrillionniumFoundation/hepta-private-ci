# 新导数的隔离验证范围

复用已通过406的 numeric/hepta-types/sha2/pretty_assertions 闭包，加入有限law导数。原25测试只参与必要编译，nextest只选择 finite_law_sensitivity::tests:: 的10新组，不能报告原25重跑。不会调用生产consumer、RunStart、codec、模型、银行或eval。使用真实 hepta-types/Digest32/AuthorityPosture，不构造类型替身。此workspace不是完整仓库CI；原完整hepta-ndu lib.rs另在native_patch保留用于正式应用。
