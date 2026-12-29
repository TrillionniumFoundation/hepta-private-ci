# 新 joint24 / Direct16 的 T 前接线清单

## 当前判断

本次新候选 G 已有根代理读回的成功正常终态：`1a2b8e286e9-49c7-b3d`，exit 0，完整持久 stdout 319 B / stderr 0 B。两归档身份来自原 stdout，未由本审重新打开科学归档。它仍返回 `T_access_permitted=false`。

新冻结源码只有 G/R；评分 helper 只有 `score_row` / `aggregate`。本轮允许范围的公开文件快照中没有新 R 的 REQUEST/START/终态，也没有可调用的 T/S 驱动。这不是对远端或其它未公开目录“绝对不存在”的断言。根应先恢复同一 R key 的现有状态，再决定是否推进；本审不提交任何请求。

旧四臂 G/R 的 112 payload 只提供同一 public cohort / 28 embedding 的上游来源。它不满足本次 280 bundles / 1,120 payload / 两个新训练 owner 的目标门。

## 1. 新 G/R 来源必须显式相连

|检查|准确来源及字段|未闭合时行为|
|---|---|---|
|源码|`source/SOURCE_MANIFEST.json` = `1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0`；依赖完整 MF `d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c`，executor `0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed`|拒绝不同闭包，不能把旧四臂 source 当新 G|
|注册原字|`REGISTRATION.json` 55,936 B / `86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655`；canonical identity `5cea6f87e854ef7d316e6b9ade28d12bf77646f5db7cf89246798b031efb592c`|不改注册原件、不从 target 生成新候选|
|G 完整准入|调用原 `new7_artifacts.admit(G_binding,'G',source_sha,reg)`：REQUEST/START/STATUS/LOGS、PROCESS、receipt、source-after、科学及控制整档 SHA/CRC/EOF|单独成功 stdout 或 root 摘要不能代替此门|
|R 完整准入|同函数对 R；固定远端输出 `first_readback_v1`；key `ndu-new7-joint-direct-readback-93254713-v1`|未取得真实 R normal / 两档 / RESULT 则停止 T|
|同一次 G|读取已准入 R 的 `control/INPUT_BINDING.original.json`，核其完整字节与 R 原 argv 的 `--input-sha`；要求 `inputs.generation == G_binding`|不能拿另一份 R 的 passed 字段拼接|
|同一完整输出|`R.study.generation_closure_identity == G.study.closure_identity == digest(G.study.closure)`；双方 source / registration identity 相同|不能以旧112或只有14个摘要的声明代替完整 R|
|矩阵|G 280 bundles / 1120 payload / 21 phases / 5271 named / 896 q_step / 56 actor / 56 kernel；R 14 行候选，joint 每行96、Direct每行64，合计1120，全部 typed/实际 bytes 读回|原失败、partial 或漏行均保留，不产生释放资格|
|候选和价格|G `actual_candidates == reg.candidates`；每行 `actual_npz`、`fees == reg.per_row_fees[i]`；R row identity 和 G 完全相同|不允许从诊断菜单挑更优 mask 或改费用|

原 `new7_artifacts.admit` 已核大部分原件；但其返回证明没有暴露 R 输入对象，也不替 T 组合器做“所选 G 与 R 输入完全同一”的显式检查。组合层必须补这一项。补检查仅读取原控制元数据，不重算任何生成结果。

## 2. 在第一次私有内容读取以前冻结评分与执行闭包

评分 helper MF 固定为 `aafa94ee6aa07f2a31286500083c74d4714542e116455c4fb88e2979f9ab6cbd`。其 `DEPENDENCIES.json` 指向完整 d9 依赖及10个具体源，公式文档是 4,990 B / `9ecfa5b5ba22e10ef2dd94f1c4b42f81d0b184220f2ee5bf9c11832ada94c8ae`。本审完整读 helper 正文；该公式文档仅核到已冻结引用，未取得文档正文。

T 之前还须冻结以下实物，而不只是设置一个 `scoring_source_reviewed=true`：

1. 新 T/S 全源与 executor manifest、完整成员清单、固定入口/argv/once key/output、资源及失败保存方案。
2. helper 上述 MF 和完整依赖；与注册两 owner、固定 η=4、Direct primary mask15、原 per-row 费用一致。
3. 下述七行权重派生对象及其原注册 SHA；G/R 完整准入结果、同一 closure 及14个 row identity。
4. 根的实际审阅/一次执行授权原件及原 SHA。新 publication 必须引用具体冻结文件，不能仅由 caller 自报通过。
5. T 所需的 operator history / 私有 packet 是后续输入；在本门完成前不可打开。目录存在、历史旧 T gate 或 public G 成功均不构成新目标授权。

`proposed_source/new7_pre_target_values.py` 是本团队独立的 source-only 公共值检查片，只补完整注册、G/R/R-input 交叉关联和权重 ABI。它没有文件 I/O、没有候选 import、没有目标入口，返回 `can_read_private_targets=false`。它应放在上述两个真实 `admit` 调用之后、任何私有 packet/history 读取之前；不能把该函数的值一致结果当成整档/normal 准入或独立 T/S 驱动。

## 3. 七行权重的真实 ABI 差异

注册的 `cohort_weights[i].numerator/denominator` 为字符串；scorer `aggregate` 明确要求 `type(...) is int`。直接传原对象会失败，宽松强转或原地重写注册也不合适。

最小改动是验证原字符串恰为 `"1"` 与前四行 `"8"` / 后三行 `"6"`，产生单独 `scorer_cohort_binding`，把 numerator 改为整数1、denominator改为整数8/6，保留 episode/participant/observation identity。原注册原字和新派生对象都保存。`DERIVED_COHORT_PROPOSAL.json` 给出实际7行的明确派生；尚未被 T/S 实际消费。

P17四视频各1/8，P37三视频各1/6；两 participant 各1/2。这不是七个独立 participant，也没有新的 IID/总体泛化保证。

## 4. 最小 T 接线

可复用 d9 `source/n7_install.py::install` 的35原件校验与 create-only 落盘，不需另写 transport：

- 输入 `public` 仍是旧完整 G/R 已准入的固定 public binding；旧 a43 freeze 只提供原23块、窗口/费用来源，两个新 owner 另由注册固定。
- 提供新的 `genproof`：`generation_result` 必须是本次新 G RESULT pin，`independent_readback_result` 必须是本次新 R RESULT pin；还须在外层保留注册、评分 MF、驱动 MF、R-input 同 G 的组合证明。
- 原 `install` 要求 operator history 中 `target_sources_acquired_for_transfer_after_R_terminal=true`，并逐项核35个接受原件与完整失败/UNKNOWN尝试史。这个 R 必须是新 R；若私有源实际在新 R 前已被取得，不能把历史重写为更晚，应先报告根处理暴露范围。
- 原 descriptor 仍应写到 `rowNN/TARGET_RETURN.original.json`，其 `private/targets/m.raw` 成员名与实际目的 `rowNN/targets/m.raw` 显式映射；不得重建/变换载荷。
- 新 T 的 result/receipt/normal/两档必须绑定新驱动和新输出。不能直接调用旧 `n7_admission.target_install` 的旧 `admit_actual(stage='T')` 冒充新 T。

旧 `n7_targets.ReleaseOnce` 的77次原始读取/解码逻辑可最小移植，但需明确新 admission predicate 和元数据标签：当前 snapshot 键 `full7_all4arms_generation_and_independent_readback_before_scoring` 指旧四臂；新两候选1120门不能把这个旧描述写成事实。新 target-law / release metadata 应加入注册及评分源身份。实际 packet 校验、descriptor结构/原 member 映射、7 descriptor +28 payload +28 decode 顺序和失败保全逻辑保持。

## 5. 最小 S 接线及准确计数

旧 `n7_score.run` 使用 `validate_arms(freeze.value.arms)`、28个四臂行、`restore_prediction` 和30 phases，不能原样消费新候选表。

新的薄驱动应顺序执行：

1. 准入新 G、同一次 R、新 T、注册和固定评分/执行源。
2. 单独 target phase 调用 once-only release：77 named、28 target decode；完整原返回先留存，再断言完整计数。
3. 对7行×2候选，从 G 保存的完整 row capture 和 R 已封证明恢复原对象，核 journal/entry/phase/row identity，不能调用 `table.generate_row`、`mm4_direct.generate_row`、新 encoder 或重新计算 policy。可复用 `new7_readback.restore_entry`，但其自身不是完整 phase/ACK 准入，应先消费 R 封存的 `ROW_ii_name.json` 和已验证 source/entry。
4. 每行用原 packet 重算纯费用记录，仅验证其 `project(record(...))` 等于 G 和注册同一行；不得把不同 visible_count 的行费用强行要求相同。
5. joint 调原 helper `score_row('joint',...)`：222 named、96 decode/96 visible check，并为该行建立 fresh `n7_native.FreshFour`，4 LINEARIZE、23完整 protocol callbacks。Direct 调 `score_row('direct',...)`：144 named、64/64，adapter必须None。
6. 每个 phase 完整 close/typed/ACK 后保留 helper 完整返回。七行完成后，单独 aggregate phase 调 `aggregate(..., cohort_binding=派生整数对象)`，34 named，无新 codec/native。

|范围|named|解码|visible check|native|
|---|---:|---:|---:|---|
|原目标读取/解码|77|28|0|0|
|7个joint score|1554|672|672|28 LINEARIZE / 161 callbacks|
|7个Direct score|1008|448|448|0|
|固定聚合|34|0|0|0|
|合计（如按上述phase拆分）|2673|1148|1120|28 LINEARIZE，0 VJP|

这对应1 target +14 score +1 aggregate =16 phases，不是旧30。2596是 helper排除target-release的named数；protocol callbacks另计，不可因为没有计入named就记为0 native work。

S的新 wall/CPU/RSS/raw-cap/归档上限需在 T 前实际封存；本审不擅自从旧30phase或G的3600秒推定新S预算通过。

## 6. 结论与失败语义

共同主比较是同η、同上下文 law、同原价格的 hard external CE。joint recursive NDU单列；Direct16菜单和joint16菜单只诊断，不能在目标后把最佳mask换成主推理。离线枚举工作量、推理路径价格、训练计算量分别报告；相同资源上限不等于实际compute相等。

joint helper对四个 `whole_box_checks` 增加了真实拒绝门。旧B2 normal通过并不等于此门已满足；如果实际拒绝，应保留已完成的硬评分、native返回和失败prefix，不改阈值、不把未完成聚合当成功。候选收益不优是合法科学结果；执行/准入失败另列。

本检查表及纯值片不会启动新R/T/S，不提供private读取授权。实际新R、完整G/R源码/两档准入、新T/S驱动及根明确冻结审阅仍是剩余条件。
