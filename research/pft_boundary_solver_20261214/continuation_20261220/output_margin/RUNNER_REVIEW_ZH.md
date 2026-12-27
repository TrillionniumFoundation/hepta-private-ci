# 真实模型 runner 与输入准备独立审阅

日期：2026-12-20。范围为 `run_model_experiment.py`、`prepare_inputs.py` 及 `PROTOCOL.json`。没有加载或运行真实 Pythia，没有改变目标、面板、求解器或接受阈值。唯一 runner 修改是为已有 NumPy F64 完整 head 读出增加独立计数并说明计数含义。

## 结论

没有发现阻止本次注册实验的控制流或数据隔离错误。实际 greedy、首错停止、EOS、仅修改未绑定输出头、F32 字值回读、异常恢复，已通过源码审阅和受控四 token 假模型检查。输入数组的独立重新生成与当前注册数组完全一致。

结论绑定于文末源码哈希。真实数值结果、实际保护漂移及最终父状态恢复仍由随后注册的真实执行提供。

## 输入矩阵

独立运行输入准备到临时目录后，用公开文本 token 序列和历史暴露数组逐项核对，而非只读取生成的 manifest。

| 项目 | 核对结果 |
|---|---|
| 历史对照 | `case_00` 的 128 token prompt、目标 `[285,0]`、16 行保护输入及标签与恢复的旧开发数组完全一致。 |
| Alice 矩阵 | prompt offset 为 1024、4096、8192；各取 8、16、32 个自然续文 token 并追加 EOS，得到 9、17、33 token 目标。 |
| 数量与顺序 | 共 10 例，目标长度 `[2,9,17,33,9,17,33,9,17,33]`；每例固定两方法，方法顺序按 case 下标交替。 |
| 输入契约 | 所有 prompt 长度 128，所有 token 在 `[0,50304)`，目标只在末尾含 EOS=0。 |
| 保留观察 | 64 个 context 从 Alice offset 16000 开始、步长 160，各为 128 个输入 token 和随后一个标签；窗口彼此不交，并与全部目标构造源区间不交。 |
| 数组身份 | 重生成数组全部哈希匹配 manifest，并与源码目录当前 `INPUTS.npz` 的全部数组完全相同。 |

这是本次求解和选择之外的固定观察面板，不是模型预训练未见文本的证明。三个目标长度共用 prompt、自然前缀嵌套，不能视为九个独立随机样本。

## 冻结与前向路径

模型本地加载 safetensors、F32、eager attention，进入 `eval()` 并关闭所有参数梯度。配置和张量首地址检查均拒绝输入/输出 embedding 绑定。实际参数写入只有 `embed_out.weight.index_copy_`；可写集合是不同目标 token 的集合。没有 optimizer、backward、backbone 写入或输入 embedding 更新。

`observation()` 执行完整输入序列的 `gpt_neox` backbone，再以真实 `embed_out` 对最后隐藏状态作 F32 全词表读出。attention mask 全一、无 KV cache。父面板、候选面板及所有实际 greedy 步骤共用这一路径；这里不是调用包装器额外计算全部位置 logits。

构造阶段使用一次完整 teacher-prefix backbone，再以 NumPy F64 计算 `H @ parent_head.T`。因此构造 Z 是 F64 线性读出，不是逐前缀 F32 head 实测。因果结构在实数模型中支持一次 teacher 序列抽取各前缀隐藏状态；有限精度和张量形状差异仍须交由实际生成验证。

`parent_teacher_exact` 仅表示该 F64 teacher 读出的逐位置 argmax 等于目标，不能表述为已实测父模型自由生成了整条输出。协议已明确列出 teacher backbone 与 F64 完整词表读出成本，实际接受依赖独立 F32 greedy 与保护检查。

## 安装、生成与恢复

每个候选从父 head 选定 F32 行出发，提升 F64 后加提议，再转回 F32；写入后读取真实张量并逐 uint32 比较。候选之间没有累积修改。

实际生成每一步使用原 prompt 加已实际生成 token，只追加 argmax。首次错误立即停止，实际 EOS 也停止；首错后不会 teacher-force 补齐答案。通过要求为生成列表与完整目标相同、全部实际 margin 至少 0.5。

内层 `finally` 复制回完整父 head，重新摘要全部 named parameters 和 named buffers 的名称、形状、dtype 及字节；外层再恢复和验证一次。当前源码已先把 case、arm 挂入结果，Python 异常保留 `error` 与不完整结果。该完整摘要检查证明的范围是参数与已命名 buffer，不包括任意未命名 Python 缓存或外部状态。

## 假模型检查

使用四 token、四维隐藏的受控 `torch.nn.Module`，不读取真实模型目录；求解器替换为固定更新，仅验证 runner 控制流，不代表数值求解器的最优性测试。

| 检查 | 结果 |
|---|---|
| 完整输出与 EOS | 两方法实际生成 `[1,0]`，在 EOS 停止。 |
| 首错停止 | 目标 `[2,0]` 实际第一 token 为 1，结果仅记录 `[1]`。 |
| 非选择面板 | 故意使保留观察 3/3 top1 改变、平均 NLL 变差约 1.20048；目标与硬保护仍可通过，没有据观察面板替换或调整候选。 |
| F32 字值 | 已保存 installed rows 与独立 `float32(float64(parent_rows)+update.T)` 的 uint32 字值一致。 |
| 每次恢复 | 正常通过及目标失败均恢复；所有参数和 buffer 与假模型初始状态相等。 |
| 异常恢复 | 安装后前向故意抛异常，内外 finally 执行，父状态恢复，已开始 case 被保留且 `complete=false`。 |
| 非法模型 | 配置声明绑定 head 时，在安装前拒绝。 |
| 来源变化 | 冻结输入 manifest 被改动时，在模型 factory 前拒绝，并且不创建结果目录。 |

假模型 harness 开发时修正了测试自身恢复整个 `sys.modules` 导致的 PyTorch 重复注册问题；改为只恢复被替换模块后完成检查。这不是 runner 的真实模型失败。所有检查过程的真实模型加载与前向次数均为零。

## 计数与计时

新增 `design_f64_full_head_products` 计数，每次 `H @ parent_head.T` 增加一次；`counter_semantics` 明确 `head_calls` 是真实 Torch head 调用。两类读出均已计费，不再把 NumPy 读出隐含在未分类成本中。假模型正常 fixture 的独立预期为：18 backbone、16 Torch head、2 F64 完整 head、33 输入行、70 输入 token，实际一致。

假设 20 个候选全部安装、目标完整生成且面板全部完成，本矩阵的理论上限为：

- 473 个 backbone 调用、463 个真实 Torch head 调用、10 次 F64 完整 head 读出；
- 2048 个输入行、266515 个输入 token；
- 358 个真实 greedy 步骤、100 个候选面板 batch、5 个共享父面板 batch、10 个 teacher backbone。

数值拒绝或首错会降低实际计数。每 arm 计数包括 greedy 与两个面板，特征构造和共享父面板另列；不能只用 solve 时间充当端到端成本。

`wall_seconds` 从输出目录创建后的科学流程开始，包含模型文件核对、import、加载、共享面板、特征/求解/安装/解码/面板、候选序列化及最后状态摘要。它在最后 sources 核对与 `RESULTS.json` 写出前取值；下载、进程启动、最后报告落盘需外层记录。协议中的整个进程 1200 秒限制亦由外层启动器执行。

## 审阅身份

`run_model_experiment.py` SHA-256：
`505e5fea45dab4aeb7254e980489a5777929148396f11017cc6eabeb0140dbb8`

`prepare_inputs.py` SHA-256：
`ddc11a7304aaefa43072336d76596fed98e6ba43c92ea79ccbe8363613ce129f`

准备检查使用 tokenizers 0.22.2，假模型使用 CPU Torch 2.10.0+cpu。结果见本目录 `RUNNER_MOCK_REVIEW.json` 与 `PREPARED_INPUTS_REVIEW.json`。检查脚本保留于工作目录 `neuron_work/mock_runner_contract_review.py` 与 `neuron_work/review_prepared_inputs.py`，不属于真实模型执行路径。
