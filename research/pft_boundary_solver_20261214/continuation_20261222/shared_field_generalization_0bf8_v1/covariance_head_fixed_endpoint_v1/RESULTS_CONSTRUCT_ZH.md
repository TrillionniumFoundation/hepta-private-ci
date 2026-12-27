# 固定端点协方差加权输出头：构造阶段结果

源冻结：`381592a13f9d834dbf6aadf393692fa9af7f5a7d`。协议 SHA256：`ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50`。本阶段唯一一次构造完成，未读取新 validation/test，尚无 fresh 泛化结论。

## 结论范围

仅使用原32训练文章的64个缓存 hidden 向量构成未中心化二阶矩 C，固定原目标 H、保护 P、端点 D 和 epsilon=trace(C)/128。没有新增拟合、梯度调用、优化器调用或 covariance hidden 观察。协方差头 AQ 是本次唯一主候选，原欧氏头 AE 保留为冻结参考。本次全部18个构造/部署检查通过；primary_success 仍为 null，必须等待实际 AQ 参数 Git 固定之后的独立新8文章评估。

| 固定缓存经验测度上的量 | 原欧氏 AE | 加权 AQ |
|---|---:|---:|
| 理想F64 empirical logit risk | 0.6198376660265728 | 0.313140957279087 |
| 理想F64 Frobenius norm squared | 0.0126271000946108 | 0.013638999365731985 |
| 理想F64 regularized energy twice | 1.8743404951142513 | 1.6681760137873014 |
| 实际存档F32权重、以F64运算计算的 empirical logit risk | 0.6198377126449663 | 0.31314097021467113 |

empirical logit risk 是对64个context取均值、对50304个词表坐标取平方和，没有除以词表大小。理想F64经验风险下降 49.48016643027589%，代价是Frobenius平方增加。存储F32风险是固定缓存经验测度的诊断，不等同于native F32 matmul或新hidden上的风险，也不推出新文章的NLL不增加。

## 独立数值与实际模型核对

epsilon=99.35003442501383；保护rank32，投影和白化target rank8，所有条件数在冻结界限内。独立原坐标KKT对每个头核对全部6,438,912个patch坐标，AQ最大绝对差 4.2934406030425976e-17；AE最大绝对差 2.0903417885520525e-16。理想式13、14、15残差分别 1.1275702593849246e-17、3.608224830031759e-16、5.828670879282072e-16。这些是F64诊断，未经区间算术保证。

AQ真实F32输出头已写入并实际greedy8步，tokens与原固定solution逐个相同；最小teacher-forced margin 0.999995231628418。保护32行native最大logit变化 0.00001049041748046875、argmax变化0，另一个128token完整forward保护probe最大误差0。旧AE存档头逐字节重建通过。两头的rounded风险分别计算，未把理想可行头恒等式直接用于rounded头。完整backbone保持原身份。

## 成本与身份

主体最终报告前 wall=11.325865550199524s，process CPU=12.334446930999999s；完整child生命周期另见LAUNCH_RECEIPT。所有模型加载、参数物化、dense能量、独立KKT、全词表检查、native模型操作和输出保存均纳入各阶段与整体成本。命名软件操作计数不是所有内部BLAS微内核次数。原训练hidden/父模型观察成本完整保存在ORIGINAL_COSTS；复用不意味着原观察免费。

本阶段实际9次backbone/full-model forward、12次head调用共788行、668个输入token，0次backward/optimizer。模型hook计数与手工计数通过一致性检查。实际cgroup总预算2CPU，两套OpenBLAS getter均显示2线程；主机非独占，环境/负载均已记录。

AQ_HEAD.npz：15214913 bytes，SHA256 `609d8fde9e91c3d55bf7ed72a888110932b3484e5e98d95387d06b5273518da4`。实际F32数组形状50304×128，数组SHA256 `fd27d33a6feec7db2c65948455df51f893d98d1770b20ed93166ce186bf0707b`。大文件按原字节分片保存，不能把仅有manifest当成完整参数已归档。原NATIVE_SCORES与全部输入、结果和失败/警告日志保留，不重算。
