# LEARN-01 的 Q61 子问题

## 来源与重叠

以 [26686f18](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26686f182825bc04f05d9030b76ac55ed90c1e3a) 的[台账](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/BLOCKERS.md)为准。只在独立三包 Rust 工作区生成增量，未更改主线。可执行检出由内容身份指定，未调用 git checkout 切换任何工作目录。

|层次|核验结果|
|---|---|
|609a143a|[既有研究补丁](../hcsn_main_delta9_20261229/README_ZH.md)含 update、readback、history 三个泛型入口和低维后继夹具。夹具用同一步的 drive 与 prediction 中点，没有调用时序信用核|
|32528c1|[原版 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)的权威状态为带 37 个额外小数位的 i128 向量。原生配置摘要绑定模型、归一化、代号、宽度、时间常数和精度。上代检查点不能直接作为下一代检查点。三包源索引共 182 项|
|26686f18|[typed history](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/research/cell_system_review_20261229/typed_history/VALIDATION.md)已保留实际类型、Q61 低位与历史锚点。上游修整前有 363 项通过。交付时仅测试文件格式发生变化。新增这三份最终源后，共 183 项。此处保留三份原件，移除旧研究补丁中与 history 重叠的一份|
|本次试验树|沿用其余五份改动，补入旧后继测试缺少的 TemporalV2 枚举分支。该旧测试依然选择 V1。另增独立 Q61 模块、测试源及两个挂载点。九个路径发生改动，形成 187 项三包索引，见 [TREE.json](TREE.json)|

这几个数字是三包隔离环境中的路径计数。上游 363 项是上游执行的测试数，不能转移给本试验树。生成器先检验原六件的历史索引，随后用新三件作为不可更改的祖先，重新生成当前完整差异。可单独核对 [LEARN.patch](LEARN.patch) 未改 upstream 的 cell_journal_history.rs、cell_journal_typed_history_tests.rs、cell_temporal_v2_mixed_tests.rs 和原 temporal_credit.rs。

## 原有能力的边界

- [原始 update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/codex-rs/hepta-neuron/src/cell_update.rs)的提案参数默认 Sparse。它检查源版本、预算、可改参数、摘要与效果权限。它不执行采用，单独使用它也不会证明某个外部信用或参数载荷正确。
- [原始时间信用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs)是固定前缀上的纯函数。它可拒绝未来反馈、重复、检查点不符、混入评测、缺少定义和参数越界。其输入来自调用方声明。新历史读取接口能提供原精度状态，仍不授予训练、发放信用、执行或采用权。
- 原 CJ03 冷开要求原始分区表。后继需要新运行身份与新日志。只靠旧目录换一份权重无法获得合法后继。普通产品宿主的采用与检出未在这个三包试验中完成。这里实现的 checkout 仅指验证已选候选并构建隔离下一代，rollback 指回到仍保持原字节的父代。

## 新的受限学习合同

[模块](../../tools/hcsn/learn_v2_20261229/q61_learning.rs)只接受绑定了角色、宽度为 2 的 TemporalTrace V2，且限 MemoryRead 或 Predictor、允许提出结果更新、无外部权限。这两类均使用同一特制读出。参数只有首个预测偏置和原生时间常数，载荷为小端有符号 i64 和无符号 u64，共 16 字节。偏置限定在 ±2²⁴，时间常数限定在 1 至 86,400,000,000 微秒。

每次给出两次有先后次序的真实本地提交查询。前次 A 产生预测，后次 B 提供下一观察。两次提交属于同一版本、同一分区、相邻检查点，B 还必须是当前共享见证的头。主动调用上游 witnessed_checkpoint 和 witnessed_history，逐项核对头、作用域、定义、写入纪元、数据前沿、操作、模型输出和检查点。若其他分区刚推进共享头，本版本也保守拒绝。对原始观察的使用还要求调用方提供可信训练资格，单写 Training 枚举不能鉴定数据来源。

令 Q=2²⁴，F=2³⁷。把 A 的首个 Q61 状态 x 中尚未进入 Q24 投影的余数放大到单位尺度，作为时间常数的局部资格量。其值为先对 F 取带符号余数，再除 2¹³ 向零截断。偏置资格量固定 Q。B 的首个 drive 减 A 的偏置，裁剪到 ±Q 得到残差 e。调节向量为 (e,−e)。调用原版 accumulate_frozen_temporal_credit_q24，两个单位行分别路由，反馈延迟 1 个序号，衰减和学习率均为 1/2。每次定点乘法取最近偶数。单组改动上限 Q/4，总 L1 上限 Q/2。

更新量分别记作 Δb、Δτ。偏置加 Δb。时间常数增加向零截断的 τΔτ/Q，再投影到合法域。这里用低位作为受控敏感度探针，未声称它是时间常数的真实梯度。时钟与学习率逐项给定，没有优化器。若两项均不变，返回 NoUpdate。只有 Routed 进入候选，Shuffled、Scalar、NoEligibility 仅供诊断。

原始 propose_cell_update 实际调用研究端口。额外复扫当前时序证据，检出时重新生成提案并核对全部结构体、字节、选择记录和固定摘要。后继重设运行 ID、代次、写入纪元、时钟、模型身份、角色谱系和参数包，新的 CJ03 从空状态开始。同代重开则保留完整 Q61。这个低维夹具沿用测试校准阈值并更新代号，未独立重新校准。提案端口登记的 96 字节为三项摘要材料，64 字节为局部算术载荷，0 微秒为夹具占位，不得当作实际完整资源计量。

选择记录长 33 字节，包含候选摘要和阶段。暂存可进入选中或撤回，选中可以重复或撤回，撤回后拒绝再次选中。当前选择摘要由外部控制进程持有。回滚只允许回到原定义和未变的父日志，不反向减参数，不抹去子日志。若攻击者或故障能让控制进程记忆和文件一起回到过去，本方案无法鉴别。已经发出的对象没有自动吊销能力，离线宿主每次检出都必须重新核对最新选择。未测试生产原子发布、跨机器见证、断电或控制进程同时丢失。

## 验收界限

- 独立验证 typed Q61 后继状态、两类参数改动、合法重复、失配、撤回、重开与恢复，得到的是 LEARN-01 的受限工程证据。
- 成败来自本机合成输入序列的下一观察。没有独立外部 Outcome、真实根 NDU、训练许可、业务执行或生产登记。动作权限始终关闭。相同合成序列在不同代重复使用，不能用来证明 SCI-02 信用有效或 SCI-03 持续收益。
- 这条新路径不对全部 Sparse、V1、每种混合分区、每个角色或完整 HCSN 七头给出同等学习合同。任何旧夹具成功均不能自动填补这些范围。
