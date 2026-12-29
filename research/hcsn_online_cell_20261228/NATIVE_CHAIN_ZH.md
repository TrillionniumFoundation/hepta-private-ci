# 从 128 步全主干接到八专家 HIA 读出

**三档对 120 个有效目标都发出 0 次失败警报，漏掉 20 次失败。** 与已存浮点参考相比，分类决定没有变化。主干和读出的定点核可以复核，不表示这套预警规则足够好。

取面板中首条结果有变化的 128 步工作流 python/cpython 53618720，流下标 5，通道下标 1。三档均使用首层已编辑的 F32 驱动和其余所有父模型张量。[流程序](../../tools/hcsn/online_cell_20261228/native_stream.py)逐层运行 HIA 数值核并生成状态文件，包含 RMS、时钟、控制、双状态推进、混合、残差和七头。各向量的定点矩阵乘结果均由符号整数独立复核。重载和复核已有状态后，[八专家程序](../../tools/hcsn/online_cell_20261228/native_chain.py)实际消费这些 HIA 输出，要求重算的 MEM 与 LEARN 点积与主干保存的两项读出逐值相等。两个过程以数组与摘要连接，主机仍承担调度、布局、验证和计分。单次原生进程不涵盖全部步骤。其他 16 条流没有按此方式执行完整 HIA 主干。

| 规模和主干收据 | 权重乘积 | 核对矩阵行 | 对 F32 的最大隐藏误差 | 读出最终概率最大差 | Brier |
|---|---:|---:|---:|---:|---:|
| [0.1B](native_stream_0p1B.jsonl) | 12,892,766,208 | 12,717,568 | 1.25e−5 | 3.54e−7 | 0.146302 |
| [0.5B](native_stream_0p5B.jsonl) | 64,440,238,080 | 31,723,008 | 4.35e−5 | 4.38e−7 | 0.146300 |
| [1B](native_stream_1B.jsonl) | 127,526,502,400 | 50,138,624 | 4.10e−5 | 1.13e−6 | 0.146294 |

[最终读出](native_chain.jsonl)每档读取 127 对历史特征，运行 126 次后验更新、16,256 个变点候选、127 组三个 Q30 系数，前七个预测用于预热。每档的动作和 0.5 阈值分类均与浮点参考一致。主干核对秒数包含逐行参考比较，不作性能声明。一次执行通道中断后分别重算未写完的 0.5B 和 1B，只统计得到完整回执的运行。

[早期读出](NATIVE_READOUT_ZH.md)和[动态写入](NATIVE_WRITER_ZH.md)覆盖过渡版本。补齐的分档记录如下。

| 规格 | 已存权重行复算 | 原生后验与动态行 |
|---|---|---|
| 0.1B | [逐行](native_readout_0p1B.jsonl) | [写回](native_writer_0p1B.jsonl) |
| 0.5B | [逐行](native_readout_0p5B.jsonl) | [写回](native_writer_0p5B.jsonl) |
| 1B | [逐行](native_readout_1B.jsonl) | [写回](native_writer_1B.jsonl) |

## 复现

使用 [HIA 数值环境](HIA_ONLINE_ZH.md)。持有 online_native 和 native_stream.jsonl 的用户可从第二条 Python 命令开始。

~~~bash
export OPENBLAS_NUM_THREADS=1
U=tools.hcsn.online_cell_20261228
A=research/hcsn_online_cell_20261228
L=research/hcsn_internal_edit_20261228/build.jsonl
python -B -m "$U.native_stream" models restored_drives "$L" "$A/panel.json" online_replay online_native 0.1B 0.5B 1B > native_stream.jsonl
python -B -m "$U.native_chain" "$A" "$L" online_replay online_native native_stream.jsonl chain 0.1B 0.5B 1B
~~~
