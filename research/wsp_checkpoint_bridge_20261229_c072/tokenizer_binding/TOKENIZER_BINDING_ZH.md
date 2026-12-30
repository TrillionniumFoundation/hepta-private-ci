# 原 tokenizer 与选项绑定的固定输入复演

## 结论和范围

本次对原 32 条历史 PRICE measurement 行完成了原 tokenizer 构造路径及原纯序列函数复演，32/32 行通过当前固定输入的行身份、标签、选项顺序、完整 token span、标记、指令和状态截断检查。没有发现这些已检查环节在当前固定版本中的错配。最终状态是 `PASS_CURRENT_PINNED_REPLAY_HISTORICAL_TOKEN_BYTES_UNAVAILABLE`。

这并不补回历史 GPU capture 未保存的编码张量。原 capture 没有持久化 `input_ids`、`attention_mask`、`marker_pos`、`qtype`，因此无法逐字节证明历史 GPU 输入与本次当前复演完全相同。该缺口仍明确保留。

本次没有 encoder 或模型 forward，没有 Torch 张量整理，没有 ACT、NDU 或交易收益评估，没有训练步骤或新行情观察。32 行均为原 TRAIN 且已参与 measurement、calibration 或 selection 的历史样本，不是留出集。

## 输入和源码身份

先使用标准库完成 `INVENTORY.public.json` 和 `REFERENCE_INVENTORY.public.json`，只读检查已有 manifest、已知文件及原 capture 程序。原 dataset 共 512 条；本次只对原先固定的 32 条 measurement 行复演。行身份由原 runtime 的 `resident_row_accounting.row_id` 规则重建，并逐项核对原 `training_row_id`、RAW `price_input_id`、300 秒标签及顺序。没有改写输入、重排类别或补造缺失字段。

| 对象 | SHA-256 |
| --- | --- |
| 原 job | `22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7` |
| 原 dataset | `3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9` |
| 原 feature manifest | `a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e` |
| 原 CPU targets | `b7ef0f463da2d21df42fa0a89a97872f18949afa93450029d8aeb34a9714e5ff` |
| 原 child manifest | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` |
| tokenizer.json | `609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f` |
| tokenizer_config.json | `424b69444bf7b5809dc2cd2e36d0bd71b8055124dd24274d6db3c655d38205e7` |
| 原 laya/common.py | `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f` |
| 原 capture instrumentation | `21035237e1f065af7b58a15f0b6a0efd4daa2b03fc22331fb4236fdd84991ce7` |
| v2 实际执行源 | `e7ff4c456d59262958f63ca6172ecfbc68af2415cbe47cbf7541cfb3b8a0cf09` |
| v2 冻结协议 | `e58421188fee6e012f73fae108289119e2c30886e10f11ea8b47aed1f0556db1` |
| v2 完整结果 | `cba590143d5688210bc7b2ae488cfa65c29760a0e79804ff21d1f2d669bdb646` |

所有运行时代码均与原 job 的 `runtime_sha256` 核对。执行了原 `load_local_tokenizer` 完整构造路径，使用本地文件、`local_files_only=True`、`trust_remote_code=False`、原配置和原适配器。纯序列构造函数从固定 `common.py` 通过 AST 选出，保留原函数体和所需原全局量，包括 `build_sequence`、`build_head`、状态与选项渲染函数。

**原 `dataset.encode_rows` 整体函数没有执行，Torch tensor collation 没有执行。** 因而本结果的准确名称是“原 tokenizer 与纯序列函数复演”，不是完整 dataset tensor pipeline 或模型前向重放。输入参数保持原 RAW 状态、`max_len=1024`、`head_max_len=256`。

公开包保存源码、协议、摘要和逐行检查；不保存原始状态、输入 token 数组、原私有特征或权重。

## 32 行检查结果

每行都有七个不同、完整且顺序一致的选项 span，完整 head 长度均为 150。所有标记位置均为 `[49,60,76,91,106,121,137]`。七个完整 option token 长度为 `[10,15,14,14,14,15,11]`，实际 span 与未截断文本的编码逐项相等。没有额外的每选项 cap（`tokens_per_option=null`）。

序列长度为 381–846，均低于 1024；指令完整；每行 `state_tokens_dropped=0`。每行原 captured `marker_mask` 的七项有效标志都与当前七个标记相容，但这个 mask 只记录有效性，不能用于恢复历史 token 位置。

| 类别 | 原 return-bin 定义（basis points） | 标签数 | 原 child 预测数 |
| --- | --- | ---: | ---: |
| 0 | 低于 −10 | 0 | 20 |
| 1 | 至少 −10、低于 −3 | 5 | 0 |
| 2 | 至少 −3、低于 −1 | 8 | 1 |
| 3 | 至少 −1、低于 1 | 9 | 0 |
| 4 | 至少 1、低于 3 | 5 | 2 |
| 5 | 至少 3、低于 10 | 4 | 8 |
| 6 | 至少 10 | 1 | 1 |

第 0 类原预测 20/32、标签 0/32 的现象仍然存在。当前复演排除了本次已检查的顺序、标记和截断错配；它没有确定偏置的唯一成因，也没有测量 encoder 对候选位置的敏感性。不能由选项顺序检查通过推导模型表示本身正确，或反过来由分类失误推定标签一定错置。

完整逐行摘要在 `RESULT.public.json` 的 `row_records` 中。每行记录检查状态、当前输入摘要、当前 marker 摘要、长度、truncation 与 historical-token 比较不可用状态。

## v1 失败和 v2 修订

v1 作业 `1a2c4fb9929-49c7-1c958` 退出 1，持久化失败回执保存在 `REPLAY_V1_FAILURE.public.json`。原 tokenizer 构造在 `USE_TORCH=0` 环境中仍间接导入 Torch，触发审计程序自设的 `NO_TORCH_AFTER_TOKENIZER` 门；失败发生在任何逐行复演之前。它不是选项、标签或模型质量失败。原 v1 源码和协议完整保留。

v2 在执行前单独冻结协议，允许 tokenizer 的依赖导入，保留同一原输入、tokenizer、原函数、32 行、所有科学检查、网络限制、模型执行限制和 1 GiB cgroup。没有根据分类结果变更参数或数据。实际依赖为 Transformers 5.20.2、Tokenizers 0.23.1；间接导入的 Torch 为 2.13.0+rocm7.14.0。

v2 固定代码路径没有调用 encoder 或模型。Python socket 连接尝试和列明模型权重后缀的 Python open 尝试均为 0；CUDA 初始化前后观测为 false。Python audit hook 只覆盖其记录的 Python open 事件，不是原生 C/Rust 所有 open 系统调用的防护证明；CUDA 初始化观测也不是任意程序的 GPU 禁用证明。

## 实际执行和资源压力

v2 作业 `1a2c4ff065c-49c7-1c9d0` 权威终态为退出 0、完整输出持久化。执行请求 digest 为 `d60c3cc198be9ec5b15ec41a94fd9022861715d5c2d7e3f2f60847c17a08a6ea`；完整回执见 `EXECUTION.public.json`。

| 资源指标 | 实测 |
| --- | ---: |
| wall | 6.418750 秒 |
| CPU | 4.484355 秒 |
| memory.max | 1,073,741,824 B |
| memory.peak | 1,073,741,824 B |
| memory.events max | 1481 |
| OOM / OOM kill | 0 / 0 |
| 进程 RSS 峰值 | 944,152,576 B |

峰值等于 1 GiB 硬上限，且出现 1481 次 `memory.max` 事件。这满足声明的“不超过上限、无 OOM”门，但资源存在实际压力，**没有可声称的内存余裕**。这个 tokenizer-only 测量不能用来批准完整 encoder 在同一限额内运行。stderr 保留依赖导入时的 rocSHMEM/libnuma 警告。

## 下一步证据边界

本次没有重跑旧 116 个候选，也没有重跑已完成的 Torch PRICE 验证或容量诊断。若要补历史输入身份，只能依靠当时保存的编码张量或新的明确固定完整前向证据；不存在的历史 token bytes 不能通过本次成功补造。

若要分析候选位置偏置或 PRICE→ACT 路径，需要另外固定完整 encoder 和 pooled ACT 输入的合法执行协议及资源，不在本次 tokenizer-only 资格内。独立审查见 `INDEPENDENT_REVIEW_ZH.md`。本目录的逐文件大小和 SHA 由 `FILE_MANIFEST.public.json` 冻结。
