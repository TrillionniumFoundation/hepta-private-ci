# 固定选项均值与行间变化：原32行只读分解

主child h3的候选中心化特征能量中，固定选项索引经验均值占68.3662%，行间残差占31.6338%；原child中心化logits的对应比例为67.6762%和32.3238%。经验均值argmax是第0类，32行原预测中20行与它一致。parent/child和固定child特征换parent头的计数都相同；这说明本次小adapter变化没有改变已观察的主要偏置结构。

经验均值包含文本、位置、平均状态及交互，行间残差也不能识别为纯因果状态信号。本结果不证明encoder失效，不证明单一选项文本错误，也不把均值去除当成已验证修复。

## 预声明分解和结果

每行先对7个候选中心化X；令mu=32行均值、D=X−mu。因为D跨行和为0，||X||²=32||mu||²+||D||²。对固定有效head w，同样分解Z=Xw=b+R，其中b=mu·w、R=Dw。所有五组能量恒等式与交叉项门均通过。

| 对象 | 固定均值能量比例 | 行间残差比例 | 均值argmax | 与均值argmax一致 |
| --- | ---: | ---: | ---: | ---: |
| child h3 | 68.366172% | 31.633828% | — | — |
| parent h3 | 68.366124% | 31.633876% | — | — |
| child_h3__child_head | 67.676238% | 32.323762% | 0 | 20/32 |
| child_h3__parent_head | 67.676952% | 32.323048% | 0 | 20/32 |
| parent_h3__parent_head | 67.677047% | 32.322953% | 0 | 20/32 |

child h3 + parent head只是固定特征换头对照，不是原parent完整管线。原parent自己的h3与head是单独的自然对照。三组各自预测计数均为[20,0,1,0,2,8,1]；原标签计数[0,5,8,9,5,4,1]。只对原capture报告parent/child均1/32命中，未给均值或残差分类器标签评分，也没有根据标签选方向、阈值或更好的分量。

原匹配parent/child的中心化logits与capture最大差分别约3.1171e−6、3.2191e−6，各32/32 argmax一致。这里是F64有效head的线性代数重放，没有新的原生Torch、encoder或ACT调用。

## 一个固定目标的最小parent距离

唯一SVD目标为：在固定child h3上消除全部经验选项均值对比。使用预先给定的6行正交Helmert对比C，A=C·mu，结构秩至多6。保留s > max(A.shape)·eps64·smax；用保留右奇异行空间投影计算最小原parent距离||Vret·w_parent||。只计算标量与目标残差，不形成768维投影后参数数组，不构造或评估新分类器。

- retained_rank: 6
- retained_condition_number: 1745.7400460568713
- absolute_SVD_cutoff: 2.595050341704239e-12
- minimum_parent_head_distance_in_retained_contrasts: 0.10152338210763419
- remaining_full_mean_max_abs: 2.220446049250313e-16
- distance_to_original_admissible_radius_ratio: 48.758031485967145
- head_relative_distance_lower_bound: 0.2437901574298357
- global_relative_distance_lower_bound_with_fixed_child_upstream: 0.005189272471885694

head允许半径0.00208218787784436；该固定目标的最小距离0.10152338210763419是其48.758031486倍。最小head相对距离0.2437901574超过原0.005；计入固定child W1和ACT后的global相对下界0.00518927247超过原0.0025。原完整预算没有改变。费用回执与本次全部输入身份核对，并验证其W1固定费用确为完整child差分。

这是保留对比行空间内一个指定目标的最短parent距离，不是最小分类翻转代价、任意去偏代价或收益改进代价。全均值残差2.22e−16通过预声明门，但没有F32写回、原生参数资格或分类改善结论。

## 执行和工件

作业1a2c51a028c-49c7-1cd70退出0、输出持久化，无stderr。NumPy导入后wall0.0291934秒，CPU0.0136203秒；SVD0.00188629秒。cgroup峰值54214656 B/1073741824 B，max事件、OOM和OOM kill均0。固定1线程环境、完整请求digest和终态在EXECUTION.public.json。

RESULT.public.json为25324 B，SHA3a1d71e97f1e7fceee2c8fc49b40008b334e425daab319907e3e612245b9ba18；本地与远端文件逐字节核同。实际源SHA d143b2ac7d540fc4cef2cd5919042019ff8a8d3fcc095d7d2a8b74b7ca7af0eb；独立审查在INDEPENDENT_REVIEW_ZH.md。

32行均历史TRAIN和selection暴露，没有新增观察、候选、训练、参数写入、ACT/NDU或交易收益评估。完整定义、截断规则、数值门和失败策略见PROTOCOL.declared.public.json。
