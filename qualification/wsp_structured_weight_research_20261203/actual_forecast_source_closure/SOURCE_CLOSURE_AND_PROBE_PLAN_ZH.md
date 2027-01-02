# 两条实际预测的来源闭环与 Laya 参数依赖诊断方案

状态：源审与原件恢复完成；本方案尚未执行分词、模型构造或神经前向。它针对两条已经看过的真实历史输入，不是新的留出集，也不提供收益改善结论。

## 1. 已闭合的行为身份

两份已封存 REQUEST 和 FORECAST 的 `model_id` 都是 `gpt-6-luna`，实际 CLI 控制字段为 `openai/gpt-5.6-luna`。这不是从名称猜测：两份原 `heptatrader_paper_driver.py` 的 `openclaw_model_ref` 都显式定义该映射。完整历史文件分别为 58,362 B / `2a047583b092bde6c3112581b61ca18f826d5c52485bbc8f9a02f1971747bfbb` 与 79,159 B / `73cfe8f036acf80dde8b42bd235c40f2cd79f2a92fc896b6d068216a60187d42`。

两次注册 manifest 分别为 `31de33ba94b1244f801f5018a362fb95297c1957c1b29add9ee78254a60fdc62`、`809118ca36c137b89e1507f8831e2f2b71ae12424828ab3febf36e6beb834781`。它们与之前真实 reward 中声明的 producer manifest 逐字相同。此次仅普通只读访问这两份明确注册目录以及已知 Laya release 内的源码，没有重新运行交易程序、调用模型服务或扫描其他 episode。

两份 BTC economics 包装器的 SHA 分别为 `b9e18cd97fb3ad6345a67a9b53ac6229ee48a0e0b707e02765b54dd4969d04e2`、`9bbf6614ba00f3c1e8bd1d4efa31a31d7617939be96107ae64c2b6306750f500`。在平仓位分支，程序将最后 24 条报价变为 `{t,bid,ask,mid}`，以固定 prompt 调用原 CLI；只接受单一 JSON envelope 中的五个 provider 字段：`action, confidence, rationale, expected_move_bps, horizon_sec`。随后在同一 dict 上添加本地 `issued_at_ms, available_at_ms, reference_mid, input_sha256, model_id, forecast_schema`。因此本地完整 forecast 的部分字段是包装器构造的，并非 provider 独立返回。

原 `Capture` 在模型函数真正返回后，保留返回对象的强引用，记录其 `id` 和完整 canonical digest；在原 `prepare_send` 上下文、原 `atomic_json` 成功写入 `OPEN/PREPARED` 后，要求 `entry[0] is decision` 且 digest 未变，才记录 COMMAND_BINDING。两个历史 Capture 的这条路径相同；后一个版本只在 command 快照中增加了 `order_quantity` 与 `target_notional_usd` 两个可选字段。

这是明确的本地对象身份机制及其原字节来源。它不提供 provider 内部 checkpoint、系统上下文或远端执行环境的证明，不能把 GPT model ID 解析成 Laya base+adapter。原日志的 `EXACT_LOCAL_INFER_CLI_REQUEST_NOT_UNOBSERVED_PROVIDER_INTERNAL_CONTEXT` 范围继续成立。原第二注册还明确保留 `runtime_bytes_changed=true`、`behavior_equivalence_assessed=false`，本审查没有将其改成跨版本行为等价。

## 2. 历史时间与目标不能偷换

两份 REQUEST 各有 24 条既存报价，原 forecast 的 horizon 分别为 900 和 1800 秒。原 BTC entry policy 明确允许 900/1800/3600 秒。当前 Laya resident 的正式选定预测 callback 则要求 300 秒；`dataset.question` 只定义 300/900 秒价格区间问题。1800 秒不能直接通过原接口，900 秒也不能自动变为当前 candidate 的正式 300 秒目标。

本次已恢复输入开始、forecast issued/available 和 command 创建时刻。它们仍不是 fill、close 或 holding time；没有补造任何交易事件时刻。两条历史输入没有新未来结果。实际 BTC.USD 与原金融价值 EUR.USD/25,000 EUR profile 的不匹配保持。不得将这两条 reward 总和作为新 Laya policy 的收益标签，也不得与 ACT40 的父答案正确性标签自动相连。

## 3. Laya 原模型与真正的参数路径

已通过正式原件恢复取回原 base manifest、当前 candidate manifest、当前完整 adapter 和原源级调用链；另从原 job 指明的 predecessor 目录只读恢复原 parent manifest 与 adapter。第一次数值文件读取遭遇 SSH 255（连接关闭），完整错误保留；随后同一只读路径成功，未将该错误解释为文件不存在。

| 身份 | 原件与含义 |
| --- | --- |
| 完整 base | `model.safetensors` 643,835,514 B，SHA `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`；复用既有全 170 张量扫描，不重复扫描完整权重 |
| Base manifest ID | `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7` |
| Parent | candidate `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`；manifest 15,726 B / `e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904`；adapter 9,572 B / `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Current | candidate `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`；manifest 219,353 B / `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`；adapter 9,988 B / `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 固定源码 | Laya 0.3.28，code commit `a4a8921afebfd852bba0000475cfb6ab737a124c`；`common.py` Git blob `45b5e2a43d437cb50e4ac41320c4c18181749cda`；resident release `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223` |

原 resident 的 adapter 只位于 scorer 的两个线性层和最终 ACT 层。输入先经过固定 mmBERT、type embedding 与两层固定 head；七个 marker 处的 768 维表示送到 scorer。ACT 输入则是固定上游第一个 token 的 768 维表示，加上由 PRICE softmax 得到的 top1、top1-top2、归一熵与 `7/255`。

令固定上游输出为 `M_B(x), p_B(x)`，可编辑参数为 `theta_S, theta_A`，则原代码路径为：

`PRICE(x,theta_S) = scorer_theta_S(M_B(x))`；

`ACT(x,theta_S,theta_A) = act_theta_A(concat(p_B(x), phi(PRICE(x,theta_S))))`。

因此 PRICE adapter 同时影响价格得分和 ACT 的四个置信特征，ACT adapter 则改变最终动作读出。只调用 `financial_value_train.features_from_laya` 的 masked-mean encoder，会停在这些 resident 参数之前：该 encoder 对 resident adapter 参数不依赖。那条金融特征路径另接 769 参数的价值头，不能拿其独立参数身份代替 resident 的 2,379 参数身份。

## 4. 固定的两输入数值诊断

下一实验只使用当前已经封存的两份 REQUEST 的 `history_snapshot`。原 prompt、原 forecast、900/1800 horizon 和行为身份都原样保留，另构造显式标记为新研究输入的 300 秒 Laya RAW 行。构造不读取响应正文、动作、confidence、奖励、收益或后续报价。

每条研究行的 anchor 是该历史最后一条 `observed_at_ms`；要求严格递增、所有时刻不晚于原 `started_at_ms`、24 条全部保留、finite positive bid<=ask。reference mid 使用原 `dataset.causal_state` 的 Decimal 中点公式，quotes 使用原顺序的 `[t-anchor, str(bid), str(ask)]`。state 字段插入顺序严格为 `instrument, anchor_ms, reference_mid, horizon_sec, columns, quotes, quantity`，question 是原 `question(300)`。它不是重新发行原 sample_id；必须保存新的 derived-input digest、原 REQUEST digest 和显式 transformation ID。

编码复用原 `dataset.encode_rows` 与已绑定 `build_sequence/collate_items`，max_len=1024、head_max_len=256、七个原有区间 marker、原 no-truncation 门。若任一输入超出上下文或 marker 不完整，就保留失败；不换问题、不截断历史、不改成 COMPACT、不挑另一个输入。

固定顺序为：输入0/parent，输入0/current，输入1/parent，输入1/current。最多四次完整 forward，批大小始终1；只构造一次模型并按原 `restore_parent(...allow_scorer_only=True)`/`restore_trainable` 机制换原 adapter。parent 的 ACT 是原 base 权重的零有效增量，不能把 current ACT 参数留在 parent 中。每次保存：输入 token/attention/marker 字、全部七个 raw PRICE logits、两个 raw ACT logits、softmax、scorer 前的7×768表示、ACT前的772维输入、必要 profile 与完整参数身份。

在两个 checkpoint 间，只有当输入字、冻结上游 marker 表示与 pooled768 字全部相同、非可编辑参数身份保持，才把 raw 输出的非零差异解释为该输入上的参数依赖见证。如果上游字不一致，应报告数值后端差异或失败，不能把它归因于 adapter。若原/current raw 输出相同，只能报告这两个点没有观察到差异，不能推出函数在所有输入上不依赖参数。

当前 candidate 的原 PRICE calibration 和 ACT 温度可作为冻结的报告后处理完整保存，但必须另列。不同 checkpoint 的校准层/温度不同，最终输出差异不能全部归因于权重；主参数依赖比较只使用相同原接口的 raw logits。不得重拟合 prior、model_weight、温度、阈值或参数。

没有未来真实价格区间或独立标签，因此不计算预测准确率、Brier 改善、ACT 正确率或 NDU 收益改善；也不生成可部署新 candidate。成功只能签发 `COMPLETED_NUMERICAL_DEPENDENCE_DIAGNOSTIC`。之前 typed metadata 模块要求的独立预测质量与 policy counterfactual 证据仍未满足。

## 5. 资源与证据计划，尚未选择或执行后端

优先正常 HeptaRuntime Colab/Kaggle 入口；保持既有 UNKNOWN/403 与 foreign-owner 记录，不重发原任务、不接管其他 owner。原 `load_verified_laya` 的生产 GPU 路径要求 Pocket4 gfx1150；CPU参考路径显式支持 `enforce_gpu=False`。若采用其他 CPU 或 GPU 后端，必须在首次分词/前向前冻结一份新的研究数值 profile，并保留与原 ROCm 运行的区别，不能冒称后端逐字等价。

提议固定上限：180 combined CPU 秒 / 240 wall 秒，单job、单CPU线程，单模型、4 forward、0 backward、0 optimizer、0新参数提案；OS硬止损另行明确并完整计费，不是允许成功的预算。原完整权重与 tokenizer 合计约678 MB，只可复用已验缓存，若需复制应单列传输/准备成本。FP32参数约1.288 GB只表示参数载荷，不是进程RSS保证；建议准入实际可用内存至少8 GiB，并设置独立研究进程地址空间/峰值上限，具体值与工具语义在owner源码冻结时确定。

本次新输出上限建议64 MiB，源、输入、模型manifest共享一次，四次完整小型表示/输出/trace各自保存；不复制644 MB base进每份响应。所有输出在原件hash、归档完整读回、完整子进程成本及最终outer exit之后判定完成。任何基础设施、身份或数学门失败都保存原失败和已完成prefix，不更换输入或重试科学。

执行前仍必须绑定：可用的合法运行host/owner、实际Python/Torch/Transformers/Tokenizers/Laya及底层数值库/设备profile、完整base与tokenizer可读取位置、冻结source与预算owner、全部输入/四次输出schema、独立结果验算器。当前仅源码与数据身份可审，`scientific_execution_authorized=false`，不存在已完成数值重放。

## 6. 证据层次

1. 原始输入恢复：两份 REQUEST、两份本地完整 forecast 已按原 digest 恢复；原任务成功收据独立保存。
2. 本次源闭环：alias、provider五字段到本地forecast的扩展、返回对象绑定机制和两个历史manifest已逐字定位。
3. Laya身份：固定base/parent/current源与小adapter已可绑定；base全权重扫描仅复用旧实际证据。
4. 下一次数值诊断：尚未执行，只验证真实已见输入上的 theta 计算路径。
5. 独立预测质量、policy value与真实经济收益：均不由前四层自动推出。
