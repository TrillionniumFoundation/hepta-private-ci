# Neuron microbatch：失败后保留真实 backend 返回的最小兼容增量

固定产品前像：8bb7cbbd3a7f6febd787b23226546614663a245c，tree ababcc866f75f6a965f6c2412b4d185b2755acd3。
范围：codex-hepta-infer-worker-host；两既存 Rust 文件与一个 95 行新私有模块。
本包只静态构造源码与故障 fixture；未 AST、编译、测试、格式化、调用 H 或修改 ref。
旧 V2 CI event b16de36239db44f9feddb5aa0fe320b65ec431d8/source8bb7 不覆盖本候选。

## 1. 已读实际原因

原 neuron_microbatch.rs ff31386c185bd3d7001d00680dbc79ad796f527b 的 execute_admitted：
backend.execute_batch 返回 Err 时经 ? 退出；原输出校验失败只返回 BackendOutputMismatch；
append_group 失败只返回 Metrics(error)。这三个出口都会丢弃本次原返回值或其已采样调用时间。
原 signed 路径已经先同步 dispatch intent，并在错误后 poison；重开对原 recorded plan 拒绝重派。
该已有 WAL 约束保留。诊断缺失不等于原实现把失败误认成功。

## 2. 实际改动

在同一个 execute_admitted 调用点采样同步 trait call 返回所用的 Instant 时间。
三类失败出口把原 Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> 移入私有 Arc。
worker 仅保留最近一份此类失败观察；新失败可替换旧槽，调用者可自行保留取得的 Arc。
只读 failed_backend_observation(plan_digest) 必须匹配原 plan digest；拒绝别的请求身份。
观察保存原不可变 plan、返回 Result、Option 调用时间、原 Option host sample、worker error。
只有真实 metrics append 失败时才附原 completion metric proposal；proposal 不表示写入已确认。
成功路径仍直接返回原 Vec，不为诊断复制大输出，不增加 backend 调用、网络或磁盘写入。
输入验证、授权、deadline、intent、poison、完成 WAL frame 与恢复流程均不改。

## 3. 兼容与非授权边界

原 Backend trait、run_reference/run_authorized 签名、ExecutionV1 与 Copy error 枚举原字不变。
新增公开只读观察类型的字段限父模块可构造；外部没有 setter、new、serde 或 authority 构造口。
观察里的 Ok 是原 backend return，可能不合数量、身份、维度或 Q24 范围，不能当 accepted numeric fact。
authority() 恒 DENY_ALL；读取观察不提交 metric、不释放 reservation、不生成 grant、不重派。
Backend Err 只证明 trait call 已返回；不据此判断物理 kernel 是否发生或是否完全结束。
Option host sample 原样保留；None 不补零，也不将累计 CPU 自动当本次费用。
调用时间只覆盖同步 trait 调用，排除后续校验和 WAL；u64 无法表示时为 None。
metric proposal 中原 measurements_mask 的语义不变：未采样字段的 0 仍不是已知零成本。
读观察不增加磁盘操作；WAL 没有新增格式，恢复只看原 intent/completion。
重开后本内存观察不存在，未知结果/费用继续未知；未提供从该观察恢复执行或补写成功的方法。
panic、进程被终止、backend 不返回及其它未覆盖前置失败不产生新的观察。
保留的坏返回沿用 backend 已分配的 Vec，不新增内容截断；该接口不声称给任意 backend 新增内存上限。
原有效 head 数量/宽度与授权限制不放宽；正常返回验证及 success digest 编码保持。

## 4. 有意义的新 fixture（未执行）

backend_error_observation_survives_owner_error_without_authorizing_replay：
真实签名/authority/metrics 文件；无 authority 时零调用零观察；
原 BackendRejected 与 None host sample 留存，poison 拒重试，重开 intent 拒重派，旧 Arc 可读。
rejected_backend_values_remain_unvalidated_and_bound_to_the_original_plan：
真实 signed backend 返回 i64::MAX；原拒绝不变，完整原数组/耗时保留；替换 plan 读不到该观察。
metrics_failure_preserves_return_and_unacknowledged_proposal_across_read_only_inspection：
Unix fixture 在已同步 intent 后追加不完整尾部，真实 length 检查失败；
原完整合法返回与未确认 metric 留存，读诊断不改文件，原恢复截断尾部且仍拒绝该 plan 重派。
最后一叶及其故障 backend 仅 cfg(unix)，因为其故障注入依赖 advisory file-lock 行为；
另外两叶沿原跨平台 fixture。原 9 个 test 函数全文及原断言未改。

## 5. 后续工程验证与仍未接线

ROOT 应对实际合入后源执行正常 whole codex-hepta-infer-worker-host test→scoped fix→fmt；
真实 CLI/依赖与 budgets 由工程门固定，不能借旧 source CI 代表本候选通过。
本包不引入 raw F32 producer、生产模型权重、四模态 decoder 或 Group/global NDU 消费。
本次审到的内建 batch backend 仍是明确标注的 Reference，不能称真实 learned encoder。
失败观察补的是已有执行渠道中的诊断缺口；完整可持久结算和真正 producer 仍需独立接线。
