# Stage12：原 Temporal split journal 的完整当前切面统计

## 状态

基线固定为 bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc。候选 R1 仅新增原 owner 的只读聚合与已有 Population 转发，不依赖未发布 Stage1/Stage11，不改持久 codec、Cargo 依赖、锁或已有 API。

生产模块 188 行；六项真实 journal 测试 348 行；四处父补丁共增加 20 行。总计增加 556 行。**Rust、rustfmt、Bazel、测试实际执行均为 0**，当前为 authored/not compiled/pending review。一次只读本地探测在 exec-server HTTP 502 后失败，命令未执行。其他阶段的排队 CI 不是本候选通过记录。

六个候选 blob 已逐字回读一致。四个 unified hunk 已在 V8 中解析，对精确原父文本应用并核对候选相同；这不等于实际 git apply。完整 transport 为 CELL_CURRENT_CUT_STAGE12_TRANSPORT_R1.json，Git blob be123ada59ec5613d15fca961e6e8b9bf4737a50。

R0 独审发现测试模块链没有导入 Ordering，R1 显式添加 use std::sync::atomic::Ordering;。生产代码和四份父补丁未变，R0 原件保留，不能当作编译通过。

## 原接口与输入

CellTemporalCohortMemberQueryV1 仅包含 scope、operation_id、semantic_request_digest 三项不可信查找键。witnessed_current_temporal_cohort_moments 借用现存 CellOwnerJournalV1<W, TemporalTraceConfigV2>，也可经原 CellPopulationRunV1 转发。

expected_genesis 必须等于原保留 genesis。输入查询必须恰好覆盖原 specs 的所有 child，不接受重复、缺失、额外或错误 scope。查询顺序任意，输出按原 admitted table 排列。接口没有接收 caller stats、checkpoint、receipt、replacement owner 或 mapping 的参数。

每个成员通过原 witnessed_checkpoint，核对当前没有 pending、存在原提交 checkpoint，以及原 receipt 的 scope/bundle/frontier/checkpoint_after 与当前状态配对。末尾再次检查独立 witness=head。seed-only、reset 后未提交、旧 receipt 配新 checkpoint 均拒绝。

该借用保持内部 owner 状态稳定；末次 witness 检查是观察点。返回后 witness 可以推进，观察不获得持续新鲜度。

## 数值合同

activation 来自原配对 Temporal checkpoint.trace_q24()；prediction 来自该原 receipt.representation。确认两向量与 native width 一致，checked 累加：

- dimension_count：原完整 cohort 坐标数，N≤256；
- positive_count：Q24 activation 严格大于零的坐标数；
- absolute_error_sum_q24：Σ|activation−prediction|，单位为原始 Q24 LSB。

最后对完整总和分别只除一次，得到 mean_absolute_error_q24 和 active_fraction_ppm。没有平均已经取整的 child error，也不对 Q61 做平方或二阶矩。原类型界给出未取整误差和≤2^36；实现仍保留 checked 运算。MAE/ppm 是 Q24 投影上的非负整数向下取整统计，不是 Q61 精确实数矩。

CellTemporalCohortMomentsV1 字段私有，无任意反序列化构造。它保留 header digest、genesis digest、shared frame anchor 和全部原 witnessed members，包括 typed checkpoint、receipt、scope、definition、frontier、epoch、revision、sequence、时钟。这是数据观察，不是签名或使用权限。

## reset、epoch 与 fence

接口只表示同一个共享 journal current cut，不要求各 child 的 epoch/frontier/sequence/time 相同，不声称共同 logical round。

原 reset 合同允许某个 partition 在无 pending 时增加 writer epoch，清除 checkpoint 并保留历史 receipt。新的合法提交完成后，可以与未 reset child 的最新提交共同组成当前切面；历史 receipt 不能冒充这个新提交。

receipt 无独立 epoch 字段。原 operation digest 绑定 writer epoch、revision、operation 等，并进入原 tick/checkpoint 身份；接口复用原 checkpoint_after 配对，不以数值或 frontier 相等代替。回归覆盖同 frontier、合法 epoch2→3、完整 Q61 相同的新决策：旧 receipt 仍拒绝，而合法新提交和另一 child 的 epoch1 状态可共同观察。

原 witnessed_checkpoint 允许读取 retained/fenced 状态。候选保留该只读合同，结果不证明 active route、可写性、当前训练权或 effect 权限。

## 六项待运行回归

1. 非零 prediction 余数：真实原误差和 1+3，完整坐标数 4，结果为 1；核对原 members、查询换序与 cold reopen。
2. 缺失、重复、额外、错误 scope/请求/operation/genesis，以及无 split genesis 的普通 journal 拒绝。
3. seed-only 和旧 receipt 拒绝；同 frontier reset 前后完整 Q61 相同仍拒旧 receipt；保留不同合法 epoch。
4. child 已 pending 时即便旧 receipt 仍在也拒绝，cold reopen 后保持拒绝且原文件不变。
5. 不等宽 1+3 child 的按坐标汇总与真实正 activation 计数。
6. genesis 与各成员 witness 读取均成功后，最后 witness 改变仍必须拒绝；journal/witness 不写入。

这些测试使用原 typed kernel、完整 split genesis、实际 commit/reopen 和真实文件 fixture；不是部署模型、Agentd 或 RSI 资格。当前均未编译或运行。

## 限制与后续门禁

标量和不依赖父坐标顺序，因此无需 Stage11 mapping 缓存。本接口不重建父向量或父 CellDecisionReceiptV1，也不证明父轨迹、全局输入投影、任务收益或角色资格。

按 AGENTS 在完整原工作区运行 codex-hepta-neuron 的 scoped just test，覆盖新 cohort_moments 与原完整 crate 回归；保留原依赖/锁。随后运行 scoped just fix、just fmt，保留最终源身份和格式差异。没有工具链时，不把文本应用、独审或其他阶段 PASS 记为此候选通过。最终由 root 复核并发布。
