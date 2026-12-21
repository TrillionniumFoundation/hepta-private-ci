# 只读观测计数与异常接收的静态约束

完整路径范围计数为 4 + 56 + 48 + 96 + 1 + 4 + 1 + 3 + 1 = 214。其中前4为 admission/data_load/native_admission/proposal，后4为 model_build/finite_solver/model_check/direction_composition。begin/end各一，故边界428；origin与report各一，故observer snapshot430。固定容量512、深度8、label128，当前正常最大深度3。

正常接收关系：
1. event begin id依次唯一，parent_id等于当时栈顶或None。
2. end对应栈顶同token，phase/label一致，exception为None。
3. 每kind entered/closed/normal均等于冻结菜单，总428events，空stack、无recording_error、flag false。
4. origin和publication各一个原始snapshot；PROGRESS完整report与RUNTIME去events后的summary逐字段相同，event_count=428。
5. 真正科学终态/完整manifest与上面关系分别检查；观察成功不推出科学质量/最优性。

失败接收不能把上述正常等式强加给部分trace。异步exception可能位于append、pop、计数之间；保留原记录，逐项指出能核和不能核的部分。recording_failed=false仅表示特定保护分支没有把它设true，不能反推没有独立end异常。真实异常、raw events和发布是否完整决定证据边界，不能删旧失败或自动重跑。

计数来自源码静态调用链；未执行observer、norm、模型、solver或接收器。INPUT JSON计数相加是允许的元数据核对，不是科学实验。
