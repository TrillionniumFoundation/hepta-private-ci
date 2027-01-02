# v2 真实训练读回：完整执行，四臂零接受

v2 实际完成一次有界科学运行，四臂各六候选都被 train 语音保留门拒绝，接受更新数为 0。程序功能完成、计费与回滚完整，最终质量门失败。这是 `COMPLETED_NO_ACCEPTABLE_UPDATE`，不能改写成环境失败、未计算或质量通过。后续独立 [v3](step_window_v3/ACTUAL_READOUT_ZH.md) 取得八次受约束更新，仍保留这里的全部负结果。

## 来源与最终质量

唯一执行源 freeze：`fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`，34 源、217,834 字节。科学计时 35.04792034700222 秒；外层监督计时见 [RUNTIME_EXECUTION_ZH.md](RUNTIME_EXECUTION_ZH.md)。

原 RESULT 为 349,880 字节，SHA-256 为 `15c2e3ecd21d1c13442f440e083890e2a610fb7dc15158addef2abbcef8750f4`。共同 U 统一按 beta=0.1 读出，mean 臂训练目标使用 beta=0。每臂接受 0 / 试探 6，最终参数及 buffer 身份保持初态。

| 臂 | 初态及最终 validation U | 初态及最终 test U | U 增益 | B8 预测 / 模型反向 | dense MAC |
|---|---:|---:|---:|---:|---:|
| original_mean | -0.2776546185708927 | -0.2774385248483704 | 0 | 192 / 16 | 951,189,504 |
| original_ndu | -0.2776546185708927 | -0.2774385248483704 | 0 | 192 / 16 | 951,189,504 |
| structured_mean | -0.2776546185708927 | -0.2774385248483704 | 0 | 192 / 16 | 1,023,541,248 |
| structured_ndu | -0.2776546185708927 | -0.2774385248483704 | 0 | 192 / 16 | 1,023,541,248 |

配对 NDU−mean 的最终共同 U 差为 0，原因是全部回滚，不代表两个已更新目标的效果相同。四臂共同的初态及最终损失如下：

| split | image MSE | speech valid-PCM MSE | speech 零输出基线 MSE |
|---|---:|---:|---:|
| train | 0.06759919142374103 | 0.004946989110510143 | 0.004929705529560645 |
| validation | 0.06570287178602266 | 0.00037239308774690354 | 0.00030650454992974256 |
| test | 0.06533002390810382 | 0.00023034214739253136 | 0.0001626565077991375 |

语音各 split 均未胜过零输出基线。保留初态不等于达到最终简单基线；四臂最终质量门为 false。

## 实际拒绝与费用

每臂计算并重放一次完整同代 128 原子 train law 梯度，再尝试六个固定步长。24 个候选全部导致 train 语音 MSE 越过冻结保留门，其中 10 个候选的整体目标增益已通过。没有放宽阈值、强制凑满成功更新或返还失败成本。各臂最小已试 eta=2^-11 的差值如下；MSE 为候选减 current，F 为对应臂的训练目标：

| 臂 | image MSE 差 | speech MSE 差 | F 增益 |
|---|---:|---:|---:|
| original_mean | -8.31519161200861e-5 | 5.668706571485688e-6 | 4.0158781417165557e-5 |
| original_ndu | -8.31517817195121e-5 | 5.669085078078943e-6 | 4.044054546359366e-5 |
| structured_mean | -1.060065283157996e-4 | 9.77728398267319e-6 | 5.055894316224885e-5 |
| structured_ndu | -1.0600836773112798e-4 | 9.777867959624188e-6 | 5.0934374797528825e-5 |

候选 development-validation 前向为 0，因为所有候选在 train 门处结束。本次没有实际走过候选 validation 接受或拒绝分支；正常初末评价仍执行，test 在各臂优化结束后读出。

全部已发生费用为 768 次 B8 预测、64 次模型反向、3,949,461,504 dense MAC、565,248 block events、119,930,880 output bytes、67 次标量根和 8 次标量反向。dense MAC 是已定义算术账，不代表完整物理成本。

## 原件和独立读回

[ACTUAL_PUBLIC_EVIDENCE.zip](ACTUAL_PUBLIC_EVIDENCE.zip) 为 442,295 字节，SHA-256 为 `70cc07a408bd5b760c6c31dee83230165d820945a951dc99556b720076231a73`。[PUBLIC_EVIDENCE_MANIFEST.json](PUBLIC_EVIDENCE_MANIFEST.json) 给出 archive 和逐成员身份。31 个成员中 30 个为逐字科学原件，另一个是明确标识的 `ENVIRONMENT.PUBLIC.json` 投影。含私有路径的原环境留私有区并以原 hash 绑定；投影不冒称原件。私有 PT 和原始媒体不入包。先依 README 解包到本地 actual/，该本地目录不作为已发布 Git 原件路径。

[ACTUAL_READBACK.json](ACTUAL_READBACK.json) 的 59 项检查与 [ACTUAL_EVENT_CHECK.json](ACTUAL_EVENT_CHECK.json) 的 89 项检查覆盖 4 ARM、16 EVALUATION、24 次 trial decision、24 次回滚、34 源和 14 输入前后身份，以及两段合计 1,837 条事件。最大事件行 6,026 字节，没有 retention 错误。完整试探与费用在原记录中保存；读回和事件检查不增加科学样本，也不构成私有 tensor 审计。

## 下一步的限定依据

[ACTUAL_DIRECTION_AND_DATA_DIAGNOSTICS.json](ACTUAL_DIRECTION_AND_DATA_DIAGNOSTICS.json) 由已公开实际记录计算。两条 mean 方向在零步长处的 train 语音 MSE 导数为 -0.09114542037795616 / -0.09528407121416516，但已试最小步长仍使损失上升，支持检验更小步窗。有限点二阶余项不是未试区间的曲率上界，也不保证 validation 改善。train 语音零输出均方基线约为 validation 的 16.08 倍、test 的 30.31 倍，表明固定面板幅值分布不同，不能把它当成所有负结果的唯一原因。

独立 v3 改为每臂最多两次更新、九个 eta=2^(-12-j), j=0..8 候选，保留原权重起点、数据、逐模态门和资源帽。它是新步长实验，不接续本轮权重，不能把两轮差异当作严格单因素因果对照。v3 的 NDU 相对 mean 增量仍不利、最终基线仍失败，详见 [v3 实际结果](step_window_v3/ACTUAL_READOUT_ZH.md)。
