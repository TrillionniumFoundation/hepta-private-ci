# Theta200M：实际三臂输出的配对审计与保留能力检查

日期：2026-12-20（America/New_York）。本报告读取已经完成的唯一一次配对审计结果；审计使用 2026-12-18 冻结的源代码与协议，在恢复运行环境后由 root 重建审批并执行。没有重新运行原模型，也没有追加优化或挑选端点。

## 结论

Theta200M 的固定 latent refinement 在本次实际复现中，修复了部分解码损失，但没有恢复原模型质量。原模型、直接解码、每窗口固定第 10 步 latent Adam 三个端点在同一批 10,000 个 CIFAR-10 测试样本上的准确率分别为 **85.12%、39.64%、58.75%**。refinement 相比解码净增 1,911 个正确预测，但相比原模型仍净少 2,637 个。

逐例配对揭示了平均数不能说明的损失：refinement 修正了解码端点的 2,550 个错误，同时损坏了它原本正确的 639 个样本；对原模型则损坏了 3,007 个原本正确的样本，仅修正 370 个原本错误的样本。类索引 8 的正确数更从原模型的 914/1,000 降到解码的 114/1,000，再降到 refinement 的 **7/1,000**。

因此，本结果支持把 Theta 用作候选权重变换与恢复方法研究；它不支持直接替换生产模型，也不证明无需梯度即可改善模型。此次 refinement 实际执行了 **500 次 latent backward 和 500 次 Adam step**。Theta 参数冻结与潜变量无梯度是不同命题。

## 一、实际观察与配对计数

以下计数直接来自本次审计的 `execution/RESULT.json`；不是重新跑模型得到的新结果。三臂合计 30,000 个已保存预测，对应的是同一批 10,000 个独立样本，而非 30,000 个独立测试样本。

| 端点 | 正确数 / 样本数 | 准确率 | 与原模型差值 |
|---|---:|---:|---:|
| original | 8,512 / 10,000 | 85.12% | 0 |
| decoded_baseline | 3,964 / 10,000 | 39.64% | −45.48 个百分点 |
| latent_adam_step10 | 5,875 / 10,000 | 58.75% | −26.37 个百分点 |

| 左端点 → 右端点 | 两者正确 | 左正确、右错误 | 左错误、右正确 | 两者错误 | 右减左正确数 | 预测类别不同 |
|---|---:|---:|---:|---:|---:|---:|
| original → decoded_baseline | 3,596 | 4,916 | 368 | 1,120 | −4,548 | 5,913 |
| original → latent_adam_step10 | 5,505 | 3,007 | 370 | 1,118 | −2,637 | 3,865 |
| decoded_baseline → latent_adam_step10 | 3,325 | 639 | 2,550 | 3,486 | +1,911 | 4,673 |

原模型正确但被解码损坏的 4,916 个样本中，refinement 恢复了 2,393 个，仍有 2,523 个错误。八种联合正确性模式也全部保留在结果中，顺序为 original、baseline、refined：000=963；001=157；010=155；011=213；100=2,523；101=2,393；110=484；111=3,112。

### 类别分层

每个类别恰有 1,000 个测试样本。表中保留整数正确数，避免把总体改善解释成每类改善。完整的三张 10×10 混淆矩阵已保存。

| 类索引 | original | decoded_baseline | latent_adam_step10 |
|---:|---:|---:|---:|
| 0 | 854 | 654 | 647 |
| 1 | 925 | 76 | 835 |
| 2 | 794 | 217 | 504 |
| 3 | 714 | 676 | 661 |
| 4 | 827 | 520 | 600 |
| 5 | 794 | 348 | 461 |
| 6 | 910 | 462 | 817 |
| 7 | 877 | 286 | 627 |
| 8 | 914 | 114 | 7 |
| 9 | 903 | 611 | 716 |

## 二、权重距离与功能质量不是同一门槛

原三臂实验对 21,342,346 个目标参数做 CPU F64 归约，得到以下描述性误差；它们不是精确有理数证明。

| 指标 | decoded_baseline | latent_adam_step10 |
|---|---:|---:|
| 相对平方 L2 误差 | 0.2241663872178164 | 0.2207272880512155 |
| 平方 L2 误差 | 6411.34748532347 | 6312.986352473788 |
| 最大绝对参数误差 | 0.14199216570705175 | 0.4036902189254761 |

平均重构误差略降、最大坐标误差上升、部分任务能力恢复、某个类别进一步退化，可以同时发生。仅凭参数距离或一个总体分数接纳编辑，会漏掉本例已观察到的能力损失。

对 Hepta Neuron 的启示是一个待实施或待验证的设计约束：编辑候选应同时接受总体 NDU 目标、原能力保留、机制分层与风险状态分层的检查。Call/Put、First-Passage/Reset、Belief、Continuation Q 与 NDU 不能用总体平均数互相抵消。这个 CIFAR-10 反例没有定位 Hepta 的具体参数缺陷，也没有证明哪一种 Hepta 机制修复有效。

## 三、实际工作与成本

### 原三臂科学实验

原实验的机器计数是：50 次 encoder forward、600 次 decoder forward、500 次 latent backward、500 次 latent Adam step、50 个优化器，以及三臂共 120 个任务推理批次、30,000 个样本访问。固定每窗口第 10 步作为最终端点，未根据测试结果选择最佳步数。

原 worker wall time 为 469.4640788603574 秒，主进程 CPU time 为 901.749371853 秒；latent refinement 本身 wall time 为 384.7892831079662 秒。GPU allocator 峰值 allocated 2,454,178,304 B、reserved 2,589,982,720 B；cgroup memory peak 6,316,429,312 B。原始运行设备为 AMD Radeon 8060S Graphics，数值配置为 F32、AMP=false、TF32=false。完整环境与成本保留在原 `RESULT.json`、协议及 trace 中。

这组 Theta 三臂没有传统目标模型训练对照；不得把本组结果写成直接编辑战胜传统训练的证据。Hepta 自身的直接编辑与训练对照应引用它们各自的独立实测记录。

### 本次配对审计

root 只执行一次，attempt=1，automatic_retries=0，returncode=0，timed_out=false，launch_error=null。worker 审计 wall time 为 **0.6306584819994896 秒**、CPU time 为 **0.631178086 秒**、max RSS 20,872 KiB；启动器从 Popen 阶段计时的 wall time 为 **0.8853491240006406 秒**。这些口径不能相加后宣称为全流程成本。

审计读取 3 个既有 safetensors，检查 300,000 个有限 F32 logit、30,000 行 first-argmax 与已保存预测的一致性，核对三臂完全相同的标签和索引，生成三组配对计数、联合模式与混淆矩阵。所有已保存预测都与该 first-argmax 一致，三臂顶部分数并列行数均为 0；输入前后完整哈希一致。

本次配对审计的新增模型 forward、backward、optimizer step、测试样本、端点选择均为 0。它是已暴露测试集上的事后核验，不是新的泛化测试；没有显著性检验、模型选择或追加科学运行。

预算为单核，worker CPU soft/hard 5/6 秒、地址空间 256 MiB；父进程另外受 CPU soft/hard 5/7 秒约束，子进程等待 15 秒、清理 2 秒。CPU 限制按进程适用；预检与 Popen 在 15 秒等待区间之外。不能把 worker 的 hard 6 秒误写成父子合计 CPU 上限。

## 四、证据身份与恢复历史

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| 本次 `RESULT.json` | 12,798 | `2f585697f05e54c3812ab9eaee0c25424c3a86d1cfe6083411375404bf77591d` |
| `EXECUTION_RECEIPT.json` | 1,615 | `a4173c02513ff0bb7fe1c65ed7a5a5402b483ae577b34cb2b2d530e5ac825344` |
| 恢复后的 root 审批 | 1,658 | `d9c275af27f893dc8396cf3548693b65b2faeab8a344524daabb323d6cd5a892` |
| 冻结协议 | 3,029 | `0cefc11b96ec35a1fedba23c49fe5c2baa6c8cca800609d6477ccf61ae601587` |
| 冻结 worker | 16,083 | `4a2a162f904ad9b8ebdd003e3be706e58f97e23f3092bbb9cc9ebb1ab26ab1e3` |
| 冻结 envelope | 2,380 | `655c015242cd028ca1248a83c449c959be73299d96115974ef17f2b5c3f134a3` |
| 原三臂元数据 ZIP | 1,998,298 | `9effd9abbc69c4a8f4c563ec2f5f84937ec2b49e8955099f1ed7259b5d5c830b` |
| 冻结配对源码 ZIP | 26,519 | `213b718c48326d39825de1c1574e60158501391bc2a4e7349bea0a9e2e055ae1` |

原三臂元数据 ZIP 从 Library 固定版本恢复，230 个成员中含 229 个内容文件与清单；源码 ZIP 为 15 个成员，其中 14 个内容文件。成员路径、大小与完整 SHA-256 已核验。早期源代码身份修正、原第一次实验的 SemLock/OSError 122 失败、成功 v2 的原始输出与全部 500 步 trace 都保留，不能只呈现成功结果。

旧 root 审批 SHA 为 `8c9ee475f0eb1570273718176933fbb47fefd3b51e735a06bdb09319db18b0bb`，文件在运行环境重置中丢失，且此前配对审计未 dispatch。root 基于恢复后同一冻结版本与重新核验的哈希重建了审批；新旧审批身份没有混同。

Library 原件：

- [Theta200M_Actual_Three_Arm_Metadata_Trace_PerExample_and_History_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e7e91aa6a2c48191815ad4fb1e34c236_8da960a3c0b48191a74898256d846263&account_id=personal)
- [Theta200M_Paired_Saved_Output_Audit_Frozen_Source_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-4738ddf6588c8191bf1e409fba54d96b_8da960a3c0b48191a74898256d846263&account_id=personal)

## 五、端点文件仍存在的交付缺口

两份实际生成的端点 safetensors 均为 85,383,224 B：decoded 的 SHA 为 `592743d424f263c1ea2c62df222e6ac2efd027dd9e4fffcdb9929e2504a44e3c`；refined 的 SHA 为 `f2971f14be0c7ca1e745874ec06a6a06a38b377a1da84a0db9ef7e19b2b8e421`。原远端收集器已经将它们封装为 158,747,076 B ZIP，SHA 为 `bf478a1d88c331c854cdca78c18d5915dc0b9cdbd4208f589c3277559444586a`。

本次恢复时 ai395 的目录读取与精确 archive file_info 均返回 SSH exit 255、连接关闭。此时本地已取得的有效端点 ZIP 下载块为 **0**；本证据包内不冒充包含两份端点参数。该访问障碍与本次逐例输出配对审计是否成功是两个独立事实。后续恢复应继续原归档的固定版本传输，不应为交付而重跑科学实验。

## 来源

实测主来源为本包的 `execution/RESULT.json`、`execution/EXECUTION_RECEIPT.json` 以及 `archives/` 中原三臂元数据 ZIP。方法背景：[Theta: A Foundation Model of Neural Networks](https://arxiv.org/abs/2612.25075)，2026-12-15 v1；[官方实现](https://github.com/weightspacelabs/theta)。本报告的全部实验数字均使用本次实际结果，没有把论文表格数字替代本次观测。
