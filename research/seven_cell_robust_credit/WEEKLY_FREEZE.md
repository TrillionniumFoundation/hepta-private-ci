# 新时段模型冻结

沿用[预先约定](WEEKLY_PLAN.md)。在解释 C 之前以[训练清单](weekly_train.json)承诺全部模型、输入顺序和训练代码。主方法 extra_relative 与同样用 48 棵树的九种方法逐一比较。未来每一周所有对象的缓存最迟在周首已产生。当前周的真实量在下一周变为缓存，因此服务端在收到并结算本批的全部选择之前不会发送后一批。各组先完成同一周再推进时间。

[取样](weekly_calendar.py)按日期筛选原始字节，只有[拟合程序](weekly_train.py)知道本次用 A 和 B。[参数文件](weekly_frozen.py)使用定长整数、双精度数和显式树边，读取时校验结构、范围和内容摘要。原树和重新加载后的分数在两机各核对 725,200 项。每台拟合 100 个模型，分别是 10 个对象组乘 10 种方法，共 4,800 棵树，参数文件合计 110,310,808 字节。因两次下载中断，第二台用第一台的最后 5,483,065 字节补全归档，完整 SHA-256、一份历史和一份当前日历索引均相符。两份结果仍来自一个数据源。

[服务宿主](weekly_service.py)单独保存本周结果，每种方法和原阈值分别执行实际文件读取，计入位置和响应。一轮结束后重开[决策进程](weekly_worker.py)，从头读取所有已冻结参数并重放。双方使用相同机器，程序通过管道限定接口，仍处于相同用户信任域。没有操作系统级的强隔离。[复核程序](weekly_verify.py)另从有理数、直接枚举阈值和逐列重算特征出发，对照分数、排序、所有购买回执、周损失和冻结判决。HIA 计算排序键，特征和树模型执行在宿主内。

从[开发复现](WEEKLY_DEV.md)的目录继续，D 是独立空实验目录，已放入原始公开归档和编译好的周排序内核。保持固定的库版本和单线程环境。

~~~bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -S weekly_calendar.py "$D/uci321.zip" "$D/recent" | cmp - weekly_calendar.json
python3 -B weekly_train.py "$D/recent" "$D/forests" | cmp - weekly_train.json
python3 -B weekly_test.py
~~~

下列两条是承诺后才运行的步骤。服务与计分分开，确认性结果保留第一轮，第二轮只核对恢复。

~~~bash
python3 -B weekly_service.py "$D/recent" "$D/forests" "$D/week" "$D/paid"
python3 -B weekly_verify.py "$D/recent" "$D/forests" "$D/paid"
~~~
