# 八行恢复优势诊断：独立源码静审

## 范围与结论

本审阅全文静读 worker、parent、完整diff、方法、协议、封套、READY与请求。未import目标、解析保存Fraction、运行模型/DP/BFS/子进程。未发现阻止固定八行诊断的静态问题；这不是实际执行结果。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| restoration_dominance.py | 12892 | 96a6a45b1aed465e056497437988e672272577a7bf318da9b173b1dfcc473430 |
| run_once.py | 15713 | 0dfc58b7c285e7b72dc95b855954ccbb18e1bdc8a62845dff23d048ccf83d3a2 |
| SUPERVISOR_FROM_CAUSAL_V3.diff | 5191 | 127953e9f99f36500fbd08fa15662cd84916c4c6f0fb2b5dedf7f81b466727ec |
| PROTOCOL_FROZEN.json | 3869 | 8ad117a3a5fa632777e9afcf4d34972e431730f40be1ab753339470330e65e2e |
| ENVELOPE_FROZEN.json | 7941 | c8908199482bc54ba5fd2ee58f65e0844f4d66a0ee6e0a931606874e59ee80ee |

## 数学与绑定

令Δ=V_e6−V_R3。在固定共同奖励/law/有限DAG上，R3 Bellman等式成立时，T_R3(V_e6)−V_e6=(P_R3−I)Δ。新策略只在B={11,14,17,20}恢复R3，故对V_e6的局部优势为b=1_B(P_R3−I)Δ。worker传播减当前值的方向正确；恢复动作为终止时传播为0，b=−Δ。相同动作的reward/fee已在差值恒等式中消去。

worker绑定原a-scan RESULT/PROCESS/protocol/envelope/claim、两个delta、world、R3/e6及计划原字；检查556行、532个同动作零式计数、两个law负集合皆为B，逐字确认计划仅在B恢复。没有按新b再选状态。b≥0是保留旧候选价值的充分条件，失败不证明实际退化。保存值精确Bellman正确、共同状态轴/奖励/law/DAG仍是前提，本次承接原已资格来源，不重新做全价值验证。

八行各最多64边、合计512；delta首次使用懒解析；Fraction分子/分母各8192bit，超限拒绝。行完成后exclusive创建、循环写、fsync并全字读回，保留正/零/负。64条有界字段可容纳1MiB行上限；summary不重复完整边。此为源码容量分析，0边扫描。

父CPU8/10、子3/4继承相容；子alarm5秒、父观察child15秒、父总alarm60秒。唯一Popen、wait4真实成本、create-only claim、无自动重投。diff只去除旧causal V3专用失败续接段；此次上游完成门在worker中保留。RESULT.passed表示诊断完成，b条件有独立字段；全字回读/错误/完整ZIP另参与parent overall_passed。

## 未见claim/root能证明什么

源码顺序严格是：校验封套与资源→create(claim)→root.mkdir→work/scientific/control/frozen→输入预检→LAUNCH_INTENT与stdout/stderr→唯一Popen。create使用O_CREAT|O_EXCL|O_NOFOLLOW，循环写、fsync文件并close。全文没有unlink、rmdir、rmtree或删除claim/root的失败分支；cleanup只对已知子进程killpg/wait4。

因此，若当前观察确属同一文件系统与相同路径，期间没有环境替换/回滚、外部删除或目录元数据丢失，则Popen曾被调用必然留下claim和root；在这些前提下，两者不存在可推出未达Popen。不能无条件把不存在当历史科学0证明：源码没有fsync父目录，存储重置/崩溃/第三方清理可能使标志消失。缺失原始tool返回应保留为独立证据缺口；本审阅不发起任何试运行，也不自行决定重投。

本审阅没有重新核验全部17输入的数值内容，未改目标源。新增科学/目标调用为0。

