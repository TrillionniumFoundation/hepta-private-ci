# 固定 Pythia / 完整词表接入 Runtime Provider 的最小差异

## 固定对象与结论

这是公开 Runtime main 9524d53c1e885dc73cfe247a4ec5753f4298582a 的独立后续只读说明。7 件来源全文读取，身份见 SOURCE_IDENTITIES_V1.json；不改原跨仓审计，不导入模型、运行 Python、分词、测量性能或修改 owner/ref。

应优先复用真实 resident TorchProvider 路线，并增加独立的固定 Pythia field Provider 与 raw-output 类型。现有 QwenProvider 已证明源码上存在“完整模型→last-nonpadding 完整词表 tensor”的入口；它没有实现 Pythia，也没有动态 Cell field 或递归生成。新路线仍需正式 source/控制/owner 准入，不能继承旧 native88 的完整执行结论。[P01][P02]

本说明与 runtime_reconcile 正在做的 F32 raw sidecar 分工：sidecar 解决确定字节表示与版本化 durable control；Provider 负责真实 body/head 的输入、路由时刻、参数/别名范围和恢复。本轮不重复其实现。

## 1. 可复用的真实调用链

Session.open 建 PathPolicy/ArtifactStore，设置 CPU threads 与 grad-disabled，load_provider 并核 expected_model_id，保存 session receipt。load_provider 目前仅 sequential、laya、current100k_value、mit_qwen_reference；未知名称拒绝。[P01][P03]

Session.probe 的实际顺序是：

1. prepare_inputs 得 args/kwargs/meta，检查 examples 与累计 forward 预算。
2. 原父参数验证后，在 inference_mode 进入 temporary_patch、probe_context 和 hooks。
3. 调用 provider.forward 一次，验证 outputs tensor/finite。
4. 把完整 outputs 保存 safetensors，再退出 contexts 恢复参数/hook。
5. 写 research evidence；gradient/optimizer计数0，production_eligible 保持false。

它不是只回一个摘要或文本 token。ArtifactStore 保留 shape/dtype、文件SHA与 descriptor；query 的每页1024个值只是读取视图限制。一个 Pythia 单行完整logits 50,304×4=201,216 B、hidden 128×4=512 B，适合通过 tensor artifact 加 raw sidecar 交接，不能只用softmax/argmax代全字节。[P03][P04]

Qwen.forward 取 mask 的最后有效位置，调用 module(use_cache=False, return_dict=True)，返回 next_token_logits、input_ids、attention_mask。此模式可作结构参考，不能直接复用其BF16目标/外部reference或把Qwen输出标成Pythia。[P02]

## 2. 最小新增接口与具体约束

建议新增一个独立名字，例如 pythia14m_field_v1；该名字仅为此设计建议，不是已有已注册provider。

| 位置 | 最小差异 | 必须绑定/拒绝 |
|---|---|---|
| 新固定 provider 模块与 load_provider 分支 | 按固定本地checkpoint/config/tokenizer/loader加载真实Pythia；不下载、不自动安装 | 完整文件SHA、软件/loader身份、76参数完整清单、CPU/F32、128 hidden、50304 vocab、head无bias及确切名称；旧别名兼容不得靠猜测 |
| prepare_inputs | 接收固定完整 token prefix、mask/positions/EOS规则；初版batch1、use_cache=False | 类型、token范围、prefix/context/source、最大长度；独立累计token-position上限；不静默truncate、不把错误recursive prefix替换为gold |
| probe_context / forward | body一次；从真正head输入取得raw F32 hidden后才查固定gate；选择预绑定patch再执行原完整head | generation/model/body/gate/patch/kernel同一租约；路由只读hidden，不读target/golden；全部outside行保留父bytes |
| 输出/sidecar | 完整last-token logits与实际hidden/route证据、input IDs、fullhead/parent状态身份 | canonical LE F32与tensor descriptor各有身份，禁止把JSON十进值或schema hash冒充裸字节SHA |
| finally/owner交接 | hook移除、已修改参数恢复；异常保留原pending与尝试成本 | 所有76参数/别名状态前后验证、失败不授予恢复成功；未知终态只读原durable request，不自动重放 |

为了保持已审数值路线，初版可沿用实际完整 lm_head 执行形状，只在其 pre-hook 中读取当前 batch1 最后位置 hidden、选定三行，再让原 head 完成。它对该最后位置定义场；不能宣称同一次完整 sequence 输出的所有较早位置也分别经过各自gate。若将来需要每个位置都实现W(h_t)，必须为每位置路由与head实现另立合同和预算。

不能简单把 Session.probe 的 patch_id 当动态field：原 temporary_patch 在 body forward 前已经安装固定替换。动态field要求在同一请求的真实hidden出现后选patch；新增Provider若使用pre-hook，必须防止普通captures/interventions/generic patch_id改变固定语义，或给这些组合另做明确版本化拒绝/合同。[P01][P03]

## 3. 现有 patch/存储门可以用到哪里

patches.edit_tensor 的 replace_sparse 会先复制父tensor，在选中坐标写入显式值，最后只把选中支持复制回父dtype；因此outside父字节保持是源码中的真实机制。Pythia三行384值可表达为此操作。一般算术add/low_rank不能代替预存绝对F32候选，避免引入新的构造与RNE。优先从固定raw/safetensors载入实际384词并逐字检查，不经过近似十进重构。[P05]

但 Session.patch 保存的是完整目标parameter replacement，而不是1536B稀疏文件。完整头为6,438,912元素，F32 payload25,755,648 B；它低于现有max_patch_elements=16,777,216和256MiB单artifact门。代价因此含整头clone、转换、hash、保存/恢复；不能用“只改384词”推断当前调用只读写1536B。[P03][P05]

inspect 的 max_capture_elements=4,194,304 不能export整个50304×128 head，但可选三行。这个门与 patch工作集、artifact bytes、raw输出分页是四个不同限制，不能因一个门拒绝就断言所有完整词表路径不可用，或偷偷抬高旧门。[P03][P04]

tensor_sha256 计算 canonical dtype/shape metadata 后接tensor bytes；本研究已有裸F32 SHA是不同域。新adapter应同时记录raw与typed identities，并证明对应关系；不能直接把两个不相等digest判候选漂移或伪称同值。[P05]

## 4. 还须补充的资源与生命周期口径

Session默认max_forward_examples=160，累计160不是token-position上限；prepare_inputs的成本在计数之前发生。固定prefix长度、positions的reserved/invoked/returned/validated要在新Provider合同中明确，失败不推定实际调用0。新的CPU/RSS/whole-child成本仍来自已有owner终态，而非只报model_forward_seconds。[P03]

Rust WeightWorkerProfile默认max_requests_per_session=128，准入范围1..512，allowed_providers必须显式配置。128个独立probe再加open/close已经超过默认128 request；不能把forward_examples160误当RPC请求额度。固定88 probe加有限setup可在该额度内规划；若另做128配对，必须预先精确列RPC总量并由现有owner准入相应profile，不能为了凑预算暗改batch/kernels。[P07]

profile同样固定host、python executable、worker/package SHA、input roots、session output roots、CPU/lifetime/request。它不会自动下载或安装。此note不更改当前profile或给予生产权限。代码升级后 backend/package identity变化，旧未完成ledger必须按原版本只读恢复；新provider使用新的独立admission。[P06][P07]

PathPolicy.bound/ArtifactStore.ref 是可复用的文件绑定，但“核SHA再按路径load”仍依赖owner对固定来源的写入控制；新的checkpoint/patch加载需保持明确的前后identity、实际读取预算和原参数完整恢复证据，不能将外部来源稳定性当隐含保证。

## 5. 最小具体验收对象

下一源码包只需固定Pythia Provider、闭合其schema、连接既有raw sidecar，并列一个原请求的消费链；无需重写torch、通用Q24 Cell、整个Rust linear或另造训练器。可审的首个目标是：在同一受限运行环境，真实prefix的一次body→固定hidden route→原fullhead，输出全raw logits/hidden；从现存固定候选字节装载、保留outside与全76参数恢复、终态/cost原样记录。独立literal/故障控制与真实有限调用如何准入由Root后续冻结，当前一个都未执行。

这样关闭的是新的真实模型/field执行接口。质量Outcome仍需相应任务的完整词表、原margin与保持阈值、递归EOS或独立新输入证据；有限history成功不能自动迁移。也不意味着整个历史LLM参数可由终端答案识别。

[P01]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/providers.py
[P02]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/qwen.py
[P03]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/session.py
[P04]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/artifacts.py
[P05]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/patches.py
[P06]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/PROTOCOL.md
[P07]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/src/mcp/weight_config.rs
