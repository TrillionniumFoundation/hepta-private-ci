# 单次 affine 条件生成训练：独立评分

本报告只描述一个有限二阶文本生成器的固定偏好、δ=0 仿射期望收益训练。
原 sealed_test 是已有多轮评分的开发数据；这里没有新的前瞻测试、总体推断或多次独立训练。

## 预定主指标

在 reused sealed_test 上，新分支相对 conditional_nll 的平均精确条件仿射收益差为 0.012193607661。
正负结果均保留；该指标没有用于选择步数、模型或重试。

## 同一费用口径下的四分支

下表按每个 context 等权混合完整条件分布。质量 CE 使用 accuracy，净收益 CE 使用 accuracy−len(mask)/256；ρ 均为 2。
CE 对混合后的指数矩取对数，并非先算 context CE 再求平均。

| 切分 | 分支 | 期望缺字正确率 | 期望仿射收益 | 质量 CE | 净收益 CE |
| --- | --- | ---: | ---: | ---: | ---: |
| train | initial | 0.8408226210 | 0.7731956678 | 0.7908455943 | 0.7258579326 |
| train | conditional_nll | 0.9783060106 | 0.9106790575 | 0.9686298639 | 0.8995785368 |
| train | ndu | 0.9847061898 | 0.9170792367 | 0.9805575947 | 0.9104961396 |
| train | affine_expected_return | 0.9845701806 | 0.9169432275 | 0.9802683305 | 0.9102493880 |
| calibration | initial | 0.4268186474 | 0.3576047802 | 0.3838956292 | 0.3162246197 |
| calibration | conditional_nll | 0.4524303469 | 0.3832164797 | 0.4082538996 | 0.3411599244 |
| calibration | ndu | 0.4557785803 | 0.3865647131 | 0.4102569140 | 0.3434410284 |
| calibration | affine_expected_return | 0.4529342404 | 0.3837203732 | 0.4073452497 | 0.3403417873 |
| sealed_test | initial | 0.4355630417 | 0.3663491746 | 0.3846017621 | 0.3141813423 |
| sealed_test | conditional_nll | 0.4485082272 | 0.3792943600 | 0.3926659619 | 0.3215106979 |
| sealed_test | ndu | 0.4594309651 | 0.3902170979 | 0.4031141153 | 0.3318884811 |
| sealed_test | affine_expected_return | 0.4607018348 | 0.3914879676 | 0.4047380972 | 0.3335510018 |

## 证据范围

- 只有 affine_expected_return 新增 100 次 Adam 参数更新；三个对照的 checkpoint 和输出均为旧冻结字节，没有重训或重采样。
- 新分支 384 条真实输出、旧对照 1152 条既有输出。bridge 三个随机种子和确定性 MAP 分列；种子不是独立训练重复。
- 384 个四分支×96 context 的完整分布值由原 sparse DP 和独立 dense-state DP 对照；这是 float64 数值验证，不是区间证明。
- 固定长度费用只改变值，对训练梯度为零；这项实验不能证明学会停止、资源分配、偏好形成、encoder 或四模态模型。
- 新 checkpoint、输出和完整 trace 先冻结，scorer admission 通过后才解析 calibration/sealed_test 标签。历史评分已知，因此仍为开发比较。
- 参数更新/分布变化、各 step 日志与最终 checkpoint 可核验；未保存中间完整 checkpoint，也未证明神经参数全局最优。

## 文件

- SUMMARY.json：主指标、四分支与 participant 汇总、独立 DP 误差和实际耗时。
- EXACT_CONDITIONAL_CONTEXTS.csv：各 context 的期望收益、两种 CE、整句条件概率。
- ACTUAL_OUTPUT_METRICS.csv / ACTUAL_GROUP_SUMMARIES.csv：原始输出的逐条与分组指标。
- PAIRED_GROUPS.csv：新分支对每个固定对照的成对差异。
- ADMISSION_PASSED.json / TARGET_IDENTITIES.json：新冻结 admission 与之后读取的目标身份。

源数据沿用原 reproduction/DATA_ATTRIBUTION.md 的 CC BY-NC 4.0 归属。
