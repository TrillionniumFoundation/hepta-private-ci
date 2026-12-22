# Upper32 改良残差传播界

已完成一次先冻结协议的保存数据 follow-up：固定 gap 与零质量结构使线性和式/列 max 的配对界比率中位数降至 2.9854e-5 / 9.5739e-5，但三组方法仍为 **0/192 批次、0/6144 逐例满足固定头 CE 充分下降条件**。原候选与原生接受结果不变。

- [完整结果与成本](package/RESULTS_20261221_ZH.md)
- [解析推导与有效域](package/SHARPER_BOUNDS_AND_DATA_SCOPE_20261221_ZH.md)
- [冻结协议](package/PROTOCOL.md)
- [实际机器报告](package/execution-v1/REPORT.json)
- [最小新增人口记录合同](package/MINIMUM_POPULATION_RECORDS_20261221_ZH.md)
- [完整47文件清单](package/PACKAGE_MANIFEST.json)
- [Root 独立审阅与文字澄清](root/UPPER32_IMPROVED_ROOT_REVIEW_20261221_ZH.md)
- [Root 字节、归档及全部配对记录检查](root/ROOT_UPPER32_IMPROVED_CHECK.json)

24 份新增完整 NPZ 均包含在 package；引用的旧 residual 和旧轨迹保留于相邻首版目录。Git 逐文件保存实际内容，不再重复存放 87 MB 传输归档。新增科学计算是误差界诊断，没有新的 body/law/solver/训练执行；binary64 检查不替代 native 数值包络。

[三臂实际训练与传播界图](figure/README.md)提供 PNG、SVG、重绘脚本和冻结输入。

[标量递推的结构障碍](root/SCALAR_RECURRENCE_OBSTRUCTION_20261221_ZH.md)说明该非负粗上界的加权范数不能收缩，范围限定于该 majorant。
