# 真实生成与冻结停止策略：第二轮 Colab 结果

本轮完成了原先被模型文件写入限制阻断的真实生成链路。全部 32 次调用均返回并持久化，9 个原始文件逐一通过收集回执的长度和 SHA256 核验，运行资源已释放。科学结果同时暴露了生成质量瓶颈：历史评估集上，所有策略均为 **0/8 完整恢复**，已知字符投影后仍没有恢复任何缺失字符。

## 真实执行与计费边界

- 固定模型：`Qwen/Qwen3-0.6B`，revision `c1899de289a04d12100db370d81485cdf75e47ca`；实际加载 596,049,920 个参数，float16。
- 公开权重文件 1,503,300,328 B，SHA256 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`；四类加载异常键均为空。
- Tesla T4；任务内部全程 64.094911 秒，下载 10.067251 秒，加载 14.802241 秒。
- 32 次调用的记录墙钟合计 15.898104 秒；CUDA event 时间区间合计 15.588606 秒。CUDA 区间并不是纯 kernel 执行时间。
- 2,544 个输入 token、227 个输出 token；峰值 CUDA allocation 1,222,013,952 B。Linux ru_maxrss 4,028,932 KiB。
- 第一次调用包含冷启动：5.970312 秒。下载、依赖、模型加载等共同开销单列；本轮没有观测云提供商货币费用。
- `model_training_calls=0`，`target_bytes_received=0`，未完成或效果未知的调用数为零。不同策略的成本是同一批记录上的已选前缀之和，新的在线策略时延另行实验。

## 决策先固定，再打开参考答案

控制协议在提交 `072cd4b216e8097ad7825f71bc70db9ac3464237` 冻结。此次 `DECISIONS.json` 的 SHA256 为 `f2b3f21dae2c1a8f09cbdb2c875d903d35434e7bd7c83a07709c862208dcea6c`，生成时未读取参考答案。随后 `prepare_legacy_scoring.py` 验证该身份，再读取原始 bank 的 16 份文本答案及全部 15 个数值对照臂。

下表保留所有预定策略；CE 指 rho=1、零成本偏好的经验指数确定性等价。全部 16 条样本均已在早先研究中使用，因此这里只报告开发结果。

| 策略 / 输出处理 | 评估 CE（8条） | 训练 CE（8条） | 全16条 CE | 精确恢复 | 选中 refine 数 | 记录调用数 | 输出 token | 记录墙钟秒 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `input_copy` | 0.594089 | 0.601507 | 0.597791 | 0/16 | 0 | 0 | 0 | 0.000000 |
| `initial/cleaned` | 0.385809 | 0.437840 | 0.411486 | 0/16 | 0 | 16 | 114 | 10.723170 |
| `initial/known_projected` | 0.594089 | 0.607235 | 0.600640 | 0/16 | 0 | 16 | 114 | 10.723170 |
| `refine/cleaned` | 0.385809 | 0.437840 | 0.411486 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `refine/known_projected` | 0.594089 | 0.607235 | 0.600640 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_gate/cleaned` | 0.385809 | 0.437840 | 0.411486 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_gate/known_projected` | 0.594089 | 0.607235 | 0.600640 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_or_unknown_gate/cleaned` | 0.385809 | 0.437840 | 0.411486 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_or_unknown_gate/known_projected` | 0.594089 | 0.607235 | 0.600640 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_or_unknown_token96/cleaned` | 0.385809 | 0.437840 | 0.411486 | 0/16 | 16 | 32 | 227 | 15.898104 |
| `constraint_or_unknown_token96/known_projected` | 0.594089 | 0.607235 | 0.600640 | 0/16 | 16 | 32 | 227 | 15.898104 |

## 结果解释与下一步方法

15/16 对 initial/refine 文本完全相同；另一对虽然字符不同，所有预定文本质量指标仍未提高。三个基于约束的停止规则在所有样本上都继续生成，因此没有节省调用。known_projected 使已知字符保存率达到 100%，但该提升来自输入边界投影，不能归为模型补全能力。评估组的缺失字符准确率始终为零；训练组仅为 1/64 的逐样本平均准确率。

当图像、音频、视频均采用原有 input_copy 数值臂时，评估组 joint CE：input_copy 和投影生成均为 0.738422001083505960；未投影生成为 0.609118087209104458。其余 14 个数值臂及四个成本偏好均完整保存在 `controller/SCORES.json`。

历史评估组中，任何正的已选调用成本都会使投影生成相对 input_copy 的净 CE 更低。本轮不据此事后修改已经冻结的新队列提示、模型或训练计划。新队列将使用参与者互斥的 train/calibration/sealed_test，训练条件指数矩 critic，直接估计 stop 与 refine 的风险调整后终值，从而学习停止决策。生成动作本身的质量改进需要独立的后续对照。

## 核验材料

- 原始执行：同目录 `RUN_MANIFEST.json`、`MODEL_MANIFEST.json`、`OUTPUTS.json`、`COLLECTION_RECEIPT.json`、`RECOVERY_VERIFIED.json`。
- 决策与评分：`controller/DECISIONS.json`、`DECISIONS_FIXED_BEFORE_SCORING.json`、`SOURCE_BINDING.json`、`SCORES.json`。
- 指标：UTF-8 byte edit quality，超过 63 bytes 时按已存在协议记零；Unicode 字符诊断单列。CE 使用 80 位 decimal 算术，未声称严格浮点包围。
- 数据许可：历史文本来自 EPIC-KITCHENS 研究数据，沿用仓内 `generative_controller/DATA_ATTRIBUTION.md`；模型许可与数据许可分别记录。
