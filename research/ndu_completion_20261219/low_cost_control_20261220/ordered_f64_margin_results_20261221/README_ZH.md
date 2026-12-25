# Ordered F64 actor：保存状态的严格动作判据实际结果

## 实际结果

唯一保存分析外部工具退出 0、子进程真实 wait 0、最终 ECHILD，未超时。60 个预声明状态全部满足严格非平凡动作判据，数学检查失败、精确并列及 inconclusive 均为 0。54 个状态的 native logits 与旧 NumPy logits 位模式不同；这 60 点的 native argmax、旧 logits argmax、旧浮点 softmax 后 argmax 动作差异均为 0。

| 保存组 | 状态数 | 严格判据通过 | logits 位差异 | 动作差异 |
| --- | ---: | ---: | ---: | ---: |
| retained_route | 54 | 54 | 54 | 0 |
| retained_remaining | 6 | 6 | 0 | 0 |
| 合计 | 60 | 60 | 54 | 0 |

三个种子 1103、2207、3301 各 20 点：各 20 个严格通过、18 个 logits 位差异、0 个动作差异。完整逐点 CSV 和无损压缩 JSONL 全部保留。

## 60 个保存点内的余量

| 指标 | 可读近似值 |
| --- | ---: |
| 最小严格余量 gap−Eₐ−Eⱼ | 1.371002541552e+00 |
| 最小 native gap | 1.371002541553e+00 |
| 最大两列误差界 Eₐ+Eⱼ | 4.721307460976e-10 |
| 最大单列误差界 | 2.674782000567e-10 |
| 最大实际单列绝对误差 | 2.111200103627e-12 |

每个极值的 exact Fraction、状态名称和动作列索引都在 SUMMARY.json。小数只作显示；判定始终使用精确有理数和严格大于。上述不同极值可能来自不同保存点，不是未观察集合的统一界。

## 证明与观察的范围

科学程序校验原 532 次调用、1064 条 before/after 记录和 300 条 comparison，再按预声明 legacy_f64_logits_available is True 选 60 点，没有按 margin 大小或结果筛选。54 点来自既有强制路线资格状态，6 点来自既有 remaining 输入；不是新增自然路线覆盖或新数据。

逐列误差界覆盖声明的有序 F64 算术；严格 native gap 大于两列误差界之和，推出这些给定点与精确实数 affine 唯一最大动作相同。旧 NumPy/softmax 动作一致另外来自保存结果比对；没有把实数排序定理扩成全输入浮点 softmax 等价。

公开投影只凭保存 Fraction 字段再核 156 个列误差等式、96 个 margin 比较和公开计数，没有重新计算原 96 维 dot，也没有调用原分析器、生成器或原生模型。

最大保存点的理想 softmax TV 线性界约 9.202638651118e-13，包络保守界约 1.180326865244e-10；准确值保留。这不是旧 exp/除法舍入界，不证明 NDU value regret 或其他历史/权重/输入上的行为。

## 执行与费用

科学发布 e393da4598cbc1cdf13df2fd2c1e495b4fb492ab；外层发布 fc49ccbae6e4248e4ed64751a6c7c88353d93e05。固定 CPython 3.12.16、-I -S -B、新空 pycache；原输入、声明 runtime 和源首末一致。唯一 session 98440、terminal chunk 1b7694；公开退出范围见 EXECUTION_PUBLIC.json。

本次新增 actor/native/model/随机抽样/optimizer update 全为 0。外层 1.126856710s、内部主体 0.625068021s 都是保存分析开销，不是推理延迟。旧 288-MAC 账本只保留为来源，不构成新部署完整费用。

没有建立全历史统一动作等价、全模型原生化、生产无记录性能、概率训练等价或模型质量改进；原 wholepath 正负耗时结果保持原样。

## 原件和投影

CASES.csv 为原字节；四份 .gz 各自无损包含原完整 JSON/JSONL，manifest 绑定压缩与解压身份。SUMMARY.json、EXECUTION_PUBLIC.json、本文为只读派生。project_results.py 保留投影过程，MANIFEST.json 排除自身。科学合同见 ../ordered_f64_margin_analysis_20261221/THEORY_ZH.md 与 PROTOCOL_ZH.md。
