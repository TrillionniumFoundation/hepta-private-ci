# Owner V5：POST_FIX → FINAL 静态差异复核

## 结论与范围

**GO_STATIC_WITH_LIMITS。** 对已保留的 26 个候选文件，没有发现 POST_FIX → FINAL 引入确定的数值、控制流、字段、编码、权限或测试断言变化；11 个继承 A 文件逐字相同。

本次读取了全部 21 个 RESIDUAL 原件的 72 个 hunk、全部 213 个尾逗号上下文，并核对模块及宏的原始 diff。原比较脚本由我实现，因此脚本实现自查与本次差异复核分列；root 另作独立完整审核。没有扩大 normalizer，也没有改写 RESULT、消去残差或把词法结果当编译器语义证明。

原只读 job：1a2a79d16ac-d253-1af2a，实际 exit 0、无 timeout/cancel、完整留存。RESULT 46,522 B，SHA256 4268e241d39dc5ed8f1f07f8d615c46a288707fe11d8e84394905fd66ebab8ae。POST_FIX_TO_FINAL.diff 283,889 B，SHA256 673f01b167f2ed59c8c5a307924b40fb87bbfa62fc3bd2ad849fa89a547b9f9d。

## 全部剩余差异

| 类别 | hunk 数 | 具体判断 |
|---|---:|---|
| use 拆分、排序 | 25 | 17 个文件的路径、别名和多重性不变；分组拆为单条，含 std::fs::{self} |
| where 列表尾逗号 | 6 | 只在最后约束后加逗号 |
| match 分支括号 | 6 | execute/native_state/state 各一对 hunk；原单表达式包入块，直接 return 增块内分号 |
| 单表达式闭包括号 | 14 | mem_state 4、settlement_state 10；没有新增语句、局部绑定或运算 |
| 模块声明移序 | 19 | 完整 path 属性与 mod 名称成对移动；lib.rs 八个普通 mod 排序 |
| public re-export 移序 | 2 | lib.rs 相同 18 个 pub use 重排，路径及可见性不变 |

合计 72。每个 hunk 的分类、26 文件前后 pins、21 残差原件 pins 都在 PEER_POSTFIX_FINAL_REVIEW_V1.json；没有剩余未解释类别。

三个 ordered-literal 差异仅为模块声明顺序：

- owner：state/execute/consume → state/consume/execute；
- state：intents/native/memory/settlement → intents/memory/native/settlement；
- tests：support/ports/causal/recovery/deadline/bounds → bounds/causal/deadline/ports/recovery/support。

每个 #[path] 的文件字符串始终附着原 mod 名称，没有换源、添加 cfg 或 macro_use。lib.rs 的八个模块和 18 个 re-export 也仅移序。普通注释和文档注释的内容、顺序均未变。

## 尾逗号与两处宏上下文

已检查全部 213 个尾逗号位置：函数参数、调用参数、字段、结构模式、枚举、数组，以及原有多元素 tuple pattern。未发现把单个括号表达式变成一元素 tuple 的位置。

两处 macro_context 都位于 test_support 的同一个 vec![CellJournalPartitionV2::MemPair(crate::CellMemJournalPartitionV1 { ... })]。一处是最后字段 writer_epoch: 7 后逗号；另一处是 MemPair 的唯一结构体参数后逗号。vec 仍只有一个元素，变体、字段、数值与层级不变。这不是增加 vec 元素，也不是 tuple 转换。原第 76 行与新第 130/131 行的完整 before/after context、原 tokens 已逐字收入 JSON。

## 已测与最终字节必须分开

本结论只覆盖 POST_FIX → FINAL。TESTED → FINAL **不能称为全部仅格式变化**：

1. 原 V5 已测 materials 为 11,252 B / 66add27deafe5243f68c8d007822dd30b6a31dd18fcd13444d5cfc1d6edbada0。
2. 后续已批准非 Unix 测试夹具改为 std TestDirectory，手工候选为 11,958 B / b25bda9dbc0acfe095a578744c0c9a099cb9a61219994e3e2ddf451907dd0ab8；生产前缀不变，Linux 403 项没有覆盖该 cfg。
3. scoped fix 删除 state.rs 未使用的 Decoder import。这两项已保留在原 TESTED_TO_AFTER 的 1,811 B 差异中。
4. POST_FIX 后仅运行格式化，没有重新编译、重测或 native 调用。

403/403、17 项各一次及 0 skip 仍绑定原 TESTED_SOURCE_MANIFEST a111684c…；FINAL manifest 2a7916e1… 是另一个已静态复核的字节集合，不能追认成原测试直接执行的源码。

本次仅元数据和源码文本读取，无候选导入、Cargo、Rust、native、model 或正式数据读取；不增加 Windows 或真实 21-native 资格。原失败101、apply1、各实际回执及未知成本均保留。该结论不是通用 Rust AST/宏展开/机器码等价证明。
