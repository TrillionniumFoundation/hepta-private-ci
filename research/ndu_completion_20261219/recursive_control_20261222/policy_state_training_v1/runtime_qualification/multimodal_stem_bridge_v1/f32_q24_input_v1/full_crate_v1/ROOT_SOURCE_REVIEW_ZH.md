# F32-word→Q24 真实 crate 接合：Root 源审阅

原子源包：`01ce2ffe839e5fc0c0b85fac029c42f0ae2305f8`，24855 B / SHA256 `aab930022266cd344d1bf8de656cdebe0af9df98051bb5564ed9c9b1a4329e3a`。
完整执行审阅包：`70b3c88efa29acdd4754cf2fc83cda529788f9fe`，163281 B / SHA256 `f92961d8ad8f2a7b09325a687bd631b02bf0e07a39e4c752aa4bab0a86c6f305`。
Root 核验全部12件成员、23项内容接合，并逐段读完准备器、原just配方与format的changed_paths逻辑。

lib 相对 PR8822 已格式化 head `5b454df88fe96c1f7d47d3f05983ee71260512dc` 仅加一个 mod 与两个 pub use，两个原转换/测试文件逐字保留。
原独立六测试已通过；本次仍需实际完整 crate 编译与测试，旧326结果不覆盖新候选。
限定复用原 bridge checkout 与独立 targets/bridge，不修改 C1、MiniLM 或研究分支工作树。
prepare 先核原已接受父源和工作树，create-only 两文件，备份后精确替换 lib；失败保留前缀。

执行授权按实际结果逐阶段生效：prepare→scoped just test→scoped just fix→just fmt。
前阶段必须真实成功并保全完整双流与源状态；test 必须包含全部真实测试和六个新增命名测试。
332 为原326加6的预计数量，实际计数以后续日志为准。
遵循原 AGENTS，fix/fmt 后不重跑 tests；若自动工具产生语义变化，需另行处理其资格，不能冒用旧测试。
本提交仅固定执行前源码和审阅；实际资格结果另存，不能由本文件推断实验已经运行。
