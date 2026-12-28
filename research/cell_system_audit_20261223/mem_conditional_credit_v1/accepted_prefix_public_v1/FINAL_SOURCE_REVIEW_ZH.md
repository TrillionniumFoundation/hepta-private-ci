# Core A / Caller B 最终源码静审摘要

本文件是派生说明，完整原件身份见 DERIVED_RESULT.json。源码差分按原字节发布；本文件不包含操作主机路径或私有运行配置。

## Core A

完整普通门 600 通过、1 ignored、0 retry。scoped fix 无源码变化；fmt 改六文件，20 个 hunk 经完整审阅和重建，最终源已推 102190b01115d828a8b075a479f8a5fe4fd77313。其他路径未变。没有 fix/fmt 后重测。

## Caller B

独立结论：GO_STATIC_WITH_LIMITS_FINAL_SOURCE_B。完整读取 tested/final 各四源及四份控制原件；审末再次完整读取的十二件大小、摘要与全文一致。

| 文件 | hunk | 加/删行 | 重建结果 |
|---|---:|---:|---|
| mem_exact_loss_prefix.rs | 4 | 318 / 172 | 与 final 完全相等 |
| owner_setup.rs | 4 | 105 / 37 | 与 final 完全相等 |
| port.rs | 4 | 193 / 81 | 与 final 完全相等 |
| real_call.py | 0 | 0 / 0 | 全文不变 |

tested→post-fix 只有三处不捕获状态的 ToString 闭包及一处 ExitStatus::code 闭包改为等价方法指针。post-fix→final 的 39 个尾逗号逐个核对上下文；16 个 json! 宏的完整词项均相等。路径属性仍与原模块配对，use 只展开/排序；唯一闭包增加花括号时表达式与返回值不变；类型 Result<Value> 与赋值符的邻接单独核对。

完整语义检查覆盖：三次来源复核、不可清除 UNKNOWN、派发前消耗唯一 token、BEGIN/RETURN 身份、六缓冲原字节、parent 120 秒/child 最多 30 秒原绝对期限、原 READ/结算窗口、N=1 来源、原 owner 用量和前缀前后检查、DENY_ALL、无参数采用。没有发现本轮 lint/fmt 改变这些约束。

Clippy exit 0 仍有 warning，含新测试两个固定 ID/generation 辅助 expect 及已有相关测试/库警告。最终 diff 不是“仅空白”；四处方法指针更换须与格式调整分别说明。

B 普通 197 通过/2 ignored 与唯一历史前缀 native 的资格属于原 tested 字节及其 ELF。最终四源已推 0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089，未在 fix/fmt 后重测。静审未新增执行资格。

独立 artifact-only 原件复核实际 PASS，读取 150 文件、658059 B、0 新 native；该检查核算真实数据与完整原件，不是重新编译 final。
