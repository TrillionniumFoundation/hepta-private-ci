# 逐路线梯度、真实 Adam 续接和候选管线资格

九个新文件先固定于 `f746b1f8ebd576985ffcb6067c7c1da3f47a78a1`，然后执行 `CONTROLLED_TRAINING_PROTOCOL.json` 中的合成资格。**首次实际科学执行通过，没有修改冻结科学源。** 程序 wall time 为 **53.33968954199918 秒**，benchmark 行读取数为 **0**。本结果允许进入既定真实数据训练，不等于 16 次真实训练已经完成。

## 静态学习器与原真实 QVI 的链

七条固定路线、九个存储参数族、两个中心差分步长共 **126 次**比较，最大 scaled error 为 **6.058653122936091e−12**。相对此前已资格完整树中去除相应固定 controller 费用后的终端 root 值，七条路线的最大绝对差为 **1.1102230246251565e−16**。静态 actor 的两个参数块梯度均精确为零。

这检验了真实 QVI 的逐 tick held-input 梯度、两种有界 driver 的分段累加、一次 ResetDeposit 初态 VJP 和双输出 head 的 root-CE 导数；没有用通用 tanh body 替换原算子。原固定网格与连续极限理论的范围仍沿用前述设计文件，不由这些数值比较扩大。

## 第 120 步的实际保存与恢复

资格不是把 checkpoint 数字改成 120。两个代表性 arm 都从同一合成初值，分别实际执行连续 240 步，以及独立的前 120 步、NPZ 保存、重新加载、后 120 步。

| Arm | 连续 240 的 optimizer wall | 120+120 的 optimizer wall | 参数、m/v、global step、固定 bias | 完整 canonical 数值历史 |
|---|---:|---:|---|---|
| joint | 17.9621680550 秒 | 18.6713133270 秒 | 逐字相同 | 相同 |
| static_AB | 5.9804660610 秒 | 4.9783656570 秒 | 逐字相同 | 相同 |

normalizer 保存/恢复也逐字相同。wall-clock 是独立记录，没有进入 Adam 更新或比较历史，因此两种测量时间不同不影响科学状态一致性。这个结论是该冻结实现和同一执行环境下的有限资格，不是所有硬件和所有未来参数上的逐字保证。

故意只把第 120 步的 **m/v 清零、保留 global step**，再运行三步，与正确续接的最大参数差为 **0.06411306500066444**。这项负对照确认测试能够区分“重新启动优化器”和“继续同一优化器”。错误 source 身份、错误 checkpoint SHA 都被拒绝。

## 完整候选和物理输出

合成管线实际执行了 **58 个候选，其中 56 个 static**。static/greedy 使用实际 lazy 终端输出；sampled actor 使用完整 70 原子联合律。所有终端图像经过实际 PNG 编码、解码；全部原子概率、reward、conditional moment、图像及其原始 PNG 保存。

独立费用检查对每条相同终端路线比较动态与静态记账：root CE 的差应为 `0.0005*(路线长度+1)`。最大数值误差为 **1.1188966420050406e−16**。固定候选顺序下，选择规则依次使用 root CE、平均工作和 index，没有误用 mean conditional CE。包含最佳 static 的经验 union 增益在这个合成 fixture 中为 **0**，不把它描述成正效果。

这里的候选 fixture 明示使用两个经过合成续接检查的模型和其余未训练模型来检查接口完整性，**不是公平训练比较，更不是 handwriting 泛化实验**。真实研究仍需全部 16 个模型各完成 240 更新，才能进入同 seed 的 58 候选 validation 选择。

## 原始记录与派发异常

`results/training_v1/qualification.json` SHA256：

`7cb2dee8b725b1aa7e09bb6d5e5de65c993fbf9d3e221e8a150d20c9e4c2dfc4`

`controlled_training_qualification_v1.original.zip` 保存 **126 个原始文件，解压后 745,840 bytes**；压缩包为 515,111 bytes，SHA256：

`19a5534d59b88bcdb52b31c3c9eebea3a9280174998128b7c2f78d64a026b344`

封包后逐文件验证 ZIP 中内容与原始输出完全相同。原始三组 checkpoint、所有数值 history、方向比较、候选 NPZ、PNG ZIP 和完整收据均未重新生成替代。

执行前发生一次编排 runtime 被替换，检查时资格输出目录尚不存在；随后一次请求在派发前被中止。最终派发才启动实际科学程序。`execution_dispatch.json` 保留此经过；程序在物理执行前用 `exist_ok=False` 创建同一输出目录，防止同一结果被重跑覆盖。没有把派发问题算成算法失败，也没有把它隐藏成多次选择性试验。

原协议下一步是 Colab 的 16 次真实训练，每次按完整 Adam 状态拆为 120+120，单段沿用 600 秒资源上限。不得因资源上限减少更新数、重置 moment、重采 split，或提前读取 confirmation。新的 all-eight readout 研究仍是另一个独立 profile。
