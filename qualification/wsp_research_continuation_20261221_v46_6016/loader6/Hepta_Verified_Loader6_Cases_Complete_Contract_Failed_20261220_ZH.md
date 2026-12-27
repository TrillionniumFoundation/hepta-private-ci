# 源码字节加载器六例：逐例完成，执行合同仍失败

根节点只执行原冻结请求一次，原工具chunk `a697c8`，exit2。RESULT为4102 B / `933bf9ba0c25c122a449825a909a1e7286b8dc0d7541236dbfc24f2b39443898`。六个案例均有STARTED/COMPLETED且内部断言完成。保存计数与协议逐项相等，由本次事后只读核对确认；不声称原程序已到达后续全局计数断言。

程序在循环后的`not denials`失败。其后的全局计数、源/解释器读回和结束资源检查未执行。整体保持`FAILED_WITH_RETAINED_PREFIX`，不能将六个`passed=true`合并为整个资格通过。原18、旧资格、真实模型、Actor、DP、训练调用全部0。

| 实际计数 | 原保存值 |
|---|---|
| 案例 | 6 started、6 completed |
| 加载 | 6 intents、5预期失败、1 return |
| 源验证 | 11 intents、8 verified |
| compile | 7 intents、6 returns |
| module exec | 5 intents、4 returns、5 installs |
| 失败清理 | 2 steps、2新模块移除 |
| bootstrap | 1 compile与1 exec，均return |
| 未准入读取 | 1次虚拟源码open尝试，被audit拒绝 |

唯一拒绝是`open:/nonexistent-frozen-loader-fixtures/wsp_loader_syntax_bad.py`。它发生在预冻结语法失败例。编译器生成SyntaxError时尝试读取错误行；audit拒绝，解释器随后仍从内存tokenizer构造预期SyntaxError，故案例内部类型/清理断言完成。拒绝记录仍是执行合同的一部分，不因异常被Python处理而删除。

前次原18失败是SourceFileLoader尝试读六件pyc。本次直接compile已核字节，未发生那些pyc拒绝；新增失败是另一条编译错误诊断路径。两次失败分别保留，不重跑，不修改原结果。

官方CPython 3.12的[Parser/pegen_errors.c](https://github.com/python/cpython/blob/3.12/Parser/pegen_errors.c)，Git blob `d1cb91d299880e21d85e20adb76b4f90a2015a6d`，在`Py_file_input`错误分支调用`_PyErr_ProgramDecodedTextObject`。[Python/errors.c](https://github.com/python/cpython/blob/3.12/Python/errors.c)，blob `79cf4e07f3e0107560403bc2aae9a84a2c0be018`，继而调用`_Py_fopen_obj`；打开失败清错后，PEG路径才回退到tokenizer内存行。这与实际观察一致，不声称这些blob就是当前二进制的完整构建来源。源码与LICENSE随包保全。

`<string>`或linecache不能仅凭名字消除这一C级读取。最小修复收紧origin：compile前必须对应caller已核且原严格只读集合已登记的同SHA真实源。错误诊断如回读，只能读取这件已准入输入，并记录实际读次数；所有未绑定路径/cache继续拒绝。不修改audit、解释器或旧结果，也不再笼统声称所有compile失败都绝无文件读取。新增资格只针对这个origin合同，尚未执行。

成本原字段：进程CPU快照0.118339181秒，module CPU增量0.076276701秒，module wall 0.07788713599984476秒，maxrss24320 KiB；外部工具wall0.045222171秒另列。它们范围不同，没有wait4归因。

另行只读的`POST_EXECUTION_BYTE_ONLY_READBACK.json`核对当前准备源、解释器、六份actual、根回执、事件与计数。不运行loader或案例，不还原死进程环境，不能追认原未到达的结束guard。完整原两流、STARTED、CASE_EVENTS、RESULT、TERMINAL和根回执均保留。
