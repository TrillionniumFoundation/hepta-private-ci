# 重现顺序

需要同级 [scan](../scan/) 目录的代码和配方，以及其 [输入说明](../scan/REPLAY.zh-CN.md) 指定的原始 EXECUTION.tar.gz。已使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，单线程 BLAS。程序不会执行归档代码。模型只在本机用每批至多 16 条命令按原规格前向。优化器读取的是该前向已经生成的隐藏状态，按块扫描评分约束，不重复调用 Transformer。原始模型浮点运算版本变化可能影响逐位重算。线性规划的 HiGHS 版本和多解下的列选择也可能使重新求解的改动支持发生变化。

第一条只需标准库，校验本包散列、错误数关系、顶点覆盖下界、补丁结构和记录间的一致性。第二条需要 SciPy，验证合成数据上可以改一行的情形、同隐藏向量指定相反标签的不可行情形以及省略分区的标签隔离。它们不替代模型本身的重新执行。

~~~bash
python3 -B check_archive.py
python3 -B test_separate.py
~~~

## 不重新求解，直接验证配方与全域结果

从本目录执行，下列临时目录必须为空。activation.npy 约 981 MiB，包含所有评分槽的 float64 隐藏值。它和对应标签可从原包重建，未随文档发布。使用 --work 传入其他路径可以隔离多次运行。有独立 ARTIFACTS.json 副本时可额外传 --index。SHA-256 包和清单验证始终开启。

~~~bash
A=/path/to/EXECUTION.tar.gz
D=$(mktemp -d)
python3 -B states.py --archive "$A" --work "$D" --verify
python3 -B replay.py --archive "$A" --work "$D" --verify
python3 -B certify.py --archive "$A" --work "$D" --verify
python3 -B account.py --archive "$A" --work "$D" --verify
python3 -B interpolate.py --archive "$A" --work "$D" --verify
python3 -B gauge.py --archive "$A" --work "$D" --verify
~~~

states.py 先确认原始父网络和共享的 209 项编辑，然后执行完整网络。只按输出位置缓存最终归一化激活，核对固定 3,568 条命令的全部 59 位置。replay.py 再单独从输入字节重建网络和隐藏状态，逐元素对比，分支只在最终读出。检查四条线性规划路径的每个补丁均能正向应用并按保存的旧字逆向还原。certify.py 重新检查图中每条边的原始分数和候选的最小间隔。account.py 走单独的已缓存输出矩阵路径，包含后追加的平方铰链候选。两种重算的任务正确数及旧监督位置变化数由 check_archive.py 交叉核对。interpolate.py 重算旧位置变化预算下的解，gauge.py 核验权重范数对公共偏移和温度的依赖。追加候选使用与真实整网复验逐元素相等的缓存激活，不另称其重新运行过整个 Transformer。

## 重新求解

以下使用与上段相同的 A、D。--verify 比较结果而不重新写入原测量。主实验运行时，另从头重算 check、select 和 protected 的三个线性规划，三条路径和补丁全部一致。没有另行从头重复第四条自由线性规划。正向、反向、全域复核覆盖四个主补丁。不同求解器可能给出同样可行但逐字不同的补丁，不能用正确总数替代散列一致性。

~~~bash
python3 -B separate.py --archive "$A" --work "$D" --verify
python3 -B repeat.py --archive "$A" --work "$D" --verify
python3 -B smooth.py protected 03 --archive "$A" --work "$D" | diff -u smooth_protected.json -
python3 -B smooth.py free 0136 --archive "$A" --work "$D" | diff -u smooth_free.json -
python3 -B smooth.py free 0136 --refine --archive "$A" --work "$D" | diff -u refined.json -
python3 -B smooth.py protected 0123456 --refine --archive "$A" --work "$D" | diff -u wide.json -
~~~

补丁中每条 words 依次存类别、行内偏移、原值和新值的 float32 无符号 32 位解释。偏移 0 至 127 为输出系数，128 为偏置。必须核对输入和输出的完整 803,975 项规范散列。补丁相对于本次的 209 项候选，直接叠到未编辑的父模型会因散列不同而被拒绝。replay.py 不调用线性规划求解器。这里的激活矩阵与检查路径是可复现实验工具，不是生产节点可直接验证的低成本工作证明。
