# V4：物理坐标范数约束的实际因果研究结果

**执行完成，预注册 12 个主检验仅 1 个通过；整体验收失败。** 全部 18 个独立训练副本和 4,608 条 holdout 轨迹保留。V4 抑制了部分读出在分布变化下的失稳，但没有证明新的 Stem 读出优于旧 Stem，动作效果也没有超过全部简单对照。

## 1. 冻结设计与实际执行

V4 使用新的 entropy=2026123004 与 split codes 210/220/230/240。每副本 64 条训练轨迹、5 个训练查询点，共 320 个标签；32 条验证轨迹选择参数；各 128 条 ID/shift 测试轨迹只在 18 个副本全部完成训练后生成。系统先写 NPZ 与 selection JSON，再实际重载两者并校验身份、F32 范数和副本账本。

新增读出为 60 个原始 q 坐标 + 8 个仅由训练特征选出的 hidden + receipt/missing/bias，共 71 个 F32 槽。约束只作用于 70 个非偏置系数，截距另行重算；训练均值中心化、不除训练标准差。预算 B=[0.5,1,2,4,8,16,32,64]，ridge floor=1e−6；保留三个旧标准化读出及其原 8 个 λ（包含 100）在同一新分割上的对照。完整模型、重训零化/冻结、固定头零化/冻结/状态交换、EMA/lag/当前观测、Kalman 与隐藏状态解析对照全部报告。

执行由 HeptaRuntime 在 ROG 受限进程运行，job `1a2cab04174-13a23-1e4e`，exit 0，durable output complete。实际读回 systemd CPUQuotaPerSecUSec=1s、MemoryMax=1073741824、Nice=10。ROG runtime_id 为 `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0`。源归档内 27 个文件（26 个执行源加理论）在运行前后逐字节核对。

Colab 受支持 private profile 的科学阶段仍为 CPU 550/560 秒、wall 600 秒；owned-encoder 1560 总时长中科学阶段也只有 600 秒且绑定特定 recipe。按已完成 Colab V2 的成本预测，本次全量 V4 超过该限制，因此使用已授权 ROG fallback，没有启动明知超限的 Colab 任务，也没有接管现有 runtime。另存的 Kaggle 1800 秒只读 readiness 是 **V4 完成后的补充探测**：三账户均 401/UNAUTHENTICATED；它不能倒写成 V4 启动前的证据。

## 2. 全部 28 个方法

下表使用同一 V4 holdout；损失越低越好。固定头零化/冻结是训练分布外诊断，巨大误差不能被解释成巨大能力增益。

| 方法 | ID MSE | ID 动作成本 | Shift MSE | Shift 动作成本 |
|---|---:|---:|---:|---:|
| bounded_compact | 0.623344 | 0.77946 | 0.859466 | 0.986066 |
| bounded_ema64 | 0.547766 | 0.719688 | 1.0413 | 1.02523 |
| bounded_lag23 | 0.579657 | 0.724327 | 0.987968 | 1.00432 |
| bounded_modes | 0.603143 | 0.762316 | 0.851212 | 0.987076 |
| bounded_modes_fixed_head_frozen | 10.2202 | 1.52746 | 10.6577 | 1.59123 |
| bounded_modes_fixed_head_swapped | 0.735586 | 0.871141 | 0.959419 | 1.08408 |
| bounded_modes_fixed_head_zero | 129.926 | 1.78717 | 131.169 | 1.78503 |
| bounded_modes_frozen | 0.683416 | 0.824025 | 0.899469 | 1.00876 |
| bounded_modes_zero | 0.683415 | 0.827079 | 0.896436 | 1.00703 |
| bounded_now | 0.659907 | 0.803438 | 0.945311 | 1.03088 |
| bounded_stem | 0.618501 | 0.767384 | 0.861115 | 0.983788 |
| bounded_stem_fixed_head_frozen | 0.930863 | 0.989571 | 1.23529 | 1.2101 |
| bounded_stem_fixed_head_swapped | 0.716214 | 0.851288 | 0.978716 | 1.09513 |
| bounded_stem_fixed_head_zero | 17.5222 | 1.70704 | 17.9208 | 1.75555 |
| bounded_stem_frozen | 0.668679 | 0.809973 | 0.889793 | 1.0105 |
| bounded_stem_zero | 0.668637 | 0.806591 | 0.898416 | 1.01893 |
| hidden_state_oracle | 0.27206 | 0.498568 | 0.282907 | 0.49362 |
| known_process_kalman | 0.516948 | 0.695554 | 0.583955 | 0.753303 |
| last_observation | 1.08776 | 0.911433 | 1.85094 | 1.25529 |
| legacy_diff | 0.585392 | 0.72164 | 104.682 | 1.11201 |
| legacy_diff_fixed_head_frozen | 187.213 | 1.57171 | 407834 | 1.69858 |
| legacy_diff_fixed_head_swapped | 0.803591 | 0.932291 | 97.7553 | 1.23927 |
| legacy_diff_fixed_head_zero | 2.59058e+09 | 2.17299 | 2.57918e+09 | 2.05489 |
| legacy_ema64 | 0.546262 | 0.716153 | 6.11248 | 1.02258 |
| legacy_stem | 0.590037 | 0.732691 | 0.885002 | 0.981169 |
| selected_bounded_modes_stateless | 0.683286 | 0.826151 | 0.900324 | 1.01032 |
| selected_bounded_stem_stateless | 0.668906 | 0.807626 | 0.8991 | 1.016 |
| zero_prior | 0.949174 | 0.949174 | 0.944911 | 0.944911 |

## 3. 全部 12 个主检验

差值定义为 comparator−bounded_modes，正值有利于新模式读出。预设实际改进 margin：MSE=.01、动作成本=.005。每门使用 18 副本精确单侧 sign test，Bonferroni α=.05/12；至少 15/18 副本超过 margin 才可能通过。p=.9 时约 90.18% 是**单门**功效，不是 12 门联合功效。

| 分布 | 对照 | 指标 | 平均差 | 超 margin 副本 | 单侧 p | 通过 |
|---|---|---|---:|---:|---:|---|
| test_id | legacy_diff | action_cost | -0.0406764 | 3/18 | 0.999344 | 否 |
| test_id | legacy_diff | mse | -0.0177516 | 4/18 | 0.996231 | 否 |
| test_id | legacy_stem | action_cost | -0.029625 | 4/18 | 0.996231 | 否 |
| test_id | legacy_stem | mse | -0.0131059 | 4/18 | 0.996231 | 否 |
| test_id | selected_bounded_modes_stateless | action_cost | 0.0638342 | 13/18 | 0.0481262 | 否 |
| test_id | selected_bounded_modes_stateless | mse | 0.0801425 | 14/18 | 0.0154419 | 否 |
| test_shift | legacy_diff | action_cost | 0.124936 | 13/18 | 0.0481262 | 否 |
| test_shift | legacy_diff | mse | 103.83 | 16/18 | 0.000656128 | 是 |
| test_shift | legacy_stem | action_cost | -0.00590714 | 7/18 | 0.881058 | 否 |
| test_shift | legacy_stem | mse | 0.0337902 | 10/18 | 0.407265 | 否 |
| test_shift | selected_bounded_modes_stateless | action_cost | 0.0232447 | 11/18 | 0.240341 | 否 |
| test_shift | selected_bounded_modes_stateless | mse | 0.0491118 | 10/18 | 0.407265 | 否 |

每个对比的完整 18 个差值保留在 `artifacts/RESULT.json`、原始 ZIP 和 `audit/REAGGREGATION_RECEIPT.json`。未丢弃副本、未重选测试种子、未裁剪预测或 MSE。统计校正仅覆盖本次 12 门，不声称覆盖整个 V2/V3/V4 研究过程的选择。

## 4. 实际数值约束与其边界

独立审计从 NPZ 的完整 F32 字节重新计算了全部 180 个被选约束头的有理数平方和，全部满足所选 B²。1,440 个候选的已记录范数也检查了内部一致性；未保存未选候选的全部系数字节，因此不能宣称独立重建了这些候选的范数。全部 234 个选中头的 SHA、profile、训练副本/hidden 索引/验证选择均核对通过。

对固定同一特征坐标，精确存储约束给出 |f(x+δ)−f(x)|≤B||δ||₂；它不证明整个递归系统的全时域误差，不约束偏置，也不保证 PRED 全域落在 [-8,8]。隐藏层没有末端 tanh，不能假定其全域范围是 [-1,1]；EMA/lag 输入是解码后的 Gaussian 观测，更不存在有限全域观测盒。此次完整 bounded_modes 测试预测均未超过 8，只是有限样本事实。

候选解通过 SVD 和单调乘子求解；若存储舍入使范数超界，按预设规则向内缩放并重算截距。修正后的 F32 头不被称为原凸问题的精确最优解。被选约束头最大存储修正次数为 1；最大训练预测存储漂移 2.53079e-06。KKT、对偶差和条件数均为普通 F64 数值诊断，不是有向舍入证明。

## 5. 成本与独立审计

| 项目 | 实际计数或成本 |
|---|---:|
| Stem forward | 916,992 |
| SVD / 候选 / 候选验证行 | 234 / 1,872 / 59,904 |
| 训练轨迹 / 训练标签 / 验证轨迹 / 测试轨迹 | 1,152 / 5,760 / 576 / 4,608 |
| 线性特征事件 | 304,128 |
| 科学进程墙钟 / CPU 秒 | 196.812713 / 195.881476 |
| 训练验证墙钟 / CPU 秒 | 55.232171 / 54.940912 |
| Holdout 墙钟 / CPU 秒 | 141.553590 / 140.928027 |
| 峰值 RSS | 88472 KiB |
| 梯度步 / HIA native 调用 | 0 / 0 |

launcher 自身计费含少量打包时间，详见 `execution/EXECUTION.json`：197.229920 秒墙钟、196.258009 秒 CPU。不是 Colab attestation，也不是整个操作系统的能耗证明。

首个草稿和最终科学源分别执行了 144 次真实机械 forward（合计 288，另有每次 2 个手工 SVD），不是训练任务种子。草稿发现 selection JSON 没有真正冷重读，在首次任务种子前修复后重新冻结；额外以实际源码 AST 抽出的重载尾部进行 5 项冷重载检查，0 forward，valid 及四类篡改拒绝均通过。该检查不是完整 production owner 恢复证明。

独立算术审计：985,820 个标量比较、4,608×28 个输出、36 panel、12 个门和 26 个执行源；0 forward，1.007528 秒墙钟/0.987189 秒 CPU。最大归一误差 4.1e-16，最大绝对误差 7.63e-06 出现在巨大量级的旧固定头干预算术。raw/bounded 和 Q24 动作错配均为 0。额外阈值诊断 0 forward，0.334108 秒墙钟/0.324898 秒 CPU。

运行中一次 h readback 连接报错被保留在 `TOOL_EVIDENCE.json`；原科学进程没有失败或重启，随后按原 job/cursor 读完。

## 6. 可解释的结论与未闭合问题

同一新分割里 legacy_diff shift MSE=104.681646，bounded_modes=.851212；同一 EMA 输入坐标的 legacy_ema64=6.112483，bounded_ema64=1.041297。后者尤其支持正则度量/范数约束降低失稳的解释。模式差分到物理 q 的变换是可逆仿射变换，没有增加信息；其度量和预算改变了估计器。不能据这组对照单独分离 λ0、约束与全部基变换各自贡献。

ID 上 bounded_modes 的 MSE=.603143、动作成本=.762316，仍弱于 legacy_stem=.590037/.732691 和 bounded_ema64=.547766/.719688。Shift 上 bounded_modes 动作成本=.987076，仍高于 zero_prior=.944911。预测误差改进未自动转换为可靠决策优势。详见 `MECHANISM_ZH.md` 的条件均值分解、动作阈值与明确条件下的 regret 上界。

这项研究只涉及两个相关合成过程分布，尚未验证新任务家族、在线 core 学习、生产 PRED/ACT 端口、HIA native 全链路、持久化 Cell owner 接管或递归改进代际验收。保留 V2/V3 负结果，没有把本次一门通过改写成通用能力或 RSI 已实现。
