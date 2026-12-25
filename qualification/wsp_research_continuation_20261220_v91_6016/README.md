# WSP V91：存储精度、路径价值与完整 HIA 写集

本增量基于 `8e7ba89d49651004a3def80b6dc7190bf0cc3501`，交付实际完成的精度与因果实验、完整 3072 字 HIA 正逆事务，以及联合 Q／八槽 Colab 启动前科学资格失败。所有质量判断使用实际结果；科学未启动、未完成或仅机械通过的阶段分别记录。

## 主要结果

- [精度与因果报告](precision/PRECISION_CAUSAL_REPORT_ZH.md)：原 F64 成功端点经 Q147 F32 存储舍入，出现 45 个动作翻转、8 根退化；两法则均值优势反转。完整 3,528 项存储贡献、210 个价值 DP、280 条恒等式和 NDU 费用阈值均保留。
- [HIA 完整事务](native_hia/whole_container_v9/README_3072_WHOLE_TRANSACTION_ZH.md)：固定 rank4 研究工件完成 3 页正向、3 页逆向，6,144 个正逆输出字及完整文件核对通过；没有模型、训练或生产采用。
- [联合候选云执行](neuron_joint_v94/ACTUAL_CLOUD_FAILURE_ZH.md)：正常 Colab 计划和唯一 execute 均已执行，真正科学 worker 在映像身份检查前未进入，0 LP、0 Actor；原件已完整 collect，provider release confirmed，不派 B。

`precision/actual/PRECISION_COMPLETE_ORIGINAL.private.tar.gz` 含精度阶段 199 件完整原输出；`precision/causal_actual/CAUSAL_COMPLETE_ORIGINAL.private.tar.gz` 含因果阶段 41 件完整原输出。各归档的额外 `COLLECTION_MANIFEST.json` 给出原件大小及 SHA；可见的 `outputs/` 是阅读、图表与保存字复核所需的小子集。归档中的模型属于冻结的解析 Neuron 实验，不是 Pocket4 生产 adapter。

## 保存结果的复核

在 `precision/` 下运行 `python analyze_saved_causal_and_ndu_v1.py` 可只依靠已保存结果重算分差与 NDU 价格线；`python plot_precision_results_v1.py` 只渲染固定结果。重新运行会生成新的派生文件与计时，不能冒充本次原派生文件。整数舍入复核需要先将精度原归档解到 `actual/outputs/`，同时核对归档 manifest。

重新执行完整 Actor 科学实验还需要配置里绑定的原私有 materials、177 世界与实际 interpreter。这里的保存结果算术复核不等于在无私有输入的新环境里完成模型复现。新 F64 接口、面向 F32 的权重修复、D8 及独立确认继续推进。

## 费用和失败

精度 CPU/wall 为 10.866897426/11.468055950 秒；因果为 1.050977862/1.065742881 秒。完整 HIA 生命周期 wall 为 5.200061917 秒，模型调用为 0。云端失败保留其 0.619296687 秒 process CPU 和 0.721645968 秒 child wall。它们不是整个研究的总费用，也不是信息匹配的训练速度结论。

本版继续使用用户日历 2026-12-20 America/New_York，保留设备原回执时间，不把日期差当作连续运行时长。不声称已满足 20 小时或全部 blocker 闭合。
