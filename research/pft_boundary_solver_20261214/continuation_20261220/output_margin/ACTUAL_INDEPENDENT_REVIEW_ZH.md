# 首次真实执行：独立结果核查

本核查没有加载模型或运行 backbone，只读取终态证据和固定 safetensors 的输出头。

一致性核查：**PASS**。真实模型运行 returncode=0，complete=True。

## 固定全部候选

| case | 目标长度 | 方法 | solver | 数值能量 | 实际长度 | 目标 | 硬保护 | 保留 top1 变化 | 保留 NLL 变化 |
|---|---:|---|---|---:|---:|---|---|---:|---:|
| case_00 | 2 | equalities | solved | 0.028755541 | 2 | True | True | 3/64 | 0.0605604524 |
| case_00 | 2 | margin_qp | solved | 0.0224368576 | 2 | True | True | 3/64 | 0.0322157636 |
| case_01 | 9 | margin_qp | solved | 0.0233409274 | 9 | True | True | 6/64 | 0.028542284 |
| case_01 | 9 | equalities | solved | 0.0829266995 | 9 | True | True | 6/64 | 0.0177830107 |
| case_02 | 17 | equalities | solved | 0.06891764 | 17 | True | True | 4/64 | 0.0381190603 |
| case_02 | 17 | margin_qp | solved | 0.0223233336 | 17 | True | True | 10/64 | 0.0909179046 |
| case_03 | 33 | margin_qp | solved | 0.0571120391 | 33 | True | False | 12/64 | 0.0872663908 |
| case_03 | 33 | equalities | solved | 0.297929572 | 33 | True | True | 7/64 | 0.0479458107 |
| case_04 | 9 | equalities | solved | 0.0714074142 | 9 | True | True | 3/64 | 0.0178563569 |
| case_04 | 9 | margin_qp | solved | 0.0292233079 | 9 | True | True | 4/64 | 0.0361373768 |
| case_05 | 17 | margin_qp | solved | 0.0588279002 | 17 | True | True | 10/64 | 0.0595414175 |
| case_05 | 17 | equalities | solved | 0.196017362 | 17 | True | True | 10/64 | 0.015057106 |
| case_06 | 33 | equalities | solved | 0.51578317 | 33 | True | False | 11/64 | 0.0502439665 |
| case_06 | 33 | margin_qp | solved | 0.102041037 | 33 | True | True | 7/64 | 0.0665264645 |
| case_07 | 9 | margin_qp | solved | 0.0281775507 | 9 | True | True | 10/64 | 0.115010666 |
| case_07 | 9 | equalities | solved | 0.0634322578 | 9 | True | True | 8/64 | 0.0228671237 |
| case_08 | 17 | equalities | solved | 0.0940119355 | 17 | True | True | 14/64 | 0.0232379623 |
| case_08 | 17 | margin_qp | solved | 0.0295543245 | 17 | True | True | 21/64 | 0.0959465769 |
| case_09 | 33 | margin_qp | solved | 0.089955682 | 33 | True | True | 20/64 | 0.148690101 |
| case_09 | 33 | equalities | solved | 0.371927939 | 33 | True | True | 16/64 | 0.0903528557 |

全部目标、硬保护和保留观察分母均按注册输入检查；拒绝求解未被当成成功或零能量。

### 未通过的具体条件

- case_03 / margin_qp: protection max logit drift 1.1444091796875e-05 > 1e-5
- case_06 / equalities: protection max logit drift 1.1444091796875e-05 > 1e-5

## 同一问题的能量比较

| case | 等式能量 | QP 能量 | 相对下降 | 连续最优值方向检查 |
|---|---:|---:|---:|---|
| case_00 | 0.028755541 | 0.0224368576 | 21.973794% | True |
| case_01 | 0.0829266995 | 0.0233409274 | 71.853543% | True |
| case_02 | 0.06891764 | 0.0223233336 | 67.608680% | True |
| case_03 | 0.297929572 | 0.0571120391 | 80.830356% | True |
| case_04 | 0.0714074142 | 0.0292233079 | 59.075247% | True |
| case_05 | 0.196017362 | 0.0588279002 | 69.988424% | True |
| case_06 | 0.51578317 | 0.102041037 | 80.216292% | True |
| case_07 | 0.0634322578 | 0.0281775507 | 55.578515% | True |
| case_08 | 0.0940119355 | 0.0295543245 | 68.563221% | True |
| case_09 | 0.371927939 | 0.089955682 | 75.813680% | True |

## 成本与来源

逐 arm、逐 case、共享面板与总体计数的独立重建一致：

```json
{
  "backbone_calls": 473,
  "head_calls": 463,
  "design_f64_full_head_products": 10,
  "prompts": 2048,
  "input_tokens": 266515
}
```

外层进程墙钟 954.533724 秒；runner 科学流程 920.443049 秒。离线核查成本另计。

## 原参数列分片的离线核对

对 10 个实际等式候选，将原 128 个参数特征列分为两组，各形成局部 Gram，再求和及回拉。Gram 最大逐元素差为 1.8189894e-11；重建等式残差通过 10/10。完整数值在 JSON 中。

这是相同实际 H/P 上的离线代数重放。新物理 owner、新云任务、新模型前向均为 0；不证明两物理节点执行、通信收益或去中心化训练速度。

## 证据边界

独立重算包括原坐标完整词表理想 margin、P U、提议能量、F32 安装字值、固定全部分母、输出首错停止规则、结果分类和调用计数。实际 F32 greedy/保护/保留 logits 没有再次前向；其完整观测依赖冻结 runner，本核查检查保存的标量、token 和面板记录相互一致。

F64 安装后数学读出与真实 F32 前向不同，JSON 将两者分开。更低连续参数能量不推出保留面板 NLL 改善，也不证明历史权重辨识、从零训练或一般非线性 FBSDE 的可解性。
