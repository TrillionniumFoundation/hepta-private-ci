# WSP 表征修复的证据范围与一次无需编辑的缺陷排除

## 最新原始研究对当前路线的约束

2026-12-09 的 [From Diagnosis to Repair](https://arxiv.org/html/2612.14947v1) 报告，147 项接受修复中有 146 项仅改输出层；冻结偏置后，定向微调与 WSP 在其严重类别欠采样任务上的改善相近。作者区分修复集、验证选择与最终测试。这里借鉴的是层级消融与保留能力的评价方式，不把该分类实验当成 Hepta 动态状态或 NDU 的成功证据。

11 月的 [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 展示了 GPT 直接理解和写入权重的可能性，包含小型策略网络及语言模型案例。这些是作者报告的实验；本项目已经实际执行的 SCAN、River、Q147 与 HIA 结果各有独立来源，不能改称已经复现了该文全部案例。

对于当前 Hepta 问题，应把“模型输出不理想”落实为具体可检验的原因：特征表示丢失信息、训练未约束方向、读出决策边界、浮点存储、可达性、费用或目标错配。不同原因对应不同参数范围。已有算子算对，只说明局部计算符合公式；能否修复表示并改善根价值，需要单独实验。

## 月份规则：看起来不一致，但当前数据域内相同

固定作者提交 `e715f507416315e7fb7b8b4b0f06beec2a093b93` 的 [build.py](https://github.com/lusob/wsp-automl/blob/e715f507416315e7fb7b8b4b0f06beec2a093b93/bench/results/circuits/fresh-river_tomorrow-s0/build.py) 把 `wet_season` 写成月份 10→9 的下降 ramp，规则注释则写 July–September。

从两个 ReLU hinge 的实数语义化简，月份 m 的这一量为

    w(m)=max(10−m,0)−max(9−m,0)=clip(10−m,0,1)。

在全年月份上，这不等于 July–September 指示函数：1–6 月也会激活。但固定数据生成入口 [fresh_more.py](https://github.com/lusob/wsp-automl/blob/e715f507416315e7fb7b8b4b0f06beec2a093b93/bench/fresh_more.py) 使用 [fresh.py](https://github.com/lusob/wsp-automl/blob/e715f507416315e7fb7b8b4b0f06beec2a093b93/bench/fresh.py) 的 2026-07-01 至 2026-11-30 日期域。Root 对本地 `fresh_more.py` 与该固定远端全文及 Git blob 做了完整一致性检查。

本次进一步只读取原 CSV 的 month 字段，未计算标签或预测指标。2,204 条原记录的月份分布为：

| 月份 | 原记录数 | w(m) | July–September 指示 |
| --- | ---: | ---: | ---: |
| 7 | 391 | 1 | 1 |
| 8 | 465 | 1 | 1 |
| 9 | 454 | 1 | 1 |
| 10 | 473 | 0 | 0 |
| 11 | 421 | 0 | 0 |

完整原 CSV 为 197,600 字节，SHA256 `3d1087e98a62e2b931f2f1c01acca26452a31555faf5021b30b31fd36a437190`。检查结果保存在同目录 `River_Month_Domain_Semantic_Exclusion.json`。这项列读取与五个整数代入检查记录 CPU 0.011847242 秒，新增候选、模型前向与训练均为 0。

因此，**注释与全年表达式的差别，不能作为这个固定开发集上已有季节权重缺陷的证据**。本次没有据此创建季节编辑。若将模型应用于 1–6 月，则应重新定义月份语义并独立评估；当前结论不外推到这些输入。

该论证使用两个 hinge 的实数语义，未声称标准化与 BLAS 浮点运算在所有月份逐位等同。它排除的是一个未经输入域检查的语义归因，不能替代实际数值检查或证明整条季节电路已经最优。

## 对 Hepta 状态、Reset 与 Belief 的直接启示

定位权重之前，需要把变量的合法输入域、来源 checkpoint 和控制语义一起固定。仅从名称判断“Call/Put 应对称”“Reset 必须归零”“某个信念必须随特征单调”，可能错把设计域或费用约束看成错误。应先从实际算式和可达状态验证该期待。

训练行空间投影采取另一条可证路线：明确保持全部固定训练表征的响应，再测真实存储与域外效果。共同 Q147 LP 则要求同时满足既有行为保护和新根动作；其数值 infeasible 返回仍需进一步定位冲突来源。三者共同服务于同一个目标：有证据地缩小需要修改的权重范围，并避免为未经证实的缺陷重复训练。
