# 盒约束 count／合成 NDU 保存结果独立复核

本工具仅以标准库读取原字节、冻结来源及保存值并做精确有理复核；没有重跑资格、模型、oracle 或 ELF。

## 结论

保存证据检查：通过。
检查数：598；失败数：0；复核异常：0。

## 从记录独立导出的结果

- 原资格检查数：351
- 重算接受／拒绝：12 / 0
- 完整 native 调用：49
- 原资格 wall / CPU 秒：0.16569351299997948 / 0.151135328
- native 嵌套调用纳秒合计：697621

下表小数仅用于显示；接受、响应界、增益和最优性检查使用精确 Fraction。

| 案例 | d | 状态 | bound/abs(d) | U 增益下界 |
|---|---:|---|---:|---:|
| case/neutral/0/count | -1/100 | accepted | 0.0275317356396 | — |
| case/neutral/1/count | 1/100 | accepted | 0.0275317356396 | — |
| case/neutral/2/count | -1/40 | accepted | 0.0688292934132 | — |
| case/neutral/3/count | 1/40 | accepted | 0.0688292934132 | — |
| case/neutral/4/ndu_F | 1/1000 | accepted | 0.023425221427 | 0.000952755881535 |
| case/neutral/5/ndu_F | 1/400 | accepted | 0.0585630545907 | 0.00229618767173 |
| no_change/neutral/count | 0 | no_change | 0 | — |
| no_change/neutral/ndu_F | 0 | no_change | 0 | 0 |
| case/constant_negative/0/count | -1/100 | accepted | 0.0223932228933 | — |
| case/constant_negative/1/count | 1/100 | accepted | 0.0502326382885 | — |
| case/constant_negative/2/count | -1/40 | accepted | 0.05598303566 | — |
| case/constant_negative/3/count | 1/40 | accepted | 0.125581584387 | — |
| case/constant_negative/4/ndu_F | 1/1000 | accepted | 0.0427263477173 | 0.000933925514422 |
| case/constant_negative/5/ndu_F | 1/400 | accepted | 0.106815852386 | 0.00217849792101 |
| no_change/constant_negative/count | 0 | no_change | 0 | — |
| no_change/constant_negative/ndu_F | 0 | no_change | 0 | 0 |

## 存储协议偏差

原始结果 548116 B，超过预声明 512000 B 单件阈值。原始 SHA：3fababd757b23a1aa5d9a1238fd6daee7bdb88242a1d5ef590ab9c7888e44a28。
gzip 原字节解压身份已独立核对；压缩没有追溯消除原始大小偏差。因此 fully_conformant=false，不能把保存值通过写成全部协议均符合。

## 与保留 count 结果的只读比较

旧接受项 6 个，其中候选字节和精确响应界均未改变 6 个；旧拒绝项在新方法中变为接受 2 个。旧记录未改写。

## 范围与失败保留

核对来源、矩和区间包含、名义等式及可行方向驻点、实际 Q32 四角残差、正增益、35 项计数、12 拒绝、完整回滚字节与真实费用边界。
这些界属于两个固定基点及合成 Y=N/8 payoff；没有计算编辑点前向值，也没有证明原语音／图像任务收益或训练优势。
原失败、所有复核失败及异常完整保存在相邻 JSON；源身份与原始结果 SHA 亦保留。
