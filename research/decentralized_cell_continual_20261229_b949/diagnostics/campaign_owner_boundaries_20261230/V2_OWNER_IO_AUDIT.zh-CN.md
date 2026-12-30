# V2 owner 消费路径的复杂度与 I/O 审查

日期：2026-12-30（America/New_York）。审查固定代码：7a9430da1589a6ed6802a0c65159cb0881472d06，文档后继为 7bfba49c317c788f0df3ace89758373b6d904724。此报告仅作静态源码审查；没有新增 native 构建、运行基准或性能实验，也没有扩展生产接口。编译与行为测试由统一 Mac 队列在最终组合源上执行，结果另记。

## 结论

新增 V2 消费校验有明确的图和单记录上限，但**目前不能给出整个 predict 调用与历史规模无关的固定 I/O 上界**。CellHead 每次预测都会重新获取真实 owner CURRENT，并读取目标及所有真实祖先的完整 V2 正文和原 ACK 路径。驻留缓存保留已解码模型与载入的 payload；它不缓存这些依赖校验结果。原 CURRENT 获取还包含历史 head、transactions checkpoint 和完整 registry snapshot 的读取。[CellHead load/predict](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-agentd/src/cell_head_publication.rs#L320)；[V2 read](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view.rs#L93)。

256 个节点 / 4,096 条边是**单次可接受 DAG 的内容边界**，不是全预测 I/O 或全历史存储界。它也不是任意 encoder/head/parameters 间的神经 Circuit 端口。本实现只接受同 kind、同 objective 的 artifact 版本祖先，没有放宽各模型 generation 比较，没有增加生产 lifecycle → signed CURRENT 的发布入口。[类型约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view.rs#L24)。

## 变量与实际约束

| 变量 | 含义 | 当前约束 |
| --- | --- | --- |
| V | 目标可达的不同 artifact 数，含目标 | 至多 256 |
| E | 每个不同节点的 predecessor_ids 长度之和 | 至多 4,096 |
| R | CURRENT registry 的全部事件记录数 | 至多 4,096 |
| H | heads 目录中被解码的 .head 记录数 | 成功读取至多 4,096 |
| C | transactions 中被扫描并解码的 .checkpoint 文件数 | reader 没有显式总数上限 |
| J_h、J_t | 两目录实际枚举到的条目总数 | 没有统一总条目上限 |
| L | 原 V1 投影单父祖先链长度 | 至多 R；不等同于完整 V2 DAG |
| U | withdrawal registry 的记录数 | 至多 4,096 |

图界来自 [dependency_view](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view.rs#L21)，持久化记录界来自 [limits.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/limits.rs)，H、C 与目录遍历的差别来自 [CURRENT reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L111)。heads 的容量判断使用已收集的有效 .head 数，不是全部目录条目数；非 .head 普通文件仍被枚举和检查。

完整正文单文件至多 64 KiB，至多 64 个来源、1,024 个 lineage digest、64 个 artifact 父节点；旧 checkpoint/head 单文件至多 16 KiB；registry snapshot 至多 8 MiB。正文解码还校验规范编码、原 manifest/admission/intent/Prepared 身份和完整原 checkpoint，不能把大小边界理解为跳过语义校验。[codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_codec.rs)；[host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L77)；[snapshot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/storage.rs#L339)。

## 一次成功预测的实际路径

1. CellHead 先取走 cache，再调用 current_artifact_view_v2。CURRENT/正文/祖先/来源准入失败时没有旧 cache 回退，必须显式 reload。
2. 原 host 发现签名 head 链，扫描 transactions 寻找与 CURRENT 匹配的原 receipt，读取并重放确切 registry snapshot。
3. V2 reader 构造 registration sequence 索引，迭代 DFS 遍历完整祖先。每个不同节点读一个完整正文、原五阶段 checkpoint，核对规范身份与 Register event、检查当前 Candidate；每条边检查父注册在先、generation 递增、同 kind/objective。
4. 对目标实际保留的数据源重新进行当前 withdrawal/time 准入。V2 构建和最终使用处还有原 owner 状态重验；重验核对 service 内存 head、storage/trust/scope、恢复状态、时间和 withdrawal frontier，**不另从磁盘发现 CURRENT**。
5. opaque V2 view 进入原 pinned cache，继续原 registry 前缀、确切 pin、原 V1 eligibility 检查，再执行 head evaluate。

定位：[host CURRENT 与重验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L896)、[service 重验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L186)、[DAG](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_view.rs#L158)、[原 cache](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/pinned.rs#L262)。

冷加载还经原 load_pinned_candidate 再读调用者提交的确切 registry snapshot 与 payload；预测不再次从磁盘读取 payload。冷加载的这次额外 snapshot 与 payload 读取不计入下述 predict 公式。[原 loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/pinned.rs#L117)。

此处是原 writer service 的同步读取，service 借用及原 writer fence 约束合法 owner 修改；它不是防止任意外部存储修改或横跨分布式推理的全局锁。独立只读 ArtifactOwnerCurrentReaderV1 有最多两次“读取后再次发现 CURRENT”的重试，但这里经 LearningArtifactOwnerService → writer host，不能把独立 reader 的双次发现次数套用到此路径。[reader 两条路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L82)。

## DAG 阶段：明确有界，但不只 O(V+E)

DFS 使用显式栈与 BTreeMap/BTreeSet，重复共享祖先只读一次，图管理约 O((V+E) log(V+1))。registration 索引先遍历 R 条事件，构建约 O(R log(R+1))，边验证另含索引查询。

每个正文还在线性 records slice 上寻找确切原 Register event，故最坏增加 O(VR) 次记录比较：256 × 4,096 = 1,048,576。现有 registration sequence 索引没有替代这个确切 event 匹配。[实际查找](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_record.rs#L128)。

成功 DAG 阶段为 V 个正文 + 5V 个 checkpoint；V=256 时共 1,536 个有界记录读取。正文编码字节累计至多 16 MiB，checkpoint 至多 20 MiB，合计 36 MiB。这个数只表示**单次成功 DAG 阶段的记录读取字节上限**，不表示平均读量、常驻内存、全 predict 上界或实测延迟。文件 open、路径/权限/metadata 校验、共享锁、规范化与身份重算、原 transaction 完整状态验证另有成本。[正文绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_manifest_record.rs#L103)；[恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L976)；[五阶段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L1108)。

withdrawal 查询只针对目标至多 64 个真实保留来源的内存 BTreeMap，查询部分 O(64 log(U+1))，另加 manifest 验证。历史父 dataset 不自动并入：A+B 目标因 B 撤回拒绝；正确重建的仅 A0 目标可保留 g9 artifact 历史而不保留 B 内容，但 g9 artifact 直接撤销仍沿父图拒绝。[来源检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/closure_v2.rs#L330)。

## 原 CURRENT 的历史成本不能遗漏

**head 链。** discover_current_head_unanchored 枚举 heads，读取所有有效 .head，构造按 predecessor 的 BTreeMap，逐历史 head 使用原已建立的验签规则验证链，再检查最新 signer/time。若设置独立保留 floor，还额外核对一次对应 head。H 的界约束成功接受的 head 数，J_h 枚举没有统一界。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L223)。

**checkpoint 目录。** current_registry_receipt 对 transactions 的每个条目进行 metadata 检查，对每个 .checkpoint 解码，再寻找匹配 CURRENT 的 receipt/witness。这里没有 C 或 J_t 的显式上限。不能把正常“每个完成发布有五个 checkpoint”的历史形态，当成 reader 强制证明了整个目录只有这些条目。这个结论是资源边界的源码发现，不是已测吞吐或攻击演示。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L111)。

**snapshot 重放。** read_registry_snapshot 不只是 O(R) 文本解析：每条记录调用原 registry.append；Register 若有单父，要遍历当时完整 V1 祖先链检查 eligibility，BTree 集合/索引又产生对数成本。因此单父长链的最坏重放约 O(R² log(R+1))，还包括规范重编码与字节摘要校验。之后新 V2 DAG 的 O(VR) 是额外成本。[重放入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/storage.rs#L369)；[祖先遍历](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/registry.rs#L188)。

令 a 为是否配置独立保留 head floor，取值 0 或 1。一次成功 writer-service predict 的记录文件读取次数可写作 H+C+6V+a+1（最后 1 是 snapshot），同时有 J_h+J_t 规模的目录枚举。相应读取字节的保守表达式为：

    16 KiB × (H+C+5V+a) + 64 KiB × V + 8 MiB

这是按各输入接受上限累加的静态式，未计文件系统元数据、签名/摘要计算、临时解码对象或数值 evaluate。因为 C/J_h/J_t 未有总界，不能将它化为一个与历史或目录库存无关的固定常量。它也不描述无效输入失败前的所有目录扫描工作。

## 保留的语义与下一优化约束

这一版完整 V2 view 是真实原 owner 发出的不透明只读能力，持有源 manifest 与承诺不等于宿主 source/semantic owner 的授权。它不提供选择、采用、执行副作用或新的 CURRENT 写入权。旧 V1 只有承诺而没有完整正文时继续拒绝，不能从 hash 补造。

可考虑的下一步是：原 owner 在同一有界同步请求中复用已经验证的 CURRENT/snapshot，或为确切原 Register event 构建一次索引；历史目录索引则必须与原发布顺序、ACK 恢复、floor/rollback 校验共同设计。实现前必须列出哪些文件可能被写入、哪些状态可能失效、哪些检查必须每次最终使用重做。**当前报告不实施这些优化，也不把缓存历史验证结果当作已经保持缺失正文/篡改/撤回拒绝的证明。**

仍未闭合：生产 lifecycle notice → owner fence → durable registry/signed CURRENT → witness/source ACK 发布链，以及每 Cell 实际 adopted/current generation 的 typed 采用回执。现有 signed proxy 状态测试只证明读取算法沿父图传播状态；它明确不修改真实 service CURRENT，不能当成生产撤销发布器。旧 prepare_dataset_revocation 仅准备私有 snapshot，V2 support_digest 绑定 manifest_digest，不能拿该旧 helper 自动映射 dataset 撤回。[既有范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/DATASET_REVOCATION.md)；[proxy 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a9430da1589a6ed6802a0c65159cb0881472d06/codex-rs/hepta-learning-artifacts/src/owner_dependency_state_tests.rs)。

正确性验证与资源验证分开记账：真实文件 fixture、冷重启和边界案例由 native 队列验证；并发延迟、目录历史扩张、syscall 数与峰值内存需要固定源后的专门测量。本报告没有把 source 注册的测试数量写成执行通过，也没有从正文持久化/DAG 正确性推出在线训练或 foundation model 性能。
