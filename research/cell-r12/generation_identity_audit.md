# 模型世代与工作器世代：独立 Cell 演化的既有 V1 约束

2026-12-13，America/New_York。固定源码为 main [b49ecb2b7b88c95a855572b815bc514ac8413ca2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b49ecb2b7b88c95a855572b815bc514ac8413ca2)。本文是源码推论及后续协议设计，没有执行新的多世代运行实验，也没有修改既有 digest 或权限检查。[来源清单](generation_identity_sources.json)记录五份原文件的 Git blob、SHA-256 与核对片段。

## 1. 源码实际施加了什么约束

| 环节 | b49 的实际行为 | 身份含义 |
|---|---|---|
| [Cell 准备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/cell.rs) | model_request.generation = definition.runtime.generation | 请求绑定 Cell 所选运行配置的世代 |
| [运行配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/runtime_types.rs) | runtime、SparseConfig 与 calibration 的 generation 必须一致 | 模型、状态计算规则及校准同代 |
| [typed feature 契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-infer-core/src/neuron_feature.rs) | request digest 包含 generation；验证 receipt 时重新计算完整原请求 digest | generation 不是可忽略的提示字段 |
| [worker 构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-infer-worker-host/src/model_worker.rs) | InferenceWorker::new 要求非零 generation 等于 ResourceGrant.generation | worker 与其原资源授权同代 |
| 同文件的 receipt 投影 | 用 observed.worker_generation 重建 typed request 的 generation，然后构造 receipt | 当前投影把模型请求世代和 worker 世代放进同一个位置 |

因此，对这条 V1 worker→typed receipt→Cell 校验路径，原请求的 runtime generation 必须等于 worker generation，回执才能匹配原请求。这是现有编码及校验的静态推论，沿用系统对摘要绑定的正常假设；没有把有限运行样本当作全域证明。

一个当前 InferenceWorker 实例只有一个固定 generation。即使其模型表能容纳多个 manifest，它也不能同时为两个不同 runtime generation 提供可验证的这类 V1 receipt。多个 worker 实例或代际队列仍然可以并存；不能扩大成整个系统不允许混合世代，也不能断言必须重启操作系统进程。共享编码器缓存是否跨实例复用还取决于具体 driver，本文没有测得复制成本。

Cell 自身还已有独立的 writer_epoch 与 revision，见 [CellOwnerSnapshotV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/cell_types.rs)。它们隔离状态写者及 CAS 顺序，不能与模型运行和校准制品的 generation 混用。

## 2. 对七类分化 Cell 的影响

七类角色可以共享同一代配置，也可以由不同 worker 实例服务。这个约束不否定 Cell 架构，但影响“某个 Cell 独立学习、其余 Cell 保留旧版、同一设备继续共驻”的实现成本与生命周期。

例如，PRED 的候选运行配置从第 2 代变为第 3 代，MEM 仍采用第 2 代。按当前 V1 投影，单个 generation=2 的 worker 不能直接为第 3 代 PRED 返回正确绑定的 receipt。可以保持不同 worker/队列，但需要实际计量额外模型加载、缓存、常驻内存与调度成本；不能仅凭逻辑上共享基座就把费用算成零。

正在实现的持久特征回执保留 V1，并将这种不相等情况提前到物理计算前拒绝。它没有创造新限制。直接删除相等检查，或者偷偷让旧 request digest 不再包含 generation，会破坏既有回执、重放与授权边界。

## 3. 下一版应显式分开哪些身份

下面是建议的新协议语义，不是已存在或已实现的 API。名称须与现有 wire schema 合并设计，不能占用已有版本号并重解释旧数据。

| 身份 | 应绑定的对象 | 何时变化 |
|---|---|---|
| 模型/运行制品世代 | encoder、head、有效 weights、normalization、量化、状态 schema、校准及兼容 bundle | 采用新的模型或运行制品 |
| Cell 状态写者 epoch | scope、checkpoint 前驱、唯一写者与 CAS revision | 交接写者、迁移或恢复隔离 |
| worker incarnation/fencing epoch | 实际 worker ID、assignment、资源 grant 与物理执行者 | 重启/替换工作器或撤销旧执行权 |
| authority epoch 与 lease | 原授权者、允许的动作/模型/资源与绝对期限 | 原 authority 的正式授权或撤回 |

新请求应保留模型世代；assignment 和执行证明另绑定实际 worker 世代。新 receipt 必须绑定原完整请求和这次实际 assignment，不能再从 worker epoch 重建模型请求世代。制品内容仍以完整兼容元组核验，较大的 generation 数字本身不证明模型更好或授权更新。

同一 worker 在仍有效的原资源授权内可以服务多个已获准的模型世代，前提是每次调用验证精确模型/运行元组及相应预算。worker 被替换后，已完成的旧 receipt 可以按原身份只读查回；读取历史不等于赋予新 worker 重新派发旧请求的权利。

V1 journal、request digest、receipt 和历史回放必须保持原解释。新协议需要独立版本标签、domain-separated digest、codec、准入与恢复路径；旧记录不能通过补默认值自动升级。跨版本状态迁移、原 pending 处置和授权交接仍要明确执行。

## 4. 可判定的验收

| 场景 | 期望行为 |
|---|---|
| 模型第 2 代，已授权 worker 第 42 代 | 新版本允许独立组合并保存两种身份 |
| 同一请求来自旧 worker 第 41 代 | assignment/fencing 拒绝；相同模型内容不恢复执行权 |
| 实际载入模型第 3 代，原请求固定第 2 代 | 即使 worker 身份正确也拒绝替换 |
| 第 2、3 代模型共驻同一授权 worker | 分别返回绑定原请求的结果；Cell 状态不互相覆盖 |
| worker 更换后读取原完整终态 | 只读返回旧结果和原费用，不重新推理、不生成新效果 |
| 接触 backend 后崩溃但没有完整终态 | 保留未决与原 assignment；新 worker 不自动获得重试许可 |
| V1 的不同模型/worker generation | 保持原拒绝，历史摘要及日志字节语义不变 |
| 共享 encoder、两种 head、不同 Cell 状态 | 同预算计缓存、常驻、队列与迁移费用，核验状态隔离后再谈共享收益 |

身份解耦是高灵活度 Cell 系统的一项架构工作，不提供学习质量或 RSI 收益。应在持久完整推理回执和真实单 Cell 纵切面成立后，接入独立 Cell 采用、多世代并存与代际净收益实验。
