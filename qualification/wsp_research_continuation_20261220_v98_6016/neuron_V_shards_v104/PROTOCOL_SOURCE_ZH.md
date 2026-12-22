# 原三臂 V 的完整世界分片及一次全域统计

这是独立源级后继。原 G 的 64 个世界、三个端点、两个 law、状态和动作轴完全保持。原整段 E 的失败前缀不构成任何 V 输入。V 仅在六个 V103 E 片均成功、正式收取并释放，且唯一独立 E union 完成后准入。当前尚无 V 科学执行，也没有用任何新确认结果选择系数、分片或统计标准。

## 输入与身份

每个 V 片使用与对应 E 片相同的固定整世界集合。分片依据已经冻结的 G 状态数，排序和分配规则不变；完整世界不会切开。所有 64 个 G frame 仍逐字核对，只有本片的世界进行原 Fraction 动态规划。E union 的 384 个完整返回/投影 frame 必须按原 world、law、model 次序机械重建，全部 E 片均有真实 before/after 映像和同一数值合同，所有失败前缀排除。

每片输入是原 G RESULT、FINALIZATION、publics、GRAPH_INDEX 和四个 GRAPH part；本片实际 E RESULT、FINALIZATION、PROJECTION_INDEX 和三个 PROJECTION part；加完整 E union 原件及其 COMPLETION。合计恰为 16 个逻辑角色。仅原协议已允许的空 G/E part 采用精确空字节，正式 manifest 只列实际正大小文件。每件不超过 4 MiB，总计不超过 8 MiB，数量不超过 16。实际来源、文件大小和 SHA 必须在上游完整收回后绑定，禁止用占位 SHA 生成可执行请求。

原 G、对应 E 和当前 V 的实际数值合同必须一致。本后继新增显式 V 检查，避免仅比较已保存的 G/E 数值合同而未比较当前 V。新增 source 仍须进入完整模块来源和前后运行映像闭包，原 kernel-FD 全字节比较、NOFILE=64 和正常权限均不变。

## 数学与输出保持

`normal_law`、原终末支付/费用语义、固定策略 backward、完整路径 PMF、占用、Belief/Continuation 误差、性能差恒等式及 first-hit 界均继承原 V 算法。修改只涉及固定片范围、全局预算的预分配和推迟全 64 统计，不改变概率规范化或计算公式。每个完整 `world/NN` frame 保持原 schema：`law_results.models` 的 values、call_values、occupancy、完整 PMF 和原 exact hex 表达不变。

本片新增 `SHARD_ROOT_METRICS.json.zlib`，只重复保存已经算出的每世界 PMF、mean、calls、CVaR 与原 world/law/model 身份，不重新计算这些量。未压缩规范 JSON 至多 16 MiB，压缩单工件至多 4 MiB；未满足容量门则完整保留失败，不丢原子或降低精度。它仅供后继机械汇总使用，不代表总体确认。

六片完成后，独立 after-only binder 必须逐件绑定正式收取、释放、RESULT、FINALIZATION、前后映像、完整 frame index 和新 root metrics。按全局 0…63 次序重建的 root records 必须与各片原 world frame 中同名字段逐字一致。原 `confirmation_statistics.summarize` 只调用一次，输入恰为全 64×2×3 完整 PMF/calls；原 28 个事件、每域 n=32、delta=1/20、alpha=.95 及总误差分配不变，不能在每片重新分配或计算显著性。pooled CVaR 仍针对混合分布，不换成世界 CVaR 的平均。

后继统计仅在实际六个 root-metrics 正大小输入及绑定控制证据满足正式私有输入上限后生成正常请求；容量不符时停止准备并报告实际大小，不能默默抛弃字段或改统计对象。完整 VERIFICATION frames 保留，根节点的五臂 join 可机械读取这些 frames，不重跑 Actor 或 PMF。

## 固定调用与总预算

六片分别含 11、10、10、11、11、11 个世界，law-state 数分别是 9362、8970、8970、9382、9340、9374，合计 55398。每片有 6×世界数次 DP、6×世界数次 PMF 和 2×世界数次共同归因；全局仍恰为 384 DP、384 PMF、128 归因。全局 backward 和 forward 各 166194 状态行；共同归因 55398 行。无新 Actor、representation、图生成、熵、优化器或训练调用。

原 5,000,000 次计数 Fraction 基本运算上限不扩大：4,500,000 在六片按原 law-state 数比例向下取整，剩余整数单位按 shard ID 顺序分配；500,000 预留给唯一全域统计。原 terminal contributions、forward cost-mass contributions、created state-cost buckets 各 2,000,000，分别按同一规则预分配。各片禁止借用其他片剩余配额；命中任一上限如实失败，不根据结果重切或重跑。每个 PMF/路径桶的 10000 上限、最大有理数字长 16384 和 pooled atoms 65536 不变。

每个独立正常 child 仍使用正式 private-cpu-process-60-v1：CPU45/46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、单 affinity、nice15；完整成功必须在 whole-child40 CPU/55wall 门内，终态小回执另受44/58和官方硬限。分片增加的进程、映像校验、重复输入读取和控制开销全部另记，不把六片说成一个原预算 child。

每片 8 个 VERIFICATION part（每件3MiB）、1 index、1 root-metrics 工件，加原 7 个 boot/runtime/result/image 工件，共 17 个自有工件，另 2 份官方回执；自有总量30MiB、两份官方预留2MiB、正常 collect32MiB，两个日志另按正式协议记账。成功必须包含完整 readback、完整 before/after 映像、实际子 PID、官方前后输入回执允许的唯一字段转换、权威 exit0 与同 owner 正常释放。

V 的 `eligible_for_next_stage=false` 沿原 stage_entry 保持，它是最终验证阶段的原语义。V 收取 binder 应核 `completed=true`、完整终态和回执，不得错误要求 G/E 专用的 eligible=true，也不得修改原 RESULT 来满足错误 binder。

## 结果解释

某片完成仅说明该预定世界集合的完整数值验证完成，不能单独称原 64 世界评测通过。原 n=32 的 pooled-CVaR 统计界预先退化为全可达范围；有限队列好结果不能闭合总体风险泛化。所有收益、风险、调用量、坏例和完整失败均保留，禁止把资源失败当成按质量筛选的条件成功样本。
