# 冻结 48 维字段的新数据验证：两候选均拒绝

## 结论与证据边界

本次严格消费先前 TRAIN 已准入的两个 F32 字段，未做 LP、BP、梯度下降、校准或候选选择。源冻结于 `93a45fc0561cd4c958dfc37cf56e2a69123aa64d`，字段冻结于 `0a388cfbdf00ccbcd9adc0450d42b63611de8180`；正式运行只有一次。

**机械核验通过，理想 posterior 数值门通过，两个有限任务门及 combined 门均失败。** HCSN+q 在高切换率族相对 parent 回退 4.6875 个百分点，EWMA+q 回退 3.125 个百分点，都超过预注册的最多 2 个百分点回退。静态收益不能覆盖这一失败；不采用任何新字段，不更改冻结阈值，不用失败后选定的消融替换主候选。

前一轮的结论仍成立：增加完整 joint posterior 后，两模型可在原 354 条 TRAIN 约束、原预算 4 内完成固定修复。本轮否定的是这两个具体冻结字段在新观察数据上的全族预算通过，并未推翻 TRAIN 算术证明，也没有证明此任务族无法解决。

## 冻结样本、字段和度量

六族仍是 R2 的已知生成机制，每族 128 个独立 seed 镜像对、256 episode，共 768 对和 1536 episode。新 seed 为 `67010000+100000*g+j`，g=0…5、j=0…127，按正镜像、负镜像执行。统计独立单位是 seed 对，不能把镜像当作独立样本。本轮是已知任务族的新数据验证，不是新任务族发现。

两候选单独要求两个 static 族各至少 +5 pp，另四族各至少 −2 pp；所有族权重 1/6，但均值不覆盖单族失败。固定父模型、F32 字段、24 维原特征、24 列 q、RMS、阈值均不变。模型只接收观察向量，不接收族名、seed、标签、长度或真实过程参数。

输入 NPZ 为 `POSTERIOR_FIELDS_V1.npz`，SHA256 为 `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade`。HCSN 候选数组 SHA 为 `d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd`；EWMA 为 `0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7`。运行前后来源与字段完全相同。

## 每族任务结果

准确率以 % 表示，变化以百分点表示。repair/regression 为相对同族、同历史的对应 parent 的 episode 计数；每族分母 256，统计区间仍以 128 对计算。

| 场景 | H parent → candidate | H 变化 pp | H 修复/回退 | E parent → candidate | E 变化 pp | E 修复/回退 |
|---|---:|---:|---:|---:|---:|---:|
| static_iid | 79.6875 → 88.28125 | +8.59375 | 22/0 | 79.6875 → 88.28125 | +8.59375 | 22/0 |
| markov_iid | 82.8125 → 82.03125 | -0.78125 | 4/6 | 82.8125 → 82.03125 | -0.78125 | 4/6 |
| forced_iid | 92.1875 → 91.40625 | -0.78125 | 0/2 | 92.96875 → 92.96875 | 0 | 2/2 |
| static_long_shift | 67.96875 → 90.625 | +22.65625 | 64/6 | 72.65625 → 89.84375 | +17.1875 | 50/6 |
| markov_high_hazard | 76.5625 → 71.875 | -4.6875 | 4/16 | 76.5625 → 73.4375 | -3.125 | 4/12 |
| double_switch | 92.1875 → 92.1875 | 0 | 0/0 | 92.1875 → 92.1875 | 0 | 0/0 |

HCSN 的等族平均变化为 +4.16667 pp，EWMA 为 +3.64583 pp；两者都不改变高切换率拒绝。HCSN 高切换率有 4 个修复、16 个回退；EWMA 有 4 个修复、12 个回退。其余五族各自的预注册有限门通过。

原 parent 的分类与各自 frozen fast 基线一致，不能由此声称两者分数逐位一致。HCSN 与 EWMA 在两个动态族和一个静态族上准确率相同，也不能据此假定逐例预测完全相同。

## 强基线与其他解析/统计基线

列顺序与上表一致，所有数值都是本轮固定新数据上的准确率 %。原 fast 基线准确率见 parent 列。

| 方法 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| unknown_bayes | 92.96875 | 85.15625 | 93.75 | 95.3125 | 73.4375 | 97.65625 |
| known_process_bayes | 100 | 82.8125 | 100 | 98.82813 | 76.5625 | 100 |
| clock_gate | 95.3125 | 84.375 | 92.1875 | 92.96875 | 66.40625 | 90.625 |
| hcsn_slow | 100 | 66.40625 | 59.375 | 92.96875 | 61.71875 | 68.75 |
| ewma_slow | 100 | 65.625 | 46.875 | 92.96875 | 60.15625 | 65.625 |
| hcsn_equal | 92.1875 | 82.8125 | 86.71875 | 85.15625 | 76.5625 | 89.84375 |
| last | 63.28125 | 80.46875 | 76.5625 | 61.71875 | 76.5625 | 80.46875 |
| majority | 100 | 55.46875 | 0 | 98.82813 | 60.15625 | 54.29688 |
| uniform | 50 | 50 | 50 | 50 | 50 | 50 |

两候选在六族均未超过 unknown_bayes；EWMA 在 high-hazard 与其打平，其他比较均低于它。此处没有 HCSN 独有性能优势的证据。known_process_bayes 使用真实 p/h/确定切换规则，是信息更强的过程先验对照，并不知道实现的潜在路径或噪声。有限样本中某方法偶尔超过 oracle 的点估计不构成总体优越性。

`hcsn_equal` 沿用原 `sum(margins)/3`，含一个零专家；它不被重新命名为“两细胞数值平均”。完整的每基线零分数、配对差值、repair/regression、bootstrap 和 Hoeffding 区间保存在原始 RESULTS.json 中。

## 冻结字段的状态消融

各消融复用原字段、原观察和同一 q；清空 H/E 状态后沿冻结合同真实执行零 query。reset_belief 将 q 替为合法均匀先验，而非零向量。这里报告干预后的正确率，不将离分布的状态清除当成另一套重新优化的模型。

| 固定字段 / 干预 | static_iid | markov_iid | forced_iid | static_long_shift | markov_high_hazard | double_switch |
|---|---:|---:|---:|---:|---:|---:|
| hcsn_posterior | 88.28125 | 82.03125 | 91.40625 | 90.625 | 71.875 | 92.1875 |
| hcsn_posterior_erase_fast | 71.875 | 23.4375 | 25.78125 | 89.0625 | 26.5625 | 28.125 |
| hcsn_posterior_erase_slow | 89.0625 | 81.25 | 91.40625 | 91.40625 | 73.4375 | 92.1875 |
| hcsn_posterior_erase_both | 90.625 | 26.5625 | 1.5625 | 90.625 | 32.03125 | 12.5 |
| hcsn_posterior_reset_belief | 75.78125 | 83.59375 | 92.1875 | 66.40625 | 75 | 92.1875 |
| hcsn_posterior_erase_both_reset_belief | 50 | 50 | 50 | 50 | 50 | 50 |
| ewma_posterior | 88.28125 | 82.03125 | 92.96875 | 89.84375 | 73.4375 | 92.1875 |
| ewma_posterior_erase_fast | 77.34375 | 23.4375 | 35.15625 | 89.84375 | 29.6875 | 27.34375 |
| ewma_posterior_erase_slow | 89.0625 | 82.03125 | 92.1875 | 90.625 | 73.4375 | 92.1875 |
| ewma_posterior_erase_both | 92.1875 | 25.78125 | 0.78125 | 90.625 | 34.375 | 9.375 |
| ewma_posterior_reset_belief | 78.125 | 83.59375 | 93.75 | 68.75 | 75.78125 | 92.1875 |
| ewma_posterior_erase_both_reset_belief | 50 | 50 | 50 | 50 | 50 | 50 |

清空 fast 使动态族明显恶化，说明当前预测因果依赖保留的快状态。只保留候选的 q 读出，即 erase_both，静态表现较高、动态表现很差；这不是 unknown_bayes 的 b 读出，而是已学习的另一组 q 系数，不能将两者混淆。reset_belief 消除了大部分静态收益，但高切换率准确率回升；该回升是诊断，未被用于替换冻结主候选。全清得到常数决策，平衡镜像准确率均为 50%。

这些干预可以定位固定读出的机制依赖；它们不证明某状态在任意未来模型中必须保留，也不单凭平均准确率指出具体回退行的原因。逐例交集分析将单独标记为结果可见后的记录分析。

## 数值独审与统计解释

独立 checker 的 execution_id 为 `ed1a90b1-e9f7-40e8-ae85-7f1946b60e55`。它验证来源、1536 条既有记录的确定性重建、F32 字段消费、全部配对统计、冷进程消费和调用数；不再调用原核心或 LP。

- 机械检查：通过。
- 最大 q 与精确整数参考的误差上界：1.9027058504279563e-15，小于冻结 1e−12 门。
- 最大 F64 存储行/F32 字段读出误差上界：7.931367091695023e-15。
- ideal-q 主候选决策无法认证行：HCSN 0，EWMA 0。
- 精确 bank 与浮点 b 的决策差异：0。
- 两候选 finite_panel_budget_pass：false；ideal_q_decision_stability_pass：true；combined_finite_panel_and_numeric_pass：false。

因此已观测到的任务回退不能用 q 舍入或当前读出浮点误差解释。证明保留旧 H/E 为实际存储行；它不包围整个核心状态生成误差，也不覆盖任意未来轨迹。

本轮 128 个独立对的单比较 Hoeffding 半径约 24.0081 pp；12 个主比较同时界半径约 31.0589 pp。bootstrap 仅作为描述性区间，零变化时退化为 [0,0] 也不代表总体风险确定为零。该样本规模没有给出总体 2 pp 非劣性保证。有限门的失败按冻结规则报告，不声称已证明总体显著劣化。

bank 假设是 12 个 HMM 的固定混合，p=(.6,.75,.9)、h=(0,.02,.1,.3)。只有在这个完整声明律正确、预测当前 z 时，sign(b) 才是同一历史信息下的 Bayes 决策，风险差为 E[|b|·1{{d≠sign(b)}}]。本轮六生成族包含网格外参数和确定切换，因此报告的 bank-model disagreement penalty 只是模型内诊断，不是实际生成律的真实超额风险。

## 全部成本与运行身份

实际主程序 execution_id 为 `d6dba7cb-66e1-4306-81a6-1ceac0d58249`，包装器为 `9eb83f32-786c-4adf-be1f-1c0b713b4655`，UTC 来源记录为 2026-12-31T09:48:23。唯一 HeptaRuntime ROG 请求为 `hcsn-posterior-validation-93a45fc0-20261231-rog-v1`，durable job 为 `1a2cb8022c7-13a23-3233`。其终态 succeeded、exit 0、输出完整且持久。进程成功只表示执行完整，不表示科学任务门通过。

优先执行了 Colab 新 plan 和 Kaggle fresh evaluate。Colab 一个槽位库存计数冲突，另一槽位虽曾报告 ready，但 plan 因 ACCOUNT_OR_REQUEST_BUSY 拒绝；Kaggle 三个已配置槽位均 401。云端科学提交和分配均为 0，之后仅进行这个获授权的 ROG 回退，未重派或重跑。去账户身份的证据见 VALIDATION_EXECUTION.json；对两包的本次 provider 账户标识及 home/workspace 绝对路径扫描未发现匹配。

运行环境：Python 3.14.4、NumPy 2.3.5、x86_64 little-endian，使用已安装的匹配 NumPy。外监督 420 秒；主程序与顺序 cold 共享 240 秒，checker 120 秒，总科学上限 360 秒；1 CPU。包装器软 AS 64 MiB、单个顺序 worker 960 MiB。应用进程 RSS 上界实测 98,795,520 bytes；该声明不包含共享 provider 服务。

| 项目 | 实际计数/时间 |
|---|---:|
| 主面板 Stem.step | 251904 |
| 冷消费 Stem.step | 130 |
| 总 Stem.step/core 调用 | 252034 |
| 主+冷浮点 bank 更新 | 122944 |
| 主+冷浮点 hypothesis 更新 | 1475328 |
| 独立精确参考 bank/hypothesis 更新 | 122880 / 1474560 |
| 新面板输入 episode / 独立 seed 对 | 1536 / 768 |
| 主程序 | 51.051761 s |
| checker | 31.991187 s |
| 包装器顺序科学进程合计 | 84.524925 s |
| 外部准备+运行 | 84.920244 s |
| LP / 优化器 / 校准 / 字段选择 | 0 / 0 / 0 / false |

主程序内核心计时 41.080997 s、bank 2.735083 s，均包含在完整 observe 46.785035 s 内，不能相加重复计费。终端/24 特征 1.785814 s、q 提取 0.045025 s、字段与消融读出 0.497803 s。它们是同一个共享面板的测量，不是独立 HCSN/EWMA 的公平速度比。Stem.step 计数也不自动等于 ClosedHX 金融解析原语次数。

每个 2×48 F32 字段 384 bytes；四个字段数组总 1536 bytes，原 NPZ 2606 bytes。新增 q 每历史 24 个 F64 为 192 bytes，bank 还需保存 log 状态、诊断数组、常数及临时对象；不能把额外过滤和存储视为免费。逐例压缩记录 1,368,494 bytes，完整结果 490,087 bytes。

## 原样归档与复现

原始科学包 [POSTERIOR_VALIDATION_V1.zip](results/POSTERIOR_VALIDATION_V1.zip) 为 1,566,730 bytes，SHA256：

`72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c`

原始准备包 [POSTERIOR_VALIDATION_PREPARATION_V1.zip](results/POSTERIOR_VALIDATION_PREPARATION_V1.zip) 为 79,409 bytes，SHA256：

`2973cdcdd0deac0cf98124a44bb0232b71b315a43294e08dba16c34d0edca378`

两包已经发布在 `c5623ed32d7597f9e06e07064596ab5c579cc114` 并逐字节回读一致。原科学包保留实际来源、字段、完整观察/潜在真值、分数、全部比较、冷消费、计数日志和独审；准备包保留实际运输 runner 与日志。摘要仅便于阅读，不能代替原始结果。

恢复包内 sources/ 的相对路径、原字段和其固定依赖后，原始受限入口是：

```sh
python -B -m tools.hcsn.posterior_validation_20261230_r4.execute \
  --source-commit 93a45fc0561cd4c958dfc37cf56e2a69123aa64d \
  --fields tools/hcsn/task_margin_edit_20261230_r3/results/POSTERIOR_FIELDS_V1.npz \
  --output-directory NEW_VALIDATION_DIRECTORY
```

该命令完整重跑固定面板，需新执行身份和同等外监督；本报告没有再次执行它。复核既有算术可用原 verify.py，但它会重放参考过滤并须另记成本。本轮之后的错误归因只读取已有记录，不追加任何前向、过滤或优化。完整模型优势、多模态能力和独立数据保护仍是未闭合问题。
