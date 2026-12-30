# 外部评测首次运行的检查修正

最初[冻结版本](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b963705a10730d0b67b3c2db11c5aa897991aa1a)已经取到 Semeion 文件，第一次运行到 external.py 的第一组读出核对时终止，尚未进入真值列读取、计分或任何外部类别结果输出。原因为六项拟合记录与含额外三项已见 Optdigits 评分的完整字典直接比较，字段集合不同。独立重算确认 steps、residual、initial_mass、bias、keys_sha256、v_sha256 六项完全一致。只修复两处字段比较，期望集合仍为六项拟合字段和原始的三个已见评分块。三个评分块受 DIAGNOSTIC.json 总摘要保护，不从外部目标再算。保留[第一版锁](LOCK.initial.json)。输入、特征、权重、划分、阈值、预设比较与计分均未修改。重新固定代码后再运行。
