# R5 执行前交付：同维相位检索与合成闭环

**当前仅完成新协议、实现和合成验证，真实 Metro R5 未执行。** R4 已曝光，R5 的分类固定为后续开发比较。没有改动原 R2/R3/R4 冻结的 18 个文件，没有启动新真实评分，也没有创建 commit/ref。

## 1. 候选源码与研究改动

[PRED_DEVELOPMENT_R5_ZH.md](PRED_DEVELOPMENT_R5_ZH.md) 限定 A/B 两臂及固定 `previous_week` 基线。A 是原 S1/N0/P0/C0；B 只把交通量两个摘要坐标 `4K+j`、`5K+j` 改为同坐标的 `deque[0]`、`deque[5]`，分别对应 t−167 与 t−162。真实数据仍 K=4、24 维、每头 25 参数，共 50 系数；λ=1、截距不惩罚、参数 ±8、两个头共用 signed HIA 前向。2 个双头模型等于 4 次各头线性求解。

[metro_r5_state.py](metro_r5_state.py) 在冻结 `FeatureStream` 的原 `on_emit` 位置替换两维，再执行外部冻结权重回调；原状态与其余特征不变。快照显式携带 R5 schema、arm 和完整 base 状态，恢复只能是 S1/N0。

新入口 [experiment_metro_r5.py](experiment_metro_r5.py) 只复用受约束的原档，不提供下载。它绑定所选 source manifest、原 signed build receipt、主 ELF 和 process image pin；资格要求真实数据重现 466/426/1866 与 85 周。归档解析后的原字节摘要必须等于准入时摘要，拒绝两次路径读取间变化；build receipt、manifest、恢复 request/NPZ 则从同一 bytes 快照验摘要并解析。

源冻结候选为 [metro_r5_source_freeze.json](results/metro_r5_source_freeze.json)，**31 文件**，SHA256：

`4208e841efaf6702038a1cda58358098a4ebb7717de5f7d5eb91d0684b190297`

它与实际通过完整合成 smoke 的 manifest 原字节相同；复制后逐个核对当前 31 文件全部匹配，原 18 文件也仍匹配。[freeze_metro_r5.py](freeze_metro_r5.py) 可以在任何读取科学归档之前复核这一闭包。最终真实启动仍由 root 审核和发布后决定，不能仅凭此交付宣称已经运行。

独立二审又复核了最终 31 文件、v2 protected artifacts 与 marker 同表，均无不符；7 个 CLI 案例及两个 177 端点恢复记录也已核读，未发现阻止提交 root 审查的剩余实现问题。该审结没有读取真实数据或扩大执行授权。

## 2. 实际验证与保留的失败

[test_metro_r5_state.py](test_metro_r5_state.py) 的 **6 项人工状态测试通过**，unittest 0.188 秒，外层 0.481 秒。它们覆盖 A 与原 S1 逐位一致、B 仅两维且时刻对齐、摘要碰撞的有理反例、lag 裁剪/单位、未来扰动、owned history、JSON 恢复、gap reset、callback 位置和失败后不可复用。两项时间口径不同，不能相加。[原日志](results/metro_r5_state_tests_v1.txt) · [回执](results/metro_r5_state_tests_v1.json)

独立二审另用 710 行人工历史、K=1/2/4/5、时间缺口和多次 JSON 恢复核对了 1,504 个 emitted pair，确认 A 原特征逐位一致、B 其它坐标逐位一致，且用绝对历史索引核对 lag。该二审没有读取真实数据；其正式记录由二审者维护，本文不重写成自己的执行。

首次完整合成 smoke **确实失败**：两模型已拟合，但在源单位误差界的 Nx1 数组原地加 Nx2 项时发生 NumPy 广播异常，尚未 selection，也没有 final marker。修正仅为 `allowed += ...` 改为支持广播的 `allowed = allowed + ...`；首败的[数值检查模块全文](results/metro_r5_failed_analysis_v1.txt)及[当时源清单](results/metro_r5_failed_source_freeze_v1.json)已保存，其他原始工件仍在任务 scratch；仓内另保留 [v1 摘要](results/metro_r5_smoke_v1.json)、[失败字段](results/metro_r5_smoke_v1_failure.json)、[原 traceback](results/metro_r5_smoke_v1_failure.txt)。独立二审随后指出归档两次读取的 pin 缺口，已在下一次合成执行前修复；未改拟合规则或阈值。

修后 [smoke_metro_r5.py](smoke_metro_r5.py) 的 **7 个 CLI 案例全部得到预期结果**：

| 案例 | 实际结果 |
| --- | --- |
| 12,400 小时人工归档完整流程 | exit 0；fit/selection/final 为 798/356/769 |
| 对已用输出目录重试 | 拒绝；原 final 与 marker 摘要不变 |
| 2,000 小时人工归档 | exit 3；在拟合与 final marker 前停止 |
| 错 source manifest | 在创建输出/访问归档前拒绝 |
| 错 image pin | 在访问归档前拒绝 |
| 错 process image pin | 在访问归档前拒绝 |
| 将人工归档送入 real 模式 | 在规范化/拟合前拒绝；没有真实官方数据参与 |

完整模拟的内部科学流程 **5.502364 秒**；包含 7 案例的 smoke **7.404940 秒**，外层启动回执 **7.637630 秒**。这些是有限合成验证的实际时间，没有将空等或长作业时长当作研究改进。实际 parent native 调用 **18,561**、恢复 children 合计 **354**，主要来自核对和计时重复，不是 18,915 次训练。[v2 摘要](results/metro_r5_smoke_v2.json) · [外层回执](results/metro_r5_smoke_execution_v2.json)

## 3. 恢复、因果、原生与全部成本

[metro_r5_recovery.py](metro_r5_recovery.py) 在每个全新 Python 子进程中核 source closure，使用原 ELF 路径与独立 image/process pins 再 bootstrap，不复用父进程 memfd 路径。A/B 各恢复 **177 个**剩余 selection 端点，float64 特征、anchor/scale、Q24 特征、native scores、源单位预测、时钟和最终 JSON state 均按 dtype/shape/bytes 核对相等；两个 child 均报告选中导出实际映射匹配 owned sealed image。[实际 checks](results/metro_r5_synthetic_v2_checks.json)

未来输入扰动使用固定的 selection 中点，保持此前特征/单位/固定权重原生输出不变。B 的 one-hot 周滞后核只作可达性与单位核对，不拟合、不参与选择、不计质量增益；被归一裁剪的 lag 与 raw-week 基线的区别明确计数。

[metro_r5_streaming.py](metro_r5_streaming.py) 实测每臂 native batch、逐头 scalar、同量化输入/权重 NumPy 的完整 selection 时钟，从同一初态开始、不共享特征缓存，各作正确性重放、一次预热与五次计时；包括非预测小时的状态维护、B 的替换、ABI/还原、输出数组和末态观察。traffic-only 周基线使用同一时钟与端点独立测量。矩阵 forward-only、完整 stream、恢复/启动及产物 I/O 分开记录，不重复相加。[实际 costs](results/metro_r5_synthetic_v2_costs.json)

[metro_r5_science.py](metro_r5_science.py) 先以 selection 固定 candidate/adopted，完成所有核对/费用，冻结模型、源身份、索引、全部预测及选择，再独占创建 marker，最后才构造 final truth。两臂始终保留，final 不重新选择。held loader 的窄绑定不等于 Python/libc 完整 runtime attestation，也没有授予 ordinary/source/FinalUse 权限。

## 4. 原始结果及尚未发生的步骤

可审阅的合成工件为 [run](results/metro_r5_synthetic_v2_run.json)、[fit](results/metro_r5_synthetic_v2_fit.json)、[selection](results/metro_r5_synthetic_v2_selection.json)、[final](results/metro_r5_synthetic_v2_final.json)、[预测冻结](results/metro_r5_synthetic_v2_predictions_frozen.json) 和 [一次评分标记](results/metro_r5_synthetic_v2_scoring_marker.json)。最终合成 JSON SHA256 `77da9fa4f928ac20cafba1688b0ee6910730089d358d92152056040f312752be`。完整人工 ZIP、NPZ、子进程 request/输出和命令日志保留在本任务 `/tmp/c484-vector/r5-synthetic-v2`；仓内没有伪称已复制全部二进制。

所有这些结果仅证明指定实现和合成流程可执行，不能证明 B 在真实交通预测上改善，更不能证明七细胞协同或 RSI。当前剩余步骤是 root 对最终源闭包的审核/发布与独立决定是否启动一次真实 R5 开发运行；本交付不自动跨越这个已指定的执行边界。
