# 固定 a467 F32 分页 owner 与本支 3072 / HIA 接合的复用审阅

## 结论

固定 `hepta-runtime@9547839eb1c613d2878ff81e5ae8283b2048b3da` 已经提供可复用的 **HIA F32 页核、原始张量整对象 reservation / CAS、完整逆向恢复和数值合同拒绝门**。本支不应再从零实现同一分页机制，也无需重复它已经保留的容量资格。

它尚未实现本支需要的完整 safetensors 容器身份、Rust 保留的 controller authority / 原任务来源认证、实际 `WeightEditPlan` 接合与独立模型 / NDU 质量证据。当前冻结的一字实验仍有明确的不同验收目的：同一新 controller 的正常 HIA 原结果，经过内部来源核对，映射为完整 checkpoint 工件内一个 F32 字的正向及逆向事务。它不能因为 a467 已有多页容量，就声称本支已完成 3072 字的真实 HIA 接合。

本次仅从固定 Git 版本读取与核对源码、原结果和控制回执；没有执行这些资格、故障注入、HIA、模型、训练或参数修改。V86 compatibility_v4 构建已独立结束且保持原冻结来源；本审阅不改变它或一字 packet。

## 读取范围与原始证据

原始目录：[experiments/weight/hia_f32_paged_owner_20261222_a467](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9547839eb1c613d2878ff81e5ae8283b2048b3da/experiments/weight/hia_f32_paged_owner_20261222_a467)。

已完整阅读 `paged_owner.py`、`owner_metadata_v2.py`、`leased_backend.py`、`f32_page.py`、`word_patch.py`、`f32_page.hepta` 和 `qualify_edges.py`，以及 v3/v4 README、`RESULT_SUMMARY.json`、`RESULT_EDGES.v4.json` 和实际 v4 H 回执。所有所取 UTF-8 原字与返回的 Git blob SHA 独立匹配；来源和范围列于 `REVIEW_BINDING.json`。v3 全量 794,147 B 原结果没有下载；本次使用其明确标注的字段投影和全量 SHA，不把投影冒称全量独立复核。

v4 原结果 3,334 B，SHA `f914ab259a60aaba4b1fff95c8b21cc1573e18f73325ca5a4237aa9f0d3f66c4`；原控制 job `1a29cf3d929-d253-9044` 为 succeeded / exit 0，完整 stdout 的 1,321 个字节与 bytes_hex 一致。源码清单与 stdout 实际 staged_source 对应，结果的 26 次 native 调用 / 26 个子进程和 CPU / wall 字段相同。这是读取既有回执，未重新观察该远端进程。

## 可以直接继承的组件

| 组件 | 已有实现与具体语义 | 本支可继承范围 |
| --- | --- | --- |
| F32 scalar 核 | `f32_scalar.core.json`，3×u32 → u64；old-word 比较、finite 位检查、精确 replacement | Core SHA `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d` 与本支已冻结的一字目标完全相同，不需再推导另一核 |
| HIA v9 页核 | `f32_page.hepta` 先核头、全页 snapshot、升序坐标、old-word 和 finite，再复制和写入；错误分支不进入写阶段 | 保留固定 Core / ELF / compiler 身份后用于全 cohort 执行；不能把它冒充目前旧 worker 支持的默认 v8 ABI |
| 页协议 | `f32_page.py` 固定 64 B header、两份当前/预期 F32 snapshot 和 16 B 编辑三元组；每页至多 1024 字 | 字节协议、精确位级拒绝和恢复，无浮点减法逆运算 |
| 整对象 owner | `PagedF32Owner` 最大 1,048,576 F32 字，整个请求最多 8192 个唯一升序编辑；页仅执行单位 | 全写集在一次 durable intent / reservation 下冻结；可覆盖 3072 个 A 字，不应拆成三个独立 1024 事务来宣称原子性 |
| 决策与发布 | stage 保持 active artifact 为父；通过全部页及候选 SHA 后进入 quality_pending；可信 decision 通过才一次 SQLite 事务更新完整 head | 不发布成功页前缀；保留完整候选身份与父版本。该 head 是此 Python raw-tensor namespace 的真实 owner，不是生产模型 pointer |
| 未知和重放 | 完整 typed canonical head；原 key 改请求拒绝；未知 reservation 保留；完成请求可以返回原回执 | 可沿用状态机与拒绝码，不把换 key 作为未知任务恢复 |
| nested-factor 门 | 明确 parent_effective_anchor、numeric contract ID/SHA；未知合同仍允许机制 stage / inverse，但不能 accepted | 可接本支 storage / effective-parent / behavior 三层门；不能把 factor 字节恢复作为 B(Ax) 数值等价 |

`LeasedBackend.scalar_batch` 在源码中明确标注 **prototype host extension**，不是已发布 MCP endpoint。它在一个受限子进程中逐字调用已有 scalar 函数，保留 service 的实际 lease、ABI、context 和执行 profile 检查。buffer 路径则是原 `service.invoke_lease`，每页一次 native 调用。两者都不能直接代替本支旧 catalog 下的正常 worker 命令或 Rust retained-owner 记录。

## 既有实际结果的准确含义

以下数字来自固定 v3 原结果投影；本次未重算：

| 对象与写集 | scalar 正反 native 次数 | buffer 正反 native 次数 | scalar / buffer 累计子进程 wall |
| --- | ---: | ---: | --- |
| 768×768 合成对象，旧 3070 字撤销并换入新 3072 字支持，共 6142 编辑 | 12,284 | 12 | 0.884566 / 0.978369 秒 |
| 实际 Pocket Torch effective norm anchor，撤销旧 3070 字后完整恢复父对象 | 6,140 | 6 | 0.454396 / 0.468206 秒 |

buffer 调用数显著减少，但本次 wall 并未改善。不能由此宣传相同比例加速。合成写集的 3072 新支持不是实际 Pocket 科学候选；真实 Pocket 部分只验证撤销与恢复既有 anchor。

v3 合计 34 个 worker 请求、77 个 owner 子进程、24,619 次 owner native 调用，另有 scalar 16 / buffer 13 准入用例的 baseline / candidate native 与 VM 结果。v4 原始结果补充调用者别名冻结、逆向未知保留和数值合同绑定，26 次 native 调用。两轮均明确零新模型 forward、零 BP、零实际 Pocket 质量采用。v4 所使用的故障边界资格只作为已存在证据保留，本次没有复跑。

真实 parent anchor 为 2,359,296 B / `741ead2a4b64e46c5d08511aee1a7b4ba8e476a97d95b25e8f4352bfdb5ad26b`。它与本支原父权重来源相同，但它是完整 effective 矩阵原字；本支 16,364 B safetensors 工件里的 `model.scorer.1.A` 为 4×768 因子。二者的对象、坐标和预算语义必须显式区分。

## 与当前 V86 的具体接合差额

1. **容器边界不同。** a467 的 initialize 接受 raw F32 artifact 与 shape/tensor_binding，不解析 safetensors header / dtype / data_offsets，也不负责未编辑 tensor 原字不变。本支 Rust 工件事务已做完整容器及 tensor 描述验证。不能把整段 safetensors 当 raw F32 页，也不能只验证 A 的 SHA 就替代完整父文件 SHA。

2. **authority 与结果协议不同。** a467 固定 compiler `329f2fa161091262ae6f24bff91256a66047e4f5` 的安装回执为 worker `dbc6ba2d…e08e`、backend `3169c6de…28e`、catalog `28673df8…be2f`。本支 V86 的 normal x230 worker 为既有另一套 worker/backend/catalog，catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。本支独立二进制 `81057b51923e928cf558a5481a30a8d108c7113950ac984426dc26ca98ad3d32` 的 legacy61325 合同不能接纳这份其他安装的 lease 或旧结果。重用源码需要版本化 adapter 合同；不能复制 owner / lease 或只替换 SHA。

3. **模型质量尚无真实执行器。** a467 构造器要求可信 quality_validator；资格中的 validator 只接受已列入夹具集合的合成决策。numeric_contract_verified / nested_forward_qualified 的 true 由真实受信验证器承担，不能由 Agent 填字段获得。本文没有新增科学结论。

4. **3072 来源映射尚未通过此 Rust 入口。** 本支一字实验只消除 normal evaluate → 同 authority 原结果 → 完整 word 映射 → Rust 工件及逆工件这条来源链的真实接合未知。它不为 3072 字或新页 ABI 提供实测覆盖。a467 的多页 owner 则解决分页整对象容量，二者不互相替代。

5. **预算层仍需独立。** raw 字替换 finite / CAS 与 storage-factor 范数不足以证明相对真实父模型的 effective BA 预算，也不能证明 ACT / PRICE / NDU 行为。复用时仍保留 storage_factor、effective_parent、behavior 三个分别有来源的状态；未知为未通过。

## 最小后继实现顺序

先按已经冻结、另行审阅的一字 packet 完成同一新 controller 的真实来源接合；保持旧 worker 512-case 上限及单一原请求，不拿三页或多个请求绕过累计门。

若该接合成功，下一版应复用现有 `f32_page.hepta` / `f32_page.py` / `PagedF32Owner` 的冻结协议和整请求状态机，新增一个**完整容器 envelope**：绑定完整父 safetensors SHA、精确 header、允许的唯一 tensor/shape/offset、完整有序写集、目标完整文件 SHA；在隔离候选内拼接页结果；所有页和未编辑区逐字核对后，才产生一个整体工件。页输出进入新 namespace，不成为生产采用。

这一版必须以正式版本化工具/worker 合同提供 retained page result 的 authority 接口，内部逐页核原 lease / native artifact / 完整输入与输出工件，同时由单个完整写集 reservation 约束所有页。不得将 `LeasedBackend.scalar_batch` 当现成注册 API，或放宽当前 worker/profile/catalog。

最先有用的科学验收是：对已经独立冻结的预算内解析 A 候选，完整 3072 字只进行一次候选构造，核对**整文件 SHA 与被冻结的候选一致**及所有非编辑字节不变；在独立质量证据缺失时真实拒绝，并以原 retained code 执行完整逆工件，核对整个 baseline SHA。该机制验收仍不等于模型收益；后续模型/NDU门必须读取同一候选实际推理结果。

本报告给出复用与接合边界，不授权任何新构建、运行、安装、模型编辑或生产采用。
