# 已发表研究与当前任务边界

日期：2026-12-19。本表核对正式论文及其官方摘要/公开正文；只用于明确设计起点与待验证的新贡献，不把其他模型的性能数值移植为 Hepta 结果。

| 已发表来源 | 与本问题直接相关的内容 | Hepta 还需建立的区别 |
|---|---|---|
| Merton (1971), Journal of Economic Theory | 在规定回报与财富动态下，用动态规划决定消费与组合 | 生成输出、失败、资源消耗和不可逆交付的实际动态；不能直接照搬可交易财富公式 |
| Duffie–Epstein (1992), Econometrica | 连续时间递归效用及相应条件性质 | 固定任务偏好、数值解、随机生成反馈及实际执行的一致语义 |
| Flow Matching (ICLR 2023) | 用条件向量场回归训练连续生成流 | 任务 NDU、输出完整性、分配/停止/修订策略与其误差 |
| Transfusion (ICLR 2025) | 在一个 Transformer 中联合文本 next-token 与图像 diffusion 训练 | 音频、视频、跨模态关系和动态资源控制 |
| OmniFlow (CVPR 2025) | 文本、图像、音频的联合 rectified-flow 建模与模块化专家初始化 | 不能将“联合 forward process”本身宣称为新贡献；视频和 NDU 仍需独立实现与验证 |
| Value Gradient Guidance for Flow Matching Alignment (NeurIPS 2025) | 用最优控制/值梯度组织 flow matching 的对齐 | 应对比其值函数、代价与控制结构，证明联合任务、约束和递归偏好带来的增量 |
| Flow-GRPO (NeurIPS 2025) | 将 flow matching 接入在线策略梯度；其 ODE-to-SDE 构造保留所声明边缘 | 初始随机噪声不自动等于每一步 Brownian 噪声；需使用与实际生成器一致的 law |
| Reconstruction Alignment (ICLR 2026) | 用视觉理解 embedding 条件化图像重建，连接理解与生成 | 支持“理解特征用于生成”的路径，但不是 Hepta 四模态最优控制或端到端质量的证明 |

## 当前实际输入与输出

已审阅的 encoder producer 对文本、32×32 RGB、16 kHz 单声道 PCM、四帧 RGB 视频分别调用对应 processor 和真实模型 tower，产生四个 768 维归一化向量。保留的 bank 绑定 64 次历史 forward。本轮 S32/纯监督训练复用该固定 bank，未再执行 encoder，也未更新 foundation encoder 权重。源码和记录的字节绑定，不等于独立认证整个外部数据来源。

当前自然实验是**受损四模态输入的重建**：文本替换部分字符、图像中央区域置灰、音频中间片段清零、视频中间帧置灰。它尚未测试从任意模态子集生成任意目标模态子集。当前全部输入 mask 为 1，实验树也把这个 mask 当作请求输出；一般 any-to-any 实现必须分离 `input_presence_mask` 与 `requested_output_mask`。

四个 adapter 把每模态 768 维压到 4 维，再拼成 16 维公共状态。四个输出 head 与 flow/policy 共 827,123 个可训练 F32 参数。文本 head 给出 64×257 个位置 logits，数值 head 生成小尺寸 RGB、1秒 PCM 和四帧视频。固定缓存下线性 head 的含偏置特征秩至多 17；增加 head 步数不能恢复被初态压缩永久丢失的条件信息。

质量函数是文本 byte 编辑距离和图像/音频/视频的归一化 MSE，再按 `sum(q)/8 + min(q)/2` 聚合。没有独立语义正确性、实体一致性或声画同步指标。该函数可用于有界数值实验，但高分、有效 UTF-8 或成功序列化均不足以证明自然语言/媒体理解与生成能力。

费用 `fee(depth)` 取 `10/64,15/64,19/64`，是固定逻辑模型。真实训练、缓存、模型复制、checkpoint 哈希、推理、序列化及父进程开销另在计数和资源记录中保留，尚未统一换算进训练加推理的净效用。现有结果因此不能宣称已解实际端到端成本最优问题。

## 可主张的新研究方向

较有价值的方向是：在固定任务语义及可执行生成律下，把状态充分性、跨模态互补、生成失败、完成约束、真实资源与全局递归效用放进同一个可校准控制问题，并通过可复现的同任务/同资源对照验证增量。小型精确 solver 与类型化执行 owner 提供可检查的参照；已有生成模型、基础优化和控制理论是其组成部分。

## 正式来源

- Merton: <https://doi.org/10.1016/0022-0531(71)90038-X>；作者公开正式版 <https://www.sfu.ca/~kkasa/Merton_71.pdf>。
- Duffie–Epstein: <https://doi.org/10.2307/2951600>；作者正式版 <https://people.bu.edu/lepstein/files-research/SDU1992.pdf>。
- Flow Matching: <https://openreview.net/pdf?id=PqvMRDCJT9t>。
- Transfusion: <https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html>。
- OmniFlow: <https://openaccess.thecvf.com/content/CVPR2025/papers/Li_OmniFlow_Any-to-Any_Generation_with_Multi-Modal_Rectified_Flows_CVPR_2025_paper.pdf>。
- Value Gradient Guidance: <https://proceedings.neurips.cc/paper_files/paper/2025/hash/10b7e27c8eb9571fbbd2ae6a9f8c3855-Abstract-Conference.html>。
- Flow-GRPO: <https://proceedings.neurips.cc/paper_files/paper/2025/hash/3a10c46572628d58cb44fb705f25cbbf-Abstract-Conference.html>。
- Reconstruction Alignment: <https://proceedings.iclr.cc/paper_files/paper/2026/hash/c34ddd05eb089991f06f3c5dc36836e0-Abstract-Conference.html>。
