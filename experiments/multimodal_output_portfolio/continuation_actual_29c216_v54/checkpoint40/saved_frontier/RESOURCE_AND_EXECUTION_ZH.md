# 资源与关闭合同

入口source/RUN_FRONTIER.py，独立desktop/data根。仅stdlib及复制的inert图/字解码器。-I -S -B -u后仅显式加入完整核同的source/inert，不导入provenance父代码。

work3600s、close300s、absolute3900s、normal4200s。CPU3600/3900，AS4GiB、normal memory5GiB、oneCPU、nice15、NOFILE256、CORE0。不是CPU600云profile：原大型科学档位于desktop，保存只读有独立有限预算，不申请GPU/云、长期loop或新科学。

父producer ZIP≤52GiB，原reader ZIP≤3GiB；全SHA/所有member CRC/SHA/EOF，单member≤256MiB，每档≤900256成员。whole+member流最多110GiB，另有选定metadata的有限读回，不把52GiB全档复制到新输出。稳定fd/token保持；加载小原件关闭前再全SHA/EOF核。

几何≤4908节点、fullflow≤300、reset≤102、edge≤4800；新物理/codec/kernel/law/native/target全部0。选定原typed≤1040。新平方根实际结构上限66、硬帽256，旧平方根只验平方。Fraction最大16384位，原inert4096位接口保留。

16384位限制作用于输入、序列化及逐项检查的Fraction分子/分母。两个已受限Fraction相乘相加的临时整数可到32769位；sqrt移位被除数最多16576位，不将移位前帽误当每个机器临时整数帽。原p先验分母另限1200位，正规化求和最多16项。μ、Var与加权误差求和按最多16项受限循环，累加器逐项检查；这不是对Python内部所有临时对象的逐分配证明，整个进程另外受实际AS/CPU/absolute-wall硬帽约束。

输出总帽1GiB、8192文件，单member≤256MiB；OS FSIZE为1GiB+16MiB（供完整ZIP）。source≤128件/8MiB，空闲盘≥3GiB。原报告/INDEX/所选entry/CAS/结果完整保全，超帽拒绝，不能删成摘要后说通过。此profile不保证所有达到父极限的档都能在这些时限/内存/输出帽内成功；root须据未来真实pins先做容量准入。扩大预算必须另版。

写入O_EXCL，file fsync→directory fsync→完整readback再记pin。work到限先切固定absolute-close再抛错；close handler直接os._exit(124)，不会被except吞掉。失败保存FAILED_PREFIX与已完成原件；hard-close只保证已fsync前缀及平台日志，完整bundle/receipt可能来不及。

RESULT passed只是已完成算术。最终同时要exit0、PROCESS无错、完整archive、stdout/文件receipt语义一致、零preservation errors、根后验准入。文件receipt写出后读回若失败，stdout和exit失败，不能只看先写出的passedtrue。

安装独立source-only：stdin≤1MiB，ZIP≤700000字节，展开≤8MiB/128件；全SHA/CRC/EOF、AST，60s alarm、CPU55/60、AS512MiB。全source验证后才创建新root，已存在拒绝，不覆盖；不运行消费者或数学函数。
