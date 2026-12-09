# 主线运行时与最新研究实现的接线边界

主线锚点：494689d10dde0883f9140b9ed6c42f1c97833fac。
最新研究锚点：dd44d7bd6eb811ca3c69efed3040c65b7625bdae。
这些边界来自源码核验，不把论文、接口名称或 fake test driver 当作端到端模型。

| 主线路径 | 实际能力 | 相对于全模态 output portfolio 的边界 |
|---|---|---|
| codex-rs/hepta-neuron/src/multimodal_stem.rs | 对已有特征向量和缺失 mask 做确定性 Q24 仿射投影；有形状、数值域与身份约束 | 不负责原始文字/PCM/图片/视频的可训练 encoder |
| codex-rs/hepta-neuron/src/shared_encoder.rs | SharedEncoderDriver trait；每请求 encode 一次；immutable Arc 缓冲共享；输入输出身份和形状核验 | 主线搜索仅有 Fake/Bad 测试实现；不能据该 owner 宣称生产 Transformer 多模态 encoder 已连接 |
| codex-rs/hepta-neuron/src/continuous_time.rs | HCSN interval/dt/clock/checkpoint 约束，区分 value/grid/age 时间元数据；后端执行后 owner 才提交 | 不是数值 SDE/FBSDE solver，不能以此声称任意连续时间极限已实现 |
| codex-rs/hepta-neuron/src/population_v2.rs | Q24 多组稀疏机制、竞争/top-k、时间抑制、阈值与资格迹 | 是机制实现，不等于完整模型训练或开放世界语义能力 |
| codex-rs/hepta-neuron/src/plasticity.rs | 三因子 next-snapshot 充分统计、资格迹与调制器向参数组投影、信任域 | 不直接应用模型参数字节，不是现有新神经训练的全局优化器 |
| codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs | CPU Q24 gated dense 资格驱动，真实参数和预测计算、batch/feature driver | 接收预计算特征；不是原始四模态编码器；记录参数字节不是RSS |
| codex-rs/hepta-ndu/src/modality_portfolio.rs | MP1预算、版本、latent digest、不可动槽与动作有效性；外部给出五动作值；保留最终交付费用 | ConfigV1 参数：总351232 MACs，初值3584，最多两次refine；四decoder费用6656/69632/53248/200704，保留330240。没有自行学习或求解Bellman值，没有原生多模态神经核 |
| codex-rs/hepta-ndu/src/feedback_generation.rs | 外部值表驱动的emit/refine预算owner与交付约束 | 不能把admission/ledger当作NDU最优值求解 |
| codex-rs/hepta-ndu/src/recursive.rs | 有限时域、零噪声的标量递归 | 源码明确不是学习型FBSDE |
| codex-rs/hepta-ndu/src/covariance.rs 与 conditional_moments.rs | 条件矩、协方差回归ZΣ=B、Cholesky/SPD/残差与病态检查 | 是可复用数学算子，尚非完整latent generation control训练管线 |

## 研究线已经有的能力

不能因上述主线接线边界，就把研究线判断成只有接口或概念。Oct30 native Rust v3 已有
完整小模型 FP64 encoder/Hepta/adapter/四输出头/actor/critic 推理、PNG/WAV/GIF/文字交付、
atomic prefix journal、CAS 与新进程恢复。它是限定尺度研究模型的真实实现，不是native训练。

Dec8–9 sampled线保留实际 Hepta事件与存活输运、完整前缀状态、四媒体codec和梯度来源。
当前actor observation已采用full_public：context/shared/每个slot/所有core域/元数据，另加公开原始媒体、
mask、有位置token one-hot和length。旧summary混叠不是当前未修问题。固定生成内容仍使用token均值
encoder和有限context，最新自然GRID与次序干预已证实内容级词序缺口及局部修复效果。

最新有限求解器已有完整三步156开环动作字、1111结构历史的实际机会树，递归harmonic NDU与联合MMD²
约束、48位可部署动作概率、STOP、预算、全族下界与候选上界；也有跨输入冻结程序和概率码本头的留出
改善。第43.3逐输入lambda的证书使用已知条件目标law离线定价，覆盖该有限总体与给定头族；不能移称
仅FIT学习的未见输入控制器。

## 当前仍需闭合的工程和科学接线

1. 原始输入的有序多模态记忆与内容过程直接读取；长文本、开放词汇、长音视频、对齐和流式输入。
2. 当前proper联合生成器训练的可用更新：正式32端点全部退化。CV资格只考察估计器，不替代实际训练后确认。
3. 输入条件化策略与反馈增量分离；已有冻结根程序收益不等于新事件反馈稳定胜过强固定。
4. 从有限已知law/经验机会树迁移到未知输入与未知转移；需外部目标、动力学与critic误差证书或明确受限主张。
5. 将研究Python/原生小模型组件接入主线Rust owner/worker/预算/恢复边界，公开具体执行profile；接口存在不等于端到端连通。
6. 将逻辑credits/MAC模型与真实平台成本、逐路径硬预算和延迟相绑定；研究记录的实耗与预算合同须同义。

全仓文件校验、模块映射及原科学执行验收均有作用，但不提供一般非凸神经网络联合全局最优证明。
