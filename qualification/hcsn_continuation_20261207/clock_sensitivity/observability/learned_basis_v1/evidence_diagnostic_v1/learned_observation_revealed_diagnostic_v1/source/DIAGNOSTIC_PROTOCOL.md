# 已揭晓 PCA 续段的只读误差诊断

本阶段在首轮 future 全部结果已经揭晓后固定。它是解释性分析，不能
转为确认性检验，不改变原先 2/4 和 1/4、总门 FAIL/HOLD 的判定。
不选种子、rank、步长、通道、投影或阈值，不重新拟合任何部署读出，
不调用 encoder 或 teacher，不生成新输入或重跑 future。

## 输入与完整来源

原 TRAIN、16 个 legacy/fixed heads、旧 TRAIN oracle、8 个 PCA bases/
heads、一次新 future 的完整输入、状态、预测、标签和 seals 均只读。
全部字节用既有 manifest 的 SHA 逐文件绑定；新增分析落在独立目录。
完整依赖已封为 `learned_observation_complete_evidence_v1/FULL_ARTIFACT.tar.gz`，
SHA `5dcc60b0d62514c292aacdc5155e92161d44283390ca4bf40230bb4f0c16aca1`。

固定处理所有 2 TRAIN 流 × 2 模型种子 × 2 后端，两个 dt 等权。
分别分析 TRAIN 与已揭晓新 future，不挑选好看的成员或时间窗口。
512 行是 2 个 dt × 64 帧 × 4 成员，不是 512 个独立样本。

## 正交分解

令 X 为该域的固定观测设计，Y 为已保存目标除以该模型原 output scale，
F 为已保存预测除以同一 scale。按原 oracle 规则用该域各列 RMS
（下限 1e-12）规范化 X，SVD 截断固定为
`max(X.shape) * eps(float64) * s_max`。P=Q Qᵀ 是保留左奇异子空间投影。

对 legacy、fixed、PCA 的实际误差保持恒等式：

    Y − F = (Y − P Y) + (P Y − F)

逐输出记录两项均方、交叉项和重构误差。由于固定线性读出在 X 的
列空间中，完整域交叉项应仅有数值残差；不把这个数值检查说成精确
rank 定理。在子时间窗或单成员内仍显式报告交叉项，不假设子集正交。
新增已揭晓 future 的 8×4=32 次 SVD/目标投影（3 种 26 维观测以及
完整 226 维 aligned 状态），全部计为目标相关监督计算。完整状态的
投影只给信息上界，不导出可采用 head 或泛化保证。TRAIN 原有
32 个 oracle 投影直接复用，不重算已完成 SVD。

完整状态仅报告数值 rank、N、D、残差自由度、目标投影残差及原尺度；
若 rank 接近 N，必须同时说明插值/自相关限制。所有新投影和 residual
原数组保留，不只保存摘要。

## 固定描述统计

1. 所有 arms 原预测在 TRAIN/future 的逐输出、逐目标族、逐 dt MSE；
   future 汇总必须与第一次结果文件一致，不能重新定义主指标。
2. 3 种观测在上述分解中的可表示误差、读出迁移/拟合剩余与交叉项；
   前后各 32 帧、全部 4 成员的残差块完整列出，不用于模型选择。
3. 完整状态、PCA 所保留观测的 TRAIN→future RMS、均值、范围和
   原 TRAIN 数值范围外比例；这是描述性变化，不是独立 OOD 检验。
4. 原始两个有效输入通道的每成员写入帧数、符号、均值、能量；
   目标各输出的均值、能量、范围、符号比例、相邻帧相关和同帧
   4×4 相关矩阵。原 teacher 方程仅作为解释，不重新运行。

预先解释边界：PCA 高状态能量捕获不能保证任务相关方向；future
oracle 只是一种已见目标的上界。如果实际误差主要落在读出剩余，
不能把它归因于“观测根本没有信息”；如果不可表达项主导，也不能
把完整 H 状态都判为缺信息。两组种子样本量很小，差异不能当因果
证据或统计显著性。下一新机制必须另立协议和新的未见 future。

## 成本和权限

记录 wall、每次 SVD/投影、数组读取、所有描述统计、输出字节、PID、
Python/NumPy 版本；新增候选数 0、encoder/teacher 步数 0。
原 UNKNOWN 成本、5/6+1UNKNOWN、UNANCHORED、retention NOT_ASSESSED
和 adoption HOLD 原样保留。当前 owner/Dataset 权限不因只读分析改变。
