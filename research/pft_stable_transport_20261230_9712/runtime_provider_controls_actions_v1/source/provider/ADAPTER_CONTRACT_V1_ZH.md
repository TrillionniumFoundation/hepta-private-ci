# 固定 Pythia 布尔参数场：Runtime Provider 候选 V1

状态：**SOURCE_ONLY，未 import、未 AST、未加载 checkpoint、未调用模型、未运行控制、未启用 profile。** 此包是可审代码候选，不是部署或质量验收回执。

## 1. 固定来源与新接口

基础 Runtime 固定为公开 `TrillionniumFoundation/hepta-runtime@9524d53c1e885dc73cfe247a4ec5753f4298582a`，不是移动 main。保留原 worker、Session、ArtifactStore 和全部其他 Provider。修改仅位于候选副本：providers 的新名称分派；Session 的请求上下文、provider 操作集合和恢复计数挂接；ArtifactStore 的原字节写入方法；transport 的完成记录计数恢复。完整旧版四文件和逐段替换随包保留。

新名称 `pythia14m_field_bool_v1` 是独立 F32/full-vocabulary 接口，不重新解释 CellHeadV1 的 Q24、16 动作、drive 或 prediction。它也没有给现有 Runtime 增加真实 host 权限或开启 provider allowlist。实际 owner 必须在原管理员 profile 机制内明确批准新 worker/package SHA 和名称；本包只给模板。

载入固定 EleutherAI/pythia-14m revision `f1545025bb394553a7f4e547db0874886f05ef9c`。五件输入为 config、tokenizer.json、tokenizer_config.json、model.safetensors、gate_body.bin；大小与完整 SHA 写在固定 profile。仅从 owner 允许的本地绝对路径读取，不下载、不安装、不搜索缓存、不加载 pickle。完整 checkpoint 为 28,143,920 B / `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1`。全 checkpoint 一次读取成不可变 bytes，核完整 SHA 后直接交 safetensors bytes decoder，不把 hash 与另一次模型文件读取分开。输入在载入后及关闭时重读校验；这些重读只算 IO，不是再次解码 checkpoint。

软件固定 Python 3.13.18、x86_64/little-endian，NumPy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0；官方三个实际类源码及 Fast alias 解析也有原 SHA。Session 本身先导入 Torch，因此本候选只承诺在模型实例/forward 前完成所有资产核验，不虚称在所有数值库 import 前完成。单 CPU 线程/interop、F32 CPU、eager attention、确定性算法与 cache=False 为明确合同。

tokenizer 原文件被解析和绑定，但 Provider 不做 encode/decode、字符串提示选择或自动生成。输入是一个非空、无 padding、长度 1..64 的 token-id 列表；每 ID 必须在这份 tokenizer 的实际词表内。输出仍包括原 head 全部 50,304 个坐标，包括 tokenizer 词表之外的模型保留行；不裁剪或另做 softmax。

## 2. body、门和 head 的实际调用顺序

`PythiaFieldProvider` 继承真实 `TorchProvider`，复用其 model_id/backend_id、参数读取与实例生命周期。初始化严格加载全部 76 state_dict 字段，只允许原 `embed_out.weight` 到 `lm_head.weight` 的唯一无歧义改名，F16 到 F32 为精确提升。完整 F32 state roster 来自已发布 native88 原结果 blob `fc74f09287d703f1fcf0c6a91267073aaeaacc11`，268,425 B / `9668fdf1a07032ece2fe8d4d52d5f1cd00b34eee46ea93cd9a2a059a5a11a0f0`，逐字段固定 shape/bytes/SHA；不是由当前候选模型自行生成“期望值”。

一个请求只调用一次官方 `GPTNeoXForCausalLM.forward`：

1. 对原 `gpt_neox` body 的只读 pre-hook 计数必须恰为一次。
2. 原 `lm_head` pre-hook 接收实际 `[1,L,128]` hidden；只把最后前缀 `h[0,-1]` 的 512 个原 F32 字节交给冻结 `FrozenCellRouter`。
3. router 仍是原 blob `e5c24e968607a4f09aee1502a07f0d1b390c7f57` 的 6,919 B 原字节：固定 12 球、Q16 ties-even、invalid-domain 回 parent、闭球命中选择同一个 shared W1。未改半径、未改 quantizer、未接入后来的 12-patch/indexed/variable-N 版本。
4. 按布尔 route 将 0、2502、4797 三行复制为固定 parent 或 candidate。候选 payload 是 body 内的原 1,536 B，SHA `3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7`；没有求解、RNE 或重构。
5. 原 `torch.nn.Linear` 的 `forward` 不替换、shape 不缩小，原 full `[50304,128]` head 对整段 hidden 计算 `[1,L,50304]` 输出。post-hook 只读检查完整形状/finite，并保留最后位置。返回 logits 必须与该 hook 的最后输出原字节相同。

因此本合同是“最后前缀 hidden 选择本次完整 head 的参数状态，评估最后位置 logits”。它不是对全部 L 个历史位置分别选择各自 head。没有以 golden logits、目标 label 或 prompt 名称作为 gate 输入。

head 必须 bias=None、untied、与 embedding storage 不同；禁止其他局部或 global forward hooks、generic captures、interventions、外来 temporary patch、cache override。模型 eval、所有参数 requires_grad=False 且 grad=None。每次 forward 前、选择三行后、恢复后都核全部 76 状态；选择态只有 `lm_head.weight` 可与固定 parent 不同，且全 head SHA 必须正好是原已绑 candidate head SHA。

## 3. 同代持有与失败恢复

Session 新 `probe` 外壳只在 provider 提供 `request_context` 时进入该上下文，原各 Provider 的数学路径继续进入未改的 `_probe`。该上下文用进程内非阻塞锁，从输入检查前一直持有到 Session 原 evidence、raw artifact、完整 generation receipt 提交完毕。generation 是固定十进制字符串 `"1"`，binding_id 绑定模型、profile、五输入、软件、parent state 和新 worker 源身份。它不是生产 lease、跨 host CAS 或授权票据。

HeadTransaction 保存全部 76 字段的 parent clone。正常或普通异常收尾都移除本次句柄，并尝试逐字段 copy 回全部 76 原件，再核完整状态。即使检测到不应变化的 body 参数，也不把只恢复三行写成“全恢复”。不能完成清理或恢复就 poison 该实例，原主异常保持；成功响应必须具备 all_76_restored。单次进程被 kill、解释器不可恢复、内存耗尽到不能写记录等情形不保证 Python finally；原 owner 的 durable pending/终态是最终依据，不能补造成功恢复。

Provider 的 generation receipt 引用真实 Session evidence id；这只是本进程已观察的计算/保全记录，所有 production_activation/cross_host_CAS 都为 false。接口不输出模型质量 PASS、NDU Outcome 或 rollout 授权。

## 4. 真正的 durable 接线与预算

原 Runtime `transport.Dispatcher` 只恢复 forward_examples/patch_candidates。新候选在同一已存在 done.json 的 counts 中增加 provider_budget，绑定 generation/binding_id、九个累计计数和 poison。重载时在模型载入前验证记录形状/整数/上下界，按累计 max 合并；模型重新加载且原身份相等后，恢复这些计数，poison 不能复位。这样 token-position 预算不会因合法恢复而归零。原 pending 不重跑、已完成请求按原 request digest 返回、已关闭会话只读回放的分支不变。

固定 provider 限额为 88 次尝试、累计 1,136 个提交 token positions、每请求 batch=1、1..64 tokens。第 89 次拒绝可记录 attempted=89 并 poison，不调用模型。计数分 attempted/admitted/invoked/returned/validated，位置另分 reserved/invoked/returned/validated；validated 是原输出/原字节的验证点，不等于整个 RPC evidence 已成功，最终成功另由 generation receipt/done 决定。

原 Session 默认 160 examples 既不是 positions，也不是 RPC 数。进一步全文核 `weight.rs::call` 后，本稿纠正先前简略说明：默认 max_requests_per_session=128 计算 `.call-intent-` 条目，不应把 open/status/独立 weight_close 一概加入该数字。160 个单例 probe 仍会超过 128 个 call-intent；88 个 probe 留有其他 call 的空间。新代码接受 Rust owner 自动插入的 exact-int `timeout_ms`，范围 1000..120000；不能把该合法运输字段误拒绝。未知其他 probe 字段仍拒绝。

ArtifactStore 实际强制每件≤1 MiB、会话≤64 MiB；不沿用默认 1 GiB 然后只在文档声称更小。单次 last-logits 是 201,216 B，hidden 是 512 B；二者都以 `.f32le` 原字节工件保存，带 shape/dtype/order/generation/binding/input/route metadata。原 Session 还按原方式保存完整 safetensors 张量及 evidence，因此确有重复存储成本。32 MiB Colab 收取 profile 不是此新 resident worker 会话的存储合同，本包不改那个 profile。

全部 76 state 一次 sweep 为 56,270,848 B。每个正常请求核三次全 state、恢复拷贝全部 76 字段；载入/关闭另有观察。这个保守实现不是只花 1,536 B 复制成本。IO、逻辑复制与 hash 计数有记录；Python 内计时止于最后 receipt 写入前，完整 child CPU/RSS/lifetime 必须由正常 Runtime/外部 owner 收取，未知值保持 null。未声称 worker 比旧实验更快。

## 5. 资格与实际模型验收边界

新 controls 是 8 组固定合成边界；只造 TEST_ONLY 字节、最小 synthetic body、完整形状 head、手写 literal oracle。它们不获取原 checkpoint、真实 hidden、gate body、旧 NPZ 或重放旧 88。具体覆盖见单独协议。整个固定 loader 的真实 checkpoint 正路径、官方 Pythia 新 Provider 输出与已知 golden 的逐字节等价，仍需 Root 独立审阅后另一次正常准入；此包没有预写通过。

软件/source/shape 的锁定不是 Torch 硬件求和图证明。selected state byte identity 不自行推出全词表 outside logits native 逐字相等；新执行应保留原 logits 后验核验。也不把 head-only 条件界迁移为 body、语义或总体泛化结论。

## 6. 可直接审的最小接入位置

- `prepared/workers/weight/weight_runtime/pythia_field_loader.py`：五输入/软件/strict load/76 state 来源。
- `pythia_field_engine.py`：只读 body 计数、hidden-only gate、原 head、全部恢复。
- `pythia_field.py`：真实 TorchProvider、请求 generation、raw artifacts、恢复计数、失败 poison。
- `pythia_field_contract.py`：纯 stdlib 类型/有限 IO/预算/已完成 ledger 合并。
- 四旧文件的 literal replacements 及完整前后副本：可以逐项重放验证，不要求信任作者的 diff 摘要。
- `OWNER_PROFILE_TEMPLATE_V1.json`：固定代码与参数示例，主机/解释器/输入路径仍需 Root 按已授权资源填写；不是现有权限配置。

没有 commit、ref 更新、worker 启动、模型 forward 或真实 owner 发布。
