# 1024 根前瞻确认：主方法未获整体改善确认

主直接编辑固定为 `direct_anchor_occupancy_r0.0001_a0.25`，匹配 Adam 固定为 `adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25`。全部七个 checkpoint 与开发阶段 48 个候选的完整档案均保留。

正式确认仅取一次熵，512 IID + 512 OOD，两条 law；所有世界和完整图在任何 Actor.predict 前固定。没有拟合、候选重选或结果驱动的重抽样。此确认集现已标为已用，只可描述，不得用于后续调参或作为新的确认集。

## 主结果

主编辑相对 E6 的平均效用差为 learned +0.0019092493 / independent +0.0019641282，八项预设主推断经 Monte Carlo 分位误差扩展后的两条区间均跨零。主编辑相对 Adam 的均值、pooled CVaR95 损失差区间也跨零。唯一排除零的主比较是调用数相对 Adam 下降，约 −0.0340；主编辑相对 E6 的调用数反而增加约 +0.01385。

主编辑相对 E6 的 pooled CVaR95 损失增加 +0.0028374850 / +0.0029576910，负根为 41 / 42。两条 law 的最坏根都为 IID `confirmation_0445`，效用差 −0.5514157827 / −0.5407063626；根动作相同，后续一次 Continuation 分歧造成损失。E6/R3 双参考逐根非退化门均仅通过 890/1024。未部署或替换生产权重。

## 文件

- `STATISTICS_RESULT.json`：全部精确外包描述统计、八项区间、20,000 次配对分层 bootstrap、MC 秩外包、保守有界区间及 NDU 半平面。
- `PRIMARY_EIGHT_INTERVALS.tsv`：八项主推断，保留未扩展、MC 扩展和有界区间。
- `ALL_MODELS.tsv`：全部预定直接编辑/BP/E6/R3/C 参照，次级组不能事后升级为主组。
- `WORST_ROOTS_DESCRIPTION.json`：最坏根原始公开世界、精确 PMF、调用和首次分歧描述，不能用于优化。
- `MC_INTERVAL_AUDIT.json`：MC 扩展没有改变八项区间是否跨零的结论。
- `CONFIRMATION_DATA_USED.json`：数据使用边界。
- `EPOCH_RESULT.json` / `PROCESS_STATUS.json`：原 job `1a29cc19b7c-d253-8c1f` 正常完成，合计 CPU 255.592396 秒，墙钟 259.241170 秒，无重试。
- `COMPLETE_ARCHIVE_RECEIPT.json`：ROG 上 2702 文件完整归档身份，含全部图、PMF、动作、熵和账本；2049 个 gzip 已逐字重建验证，15,062,584 字节归档仍在传输发布中。该收据本身不等于归档已上传。

风险定义为总回报 R（含全部费用）的损失 L=−R，pooled CVaR95 是先混合世界完整 PMF 再求最坏 5% 尾部均值，下降更好；它不是每世界 CVaR 的平均。bootstrap 覆盖率是近似，MC 外包只保证经验 bootstrap 分位数的条件误差；保守 Hoeffding 区间都跨零，不宣称严格有限样本收益改善。

NDU 区域仅相对冻结 Adam：γ,c≥0 时，近似 MC 矩形给出 c > max(2.427589 + 1.094606γ, 2.519376 + 1.047725γ)。没有生产价格绑定，也没有全局最优结论；严格有界区域为空。主方法与 C_own 仍有 learned 0.146810 / independent 0.150176 均值差，C 具有不同的完整图策略容量。

详细中文综合报告后续同目录上层保存；冻结协议、源码和模型身份见上层文件。本次材料只支持有限世界模型研究，不能外推真实交易收益。
