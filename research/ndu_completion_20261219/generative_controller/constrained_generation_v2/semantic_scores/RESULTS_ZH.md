# 云端 96 条冻结原始生成：独立语义评分

本次评分对象是冻结 Qwen3-0.6B 在已使用开发 cohort 上的一次约束生成，每个输入只调用一次。没有模型权重训练，也不是动态 initial+refinement 的 192 次调用流程。直接评分 raw_text，没有投影、补写或后处理。

## 原始输出质量

| Split | Contexts | Valid | Exact captions | Missing accuracy | Byte edit quality | Known accuracy |
|---|---:|---:|---:|---:|---:|---:|
| all_records | 96 | 96 | 0 | 0.0558717307 | 0.6021809652 | 1.0000000000 |
| train | 32 | 32 | 0 | 0.0542868590 | 0.6069017161 | 1.0000000000 |
| calibration | 32 | 32 | 0 | 0.0556233952 | 0.5955815719 | 1.0000000000 |
| sealed_test | 32 | 32 | 0 | 0.0577049380 | 0.6040596076 | 1.0000000000 |

全部 split 与 12 名参与者分别记录在 GROUP_METRICS.csv。每例原文、输入绑定、token 数、耗时和四类质量指标记录在 ACTUAL_OUTPUT_METRICS.csv；没有输出参考目标文本。

## 经验 CE 与 token 费用

对已发生的每个 raw output，分别以缺字正确率和 byte edit quality 为 Q，计算 R = Q − eta × output_token_count。eta 为 0、1/256、1/64；rho 为 1、2。output token 数包括实际 EOS；input token 数另行报告。eta 是声明的抽象 token 惩罚，不是美元费用，也不代表准备耗时为零。经验 CE 为 −log(mean exp(−rho R))/rho。

这是跨上下文各一次样本的经验量，不是神经模型全部输出分布的精确 CE。使用两种 Q 避免把编辑相似度与缺字恢复混为一个指标；全部 192 个 group/metric/rho/fee 值保存在 EMPIRICAL_CE.csv，并经 80 位 decimal 独立验证。

| Split | Q | rho | eta | Empirical CE |
|---|---|---:|---:|---:|
| sealed_test | missing_accuracy | 1 | 0 | 0.0516808002 |
| sealed_test | missing_accuracy | 1 | 1/256 | 0.0083396434 |
| sealed_test | missing_accuracy | 1 | 1/64 | -0.1238128874 |
| sealed_test | missing_accuracy | 2 | 0 | 0.0465536924 |
| sealed_test | missing_accuracy | 2 | 1/256 | 0.0028012231 |
| sealed_test | missing_accuracy | 2 | 1/64 | -0.1330103180 |
| sealed_test | byte_edit_quality | 1 | 0 | 0.6022367140 |
| sealed_test | byte_edit_quality | 1 | 1/256 | 0.5591156430 |
| sealed_test | byte_edit_quality | 1 | 1/64 | 0.4276542292 |
| sealed_test | byte_edit_quality | 2 | 0 | 0.6004569505 |
| sealed_test | byte_edit_quality | 2 | 1/256 | 0.5570901609 |
| sealed_test | byte_edit_quality | 2 | 1/64 | 0.4225550950 |

## 实际执行成本

96 次调用共 6693 input tokens、1058 output tokens。generation call wall 合计 52.159942 秒；逐输入 FSA/CPU 准备 wall 合计 48.853894 秒。后者是墙钟计时，不是 process CPU seconds；原始运行未提供该项 CPU 用量。
actor 全流程 wall 204.790401 秒已经包含这些分项，不能再相加。另有 metadata 下载 1.176787 秒、权重下载 10.708628 秒、模型加载 17.194079 秒、tokenizer admission 2.823785 秒，均属于同一 actor 的已有成本记录。CUDA event span 与 generation wall 是不同嵌套口径。
事后评分 wall 0.331653 秒、CPU 0.330456 秒，是额外本地评估成本。v1 的 normalizer admission 失败与其 0 次模型调用保留在原工程记录中，不改写成成功执行或零实际准备费用。

## 身份与解释边界

云源码在 commit `ae4b632140444c8a02ca4961d26c43f1e2003511` 外部冻结。评分在读取目标前验证全部 9 个原始 artifacts、bundle/source/prediction freeze、原始 actor-input bindings、96 条唯一顺序、raw SHA、原始 token IDs/计数、EOS 与实际 attempt 配置及成本。原始独立 token→bytes 复核结果同时核验；本次没有重新下载 tokenizer 或重新执行神经生成。

本轮使用先前已评分的公开 annotation cohort，历史结果参与了方法开发。它验证冻结 decoder 的直接约束生成质量，不能称为新的独立 held-out 证明、完整条件分布采样、NDU 模型训练或全局输出 portfolio 最优。有限字符生成器和本模型在参数、训练数据、推理机制与资源上不同，不作跨模型优越性结论。评分后没有重采样、调参或训练。公开 annotation 来源与 CC BY-NC 4.0 归属沿用 reproduction/DATA_ATTRIBUTION.md。
