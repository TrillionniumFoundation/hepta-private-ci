# 自然 memory 本地结果与文件限额独立核查

固定结果来源：`54959a5d61c4f460e338b8e4d9b8fe9af2f740ed`。原科学 core：`a20f39b0358bfd516f9cd217b08cdde7f583448b`，manifest `23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526`。本次只读源码、公开结果、ROG 上六份小型 index/资源原件，没有导入模型、解码私有媒体或重跑科学阶段。

## FSIZE=4 MiB 与 journal=80 MiB 没有冲突

[原 memory_store.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a20f39b0358bfd516f9cd217b08cdde7f583448b/experiments/multimodal_output_portfolio/natural_memory_decoder_20261225/memory_store.py) 的 `Store.write` 在写文件前检查 `len(raw) <= 4 << 20`；超出的单个原件不会被接纳。[原 memory_archive.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a20f39b0358bfd516f9cd217b08cdde7f583448b/experiments/multimodal_output_portfolio/natural_memory_decoder_20261225/memory_archive.py) 的 `OriginalJournal` 先创建20个独立 part，每个上限4 MiB。`append` 根据当前 part 剩余容量拆写，同一 USTAR record 可以跨 part。80 MiB 是所有 part 串联的总上限，不是单文件大小。

`run_memory_phase.py` 将 prepare 的 raw 上限设为40 MiB，train/eval设为72 MiB；最多6000个原件。固定 USTAR 头与 padding 的总界为 `72 MiB + 6000×1023 + 1024 = 81,636,496 B < 80 MiB`。这些大小限制、单文件限制和每进程 FSIZE 分别约束不同对象，不应合并成一个限额。

本次直接读取原保存的 `originals.index.json` 和各阶段 `LOCAL_CHILD_RESOURCES.json`，核对其字节身份及 invocation 绑定。结果如下。

| 阶段 | journal总字节 | raw总字节，含manifest | USTAR成员 | 非空part | 最大part |
| --- | ---: | ---: | ---: | ---: | ---: |
| prepare | 29,960,192 | 29,931,636 | 34 | 8 | 4,194,304 |
| train | 71,469,568 | 67,146,391 | 5,178 | 18 | 4,194,304 |
| eval | 71,467,008 | 67,147,583 | 5,178 | 18 | 4,194,304 |

三阶段资源原件都记载 FSIZE 软/硬值为4,194,304字节。prepare 最大原件是完整参数 words，3,309,076字节；两套梯度各3,301,204字节，也在单文件上限内。三个科学 FILE_MANIFEST 分别5,116、884,942、879,909字节。三阶段均 exit0、无 wall timeout、无 source/input after error，stderr为空；wall约13.207、54.593、54.345秒。

此结论有明确条件：必须沿用这个逐文件 Store 和分片 journal。若把20个part在同一受限子进程中合并写成一个大 tar 文件，仍会违反4 MiB限制；外部完整归档需有自己的执行与存储合同。raw与journal同时存在，总目录占用也不是80 MiB。本次读取了 index 里的各part大小/摘要并核对总和，**没有重新读取每个part或逐媒体重算摘要**；不能把这一范围写成完整私有归档的独立逐字验证。

## 新结果关闭执行缺口，但保留方法上的负结果

[新报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54959a5d61c4f460e338b8e4d9b8fe9af2f740ed/experiments/multimodal_output_portfolio/natural_local_execution_20261225_418/RESULTS_ZH.md)与保存的三个 COMPLETE、TRAIN_SELECTION、SELECTION_BINDING 一致：prepare在同一anchor计算两套梯度，形成六个独立单步proposal；train/eval各完成八候选×八情景、64棵actual树与56棵soft树。此前“自然科学 prepare/train/eval 尚未执行”已经过时。

执行身份是 ROG 的独立 `local-natural-phase-cpu600-as16g-v1`，不是Colab。公开 admission 的实际导入版本为 Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0，与锁一致；没有新增foundation encoder调用。原Colab认证、原私有传输8 MiB准入以及完整生产接线并未因此自动解决。本地文件系统保留完整前驱，属于明确的新存储条件。

| 候选 | train pooled CE | eval pooled CE | train期望费用 | 原选择结果 |
| --- | ---: | ---: | ---: | --- |
| legacy_anchor | 0.275476030071 | 0.235809521118 | 0.201278686523 | 基线保留 |
| memory_anchor | 0.630744101633 | 0.555139888050 | 0.203569548321 | 选中 |
| pooled_step_1_8 | 0.641975204838 | 0.558855736426 | 0.198568371241 | 拒绝 |
| pooled_step_1_32 | 0.639227814624 | 0.558372540594 | 0.198568371241 | 拒绝 |
| pooled_step_1_128 | 0.639227759219 | 0.558372585131 | 0.198568371241 | 拒绝 |
| conditional_step_1_8 | 0.641975194982 | 0.558855741903 | 0.198568371241 | 拒绝 |
| conditional_step_1_32 | 0.639227805691 | 0.558372541556 | 0.198568371241 | 拒绝 |
| conditional_step_1_128 | 0.639227759637 | 0.558372584589 | 0.198568371241 | 拒绝 |
| input_copy_only | 0.736392619049 | 0.730211124380 | 0.007734678686 | 独立参照，不在八候选集合 |

以上是保存的真实codec评分摘要，不是本审读重新计算的媒体质量。memory可见内容保留相对legacy取得较大点值改善；copy-only仍高于所有动态候选，不能宣布动态反馈已经提供净任务价值。这个结果也不能直接归因于训练更新：获准选择的是参数未更新的memory anchor。

## 选择链和限制

本次用单独stdlib读回器按原 `memory_selection.py` 重构了全部八候选的每项布尔准入和最终选择，与保存记录完全一致。原门要求 pooled CE 严格超过对应基线 `1e-8`，各模态均值、非空文字概率、四产物合法概率不下降（模态容差 `1e-12`）。六更新的CE全部增加，但均相对memory anchor至少一项模态均值下降而拒绝。没有按eval重选，也没有因为较大的CE放宽原门。

train选择字节SHA为 `30bc9512734537b87e898c759e877f0d614f7983847d2ee929d0737f089869e3`；eval的绑定与COMPLETE保留同一选择。prepare/train/eval的八个候选完整参数身份map完全相同。原 `memory_phases.evaluate` 在取得eval观测之前核对完整train前驱、重新验证原train选择及外部seal。这里的“此前未访问eval”是科学API/解码和选择边界：本地父进程的输入完整性哈希会提前读取声明bank原始字节，不能声称整个进程从未触及这些文件字节。

16个自然情景两侧都曾用于开发，本轮不是新的独立holdout。两套梯度是固定soft图上 pooled CE 与平均conditional CE的不同目标；平方梯度差约8.79919e-8，不能据此证明 pooled 方法在总体上胜出。actual与soft pooled CE还有明确数值差距，例如memory anchor的train差约0.089905、eval差约0.021614，不能把soft VJP称作真实离散codec图的精确梯度。

该自然profile是 `hepta.phase.carry.input1.scalar-reference.v1`，不是新的400态QVI非熵递归根目标。新本地合成资格中的feedback路径梯度范数约2.12e-14，也不能当作有用反馈收益证据。下一步关于copy/停止基线、可见反馈、资源分配或自然泛化的结论需要新的明确实验，不能覆盖本轮拒绝结果。

## 本次核查产物

`FETCH_MANIFEST.json` 绑定28份固定Git源码/公开原件。`LIVE_METADATA_IDENTITIES.json` 绑定六份直接读取的原index/资源JSON。`RESULT_READBACK.json` 保存完整九行比较、原选择重构、候选身份链、逐模态差和分片大小检查。`readback_metadata.py` 仅读上述已有JSON，不调用科学模型、codec、梯度或原科学模块。原科学源、原参数、原结果和Git ref全部保持不变。
