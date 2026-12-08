# Temporal logmass v2：独立静态/数学审查

## 审查对象与结论

审查 `/workspace/scratch/88bf4ebef313/temporal_v2_candidate` 中的最终执行前候选，source manifest SHA256 `88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433`，protocol语义SHA256 `2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468`，diff SHA256 `10112bf30bb67ec6633aaf52ab52756d75806742362b57cf515e9a134bcfc854`。独立遍历该 manifest 的66个成员，全部文件 hash 一致。

结论：未发现阻止进入**预先定义的资格阶段**的数学/源码问题。该判断不替代56项组件测试、四个祖先完整资格、新24runs及完整结果审计。没有修改候选文件或原实验。

## 核心检查

1. 新 first-passage 数值核与已导入并独立数学审查的 `sampled_hepta_torch_logmass_v4.py` 完全同 bytes：`2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6`。只扩展 `S_float=1,0<F≤2^-54`，其余拒绝域保留。
2. `SampledHeptaCore` 的训练表示显式导入新 kernel。no-grad forward、ordinary gate、interval-end reset、dt=.5、slot gain=.25及原 canonical objective 保持。新的 diagnostic 字段 detached；没有进入生成 state 或 reward 的新反馈。
3. model/core/execution/study/update/analysis profile 分别改为新身份，execution snapshot 加 pin 新核；原模型参数身份、旧源身份与新 numerical overlay 分开，不把修改后的源谎称旧 byte identity。
4. 四处影响 run-order、source-order、mask-order、owned seed 的旧 SCHEMA 都改用明确冻结的 `DATA_IDENTITY_SCHEMA`。NAMESPACE 保持，原 H1 prefix pairing 与数据/stream 所有权不变；receipt/scientific identity 使用新的 study schema。
5. `qualify_temporal_logmass_v2.known_case()` 明确要求旧失败 TRAIN 的 replicate、case position、source3、subset9、shared×3、原 core/emission seed；原异常文件也按 SHA 固定。没有转用更容易的抽样点掩盖失败。
6. 整模型资格直接调用未修改的 canonical K4 objective，再对原 surrogate 的负号计算 generator autograd。允许真正 unused 梯度保持 None，且要求参数 `.grad` 不被填入、参数/冻结 heads 不变、全 raw gradient 有限且不全为零。没有 optimizer、梯度裁剪或替代 loss。
7. 四条 objective particle path 之外的四条独立重放只用于完整 trace 保留；它们各自与原 objective 的 transition receipt、终态、两条 RNG 最终状态、canonical observation 逐一比较。额外重放被单独计数，未混入科学 case 分母。
8. 每祖先四份实际文件交付共16个 media files；四祖先64个，与旧组件88及祖先资格1920相加为2072。旧失败祖先必须实际出现 rare-complement branch且 survivor logmass保持有限负值。
9. prequalified Kaggle 18字段环境在各科学逻辑任务开始/结束验证。允许不同物理host不等同于宣称物理计时相同。只读收集路径仅读取已留存 JSON/checkpoint/tensor/media并复核 hash，无 generator 或 optimizer 执行。
10. 新protocol要求完整24runs，禁止继承旧23个训练 endpoint；原完成记录与失败记录另存。原52tests未改，另加4个针对新数值域/原域parity/真实模型路由/拒绝尾部的组件测试。

## 不能从本审查推出的结论

真实 TRAIN case 上 gradient 有限且非零证明该执行图能够完成，不是所有输入上梯度无偏或低方差的证明。完整理想分布的路径导数、hit score与raw emission CV依赖其既有推导与各自资格；此版本没有增加 harmonic/NDU root objective，也没有加入新clock/controller。小F浮点补丁仍不是全尾稳定性或 roundoff certificate。

最终protocol已将有歧义的旧字段替换为 `sealed_parent_source_and_protocol_trees_modified=false` 与 `new_execution_source_contains_explicit_reviewed_overlay=true`。候选内8个旧名源文件经显式 overlay修订，`original_source_files_all_byteexact=false` 已如实记录。

支持的后续动作是：按封存candidate先运行所有资格并收回证据；通过后用相同candidate/runtime清单执行新的24runs；全部完成后再做预定TEST及分析。任何新失败保留为失败，不删点、不重抽、不把旧 endpoint拼进新 cohort。

## 最终封存复核

初版审查原文保留为 `TEMPORAL_V2_INDEPENDENT_REVIEW_b7f5dc4d.md`；没有把旧审查或旧运行结果改写成新版本执行证据。最终版本再次独立校验66个source成员，并与不可变原protocol核对以下12项科学字段全部一致：`conditions`, `runs`, `training_order`, `training_case_pins`, `pairing`, `counts`, `objective`, `optimizer`, `evaluation`, `checkpoints`, `data_roles`, `schedule`。另外全部28个未变top-level字段均逐值相等。

最后修订只澄清sealed parent/overlay字段、预登记600秒/128MiB/32artifact的provider grouping和每logical shard独立claim/receipt/archive/失败保留，以及删除qualification模块两个unused imports；kernel及整模资格计算逻辑未变。分组只能依资格耗时、不能依科学结果选择；不得丢弃partial/failed shard或继承失败prefix。上述是代码/protocol审查，实际资格与正式24runs仍由各自新版本证据认定。

## 官方传输与同run分组的执行前补充

77018e96版本的review与结构化复核原字节另存 `_77018e96` 文件。以保留的 `temporal_logmass_v2_preexecution_77018e96.tar.gz` 为比较对象，最终protocol仅 `operational_grouping` 改变；66成员中仅plan文件及相应overlay hash改变，其余64成员不变。科学12字段与原v1再次严格相等。

最终元数据允许任务自有且逐字节attested的两条official跨job传输：private input manifest及同账户prior-task kernel-source；正式使用前必须实际probe。允许同一run的完整前驱chunks在同provider job顺序执行，但每chunk仍单独身份、claim、receipt、archive及完整前驱admission；任一failed/partial chunk即停止该run链。H1-U24与H1-U72维持各自初始化，不以共享前缀代替独立run。600秒/128MiB/32artifact限制、完整失败保留、不得按科学结果改变分组均未放松。

没有执行新的科学试验；本补充仅审查最终封存pin与这两类operational metadata。
