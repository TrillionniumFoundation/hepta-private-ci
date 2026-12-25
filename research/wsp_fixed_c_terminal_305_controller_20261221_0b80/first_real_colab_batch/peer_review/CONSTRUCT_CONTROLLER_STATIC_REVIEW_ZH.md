# 固定 C 余19批机械控制器：独立只读短审

完整只读 continue_construct_once.py 与 verify_construct_batch.py；未导入/执行、未读取真实图或 independent law。输入摘要见同目录 CONTROLLER_INPUT_PINS.json。冻结 seal.verify_job 等既有函数只按所见调用接口引用，本次不冒称重新证明全部上游实现。

控制顺序与原批准范围一致：前批已校验且释放后，核原prepared index/source/export/verify摘要，逐批计划；核明确sunfo账户、唯一无rotation候选、0active、资源/完整private intent、旧lease；每批只execute一次；非零或UNKNOWN立刻STOPPED并阻止后续；成功后原身份collect/release、导出九role、调用原seal门，再按固定轴读取case归档。OPTIMAL/INFEASIBLE/INCOMPLETE均作为科学outcome保留，未把负结论改成重跑或读取独立law。

发现一个原记录字段错误：call_once 的 TimeoutExpired 分支只取得异常中的 stdout/stderr 前缀，却在 _END.json 无条件写 complete_stdout_stderr=True。对 UNKNOWN_AFTER_LOCAL_TIMEOUT_STOP_SEQUENCE 这一状态，该字段不能作完整日志证明。正确语义应是该字段只在 PROCESS_RETURNED 成立；若超时，应明确prefix_only并从同一个原job恢复完整日志。此缺陷不会让当前控制流越过UNKNOWN，因为紧接着need要求PROCESS_RETURNED且exit0。

收到作者反馈时原 e535cf1e… driver 已启动，未改活跃源；作者表示将保留原字并附此澄清。不得为修metadata而重跑科学。若本次所有调用均正常返回，错误分支不会影响那些已返回记录的完整性；本审阅没有查询实际运行状态以宣称已全部通过。后续尚未启动的新机械控制器可修字段，但不能回写旧原件。

没有发现需要更换候选、科学算法、阈值、输入或既有负结果的理由。子进程CPU与driver自身CPU已分开命名；readback/verification计时在写盘前，仍应维持既有资源报告边界。
