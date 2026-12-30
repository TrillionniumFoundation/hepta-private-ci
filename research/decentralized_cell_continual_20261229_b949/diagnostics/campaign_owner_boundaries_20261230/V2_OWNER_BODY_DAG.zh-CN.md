# 原 artifact owner 的完整 V2 正文与有界祖先图

日期：2026-12-30。仓库：TrillionniumFoundation/hepta-private-ci。

**状态：源码已实现、分阶段推送并逐文件读回；原生编译与测试尚待统一队列验证。** 格式检查和静态审查不构成运行通过；版本祖先图不等于任意神经 Circuit、生产采用或 foundation-model 训练闭环。

## 1. 固定来源与范围

代码固定在 [7a9430da1589a6ed6802a0c65159cb0881472d06](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7a9430da1589a6ed6802a0c65159cb0881472d06)，tree 为 dfdc054e3df206418cf0eb0f0de4788be74f5baf，分支 feature/v2-owner-body-consumer-20261230-b949。基线 48a30b21984ffb0c208b89749f92adc2edae8bb6，共 18 个源码/测试文件。统一验证源须保留另一条 0d20 原生 fixture 接口修复；root 正基于包含该修复的 a1aeb 合成，不能覆盖回旧基线。测试结论应绑定实际合成 SHA。

| 提交 | 范围 |
|---|---|
| a908b9c08de57718b1473051a5f5697163a637a8 | 有界规范正文 codec、原 Prepared snapshot 校验 |
| 9c47ff0a6548ae894f14847a519c763b0bd0a3bb | 原 owner 持久顺序、正文读取、CURRENT 与原 ACK 绑定 |
| 97a941f8019abdf1e536169c43df4e675a3d921c | 正文持久化、冷重启与损坏拒绝回归 |
| 9374c806aefad66b45c5ac07095492f6bf6aceb9 | 不透明祖先视图、typed pin/cache 消费入口 |
| 9bcdade735fa9d63bb584dd3979e29c389e4a02d | 真实 DAG、目标来源撤回、CURRENT 变化和规模边界 |
| 0cee650d2283d0772c52902e9ae672a7c9a24060 | 原签名只读 proxy 的状态传播，保留生产 publisher 缺口 |
| cdeff1d56daf53483de16656b523eec8968a92cd | CellHead ridge/campaign 共用冷载与预测接线 |
| 7a9430da1589a6ed6802a0c65159cb0881472d06 | 多父数值消费、冷载、A0 恢复与缓存失效回归 |

精确 Git blob、SHA-256、字节数、行数和 formatter 每一步完整 stdout/stderr 见同目录 V2_OWNER_SOURCE_EVIDENCE.json。以上是源码交付，不是测试通过或上线记录。

## 2. 对早期报告的勘误

此前完整 V2 manifest/admission 存在于 publication request 与内存 transaction snapshot。普通 owner 的磁盘 checkpoint 保存 intent/admission/state 摘要、scope/head 和 durability receipts，registry 保存 V1 兼容投影。它们**没有保存可独立冷读的完整 V2 正文**。旧冷载还依赖调用方传入 manifest。早期“owner 保留完整 V2 sidecar”只能指请求/内存对象，不能解释为磁盘正文已经持久化。[旧 checkpoint](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48a30b21984ffb0c208b89749f92adc2edae8bb6/codex-rs/hepta-learning-artifacts/src/owner_host.rs) · [旧 transaction snapshot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48a30b21984ffb0c208b89749f92adc2edae8bb6/codex-rs/hepta-learning-artifacts/src/publication.rs)

旧多父拒绝测试通过原 owner 写入了承诺及 V1 投影，并保留调用方声明；没有建立完整多父消费链，也没有证明父 artifact 已发布。本次保留缺失父反例，改为准确的 MissingArtifact 拒绝，另加真实父发布正例。[ridge 反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/tests/cell_head_publication.rs) · [campaign 反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/tests/cell_head_campaign_publication.rs)

## 3. 正文仍属于原发布事务

新增 codec 记录原 operation ID、完整 V2 manifest、原 V3 admission、expected registry predecessor、intent digest 和 Prepared-state digest。编码上限 64 KiB；ID、dataset、lineage、parent 数量在分配前有界。解码复用原 manifest/admission/intent/state 校验，拒绝非法 authority 位、非规范顺序、超长输入、尾随字节和声明修改，不把摘要当许可。[codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_codec.rs)

正文位于原 owner root 的 manifests 目录，按完整 manifest digest 定名。先保留原 Prepared checkpoint，再 create-only 或 exact-retry 持久化正文，随后继续原 payload、registry、witness、ACK 顺序。正文失败保留原恢复 fence；恢复必须提供原确切请求/snapshot。已 ACK 的历史查询仍只读；旧正文缺失时不从摘要或调用方当前声明补造正文。[原 owner 接点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_host.rs)

读取对照 signed CURRENT 中全部 V1 projection 字段、support digest、publication event ID、原 registry predecessor、原 ACK checkpoint 和 registry receipt。文件读取保留私有权限/单链接检查、共享锁、长度界、前后元数据检查和受限相对路径。并发恶意替换受信任父目录仍是宿主责任；标准库路径操作不证明所有祖先目录的原子安全。[正文 I/O 与匹配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_record.rs)

## 4. 祖先语义与资源界

VerifiedCurrentArtifactViewV2 字段私有，仅由原 LearningArtifactOwnerService 的签名 registry、完整正文和当前 withdrawal frontier 构造。它迭代检查所有 predecessor_ids，拒绝循环、缺失正文、缺失 artifact、不可用状态和超预算图。[V2 view](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view.rs)

推广的是原 ArtifactRegistry::validate_manifest 的**同 kind、同 objective 版本祖先关系**：每条边要求父先注册、子 generation 严格增长，所有父状态均为 Candidate。注册顺序保留原单父路径“注册时父已存在”的约束，避免先承诺未知父、后补记录被视为已成立的历史。[原 V1 规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48a30b21984ffb0c208b89749f92adc2edae8bb6/codex-rs/hepta-learning-artifacts/src/registry.rs)

| 界限 | 消费上限 |
|---|---:|
| 唯一节点（含目标） | 256 |
| predecessor 边 | 4,096 |
| 单节点编码正文 | 64 KiB |
| 全图编码正文合计上界 | 16 MiB |

编码上界不等于进程全部堆内存上限。真实 owner 文件夹具计划验证 256/257 节点和 4,064/4,128 边两侧；没有缩小预算。这是功能边界检查，不是吞吐量或并发训练性能结果。

它不支持把 encoder/model 与 head/parameters 的跨 kind 数据流暗当版本祖先。那部分仍需要显式类型端口、epoch/bundle 和真实 route/serving owner。原 encoder/head generation 比较没有放宽。

## 5. 两类撤回分开保持

目标 payload 的 dataset 检查只使用其完整 manifest 精确保留的来源。A+B 目标因 B 撤回拒绝；正确重建、仅保留 A0 的 g10 可保留 g9 的审计历史，而不自动重新继承已剔除 A/B dataset。祖先正文按原 admitted_at 核对，目标正文在当前时间和当前 withdrawal frontier 下重新准入。声明来源是否完整、统计是否真实来自这些来源，仍由原 trainer/source/semantic owner 保证；新的视图没有补造该证明。

artifact 的可用性状态则沿**全部实际父边**传播。g9 或其中任一 artifact 父被 revoke/quarantine 时，后继仍拒绝；恢复 A0 dataset 不删除 artifact 历史或绕过该规则。原 service 没有独立 lifecycle→signed CURRENT 写入口。本轮状态回归使用既有 ArtifactOwnerVerifierV1 的签名只读 proxy 与真实快照，并明确断言该 proxy 不能冒充原 service CURRENT。因此它验证图的状态传播规则，**不证明生产 artifact 撤回 publisher 已闭合**。[状态回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_state_tests.rs)

旧 prepare_dataset_revocation 只在私有 clone 上准备 snapshot-local 改动，按 V1 support_digest 匹配 dataset。现在 V2 support_digest 承诺的是完整 manifest digest；不能用旧 helper 自动映射 V2 dataset，也不能把它当作 source ACK、fenced persistence 或 CURRENT 发布。本轮使用完整正文的 source_dataset_digests 和原 withdrawal registry。[旧 helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48a30b21984ffb0c208b89749f92adc2edae8bb6/codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs) · [原边界文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48a30b21984ffb0c208b89749f92adc2edae8bb6/codex-rs/hepta-learning-artifacts/DATASET_REVOCATION.md)

## 6. CellHead 的实际消费入口

新增 load_pinned_candidate_v2 与 RevalidatingCandidate::with_current_v2 接收原 owner 颁发的不透明 target-scoped view，复用原 payload pin、registry 前缀检查和缓存生命周期。CellHead ridge/campaign 的共用 load_bound 和 predict 已接入；传入 manifest 必须等于磁盘正文恢复的完整声明。预测先取走缓存，再取当前视图；任何读取、父图、owner、时间或 dataset 准入失败都不重新放回缓存。[typed pin/cache](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/pinned_v2.rs) · [CellHead 接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/src/cell_head_publication.rs)

没有完整正文的旧 V1 记录不能凭 support hash 或调用方 manifest 进入新路径。terminal 的旧 V1 多父限制也没有被顺便放宽。本次不更改 serving/adoption 的 owner，也不赋予 selection、promotion、effect、FinalUse 或支付权限。外部 Memory/source/semantic 许可和可信 clock 仍须由宿主在实际使用边界重新核实。

## 7. 回归范围与尚待执行的命令

| 测试入口 | 源码注册数量 | 覆盖 |
|---|---:|---|
| owner_service::tests::manifest_record | Unix 5；其他平台 4 | 真双父发布与冷读；8类坏正文及缺失；历史 ACK 不回填；Prepared 恢复；原 ACK；Unix 路径/权限 |
| owner_service::tests::dependency_view | 8 | 菱形祖先与 A0/A/B；坏父正文；kind/objective/gen/注册顺序；cycle；fresh CURRENT 与目标 cache；真实规模界；单独限定的 signed proxy 状态传播 |
| Agentd cell_head_publication | 6 | 原 ridge 回归及新增真实双父 cold-load/predict |
| Agentd cell_head_campaign_publication | 6 | 原 campaign 回归及新增并行 g8 父→g9、g10 A0 恢复、目标/父正文损坏关闭缓存 |

正文/图测试：[body tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_record_tests.rs) · [DAG tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view_tests.rs)。实际 CellHead 文件链路：[ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/tests/cell_head_ridge_dependency_tests.rs) · [campaign](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/tests/cell_head_campaign_dependency_tests.rs)。

数量来自源码注册，不是测试 runner 的运行报告。owner 测试中的状态案例通过原签名只读 verifier；生产 lifecycle publisher 仍缺失。ridge 两个 artifact 父记录允许共享同一合法 payload；它们不是两份独立贡献或去重证明。数值数据、签名密钥、dataset/source 声明均明确是 fixture，不构成真实用户许可或模型收益证据。

统一队列应在最终合成固定源运行：

    just test -p codex-hepta-learning-artifacts
    just test -p codex-hepta-agentd --test cell_head_publication --test cell_head_campaign_publication

之后依项目规则做 scoped just fix 和 just fmt；不得把此前测试当作随后改动字节的测试通过。本分工没有启动额外 Rust 队列。

## 8. 已完成的格式观察与仍未闭合项

原 formatter/justfile 未改。在隔离局部目录执行的 just fmt 和 git diff --check 均返回 0：正文阶段 job 1a2c8408454-49c7-26338，完整 wrapper stdout/stderr 为 185,993/0 bytes；图与 CellHead 阶段 job 1a2c85412ae-49c7-266c7，为 188,707/0 bytes。所有输出按 byte cursor 完整读取。详细源摘要和每个命令的完整输出见 evidence JSON。局部 formatter 目录不是完整 Cargo checkout；语法/格式成功不代表类型检查或测试成功。

仍明确开放：

- 最终合成 SHA 的原生编译、所有相关回归、lint/fmt gate。
- 原 product lifecycle→signed CURRENT 发布、撤回源 ACK 和生产撤回分发。
- 实际 serving/adoption、独立选择和 expected-current campaign 切换。
- 真实训练轨迹、统计和目标保留来源之间的外部授权/语义证明。
- 跨 kind Circuit typed ports、独立本地 generations 的 epoch bundle。
- 真实并发训练/推理收益与 I/O 性能；本次 correctness fixtures 不替代性能实验。
- BP 替代、全模型能力合成和 foundation-model 收敛目标。本次局部线性 head 工程不构成这些目标的证明。

后续性能审查会针对每次预测重读完整祖先正文与 ACK 的实际文件访问，分别记录 DAG 预算、registry 线性扫描和原 CURRENT discovery 的范围；不把 256-node 上界误写成所有目录遍历或整条调用链的固定 I/O 上界。
