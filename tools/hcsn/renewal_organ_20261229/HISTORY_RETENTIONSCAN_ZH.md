# 权重编辑的保留代价、真实输入与控制证据

从已验证的 37,136 个不同对象接续，本轮用 10 个数值对象和 7 个报告做交叉检查。计入前按 Git 身份去重，净增和余量由同包 gaps JSON 给出。全部在 CPU 上复算，只读取数值和许可的实验字段。

## 为什么总体变好仍不够

[早期连续编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d4c70313ee605140d32f64e1b2db2d4f4776d58/qualification/hcsn_sustained_20261128/beta_sequential/device/kaggle_result.json) 的 R9972 有四轮执行。每个方法的两次留出汇总完全相同，只计两个不同结果。原报告将现任务、过去任务、保护组分别按 12、24、72 个样本计分。本次从父版与子版分别读取损失，重算编辑后减父版的差。

| 上游方法 | 当前 NLL 差 | 过去 NLL 差 | 保护组 NLL 差 | 三组逐项等权差 | 原资格门 |
|---|---:|---:|---:|---:|---|
| beta | −0.041840 | −0.071494 | +0.007024 | −0.015854 | 未通过 |
| bp | −0.026663 | −0.064302 | +0.005093 | −0.013856 | 未通过 |

若把保护组每个样本的代价调为其他样本的 $\lambda$ 倍，则加权目标的符号由 $12\Delta_c+24\Delta_p+72\lambda\Delta_h$ 决定。两条曲线分别在 4.38575 和 5.08076 翻转。这个阈值是本轮的敏感性分析，不能当作用户给出的代价偏好。三组比较只针对列出的子集。两方法在保护组的 NLL 都退化，尽管 bp 的保护组最高分类准确率上升约 2.78 个百分点。若要承诺受保护能力不退化，单看总体均值或最高分类都不充分。上游方法名 beta 与本次跨任务概率读出中的 Beta 先验不代表相同算法。

[另一组状态干预](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_owner_wideplus_20261228/CONTRAST.json) 的 R14211 保留 8 行成对差异。重新按列计数，在 reset 段中，时序、门槛、资格、激活四列全变，预测和误差两列全同。在 held 段中，这四列全同，预测却在 8 行全变，误差只有 1 行变化。应保留分阶段的输出与损失两种回执，这个小样本不足以证明提升。

## 外部数据从哪里来

- [AudioMNIST 固定版本](https://github.com/soerenab/AudioMNIST/tree/630d7dab4c040882834de6fa21baf9a60372accd) 对应[研究中的来源记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/data/audiomnist_6x16_v1/SOURCE.json)。P2741 的校准特征包与来源摘要和长度一致，实际读取 480×6×16 个有限浮点特征。P2744 的三组 128×32 索引均覆盖 480 行。这里只验证已公开的输入路径和数值结构，没有训练模型或查看另外两组留出标签。来源记录已披露过往实验使用历史，不能宣称未来实验拥有全新外部留出。
- [电流与事件基准](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4333c8cd0116a37078bfadeaab858a883c614ffc/qualification/hcsn_query_intervention_20261127/input) 中，三组各有 19,000 个时刻，13、9、7 次观测重复，布尔事件计数分别为 3,862、4,251、1,796。A 和 B 的驱动电流数组完全相同，不能当作两个独立输入波形。这里只核对数值文件与重复结构，未产生新的预测成绩。

## 结构对照和证据边界

[移动边界研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_moving_boundary_20261218/results/learning_v1) 的三个输入张量和 R14050 相连。用每个种子的 256 个合成真实风险及四种方法的已保存概率，重算期望交叉熵和均方根误差，均在 $10^{-12}$ 内匹配原报告。完整多边形比逻辑特征读出的 NLL 依次少 0.00000628、0.00010362、0.00006199。与冻结边界的差距更大。这个人工任务不构成跨模态迁移证据。

P1805 里 12 对直接和分段计算的最大差约为 $4.58\times10^{-13}$。P2785 的两个固定参数轨迹各有 8,001 点，同一变量的峰谷跨度分别为 0.06234 和 4.34417，只能说明这两次轨迹不同。R12077 的资格通过时并未执行训练、线性规划或数据工厂。R17384 计数直方图合计 20,000，报告同时注明未使用原生执行者。R17571 是计时方案，只有预热和重复次数等配置，不能当成完成的性能测试。

~~~sh
python3 -I -B history_retentionscan_index.py ledger.jsonl history_batches_9366.json --output hold_map.json --inventory hold_gaps.json
OPENBLAS_NUM_THREADS=1 python3 -I -B history_retentionscan.py hold_map.json cache > hold_result.json
~~~
