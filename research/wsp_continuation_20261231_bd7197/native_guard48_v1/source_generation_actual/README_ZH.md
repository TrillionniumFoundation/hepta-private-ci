# Guard48：实际源码物化与一次 Core 生成

新字节恢复身份完成 31 份原冻结源码的独占物化，11 份 Python 仅做 AST 检查；外部退出 0。原源码启动身份的历史结果仍是 UNKNOWN，正常 retirement 仅封闭其未来启动，没有把未知历史改写为零执行。

随后只查询实际 Node 文件与版本，再以原冻结生成器和已绑定独立源审调用 author 一次。外部退出 0，生成 331253 B Core，SHA256 `2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d`，19 个函数、原 9 helper 值一致且无 exports。源义检查未调用 HIA SDK、编译器、VM、native 或模型。

本目录记录 R31 截止点。派生 Core 的独立完整源审、正式 SDK 当前元数据及有限资格执行仍有各自独立准入与实际结果，不从生成成功推定通过。原源码与新的传输包装见相邻 `finite_source_owner/`、`finite_independent_review/`、`source_transport_recovery/` 和 `source_transport_independent_review/`。
