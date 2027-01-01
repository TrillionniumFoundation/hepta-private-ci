# 六组 Belief：24 词直接编辑与连续先验

**唯一科学作业完成，独立实际复核通过；生产采用0。** 两个固定合成环境中，prior-only 编辑均降低 NLL/Brier；h=1/8 的分类及终点正确率下降，完整保留。

## 结果与原件

- [完整六组报告](saved_actual/SAVED_ONLY_ACTUAL_REPORT_ZH.md)、[原 RESULT](saved_actual/raw_text/RESULT.json)及[根汇总](ROOT_ACTUAL_SUMMARY.json)：每族16个独立seed-pair，64镜像流、4096观察；预设主比较是continuous减rho1/128的latent NLL。未追加显著性检验。
- [独立实际复核](independent_actual_review/INDEPENDENT_ACTUAL_REVIEW.json)：125个ZIP成员、4160状态字节切片、10个NPY头、64记录及计数核对通过。两次审计器断言失败完整保留，审计未重跑模型。
- [原源协议](source/PROTOCOL_ZH.md)、[完整实际freeze](SOURCE_FREEZE.json)、[最终源审](INDEPENDENT_SOURCE_REVIEW.json)。冻结协议保留写成时的draft状态，后续实际准入与执行身份单独记录。
- [实际编辑后NPZ](edited_weight/PRIOR_EDIT.npz)：2682 B，SHA256 `2c2ce06f49c76137d70f5a10ecdafc1516a6fe739250b9b9f50e8bf4518f0c53`。只改prior数值张量，metadata更新派生身份；原输入在source/weights/。这是研究NPZ，不是Pocket adapter。
- [准备记录](PREPARATION_EXECUTION_SUMMARY.json)保留首次base64传输失败；改正仅移除传输换行，30份科学源原字未变。

| prior-only 减原rho0 | h=1/4 | h=1/8 |
| --- | ---: | ---: |
| latent NLL | −0.03274295851610215 | −0.015178079206778747 |
| latent Brier | −0.012688415246585028 | −0.005326729091521283 |
| all-time accuracy | +0.0419921875 | **−0.0078125** |
| terminal accuracy | 0 | **−0.0625** |

continuous减rho1/128的NLL差分别为−0.025880810833672396和−0.004693827455099043。prior-only的latent NLL/Brier在两族均低于continuous。这里没有相同算力或总体优越性结论。hard-last的+∞ NLL由JSON null及正的零概率事件计数表达。

![六组固定指标](figures/six_actor_quality.png)

[完整配对差值图](figures/primary_pair_differences.png)展示每族全部16单位。图只读原汇总，无科学采样或模型/指标重放；图形库内部状态不计为科学采样。重绘命令为 `python3 plot_saved_quality.py --result saved_actual/raw_text/RESULT.json`。

## 新解析边界

[预数据归因稿](METHOD_INTERPRETATION_ZH.md)保持原字。两份新增证明明确属于结果后数学分析：

- [高hazard及单终点NDU](post_result_proof/POST_RESULT_HIGH_HAZARD_ORACLE_AND_NDU_ZH.md)：已知p=4/5、h=1/4时，每条有限历史的MAP恒选当前观察；同law、同信息、唯一固定终点误判收益下，Bayes同时最大均值与最小方差。
- [一般阈值定理](threshold_proof/SYMMETRIC_HMM_LAST_MAP_THRESHOLD_ZH.md)：均匀初态、已知对称HMM的全有限历史MAP恒选当前观察，当且仅当h≥p(1−p)。临界相等时有限历史仍严格；本实验两族在临界4/25两侧。它不否定Brier/NLL、停止/Reset或另有收益语义的控制优化。

## 存储与范围

原完整科学ZIP为99,459,657 B，SHA256 `1d901aa15070ecbe943cb27402f6bccc77e9cd9c6a5e47b23172e29d5121b593`，仍在ROG原路径。**本Git目录不含完整ZIP或全部数组。** 此处保留全部科学源、原输入和编辑后权重、全部原文本、freeze及运行/独审记录。独审子包的原件副本不计为新实验。

原checker未给出完整64步连续递推理想误差界。新市场cohort、Pocket未暴露评价、真实First-Passage/Reset、Call/Put、Continuation Q和一般NDU价值仍需继续闭合。原10/12门和85条已暴露数据保持原身份。
