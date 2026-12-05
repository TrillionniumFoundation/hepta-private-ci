# B3 真实 journal 测试及 B4 identity64 修正独立复核

结论：**在本次完整读取的 B3/B4 增量及列明父函数中，未发现剩余确定静态阻断。B4 在源码层关闭 `IDENTITY64-01`；原 B1/B2 冻结和它们的 OPEN 审查保持不变。所有新测试仍为定义，未 formatter、编译或运行。**

本次没有调用项目脚本、Cargo、rustfmt、模型或外部工具。仅执行自有标准库元数据校验和归档检查。新的明确输入约束是数值数据合同，不是 source、Replay、ModelUpdate 或 adoption 许可。

## 1. 固定输入与精确重建

| 切片 | manifest SHA-256 | patch SHA-256 | 范围 |
|---|---|---|---|
| B3 | `2684107b17381e29e527829c1a7d577f9db00503aa80d653979d4df707b6ce8a` | `923de86d002eaec124cf963b6c18b84555bfc54054e2d61d1f7c523f204049af` | 4 路径，2 旧/2 新，375+/0−，6 新测试定义 |
| B4 | `fe7f10fc9300305777abf4f276232be9adb317b32bc2ab8e0a19cf6987000546` | `dfe9f63fdf40231710e3603fd89d2748cdac0165077f2dc283ee491ab87d1746` | 4 旧路径，17+/9−，无新测试定义 |

依实际 Root V4 → numerical proposal → B1 → B2 → B3 → B4 顺序，逐 before/after 校验大小、SHA-256 和 Git blob。所有新增路径只声称在这份已记录父表中缺席，不扩大为未读取远端全仓。每一 hunk 按原行号和完整上下文直接回构，没有搜索、fuzz 或 offset；重生的两份完整 patch 逐字相同。B3 原组件 test 文件为完整前缀，原 journal tests 文件仅插入新 child module，原所有函数体及断言保留。

自有校验器第一次假定早先 numerical proposal 也含 `diff --git` 头，实际旧 patch 是普通 unified diff，因这一格式假定在 patch 比较处退出。原失败、原校验器均保存；新 V2 只识别该已观察格式，源文件与原 patch 未改。V2 全链身份和回构完成，记录 `B3_B4_SOURCE_READBACK.json`（12,926 B，SHA `1271e795df966deed90fc37c8d893eb6cf0737dbfd79516d37f123ba7971a24f`）。这不是 Rust/native 失败或重测。

## 2. identity64 缺口如何关闭

B4 的共同私有 helper 现在接受实际 `input_digest` 与 `features`，先要求宽度 64，再要求 `input_digest == canonical_shared_encoder_input_digest_v1(features)`，然后检查完整 onehot 形状与 class。`||` 的求值顺序使错误宽度先拒绝；摘要只覆盖已限长的 64 个 i64 值。Observed training 仍限 2..17，retention 仍限 0..17，训练同类多行仍允许。原 Q24 上限、lambda、n≤31、无 fallback 和全部数值公式没有变化。

选定最终源码闭包中的四处调用全部核对：

1. 独立 numerical proposal 从真实 `CellHeadFitSampleV1.features` 取 input digest 和 feature vector。
2. live learner 的每条 training row 传相同实际两项。
3. live retention 传 parent batch 的两项；此前原 validator 已同时要求 parent/candidate 的 input digest、feature digest、完整 values 全等，并核两代与成员。因此该核验约束两份 batch，不是漏掉 candidate 的任意输入。
4. cold material 由 retained tuple 的 input `[u8; 32]` 重新构造 Digest32，和该 tuple 的完整 values 共同检查。

这个要求不靠 encoder 名称或公开 digest 自证 driver 行为。通用 `SharedEncoderOwner` 仍允许合法非 identity encoder；新门只用于明确 LocalRead identity64 数值域。旧 Legacy/Dual parser、fitter、统计和授权路径均不改变。

B4 numerical plan digest 的固定语义串加入 `canonical-identity-input-digest`，其余完整 plan 数值和预算字段保留。live receipt 和 cold evidence 都从同一实际 plan 重算该摘要。未执行的旧 OneHot cut 所产生的旧计划承诺不会被描述为当前合同已验证；这是新 profile 尚未资格前的明确后继，未声明迁移旧持久化记录。

额外 hash 有字节序列化、处理时间和缓冲成本。B4 明确把这些列在原 array bound/命名标量计数之外，`64n` 仅计 onehot 形状扫描。它没有把未变乘积数称为包含全部哈希工作，也没有报告加速、CPU 上限或实际收费。形状有限使该工作有界，但真实完整工作成本仍需在 enclosing host 的执行界中承担。

## 3. 两个新反例实际命中的范围

live 反例使用真正 `SharedEncoderOwnerV1::new` 和 `encode_for_cells`，request 是合法 `e4·Q` 输入，其 input digest 正确。测试 driver 输出合法 `e2·Q` 或 `e3·Q`，output 的 feature hash 正确，其他 request/generation/encoder metadata 原样返回。通用 owner 可以产生这个 batch；测试没有直接构造 private batch。

training placement 首先显式断言实际 input digest 与输出值的 canonical input digest 不同，随后独立 numerical entry 要返回 Binding，live learner 要返回 InvalidInput。retention placement 保留正确且相等的两代输出，用同样合法 owner 编码；其 input 与 training 的输入仍不同，原跨行 input 排除不会先挡住它。B4 新 helper 才拒绝该不符合 identity64 的 retention。

cold 反例从真实 journal preview 取得完整 inputs。分别修改 material 第 8 项 training 或第 9 项 retention 中的 input 字段，保留 feature values、feature hash、row/source、encoder/代次、parent、plan；还同步重算 dataset bytes、digest 与其字节预算，使外层大小/摘要门继续一致。替代 digest 非零且与原两份不同。调用真实 `codec::validate_inputs`，应由新材料身份检查返回 ContextMismatch。该例没有 claim 已跑过冷进程，也没有把任意 JSON 变成 live source 能力。

这两例验证新域的输入约束；数值 certificate 本身仍只证明给定真实 retained rows 的整数 objective bound，不能扩写为对原教师或环境事实的证明。

## 4. B3 journal fixture 与六个定义

新 fixture 复用实际 `Temp`、`FileAnchorWitnessStore`、原两帧 journal、真实 `FixtureAuthority` 和原 Cell history owner。原 source history 的确通过 prepare/infer/decide/commit 与 witnessed read 形成；测试随后明确由 fixture 管理员批准新的有限特征/标签解释，更新完整 complete-use。它不冒充生产 Core LocalRead 观察或生产 issuer。

新测试对原接口的私有访问、Result/error 转换、head/数据字段借用、子模块 import 与原 `pub(super)` 可见范围均按实际父模块核过，没有发现确定 Rust 接口阻断。没有借此声称编译通过。

六个新增定义的职责分别是：

| 定义 | 实际路径与断言 |
|---|---|
| `onehot_durable_candidate_has_distinct_intent_and_exact_original_cold_readback` | 未批准新 intent 时原 authority 拒绝；批准后实际 journal `admit().run()` 获 Candidate，训练 observation 与存储 evidence 一致，两次 retention，原请求冷重开，同请求拒绝再准入 |
| `onehot_durable_no_update_and_failures_preserve_actual_attempt_not_success` | NoUpdate、最大参数变化为零导致的 fitter 拒绝、共享 bias 造成的原 retention 拒绝分别保留真实 attempt；只在实际 numerical fit 已返回时保存 evidence |
| `onehot_witnessed_cold_records_still_require_exact_cost_profile_gap_and_retention` | 使用原私有 writer 写两份完整 witnessed frames，再冷重开；修改 cost/gap/statistics/profile/missing/伪 Dual 字段/retention count/legacy 域的记录必须拒绝 |
| `onehot_changed_original_authority_leaves_unknown_without_fit_or_cold_permit` | 原 admission 后修改实际 fixture policy 的 ModelUpdate revision；原 run 再读拒绝，无拟合/observation，持久状态保持 AdmittedUnknown，冷重开不能再铸 permit |
| `onehot_cold_material_refuses_changed_input_hash_for_identity_coordinates` | 上述 canonical material 的训练和 retention 两种 input 摘要反例 |
| `onehot_identity_profile_refuses_real_nonidentity_owner_in_all_live_entries` | 上述真正 generic owner 的独立 numerical、live training、paired retention 反例 |

source/model 的 read 计数按实际失败短路核对：首例先失败 source 一次，然后成功 admit/run 各读两侧，合计 (3,2)；其余正常 admit/run 是 (2,2)。冷查询不重新读当前授权，历史 evidence 的 authority 仍 DENY_ALL，查询其他 budget 的 request 必须 ContextMismatch。修改 ModelUpdate policy 同时影响 policy 全文摘要，原 run 仍读两侧再作完整比较；没有把它说成只检查一个 boolean。

冷 tamper 测试明确越过 checksum/witness/完整帧门。它们断言 cold open 拒绝，不把每个 `is_err()` 都称为仅有一个可能拒绝原因：规范 JSON 重编码等后续门也仍有效。源码中的字段比较和严格 domain/unknown-field 拒绝已另外逐项读过。未新增假成功 receipt，未关闭原 canonical 校验。

## 5. 原数值与持久化范围未扩大

真实 Candidate 例使用 n=1、64 维、3 actions、lambda=1；新参数仍由原 OneHot 求解和完整 final rounding 产生，不复制预期权重。共享 bias 的 retention 拒绝例保留原正确动作不得退化的门。NoUpdate 可有 numerical proposal 但不生成 Candidate artifact；数值 fit 后被 retention 拒绝仍可保留提案证据，这不把失败改判成功。

B4 没有重新实现 Schur、统计、整数残差 certificate 或原 learner 后缀。原完整辅助输出尾部、未训练 class 权重、完整参数 delta、adjacent generation、动作顺序、exact key、attempt 单次、writer/witness/Unknown 行为仍由已审 B1/B2 和原父函数承担。新 evidence 不带旧 Dual 的 K-condition/浮点残差诊断；冷验证不重跑浮点求解或 retention，也不证明当前权限或 adoption。

B3 的 6 定义，加数值 proposal 原 5 定义和 B1 原 2 定义，共 13 个源码声明。实际 test discovery、ignored/crash-parent 清单与完整包门仍待 sole runner；不能从这个计数推出运行、通过或全部 workspace 覆盖。旧 Hepta/Chain LocalRead export 当前仍严格接受 Dual，新 OneHot 需要将来独立 typed adapter/profile，不能换 tag 复用其资格。

后继可在这份 SOURCE_ONLY 证据基础上进入原完整资格流程。原 B1/B2 OPEN、所有 FAIL/UNKNOWN、此次自有 verifier 首失败均保留，本文只对 B4 新冻结的源码关系作 closure。
