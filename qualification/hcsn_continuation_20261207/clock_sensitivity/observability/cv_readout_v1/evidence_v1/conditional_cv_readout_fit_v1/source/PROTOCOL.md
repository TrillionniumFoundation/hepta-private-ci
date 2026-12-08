# 固定 PCA 表征上的 TRAIN 分块读出选择

## 可证伪假说

既有 PCA 续段误差中，H 的已训练读出相对该域目标 oracle 的剩余占
约 95%–99.9%；完整域的最佳投影并非可直接获得的模型。假说为：
4 条短且高度相关的 TRAIN 轨迹不能充分约束单一固定 ridge 的读出，
TRAIN 内跨整成员/前向时间块的选择规则能给出更稳健的正则强度。
本阶段固定全部 encoder 参数、PCA 基、26 维特征、mesh 惩罚和输出
语义，只改变 ridge 的 TRAIN 选择规则。若新未见续段不改善则拒绝
这个机制，不再从旧 future 调参或筛选模型种子。

这是假说驱动的人工算法改动，未宣称自动后代改进算子或 RSI。

## 只读 TRAIN 输入和模型

仅使用两个原 TRAIN 流 930823、930827、两个模型种子 860201/860203、
H/ordinary 两后端，共 8 个配置。TRAIN 窗口为原 frame 40..103，
每配置 64 帧×4 成员×2 个 dt。读取原 BASES.npz 中封存的 PCA 特征；
28×3 基及其 672 个存储系数完全冻结，不重新拟合或选择 rank。

原 PCA 使用整段无标签 TRAIN。因此这是 **conditional fixed-representation
CV**，并非完全 heldout 的表示学习 CV。普通对照采用完全相同条件。
任何从标签求得的归一化仅在该 fold 的训练部分计算；验证标签不
参与归一化、拟合或重新训练基。两个 dt 的同一物理样本必须在同一
fold 中，不允许把一个视图放训练、另一个放验证。

原 TRAIN/BASES/旧 PCA HEADS/legacy+fixed HEADS 的 manifest SHA 为：

- TRAIN：`95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e`
- BASES：`8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33`
- PCA HEADS：`6a8a0d85ad0770006cf6c09f8388520d2d8e07075faa5ef9ede865db6a08b550`
- legacy/fixed：`95dfff48f3881f06302a7fa06479f962335148212f6e100a50f0bd24bd595e1b`

本次 fit 不读任何旧/new future 文件或目标相关 oracle；原 TRAIN
目标已存在，只读该目标，不重新调用 teacher。

## 唯一固定网格与 5 个 fold

ridge 系数固定为 `(1e−6, 1e−4, 1e−2, 1.0)`，mesh 系数恒为 10。
系数是 normal-equation penalty，增广行系数为平方根。

1. 4 个完整成员留出 fold：每次用其余 3 成员全部 64 帧训练，留出
   成员的 64 帧验证；两个 dt 始终成对。
2. 1 个前向时间 fold：4 成员的前 32 帧训练，后 32 帧验证。

不增加其它 split、随机重复或超参数。每个 fold 的特征 RMS 与目标
RMS 均仅由其训练部分计算，下限 1e−12。每个 dt、每个物理样本在
拟合方程中等权；mesh 比较同一物理样本的两个 dt。

每个 fold 的验证损失为以该 fold TRAIN 目标 RMS 归一化后，两个
dt、两个目标族、每族两个输出的均方误差等权平均。5 个 fold 等权
平均为唯一选择分数；完全数值相等时选较大 ridge。所有 4 个候选及
全部 fold 的权重、归一化、预测、标签使用计数与分数都保存，不只
保存胜者。非有限数或增广数值 rank 失败使该阶段失败并保留成本。

选定 ridge 后以全部原 TRAIN 重拟一次，得到每配置一个新 head。
总计 **8×(4×5+1)=168 次拟合**；H 84 次、ordinary 84 次。旧 16 个
legacy/fixed 和 8 个 PCA heads 完全保留，既不覆盖也不借用新头表现
重写旧结果。选择规则只产生 8 个最终 head，所有搜索也计费。

## 归一化、坐标与部署字节

设各 fold 特征尺度为 Sx、目标尺度为 Sy，增广设计 A 由 X/Sx、
ridge 和 mesh 构成。每输出独立线性最小二乘满足
`W_scaled = A⁺ [Y/Sy;0]`，所以物理预测 `(X/Sx) W_scaled Sy`
在精确代数中与目标尺度消去后的同一解一致。目标尺度对验证权重
有作用，故必须只用 fold TRAIN；这不是增加目标信息的白化机制。

最终 head 用全 TRAIN 的 RMS 拟合；为保持原消费 ABI，将归一化
权重乘以 `Sy / original_output_scale` 后存储，原 output_scale 字节
不变。保存完整权重、特征 RMS、TRAIN 目标 RMS、chosen ridge、
所有折分、来源 manifest 和实际 PID。额外目标 RMS 统计与离散
超参数选择明确计入，不把 digest 代替参数原件。

## 新 future 在生成前冻结

研究 namespace：`hepta.cv-ridge-fresh-continuation.v1`。
新 suffix：930823→950201；930827→950203。输入生成算法固定为
原 fresh_profile 的同一算法：完整保留原 episode/members/104 帧
历史，从 frame 104 到 167 每 8 帧块独立抽取每成员通道和 [-1,1]
幅度，前 3 帧写入；两模型/两后端/两 dt 共享物理输入。

heads 完整封存后才启动独立 OS 冷进程，从原 TRAIN-end 完整状态
恢复；不从已揭晓 future-end 选择性回退。新 namespace 是研究 fork，
不授生产重复消费权限。once marker 必须 create-only+fsync，预测及
seal+目录 fsync 完成后才生成独立 teacher 目标，RK4 10/20 比较保持
原 ≤1e−9 门。新输入前缀、episode、起始时钟 6 个负例保持 0 步拒绝。

保留 5 个 arms：新 CV-PCA、原 PCA、legacy、fixed random、原 frozen。
两个预先冻结的主门均要求全部 4 个 H 配置通过：

- 新 CV-PCA 在两 dt、两目标族上均比原 PCA 降低至少 10%，且
  mesh NMSE≤1e−4。
- 新 H CV-PCA 在两 dt、两目标族上均比同配置 ordinary CV-PCA
  降低至少 10%，且 mesh NMSE≤1e−4。

报告全部 8 配置及全部旧对照，不能仅比较弱 baseline。失败不重试
新种子，不使用新 future 选 ridge，不能删除差的成员/时间块。

## 成本、独立性与权限

H/ordinary 具有相同学习/搜索/标签预算，不声称两者 kernel 实际耗时
相同。逐 fold、最终 fit、全部候选预测、SVD/lstsq、参数量、物理
标签暴露次数、重复 dt 标签方程、wall/RSS、源验证和完整推理成本
保留；历史 PCA 基/读出、诊断开销另列，不能用 8 个最终拟合冒充
全部168次成本。相同输入下报告实际耗时及精度的共同对照；若 H
成本更高，不称已得到同预算系统净收益。所有未知历史消耗仍 UNKNOWN。

4 成员和相关时间块不是大 N 独立样本。原 5 个已观察 + 1 个 UNKNOWN、
UNANCHORED、retention NOT_ASSESSED、adoption HOLD 保留。本阶段只能
验证受限读出机制；不宣称新 native Dataset 来源、原生采用、D 净收益
或 E 递归改进。
