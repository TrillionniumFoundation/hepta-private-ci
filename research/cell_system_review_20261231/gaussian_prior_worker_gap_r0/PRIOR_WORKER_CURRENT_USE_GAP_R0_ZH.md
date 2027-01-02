# 原 Gaussian worker 到 prior-migration：固定源码接线审计

## 当前结论

固定生产 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44` 已有可复用的原计算进程生命周期，但尚没有 prior-migration 的完整调用链。缺口位于显式 worker profile／feature、不同的完整字节协议、正式 native 注册，以及原迁移 owner 的一次见证派发和回执消费。typed request、非零 archive 摘要和数值输出均不能单独补齐权限。

本审计取得 20 个完整固定文件，共 192,035 B，身份见 `SOURCE_INDEX_R0.json`。审阅只读取源码；未改生产、未编译、未运行 Rust/native/worker/参考。78-call 是另一条尚未执行的独立门；待资格的 native bridge、48 源 Unissued 结构候选和 ACT 候选不计为这个固定生产版本的现有能力。

## 已存在的入口和复用点

以下 worker 路径均位于 `codex-rs/hepta-infer-worker-host/`。

| 源码／入口 | 实际行为 |
|---|---|
| `src/bin/hepta-infer-worker.rs::main` | 在 arg0 与 owner 初始化之前，只为显式 `gaussian-pairwise-frame-v1` 走纯计算分支。 |
| `src/native_cli.rs::parse` | Gaussian 仅接受四个参数：profile、local-purpose；purpose 只有 fresh-transition／deterministic-replay；拒绝混入 owner 参数和未知 profile。 |
| `src/gaussian_pairwise_stdio.rs` | 限量读取、完整 decode 后调用 frame native；正常完整结果才写 stdout。 |
| `src/gaussian_pairwise_worker.rs::{Prepared,OwnedWork,perform_owned}` | 固定 executable 私有副本、一个 Semaphore、原 Completion；已取得计算槽的任务继续持有完成记录，不能以丢弃等待者为由再派。 |
| `src/gaussian_pairwise_worker_process.rs::{command,collect}` | 固定 argv、env_clear、完整 stdin/stdout/stderr/wait；只在完整正常 IO 与 request decode 后生成私有 normal return。 |
| `src/gaussian_pairwise_cell_port.rs` | 消费原不可 Clone 的 witnessed dispatch；保留 invocation、worker/archive、clock/cost；原 journal 持久回执之后才 release。 |

这些现有路径可以复用，不需要另造子进程监督框架或状态 Map。原 512 MiB executable pin、5 秒调用墙钟、2 秒 cleanup 不能因新 profile 自动扩大。stdio 自身的 AS 512 MiB、CPU 5/6 秒及 core/fd/file 限制也是独立上限。`reaped` 只证明原 Child 已 wait，并不等于进程组全空或宿主失联后的恢复。

## 协议和语义的确定性不匹配

`GaussianPairwiseRequestV1` 使用 `GPACKV1\0`。Seed 输入 1,872 B，Step 输入 19,456 B，输出固定 17,584 B。其私有 transition 仅 Seed／Step；Step 输出绑定同模型 tag、前帧完整 digest，并要求 cursor／sequence 各推进一、prior_sum 不变。

已生产的 `GaussianPriorMigrationRequestV1` 使用 `GPEDIT01`，输入恰 21,072 B：64 B 头、两个完整 1,712 B 模型和原完整 17,584 B frame。输出恰 17,648 B，为 64 B `GPEOUT01` envelope 加完整 frame。它保持 cursor、history 和 observation sequence，改变 target generation／prior；不是一次新观察。

原 stdio 的长度和解码会拒绝 prior 请求；原 collect 的 17,584 B 输出上界拒绝完整 prior reply。剥去 64 B envelope 也不符合旧 Step 的推进语义。因此不能只放宽旧上界、截断 metadata 或把迁移重标成 Step。

## 正式注册和权限缺口

完整 `hia/toolchain.json` 实际为 193 modules + 两个 platform components。Gaussian 模块只有 `gaussian_pairwise_frame` 与 `gaussian_pairwise_forecast`；`hia/owned_allocator_backend.py::MODULES` 精确对应这两件。`utils/hia-native` 的 manifest／lib 没有 prior feature 或调用导出，Neuron 的生产 prior codec 没有 `execute_local_native`。独立 native bridge 候选仍须按原 Core、opt-in、owned allocator／ET_REL／B3 和新真实链接身份完成资格，不能继承旧 frame 结果。

`GaussianPairwiseCellPortV1::new` 仅校验非零 archive digest，注释明确由原 artifact owner 在构造前认证 archive 与 pinned worker。它自身不查询 Artifact CURRENT，不签发 selection 或模型采用。Neuron `cell_gaussian_worker_port.rs::check_gaussian_port` 核原 live owner 和定义中的 worker/archive；实际 dispatch 绑定完整 admission、原请求和 deadline。这些都是 Seed/Observe 接口。

已有 `cell_journal_gaussian_prior.rs::prepare_gaussian_prior_source` 由 live journal 读取完整 source pair，核当前完整模型和 generation，再构造 request。返回的可 Clone `CellGaussianPriorSourceV1` 是只读历史观察；该方法没有持久 pending、派发或 target 安装权。

现有 `CellGaussianWorkerPortV1`、dispatch/admission/settlement 固定旧 kernel/request；reconcile 明确只接受 17,584 B。还需要原迁移 owner 绑定 source checkpoint、fence／revision、两个完整模型、selection/artifact／recipe、profile/archive/worker、目标 generation 与原 clock/deadline，并产生不可重建的一次见证派发。公开 numeric reply 或裸 byte DTO 不得作为 admit 输入。

`cell_sequence_bridge_v1.rs` 的 Assigned control→Cell pending→原执行→只读恢复／commit 顺序可作接口参考，但它是 Neuron feature/model 的具体入口，其授权或 receipt 不能转移为 prior Gaussian 权限。Artifact 资格、current-use、一次计算事实和最终安装仍由各自原权威端口承担。

## 最小后继实现面

1. 在原 worker 私有闭合集合中区分 Frame／Prior 请求和结果，继续使用同一 `Prepared`、Semaphore、Completion、`perform_owned`、`collect`。用 profile 对应的长度和 decoder；保留旧 frame 对外 API 与旧 profile 的精确边界。
2. 增加独立 opt-in 的严格 prior CLI／stdio 分支，位置仍在 owner／arg0 初始化之前；完整 17,648 B reply 保留在私有正常结果中。不是只留下 frame、摘要或 caller 自称成功。
3. 由原迁移 owner 产生真实 witnessed dispatch，薄 host adapter 消费它到原计算槽并绑定完整 request/reply、invocation、profile 和 archive。具体迁移 dispatch 类型尚未实现，本报告不把拟议 API 当作已有能力。选择、Unissued→采用与安装由独立 owner 片继续负责。
4. 完整正常 IO 后保留 late return；最终提交仍重新核 current、deadline、取消和 source fence。真实 wait 后的 crash/I/O failure 与 UNKNOWN 分开；取消、kill-sent、PID、失联都不能清空 pending。先持久回执，再 release；release 失败不丢 ACK、不再派发。
5. 原始前缀和本地墙钟继续保管。CPU/RSS 未观察仍为 None；prepare 复制成本另列；本地迁移不被写成外部模型重发或零成本。原 5 秒/2 秒产品界限要由该新 profile 自身的实际资格检验。

后续必要定向验证包括独立 profile 严格参数和交叉协议拒绝、真实 prior 完整返回、已 spawn 后取消/drop 的原完成保管、数值拒绝与已 wait crash/UNKNOWN 区分，以及原 owner current 改变后拒绝使用但保留事实。这是待实现的验证面，没有在本次运行。

## 关键固定对象

worker `eda6c09f347b5eb8fb9d9bd9fe75117ebca1ca5a`；process `ab8e50a204cfa571bca100be4bc9478bb3005185`；host port `678fbd039771b4ce7a5e6408fb38e8d7635ac0c2`；stdio `86a67dcaa7c59ecfa9ded4226b6085d39ba981e1`；prior codec `4bcffd1f39a0ce5de380afe43086b30a51cb2cd1`；journal worker port `e2fdac9f926816a7662ce726ec875a48cb281f51`。全部索引给出完整长度/SHA/Git 身份。

结论限明确 revision 与这些真实接口，不以局部未见替代全仓不存在；不覆盖后续未资格源码。后继变更必须保留当前其他生产增量与各自原始结果。
