# 训练与推理实施状态、编码语义及剩余缺口

本章按实际执行证据更新。完整数学模型与条件见第 2 章；有限科学资格、真实联合更新及独立 Direct 训练见第 3 章。Direct 的实际执行和完整原档独立读回均已通过；七窗口的新候选评价在完成前不计为通过。

## 1. 从原始输入到真正的初值

本轮实际 CPU28 作业已结束，normal job 为 1a2b8b0b459-49c7-7e5，exit 0、stdout/stderr 完整持久化、无 finalization error。根再次独立读取了作业终态及完整 910 字节 stdout，完整回执见 [CPU28_RECEIPT](../runtime_recovery_20261227_9325/root_actual_confirmation/CPU28_RECEIPT.json)。外部执行墙钟 240.061740185 秒；科学原档 81,179,438 字节、控制原档 12,045,570 字节分别固定 SHA。环境恢复的失败、旧路径缺失和新执行 profile 有独立记录。

完整两包已传回 ROG 并由独立 reader 核验全部成员 SHA/CRC/EOF、typed 返回和环境 lineage。processor、model_forward、pooling 的 attempted/returned/retained/recorded/durable 均为 28；实际塔调用为 language 28、vision 14、audio 7。内层计算／完整读回 216.352046172 秒、CPU 212.209771207 秒、peak RSS 5,052,404 KiB。公开观察与 raw/unit embeddings 共 56 个文件按原字节复制，无重新编码或归一化、无新目标读取。来源：[完整执行与独立读回](../cpu28_actual_20261227_9325/STATUS_ZH.md)。

实际模型为 google/embeddinggemma-2，revision f9972ac22e696a105c482202646979e33e4b5a1e，744,371,488 参数，CPU F32/eager/inference 模式；它是冻结的外部语义 encoder。七个窗口各做四模态独立编码，按 attention_mask pooling 得 768 维原始向量与其单位化向量，随后作为下游模型输入。

| 模态 | 固定处理后真正进入模型的对象 |
|---|---|
| 文字 | 最多 63 UTF-8 字节的遮损 narration，经实际 tokenizer |
| 图片 | 32×32 RGB，中央 16×16 置灰，经实际 image processor |
| 音频 | 1 秒、16 kHz、16,000 PCM16 样点，中央半秒缺失，转 F32 波形进入 audio extractor |
| 视频 | 同一秒的四帧 32×32 RGB，中间两帧缺失，真实 video processor 及帧元数据 |

这条路径实际读取像素、波形和视频帧；四路并未在此次运行中联合训练。各模态分别 forward 后再组合，不构成四路融合 encoder 已经学会共同语义的结论。七窗口来自 P17/P37 两个参与者簇，不能当成七个独立人群样本。原媒体为固定 Range 与强 ETag 身份，未对完整源视频重新校验 SHA。完整语义和源码 pin 见 [ENCODER_SEMANTICS_ZH](../runtime_recovery_20261227_9325/ENCODER_SEMANTICS_ZH.md)。

## 2. 三类训练目标要分别比较

真实联合更新优化的是固定 SSE、文字标签概率和 normalized-softmin 终端下的递归 NDU；最终另外计算真实 codec 整数质量、实际文字编辑距离、hard min 联合质量及原费用。平滑训练目标与硬评价都提高了，但所有硬文本仍未变化，最强同权重静态仍高于动态。

独立 Direct 已从相同更新前 checkpoint 出发，用自己的固定 static15 目标产生梯度；生成器 8 块实际更新，物理 drive 与 critic 冻结。真实硬 static15 CE 从 0.8158459994477358 提高到 0.8171203397496236，完整原档独立 reader 通过。两者相同更新次数不意味着同样 CPU、模型调用或 native 工作量；实际成本分别列出。来源：[Direct 实际结果](../supervised_direct_once_20261227_9325/README_ZH.md)。

新七窗口流程将旧臂与新候选分开登记：先固定完整参数、来源、输出 ABI、预算和评价，再真正产生并独立读回全部候选 payload，最后开放评分目标。首次 N7 入口失败发生在科学子进程启动之前，不能计入生成成功。后续 I/O 修复保留旧错误记录，并有新的明确接口版本。v3 将新 source profile 的清单上限从 192 明确改为 256，实际 233 个成员；原实际 archive 字节上限不变，改为逐写入物理检查。outer/child 两个真实入口、257 成员拒绝与越界写入拒绝已通过，验证科学／目标调用为 0；根已完整阅读适配器和资格结果并允许 G/R 继续。这是接口恢复证据，不能计为输出生成或评分完成。项目历史中已经曝光的窗口或 annotation 也应如实披露；执行内目标延后不等于整个项目从未见过这些数据。

## 3. 实际资源与费用

本组真实联合实验及原档独立读回使用 HeptaRuntime 的 ROG，复用已经逐 SHA 核验的原 checkpoint、native 程序和 Python/NumPy 环境；CPU28 使用 desktop 固定恢复环境。本组没有新启动或测量 Colab/Kaggle，因此没有把本地结果写成云端性能结论，也没有据此判断云环境不可用。并发分支中的云入口工作保持独立来源。

根随后重新读取实际 HeptaRuntime `host_list`：返回 ai395、desktop、mac、main、pocket4、rog、x230 七个已配置主机名，没有 Colab/Kaggle 命名主机。此只读结果见 [COMPUTE_HOST_DISCOVERY.json](COMPUTE_HOST_DISCOVERY.json)。它说明当前直接主机端口的配置范围，不排除仓库中的其他云端启动入口；本轮未修改管理员配置或声称完成云端资格。

随后补读的并发 KL 矩阵记录已实际优先尝试 Colab：第一次在入口参数阶段失败、未开始科学矩阵；第二次返回 ACCOUNT_OR_REQUEST_BUSY，inspect 仍为 PLANNED、没有资源分配或执行回执。该组保留两次失败和单独路由修订，才在 ROG 运行相同冻结矩阵一次。其科学运行与完整独读回均成功。这里明确属于并发来源，不将其描述成本组重新进行的云探测或跨平台性能比较。来源：[KL实际执行及Colab原件索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df933cc3775fac1296f27e331e2a53359f866bfe/experiments/multimodal_output_portfolio/kl_portfolio_global_v1/ACTUAL_STATUS_ZH.md)。

实际科学 job、只读复核、环境恢复、资产传输和推理分别记账。完整原档写入占用相当时间，训练工作负载的总墙钟不是单次推理延迟，也没有证明 GPU 或 HIA 加速比。原费用 profile 明确 hardware_time_calibrated=false；固定 0.0005 等为效用单位。未来若把收费换成测量的延迟、能耗或货币，应固定新 profile、保留原对照并重新比较。

## 4. 仍影响原目标的实质问题

| 工作层 | 已经推进的部分 | 尚需满足的完成条件 |
|---|---|---|
| 受控生成与 NDU 数学 | 明确初值、状态、HJB／停止、条件协方差、完整梯度、有限菜单和多生成时钟 | 对实际选定 driver、联合噪声和可行域验证存在、比较及误差条件 |
| 真实联合训练 | 原保存 B2 的一次新 11 块更新与同起点独立 Direct 8 块更新，均有完整原档独读回及真实硬输出提升 | 完成固定同评价的新窗口结果，更充分的训练工作量／预算匹配对照 |
| 文字与跨模态质量 | 有概率梯度与真实字节评价；已定位固定文字的质量上界 | 在固定评价下实际改善文字、事实／语义一致性与更复杂跨模态任务 |
| 语义基座 | 实际冻结多模态 encoder，MM4 输入嵌入 VJP 已验；事件 HCSN 有三档功能实现 | encoder 权重、共享骨干和生成器的端到端学习及广泛任务质量 |
| 全局收益 | 原全局定义、费用位置和全部静态表保持；固定 N2 输出中 paid 被 Stop 净值严格支配，已计算路由收益上界 | 改善继续生成的真实质量并获得动态净收益；保留实际静态旁路，成本按新固定实测 profile 单独比较 |
| 资源配置 | 预算状态、影子价格、1—4模态对角QP精确配置和启动决策；新增临界锥方向导数与稳定面VJP，独立活跃面枚举验证 | 学得真实边际价值；实际延迟、内存、通信及能耗测量，异步生成与实际系统费用一致 |
| HIA 执行 | 真实插值、三状态完整phase、两状态affine renewal；有限轨迹与明确整数误差模型 | 完整forward/VJP、批量矩阵／encoder／heads、跨ISA、独立机器精化与组合误差约束 |
| Cell 生产运行 | 权重／状态身份、有限本地续算、研究候选工件 | owner 实际采用、代际隔离、在线会话切换及下一次真实使用反馈 |
| 泛化与统计 | 旧开发样本和明确七窗口、参与者簇身份 | 更多独立主体与任务，报告配对结果、簇依赖和所有失败 |

源码与研究结果按已授权的研究分支持续推送，运行中的模型采用保持其已有合同。有限数值检查、一次开发更新、参数规模和原生执行分别提供不同证据，完成条件按对应任务判定。
