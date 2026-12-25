# 以三个 Continuation Q 偏置直接控制调用预算

本轮由已暴露的开发集失败推动：占用概率加权的 Bellman regret surrogate 虽可求到数值最优，其八个端点／射线方案仍全部超出调用预算。这里保留六个既有方向，在原177世界、原159维编辑域及原 Frobenius 半径内，仅沿三个 continuation bias 的共同负方向进行精确事件搜索。

## 结构与保证

令 `D(tau)=D-tau*V`，V只在 WAIT、READ、REPAIR 的常数项为1。三路 continuation 的相对排序保持不变，STOP、PUT、CALL 的得分保持不变。对同一 law 耦合状态转移，较大tau只会使原有 continuation 前缀更早终止，因此实数仿射策略的路径调用数和非负调用费用不增。期望收益和CVaR仍须单独验收。

若三个 bias 之和为b，原平方范数为c，则新平方范数为 `c-2*b*tau+3*tau²`。源码用80位根号下界和2^-40收缩，构造完全位于原norm球内的区间；不会把保守内侧区间称作全部可行区间。枚举全部动作切换事件，保留first-index ties；可安装候选固定为开区间中点及端点，内部孤立tie点只作理论审核。最后按四个硬预算筛选，并在可安装集合内最大化开发集J。

完整推导见 `THEORY.zh.md`，独立审阅见相邻 `structural_methods/BIAS_THEORY_REVIEW.zh.md`。实际F64写入可能破坏精确共同斜率，所以所有已选候选必须重新执行原单状态前向和完整PMF；理论没有替代该步骤。

## 开发集结果

| 来源 | tau | learned mean | learned CVaR95 | learned calls | learned J |
|---|---:|---:|---:|---:|---:|
| 原support direct | 0.00185017085 | 0.229219476 | 1.199191585 | 4.184332910 | -0.112421750 |
| 原support Adam | 0 | 0.224719656 | 1.196720422 | 4.187815758 | -0.116338607 |
| teacher occupancy direct | 0.10070252110 | 0.226773735 | 1.179735471 | 3.903283181 | -0.107192965 |
| teacher occupancy Adam | 0.13264277312 | 0.224675319 | 1.176984439 | 3.924135434 | -0.108812145 |
| all-policy bound direct | 0.03540491338 | 0.228107681 | 1.189403897 | 4.412952809 | -0.113372821 |
| all-policy bound Adam | 0.04009770298 | 0.226156569 | 1.188130352 | 4.399616911 | -0.114872188 |

六个方案在 learned/independent 两套law和 E6/zero159 两个基线下，全部满足 mean不降、CVaR不升、calls不增、J严格改善。原support Adam的tau为0，重复标签保留；12标签共有11组唯一参数。它们都是开发集结论，新世界确认属于独立的 `fresh_evaluation_v2` 协议。

每个方案只写三个bias，其余156个参数字逐字节不变。六个方案各80425状态均为零精确搜索／原F64动作差异。验证共965100次单状态residual前向、4136个去重完整PMF；验证CPU39.244974728秒。独立CDF验算28组指标、168项精确标量身份和全部预算，用1.106132847 CPU秒，结果一致。

## 保留的失败及复现路径

六条精确搜索已完成，合计119.181074172 CPU秒。原wrapper随后在首次原F64验证前遇到缺失NumPy导入的 `NameError`。原失败源码、family、六份search和动作流均保留；总失败进程CPU未记录，不能用131.419秒wall替代它。

相邻 `budget_bias_validation` 是明确的validation-only修复：补齐导入，固定父失败回执、12份参数及原动作流，只复制原参数验证，不重跑搜索、不改参数、不新增世界。该目录的 `RESULT.public.json` 同时保存失败与成功验证谱系、全部聚合结果和计时。

重放原历史路径会保留原wrapper失败，随后使用validation-only入口完成同一参数验证：

```sh
python -B run.py --inputs "${FROZEN_BIAS_INPUTS:?set source-bound inputs}" --output "${NEW_SEARCH_OUTPUT:?set new directory}"
python -B ../budget_bias_validation/run.py --source "${NEW_SEARCH_OUTPUT:?set failed search directory}" --reference "${FROZEN_RISK159_REFERENCE:?set source-bound reference}" --output "${NEW_VALIDATION_OUTPUT:?set new directory}"
```

具体CLI以冻结源码为准。执行时间和输出hash属于新运行，不覆盖本次回执。原世界、逐世界PMF和权重只存私有证据；公开文件不含这些输入。

当前方法是有限结构内的可审计权重规划：没有原模型反向传播，也没有159维空间全局最优的声明。它修复的是已识别的调用预算错位，不能据此宣称真实市场收益改善或整个NDU递归控制系统完成。
