# 最新自然文本、typed history 与 HIA Temporal 增量审查

固定上游：`26686f182825bc04f05d9030b76ac55ed90c1e3a`，日期 2026-12-29。此版本相对本任务的 `32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5` 增加 19 个提交、195 个路径变化，包含另一条工作流交付的自然文本、NDU 桥接和 Cell/HIA 工作。本任务保留全部并发提交，并针对与 HCSN 结论有关的内容增量审查。

本文件关注自然文本与 Cell/HIA；NDU 桥接另见 `LATEST_NDU_BRIDGE_DELTA_ZH.md`。16 份读取文件均重新计算 Git blob 身份并与远端返回值一致，源及结果 SHA 另与保存的执行记录交叉核对。详细清单见 [LATEST_TEXT_HIA_EVIDENCE.json](LATEST_TEXT_HIA_EVIDENCE.json)。这是对已有执行的只读复核，没有新增训练、加载私有权重或执行 HIA。

## 1. 自然文本链路已经在小模型上实际接通

原始自然文本按 UTF-8 字节直接编码，经过可训练 embedding、实际 HCSN blocks 和可训练字节 decoder。所读 `train_text.py` 使用 AdamW，输入、循环主体和输出三个参数组均实际更新。`verify_prefix_graph.py` 将真实前缀产生的四个状态张量直接交给同一模型的后缀计算，没有 detach；`PREFIX_GRAPH.json` 记录四个状态与前缀 embedding 中间张量均有有限非零梯度。

模型 loader 精确绑定 `direct_stem_20261227/upstream/model.py` 的 SHA `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。这是原有 affine HCSN 语言模型及本任务先前修复的稳定积分实现。新实验没有接入本任务的实际 He–Xiong Call/Risk 特征、相反极性单元或 theta 长记忆 bank。因此，真实文本结果不能直接转记成这三种新组件的端到端训练结果。

数据源记录为《Alice's Adventures in Wonderland》，原始文件 SHA `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`。解析源码按完整章节划分训练 I–VIII、验证 IX–X、测试 XI–XII；训练窗口不跨章，测试的 23,638 个 next-byte 目标各评价一次。它衡量同一本书的章节泛化，书内重复表达没有去重。此审查读取数据来源记录和解析器，没有再次下载原书或恢复旧 E64 私有特征库。

## 2. 实际数值与公平比较范围

三臂均为 seed 2911、width 32、2 层、batch 8、窗口 64，每臂 100 步、51,200 次训练目标更新；学习率 0.003。根据验证平均 NLL 选择 checkpoint，测试不参与选择。神经臂固定更新数而非相同 wall time；bigram 使用整个训练章的计数，预算也不是神经臂的同一计算预算。

| 方法 | 参数数 | 测试 NLL，nats/byte | bits/byte | 测试 chunk entropic risk | 臂内 wall 秒 |
|---|---:|---:|---:|---:|---:|
| HCSN mean | 25,088 | 2.4387575063 | 3.5183833603 | 2.4735327320 | 8.5086 |
| HCSN entropic | 25,088 | 2.4770171687 | 3.5735803855 | 2.5070724221 | 9.9532 |
| GRU mean | 29,312 | 3.0449420084 | 4.3929227354 | 3.0743619910 | 6.3168 |
| 训练章 bigram，平滑 0.1 | 256×256 计数 | **2.2894023731** | **3.3029094502** | 未报告同类值 | 未独立计时 |

在此小预算下，HCSN mean 的 NLL 好于该 GRU 配置，但仍差于 bigram，且实测耗时高于 GRU。entropic 臂的均值 NLL 和已报告 entropic risk 都差于 mean 臂。单 seed、单书和小更新量不足以排序完整架构的能力上限。

entropic 目标是 teacher forcing 下窗口平均 NLL 的 minibatch logmeanexp，beta=2。它不是一般动态 NDU/FBSDE 的训练，也不能当作无偏的总体风险根梯度。评价时平均 NLL 按字节数加权，chunk 风险对短尾窗口也等权；两种统计量的权重不同。

执行环境记录为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6。科学传输进程 43.2573 秒，其中三臂训练阶段 37.2657 秒；臂内时间包含评价、保存和生成。这些是已存执行记录的时间，没有记作本审查新消耗的训练时间。

## 3. 梯度与重新加载证据

真实前缀图核验使用预先指定的 HCSN mean checkpoint：完整与分段前向的参数梯度最大绝对差 `5.960464477539063e-8`、相对 L2 差 `1.5883501854283813e-7`；后缀 logits 最大绝对差 `1.9073486328125e-6`。两种方式的后缀 NLL 均为 `2.387819528579712`。该核验对真实训练章的一段 teacher-forced 后缀成立，不扩展为任意长度或自由采样路径的梯度证明。

三个训练臂各自真实生成两段 64 字节输出。独立进程再加载同一 HCSN mean checkpoint，以新提示生成 64 字节；checkpoint SHA 与训练记录、图核验和推理记录一致。输出 SHA 为 `c02079bd268cd18ed6abda74a0a7af6b1acfab211f9f20f6fb54aae6e27e8857`。此路径每生成一个字节都复用 recurrent state，输出非固定模板。生成存在、UTF-8 可解码和语义质量是不同性质，当前没有独立语义质量评分。

因此，当前应将“真实文本输入—状态—梯度—decoder—保存—重新加载”记为这个配置下已闭合。四模态 decoder、跨模态任务、长上下文质量和新 HX/theta 整网仍需要各自的实验。

## 4. Cell 历史读取的新增工程结果

typed-history 阶段将历史 checkpoint 与查询返回泛型化，保留 `Sparse` 默认 API，同时保存 `Temporal V2` 的完整低位和 mixed variant。两项新增真实文件／重开回归加入后，保存的测试记录为 **363 passed、0 skipped**，三个直接消费者 `cargo check --all-targets` 成功。

测试绑定的阶段以 `613d138b...` 为基准；后续 `fix/fmt` 仅对新测试文件换行，生产文件字节未变，没有再运行测试。故 361 与 363 是不同阶段的全套数量，不能相加为同一树的 724 项。具体原件为 `typed_history/VALIDATION_RESULT.json`。

## 5. HIA Temporal 已到完整源码与原生构建阶段

完整单坐标 Temporal V2 helper 已实现为规范化 32-bit limbs：1 个函数、7 个基本块、421 条静态 Core 操作和固定 102 轮除法。它保留 Q61 权威状态、向零舍入及独立 Q24 投影；输入和输出 ABI 分别为 40 与 24 字节。它还不是 owner、journal、frontier 或学习事务的整条 HIA 实现。

保存的实际 HIA 链路给出：

| 项目 | 已观察状态 |
|---|---|
| Core admission | 完整候选 admitted，`core_admission=proved` |
| behavior equivalence | `canonical_core_identity`，仅相同 canonical Core 的自反性 |
| 原生构建 | `hia-direct` shared ELF，30,112 字节；使用链接器，没有 C/Rust/LLVM codegen 或外部汇编器 |
| encoding check | `proved`；同一实现重派生与字节核对 |
| independent lowering refinement | `unsupported`：当前 Agent 只接纳 scalar entry，本候选是 borrowed-byte entry |
| workload evaluation | verification 阶段 `E_HIA_CLAIM_REQUIRED` |
| 已准备／实际执行的向量 | **512 prepared；0 native workload case executed** |

本审查还解析了原 `10_evaluate.job.response.json` 中的 stdout 十六进制字节，确认实际返回是 `rejected`、`phase=verification`、缺失 `lowering_refinement`。这不是算术反例、SMT 超时或 native 向量失败。原始 required claims 没有被删去，其他批次未提交；不能从 emit 或 encoding check 推导完整语义验证已通过。

HIA 后续具体依赖是覆盖借用缓冲区、固定有界循环和真实机器指令的独立语义验证；随后才能在相同冻结 objective 下执行 prepared vectors。本次增量更新了 HIA 实现进度，没有把尚未执行的 512 条记录记为通过。

## 固定版本入口

- [自然文本源码、协议与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/ndu_portfolio_continuation_20261229/natural_inputs)
- [typed history 实际验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/typed_history/VALIDATION_RESULT.json)
- [HIA 实际执行记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/temporal_v2/hia/EXECUTION.md)
- [本审查 16 文件身份与结果交叉检查](LATEST_TEXT_HIA_EVIDENCE.json)
