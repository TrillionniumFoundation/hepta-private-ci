# 固定677d的实际actor输入约束：ROOT独立审阅

## 已完成的结论

已全文审阅124行数学说明 `541aae7989ffad17759fd5f1ce80d3834f90744c`、172行保存数据reader `0facdf38e034b243d2ede17f7dc67e4cc2576a31`，并对新增两张矩阵执行独立BigInt有理数代数检查：**1,786项全部通过**。作者另外从原八树和八个payload包得到3,847项保存数据检查；此前ROOT在原public矩阵上的5,606项检查仍为独立历史结果，不计入本次新检查数。

72次决策中，完整22词/88-byte actor输入只有40组，完整公开历史有64组。原public矩阵保留原字；新矩阵增加120个image/audio/video同父±分支的相同策略约束，形成360变量、232等式、392不等式。消元形式为200变量、40流等式、232不等式。行数不代表线性独立秩。

## ROOT核验的数学实质

实际policy参数仍共享115个F32词。固定生成器/flow/encoder/head和当前后端语义后，policy只读h、remaining派生的两词和request mask。completed_modalities影响合法菜单而不直接作为actor输入；当前完整树的mask、completion和合法菜单都固定，所以此前按h/remaining/completion分组与本次完整输入分组相符，不能向其他任务外推。

相同首动作的两个机会分支到达质量均为根动作质量的一半。由于根动作有正下限，相同条件策略等价于两个分支的occupancy逐动作相等。ROOT逐条确认新增120行的方向、索引和零RHS；没有把不同父分支强行合并。

消元变量w是两个分支occupancy之和，反向lift每个分支为w/2。ROOT独立核验全部原流、minmass、32质量行、360 baseline值、200目标系数列表和584叶：根STOP质量为x4，首步STOP为w/2，第二次refine叶为w/4。原叶reward先指数后期望的顺序、原95899底线κ、全局1/8仅一次均保留。没有先平均reward再指数，也没有重设质量底线。

对相同λ≥0的Lagrange修正系数，公共域在非text分支分别最小化后平均；feature域必须先平均五维向量再最小化。局部最小值为(Σv+11 min v)/16。alias行u+−u−的自由乘子取(v+−v−)/2，两个flow乘子取min平均向量，非负minmass乘子取平均向量减其min；代入原列恰恢复相应系数。ROOT全文核对该推导及另行准备的879行双域DP实现；数值结果需实际执行另报。

## 精确的结果边界

固定同一生成器、信息、机会核、费用和32底线，有NN类⊆feature类⊆public类；所以相应最优CE满足NN≤feature≤public。独立feature表仍不等于同一共享神经网络可实现策略，松弛极点不能直接装入模型。尚无本包产生的exp/log值、数值上界、最优差距、训练接受或部署结果。

作者DELIVERY内的“independent mathematical peer pending”是封存时状态。本ROOT文档给出后继审阅，不改写原件。ROOT独立reader最初因临时工具存储键缺失在解析输入前停止；随后从正常Git重新完整读取原public矩阵并通过检查。没有科学执行失败被隐藏、没有重跑模型。

## 复核入口

- [作者证明](FIXED677D_FEATURE_POLICY_LP_ZH.md)、[原始保存数据检查](FEATURE_REPORT.json)。
- [独立BigInt检查程序](ROOT_ALGEBRA_READER.js)、[全部1,786项结果](ROOT_ALGEBRA_CHECKS.json)。该JS文件是函数体：以new Function(source)取得review函数，再传入原public、raw feature、reduced feature和作者报告四个JSON对象；无网络、模型或exp/log调用。
- 原public矩阵 `65a2eaf2c33de1966550cf7c0e3637001e1339d6`；新raw `6ac5ddb9c48a6a62870afe7edf0d375ca18a0473`；新reduced `3e715a50f5b3b20341d7819be28a0581fd1ea8b3`。
