# Laya 五类行为身份的来源核对与剩余缺口

本次目标是判断 representation、Reset、observation law、numeric profile 和 data 五类身份，能否由现有真实材料闭合。已先读取既有源码、配置与回执，再针对明确缺少的 tokenizer、训练 job、冻结数据和 capture 字节做只读核对。没有新增模型 forward、训练或服务/行情修改，没有重新读取 73 个原始行情前缀。

**结论：真实历史数据与已保存的编码输入现在有完整、可核对的字节身份；仍不能生成一个完整的当前 live BehaviorContext。** 主要剩余证据包括未记录的数值执行设置与相关依赖、实际 loader 对完整语义对象的重建，以及需要单独绑定的 native 状态端口。原先发布的 partial context 保持不变，没有用占位 SHA 或单一源码 SHA 填满字段。

## 1. 必须保持分开的三种身份

| 上下文 | 已有证据 | 不能由它推导的内容 |
|---|---|---|
| 2026-11-04 历史训练候选 | 精确 candidate、base、adapter、job、32 条 PRICE 训练行；候选记录 40 条 ACT 训练行；torch/ROCm/gfx1150 和实际 HIP 加载回执 | 完整历史数值镜像、当前 live 环境、独立未来效果 |
| 2026-12-20 既有 480 行 capture | 同一 adapter；固定顺序、batch 1、EVAL_NO_GRAD；已曝光 PRICE 行；输入/激活/输出字节和部分真实数值执行设置 | 历史训练的逐位执行身份、跨运行逐位复现、fresh heldout |
| 当前 live 运行 | 本次没有新增 live forward 或服务状态观察；既有公开状态快照另有明确观测时间 | 不能把两组历史回执拼成当前正在执行的完整上下文 |

候选 adapter SHA-256 为 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0；base SHA-256 为 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204。完整复合身份、候选与配置来源见 IDENTITY_GROUNDING_PUBLIC.json。

## 2. 五个字段各自的准确状态

### representation：冻结输入可以精确绑定，在线重建仍有依赖缺口

已核对 tokenizer.json 的全部 34,363,188 bytes，SHA-256 为 609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f；502-byte tokenizer_config 的 SHA 为 424b69444bf7b5809dc2cd2e36d0bd71b8055124dd24274d6db3c655d38205e7，均匹配固定 base 清单。

源码确定了原始因果报价字段顺序、相对时间与 bid/ask 字符串、最多 1024 tokens、256-token 问题头、七个选项、拒绝静默截断、五个模型输入 tensor、marker 读取、首 token 的 ACT pooling，以及原始 PRICE 概率向 ACT 传递的四个置信度特征。detach 只影响梯度，不切断数值依赖。480 行的已编码输入 payload 已全部核对。

因此，可以精确描述“这些已保存编码输入”的历史诊断接口。不能据此宣称未来重新 tokenization 必然逐位相同：历史 capture 没有记录实际执行的 tokenizer backend class 及其实现依赖身份。loader 对 Transformers 5.20.2 与 tokenizers 0.23.1 的条件判断只是源码条件，不能冒充历史实际执行版本记录。

### Reset：已明确分层，不能简单写成“不适用”

可见 Laya 单行前向没有跨样本 recurrent hidden-state 或 Reset 参数。但输入之前存在实际历史窗口规则：

- 从新到旧选择因果可用报价；
- 原始或已选点间隔超过 30 秒时，截断为最近连续后缀；
- 已选点至少间隔 10 秒，最多 24 点，构造行至少需要 6 点；
- live 输入还要求最后报价在 5 秒以内；
- 不插值、不复制报价填补断点。

源码和数据均标记 CONTIGUOUS_SELECTED_SUFFIX_V2。因此，Reset 身份应包含“quote→row 的窗口重置法则”和“固定 row→Laya 前向的限定无循环状态接口”两个层次。后者不适用 recurrent reset，不代表前者没有 Reset。

外置 native_neuron/bootstrap、First-Passage、Belief 和 Continuation 的配置与状态生命周期没有由此绑定。它们不能继承 Laya 的局部 stateless 结论，也不能因为已有 native binary SHA 就被宣告具备完整数学状态法则身份。

### observation law：PRICE 标签语义有来源，原始来源与 ACT 证据有边界

已读源码明确：主要 horizon 为 300 秒，以锚点后 horizon 到期时及其后 5 秒内的有效 observed mid 作为结果，并按冻结 cutoff、可用时间和缺口规则筛选。源代码按顺序计算：

\[
target\_scaled=10000\,(mid_{out}/mid_{ref}-1)/100.
\]

分类时使用 target_scaled × 100，以 -10、-3、-1、1、3、10 bps 为边界并执行 bisect_right。原始 PRICE Brier/CE、外置 PRICE 校准和 ACT/ESCALATE 的父模型答案正确性语义彼此区分。ACT 不是 BUY/SELL，也不是交易许可。

512 个冻结样本中的 input identity、记录的结果类别与对应 capture 绑定可由字节重建；这没有独立证明原始来源真实或完整。73 个原始行情 prefix 的 payload 本次没有重读。40 条 ACT 训练样本也未在这里完成完整来源与重合核对。对未来观察或闭环收益不能直接使用这份历史 PRICE 标签身份。

### numeric profile：已有真实运行记录，仍是明确的子集

既有 capture 实际记录 Python、torch 2.13.0+rocm7.14.0、ROCm 7.14.60850、NumPy 2.4.1、gfx1150、线程数、float32_matmul_precision=highest、cudnn benchmark/deterministic 标志、关键运行文件 SHA，以及实际加载 HIP 库 SHA。已读回的 tensor 记录显示整数输入/掩码和 FP32 的 scorer、ACT 激活及 logits；入口为 batch 1、EVAL_NO_GRAD。

但原回执明确声明：

- full_image_identity_claimed = false；
- historical_training_word_identity_claimed = false；
- cross_run_bitwise_output_identity_claimed = false。

它没有把 autocast enabled/dtype、确定性算法开关、attention/backend 选择或完整相关数值依赖集合记录为运行字段；关键镜像列表也没有包含执行中的 Transformers/tokenizers/safetensors 实现身份。输出是 FP32 不足以反推全部中间数值规则。现在读取默认值无法补写历史未观测的状态。

这不是要求对整个操作系统做无限追溯，而是拒绝把已明确限定的关键文件子集写成完整数值执行身份。应对选定的新评估进程实际记录所需设置与相关依赖，再由 loader 读回，而非把本次历史记录扩大解释。

### data：历史固定数据身份已闭合；未来有效性与 ACT 重合未闭合

本次独立只读核对：

| 项目 | 结果 |
|---|---:|
| 冻结 dataset 文件 | 6,280,109 bytes |
| 样本数 | 512 |
| PRICE 训练选择 | 32 行 |
| 已曝光 PRICE capture | 480 行 |
| 核对的 capture payload 文件 | 6,241 个 |
| 核对字节量 | 30,615,774 bytes |
| payload SHA 一致 | 全部 |
| 重建的 input_id / target_class 与绑定 | 一致 |
| 480 capture 与 32 PRICE 训练行 | 不相交 |
| 与 40 ACT 训练行的重合 | **未验证** |

dataset 文件 SHA-256 为 3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9，canonical dataset identity 为 9ae0f8597c56dff220d8f4e8fdfc36222a8eaa02a9e4dfcbfc979eb213d9581d；capture manifest SHA-256 为 137ffc6f3bc65253f8e7bcec0f9206c2f1f94f555fc771336d4989cceee23cb5。

**“与 32 条 PRICE 训练行不相交”不等于“与所有训练不相交”。** 480 行已被先前研究曝光，不能标成 fresh heldout，也不能仅因字节重建成功就认为证明了原始来源或统计独立性。HISTORICAL_DATA_READBACK_PUBLIC.json 保留这些边界，不发布 row values、原始行 ID 列表或私有目录。

## 3. 下一步需要的具体证据

首先选择一个明确目标：历史冻结 PRICE 诊断、历史 ACT 诊断，或新的未来闭环评估。其数据角色、输入边界、数值设置不能混合。

对于完整的新执行上下文，loader 应能从实际对象重建 representation/reset/observation/numeric/data 的完整规范对象并重新计算 SHA。当前 typed adapter 检查 SHA 字段一致性，不会自动证明这些外部对象已经完整。需要补齐上述未记录的执行设置和相关依赖；若使用 native 状态端口，还要绑定其实际配置与生命周期。

若目标是未来效益，必须另有冻结、独立预留并审计曝光情况的数据与结果。若目标包含 ACT，则必须补充 40 行 ACT 的身份与 overlap 审计。历史字节证据可以减少重复采集和无效实验，但不能把尚缺的证据改名为已完成。

## 4. 审计方法与文件边界

本次执行了元数据读取、源文件及 tokenizer 散列、冻结行的确定性字节/身份重建、既有 capture payload 散列比对；模型 forward 与训练次数均为零。原始数据前缀没有重复扫描，线上服务和发布过的文件没有修改。

IDENTITY_GROUNDING_PUBLIC.json 是证据及缺口清单，HISTORICAL_DATA_READBACK_PUBLIC.json 是经过删减的读取结果。它们不采用完整 BehaviorContext schema，不能被当作准入对象。所有公开字段为来源标识、内容 SHA、语义规则、计数或边界说明，不包含私有路径、报价值、账户、订单或凭据。
