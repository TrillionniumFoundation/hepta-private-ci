# 目标字 IR 接入现有 HIA 参数事务：最小绑定审查

## 结论与范围

现有 Runtime 已有真正的 F32 目标字事务，不需要新建一层名义 native。原 PagedF32Owner.stage 把有序 [word_index, expected_u32, target_u32] 页交给真实 retained lease，逐字核返回缓冲；Scorer3AOwner 只准已经保存的两个 A 候选，并强制 AlwaysRestoreIssuer 和 TransitionOnlyControl。最小增量是把编辑语言的结果降低为原 triples，并保存一个绑定原事务上下文的数值证据 sidecar；不改 native opcode、SQL schema、原 head/reply、原 issuer 或 acceptance 权限。【S1–S5】

本文仅静读不可变源。没有打开 retained SDK store，没有 SDK/lease/native/norm/model/forward/数组/RNG 调用，没有读取新的真实候选或重跑目标。附 lower_to_existing_stage.py 是未 parse/import/执行的源码提案；它只返回原 stage 所需数据，不调用 stage。既有组件的 Python 字节验证不被改称 HIA native。

## 1. 真实接点

| 层 | 原接口与行为 | 可增加的最小内容 |
|---|---|---|
| 目标字 | f32_page.pack；wsp_f32_page_stage_v1 | IR 只输出原有整数三元组，不在 kernel 中重新做 scale、add、round |
| 参数所有权 | SnapshotOwner._begin / _finish | 原全 typed head 的事务 CAS；不新增平行状态数据库 |
| 私有候选 | PagedF32Owner.stage / _apply | 全 A 候选 SHA、原写集和原 lease 返回记录 |
| Pocket 绑定 | Scorer3AOwner、FixedPlan | 相同 9988 B 容器、3072 B A、非 A 原字和实际 parent 锚 |
| 数值补充 | 同图像 capture + fullnorm582 | 与此 stage/epoch/原字一致的独立事实 sidecar |
| 决定与恢复 | AlwaysRestoreIssuer / decide | 仍只返回 VerifiedRejection，原生逆向恢复，绝不正向采用 |

原页容量1024词、完整对象上限1048576词、通用写集上限8192。这里 Scorer3 的实际 A 是 (1,768)、3072 B，最多768个改词，mode固定 buffer，因此一个正向参数页和一个逆向参数页即可覆盖每个候选。实际调用数还必须包括原 transition/COMMIT 后观察，不能把“单页”写成整个事务只有一次 native。【S1、S2、S4】

## 2. 三种不能混同的 parent

1. **owner 当前对象**是 starting child 的 A 原字；完整 child adapter SHA 是 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。
2. **预算母锚**是原 parent 的三张完整 F32 effective matrix，来自原 snapshot；scorer.3 parent 矩阵 SHA 是 e24759b2dfe6a7ebe00455aee6d4a81f533ebf517aa8aec2010ad312c343e929。它不是 A 因子，也不是新 child 重设的锚。
3. **原模型/因子语义**是 nested_factor。A 的原字相同不等于将推理改成一个合并矩阵后仍逐位相同。固定 B 及其余四个非 A 因子、base/bias、原模型源与实际运行时，都属于数值来源闭包。【S3、S4、S5、S8】

两个固定候选的完整 adapter 身份分别为 DIRECT_RIDGE=02c7c02a25a8326ebc491ac0e3d96f202359c561bee89feec25ad152e4132d86 和 BP_FIXED_BRIER=9b2b4be00825c0767f614de6eb310839bd8605f10d63eeb6309b119152f40ceb。新增 IR 不能扩大成任意 A 搜索器；新的目标字集合仍需独立新研究资格。【S3、S4】

## 3. IR 如何进入原 stage

IR 冻结整份 expected_head，以及 selection、实际 A 的容器 byte span、有序整数 triples、全 A 与全 adapter SHA、原 numeric contract SHA、两种原写集摘要和独立数值证据摘要。IR 不接收 SDK URI、lease capability、accepted 或 quality-pass 字段。真正的 fresh lease 仍由原受信控制器提供。

lower_to_existing_stage.py 在普通数据边界逐项拒绝 duplicate JSON key、非规范编码、bool/float伪装整数、非有限 F32、写集或 raw bytes 不符。它依据原 FixedPlan 形成 stage_arguments，仍交由原 Scorer3AOwner.stage 做所有已有检查与原 SQL CAS。降低器返回的 evidence SHA 只是字节身份，不表示证据已通过验证。【S1–S5】

这里有一个具体的兼容性细节：FixedPlan 的 write_set_sha256 使用 compact canonical JSON **加换行**；原 owner 的 request/write-set 使用 compact wire JSON **不加换行**。相同 triples 可以有这两个不同摘要。IR 明确分别命名 fixed_plan_write_set_sha256 与 owner_write_set_sha256，不能把一方摘要直接填入另一方字段。【S2、S3、S5】

原本地组件也名为 word_patch.py，而原 owner 依赖树已有同名模块。提案采用唯一模块名 lower_to_existing_stage.py，禁止通过 sys.path 覆盖原 SDK/owner 的 word_patch。这是模块身份边界，不是新数值算法。

## 4. 同图像精确范数如何与当前事务绑定

现有 capture 源明确读取 **已经保存的 selected A**，不是一次新的 native patch；它通过原 norm_report 的直接子调用返回观察实际 full_effective_weight Tensor，保留三层原 F32 字节，然后先恢复私有 A、六因子、base/bias、parent 与指针，才进入 HIA 582 阶段。【S8、S9】

因此不能只把历史 fullnorm RESULT 的 PASS 字段贴到当前事务。最小 join 需要同时核：

- 原 stage request SHA、stage_key、完整 staged head、generation/epoch、原 parent/current A artifact、candidate A artifact 与实际 mode/lease 身份。
- retain_full_candidate 返回的 **完整 adapter 原字**等于该 fixed selected adapter；non-A/header 原字与 starting child 相同。完整 A 逐字相等给出明确的数据连接，但本身不证明另一次 effective 计算逐位重现。
- capture 的 FixedPlan、parent snapshot、三层 parent/candidate 图像 descriptor、原 norm/report/observer/source/runtime profile，与这次完整 candidate/非 A 输入闭包一致。
- 每层完整图像身份、所有578个不重不漏页及4个 merge 输出、实际 retained native subject/generation、每个返回确认/独立整数比对，以及完整终态和两 fresh lease 释放。
- 数值事实验证前后 owner.inspect 的完整 typed head 相同；最终 decide 仍用这个 expected head，由原事务内 _begin 再次 CAS。
- 缓存不跨 epoch 自动有效。若未来允许复用已算整数页结果，必须有独立许可与**新验证的完全相同图像字节**；仅“同一个 A 名字或同一候选 SHA”不能证明当前 effective 图像、环境与状态未变。本文不授任何缓存复用许可。

完整 context 应从原 evidence_binding(...) 取得并保存其规范摘要，而非 caller 手工填 epoch 后自称已绑定。它包含 stage request、原完整 parent/candidate、参数 lease、写集、tensor/control binding 和实际 negative-policy artifact。此方法只描述绑定，不发行真值。sidecar可以引用这个 context，不能改写原已完成 reply/head；实际 capability 和 raw图像继续私有。【S2、S5、S8–S11】

如果新数值事实缺失、不匹配或为 FAIL，不能因此跳过已开始私有事务的恢复。补充 gate 只影响“补充数值资格”记录；原 AlwaysRestore 路径仍按其原闭合规则恢复。任何 native UNKNOWN 保留原 reservation 与证据，不自动 retry、release 或伪造回滚完成。【S2、S5、S11】

## 5. 预算结论是交集，不是新的接受权

同图像域包含 589824 + 768 + 512 = 591104 个完整有效权重词，绝不是591104个可编辑 A 参数。令 I(w) 为有限 F32 的精确 2^-149 整数表示，则每层 S=sum(I(E)-I(P))²、D=sum I(P)²。原 binary64 阈值精确为 k/2^q，k=5764607523034235；层 q=60、global q=61。D>0 时额外门是 S*2^(2q)<=D*k²，global必须合并全部578个原页记录。【S10、S12】

这个精确门保留负零原字，但 ±0 在整数平方中同为0；NaN/Inf拒绝。它必须与原同次 norm_report.within_profile 取交集。原CPU浮点计算和精确有理比较在边界可以不同，不能用后者把前者的失败改成成功。精确预算没有证明 nested forward、训练保护、ACT/NDU质量或交易安全。【S8–S12】

Scorer3AOwner 的 __init__ 要求 type(quality_issuer) is AlwaysRestoreIssuer；其 _verified_quality 只允许 VerifiedRejection，TransitionOnlyControl.acceptance 直接拒绝。因此即使补充范数全部 PASS，这个 owner 的当前合法结果仍只有原 negative policy 的完整恢复。要新增正向接受，必须另有真实 QualityIssuer 验证 provenance/numerics/frozen_evaluation/retention/net_cost 五族事实及原 nested numeric contract、实际 acceptance authority 与新 source/admission；本文没有提供或启用这些权力。【S2、S5】

## 6. 当前 epoch 的两步余量与事务生命周期

原 ready head 记作 (generation g, epoch e)。私有 stage 成功只把 epoch 改为 e+1、state改为quality_pending，active artifact仍为原 A；恢复决定完成后 epoch再增加到e+2，generation保持。提案在降低 IR 时为两个增量预留空间，要求 e<=2^64-3，而非只检查 stage 的一个增量。实际 _begin/_finish 全 head 规范字节 CAS 仍是并发栅栏，不能仅比较数值上的 generation/epoch；bool/int 或 int/float 的Python相等不足以代表 typed身份。【S1、S2、S5】

重复 key 的原 request 字节相同且 phase complete 时只读原 reply；intent/unknown 不能当新调用重放。COMMIT 后 observe_control 的 terminal acknowledgement 是单独的新真实控制调用，不改原完成 reply。已 released lease不能塞进新的请求。数值582使用自己的 fresh2lease与600/608 owner总账，不能把 SDK evaluate ledger 未扣费误称已支付582费用，也不能把旧10事务与新582静态串起来声称一次端到端已完成。【S2、S10、S11、S12】

## 7. 可落地的最小下一步

只新增降低器与 sidecar 类型/校验接口，保持现有 kernel、SQL、Scorer3AOwner 和 AlwaysRestoreIssuer 字节不动。先对新入口源/身份进行独立审查，再由 Root 选择新的隔离执行身份、冻结实际 parent/head/selected字节与数值证据来源，明确新增调用预算。新的受信控制器可以调用原 stage，随后核 staged artifact 与完整 adapter，完成独立授权的同图像资格，并最终调用原 negative policy 的 decide 与 postcommit observation；失败则遵守原 unknown/restore规则。

附代码尚未执行，既有34例组件不是它的测试，也不替代真实 HIA 事务记录。本文没有改当前生产代码、当前 SDK store 或任何 Git ref。当前有效输出是来源绑定与最小接入设计，不是新的 native roundtrip/质量采用成功。

## 来源索引

SOURCE_BINDINGS.json 保存以下原件的 Git blob、SHA256、字节数与本次完整读取范围。review_sources 保留全部对应源码原字：

- S1 paged_owner.py
- S2 native_owner_integration.py
- S3 pocket_scorer3_bytes.py
- S4 scorer3_a_owner.py
- S5 owner_metadata_v2.py
- S6 f32_page.py
- S7 fullnorm source freeze（仅边界身份，不将源码冻结当实际完成）
- S8 image_capture.py
- S9 fullnorm_phase.py
- S10 native_pages.py
- S11 sql_custody.py
- S12 fullnorm_common.py 与原 PROOF_ZH.md

以上仅源码层复核。Runtime 实际10事务与582实际结果由原任务各自原回执和独审闭合，本文没有重新读取私有SQL或代签其最新实际状态。
