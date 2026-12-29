# 固定资源计划，尚未执行

科学规模：4个保存候选，4次evaluate_saved最多、4次bounds最多；最多20个原五根中心的残差包围。新control solve、root search、模型F/B、训练更新、旧菜单重放均0。辅助固定13组、最多256个显式参考比较，不调用evaluate_saved。

原core每Work最多2000000检查点、被接受整数参数最多4096bit。4个案例Work与1个辅助Work在越帽失败时各最多多登记1次；另一个foreign Work只构造一次interval。因此总观察上界为5×2000001+1=10000006。超位/超时的失败观察会报告实际值；4096是接纳门，不声称被拒绝的临时整数不可能已更宽。该计数不覆盖所有Python bigint指令、Fraction内部GCD或解释器开销；后者受固定很小的辅助输入、比较数量、表示上限和外层CPU/内存/时间帽约束。

科学main480s，辅助最多30s、每案例最多120s，共同绝对截止。外层H600s、CPU100%、2GiB、nice15，一fresh child。无第三方依赖安装。每源码文件低于500行；AST解析不执行模块。

runner输入上限8MiB，单件2MiB；4个完整candidate合计1539183B。七个正常输出单件2MiB，总12MiB。结果内的I/O ledger止于RESULT自身写入前；该最终写入及child真实字节由外层物理capture补齐。

拟owner全程读取384MiB、自身写入64MiB、archive24MiB、解码tar32MiB；解释器两次各允许128MiB，源码/输入/产物为固定小集合。child双流各后验完整读取上限1MiB，无静默截断。stdin原运输≤1MiB，解压原source bundle≤8MiB且须等于固定精确长度/hash；这只是一份源与保存数据的无损传输。归档实际成员数量/输入source pin由最终owner冻结逐项确定，不得扩域。

失败保留：每次实际开始、未返回阶段、checkpoint前缀、首错与后续cleanup分别记录；原四candidate保留完整。core调用异常未返回的局部root_records不作已保留承诺。超预算/失败不增加帽、不重新挑输入、不改变原1e-8比较，也不重新执行原多目标资格。
