# Batch17 窄验证方案（未执行）

## 1. Compact 恢复工作集

先完整阅读已冻结到下一范围的 compaction_schema.sql、durable/fenced/product_e2e/capacity 测试，再选择保持事务快照一致性的分批读取实现。普通回归应使用几个小的、合法的历史 payload 与一个已发布 checkpoint，比较变更前后所验证的 owner、顺序、digest、字节和恢复结果。用可观察的页/流批大小核验临时材料化上限；不要依赖一个很大的分配去制造失败，也不要减少验证历史或放松当前 admission。单件 payload 合法与全历史工作集有界是两种不同断言。

另按真实计时边界记录 open、integrity、selected-payload restore、current-trust readmission 的耗时和峰值工作集。现有 modeled copy/hash counters 和 capacity struct 不能直接当成 RSS 或服务时限测量。此处仅给测试合同，没有基准结果或实现补丁。

## 2. Checkpoint 与真实模型链路

对 ledger index checkpoint 验证事件索引完全重建与原历史一致；对 Compact checkpoint 验证恢复得到的语义 payload 字节及当前 trust 接受状态。神经参数 checkpoint 另需使用真实 loader：记录初始权重、一次允许的训练更新、保存后权重身份、重新加载后相同输入的 forward 一致性，以及变更输入对 forward 的有意义影响。两类 checkpoint 不互相代替。

真实 text/audio/image/video encoder、共享初态、NDU forward/adjoint、权重更新和端到端输出质量必须由具体 producer/consumer 的实际回执支持。不得用 run-start digest、TrustedSemanticGenerator enrollment、测试常数 reward 或外部已签 evaluation receipt 充当本地模型运行结果。该模型方案不是本批授权执行的实验菜单。

## 3. Exact top-K completeness

维护者先确认是否允许 peer 的终态、精确耗尽证明在 count == maximum 时返回 Complete。随后添加单个确定性 fixture，分别覆盖 max-1 / max / max+1 的最终分类，保留既有 Partial+empty、非终态 Indeterminate、前后 authority 校验和单次尝试规则。不要为一个文档分歧改写取消/停止的真实生命周期。

## 4. Dataset source 与 propensity

保留现有测试：retrieval assignment 影响账本 frontier，但不进入当前 D/O/C frozen source 集合；加入 retrieval digest 或漏掉 authenticated source 仍拒绝。如果未来训练需要 retrieval join，先定义身份、序号、当前资格和 propensity 精度合同，再单独增加 producer/consumer 回归。不能把 Q32→ppm 的兼容投影宣称为无损概率。

## 5. 执行与接受

本批仅静态审阅。ROOT 在完整 checkout 中核实 crate/package 和 just 配方后，通过仓库要求的 `just test` 运行相应窄回归；格式化使用 `just fmt`。如未来修改 Cargo 依赖，按 AGENTS 在仓库根执行 `just bazel-lock-update` 并一并提交 MODULE.bazel.lock。未取得真实回执前，不填写测试通过、构建通过、部署完成或未决任务已停止。
