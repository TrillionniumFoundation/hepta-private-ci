# 本轮独立复核记录

本文件在执行环境离线后，根据已经完成的独立核对和 GitHub 回读整理；它不是离线脚本或原始运行日志的替代品。

## HIA VJP

另一路代理以独立 Fraction 高斯消元读取原始 trace，重算 1,431 行六输出与局部误差界、39 次零写拒绝及 402/64 调用计数。发现并修复 u32 返回合同与 ctypes.c_uint64 包装不一致后，作者重新执行固定验收，独立核对 evidence_v2 的 source/result pins 及与 v1 相同的数值 buffers。完整原始材料及审阅已保存于 ../hia_temporal_learning_native/。

## 正式 V2

环境离线前，独立前向、1536 个完整评分键、168 个 alpha 的候选损失/KKT、7540 条保存的导数记录、seed 聚合与成本复算通过。逐项评分最大差 8.88e-16，checkpoint 前向最大差 3.55e-15。完整本地复算脚本及原正式归档暂受离线环境阻挡；云端保存的 FORMAL_V2_EXECUTION_SUMMARY.json 记录已观察结果及原 pin，未声称这些原始文件已经上传。

## 组件诊断

静态代码、NLL 符号、margin>0 tie、原 full alpha、seed 内六面板聚合及 teacher 可表示性推导已复核。逐个 2304 评分键与 1159 输入 hash 的独立回读被离线中断，未宣称 PASS。MEM only 是联合训练后的组件删除，PRED residual 是 full−MEM 且含浮点误差；不是独立训练基线或新确认。该边界已保留在主报告。

## 主报告必要修正

1. 复用已存在的 CellCapabilityProfileV1/CellDefinitionV2，补 runtime kernel/state 消费与迁移；避免暗示这些类型不存在。
2. Q12 量化界补最近舍入、正尺度、输入/权重范围、无裁剪/饱和、原整数点积及 host 缩放误差。原核没有额外输出 Q12 舍入；alpha=0 按 uniform tie 处理。
3. 补录原 REPORT 已读回的 reg−ordinary 8 个正差计数，不重建未取回的逐 seed 差值。
4. 明确下降公式中 g=∇F(θ)，并保留无投影/裁剪的假设。

另一路代理没有发现需要撤回的主要科学数字、teacher 表示证明或下降不等式；原归档交付与产品/RSI 剩余依赖继续明确开放。
