# Phase 与 Gaussian：固定 ead9 的实际组合资格

本次在 `ead9ea966825e44946bd02c4a7321471037c35fd` 的真实工作区和原 Cargo/Bazel 锁上叠加 24 份候选文件，实际完成两个 crate 的 scoped `just fix`、`just fmt`、`just fmt --check` 与 `just test`。外层及各命令均退出 0；执行 **604 项，604 通过、0 失败，nextest 另报告 1 项跳过**。没有把旧 3b 基线的 578 项结果重新计入本次。

## 输入、集成与原生范围

完整五 crate 源树比较发现 46 项上游差异，重叠父文件只有 neuron 的 Cargo.toml 与 lib.rs；两份三方合并均无冲突，其余上游内容保留。实际格式和 lint 后，24 份候选仍与冻结输入逐字相同。原 Phase 接线、并发新 Cell 类型与新锁均保留。完整离线 metadata 在编译前实际解析 1,534 包/节点；全部锁定的 1,308 个 registry 包和 7 个 Git 依赖均已核对，缺失包只从原官方来源按锁摘要补齐。

15 项指定的 Phase/Gaussian 测试均实际出现并通过。Gaussian 部分观测到 68 个成功的本地原生返回，包括一次另计成本的确定性重放；此外实际得到 truncated、reserved、numeric、terminal 四种拒绝。成功调用记录的墙钟总和是 96,314,555 ns，仅覆盖这 68 个成功调用，不是完整过程 CPU 成本，也不含四个拒绝的成本。

整个 HIA 原树、覆盖的 helper/编译输入、toolchain 锁及正式产物摘要均与此前 191 模块、2 平台、固定点已通过的新 3b 构建相同，所以本次精确复用该构建的正式 report 和链接收据，新增 HIA 编译调用为 0。Rust 测试明确启用了 Phase 与 Gaussian opt-in features；没有改变默认业务采用。

## 时间、跳过和告警

`just fix` 命令 22.446671 s；完整 `just test` 命令 59.353915 s，其中 nextest 自报测试 28.082 s。外层到结果出版前为 92.408257 s。这些时段分别记录，不混算。构建使用 Rust/Cargo 1.96.0、cargo-nextest 0.9.151，2 编译线程、1 测试线程，重试为 0。

唯一 nextest 跳过是原 `saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`：它要求原私密 E64 ZIP 和被接受的整包 SHA256。该文件在两个基线下 Git blob 完全相同；没有制造替代夹具或运行该项。JUnit 只含实际执行的 604 项，所以其中 skipped 为 0，与 nextest 总结的另 1 项跳过并不矛盾。

原 scoped fix 输出仍含现有告警：build script 5 项、neuron test 5 项（lib 重复报告其中 3 项）以及现有 imbl patch 未进入依赖图。命令退出 0 不表示零告警。

## 状态格式与未闭合边界

帧 offset 128 的 `evidence_bits` 是最近一次观测的条件归一化因子，seed 为 1；它不是累计 evidence。累计量需要沿真实历史另行相乘并计入其数值误差。offset 136 是本次消耗观测前的预测，不是 T64 之后的下一步预测；当前算子在 T64 拒绝下一步。此处只澄清原图语义，不修改已测源码或期望。

本门没有证明 calloc 失败恢复，也没有授予原 Agentd/Cell writer 的当前态、权限或正式业务采用。calloc 返回 NULL 仍可能导致进程 trap；后续进程隔离与原 owner 提交必须另行实现、测试。四种正常输入拒绝不能代替这项故障恢复资格。旧 e6d/3b 的失败及恢复记录全部保留。

原完整 ZIP 为 526,483 B，25 成员；CRC 和 24 个 payload 的长度/SHA256 均已从原字节再次核对。公开索引只包含源码、摘要与范围，原始操作回执保留在私密证据中。
