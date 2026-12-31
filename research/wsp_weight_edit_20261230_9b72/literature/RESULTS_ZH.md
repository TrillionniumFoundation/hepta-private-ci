# 官方 Weight-Space Programming 固定补丁的真实重放

记录日期：2026-12-30，用户时区 America/New_York。本实验已经在 HeptaRuntime 调度的 Colab Tesla T4 上执行。它重放已公开的 `capital_fable_s2` 参数补丁，并运行固定对照；没有调用编辑器重新搜索补丁。

## 核心结果

三项预先冻结的作者准确率全部复现：零样本基线 3/114，16 示例提示 110/114，作者直接编辑 103/114。预先规定的严格评分下，作者直接编辑是 100/114。三组相同位置、相同范数的随机方向均没有提高准确率。每次修改后的原始张量恢复检查通过，最后一次恢复后的 114 条原始生成与最初基线完全相同。

| 条件 | 作者原评分 | 严格规范化首行匹配 | 前向调用 | 本次生成墙钟时间 |
|---|---:|---:|---:|---:|
| 未编辑，零样本 | 3/114，2.63% | 2/114，1.75% | 32 | 2.067 s |
| 未编辑，16 示例提示 | 110/114，96.49% | 110/114，96.49% | 32 | 4.741 s |
| 作者固定 delta | 103/114，90.35% | 100/114，87.72% | 32 | 1.087 s |
| 随机方向，seed 42 | 3/114，2.63% | 2/114，1.75% | 32 | 1.106 s |
| 随机方向，seed 137 | 3/114，2.63% | 2/114，1.75% | 32 | 1.438 s |
| 随机方向，seed 271 | 3/114，2.63% | 2/114，1.75% | 32 | 1.353 s |
| 恢复后的零样本 | 3/114，2.63% | 2/114，1.75% | 32 | 1.089 s |

时间仅描述本次固定顺序的测量；没有做运行顺序随机化、重复计时或完整搜索成本对比，不能据此给出训练替代的速度倍数。

作者评分允许答案作为生成首行的前缀。严格评分沿用同一大小写、重音和句末标点规范化，然后要求首行等于一个允许答案。它不是原始字节完全匹配，也不是人工语义裁决。例如 Switzerland 的编辑输出为 `Bern, Geneva, Zurich, Geneva,`，原评分计正确，严格评分不计；Luxembourg 的首行扩展为一句描述也产生两种评分的差别。逐样本记录见 `ACTUAL_OUTPUT_AUDIT_V2.json`。

与零样本基线配对，作者编辑在原评分下修好 100、损坏 0；严格评分下修好 99、损坏 1。与 16 示例提示相比，作者编辑原评分修好 1、损坏 8，严格评分修好 1、损坏 11。因此，本例支持用固定参数修改恢复大部分上下文诱发的行为，但编辑质量仍低于该 ICL 基线。

`analysis_v2.json` 保存 Wilson 区间及精确配对 McNemar 数值。这里的 114 个国家是固定 benchmark，不是独立随机抽取的自然总体；这些统计量仅作描述，不能推出跨任务、跨市场或 NDU 收益结论。三个预先固定随机方向也不能代表所有随机修改的分布。

## 固定来源与实验范围

官方来源为 [weight-space-programming-study](https://github.com/y3nk0/weight-space-programming-study)，访问日期 2026-12-30。固定版本如下：

| 项目 | 固定值 |
|---|---|
| Git commit | `82a218c340b4ba32b5f224d552100090cd70a69e` |
| 真实 Git tree | `2e5f9ece62d4fb5d623c827b79c104d87bf72ce9` |
| 模型 | `Qwen/Qwen2.5-0.5B`，494,032,768 参数 |
| 模型 revision | `060db6499f32faf8b98477b0a26969ef7d8b9987` |
| 模型权重 SHA-256 | `88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342` |
| delta SHA-256 | `a3e7c84384a2e6f5a5d4bac214b1ee95fc579ce522e11f62e33cbdde27a07106` |
| delta Git blob SHA-1 | `40b099c4a39306074112799f0b5e0c8e077deeab` |
| 数据 | capital，seed 2，16 demo / 30 dev / 114 test |
| 数据 SHA-256 | `924c05ec75391376f615b49c95e99ecb8a750b21898c69afa6c13bcbb06c9110` |
| 科学协议 SHA-256 | `25deea1048ce4db3720356f1c5b28d9d1ed1a6b2fad8c1a7a5c121182d076036` |
| 云端单文件源码 SHA-256 | `8b86553b331cf304ee5263d2c99469ce03a54266f33d8c15750c64e721565054` |

原始 v1 manifest 曾误把 commit 写入 tree 字段；被冻结的文件未被覆盖。官方 Git commit 对象、显式更正投影和说明分别在 `official_git_commit_object.json`、`source_manifest_corrected_v2.json`、`SOURCE_MANIFEST_CORRECTION_ZH.md`。文件 blob 列表及科学 runner 未变化。

模型载入 FP32，关闭 TF32，greedy decoding，batch 32，left padding，固定标准提示 `Input: {x}\nOutput:`。使用当前固定官方 `set_decoding_length` 规则，得到显式 `max_new_tokens=8`；输出中保存的模型默认 generation config 为 2048，但实际每次 `generate` 用显式的 8 覆盖它。此官方长度规则读取 train/dev/test 答案的 token 长度，是一个已公开并预先记录的标签长度先验；不能称为完全不使用测试标签元信息的协议。

科学进程将 Hugging Face 设为离线，所有加载使用 `local_files_only=True` 和 `trust_remote_code=False`；公开网络下载仅发生在准备阶段。模型 safetensors 和 delta 的大小、摘要均在云端验证，delta 通过 `torch.load(weights_only=True)` 加载。没有修改 HeptaTrader 当前训练模型，也没有把模型资产下载到共享 workspace。

模型代码依赖版本：Python 3.13.18，Torch 2.14.1+cu130，Transformers 5.24.1，NumPy 2.4.6，safetensors 0.8.0，tokenizers 0.23.3，huggingface-hub 1.33.0，CUDA 13.0。使用 Colab 已有环境；依赖 wheel 下载为 0。模型 Apache-2.0，官方代码 MIT，作者 README 将会话记录标为 CC-BY-4.0。

## 修改与消融实际检查了什么

固定补丁修改 layer 14 MLP 的 2,688 个参数，即全模型约 0.000544%。三个受影响矩阵分别修改 896 个位置：`gate_proj` 的一行、`up_proj` 的同一行、`down_proj` 的对应列。作者 [run.json](https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/runs/capital_fable_s2/run.json) 描述的机制是：用闭式判别方向触发特定提示位置，再由单个 MLP 神经元向 residual stream 写入 ICL task vector。本次验证的是公开最终参数的效果，未重新产生这个定位和搜索过程。

三组随机对照使用完全相同的三个张量、相同的 2,688 个非零位置，并分别匹配作者每个张量的 Frobenius 范数。作者三个张量的 delta 范数约为 1.13711945、1.13329148、0.50473866。所有 realized support 检查通过；随机候选最大 proposed relative norm error 小于 3.83e-9，满足冻结的 1e-6 门限。浮点写回后的实际范数也单独保留。

随机对照与基线的原始生成分别有 111/114、113/114、114/114 相同，尽管准确率都相同。这些结果说明本例的编辑方向有意义，不能把“选对稀疏位置”或“加入相同大小的扰动”单独等同于能力提升。

每个候选结束后从原始张量副本复制恢复，而不是浮点减去 delta。四个候选后的受影响张量均逐位一致，最终恢复生成 114/114 与基线逐字节相同。完整模型其他权重未写入；本实验没有验证正在训练的优化器状态回滚。

## 与作者输出的复现精度

当前结果的三项聚合准确率与 [作者固定结果 JSON](https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/results/v2/capital_fable_s2.json) 完全一致。独立重新生成相同 split，数据摘要和样本顺序均匹配；独立重算全部原评分及严格评分也与 scientific runner 一致。

与作者保存的规范化输出逐例相比，当前零样本生成 106/114 相同，ICL 114/114，相同 delta 112/114。作者该 JSON 没有原始生成和完整执行环境，因此不能声称逐字节重现其历史生成，也不能把少量差异归因到一个未经验证的库版本原因。本报告保留所有当前原始生成，不为达到逐字相同而调整长度、补丁或评分。

作者文件报告的提示变化、WikiText 和 ARC 指标没有在本 pilot 中重跑。其标准模板编辑准确率为 90.35%，QA 为 71.93%，arrow 为 8.77%，word_answer 为 80.70%；这组作者数据提示，某个触发器上成功的编辑可能依赖提示形式。当前实验不能将这些保留能力或鲁棒性指标标成已通过。

## 实际资源与失败成本

| 项目 | 本次观测 |
|---|---:|
| v2 云端任务总墙钟 | 60.262 s |
| 准备阶段 | 29.226 s |
| 科学子进程墙钟，含启动及导入 | 31.034 s |
| runner 内部计时，含加载及七组评估 | 18.454 s |
| 七组评估同步墙钟合计 | 12.882 s |
| 前向调用 | 224 |
| 前向输入 token slots，含 padding | 29,860 |
| backward / optimizer steps / editor API | 0 / 0 / 0 |
| CUDA peak allocated | 2,565,734,400 B |
| CUDA peak reserved | 2,734,686,208 B |
| Linux peak RSS | 3,865,468 KiB |
| 模型权重下载 | 988,097,824 B |
| tokenizer/config/license 下载 | 11,499,707 B |
| 作者 delta 下载 | 35,197 B |
| v2 公开资产总下载 | 999,632,728 B |
| 依赖 wheel 下载 | 0 B |
| 模型资产回传 workspace | 0 B |

这些墙钟时间不是 GPU kernel active time。runtime 的申请、状态确认、控制链路等待、结果收集也耗时；没有账单或精确 GPU residency 遥测，不能称整个任务仅占用 60 秒 GPU，也不能给出实际货币费用。

作者 `run.json` 记录原搜索为 44 passes、28 turns、746.4 s、估算 3.95 USD；这些是作者报告，并非本轮重新测量。不能把当前固定补丁的重放成本代替原 Agent 搜索、失败候选和质量保留验证的总成本。

先前 v1 在准备阶段发生本方 `event()` 参数名冲突，运行 19.862 s 后失败，仅下载 681 B 的 config，没有下载模型或 delta，科学前向为 0。原失败 artifact 保留于 `raw_v1/`。v2 在执行前明确冻结了单点修复和 manifest 更正，科学 runner、数据、候选和评分保持不变。之后一次只读结果传输脚本因 JSON/Python 布尔值编码错误失败，科学任务没有重跑，原文件没有变化；该失败也保留于 `transfer_v2_failure_1.json`。

v2 原请求的 runtime、kernel 和科学任务都各提交一次；allocation 一度未知，确认原 runtime 后仅继续尚未执行的阶段。最终 router 状态为 `COLLECTED`，云端科学进程停止，owned T4 runtime 于 2026-12-30 11:26:33 America/New_York 确认释放。v1 的科学进程也已停止、结果已收回；其释放接口返回 FIXED_RUNTIME_NOT_FOUND；到龄后的最后一次正式检查返回 ACCOUNT_OR_REQUEST_BUSY，reservation 退役仍未确认，最新状态见 `RUN_LEDGER.public.json`。两个旧 collect 管理启动的历史执行未知被保留，正式 fence 仅阻止它们未来再启动。

## 对 Hepta Neuron 的实际含义和剩余距离

本轮已经提供一个真实、低成本、可回滚的公开固定补丁重放实例。它证明外部给定的稀疏方向可以显著改变某种行为，且效果不能由三个同位置同范数随机方向解释。它还说明，原评分、严格评分、提示方式和强基线会改变“提升了多少”的结论。

下面几项仍需独立证据：

1. Agent 是否能从未知 checkpoint 自主找到正确电路，并以低于同预算训练的总成本生成有效补丁。公开完整 editor harness 未获得，本轮 API 调用为零。
2. Hepta 的状态表示是否保留了下游任务所需信息。若观察或表示丢失信息，任何只修改读出权重的方法都不能恢复它；`FEASIBILITY_ZH.md` 给出了冻结激活下的可行性条件。
3. First-Passage/Reset、Call/Put、Belief、Continuation Q 的局部目标改善是否带来独立时间段净 NDU 改善。必须用真实轨迹、费用、动作选择和风险控制检验。
4. 相同支持的梯度训练、LoRA、完整训练、健康 checkpoint 回滚和接口修复的统一预算比较。当前的 ICL 及随机对照不能代替这些训练对照。
5. 通用能力保留、提示变化、多 checkpoint、多任务以及训练中 stale patch/optimizer state 的事务一致性。

因此，公开复现这条 blocker 可以关闭到“固定 delta 效果及随机/回滚消融成功”的范围；“自主权重编程优于训练”与“Hepta 全局收益已修复”仍不能据此关闭。

## 可审计文件

结果原文：`raw_v2/pilot_result.json`（94,472 B，SHA-256 `b943a1118fff05853ddc4ae4afbfbd733f50b736592f353fae9be6712f8c4139`）。准备、版本及每个下载摘要在 `raw_v2/preparation_result.json`；任务摘要在 `raw_v2/run_summary.json`。

统计分析在 `analysis_v2.json`；独立样本顺序及评分核查在 `ACTUAL_OUTPUT_AUDIT_V2.json`；冻结科学协议为 `REPLAY_PROTOCOL_V2.json`，单文件执行入口为 `task_v2.py`，原始 runner 为 `minimal_replay.py`。`colab_resume_v2.json` 和 `colab_collected_v2.json` 保留正式运行及释放回执。所有这些文件是本轮真实输出或其明确标识的分析投影，原始失败没有覆盖。
