# 已发布 head 的真实本地采用与下一原始请求消费

## 固定源与当前验证状态

代码固定为 `ddc54166f9cb87e336ac616136c25af5c6a4f9a5`，tree `3e2b0f2751a9d7aa8dfd99b73439caed7f4c693b`，基底为 `3ace02f432189cd09e35619469708c59909ab342`，独立分支 `feature/native-head-adoption-20261230-b949`。22 个变更源码文件及各自 Git blob 在同目录 `SOURCE_SCOPE.json` 中逐项列明。代码按真实 Cell owner、Agentd 组合、Native 来源桥、训练来源存续、物理回归分阶段提交，随后提交来源隔离审查修复与计数注释；每阶段远端全文与 blob 均读回一致。

本批尚未执行 Rust 编译、测试或最终 fix/fmt。原 3ace 的通过记录不覆盖本批。当前完成的是源码审查、原件校验和补丁适用性检查；对精确原件执行 `git apply --check` 实际返回 0；检查源为 dd26，最终 ddc541 只改变夹具计数注释并已单独全文/blob 读回，不等同于编译通过。没有启动科学训练、重复原四 seed 请求或另建原生队列。

## 实际关闭的代码连接

原链路可以生成严格双目标候选并经真实 Artifact owner 发布，但发布本身不会改变 Cell bundle 或已准入定义。新增入口把这三个独立事实连接起来：

1. `PreparedPublishedCellHeadAdoptionV1::prepare` 从实际当前 bundle、两个分别真实加载的 source/successor head、原完整 `PreparedCellHeadUpdateV1` 和独立 head selection 建立精确关系。它读取完整 V2 CURRENT 与三个原 bundle 组件，不把非零 digest 当成授权。新 head 必须等于实际保留候选，具有原更新绑定、原 predecessor 和真实载荷。
2. 既有 bundle owner 在局部副本上完成其原 append/CAS 预检。base 保持原件，adapter 为原值克隆，新 head 使用既有 schema 的 fresh-artifact 分支；这个分支的名称 Reinitialized 不表示这里创建了随机权重。新 bundle 的生命周期 generation 与 numeric head generation 分别递增，未混为一值。
3. 新的 `CellPartitionOwnerV1::prepare_successor_and_reset` 在原 partition 上核完整 predecessor 定义、完整 snapshot、pending/fence、scope、source frontier、operation ID、容量和 generation + 1。它预先完成分配并独占实际 partition。drop 不改变语义状态或历史 ACK；只有 commit 才公开已安装的收据。旧 checkpoint 清空，writer epoch/revision 递增，原历史推理与采用收据保留。
4. Agentd 在最终真实 Memory read 之后重新读取 CURRENT，以同一新取得的时钟复验 retained view、selection 和原 Replay 时间窗。随后同步 commit 原 partition、替换原 bundle owner 的预检值。两项本地内存安装之间没有 await 或可返回错误的操作。已经完成的 Artifact 发布不属于这两个安装，也不会因采用失败而被伪称回滚。
5. Native 只接受其 sealed 原 proposal：完整 prepared update 必须相等，原 publication source 的 dataset 与 lineage 必须匹配。它把真实原 Replay capability 传入具体借用 owner context，未增加 forwarding trait 或 Worker→Artifact crate 依赖。采用后的来源/current 复验若失败，`AfterAdoption` 保留实际已 commit 的结果和收据，调用者可查原 owner 历史。
6. 成功的 `NativeAdoptedCellHeadV1` 保留原训练 Replay。下一消费必须同时通过原训练来源和下一请求来源的真实 Memory 复验；不能只留下一个授权摘要。首版有意限定两者由同一实际 Memory owner 提供，未声称实现跨用户或跨进程来源恢复。

## 下一请求确实使用什么

`CurrentAdoptedCellHeadV1` 借用实际当前 bundle、Cell partition、Artifact owner、独立 selection 和真正冷加载的 new head。每次消费核真实采用历史与当前定义摘要、writer epoch、source frontier、bundle head、完整组件及 CURRENT。历史收据不能把已经前进的 owner 恢复到旧状态；同一历史收据也不是新的使用许可。

Native 后继消费重新读取下一请求的原 opaque observation 和 durable Native record，使用既有严格 `original_record` 与 `complete_request_input`。原 ID、完整输入、输入 digest、真实 Encoder identity 和 generation 必须与该批次逐值一致。原 batch 不可重标 generation，不把 terminal label 当成输入特征。

在真正 head 算术开始前，已完成 CURRENT/文件 I/O 的 callback 用新时钟复验 retained artifact views 及两项来源时间窗。输出返回后再读真实来源 owner 和 CURRENT；任何后验失败不交付输出。这里的重复读回不是跨数据库的原子撤回屏障，无法把并发源撤回和文件替换锁成一个全局事务。

本首版仍沿已存在的 terminal capture / Replay 入口。第二请求先产生真实 terminal capture，再对其原请求输入执行新 head 的 advisory readout；它没有把该请求的 teacher response 替换成新模型响应，也没有承诺 Sparse policy/action/effect 已执行。训练用 action row 与 Sparse activation index 仍保持各自原语义。

## 新回归源码的真实范围

Neuron 新增 4 项，模块为 `cell_owner::adoption::tests`：

- 原 owner 先真实提交一步产生 checkpoint，再采用 successor；旧 prepared work 被拒绝且不调用 model，checkpoint 被清空，历史收据仍可读。
- 错 predecessor/generation、stale snapshot、pending dispatch 的拒绝不改变原 owner。
- 原 inference/adoption 共用有界历史容量、ID 冲突拒绝，旧 adoption replay 不能回退后续 frontier。
- 未 commit 的 opaque prepared value 被丢弃后没有实际 ACK，真正 commit 后才从原 owner 读回收据。

既有 `native_q24_encoder` target 新增两个 Linux 顶层函数，总数由 11 变为 13：

- `adoption_tests::published_head_adopts_same_owners_and_next_original_request_consumes_new_generation`：第一个原 Native 请求经真实 base/adapter 两矩阵、独立 FinalUse 与 metrics WAL、同一 sealed observation、原双目标门和 writable Cell owner，得到并发布实际候选；随后在原 bundle/partition 上采用。第二个不同 ID 与不同完整 body 的真实 Native 请求，经新代际 owner 真正执行两矩阵并冷加载新 head，得到当前权重的 readout。测试还覆盖旧代批次、错误 ID/输入、过期 selection，以及 owner 前进后的历史重放。
- `adoption_tests::adopted_native_use_rechecks_training_source_next_source_and_actual_withdrawal_owner`：在同一个顶层 test 内，Training 和 NextInput 两个子场景分别重新创建完整 Native/Memory/Artifact/Cell owner 夹具；每个场景都有独立的两个请求与真实更新、发表、采用。每次仅撤回一种 Replay，另一来源在失败前后均实际复验成功；typed Native use 必须返回 Source 错误且无 head owner attempt。各场景再通过真实 Artifact withdrawal owner 撤回 dataset，要求 current head use 拒绝。原 bundle/state 历史保持存在，未模拟跨库回滚。

根审查曾指出 a80 原测试先撤训练来源、再撤下一来源，后一个失败可能被前一个撤回遮蔽。该设计缺口保留在提交历史，本修复以两个 fresh 子场景闭合，不把旧断言称为隔离通过。顶层数量仍为 13；第一个新增 test 有两次 capture，第二个有两个子场景、每场景两次 capture。若两项都实际运行，合计六次新 capture；没有复用第二次终态去优化第一个候选。它们不是留出模型质量实验，显式 tensor、teacher label、签名密钥与 calibration 都是功能测试夹具。实际运行次数当前为 0。既有 publication helper 仅改成返回其本来就实际加载的 head/manifest/source；没有额外发表同一候选。

数值比较保留实际原 head 的系数，并在第二请求的同一个真实标量 feature 上独立计算 old/new Q24 affine logits。真实新 head 的输出必须与 new 算式一致，且与 old 不同；同时 old head 的正式 evaluate 对该真实新代 batch 必须返回 GenerationMismatch。比较没有重建或重标 SharedFeatureBatch、request ID 或 generation。这个数值差异断言不声称第二请求的质量提高，真实数值与断言通过仍待指定 Native 队列执行。

## 权限、成本与剩余边界

采用的权限仍来自显式持有真实 mutable owners 的受信宿主及其独立候选/calibration 准入。content selection 只允许精确内容加载，不自动授予学习、采用或效果权限。generic Agentd 宿主必须自行准入原 dataset/source 的准确关系；Native typed 入口用原 process-local capability 完成该关系，不能从 DTO 反序列化得到它。

预测 attempt 的 `owner_calls` 记录一次当前 head API 尝试，不是所有内部读取或完整算术次数；`output_returned_before_final_source_admission` 只表示该调用曾成功返回结果。elapsed 只从 head API 调用开始，包含后验来源/current 检查，不包含前置 Replay 读取、历史 capture、Encoder 或原训练工作。因此没有把它当作完整 PoUW 成本，也没有为历史 Encoder 成本重复计新 work。

尚未关闭的部署/研究要求包括：真正外部发行的 pretrained 权重与独立质量材料；新 head 对应的实际 calibration / evaluation 可信准入；默认普通 provider 或 CLI 的显式配置；接到响应产生前的实际 policy/serving 消费；跨进程 durable bundle/Cell definition adoption 及原 source capability 的合法恢复。既有 `CellOwnerJournalV1` 的冻结定义表没有改动。当前采用收据只描述这两个真实进程内 owner，不能称 durable activation、跨 Memory/Artifact 原子事务或 foundation-model 质量提升。

## 交给唯一队列的资格命令

```text
just test -p codex-hepta-neuron
just test -p codex-hepta-agentd --test native_q24_encoder
```

沿原 source-built CLI / Native host / Linux runtime 的现成环境执行，不另开替代 provider。根代理组合其他源码后必须记录新精确 SHA；源码合并后的测试结果不能倒填到本分支。测试门完成之后，按仓库顺序运行最终 scoped `just fix` 和 `just fmt`，保留其源码差量，之后不重新运行测试。本变更没有 Cargo/Bazel 依赖调整，也没有新增 compile-time 外部文件读取。
