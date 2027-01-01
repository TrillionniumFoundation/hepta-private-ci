# Fixed C 聚合纯合成资格：独立静态审阅

仅读源码、协议与launcher；未运行资格、模型、DP、LP或实际305数据。协议38afce952ad6013d6c12133e3d88f8cdbfea1c1a9c7588ef8232bafc780f76c1，runner9dc1fa5e1a71ceb5fdd30b8eb8e1c0b8af036a962ccca5be7d533e25b5e4c0ad，wrapper1195523913d3978ffa09fd233f3c470c6812f7db35a3144550d1961c486d1cd0。

结论：未发现阻断这份固定合成资格的实现错误。最终执行与真实305仍分别由root批准，不把合成通过当作真实科学或正式传输资格。

- subject bounded_aggregate 只执行其标准库导入/定义；aggregate.py仅抽取原AST的groups、summaries，顺序和节点名称有断言。没有执行aggregate.main、正式云回执路径或科学内核导入。
- 模拟时钟只替换subject函数全局字典中的time引用，runner真实time和resource限值不变；finally恢复原引用。测试明确只验证50CPU/75wall逻辑边界。实际launcher使用GNU timeout --signal=KILL 20s及python -I -S；wrapper在加载runner前下调10/11CPU、256MiB AS、nofile64、core0并固定一个CPU/nice>=15。
- open边界允许精确源码/协议、已经加载的stdlib源及明确RESULT、END两输出。正常保存RESULT与wrapper finally写END相容，均无需重新打开目录作fsync或隐含输出路径。文件fsync存在；没有把它写成完整目录fsync或OS级隔离。
- 4根三值向量81组×all_optimal两标志=162比较，独立reference使用直接Fraction有限和/除法，保留逐根均值和CVaR非回归先决条件；另有未审计、空OOD、单law风险退化和raw gate不一致控制。该范围不是所有law/baseline独立组合的穷举，但原实现遍历全部相应轴。
- 305人工行覆盖六分组、均值/最小值/成本零分母、负的零调用根；固定大分母只在有界合成参照中算，subject检查先超帽后相消仍unsupported，正根符号gate可独立保留。输出池及操作数边界具有拒绝控制。
- RESULT上限512KiB、START/END各64KiB，FSIZE1MiB，实际终态及日志仍须取得；模拟测试不代替真实资源收据。

范围注：audit钩子显式拒绝socket.*与subprocess.*，没有拦截所有os.system/fork类API。冻结源码未调用这些API，因此固定资格的0外部派发结论有源码支持；不能把此cooperative边界推广为任意程序的完整进程沙箱。

审阅人：hia_runtime_audit。


