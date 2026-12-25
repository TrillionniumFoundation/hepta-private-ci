# 凸读出、观测边界与生成控制：实际进展

## 结论

固定 encoder 后，有限维凸读出提供了一个可解的训练层。六个 NDU fit 全部达到预先固定的浮点 gap 容差；但解码后的全局效用只在六组 MSE/NDU 配对中的两组提高。优化训练 surrogate、提高实际输出质量、动态选择是否继续生成，需要分别建立证据。

观测边界投影修复了直接读出大量已经知道的内容，完全保留缺失区域原预测。对于 residual 读出，理论和实验一致：主要收益已由 input skip 获得，额外投影几乎没有收益。下一处实质工作是生成解码器、语义效用校准和实测成本下的动态控制。

## 冻结与执行

凸读出预执行来源为 `3994addd91595c2f2f0b4b9498ae3e8e2d5ceb50`：12 个训练臂、3 个对照、960 份输出。远端计算耗时 22.498740105 秒，CPU 22.163750017 秒，峰值 RSS 87296 KiB。六个 NDU fit 的浮点 gap 均不超过 1e-7；该诊断没有被升级为经过向外舍入验证的严格数值界。

投影预执行来源为 `0e1f2e4d8387eba93733bc8174a37781c46157a4`：两种变体作用于全部 15 个父臂，共 30 臂、1920 份 payload。计算耗时 27.513582117 秒，CPU 27.447756675 秒。完整源、父 archive 和 bank 的 SHA 前后不变，已取得 succeeded/exit0 进程终态。

16 个样本按参与者分为原训练 8 个、原评估 8 个；两部分都已被历史研究使用。每轮固定全部输出之后才读取目标。这些仍是开发结果，不能称为新泛化测试。

## 全部评估结果

下表为固定 rho=1 的 entropic certainty equivalent，终端效用 `sum(q)/8 + min(q)/2`，扣除共同建模费用 5/32 之前的数值。该费用不是实测 CPU/GPU 成本；投影也没有被声称免费。

| 读出 / 对照 | 原 CE | 数值约束 CE | 四模态约束 CE | 完整文字 / 8 |
|---|---:|---:|---:|---:|
| centered_direct_mse | 0.659399854 | 0.669820593 | 0.815925961 | 1 |
| centered_direct_ndu | 0.632343598 | 0.641917223 | 0.807792890 | 0 |
| centered_residual_mse | 0.808192833 | 0.808192833 | 0.808192833 | 0 |
| centered_residual_ndu | 0.807826095 | 0.807826095 | 0.807826095 | 0 |
| constant_direct_mse | 0.564326901 | 0.572892481 | 0.789098626 | 0 |
| constant_direct_ndu | 0.551051676 | 0.560216565 | 0.771882194 | 0 |
| constant_p_gray127_silence | 0.394460986 | 0.407137152 | 0.738564469 | 0 |
| constant_residual_mse | 0.783559733 | 0.783559733 | 0.783559733 | 0 |
| constant_residual_ndu | 0.783308183 | 0.783308183 | 0.783308183 | 0 |
| input_copy | 0.738422001 | 0.738422001 | 0.738422001 | 0 |
| raw_direct_mse | 0.588070377 | 0.596643141 | 0.803353463 | 0 |
| raw_direct_ndu | 0.612119932 | 0.621169171 | 0.813605663 | 0 |
| raw_residual_mse | 0.787668064 | 0.787668064 | 0.787668064 | 0 |
| raw_residual_ndu | 0.797733736 | 0.797733736 | 0.797733736 | 0 |
| wrong_input_cycle | 0.471033075 | 0.488157033 | 0.738422001 | 0 |

`numeric` 保持父文字字节，仅投影图像、音频和视频。`all` 另固定 ASCII 文字长度和已知字符。后者对固定长度 Hamming 有保证，对 Levenshtein 没有普遍单调保证；理论文件保留了反例。

1440 项逐样本逐模态误差分解成立，数值已知坐标违约全部归零。直接读出原有约 13.1 万处违约；residual 臂在 8 个评估样本合计只有 1 处 PCM 量化违约，CE 变化约 1e-16，不能当作生成能力提升。缺失区域均未改写。

`all` 使 centered_direct_mse 的完整文字由 0/8 变为 1/8，其余父臂仍为 0/8。原始 NDU 配对中只有 raw_direct 和 raw_residual 的解码 CE 高于对应 MSE。常量、wrong-input、input-copy 及全部不利结果完整保留。

## 独立复现

另一 Python/NumPy 环境按同一冻结协议重跑，960 份媒体中 889 份与原 manifest 字节一致，71 份不同：两组 centered NDU 占 55 份，constant_direct_mse 视频占 16 份。文字全相同；数值差异合计 613 个坐标，每个只差 1 个量化单位。三组评估 CE 的差分别约 6.25e-8、9.95e-9、1.80e-8。

用原 NDU fit 保存的对偶状态一次求解并导出，两组 128 份媒体全部恢复原 SHA；另回收真实常量 MSE 视频，独立核对其对应 16 个 manifest 条目。明确区分这些来源后，960 份原字节媒体通过重新解码的 7680 项交叉目标评分和 120 项汇总检查，共 7800 项、0 失败。首次错误地假定常量视频一致而失败的 admission 及源码也保留。

这不等于已回收完整远端 archive 或所有原 checkpoint。独立复现、原对偶重放和捕获的视频原件具有逐文件 lineage。完整独立复现包已经保存 Library，18,845,340 bytes，SHA `9b06aca39b0721595f00c98ab0b485a10dc2ad53b0427c39d325018dca6a7652`，见 `INDEPENDENT_REPLICATION_SUMMARY.json`。

## 理论如何指导下一步

`READOUT_NUMERICAL_STABILITY_ZH.md` 证明：2 lambda 强凸给出同目标真 gap 下参数平方误差界 delta/lambda；两个近似解需要相加平方根半径。相同文字还需逐 prefix 的严格 argmax margin，相同数值媒体还需 round 输入离半整数边界的严格余量。小浮点 gap 自身不保证字节一致。

`BOUNDARY_CONSTRAINED_TRAINING_ZH.md` 证明：共同固定 mask、按列可分离 ridge 下，MSE 删除已知区域误差不改变缺失区域最优解。已知误差非零时，NDU 可通过风险权重耦合改变缺失区域；本 bank 的 residual 已知目标列恰为零，两种目标的对应参数都严格为零。因此重复训练该 residual masked loss 不能自动修复文字缺口。

训练 theta 是风险对偶权重，不是推理阶段的 portfolio allocation。本轮没有把它冒充动态策略。后续状态应包含 encoder(input)、观测输入与 mask、已生成状态、剩余预算。投影若反馈给未来生成器，转移律随之改变；固定路径律下的 CE 改善证明不能直接搬到新反馈过程。

## 语义与数据条件

原 bank provenance 明确记录 `semantic_caption_truth_validated=false`、`source_queries_equal_serialized_frame_times=false`、`resampling_is_bandlimited=false`。当前结果属于文件重建和控制开发。数字全范围归一化使安静音频也可能获得很高分，它不能替代语义、可懂度和感知质量验证。新增实验必须建立目标语义、时间对齐与效用校准。

投影完整 622,102 bytes 结果已保存 Library，SHA `de224e86dc48c4651e686edf3880d605a3109a221f4e2577db035a5afe438220`，见 `observation_projection/RESULTS_SUMMARY.json`。原完整 archive 继续按原 SHA 独立回收。`generative_text_pilot/` 已在新模型输出之前冻结模型 revision、输入、提示、32 次调用及实际成本协议；其计算成败和质量结果需根据后续原回执判断。

## 原始归档回收补记

完整原始归档现已回收：25,430,323 字节，SHA256 `b57c2d4868530dca345c76f3e7f16823e8b04b6673188ef815a01254e427c390`。1,001 个计算文件的长度及哈希逐项通过，12 个原始 NPZ checkpoint 均已真实取回；归档另含原始 manifest、源码准入记录及 stdout/stderr。Library 文件为 `Hepta_NDU_Readout_Original_Artifacts_20261219.tar.gz`。原先的独立重建记录保持当时 `original_full_archive_or_checkpoints_recovered=false` 的事实，本次后续回收由 `CURRENT_RETENTION.json` 与原始归档验证报告单独记载。
