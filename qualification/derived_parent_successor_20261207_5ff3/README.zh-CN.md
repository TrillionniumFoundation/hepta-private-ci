# 旧 Replay 到期后的真实新批次：Prepare → 精确 work → 新 ModelUpdate → gen3

本层关闭一处具体原生接线缺口：原始 Replay 和 Memory 有效窗已经自然到期后，由真实原 owner 单独签发 Prepare，实际严格 journal 生成新批次的 preview，再由原源管理员签发该 **真实 preview.digest()** 的 ParentUse，由新源管理员另发 ModelUpdate。在同时持有 A 来源 ParentUse 与 B 来源 Replay 的原生借用内，执行一次真实 fit、严格 journal 完成和 gen3 Artifact ACK。

这是同 agent、不同实际数据库、固定人工样例的受控集成测试。本层保留了原 Published/shadow 对象；不是 Stage8 全进程冷恢复，不是外部 agent 的真实轨迹采集，也没有独立 Evaluation、采用、PoUW 或结算。Stage7 的独立 cold 结果继续按原资格保留，不能将两份测试拼成未执行的 cold 新训练。

## 为什么需要新的 Prepare

原有 ParentUse 绑定某个 successor work。新训练的 work digest 只有原严格 journal 在真实 learner 上生成 preview 后才能确定，而构造数据、编码、累计和 preview 本身已经需要源与父模型的使用权限。因此不能把旧 work 的 ParentUse 宽化，也不能把配置摘要或预备意图冒充最终 work。

新接口分开三个实际摘要：

| 对象 | 本次实际摘要 |
| --- | --- |
| 单独批准的 Prepare 意图 | 21cd9f6592dc72dce132b9a6c4ce4007fc8ba209fc950ccd4cef34a6de9a80c6 |
| 原严格 journal 的真实 preview work | abeca050f813508b33f27a3efdb30a42961a22b9ecd678e6415f27121aae3e4b |
| 可冷读的描述性 route 字节 | be0598742b0408279380591877559f6b79b54c103494999372d5cf7c0eb4cfef |

Prepare 的操作类为 cell.head.prepare-successor.v1，目标是 hepta.neuron.published-cell-preparation.v1；它显式绑定原 source origin、consumer、Artifact CURRENT pin、意图和预算。它不是 ParentUse、ModelUpdate 或 Evaluation。

新 reauthorization preview 只能从已获真实 ParentUse 的原 parent 读取中产生：原来源元数据、原 registry verifier、Current、实际 ACK、payload 和祖先都要经过现有校验。预览没有签发能力。原管理员在同步借用释放之后调用原 registry；新 grants 不修改旧 journal，不重解释旧 Replay，不延长旧 TTL。

## 原生实现与权限保持

Memory 新混合入口 with_shared_origin_replay_pair_v1 同时持有两份原数据库的 BEGIN IMMEDIATE。旧侧检查确切历史源身份、当前 policy revision/撤销、Memory revision/生命周期和 citations；旧 expiry 只作为被新派生权引用的历史字段。新侧继续通过原 read_evidence 校验真实当前 Replay。两侧共享一个内容和执行预算，合计最多16个源 grant。重复 canonical path、inode 或不合法单链接文件拒绝；排序为实际 agent 与 canonical database path。

Host 层按同一顺序取得两份 Current mutex，选择各自原 registry，构造不能由 JSON 或公开字段生成的 CellHeadParentReplayEntryV1 / CellHeadPreparationReplayEntryV1。新 Replay 每次嵌套 source/ModelUpdate 检查也会检查旧侧实际派生 lease。所有进入后的结果与 authority、旧侧 Current、两个 owner Current、旧来源 metadata、新 Replay、SQLite release postcheck 分开保存。超时不能证明没有执行。

CellHeadPreparedSuccessorV1 没有 Clone 或 Deserialize。它来自实际 Prepare + fresh Replay + Artifact 读取内的原 journal preview，核对完整 fresh source grants、rows、父 artifact 与 action binding。它提供给管理员的只是 binding 提案；真正训练需要原 owner 新签发的 exact work ParentUse 和新源 ModelUpdate。run_prepared_successor 消耗该对象，重新生成实际 preview 并比较，进入原 journal admit/run。只有实际有序双 owner 构造的 joint entry 才可进入这条接口。

发布使用原 Artifact owner，在同一 A/B 当前借用内先验证原父本，再由现有 signed publication transaction 检查前沿并 append，最后保留所有源 postcheck。append 按原合同推进 registry frontier；它不是模型选举。新 gen3 的单独 B origin **不能被解释为完整继承权限**；逐祖先 source-authority 的聚合格式尚未实现，是下一项独立工作。

## 真正运行与失败总账

受验 codex-rs 树：766fe23d4fe9ffb45f03ce34f2df231cc5bf8e29。完整原源码、source.json、intent、receipt、stdout/stderr 均归档，受验基线为本地 0ba38a877d1401e875d8a321385bc7a0380c5e4e。

- 原生集成：Nextest 4191d5e6-b46b-4ee7-8adb-23cc14b9ad25，1/1 通过，23.288 秒；含构建的 just 调用 29,567,176,792 ns。
- Memory：Nextest e2b2cae2-0a8c-4374-abe6-a13041d07f8b，同一受验树，7/7 通过，0.858 秒；308 项未选。包括原有3个 metadata 回归和新增4个混合入口测试。
- 第1次尝试编译失败：测试 helper 的 WitnessStoreError 转换、ridge 嵌套字段两处错误，0 测试执行、0 fit、0 publication；生产模块已经编译。原源与错误完整保留。
- 第2次尝试因负控断言失败：改变 learner 在更早的原 request 检查被拒绝，未进入新 fit，测试却期望后续 ContextMismatch。该失败运行没有在断言前保存确切 inner enum，不把推导写成当时观察。通过运行先保存了真实 Err(Learner(InvalidInput)) 与 Empty journal，再精确断言。生产授权检查没有放松。
- 第2次运行实际完成1次初始 fit、2次发布；通过运行完成初始和新 fit 各1次、3次发布。因此本层全部尝试合计 **3次 fit、5次 publication、0 provider call、0 NativeObservedTurn**。不隐藏失败运行的已发生工作，不把它们当额外统计样本。

本次原源15秒有效窗在1796624039000 ms到期，实际拒绝观测为1796624039034 ms。普通 Replay 返回 Memory(AccessDenied("shared use unavailable"))。新 Prepare、当前 ParentUse 都在原 expiry 之后实际另签；Prepare/ParentUse 为120秒，新源 Replay/Memory 为60秒，新 ModelUpdate 为30秒。没有改变原 Memory recovery authority、clock、Artifact manifest、writer 或祖先期限。

## 负控与实际产物

ParentUse lease 不能通过 Prepare verifier，Prepare lease 不能通过 ParentUse verifier；修改 Prepare 预算、重复实际数据库、把 Prepare 意图当 work 都在用户回调前拒绝。改变 learner 消耗了准备对象，但没有数值 attempt，journal 保持 Empty，必须在真实当前借用中重新 prepare。相同已完成 journal 的重复 admission 返回 AttemptAlreadyAdmitted，未重新 fit。

Memory 独立 fixture 分别只撤销 A、只撤销 B，另一侧保持干净，每次都拒绝。反向输入顺序的两个并发混合调用完成；两个来源共享预算，不能分别获得全额。进入后等待真实 deadline 的测试仍返回结果23，同时两个独立 postcheck 都失败，release 成功。该撤销资格是实际 Memory 混合入口，不能扩展成尚不存在的全后代 aggregate 验证。

实际父 gen2 SHA256 为10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50；新 gen3 为0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63。新产物与此前同人工样例的数值家族一致；本层新增的是过期后可核验的新授权/训练/发布路径，不能据此宣称新任务泛化或整合所有大模型能力。

实际 proposal receipt 的429,500 ns包含 fit、验证、冷解码与 retention；父模型 wrapper 为1,250,649,792 ns，完整双源借用为1,700,145,792 ns。三者是嵌套计时，不能相加，也不是 CPU 计量。没有逐项剖析签名、Current、fsync，因此不将差值归因于某个单一环节或宣称训练整体加速。

## 格式、审查与明确未闭合项

通过后，为每个新增文件保持500行以内，将 setup 语句原样移动至私有测试 helper；随后原 just fix --locked --offline -p codex-hepta-memory -p codex-hepta-agentd 和 just fmt 通过。两份无关旧文件自动修改已恢复。最终格式树2b4cd0193205b45d641b04486210ef27f4a6347a 与受验树分别记录，没有格式后重跑声明。9条所选集成测试 warnings 与完整 fix 输出保留，非 strict Clippy 资格。

Stage8 没有改依赖。Stage7 已完成的原 Bazel lock-update gate 继续有效，不能写成 Bazel 全构建/全测试。这里只执行所列1+7测试，没有全 workspace 资格。

仍明确开放：Stage8 整个进程消失后的 fresh work/fit CLI；实际外部 agent 用户授权轨迹；跨独立用户来源；gen3 及后代的完整 typed aggregate source-authority lineage 与任一祖先 policy 撤销；原 owner/manifest 的小时级续权；独立 Evaluation 与 label owner；实际采用、PoUW 与结算。Prepare cold 恢复接口本次已经编译，但该新接口没有在本层实际运行，不能冒称 cold 通过。

CONTRACT.md 在实现前冻结；verification.json 给出机器可读边界；evidence.tar.gz 包含全部失败/成功源码、原日志、实际公开 grant、journal、witness、ACK、payload、数据层与样式记录。没有导出 Artifact issuer 私钥。只有完整分层 stack 具备这份资格。
