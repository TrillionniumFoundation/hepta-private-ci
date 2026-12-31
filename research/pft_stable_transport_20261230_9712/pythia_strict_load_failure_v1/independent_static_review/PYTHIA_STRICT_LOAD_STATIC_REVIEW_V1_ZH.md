# Pythia 14m 首次实际严格加载失败：独立只读审阅与官方源码兼容性证据

## 1. 结论和证据边界

本次正常 Colab 实际已完成一次公开 checkpoint 获取并通过固定长度与 SHA-256 核对；科学子进程完成了配置构造、模型构造、CPU/F32 转换和 safetensors 读取，随后在 `model.load_state_dict(checkpoint, strict=True)` 失败。前向调用、处理 token 位置、候选构造、优化器更新均为 0。该事实不是“未加载过模型”或“零权重工作”：模型已经构造，checkpoint 已经反序列化；失败的严格加载可能已复制部分匹配参数，其数量未知。

原错误类型为 `RuntimeError`，具体文本被旧 runner 改写为 `see_private_controller_log`；科学 stderr 为空，科学 stdout 只保留摘要。这里没有恢复出的 missing/unexpected/shape 明细。因而不能把一个合理解释写成此次实际异常已经确定的原因。

独立静态审阅找到一个可以直接修正的版本不兼容：实际执行所绑定的官方 Transformers 5.24.1 GPTNeoX 类将输出头注册为 `lm_head`；原 runner 仍检查 `model.embed_out`，并向完整参数预期快照写入 `embed_out.weight`。官方 5.24.1 转换表明确注册了旧前缀 `^embed_out\.` 到 `lm_head.` 的重命名。旧 4.40.0 类使用 `embed_out`，与原 config 内记录的版本一致。此迁移有官方源码依据，但实际 checkpoint 的完整键、dtype 和形状尚未保留；“它恰好只差这一键”仍是下一次新协议必须核实的条件。

本审阅仅读取现有 JSON、日志和公开源文件；新执行的是标准库 AST/元数据分析，未 import ML 库、未实例化模型、未开 checkpoint、未下载权重、未调用 forward、未运行原资格或原科学 runner。原失败结果保持失败。

## 2. 实际失败边界

固定公开对象为 `EleutherAI/pythia-14m`，revision `f1545025bb394553a7f4e547db0874886f05ef9c`，文件 `model.safetensors`，28,143,920 B，SHA-256 `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1`。实际 fetch 回执记录 1 次 acquisition、2 次 HTTP open、1 次 302 跳转及最终 200，27 次完成写入，最终响应应用层读取与独立复核各 28,143,920 B；没有自动重试、Range 或续传。中间响应正文未读取，不代表 TLS、响应头及物理网络开销为 0。

| 阶段 | attempted | completed | 解释 |
|---|---:|---:|---|
| config 构造 | 1 | 1 | 已完成 |
| GPTNeoX 模型初始化 | 1 | 1 | 已分配/初始化模型 |
| CPU/F32 转换 | 1 | 1 | 已完成 |
| safetensors load | 1 | 1 | 已读取 checkpoint tensors |
| strict state load | 1 | 0 | 抛出 RuntimeError |
| 全部前向调用 | 0 | 0 | 尚未创建 Evaluator |
| 候选构造 | 0 | 0 | 原 4 序列/32 保护前缀门未评估 |

冻结 runner 的加载位置为 244 行；getter/输出头检查位于 250–258 行，完整 parent 参数快照在 260 行，Evaluator 在更后面。旧失败先于所有这些后续门。`quality_admission=NOT_EVALUATED`、`scientific_gates_passed=null`、`finite_protected_greedy_replay_passed=false` 不可改写为条件通过。

收到的归档仅包含 11 份 JSON/日志，共 18,021 B payload，另有归档目录说明；没有 F32/NPZ/NPY 数组，也不包含 checkpoint。不存在可继续执行的数组门审计。Python audit guard 记录网络尝试 0、子进程尝试 0、异常权重路径尝试 0、准许 checkpoint open 1；它是源审和 Python 事件的辅助记录，不是操作系统级无网络形式证明。

关键实际身份：

| 原件 | B | SHA-256 |
|---|---:|---|
| OPERATOR_RESULT.json | 20289 | efc2c7c630317666aef6bee4925e3b14431f913898eeda15fabbed3698d94014 |
| RESULTS_ARCHIVE.zip | 21427 | 40f12f34d8dba96b9a555b9b279d58dbf36d4992d4b84f79d6d4f364f85830dd |
| science/science/RESULTS.json | 5372 | 6f205b740b030562db13b3a6e57a1b510031cbdffc585cd92ed03975b49c3d70 |
| fetch/FETCH_RESULT.json | 2659 | 3de5372bcd13532dcb1c451e1f91c183894570a5953876e14907fe63c87a601c |
| science/OFFLINE_GUARD.json | 903 | dd6cc0ee10e792bf1843ea5c90193c28a1bba800ea1749530b3540ba9aa67d91 |

原件未改。历史另一 fetch 仍为 UNKNOWN，当前成功获取并不证明历史作业未执行，可能重复的获取成本不能抹去。

## 3. 官方输出头迁移及 raw strict load 的差异

### 3.1 实际类的两个 SHA 已逐字节对齐

从官方仓库读取的 5.24.1 model/config 文件分别与本次 actual 记录的类源 SHA 完全相等。其余官方版本文件仅是静态版本参照；旧 actual 没有记录它们的运行时文件 SHA，不能把 tag 上的字节直接称为已执行字节。

| 官方来源 | B | SHA-256 | 与 actual 的关系 |
|---|---:|---|---|
| v5.24.1 modeling_gpt_neox.py | 26557 | 9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae | actual class pin 精确相等 |
| v5.24.1 configuration_gpt_neox.py | 4079 | 96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2 | actual class pin 精确相等 |
| v5.24.1 conversion_mapping.py | 156565 | 6e4085f1c941c55b4d12cdddcbb6134a683fe3639af853988bcb1c026ac2d88c | 官方版本参照 |
| v5.24.1 core_model_loading.py | 96699 | bc6889c76ac9826f8f509a4b896312e1fa1774876636cc6d2eba4aa87811f209 | 官方版本参照 |
| v5.24.1 modeling_utils.py | 279723 | 13cfe87b11350fd7f7397130ab72246513ed95615db04086dc2ae9807636e9e4 | 官方版本参照 |
| v4.40.0 modeling_gpt_neox.py | 64897 | fc61c702968b0a72bb13d091dbd185cfc834904be802da12daa0bdbee37a3742 | 历史源码参照 |
| v4.40.0 configuration_gpt_neox.py | 8974 | e3ea66370cc75993093581ec6606099967d75583902df72c3bbed4a7d06c5976 | 历史源码参照 |
| PyTorch v2.14.1 module.py | 128414 | d139fc1dc9adb172c208b8b470fc405d8037612c0f08768d275c5bbcc284b9c9 | 官方版本参照 |

原始 Git blob SHA、URL 和完整文件位于独立身份清单与私有证据包。引用：[当前 GPTNeoX](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/models/gpt_neox/modeling_gpt_neox.py)、[旧 GPTNeoX](https://github.com/huggingface/transformers/blob/v4.40.0/src/transformers/models/gpt_neox/modeling_gpt_neox.py)、[当前配置](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/models/gpt_neox/configuration_gpt_neox.py)。

当前 `GPTNeoXForCausalLM` 385 行构造 `self.lm_head = nn.Linear(hidden_size, vocab_size, bias=False)`，390–394 行 getter/setter 访问该字段，446 行 forward 调用该头。旧 4.40.0 在 966 行构造同形状、无偏置的 `embed_out`，972 行 getter 返回它，1048 行 forward 使用它。两处头构造表达式在去掉属性名后 AST 相同。

当前 [conversion_mapping.py](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/conversion_mapping.py) 417–419 行为该确切类注册一条 `WeightRenaming`。这不是任意前缀猜测。`get_model_conversion_mapping` 还可附加全局 legacy `LayerNorm.gamma/beta` 映射；这些名称不在所审 GPTNeoX 构造出的参数名称内。存在全局 legacy 规则不构成忽略其他实际差异的授权。

`WeightRenaming.convert` 在 [core_model_loading.py](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/core_model_loading.py) 1160–1197 行保留原 tensor 对象并改字典键，本任务不启用 quantizer，因此该迁移本身不改变数值。HF `from_pretrained` 在 [modeling_utils.py](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/modeling_utils.py) 4411 行取转换表并传入加载配置。原 runner 没有调用该入口，而是直接调用 PyTorch `load_state_dict`。所审 GPTNeoX 和 PreTrainedModel 类均没有覆写这两个 raw state-load 方法；PreTrainedModel 的首基类是 `nn.Module`。不能假设 raw strict load 自动采用 HF 的转换表或 ignore-key 规则。

### 3.2 为什么 strict 失败不等于零复制

[PyTorch module.py](https://github.com/pytorch/pytorch/blob/v2.14.1/torch/nn/modules/module.py) 在默认 `assign=False` 分支的 2500 行执行 `param.copy_(input_param)`，递归完成后才在 2626–2646 行聚合严格 missing/unexpected 信息并抛错。该顺序允许前面匹配参数已经被复制，而整个调用最终失败。本次没有逐 tensor copy 事件，故实际复制数量为未知，不能写 0。

## 4. 全参数名称与 dtype 的可证范围

固定 config 为 hidden 128、intermediate 512、6 层、vocab 50304、attention_bias=true、tie_word_embeddings=false。标准线性层、Embedding 和 LayerNorm 的参数图给出 76 个预测键、14,067,712 个标量参数。独立标准库脚本比较了八类共享构造表达式的 AST；当前和旧版这些构造相同，输出头构造也相同，仅注册名称不同。完整预测 roster 保存在 `STATIC_SCHEMA_ANALYSIS_V1.json`。

| 参数组 | 键数 | 每键形状 |
|---|---:|---|
| 输入 embedding、输出 head | 2 | 各 (50304,128) |
| 最终 LayerNorm | 2 | 各 (128,) |
| 每层两个 LayerNorm 的 weight/bias | 4 × 6 | (128,) |
| 每层 QKV weight/bias | 2 × 6 | (384,128)、(384,) |
| 每层 attention dense weight/bias | 2 × 6 | (128,128)、(128,) |
| 每层 MLP 上投影 weight/bias | 2 × 6 | (512,128)、(512,) |
| 每层 MLP 下投影 weight/bias | 2 × 6 | (128,512)、(128,) |

旧版 attention bias/masked_bias 与 RoPE inv_freq/cos/sin 缓冲区显式为 `persistent=False`；新版两个 RoPE buffers 同样不持久。此源码事实不能替代实际 `state_dict` 枚举，也不能据此删除实际 checkpoint 中的额外项。新门仍须完整比较实际 current-model roster 与 checkpoint roster，遇到任何其他差异停止。

配置中的 `torch_dtype=float16` 是配置意图，不是实际 checkpoint dtype 清单。文件总大小也不能证明 dtype。原 strict-copy 语义允许 source dtype 与目标 dtype 不同；若新的明确协议限定 checkpoint 为 F16 或 F32，模型为 CPU/F32，应记录每个 tensor 的实际 source/target dtype 并检查精确形状，不能误加“source dtype 必须等于 F32”。有限 F16 值向 F32 的表示提升是精确的，F32→F32 也是恒等；仍应单独处理非有限值、signed zero 和实际 copy 的字节后验。这里没有观察任何实际 dtype roster，也没有证明跨 Transformers 版本的 forward 数值等价。

## 5. 下一次条件严格运行应落实的最小修复

唯一已发现的类级官方重命名足以支持一个受限的兼容策略：先枚举两个真实完整 schema；只有键集合已经完全一致，或确切的 `embed_out.weight` → `lm_head.weight` 是唯一差异、目标键原本不存在、映射单射且满射、所有 shape/dtype 门满足，才准入。任何其他键差异、shape 差异、碰撞、非法 dtype 或异常值应记录后停止。不要用 `strict=False`，不要补随机缺失参数、静默删除缓冲区，也不要通过注册 `model.embed_out = model.lm_head` 添加别名来回避状态名称问题。

| 原 runner 位置 | 必要处理 |
|---|---|
| 244 行 raw strict load 前 | 保存完整 schema、差异、映射与碰撞检查，再只调用一次 strict=True |
| 250–254 行输出头门 | getter 必须等于当前模型真正注册的 `lm_head`；验证唯一参数名、无 bias、形状及 embedding 存储不共用 |
| 258 行 parent F32 head SHA | 继续保持原确切身份门，不能因兼容迁移跳过 |
| 324 行 expected_state | 更新真实 key `lm_head.weight`，保留完整非编辑 state 比较 |
| 47 行 forward pre-hook | 已作用于 getter 返回的真实头；保留与注册模块一致的检查 |
| 322、361 行写回/恢复 | 已使用同一个 head 对象；继续验证所有其他参数、恢复 parent 和清理 hook |
| 异常处理 | 保存受限 schema 与完整可审异常细节，不能再把唯一错误内容替换为不存在的日志指针 |

应把 schema 诊断与新条件科学入口放在同一次模型生命周期中，strict 成功后才进入原 4 条目标序列、32 条拟合保护前缀和 1 个候选的门。静态源码或 tokenizer 预检通过均不证明模型兼容；新的通过也只适用于该固定版本、权重、输入和有限保护集，不扩展为完整语言模型恢复、未知保留任务或多节点效率结论。

## 6. 实际成本与未知项

| 范围 | 完整子 CPU 秒 | 完整子 wall 秒 | peak RSS KiB | 终态 |
|---|---:|---:|---:|---|
| fetch child | 0.410170 | 0.868307106 | 26384 | exit 0 |
| science child | 14.801436 | 19.399756367 | 484416 | exit 1 |

两子进程均已正常 wait/reap，terminal_unknown=false，没有 kill。监督进程另报告写回执前自身 CPU 0.262316429 秒、wall 20.458692515 秒；后者覆盖子进程时间，不可与 child wall 相加。科学 RESULT 内部 18.076127991 秒是阶段内前缀，不应再次计入完整 child。价格、完整 provider/controller CPU、物理网络 bytes、所有 mmap/缓存实际 I/O 未独立计量，不能从逻辑文件 bytes 推出。

本审阅的 AST 分析成本独立保存在分析结果，不计为模型实验成本。保存了输入前后 SHA，源和原失败证据未改变。运行时代理另外完成的 156 项 postrun 核对是另一份记录，本报告没有重跑它，也不将它合并成模型科学通过。

## 7. 尚未闭合的具体事项

当前已闭合的是官方输出头迁移的静态依据、两个旧 head 名称在 runner 中的确定修复位置，以及原实际失败发生在任何 forward 之前的边界。尚未闭合的是实际 checkpoint 的完整 schema 与当前模型是否满足唯一兼容条件、严格加载是否成功、真实自回归目标/保护门是否通过。原 RuntimeError 的具体文本已经缺失，不能事后伪造；下一次成功或失败都必须作为独立新结果保留。
