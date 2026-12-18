# 有限非零 g_z 参考的实际算术结果

冻结来源 commit `5cd587e702acf0a38dd61c8d09a958142ba2d91c`，源码 blob `21f1be13ad284cf9c568195465cc77eb198cc0e0`。本地 Linux / Python 3.12.16 只执行一次，实际 exit 0；3 组检查、5 个参数点全部通过。未运行模型、RNG、训练、CDF/LP 或子进程。

完整伴随真梯度 −3/25，省 g_z 的梯度 2/25；固定学习率1/16得到目标变化711/800000>0和−121/200000<0。域外提高一个终端分支1/100，离散父值反而变化−201/200000，验证声明的比较域限制。原有理数字均以分数字符串保留。

实际进程观测：CPU 0.037710092秒、Linux ru_maxrss 10,752KiB；CPU软/硬2/3秒、AS128MiB、文件128KiB、单核、nice15、core0全部已在源中设定并由结果回读。elapsed_before_serialization仅为导入之后至序列化前的程序段；外层exec返回的极小wall字段不作为科学耗时。

工具store随后重连清空，但源码/result.json在原本地目录仍存在。root只重新读取原2318B结果、核SHA256，并从完整已捕获exec响应复写execution_observation.json；没有重新执行算术。此结果补充有限二点隐式scheme的g_z接线证据，不证明连续BSDE数值收敛、一般z依赖神经训练或真实候选收益。
