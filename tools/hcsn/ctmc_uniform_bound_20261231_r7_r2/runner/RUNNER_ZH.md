# R7逆根修订：独立一次执行包装

科学源固定 fbbbf511ddacd43750ce9a0f9e725f3c6130258a，新请求 hcsn-ctmc-uniform-r7r2-20261231-v1。旧请求实际失败已在 ad4951f016cc4e5147591f042602936f01b13d8c 完整保留；当前新源科学0，源/包装独审放行前不计划或执行。

本包装继承 a68c7eca1fbb4c5ba0c3cf34152c04081e05dbd3 的最终代码，child仅更新目录组件与新request绑定，controller只更新三处目录前缀。builder 更新固定 source commit/request/hash，仍只AST/读取源码和生成明文载荷，不导入科学模块。PREPARATION.json 保存实际新hash、大小与准备耗时；源和科学计算门没有由wrapper改写。

## 不变的资源与生命周期

父预算 B=max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB)，B≤4GiB；child1GiB，实际总地址限额B+1GiB。父子全部线程同CPU。child CPU185/190s、父已用CPU整秒上取整后+60/+65s、每文件64MiB。所有限制实际设置/读回，provider/cgroup另记，不将总内存一律写1GiB。

child独立session，验证父PID/start_ticks/PGID，安装/读回PDEATHSIG(SIGKILL)并处理竞态。父先硬化自身资源并验证握手，再仅一次写G。gate前实际arithmetic/model未导入；entry_attempted与finally模块存在状态分别记录。父TERM/XCPU/XFSZ/ALRM走精确拥有的kill/reap；未知Popen返回不报告已回收。

整体240s从载荷解码前计起，包含物化/科学/读取/归档/hash；科学180s。child软截止min(启动+225s,整体−15s)。超时后只允许有界回收/最小失败记录，不能超时归档后宣称通过。UNKNOWN只恢复原新请求，不改幂等键重派。

## 资格、保存与执行前置

controller核对原12项上界门、6sanity、全预算成功计数、RESULTS/EXECUTION_RECEIPT UUID与SHA、源前后身份、实际资源和240s/32MiB。原粗1/50、细1/100与q/Ω保持原值。科学acceptance、wrapper accepted和最终acceptance分开；外层exit0不替代任一门。

固定目录/ZIP/收据已有即拒绝。没有备用child或备用算法。所有失败、not_started和PROGRESS摘要保留；OS强杀时未落盘RAM未知。输出CTMC_UNIFORM_RESULTS.zip / CTMC_UNIFORM_RECEIPT.json，原包装只观察拥有进程终态；云释放须外部inspect/collect。

优先fresh HeptaRuntime Colab/Kaggle；tomas旧UNKNOWN隔离。只有正式pre-submit明确不可用且本新请求云科学0时，才能按root单独放行一次ROG回退。当前仅构建新包装，不进行provider分配或科学调用。
