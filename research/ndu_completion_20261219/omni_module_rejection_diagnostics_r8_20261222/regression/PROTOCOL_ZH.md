# R8 诊断有限回归 / SOURCE ONLY Stage B

固定 Stage A 清单14918d50474d9edf2a7a78f500599e0cd65e0db6ad94d31da6ddb032551ceab6；父科学44204128046093579d807f25f9e99a7b19596fc2。原R7结果/源码不写、不重新运行。
本文件是执行前计划；尚无候选import、fixture、网络、Torch/NumPy、真实wheel、GPU或模型执行。

## 实际测试对象
后继子进程先核四文件闭包：候选loaded_closure.py/worker.py及原official_wheels.py/torch_overlay.py。逐字SHA固定，目录不得有额外成员/符号链接/硬链接；只对worker做AST，不导入worker。
加载的是候选LoadedClosure实际方法及原identity/snapshot/write_new辅助；用__new__填合成状态，构造器、分发发现、完整wheel/RECORD和真实maps不在本有限回归范围。
只替换模块自己的sys引用为合成模块表，Path工厂仅把/proc/self/maps替换为空合成记录，及指定的I/O故障函数。finally恢复这三项引用；不改真正sys.modules表、SYSTEM_ROOTS或原_loaded/resolve/归属判据。
所有普通文件只是临时fixture文本，从不import。唯一symlink指向同一owned fixture；observe后在finally保存name/target/真实resolve并删除这个新建链接，目标字节和收据保留；不删除旧来源或未知文件。

## 固定数量与故障
前置list(sys.modules.items())/getattr/映射构造及16384数量门仍在原diagnostic try外；这些失败只由原worker异常链保存，不承诺完整module snapshot/rejection。本回归不将其混入已知R7 loop故障覆盖。
12个顶层case按Stage A顺序，2接受/10指定拒绝或故障；case snapshot_io显式分write、flush、fsync三个子场景，因此共14次observe调用，其中2接受、12拒绝/故障。
三种I/O错误是确定的注入异常，不声称真实磁盘损坏；write/flush/fsync分支分别在相应步骤前抛OSError，部分输出保留且persisted=false。fsync子场景同时令拒绝日志写入抛另一OSError，明确核原snapshot_fsync仍为传播异常、二次rejection_write只进入永久错误表。拒绝记录写失败独立验证原路径拒绝仍传播、io_or_budget_errors永久非空。
成功快照与拒绝记录分别独立重算实际文件bytes/SHA和解码后全字段；不把诊断JSON自己的hash塞进自身。missing与bytecode尚未resolve，必须null；symlink记录真实target；Unicode字符必须无损往返。
预算例只将计数置于既有32MiB上限，不创建大文件或提高预算。close例先实际记录known小文件，拒绝后改变该fixture，实际close拒绝；worker挂入RESULT早于close由固定源码AST另核，不冒称执行整个worker。
每个case保存完整结果和异常；首个未预声明的失败停止后续case，保留active_attempt、实际traceback、已写及部分文件。结果计数planned与observed分列；checks只计本checker的need断言，不代表全部辅助函数断言。
不重复旧16例，不读取新数据，也不把此次诊断通过当R7未保存路径已知或模型通过。

## 后继执行约定
固定ROG既有CPython3.14.4；-I -S -B、禁止-O、新空-X pycache_prefix；真正解释器/stdlib/Owner身份由独立collector固定，尚待source-only交付并发布。
原有Owner必须在真实child终态+wait核码+ECHILD后认定通过，记录完整stdout/stderr及首末源身份；计划child60s、leader5s、ECHILD5s、外层120s，不自动重跑。
网络/子进程操作另以审计hook拒绝；该hook是本有限fixture的约束，不宣称通用沙箱。执行的唯一子进程由外层创建。
本批只落checker/协议/身份/AST；root审阅并预发布完整后继收据之后才允许一次资格。没有任何新Colab请求。
