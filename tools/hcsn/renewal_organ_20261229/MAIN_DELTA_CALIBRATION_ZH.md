# 条件校准主线增量

[起点](MAIN_DELTA_NEXT_ZH.md) 后继续追至 cbb73c85bbee1fc699976cb714ede78dcd5d0a9b。这一段仅一项提交。10 个新增对象全部取回，54821 字节，6 份 JSON 可解析，4 份 Markdown 可读，无二进制或权重变更。[清单](main_delta_calibration.json) 和 [离线检查器](main_delta_calibration.py) 在完整本地 Git 仓库运行可比较路径和逐件内容。

主线 conditional_calibration_v1 将条件误差限制在预先冻结计划、分区与独立同分布校准记录内。当前 8 次生成与 1 次准备共 9 次反演。零样本组无支持，组内状态压缩误差和计价项仍需另证。不能把过去重复考察的同一测试库重新命名为独立校准。尤其是发音者对应的多条录音有共同来源，不可直接视为独立使用者。

[边际表审计](results/aggregate/AGGREGATE_NDU_ZH.md) 与 [实际组内计分](AUDIO_COST_ZH.md) 一起说明，汇总胜率和组内联合损失之间有实质信息差。两代声学读出各有 58 组提高正确数，按既定费用计分仅 50 组和 33 组受益。主线数学结论不能替这批数据给出部署误差保证。
