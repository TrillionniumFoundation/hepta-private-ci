# Pocket4 真实父子 Checkpoint：72×2 完整 CPU 前向

## 结果

唯一正式事件成功完成了真实父模型 72 次、当前子模型 72 次完整前向。两臂重新执行相同原始 token、mask 与 marker 输入上的 encoder、PRICE scorer 和 ACT head；没有使用缓存尾部替代编码器，也没有新增拟合或参数编辑。

| 原先固定的数据角色 | 真实父模型 | 当前子模型 |
|---|---:|---:|
| raw PRICE，原 train32 | 1 / 32 | 1 / 32 |
| raw ACT，原 guard40 | 20 / 40 | 20 / 40 |

两臂在全部 72 行上的 PRICE top1 变化为 **0**，ACT top1 变化也为 **0**。共同上游的 216 项原始字节比较全部相同。这个结果关闭了“真实父子完整 producer 尚未验证”的证据缺口；本次预先固定的离散选择指标没有显示子模型改善。

这些是原先已曝光的数据：32 条 PRICE 训练数据，以及按原父 PRICE 正确性选成 20 / 20 的 40 条 ACT 保护数据。ACT 标签仍是“原父正确时 ACT=0，否则 ESCALATE=1”，没有按本次 CPU 父预测重新定义。不能把 20 / 40 解释为自然线上分布上的准确率，也不能把这些数据称为新验证集。WATCH226 和历史480均未参与本事件。

完整原始质量表被保留。后验 NLL/Brier 等诊断属于另行登记的保存数据分析，不回填本次 primary 指标。

## 真正比较了哪两个模型

- 父 candidate：`76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`。
- 父 adapter：9,572 B，SHA `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。
- 当前子 candidate：`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。
- 当前子 adapter：9,988 B，SHA `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。
- 共同 base model SHA：`9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`。

父使用 `TradingDecisionCell`，恢复四个真实、非零的 F32 scorer LoRA 因子，ACT 保留原 base。子使用 `ResidentDecisionCell`，恢复当前六个 F32 因子。没有构造零 adapter 代理父，也没有合并 LoRA 后替换原算序。

两臂各建立一份新的完整 base 对象，严格恢复各自参数；父臂结束后移除 hook、释放对象并核 weak reference，才加载子臂。两臂均完成首尾参数原字和冻结 base 检查。没有调用 constructor 中心与本次恢复的真实父权重不一致的 `norm_report` 来声称真实父差量。

这一父子变化同时涉及 scorer 与 ACT；不能将任何差异单独归因于 ACT。共同上游字节相同验证了本次数值对照的共同输入路径，不证明编码器已学会行情含义，也不排除尚未测试的输入机制缺陷。

## 数值与数据流程

本次复用已成功六前向事件建立的 ROG CPU 环境：Python 3.14.4、Torch 2.15.0+cpu、NumPy 2.3.5，32 个固定 wheel overlay、34 份已绑定 METADATA、FP32、未合并 LoRA。实际 intra-op=2、interop=1；interop 只设置一次。每臂数值 profile 前后原字一致。

这个新 CPU epoch 不声称重现旧 Pocket ROCm 的逐字语义。原 552 行尾部实验的 CPU 边界失败与 264 / 552 NOOP 失败继续保留；它们没有被本次成功重分类。先前两次 Pocket 准入失败与 Colab/Kaggle 正式计划拒绝也保持各自原状态。

每次完整前向保存九个通道：scorer1 输入、scorer3 输入、ACT 输入、ACT2 输入、PRICE logits、ACT logits、raw PRICE softmax、encoder CLS/markers，以及 pre-LayerNorm markers。共有 **1,296 份 F32 原始文件、13,430,016 B**。

全部 144 次返回、观察和有限性检查完成后，先封存 raw manifest。科学流程核全量原字，控制器又独立核全量 1,296 文件并 fsync，才打开专用标签文件。账本记录：评价阶段首次读取标签 1 次，事件末尾完整性 postcheck 再读取 1 次。原候选 manifest 和历史研究曾暴露相关信息，故这不是盲研究。

共同上游比较为 72 行 × 3 通道：encoder CLS/markers、pre-LayerNorm markers、scorer1 输入，共 **216 / 216 原字相同**。

## 实际成本与一次性执行身份

科学 H job：`1a29df5416b-d253-aa5e`；唯一 key：`wsp0b80-pocket72-parent-child-cpu-v1`。

最终协议 73,679 B，SHA `ebf1d5fc7f8aded37e1e4acde5f571676eb622637156314421813e41f6ff0282`。控制器 source SHA `e46bc5c50f6c1ff23a7cbcd73a4a2b6371257bc6032dcdc28b9c2a10574edeac`。ROOT 与独立 HIA 静态审阅都在执行前完成；最终冻结只机械更新状态和审阅身份。

| 成本范围 | CPU 秒 | 墙钟秒 |
|---|---:|---:|
| 独立输入运输 stage | 0.054575911 | 0.062371255 |
| 父臂，至最终 profile | 171.554369394 | 91.480602723 |
| 子臂，至最终 profile | 167.863047432 | 87.048614227 |
| 完整科学事件，最终 fsync 后 | 342.301082107 | 182.450742980 |

父子子项不含全部事件准备、封存和终末成本；总量以最后一行为准。实际峰值 RSS 为 2,435,016 KiB。拥有的 cgroup CPU 增量为 342.422934 秒，memory.events 的 `max/oom/oom_kill` 计数增量均为 0。完整 2,604 B stdout 和 0 B stderr 已保存，H 原终态为 durable exit0，无取消、超时或日志截断。

范围固定为 144 完整模型调用、144 附加 raw softmax、144 观察完成、每臂 72 次 encoder/scorer/ACT。优化器步数、参数编辑、预热和重试均为 0。

执行保持原限制：CPU soft/hard 900/901 秒，Python alarm 600 秒，H 630 秒；实际 2 CPU quota 与 6 GiB MemoryMax，进程 AS 8 GiB。磁盘、live headroom 与 CPU admission 均按冻结合同检查。写前科学输出帽、终末 ZIP/缓存总量验收、RSS 观测分别记录，不能把验收条件称为预先保留的全部物理容量。

## 保存结果的独立核验

原科学 ZIP 为 **15,727,787 B**，SHA：

`d83cad05d3bdccc3db38005aaf308d445e0b9c72988e1e8afa47ed3529ac1e35`

独立保存数据核验完成 1,741 个 ZIP 成员 CRC、1,740 个 manifest 成员完整 SHA、所有 raw 文件轴与长度，并从保存 F32 logits 和原标签独立重算 top1。全部与原 primary 一致。该核验 CPU 0.332509760 秒、墙钟 0.298402607 秒，0 模型调用。

原 ZIP 另经一次无损 XZ 运输压缩与回解全字比较，得到 6,133,620 B，SHA `212d89adb61ab7d3cc8dac9bbeb9ef02abcc4deca796bbb2fbe2c80c7b777541`。固定版本分块传输的一次 SSH 会话容量拒绝已保存；恢复只读取同一不可变文件版本，没有重派科学事件。

公开交付保留执行源、冻结协议、审阅、汇总与 SHA 索引。完整输入、非零父子 adapter、标签和密集激活只在私有复现包中。公开 base 与依赖沿固定 revision/hash 取得；不把 643 MB 基座重复放入 Git。

## 本结果的适用范围

本事件是实际 Checkpoint 的完整父子基线核验，没有生成新的 WSP 编辑候选，不能据此比较某个新编辑算法与 BP 的训练效果。raw PRICE/ACT 不等于 V3 校准栈、v2 研究门、生产交易策略或经济 NDU。当前取得的结论是：在这 72 个原始、已曝光输入及本 CPU producer 下，真实父子离散决策完全相同。
