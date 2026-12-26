# 实际模型评价短评：适配门通过，独立评价与保护门仍失败

两臂均完整执行，父状态均恢复，联合科学验收均失败。direct_nll 在已用于拟合的 64 行上通过 mean ΔNLL 门，但在封存后评价的下一批 64 行上失败；其实际保护 logit 漂移也超过固定门限。下表和图全部取自冻结的实际 F32 模型输出，没有用缓存预测替代。

![两臂实际 NLL 与保护门](ACTUAL_NLL_AND_PROTECTION.png)

## 1. 实测结果

| 指标 | direct_nll | design951 | 固定原门 |
|---|---:|---:|---|
| 已拟合 64 行 mean ΔNLL | 0.0089989506243056752 | 1.4061762255755008 | ≤ 0.01 |
| 下一批 64 行 mean ΔNLL | 1.7516293490547312 | 1.3620642181898821 | ≤ 0.01 |
| 保护 16 行最大 logit 漂移 | 1.049041748046875e-05 | 8.58306884765625e-06 | ≤ 0.00001 |
| 保护漂移 / 门限 | 1.04904174804688 | 0.858306884765625 | ≤ 1 |
| 保护最大绝对 ΔNLL | 5.91934490268e-06 | 8.70021568122e-07 | ≤ 0.00002 |
| 保护 top1 改变行数 | 0 | 0 | 0 |
| 完整 33 步实际路径概率 | 0.95100092667751546 | 0.95099997974866879 | ≥ 0.95 |
| 含 EOS 的完整贪心序列 | 一致 | 一致 | 完整一致 |
| 旧 96 行实际风险 | 6.9637977874777393e-11 | 5.9745455147144452e-11 | ≤ 0.000025 |
| 旧 96 行有效更新风险 | 1.0386200984522012e-12 | 7.5192192352022204e-13 | ≤ 0.000025 |
| 旧 96 行实际 mean ΔNLL | 4.0807693588e-07 | -9.54559914204e-08 | ≤ 0.01 |
| 联合科学验收 | 失败 | 失败 | 全部门同时通过 |

direct_nll 的适配面板改善是真实测得的；但下一批 mean ΔNLL 比原比较臂高 0.389565130865。这说明本次固定数据上的适配成功没有延续为下一批质量门通过，不能据此宣称已解决泛化问题。实际保护漂移超过门限 4.90417480469%，严格保留失败；路径与旧风险成功不能抵销这一独立条件。

均值也不等于逐行无损。direct_nll 在适配 64 行的最大绝对 ΔNLL 为 2.13817479699，下一批为 17.5221547233；对应 mean forward KL 分别为 0.634768454632 和 2.08345760597，top1 分别改变 25 与 35 行。这里没有把 ΔNLL 与 KL 混同。

## 2. 执行完整性与成本

冻结回执 complete=true、scientific_success=false、final_parent_restored=true。两个候选各实际执行 81 次 backbone hook 和 81 次 head hook，各处理 306 个 prompt items、40,224 个 input tokens；这些是运行计数，不是互不重叠的数据样本数。

包括共同父模型评价，整个任务的 backbone/head 完成计数分别为 211/211，prompt items 为 886，input tokens 为 116048。总墙钟 8.641100926 秒、CPU 11.401052004 秒，最大 RSS 725,556 KiB。direct_nll / design951 两臂墙钟分别为 1.775107214/1.801977710 秒；该单次任务没有速度优越性比较。

next64 tokenization 开始和完成均为 1 次，共同父模型 next64 前向调用 4 次。实际评价期间 candidate_fits、reverse_ad_calls、model_file_writes、automatic_retries 均为 0，没有按 next64 选择候选。独立评价面板在本次运行前未用于拟合或选择；评价结束后已暴露，未来不得继续将同一面板称为未见验收。

## 3. 图的口径和可复现性

图 A 的纵轴从 0 开始，直接展示两个固定 64 行面板的平均 ΔNLL，虚线保留原 0.01 门。图 B 也从 0 开始，展示保护实测最大 logit 漂移与原门 0.00001 的比值；1 倍即门限。没有截轴放大小幅超限，没有置信区间或显著性主张。这里只描述一次固定面板观测，不推断全体能力或证明所有后续方法都不可行。

完整精度绘图数据见 [ACTUAL_FIGURE_DATA.json](ACTUAL_FIGURE_DATA.json) 和 [ACTUAL_FIGURE_DATA.csv](ACTUAL_FIGURE_DATA.csv)；源码为 [plot_actual_results.py](plot_actual_results.py)，PNG/SVG 和数据身份见 [FIGURE_RECEIPT.json](FIGURE_RECEIPT.json)。绘图程序只读取两份冻结公开 JSON，不读取语料、下一批特征或标签，不启动模型或拟合。

冻结公开来源：[PUBLIC_ARTIFACTS.json](../actual_v1/PUBLIC_ARTIFACTS.json)、[PUBLIC_RESULTS.json](../actual_v1/PUBLIC_RESULTS.json)。

- PUBLIC_ARTIFACTS SHA-256：60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5
- PUBLIC_RESULTS SHA-256：5c692905724c292558aaeb545bbe431cfb2ca4db6147d20610b08e2e02a9030d
- 已封存候选 manifest SHA-256：c8cb49225baf23b0f8a58734756fd87d168a0301a8d6f467590639cde46bb414
- 实际评价源码提交：9dac322a74d92628b16e52efe1cf4bf5f246edde
- 固定模型 revision：cf967c0a9a04383db6f7b1108d86b2962634b4ac
