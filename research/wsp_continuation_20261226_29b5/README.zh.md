# Hepta WSP：2026-12-26 新增研究

本目录与前一轮 `wsp_continuation_20261225_3b67` 分开，记录新增实验、实际模型身份与实际成本。Pocket4 Laya 与本轮 E6 研究 Actor 是两个不同模型。

## 已完成的结果

- Pocket4 当前 Laya checkpoint 的版本绑定读取、完整文件哈希核对、170 个张量元数据、2,379 个适配器参数数值检查，以及三个实际编辑层的低秩几何诊断。调度快照为 RUNNING=0 / ADMITTED=0，当前候选创建字段为 2026-11-04。
- WSP4VLA 官方固定 commit 的 20 次机制实验，含配对错误、软保护冲突、联合求解和正交变换消融。这里只报告机制复现；官方源码未复制入本目录。
- E6 原完整单时刻目标的 shared147 线性不可行性，用原始 binary64 特征构造精确有理对偶并独立重建检查。结论只针对固定锚定线性问题。
- 六个可实现安全停止子集的 LP 提案，与同数据、同 49 维方向、同目标、同菜单的 6,144 步 Adam 对照。两者在 TRAIN 上改变同两个动作，四个完整 PMF 指标精确一致。
- 第一次新留出：128 对 IID/OOD 世界、3 个完整 Actor、2 种环境律，实际完成 1,536 个完整条件 PMF 和 5,620 次模型前向。Direct 和 Adam 的 pooled mean 都下降；Direct 的 J 增加来自较少调用和较低尾部风险。18 个有限样本联合门全部未通过。
- 标准库独立检查器重算全部 9,090 个浓缩界坐标及 72 个汇总下界。宽置信界表示总体证据不足，不等于证明总体退化。没有部署候选。

## 正在继续的机制消融

首次新留出动作记录揭示：在 TRAIN 上只改变 tick4 的共享参数，仍会影响未见状态的其他时刻。新的五臂设计固定原 E6、Direct、Adam，以及通过 HIA 原生时钟选择器仅在 tick4 使用候选的两条执行路径。它属于执行图补充，不是纯 147 参数编辑。

`clock_scope/` 保留在下一批样本前冻结的 512 对新世界设计与 370 项统计资格检查。这里没有把尚未完成的试验预写成成功。后续实际运行回执与结果将增补。两轮的总错误预算说明保留原报告而不改写历史结果。

## 阅读入口

- [Pocket4 当前 checkpoint 去敏诊断](CHECKPOINT_AUDIT.public.json)
- [WSP4VLA 与最新方法](official_solver/NEW_MECHANISM_AUDIT.zh.md)
- [E6 数学与机制定位](math/E6_Weight_Editing_Findings_20261226_ZH.md)
- [Direct 与 Adam 完整比较](comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)
- [实际留出经验包络](holdout/EMPIRICAL_POOLED_ENCLOSURES.json)
- [总体统计下界](holdout/PAIRED_STATISTICS.json)
- [独立统计复核](holdout/INDEPENDENT_BOUND_REVIEW.public.json)
- [下一轮冻结设计](clock_scope/CLOCK_HOLDOUT_DESIGN.json)

本仓库为公开仓库。公开文件包括原创方法代码、协议、汇总和身份哈希；完整权重、逐状态激活、私有世界与 entropy 保存在独立私有证据包中。复现完整模型实验需要对应私有资产和原 TRAIN 输入索引，不能将公开汇总冒充完整数据包。代码使用既有环境；未修改生产交易、模型晋级或训练保护条件。
