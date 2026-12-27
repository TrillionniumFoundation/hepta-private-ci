# T7 最终 launcher 补审

并行审阅者只读核对了修复后 `cloud_template.py.in`，SHA256 `5f009a25afcf2aeffeac64101d92fe6b26c8da7f1d2d2b456e003459f9e3b3a0`，没有修改或执行代码。

在此固定、单子进程程序范围，先前指出的缺口已补上：所有已取得 handle 的退出均经过 finally，随后 poll、必要的 killpg 和最多5秒 wait；spawn 结果未知或无法确认退出时不归档仍可能写入的结果；成功还要求无 timeout、无 launcher 异常、无清理错误。真实本地结构性 kill/reap 与已退出 child 观察见 `preflight-02`，并非科学学习或 native 执行。

`run_memory_t7.py` 的最终 SHA256 仍是 `9e8b01c0612fe14a8fa383e1eb901d8179e505d7dafa94c019b8cc1cbbf86073`。正常路径为完成所有流、核验实际更新账及native身份、fsync并关闭native、写FIT_COMMIT，再解析／评分Evaluation；没有学习回流。原始Evaluation生成和字节hash先发生，不能声称其字节对整个进程不可见。

该次补审的child等待限额为300秒，另有最多5秒清理；解包、归档不在该等待限额里。若外层直接杀死launcher，Python finally不能保证执行，仍依赖runtime的总进程收敛与托管边界；此判断不因后来调整限额改变。

此后按根任务要求，仅依据既有T5/T6真实成本，在T7运行前将child等待改为480秒、外层540秒、profile仍600秒，并增加归档成本收据；见 `PRE_FREEZE_COST_AMENDMENT.md`。本文记录该次补审的精确版本，不冒充后续修改也已由同一审阅者执行或审完；最终字节以SOURCE_MANIFEST及后续结构资格为准。科学学习、原生调用、实际新family采样和云作业仍全部为零。
