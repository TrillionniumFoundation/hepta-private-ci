# Q4 首次实际：工作时限失败，未通过

唯一源 MF：687da1ee13f86a1fb9ba6bdadfd80cd4eb3bba846ac6eb35309164c667492504。
producer external exec 的唯一 session 为6172，最终 chunk2df4fe、exit_code=1；完整stdout为空，stderr为 TimeoutError 且 preservation_errors=[]。

目录保留101件、87,514,966字节。其中已有13个完整物理图、18个完整值表和全部40个声明数学文件，以及N01到N05变异原件。目录没有成功的PROCESS、OUTPUT_MANIFEST、RECEIPT或NEGATIVE_INDEX，不能进入原saved成功准入，不能宣称整个Q4或梯度已通过。

ERROR.original.txt 为63字节：TimeoutError: Absolute work deadline; hard close already armed。FAILURE_PROCESS.json为154字节、status=FAILED、actual_admission=null。受审work_alarm同时绑定SIGALRM和SIGXCPU等信号，旧版没有保存具体signum；本次原件不能严格区分墙钟与CPU信号来源。

文件完成mtime的只读观察给出：相对首LOCAL_BEFORE，MATH_INDEX约70.295秒；N01约76.087秒、N02约85.375秒、N03约94.935秒、N04约108.291秒、N05约117.255秒；ERROR约119.931秒。这些是文件系统写入完成时间差，不是CPU计时或每阶段独立性能实验。完整纳秒读数另存FAILURE_COMPLETION_MTIMES.json。

修订目标是在相同点、动作、值表、16个完整变异和相同资源帽下减少重复解析/复制成本；另冻结新源码和新输出路径。失败源及原件保留，不覆盖。计算前缀只可用于明确标注的故障分析，不能转写成成功结果。

