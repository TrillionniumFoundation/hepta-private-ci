# 真实 Hepta 初态与输出学习：八组训练的完整验证结果

八组预定训练全部完成，每组240次、每步512行；原训练源码固定于`170b3a48fc84a7d570e2bb6a00ad967a1efab9f6`。使用实际400维全law QVI状态与ResetDeposit，encoder及paired token/image head共同优化。六个Hepta模型每次训练前向64ticks，另两个direct模型没有QVI。原先的通用tanh研究与本次真实Hepta研究分别保留，不互换名称。

## 预定验证与选择

冻结fitter仅用critic_fit512行拟合三个ridge策略，再在validation256行上比较四个static与三个dynamic。direct只有一个候选。八模型共44候选，重复评价同一validation不增加独立样本数。root CE先按完整十token概率律和量化图像计算净奖励，再跨context聚合；每个Hepta dynamic按照实际controller访问数付费。eta0训练也用同一个eta4评价，便于比较同一固定目标。

| 模型 / 训练 eta | seed | 选择 | 验证 root CE (eta=4) | 平均work | 对本模型最佳static差 | optimizer秒 |
|---|---:|---|---:|---:|---:|---:|
| conditioned / 0 | 17 | static_d0 | 0.641888185 | 3.000000 | +0.000000000 | 342.953482 |
| conditioned / 0 | 71 | static_d0 | 0.663576423 | 3.000000 | +0.000000000 | 343.172411 |
| conditioned / 4 | 17 | static_d0 | 0.645532544 | 3.000000 | +0.000000000 | 341.140123 |
| conditioned / 4 | 71 | static_d0 | 0.669915841 | 3.000000 | +0.000000000 | 341.668365 |
| direct / 4 | 17 | direct | 0.733811635 | 4.000000 | +0.000000000 | 1.000982 |
| direct / 4 | 71 | direct | 0.732364492 | 4.000000 | +0.000000000 | 1.001338 |
| fixed / 4 | 17 | dynamic_ridge_10 | 0.548414280 | 35.886719 | +0.001277611 | 341.517963 |
| fixed / 4 | 71 | dynamic_ridge_0p1 | 0.532262198 | 27.175781 | +0.003314021 | 341.623425 |

fixed两个seed存在小的validation动态增益；conditioned四组全部选择static depth0，dynamic的额外计算没有通过该验证准则。eta4的conditioned相对eta0的同seed选择分别高约0.00364和0.00634，但只有两个训练seed且尚无confirmation，不作显著性结论。两个direct结果均高于旧profile的全部Hepta候选。

## 成本和表示差距

全部八个optimizer时间合计 2054.078089 秒；六个Hepta训练共有47,185,920个tick-example，两个direct为零。各run_summary另保留资格、导出及科学子程序总时间，云申请和下载不计入optimizer时间。实际运行在Colab的两核CPU，NumPy数值线程1。相同240次更新不等于相同FLOPs或墙钟预算；这批实测不支持训练加速。

旧Hepta零步readout是upper4的mean/last拼接，零步时两块重复，输入Jacobian秩至多4。direct八维hidden对五维encoder可达秩5。这一结构差异已给出独立推导和all-eight profile的函数保持权重迁移，不能靠近似参数数相同消除。另一个问题是本次body训练平均四个出口，而最终policy不一定平均使用它们；下一组16-run研究单独固定了联合控制目标和七个独立训练static路线。

## 执行、原档和剩余检验

所有44候选已通过真正target-free lazy推理对照，量化图像、退出和费用精确一致，浮点误差在保留回执内。前向入口不消费标签/目标；拟合和评价分别使用明确的数据集合。这里的量化检查不冒充全部PNG编码运行；两个direct到all-eight权重迁移另有完整PNG/UTF-8原档。

原始8个Colab ZIP均完整校验并保存在Library，`PUBLIC_ARCHIVE_MANIFEST.json`与逐run `PUBLICATION.json`绑定原档SHA、payload数及版本。Git保存完整权重、policy、训练history、验证候选律与选择的紧凑包；原始400维状态导出留在原档。所有负结果和未选候选都保留。

本时点未对这8组执行confirmation。先冻结后续all-eight研究方案，再使用原定独立确认出口；确认后不能据其结果调整本次候选。当前证据只来自8×8手写数字token/图像任务，不等于自然四模态大模型的完成。
