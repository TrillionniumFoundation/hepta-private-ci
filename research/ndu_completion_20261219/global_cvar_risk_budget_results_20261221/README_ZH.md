# 全局 CVaR 条件预算：91 个有限案例的实际资格

固定科学源和外层先发布，随后唯一资格真实完成：**91 个案例、485 个检查通过，科学 child 与外部工具实际退出均为 0，最终 ECHILD、observed=[]**。本目录是已保存记录的完整投影，没有重新求解、生成案例、运行模型或训练。

源发布固定于 [8c78820c02828f70b521a3482a6066a1fec63e70](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8c78820c02828f70b521a3482a6066a1fec63e70/research/ndu_completion_20261219/global_cvar_risk_budget_20261221)。[理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c78820c02828f70b521a3482a6066a1fec63e70/research/ndu_completion_20261219/global_cvar_risk_budget_20261221/THEORY_ZH.md)与[预先固定协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c78820c02828f70b521a3482a6066a1fec63e70/research/ndu_completion_20261219/global_cvar_risk_budget_20261221/PROTOCOL.md)约束本次范围。

## 实际覆盖与完整负例

| 组 | 案例 | 检查 |
| --- | ---: | ---: |
| CVaR 阈值与原子 | 24 | 72 |
| 子节点重规划 | 3 | 27 |
| 条件预算分配 | 9 | 54 |
| 有限 LP 对照 | 42 | 294 |
| policy-law mixture | 3 | 9 |
| 非线性递归 | 3 | 9 |
| 非单调反例 | 1 | 2 |
| 终端隐藏损失 | 3 | 9 |
| 新规划费用 | 3 | 9 |

全部记录及原检查均保留。通过的检查包括反例成立，不能解释为所有候选控制策略都安全或有收益。固定费用 c=1/2 的重规划例保留原根 CVaR=3/2，而 naive conditional 改选后的根值为 7/4；新增规划费用、把均值先送入 hinge、遗漏真实隐藏结果，以及非单调递归均有显式反例。完整 rational 值可在 records.jsonl.gz 中逐例查阅；checks.jsonl.gz 保存全部 485 条实际断言结果。

## 已建立的有限接线

固定根阈值 η 与尾部概率 τ=1−α，令初始条件超额损失预算 z0=τ(K−η)。决策前按真实动作/结果概率分配子预算，观察后继承对应 z，同时保留已付费用、时间和原偏好。终端约束针对条件期望 E[(L−η)+]，不能用 (E[L]−η)+ 代替。该 z 是期望 hinge 责任，不是现金、逐路径损失上限或可在每层重新设置的 CVaR cap。

固定 η、有限联合核和已计费的期望目标有线性规划对照。law mixture 与同情景线性暴露不是相同运算；一般递归 NDU 的预算递推还需单调性与政策拼接条件，不自动继承 LP、两政策混合或神经参数全局最优结论。

[learned-risk 后继理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b0a0dbe4cfd6a7d3bd4a7757f932e9e088e8859/research/ndu_completion_20261219/global_cvar_learned_risk_20261221/THEORY_ZH.md)是另一个 SOURCE ONLY 文稿。它提出核覆盖、单侧 risk critic、同时统计覆盖或失效预算的条件；这些条件尚未在真实模型上校准，未计入本次 91/485。其他后继资格须另有自己的实际退出与结果，不继承本次通过数。

## 来源与真实退出

科学 freeze：f35bcf2edc61112c7a5ef3115836daafa06647b6c03f38873abce1714fdc9c5b。外层 freeze：4c8eb16a748f8325534fbb813519ff0835504516d953a708d693f3a218726aab。源码与运行时保存身份前后相同，科学 4 文件的完整身份在 SOURCE_IDENTITIES.json。

外部真实工具 chunk 5621a4 退出 0；Popen.wait 取得 child 0，九条所有权事件以最终 ECHILD 结束。无超时、科学 stderr 或锁存日志错误。外部工具结果与内部 JSON 分别保存，未用内部 passed 字段冒充操作系统退出。完整私有原件的根清单 SHA256 为 584de0e5f2499d28d6a4da2a929a31960a1a3fa25c1065cca83c8f57b5e1bdbe，实际收据 SHA256 为 ed97ff66dd3c1a5b9a5a7921ff359f8108e1105de3782348249a2a27a0800252。

科学 main 内 0.06160396301129367 秒、外层到结果 0.4799138570087962 秒、真实工具 0.68212862 秒是重叠范围，不能相加。它们不是模型推理时延；例子中的有理规划费用也不是这些进程时间。

## 投影与结论边界

project_saved.py 仅读取封存清单、结果与日志：核对全部 19 个根 payload、嵌套清单、实际退出和前后身份；重计保存的 case/check 标识与分组，压缩后逐字节回读。没有导入原 solver 或重算数学结论。公共 gzip 解压后就是原记录字节；两个文件的大小和 SHA 在 RAW_ROOT_MANIFEST.json，公共载荷完整清单在 PUBLIC_MANIFEST.json。完整原件另作私有交付，公开结果不含连接参数、nonce 或主机路径。

这证明预声明的有限有理案例按照合同真实执行并保留了负例。它没有证明真实四模态模型的 tail law、学得 critic 全域误差、生产 CVaR、完整部署收益或全局最优；原有限理论的适用条件仍须在后端接线中单独验证。
