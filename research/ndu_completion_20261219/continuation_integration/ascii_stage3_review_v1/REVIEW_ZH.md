# ASCII/FSA Stage 3 独立源码审查

## 结论

修正版 Stage 3 v2 没有剩余的源码阻断项。此结论只覆盖下列精确来源身份和静态推理；实际固定 tokenizer 准入、真实 CPU processor/warper/config merge preflight、首次真实生成仍待运行证据。本次审查没有发起远端任务、模型调用、GPU 运算、标签读取或重复既有纯边界测试。

原 Stage 3 manifest `b5c966e131d938ce2e32098489c7758fc486af3e42652d5911c053a89407587f` 保留为曾被阻断的历史版本，不能当作已经通过。复核通过的修正版 manifest 为 `a952da8838f8965287fb8a925e4b8a6f1e66d8c3867f4d84e45dab3d9a5e67ac`，六个文件的长度和 SHA-256 均已逐项核对。

## 发现并关闭的配置继承问题

独立审查在官方 Transformers 4.51.3 的 `_prepare_generation_config` 找到实质边界：当模型配置标记版本不小于 4.50、调用未明确关闭模型默认值继承时，fresh GenerationConfig 中等于全局默认值的字段仍会被模型对应非默认值替换。因此构造器内显式写 None、False、0 或 1 并不等于排除 suppress、stop strings、额外 warper 或归一化等模型配置。

旧版实际 `model.generate` 没有指定这一控制参数。v2 在唯一实际调用明确传 `use_model_defaults=False`，关闭该默认继承路径。固定 decoder-only 输入不使用 decoder-start token；BOS/EOS/PAD 在请求配置中明确设置。

新增 mandatory CPU preflight 直接调用真实 `GenerationMixin._prepare_generation_config`，而非重新实现合并算法。配置专用 shim 只持有 generation_config，不实例化模型、不加载权重。正对照确认 suppress_tokens、stop_strings、min_p、renormalize_logits 四项确会被默认路径继承；隔离对照要求关闭继承后的完整 to_dict 与原请求一致，且没有剩余模型 kwargs。该检查的源码已经审过，真实依赖执行状态仍为 pending。

## 生成与观测链核验

| 方面 | 源码结论与边界 |
|---|---|
| 真实处理顺序 | 官方 4.51.3 在 custom processor 合并后追加采样 warpers。当前有效链为 ASCII mask、temperature 0.7、top-k 20、top-p 0.8；新配置隔离参数防止被模型默认值扩展。fresh 配置的 min-new-tokens=0 对合法后续步骤不阻止 EOS。 |
| 单次调用状态 | PreparedDecode 在再次验证及 dispatch 前置 used 标志，第二次调用拒绝；调用后先记录 generate 返回，CUDA 路径显式同步，再调用持久化回调，之后才执行输出验证。回调的实际磁盘可靠性仍由 actor 审查负责。 |
| 真实 suffix | 每次 processor 从实际 input_ids 中逐项验证完整冻结 prompt 前缀，再对真实新增 token 重放 FSA；没有用计划文本代替 committed tokens。prompt 输入被 clone。 |
| EOS 与预算 | 每个普通 token 至少推进一个合法 ASCII 字节；只有恰到输出长度时允许 EOS，且 EOS 后不得出现 token。n 字节最多 n+1 个生成 token（含 EOS），输入域 n≤63 对应至多 64。缺失 EOS、提前 EOS、超长或 prefix 改变都会失败。 |
| 固定 tokenizer | 绑定 Stage 2 的精确文件、ByteLevel 字节表和 live backend contract；完成时再次核对整段 tokenizer decode。不是先独立 UTF-8 解码各 token 再拼接。实际固定文件准入尚未执行。 |
| 实际最终分数 | 官方 _sample 将 processor 完成后的同一 score 行写入返回 scores，再据该行 softmax 抽样。adapter 绑定实际生成 suffix 的每个 token、每个返回 score 行与对应步序。 |
| 完整有限支持 | 保存全部有限 score 索引并要求属于当前实际 suffix 的 FSA 可行集，没有人为截到 20 项。真实 top-k 用严格小于阈值去除，因此 ties 可保留多于 20 项；当前代码完整保留这一情况。 |
| 非有限值 | 合法候选原分数及除以 temperature 后的值必须有限；最终行只允许有限值或负无穷。选中 token 必须在保存的有限支持中。失败直接保留失败路径，不修补或换生成器。 |
| Canonical 统计 | 原 binary32 scores 精确提升到 binary64，再由冻结 uncertainty_observation.py 重算所有统计。EOS 保留和验证，initial 聚合只使用实际非 EOS 步。结果是确定的观测统计，不宣称 GPU multinomial 的逐位概率或语义后验。 |
| 目标隔离 | adapter、preflight 与 tokenizer 准入只处理 mask、prompt、模型配置及实际输出。所审文件没有 sealed target 路径或标签读取。actor 的全目录/输入/成本隔离仍须下一阶段独立审查。 |

固定链的 FSA 约束是逐步限制后的生成分布，不等于原模型在完整可行输出语言上的全局条件分布。格式有效性也不证明语义正确率、NDU 改进或控制器有效性。

## 尚需运行证据的 gate

1. 按固定文件长度、完整 SHA-256 和实际 tokenizer 实现执行 Stage 2 admission。
2. 在真实 pinned libraries 下执行 Stage 3 CPU preflight，包括实际配置合并隔离、真实 mask/warpers、最长字节路径和非法接口拒绝。
3. 下一阶段 actor 必须将这些 gate 放在任何权重加载或模型调用前，保存失败和成功 receipt；绑定这版源码后才可按 root 单独授权发起唯一远端 request。

既有 11 个纯 FSA、7 个 synthetic admission、4 个纯 adapter boundary 结果只按原 receipt 引用，没有重跑；它们不能替代上述实际 gate。本次没有扩大测试范围。

## 来源

源码身份见 SOURCE_MANIFEST.json。官方上游代码通过 GitHub connector 以 tag v4.51.3 取回，不依赖未成功的 raw URL 浏览请求：

- [generation/utils.py](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/utils.py)：Git blob `95d211cd5e31d79d4c926f78452fb5662f5125cf`；本地完整只读副本 SHA-256 `dc9044d10c00abe7d341f2e777fb623925ff59dda2c1d814ecc7d6a685ad2ee1`，且 Git blob 身份另行核对一致。
- [generation/configuration_utils.py](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/configuration_utils.py)：Git blob `c743480d786b71a7dcf2e8f8896db69dba588851`。
- [generation/logits_process.py](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/logits_process.py)：Git blob `16c04478f08a64bbd1b65af5e720f1470940833b`。

这是独立源码和数学边界审查，不是新的实际模型实验报告。

