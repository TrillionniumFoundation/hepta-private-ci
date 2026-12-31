# 原 bounded stage 的最小接线清单

保持 parent/RUN_STAGE.py 原字。root可在新专属实际目录使用已有控制模式，应用以下明确接线；本包没有第二套大型调度框架，也没有执行。

1. source gate改为本包最终SOURCE_MANIFEST，必须全文件/source namespace和token前后相同；另外逐字核parent十件、HIA对象fc1b9c…与两个固定输入。旧parent manifest只作来源，不能接受本包当作旧source。
2. compile argv见EXECUTION_PLAN：原Cflags加-no-pie与冻结native/NATIVE_OBJECT.o，输出新binary。保存compiler完整argv/stdout/stderr/退出与binary pin；对象应从完整source检查得到，不接受header自报SHA代替。
3. native argv多一个独占新HIA_CALLS.jsonl路径；STDOUT.original仍是完整原数学trace，STDERR.original全保。固定INPUT原字不重建。把HIA_CALLS的whole pin/token、native binary及source before/after加入PROCESS。
4. saved argv改为read_hybrid_saved.py，同时传INPUT、CASES、完整数学trace和HIA_CALLS；保存父RESULT/MUTATIONS与新HIA_CALLS_REVIEW/HYBRID_RESULT全部原件。reader是独立新进程，不调用model/native/构根。
5. root每阶段先保存真实normal；source、父PROCESS、binary、trace before/after按同样完整字节门；任何unknown按原身份处理。成功须完整外部退出0且无timeout／截流，以及HYBRID_RESULT passed；旧数学RESULT alone不够。
6. 原资源compile60/CPU45+5/AS768MiB，native60/45+5/256MiB，saved135/120+5/768MiB，FSIZE16MiB、NOFILE64、singleCPU/nice15沿用。外层TERM/KILL各5秒为额外关闭界，完整外部调用必须有不可续的终止／保全约束；不可把无新owner代码说成已资格化外层。

当前new compile/native/saved actual均null，根审flags均false。ROOT_REVIEW.template.json和计划给出完整可审输入，而不是分配或执行授权。
