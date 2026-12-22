# 固定原始 anchor 累积输入状态：实施协议与 g2→g3 合同差异

本阶段基线为 §9A 完整树 5729c54b10935e7030c2d6b58b2fa47c6c72dc8b，codex c08390009d692f44e1f194abfd721649198aba5d；独立副本 main:/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc/source。对应已发布 §9A commit 0e66fad49de6423380344a491c9230027eaf9d93 的 codex 字节相同。本地基线快照 f27b8d6cb337b4ceee0a5c31e5a290534832c3bb 不冒称 upstream 历史。

## 1. 本阶段实际实现

提供 opaque FixedAnchorRidgeStateV1。它是在同一真实当前 published g2 父模型之下收集的 pending numerical input，不是 g3 candidate、当前安装证明、adopted training lineage 或可恢复的授权。继续使用原 V1 prepare/load/fit guard，原始 Replay target 不变。

每一轮调用 §9A 的真实 owner/source 编译器，复验原 g2 的 Memory、Ledger、artifact 与全部保留新来源。discard 其 moving-prior delta statistics，重新使用原 NumericObservationRidgeProfileV1 的真实 g1 prior 与完整 g1 HeadLearningContractV1。累积源数/字节/行上限沿用 §9A；重新计算固定锚数值 snapshot 后再次检查 prospective dependency union≤64。

以 z_i 为 Q24 特征加 bias=Q24(1)，保存未正则化的精确整数 G=Σz_i z_i^T、B=Σy_i z_i^T 和完整唯一成员。append 只对新增唯一成员构造同合同统计 ΔG,ΔB，再 merge_exact；结果必须与同一组所有 owner-derived rows 的 from_rows 重建整个 HeadStatisticsV1 完全相等，包括 sample identities、contract、Gram 和 RHS。相同成员冲突拒绝；不同 Decision 等值保留。没有新成员时保留累计统计；新的样本身份不因未来数值 fit 可能不改变权重而丢弃。本阶段不运行生产 fit。

固定 objective 的正规方程是 C(G+λI)=B+λC_anchor。anchor 始终是原 g1；当前 published g2 身份只用于来源/谱系边界，不能作为新的正则中心。此实现没有维持逆矩阵或进行 rank-one downdate；为了核对成员和当前授权，每次重读并重建有界历史，因此没有训练速度优势声明。G/B 本身不提供一般绝对 SSE；没有增加完整损失或质量断言。

## 2. 保存、恢复与精确数值

checkpoint 使用独立版本 header，保存 canonical retained batch claims（原 policy、frozen receipt、原 signed relation）、父身份、anchor/contract、完整成员与每行值绑定、源闭包和整数 G/B。i128 一律是 16 字节 big-endian two's-complement，绝不经过 f64 或 JSON number。

文件上限沿用现有 32 MiB restore envelope。decoder 只解出有界 source requests；数值、成员与授权声明不会被解码成可信 HeadStatistics。restore 必须：

1. 调用者先经 §9A 实际冷读，取得当前 g2 CurrentPublishedRidgeParent；
2. 与独立保留、由调用者提供的 expected checkpoint digest/byte_count 比较；
3. 重新读取全部实际 owners、重建成员和 fixed-anchor statistics；
4. 完整 canonical re-encoding 与原文件逐字相等。

独立 expected identity 是恢复“该特定 checkpoint”的前提，不是从文件自己取出 hash 就算证明。调用者若主动改用另一 expected identity，可能是在声明另一合法纯数值集合；本模块不提供单调历史、抗 rollback 的 durable owner 或已安装谱系承诺。

writer 仅写调用者提供的空 regular staging file 并 sync bytes，前后重新读 owners。原子 rename、directory durability、可信 expected identity 的独立持久化由未来 host owner 负责。失败可能留下未授予任何能力的 staged bytes，但消费者关闭。不把两轮读称为跨存储原子 fence。

原旧来源或后来保留来源撤回、纠正、过期会拒绝 state 后续使用/恢复。这里选择拒绝，不执行自动 unlearning，不从已撤回 g2 的祖先谱系下洗掉旧依赖。独立干净 anchor 重建需要自己的 lineage/owner 资格。

## 3. 合法 g2→g3 的最小差异

### 现有 V1 精确绑定

- agentd/shared_ridge_profile.rs::prior_head 固定 generation=1、实际零 action/value/U 权重和 bias。
- 同文件 parameter_scope 以 domain hepta.shared-ridge.action-weights-and-bias-target.v1 绑定 prior.head_digest、feature_schema、action_schema、normalization 和 regularization，产出 hepta.ridge.action-head.v1:<digest>。prior.head_digest 的 canonical head 内容包含 g1 generation。
- 同文件 contract 绑定实际 original prior_digest 与 generation=1。
- agentd/shared_ridge_source.rs 经真实 Memory Replay use 校验 purpose.parameter_scope 与上述精确 target；新状态没有删除这个检查。
- shared_ridge_cell.rs::validate_initial_parent/fit_ridge 与 shared_ridge_publication.rs::load_ridge 保持原固定初始父约束。
- neuron/head_learning_contract.rs 的 merge_exact 只允许完整同合同且不重叠 samples；head_ridge.rs 的 prior digest 和 fit 要求实际 anchor generation/参数相符。
- neuron/cell_ridge_update.rs::CellHeadRidgeLearnerV1::new 将 definition.runtime/head/generation 与同一个 prior 绑定；propose_measured 再要求 request.from_generation=prior.generation，candidate_generation=prior.generation+1。它不能同时表达部署基底 g2 与正则 anchor g1。

### 必须由真实 owner 授予或提供

1. **来源使用权：** 所有继承与新增来源，必须由实际 Memory owner 明确授予新的 descendant/fixed-anchor objective target；不能由同 Cell、同用户、相同参数或新 wrapper 推断旧 V1 grant 已扩张。现有 Replay purpose 的 opaque parameter_scope 可承载一个新版本 target，但 target 的定义、版本化 profile、所有者实际 grant 和 cold read 精确校验必须一起完成；未必需要修改 Memory wire enum，实际新授权不可省略。
2. **关系与原事件：** 维持原 Decision/event 身份。若新 scope 需要新的 source relation，必须按原 Generator/owner 合同重新证明“新 grant 与原事件的关系”；不得重签/改写原 Decision 来制造样本，或丢掉 g2 的原来源。旧 g2 的当前资格仍需其原闭包；新权限不能自动使已撤回祖先重新 eligible。
3. **部署父资格：** 实际 runtime owner 必须拥有参数文件/current slot，提供可重读的 current installed base observation、资源/版本/epoch 和采用 CAS/fence。published ACK、Selection、CellPopulationRunV1 table/version_vector、pending inference token 都不足以代替它。
4. **提交与采用：** candidate publication 的 authority、独立评价/selection、真实 adoption 仍各走原 owner；checkpoint descriptor 与元数据类型不能产生这些 authority。

### 仅需明确数值合同，但仍不能单独开放生产 fit

一个未来版本化 FixedAnchorRidgeObjectiveV2 应分别包含 original anchor artifact/head/contract/λ 与 cumulative unique-row snapshot/member/source bindings。另一个 opaque InstalledRidgeBaseV2 必须来自实际 owner，绑定当前 g2 artifact/head/definition/generation/slot version。

未来 learner 可以调用原纯数值求解器，以 g1 anchor 对累计矩计算 action coefficients；但随后需要独立的 current-base 适配逻辑：以真实 g2 比较参数是否改变、保留当前 g2 的非 action 行与阈值，将 candidate generation 设为 g3，绑定 immediate predecessor=g2 和 original anchor=g1。不能通过给 g1 head 改 generation，或把 g2 prior 喂入原函数来伪造这种分离。

NoNewRows 和 NoParameterChange 是不同状态。未来无参数变化仍须保留已收集新样本与矩；如何提交 pending collection 的 durable identity 与 installed lineage 需要明确 host owner 合同。本阶段只实现有界 pending collection，未发明这种安装提交权限。

## 4. 验证计划与证据边界

新增 6 项真实 owner integration：分批/全量/重复行等价；实际关闭重开三个 owners 后 checkpoint 恢复；独立 expected 身份与重哈希伪造数值拒绝；仅新来源 Ledger correction 使状态失效而 g2 仍 current；原 Memory 撤回使 checkpoint/append/restore 拒绝；成员冲突关闭累计消费者。新增 2 项纯 codec unit：实际 2048 行累计得到 >u64 的 Gram 与负 RHS 的 16-byte 文件 round-trip；短恶意超大 count 和非空 staging 不覆盖。

使用 normal just test 的原 decision_replay_binding target，及限定新增 codec unit 的 normal just test --lib filter。随后 scoped just fix、正常限定差异 just fmt，不在 fix/fmt 后重跑测试；前后字节分别封存。独立审阅由 research_evidence 负责，joint_review 的底层合同报告另行保留。此文是执行前协议；只有真实 gate logs/RESULT 才表示通过。
