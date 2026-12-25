# Bias validation 独立结果验算

## 结论

唯一一次独立验算成功，消耗 **1.106132847 CPU 秒**。六个 programmed outcome 在两套 law、两个 baseline 下全部通过 mean、CVaR、calls 和严格 J 改善四项预算；六组预期动作与原 F64 动作均为 **0/80425** 差异。

| programmed outcome 的 base 名称 | tau | learned calls | independent calls | learned J | independent J |
|---|---:|---:|---:|---:|---:|
| original_support_direct | 0.0018501708 | 4.1843329105 | 4.1843738095 | -0.1124217499 | -0.0991559672 |
| original_support_adam | 0.0000000000 | 4.1878157581 | 4.1879197428 | -0.1163386075 | -0.1026306346 |
| teacher_occupancy_direct | 0.1007025211 | 3.9032831808 | 3.9031762501 | -0.1071929647 | -0.0944859924 |
| teacher_occupancy_adam | 0.1326427731 | 3.9241354337 | 3.9240447195 | -0.1088121449 | -0.0962408070 |
| all_policy_occupancy_bound_direct | 0.0354049134 | 4.4129528086 | 4.4130038364 | -0.1133728213 | -0.1006021816 |
| all_policy_occupancy_bound_adam | 0.0400977030 | 4.3996169111 | 4.3997790732 | -0.1148721883 | -0.1021169242 |

对应六个结果标签均为表中名称加 `__budget_bias`。全部四预算通过计数：learned/E6、learned/zero159、independent/E6、independent/zero159 各为 **6/6**。完整 14-label 指标、精确标量身份、CDF 与全部预算判断保存在 `BIAS_RESULT_REVIEW.json`。

`original_support_adam` 的 tau=0，三个 bias 均未改变；重复标签按原 family 保留。12 个参数标签共有 **11 个唯一参数向量**，没有去重后换选或减少 family。当前验证是 12 参数标签加 E6/zero159 的 **14 个开发标签**；计划中的 fresh2 另加 fixed-eta teacher 后才是 15-label family。

## 独立验证覆盖

验算器复用已冻结并成功执行的 `regret_result_review.py` 中独立 CDF 核心，未导入原 `risk_summary`。对 177 个世界、两套 law、14 label 的保存 PMF，检查归一、支持和 per-world mean，再以 1/177 聚合完整 loss-CDF，独立计算 mean、CVaR95、calls、J、F_eta、eta_gap。**28 组指标、168 个精确标量身份**及所有 baseline 预算与主结果一致。calls 是对已保存 per-world 期望调用数的精确聚合；本次 bias 验证未再重放 law 路径。

12 个参数文件与原失败运行逐字节相同，并与原 family pins 一致。独立重建每个修改为三个 bias 的 `RN_F64(base_bias−tau)`，其余 **156 个坐标逐字节保持不变**；基向量与原来源协议的 hash 一致。核验归一化位置、open-cell 中点/端点、80-bit 根号下包络、2^-40 收缩、影子范数二次式和实际 F64 精确范数。六个实际动作流分别与原搜索保存的 expected_actions 做全长比较；在零 mismatch 条件下，learned 指标也与原 chosen shadow 指标精确一致。

在这六个有限实际候选中，调用数相对各自 base 均未增加；original-support Adam 恰好不变。此观察不扩大为所有 F64 实现、所有 tau 上的单调性定理。

## 原失败与 validation-only 谱系

原搜索运行的 `NameError("name 'np' is not defined")` 失败回执按冻结 pin 验证并保留。新 validation-only 协议固定 parent failure、原 family、六份 search receipts 与六份 expected_actions；本侧确认其结果声明 new_searches/new_fits/new_gradient_steps/new_worlds 均为 0，且从原运行复制的参数完全相同。没有覆盖原失败，也没有再次搜索或改权重来制造成功。

本侧在读取 bias RESULT/PMF 内容前冻结 `BIAS_RESULT_REVIEW_PREFLIGHT.json`，其中记录已知的六条 shadow 搜索通过及原 import 失败背景。独立 wrapper SHA256 为 `136dc62e787c7a7c03053687685c73a233d06f0f53832a7454642afc5e1df9ef`；复用核心 SHA256 为 `b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d`。一次执行，无 verifier 失败或重试；未获取 entropy、重跑 Actor、拟合、搜索或修改原目录。

## 解释边界

这是已经暴露的 development177 上的有限模型结果，不是 fresh2 或总体性能结论。单调性、内侧 norm 区间和候选集合范围见 `BIAS_THEORY_REVIEW.zh.md`。后续确认必须沿用 root 冻结的 family；本侧没有参与 fresh2 抽样或结果重选。
