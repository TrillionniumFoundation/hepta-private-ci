# Theta-200M 官方三臂复现：实际结果

本次固定三臂复现完成，原唯一 v2 作业退出 0。CIFAR-10 test 的 10,000 个样本逐臂完整评估：原 checkpoint 准确率 **85.12%**，Theta encode-decode 重构 **39.64%**，每个 window 固定 10 步 latent Adam 后 **58.75%**。后者较无 refinement 的重构恢复 **19.11 个百分点**，仍较原模型低 **26.37 个百分点**。这项结果支持“latent refinement 能部分修复重构损伤”，不支持“直接提升了原模型”。

## 固定对象与方法

目标是官方 `weightspacelabs/eval-zoo-vit-cifar10` 的 `models/model_00/epoch_100.safetensors`，immutable revision `cc12797b45db949bf014172a9a03635cf0d510d1`，85,383,224 字节，SHA256 `ec22ecafd8dee634fb8b42709081c55486784f1cbf4f6fba87ce4ea4f712e139`。模型为 timm `vit_small_patch16_224`，img_size=32、patch_size=4、num_classes=10，共 21,342,346 个参数。

Theta 官方源码固定到 `e389fc60f3961e72bec04a58a647c07d8971f879`；16 个使用到的源文件由冻结协议逐文件 SHA 绑定，未修改算法源码。Theta-200M 权重 revision 为 `f7e7f518f777035b8cb0dedf835603145c3caedf`，实际参数数 216,199,808。官方模型、LAPE、LAPE index、目标权重与 CIFAR 原资产的身份及下载回执保留。LAPE 存储为原 F16，官方 conditioning 路径显式转换到模型 F32。

原 notebook 的 encode/decode batch 8 在本资源封套中预先改为 1；目标任务 batch 固定 256。v2 唯一修正是 DataLoader workers 2→0，并只在 workers>0 时设置 multiprocessing_context，其余三臂、样本顺序、lr=0.05、每 window 10 步、F32、AMP=false、TF32=false 和预算不变。50 个 window 各自创建一个只含 latent 的 Adam，保留官方 CPU decoded-token 可微损失路径，只采用第 10 步端点，不按测试准确率选择中间结果。

**Refinement 包含反向传播。** Theta 参数冻结且 `.grad` 全为 None，latent 发生 500 次真实 backward 和 500 次 Adam step。这不是“无梯度 refinement”，也不是直接在目标 ViT 上进行传统训练。本单项未新增传统训练对照；全研究的 Hepta 同起点直接编辑/真实训练比较是另一独立实验。

## 实测质量与权重误差

| 固定端点 | 正确数/10,000 | Top-1 | 相对原权重的平方 L2 误差比 |
| --- | ---: | ---: | ---: |
| 原 checkpoint | 8,512 | 85.12% | 0（定义上的参照） |
| encode-decode | 3,964 | 39.64% | 0.2241663872178164 |
| latent Adam step 10 | 5,875 | 58.75% | 0.2207272880512155 |

两重构端点的全参数平方误差分别为 6411.34748532347 与 6312.986352473788，参照平方范数为 28600.842280130684。最大绝对词误差分别为 0.14199216570705175 与 0.4036902189254761。均为已执行的 CPU F64 reduction 描述量，不是精确有理数证明。全模型相对 L2、最大坐标误差、分类准确率与训练时逐 window 的 masked-token objective 是不同指标，不应相互替代。

三臂保留每例 logits、labels、predictions 和 indices。三份 indices SHA、labels SHA 相同；每臂 40 批、10,000 例。原始 per-example 文件尚待完整归档取回时，本报告的数值来源是已完整取回且核 SHA 的实际 RESULT 与三个 EVALUATION 原件，没有声称已经独立重算逐例统计。

## 实测执行与成本

| 操作 | Started | Returned |
| --- | ---: | ---: |
| Theta encoder forward | 50 | 50 |
| Theta decoder forward | 600 | 600 |
| latent backward | 500 | 500 |
| latent Adam step | 500 | 500 |
| 目标任务 forward/batch | 120 | 120 |

50 个 latent optimizer、30,000 个目标样本均由实际计数确认。原目标和 Theta 的内存权重 SHA 前后相同，所有 16 项原输入文件全 SHA 前后相同。两输出 checkpoint 各 85,383,224 字节；baseline SHA `592743d424f263c1ea2c62df222e6ac2efd027dd9e4fffcdb9929e2504a44e3c`，step-10 SHA `f2971f14be0c7ca1e745874ec06a6a06a38b377a1da84a0db9ef7e19b2b8e421`。

本次 worker wall 469.4640788603574 秒，外层 wall 471.7599655147642 秒；主进程 CPU 901.749371853 秒。编码 13.3844 秒、首次解码 13.0932 秒、latent refinement 384.7893 秒、最终解码 13.3681 秒；三次任务评估分别为 10.3761、7.5834、6.9431 秒。这些阶段值不是完整端到端成本，因为还存在加载、保存、哈希与其他工作。

GPU allocator 峰值 allocated 2,454,178,304 字节、reserved 2,589,982,720 字节；报告时 cgroup memory.peak 为 6,316,429,312 字节。平台是 AMD Radeon 8060S Graphics / ROCm，torch 2.13.0+rocm10.0.0、Python 3.14.4。UMA 报告的 100 GiB 地址预算不是实际空闲内存。没有实测能耗，没有启用 deterministic algorithms，不宣称跨平台逐 bit 可复现。

累计历史仍保留：第一次准备已下载 5 项共 2,866,414,393 字节并安装依赖，然后因 qualifier 错将官方 LAPE 要求为 F32 而在模型前拒绝；独立 F16 qualification v2 通过。科学 v1 因 DataLoader 的 SemLock quota 在首个 forward 前失败，已经发生一次目标构造/拷贝/GPU transfer，主 CPU 9.073440285 秒、外层 wall 13.974898240 秒，所有 forward/backward/Adam 为 0。不得把这些成本从整个复现中删去，也不能把不同范围的主进程/cgroup CPU 互相相加。

## 证据与适用范围

实际 `RESULT.json` 为 7,353 字节，SHA256 `0adeaa00a955bc197a054014705199dc7f92db30c4b152070124bac1e74b8978`；协议 SHA `6a5b5502ec47a4703da41d559fe33761d9a64a12111d44aafaa25a26365bb8a1`。v2 原 session 为 `dpty-caf25dd1214cb3a2c8dec3948fe99d16bca79af8152a0416071c6acae03dde69`，退出 0、输出完整、自动重试 0。此前多次 SSH/MCP 读回失败被保留，并未据其重启科学任务。

这是一个官方小型 ViT checkpoint、一个固定 seed 与该资源/版本封套的实际复现，不是论文全部模型/实验的复现，也不能外推到 Laya、ModernBERT 或 Hepta NDU 质量。它说明学习到的权重 latent 能进行重构与梯度修复；是否优于原模型必须由原端点对照决定，不能仅由重构误差下降或相对重构 baseline 的恢复收益判断。
