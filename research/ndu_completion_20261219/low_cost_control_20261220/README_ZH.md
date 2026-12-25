# 冻结生成器上的低成本 NDU 控制

日期：2026-12-20，America/New_York。三个已训练 joint-digits 生成器保持固定，confidence、state、blind 三种同成本 actor 各训练 600 步，共九个模型、5,400 次更新。验证集全部选择 greedy，完整测试分布全部执行 T→STOP。

| 验证集选定策略，三 seed 平均 | 终端质量 G | 净效用 J | Linear MAC / 输入 |
| --- | ---: | ---: | ---: |
| 原 actor，greedy | 0.6286325143 | 0.5683125143 | 12,064 |
| 新 confidence，greedy | 0.6286325143 | 0.5807925143 | 9,568 |
| 新 state，greedy | 0.6286325143 | 0.5807925143 | 9,568 |
| 新 blind，greedy | 0.6286325143 | 0.5807925143 | 9,568 |
| 固定 T | 0.6286325143 | 0.5836725143 | 8,992 |

G 为 `text_correct × (1 − weighted_pixel_MSE)`；J 为 `G − 0.05 × MAC / 10000`。原 actor、新 actor、静态路线均用同一 float64 generator 重新评分；文字保持随机，greedy 只指 actor 动作。单次 actor 从 1,536 降至 288 MAC，降低81.25%；全路径Linear MAC降低20.6897%。净值改善0.01248全部来自少用2,496 MAC，相对固定T仍亏0.00288。排序、激活、采样、IO等不在MAC口径中，不由此推断墙钟加速。

## 冻结顺序与验证

协议、资格检查、训练及评测源先发布于 `aaa8a26fb9ee494fb2d35f37d0ec328e93444742`，然后执行资格检查与九次训练。验证选择先发布于 `ceb5e1c9a27a0cf6a94b74ad2313768dd9ae8ad9`，然后导出测试完整320叶概率律，再独立打开目标评分。源、checkpoint、批次、选择、输出均绑定SHA256。

train前两行的640叶独立检查与全部291参数中央差分通过，最大梯度误差 `1.7217306400030274e-10`。三个seed的2,154条旧validation轨迹只核对保留的概率和量化图像，概率最大误差约 `1.374e-7`，共一处uint8差异；没有把缺失的旧完整浮点law说成已恢复。检查未读取test或评测targets。

single_path.py另行实现真实单路径执行，只调用选择的refiner，STOP保留当前候选。106项train输入资格通过，完整原件在 `single_path_qualification.json.gz`。单路径与树枚举分别验证；没有继承HIA神经执行资格。

## 保留与复现

`evidence/training_and_metrics.tar.xz` 保留九个初始及最终actor、全部训练日志和固定批次、validation/test全部13种策略逐输入指标、资格及阶段manifest。归档SHA256为 `ad71ca8de337635ffbdf05dd27b2440ccc4af5ac8976ef7779b3171fa04dda28`。完整44文件清单见 `evidence/COMPLETE_RUN_FILES.json`，完整浮点输出律另作持久保留。

原始数据与generator来自相邻 `joint_control_digits_20261220/evidence/hepta-ndu-joint-20261220.tar.xz`，SHA256 `fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b`。按PROTOCOL依次执行qualification、train、validation export/score，冻结selection后test export/score。输出目录必须不存在，避免覆盖。

本次复用已有360输入test cohort，属于后续开发评估。confidence信号由已有logits确定计算，并非新增外部质量信息。新旧actor训练预算不同，不能仅据此断言架构优越。后续预条件化和静态编译分别保留，不改本阶段协议或不利结果。
