# 同一份十六模块研究构建

[总览](README.md) · [固定清单](mixed_lock.json) · [双进程结果](mixed_runs.json) · [整套复算](joint_replay.py) · [逐字节记录](joint_replay.json)

先按[最初的套件](SUITE.md)取得固定 Hepta 编译器、原数据、Rust 种群工具和同一版本的已完成运行目录。另按[十二模块扩展](EXPANDED.md)准备两次表格任务资料。以下再加上时间实验的 30 份 CSV，使用同一 [Rdatasets 提交](https://github.com/vincentarelbundock/Rdatasets/tree/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae)。所有额外输出写入新的私有工作目录。仅使用 Linux x86-64 可信源与项目二进制。工作目录和执行业务状态不能发布为研究数据。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
lab="$repo/research/seven_cell_robust_credit"
rev=1dcc2bf5f955cc1224a3e1307256e1fe86b68dae
for n in BJsales JohnsonJohnson ausbeer bricksq euretail hsales2 ibmclose milk usmelec wineind \
  a10 goog200 hyndsight ldeaths maxtemp wmurders elecequip gtemp_both jcars livestock qgas woolyrnq
do
  git -C "$work/Rdatasets" checkout "$rev" -- "csv/timeSeriesDataSets/${n}_ts.csv"
done
for n in ausair austourists debitcards guinearice h02 oil qcement sunspotarea
do
  git -C "$work/Rdatasets" checkout "$rev" -- "csv/fpp2/$n.csv"
done
python3 -B "$lab/joint_replay.py" "$work/Hepta" "$work/all/complete" "$work/Rdatasets/csv" "$work/joint"
cmp "$work/joint/completed.json" "$lab/joint_replay.json"
```

[十六模块入口](mixed_set.py)复用[十五模块加载](family_set.py)的已核对工件，逐项比对原清单。重建、链接和加载过程中核验源、核心、对象文件、库、导出位置及程序映射中的代码。两次新进程各载入 224,520 字节 ELF，核对其中 32,041 字节代码，20 项导出都被调用。每次各有 897,584 次耦合递推、89,200 次后继可达判断、7,692 次分数比较与 245,180 次权重调整。调用统计不包括所有边界测试。它们是工作量记录，不能用来表示独立样本数或性能提升。

整套实跑 14 份报告逐字节一致，等预算、迟到信用及乘法权重的 19 项测试通过。此处重新运行了部分旧测试，不累计到旧版本的测试数字中。

可分别复核三件事。

1. [继承是否有效](LINEAGE.md)。两代各自产生后继，第一批只用先前研究选择的后继，第二批保留对照。另做原标签不参与的可达性核对、逐步预测、放宽搜索限制和最优候选上界。对照的成长和资源代价保留在正文。
2. [组合是否值得](MIX.md)。将线上权重与相同信息的单项策略、等权组合、累计损失最优策略作比较，另外还原原十进制目标。
3. [超出数值范围时如何处置](WIDE.md)。原时序源与未截断十进制数据重建，保持协议后对比另外一种表示。新表示仍执行同一 HIA 数值核。

研究进程的完整重放与守护进程实际使用数值入口是两项不同的验收。前者检查了全部 20 项导出。后者应分别记录实际调用的入口、次数与被执行的决策。
