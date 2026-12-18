# 真实 native / VM / Python 验收要求（尚未执行）

## 发布与构建

根代理先审查并发布本目录源码；之后冻结实际运行器及请求，方可编译执行。PREPARATION.json只记录源码生成、AST解析、输入语料身份及字节hash；不能把它当HIA admission或测试通过。

实际运行器为run_native_gate.py，RUN_FREEZE.json将其与全部程序、oracle和契约文件一起绑定。运行器会先比对发布提交中的精确文件，再检查251项上游文件，最后才导入HIA。当前只准备并冻结该运行器，尚未调用它；外部wall/memory约束仍须由根代理的实际启动请求落实。

复核SOURCE_BINDINGS指向的251文件快照和上游commit。逐字节核对maker重新生成的Core与发布的muni_cost_gate.hepta，固定所有输入和规则。随后用官方verify_core验证schema/类型/effects，再使用emit_program_machine与build_core(..., backend='native')产生object/shared ELF，GNU ld仅链接。保留完整build/link receipts、canonical Core、对象及ELF的SHA256与hex。

要求direct_machine_code=true，rust/c/llvm_codegen_used与fallback_used均false；不能把build receipt中的未执行声明改写成已经执行。实际加载ELF的ctypes调用证据单独保存。

## 七参数真实ABI与三方一致

函数名select_muni_action；argtypes=[c_int32,c_int32,c_uint32,c_int32,c_int32,c_int32,c_int32]，restype=c_uint32。第七参数score_3实际经过ABI栈槽。不能只做VM调用或Python模拟后声称native。

每个预注册case都分别调用独立Python reference、实际共享ELF函数、官方execute_core。VM max_steps=128、max_heap_bytes=0、max_call_depth=1，正常returned、源身份一致、零存活owner/loan。所有结果必须一致；任何trap、未完成、错配、budget_exceeded均保留并失败。

语料由gate_cases.py固定生成，预期6785例：9个可行集合/单决策终点witness × (81三值分数+16有符号极值+24严格排列)=1089；4注册k × 57预算值 × 4 horizon × 4分数probe=3648；8错误k × 8预算边界 × 4 horizon × 4 probe=1024；固定标签SHA256生成全宽分数1024。完整input hash须在执行前冻结，不因结果修改。

覆盖负预算、0、预算正负机器端点、所有0..50物理预算边界、错误或负k、H=0/1/2/U32_MAX、I32_MIN合法分数和平局、最高分动作不可行、单决策直接到25、不足以advance后FINISH的决策数。参数超出C ABI域、bool冒充整数或arity错误必须在外层调用前拒绝，不能先让ctypes截断。

逐例保存index/group/arguments/reference/native/vm/vm_ticks；保留完整压缩JSONL、其解压字节hash、实际调用次数、mismatch列表及汇总。只保留汇总零差异不够。未来可用独立小型CPU进程，外部wall上限600秒、内存1GiB，不申请GPU或运行模型；该资源界限是拟定请求，当前没有启动任务。

## 真实生成器接线是另一项验收

即使上面6785例全部一致，也只证明有限语料上的费用门实现一致性。接线必须在冻结的新运行协议中记录同一prefix/model/context/noise身份、全局预算所有者和消费身份，并实际核对每次选择后的entered/completed NFE与MAC。

应覆盖：预算不足时0模型调用；advance到1/7后的2 NFE和1控制决策预留；advance到25直接交付而没有多余FINISH调用；同一动作重复调用被阻止；部分失败仍计入已进入的调用费用；前缀变更或收据漂移不得进入模型。原有终止动作实验和新native门的正确性不能自动证明这一层已完成。

不得声称这里实现了NDU求解器、原生MLP、全模态训练、自然任务策略收益、完整后端证明或性能优势。旧五动作unit-cost gate及其原始结果保持独立，不用新语义重新解释旧结果。

