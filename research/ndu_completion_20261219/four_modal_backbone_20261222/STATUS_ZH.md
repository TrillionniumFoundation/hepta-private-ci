# 四自然模态骨干的后继候选与实际资源边界

日期：2026-12-22（America/New_York）。本增量是固定一手源码阅读及设备只读观察，没有新增模型前向、权重下载或训练。

## 当前决策

继续完成已经冻结的 Omni 完整权重运行。Omni 的文字、语音、图像能力不能补写成视频闭环。后继四自然模态候选采用 Cosmos3-Nano 的 Generator/Reasoner 接口做进一步资格研究；现阶段没有切换正在执行的科学协议，也没有选择或加载 Cosmos 权重。

| 候选 | 一手来源中可确认的范围 | 对本项目的含义 |
| --- | --- | --- |
| Cosmos3-Nano | Generator 提供图像、视频、声音、动作；Reasoner 提供文字 | 接近联合输出后继，但两条调用接口的充分状态、预算与训练梯度仍须实现 |
| Cosmos3-Edge | 固定模型表明确没有音频 | 该小模型不能单独覆盖四自然模态要求 |
| MIO | 已发表论文及官方实现；仓库说明视频表示主要取关键帧，视频生成仍有局限 | 不能将关键帧序列等同完整音视频时序质量 |
| MODUS | 已读 registry 的模态包含深度、法线、分割、视觉特征等 | 已读范围不提供本目标所需的声音与视频生成闭环 |

Nano 模型卡对声音输入的描述限制为与视频一起使用的短片段；已读 Reasoner 输入列表也未声称通用长语音理解。因此“可以生成带声视频”不证明四类任意输入均已统一，也不证明 Hepta 的 NDU 全局目标已被训练。

## 固定实现与显存判断

全文读取 NVIDIA/cosmos-framework@b52271d822c7559a255a7874011e6a2e115735fc 的模型表、quickstart、NIM 文档、CPU/GPU offload README 及 benchmark README。逐文件 Git blob 身份见 SOURCE_IDENTITIES.json。

普通 quickstart 要求 Ampere 或更新 GPU，Nano 权重本身约 32 GB；这与当前 Omni 使用的 T4/NF4 协议不同。NIM 显存表适用于其服务配置，不作为所有实现的数学下限。

官方独立 offload 包将权重存于主机内存，GPU 继续计算；支持 BF16 和官方 FP8 checkpoint。这是推理实现，不能直接当作联合训练方案。已读 benchmark 针对 12 GB RTX 5070、128 GB 主机内存；这不是 8 GB GPU 已通过的证据，也不是最小 RAM 定理。

desktop 实际只读结果为 RTX 4060、compute capability 8.9、总显存 8,188 MiB、观察时空闲 6,466 MiB、驱动 580.196.07。H 作业 1a2a09670a2-d253-e305 实际退出 0，日志完整持久、双 EOF。它满足 BF16 硬件方向，但可用显存低于上述已读配置；没有据此宣布完整 Nano 可运行，也没有清理其他 GPU 作业。

## 下一次实际运行的具体输入

绑定 immutable checkpoint revision、全部权重/配置、codec、官方精度 policy、Diffusers commit、CUDA/PyTorch、输入资产与安全检查配置。主分支名称或 pip 当前版本不足以固定一次比较。

优先检查正常授权的 Colab/Kaggle GPU 是否满足后继实现，再评估 desktop 的 CPU offload。准备下载、推理资格、自然任务质量和 NDU 训练分别计账。不绕过模型访问条款、硬件限制或安全拒绝。

最小后继固定一个带声视频案例及文字 Reasoner 调用，保留实际帧数、音轨、同步时间戳、输出几何与全部失败。完成后才能给联合输出状态增加真实接口。当前没有这一新模型执行结果。

## 对 NDU 与 HIA 的直接约束

输出分支共享理解、生成或缓存时，应记录共享计算节点；不能按模态重复扣共享成本，也不能漏记未选提案、codec、主机/GPU搬运与持久提交。

官方 pipeline_seconds 覆盖 pipeline 调用及 CUDA 完成，但不包括下载、导入、载入和媒体封装的所有时间。本项目保留 pipeline 与完整请求 wall 两个口径，由 NDU 合同指定用途；局部定时不能直接当成端到端收益。

offload 的预取、驻留和精度变化会改变耗时与缓存状态，须进入公开状态和版本。单个 pipeline 的顺序调用限制约束合法动作；连续 Merton 配额不能自动推出硬件并发可执行性。

HIA 可承担状态、预算、停止和已证明数值域中的小型控制核。目前没有替代完整 CUDA/codec/backbone，也没有本候选四模态训练速度结论。先把真实接口和完整成本接到原 NDU，再比较控制开销。

## 一手来源

- 固定模型表：https://github.com/NVIDIA/cosmos-framework/blob/b52271d822c7559a255a7874011e6a2e115735fc/docs/models/README.md
- 固定 quickstart：https://github.com/NVIDIA/cosmos-framework/blob/b52271d822c7559a255a7874011e6a2e115735fc/docs/get_started/quickstart.md
- 固定 offload：https://github.com/NVIDIA/cosmos-framework/blob/b52271d822c7559a255a7874011e6a2e115735fc/packages/diffusers-cpu-offloading/README.md
- 固定 benchmark：https://github.com/NVIDIA/cosmos-framework/blob/b52271d822c7559a255a7874011e6a2e115735fc/packages/diffusers-cpu-offloading/benchmarks/README.md
- 模型卡：https://huggingface.co/nvidia/Cosmos3-Nano
- MIO：https://aclanthology.org/2025.emnlp-main.255/ 与 https://github.com/MIO-Team/MIO
- MODUS：https://github.com/EPFL-VILAB/Modus
