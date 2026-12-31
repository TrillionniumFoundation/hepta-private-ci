# Pythia-14m 严格加载诊断：源码冻结与正常资源阻塞

## 当前结论

新的最小诊断已经完成源码、协议冻结和远端完整回读；截至本报告最后的正常资源观测，尚未 plan、execute 或运行任何一次 strict-load。首次正常 Colab 检查返回所选独立账户 `ACCOUNT_OR_REQUEST_BUSY`。第二次只读定向复核证实账户已认证，但有 1 个现存 runtime，阻塞为 `EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING`。现存 runtime 的任务归属不由本诊断取得；没有绑定、清理或重新分配它。首轮占用结果不能解释成认证 401。

本次补充没有得到模型权重恢复、训练、推理或编辑成功的新证据。它补齐了可以直接执行的严格加载诊断，以及在失败时保留完整异常的回执逻辑。既有 V1 缺失的异常文本仍然缺失。

## 先核查现存研究，避免重复

核查仓库 `TrillionniumFoundation/hepta-private-ci` 的 `research/pft-joint-transport-20261229-9712` 分支，冻结观察点为 `e91621cafe1adb7803bbc756382a2e665b0e3654`。

| 已有记录 | 已经观测到什么 | 仍不能推出什么 |
| --- | --- | --- |
| V1 实际失败回执 | 官方 config、模型构造和 checkpoint 解码完成；原始严格加载抛出 RuntimeError；0 forward | 原异常 message/traceback 未保留，不能补写成现在推测的键名错误 |
| V1 独立静态审查 | Transformers 5.24.1 官方头为 `lm_head`；旧版头为 `embed_out`；官方转换表存在对应重命名 | 静态源码不能替代实际 checkpoint 完整键、形状及严格加载结果 |
| 最新 V2 实际失败 | `ValueError: lineage_protocol_exact_additions`，发生在 identity 检查；0 模型构造、0 load、0 forward | V2 没有验证上述实际 schema，也没有修复或推翻 V1 的 strict-load 缺口 |

V2 已有的根因是冻结协议新增字段超出了原 lineage allowlist；本次不重放 V2 贪心推理实验。新的诊断是独立、公开输入的最小任务。

## 官方 schema 与允许的加载路线

固定模型为 `EleutherAI/pythia-14m@f1545025bb394553a7f4e547db0874886f05ef9c`。不得把模型仓库后续 main 更新混入本次身份。

| 材料 | 字节数 | SHA-256 |
| --- | ---: | --- |
| config.json | 698 | `f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17` |
| model.safetensors | 28,143,920 | `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1` |
| Transformers 5.24.1 modeling_gpt_neox.py | 26,557 | `9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae` |
| 同版本 configuration_gpt_neox.py | 4,079 | `96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2` |
| 同版本 conversion_mapping.py | 156,565 | `6e4085f1c941c55b4d12cdddcbb6134a683fe3639af853988bcb1c026ac2d88c` |

本轮直接从官方仓库重新取得完整 conversion_mapping.py，并同时核验上述 SHA-256 与 Git blob `77060d1add88348c5099a9f6f609c628b0057232`。它不是只靠先前摘要或摘录的断言。模型和配置源码也已核验 Git blob 与文件字节。

官方配置指定 hidden=128、intermediate=512、6 层、4 头、vocab=50,304，且 `tie_word_embeddings=false`。静态预计为 76 个参数张量、14,067,712 个元素；新的诊断将以真实解码结果再次核验这些数量，而非把静态预计当成运行结果。

正常加载路线已经写入冻结源码：

1. 精确核验现有软件版本、官方实现文件与公开 config/checkpoint 全字节身份。只使用已有库，不安装或替换库。
2. 只构造一次官方 CPU/F32 模型，取得 checkpoint 与当前模型的全部键、形状、dtype、有限性和张量字节哈希。
3. 执行一次原始 `load_state_dict(..., strict=True)`，逐字保存异常类型、完整 message、完整 traceback 及各自字节数、哈希。即使抛错，也明确记载匹配的张量可能已经被 PyTorch 复制。
4. 仅在唯一差异为 missing=`lm_head.weight`、unexpected=`embed_out.weight`，全部形状匹配、dtype 可接受、数值有限、目标键不存在、完整映射为双射且官方实现身份一致时，允许官方声明的单一键重命名。仅改变字典键，保留原 tensor 对象。
5. 对重命名后的全量 state_dict 再执行一次 `strict=True`；随后核验所有 76 个已加载张量与源张量精确 F32 转换后的逐字节哈希、头的唯一注册名、output getter、无 bias 和与 embedding 的非共享存储。
6. 固定原父模型 F32 head SHA 为 `c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6`。任何额外 schema 差异、源身份偏差或非有限值都会形成失败回执；没有 `strict=False` 路径。

原始严格加载若已经成功，则不执行第二次加载，也不强制改名。上述条件路线是针对已核验实现和固定模型的可执行诊断，不是适用于任意模型的宽松加载规则。

## 新任务边界、成本与回执

冻结公开源码 `pythia14m_schema_diagnostic_v1.py` 为 23,820 字节，SHA-256：

`16aabb876b2037f446534c167e451034e17d7bf2ffac94bc3419baaadbe2fd43`

协议 canonical JSON SHA-256：

`fc58a527a033e2b57ef4f25341a1f9d69f373e0ffd1589c0a9dfd0e423aedcdb`

正常资源配置为 `public-ml-600s-work1g-art32m-v1`；600 秒云端上限、560 秒内部期限；最多各获取一次固定公开 config 和 checkpoint；只输出 RESULT.json。源码 23,820 B 小于 262,144 B，28,143,920 B checkpoint 小于单工作文件 1 GiB，结果内部上限 8 MiB 小于该配置 32 MiB 工件上限。代码不包含私有 adapter、训练样本或标签。

声明的计算边界是模型构造最多 1 次、原始 strict-load 最多 1 次、条件映射 strict-load 最多 1 次，forward、generation、训练、optimizer 和候选构造均为 0。实际执行后记录 wall、CPU、进程峰值 RSS、HTTP 应用层正文读取字节及资源版本；不把这些指标冒充 provider 计费或全部控制器成本。

首次正常 evaluate 于 2026-12-31 12:26:13–12:26:33 UTC 完成，退出码 0。所选独立账户及另一备选账户均返回 `ACCOUNT_OR_REQUEST_BUSY`。已完成的事实只有公开源码原子上传和固定版本完整回读、正常资源观测；模型下载、构造、strict-load 和 forward 均未由本诊断启动。

第二次仅针对所选独立账户的 evaluate 于 2026-12-31 12:29:39–12:30:06 UTC 完成，退出码 0，stderr 为空。结果为 authenticated=true、active_runtime_count=1，reported_count 与 list_count 均为 1，ready=false；具体阻塞为 `EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING`。这不是新任务的模型结果。两次 evaluate 都没有取得分配保证，本诊断未创建云端科学作业。

完整控制器回执保留在私有 normal_cloud 目录；公开清单仅包含本报告、自写诊断代码、冻结协议、静态冻结记录和安全摘要。资源阻塞解除后仍须正常 plan → execute → inspect/collect；不能沿用其他请求或绕过锁。即使新诊断成功，也只闭合该固定环境的严格 schema 加载，不证明原 V1 的唯一根因，不产生语言质量或编辑收益结论。

## 来源

- [V1 实际失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_stable_transport_20261230_9712/pythia_strict_load_failure_v1/actual_failure/READOUT_ZH.md)
- [最新 V2 失败审查目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e91621cafe1adb7803bbc756382a2e665b0e3654/research/pft_stable_transport_20261230_9712/lineage_failure_and_extractor_audit_v1/pythia_v2_failure)
- [官方模型源码](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/models/gpt_neox/modeling_gpt_neox.py)
- [官方配置源码](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/models/gpt_neox/configuration_gpt_neox.py)
- [官方键转换表](https://github.com/huggingface/transformers/blob/v5.24.1/src/transformers/conversion_mapping.py)
- [固定模型配置](https://huggingface.co/EleutherAI/pythia-14m/blob/f1545025bb394553a7f4e547db0874886f05ef9c/config.json)

