# 随机 STOP 条件树的精确 actor 组件

已完成的内容见 `PROOF.zh-CN.md` 与 `COMPONENT_RESULT.json`。这套独立代码用 Fraction 枚举 3,468 个完整可变拓扑世界，核对整树 actor score、合法子树替换 baseline、停止后吸收、正确 terminal law 权重、跨独立首分枝的 proper-risk U-statistic，以及条件 Jensen 偏差界。

重算命令：

```sh
python -B components.py /absolute/new/COMPONENT_RESULT.json
```

输出必须使用新的文件名。执行只做确定性有理运算：0 个神经模型、0 次随机抽样、0 次优化器更新。未连接真实 Hepta 模型；抽象组件的三单位服务预算不是 190-credit 原执行账本。

`stopped_tree.py` 同时返回每个世界的完整树、全部真正执行的 actor 因素、完整概率双数导数、core 与交付计数。终端已经停止，不含伪造的后续创新。源文件保持已有神经资格、actor 学习以及原模型输入不变。

主要新接线要求：随机停止后所有叶不能简单等权；应按实际活动分枝的倒数乘积赋权。即使每个叶都是真输出，忽略这个权重会改变输出 law。组内共享 prefix 也不能当作 IID 输出；代码用不同首分枝的已归一化经验测度构造 proper-risk U-statistic。

本目录的精确组件不是动态神经 NDU 学习收益、population NDU 无偏神经梯度或全局最优的证据。当前 401e proper-risk actor 学习与固定 3shared 树资格仍保持各自的原目标；后续实际整合必须重新登记与资格。
