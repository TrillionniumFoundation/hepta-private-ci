# Stage B：实际 neuron publication 的 canonical 接续

## 交付范围

这片补丁把既有 `suspend_after_ndu` 与 Stage A 的真实 worker → neuron owner 数据通路接起来。原始 Objective／NDU prefix 保留唯一的进程内身份；实际 worker 的 FinalUse 与 control／worker 双 WAL 结果经过原 owner 成为真实 journal／witness publication 后，canonical 只消费这次完整请求对应的 publication。原纯 sparse port 不会再执行一次。

此交付新增显式 API，不安装 production invocation provider，不自动开启默认执行路径，不提供独立评价材料，不授予 neuron 权限。实际正向集成用例到达原有 EvaluationAdmitted 边界，并精确拒绝缺失的 signed evaluation；没有把这个拒绝报告为产品成功。

审阅基线为 `33e40c648ea22e90d584d0bf8e2a415c976d2c2d`，包含已推送 Stage A。交付前复核 `8074d0fc9b659b0a64096e5bc29493cde674f388` 的整个 codex-rs Git tree 未变化，因此四个累计 review tree 以 8074d0f 为基底。20 个最终文件的原 Git blob 与 SHA-256 在 BASE_ENTRIES.json／最终 blob 清单中逐项记录；原始 19 项 patch preflight 摘要与该基线完全一致，第 20 项测试文件对应已推 Stage A 字节。

## 建议审阅顺序

1. **B1 — 真实 publication 和 worker context。** 新增 `hepta-neuron/src/runtime_publication.rs`，在 existing prepared request 与真实 journal/witness publication 之间保留 opaque context。Agentd owner 只委托现有端口；worker 的 `commit_with_context` 保留 Stage A 全部前后 currentness/deadline 检查及双 WAL 事实。`CellSequenceReaderV1::bind_neuron_request` 对宿主公开只读描述，以便原有 admission 接口先批准真实计划；它不产生 reservation、grant 或 dispatch 权限。
2. **B2 — canonical prefix 唯一身份与精确接续。** 新增 `canonical_neural_publication.rs`；`CanonicalNeuralRequestV1` 私有、非 Clone、不可反序列化，只能由真实 prefix 发放一次。恢复原有 `finish` 各阶段与独立评价，不增加无评价的成功分支。新增 currentness 测试覆盖外部 owner 变更和原 cutoff 耗尽。
3. **B3 — 集成测试材料。** `intelligence_neuron_worker_test_support.rs` 只组装真实 Reader、Unix FinalUse issuer、control/worker WAL、neuron journal/witness 所需的显式测试输入、签名与资源配置；不安装产品 provider。
4. **B4 — 集成测试入口与九种场景。** `intelligence_neuron_worker_tests.rs` 及父测试模块声明激活真实数值执行、身份错配、评价缺失、时限、排他 witness 与资源弃权负控。

四片分别为 B1：11 文件、+198/-5；B2：6 文件、+325/-8；B3：1 文件、+356；B4：2 文件、+332。每片均小于 500 变更行。B3 的纯测试支持文件到 B4 才接入测试模块；B1、B2 的生产 API 可独立编译审阅。所有 Git blobs 和累计 review trees 已创建，未创建 commit 或移动 ref；最终累计 tree 为 `ce0c86d049580bd25d2311ab4bbf356eb15a09e6`。

生产改动不涉及 Cargo 依赖或配置 schema；未增加需要 Bazel compile_data 的源文件读取。已有 readout 包含 `cell_sequence_reader_v1.rs` 字节，因此公开方法及注释变更也会改变新 build 的 readout/model 摘要。这是重新绑定后的新 build，不声称跨升级复用旧 grant/receipt。

## 核心不变量

- publication 由当前 live runtime 的 Weak incarnation 绑定。重新打开、相同配置的另一 runtime 或旧 incarnation 不能替换它。
- 对照的完整 prepared request 包括 configuration、输入向量与身份、实际 model request、旧 journal anchor、subject/objective scope。canonical 另外绑定 run、snapshot、candidate set、Objective、NDU predecessor、body generation 与原绝对 neural deadline。
- prefix 只发放一个 canonical token；发放后禁止退回原纯 sparse `resume()`。token 随一次真实 publication 消费，错误／过期路径不会返回可再用于 canonical 成功的 token。
- `revalidate_neural_input()` 在 deferred dispatch 前重新验证全部冻结 owner，并在阻塞 freshness 读取后重验剩余时间。worker 仍在 acquisition 后、实际数学计算前、owner commit 前后验证 currentness 与原 cutoff。
- publication 使用时验证实际 journal 当前 anchor、独立 witness 当前状态及无 pending；完成剩余 canonical 阶段后还验证一次 live publication 与 overall deadline。
- neuron 的 authority 必须保持 DENY_ALL；tick 或 signal 弃权、零 checkpoint、请求或 owner 错配均拒绝进入后续成功路径。后续 evaluator、签名、owner currentness 与 canonical receipt 验证保持原行为。

`PublishedNeuronTickV1<C>` 的 envelope 不可 Clone；任意泛型 C 自身仍可能有 Clone 或 interior mutability 语义。这里安全结论依赖具体 `CanonicalNeuralRequestV1` 的私有、无内部可变性、非 Clone 字段，而不是泛称任意宿主 context 不可变。

## 实际验证及历史失败

全部命令通过仓库 `just test`／nextest 执行，Rust 1.96.0，四个受影响 crate 的 default-feature library tests；没有使用 mock production provider，没有运行完整 workspace 或 all-features。

| 轮次 | 实际结果 | 判定与修正 |
| --- | --- | --- |
| v1 | 编译失败 | 新测试 Unix issuer 将 `[u8;32]` 当作 `Digest32` 返回；改为已校验 plan 的 `digest()`。生产代码已编译。 |
| v2 | 15 项：7 通过、8 失败；853 过滤 | 新测试的六个 10s 阶段与 30s neural 超过总 60s，全部在 `InvalidBudget` 拒绝、未执行 worker；测试总预算改为 90s，外层实际截止仍为 60s。 |
| v3 | 8 项：6 通过、2 失败；860 过滤 | 真实正向路径到达缺失 signed evaluation 的原拒绝。2s expiry fixture 在派发前耗尽；第二个 FileWitness 正确返回 Busy，不允许另一个 writer 假装修改。修正为原 30s cutoff 与明确排他 writer 负控。 |
| v4 | 3 项：1 通过、2 失败；866 过滤 | exact request／foreign runtime／current witness 协议测试通过；两个实际 worker 用例在原功能 fixture 的 1s p99 条件下出现真实弃权。旧断言未保存完整资源回执，不能事后断言具体是哪一字段触发。 |
| v5 | 1 项：1 通过；868 过滤 | 单独复核排他 witness 用例，真实回执 execution=43,575µs、model=154µs、transient=224B、checkpoint=448B，未弃权。此结果不重写 v4 失败。 |
| v6 | 12 项：12 通过；858 过滤 | 明确将功能 fixture 的 p99 设为原 30s neural 窗口，另增真实 224B 分配超过 1B 上限的确定性弃权负控。生产阈值与判定没有修改。 |
| v7 | 870 项：870 通过、0 跳过 | 四个受影响 crate 的完整 default-feature 库回归，161.174s，未过滤。测试前后 20 文件摘要完全一致。 |

v6 的资源 profile 是功能测试预算选择，不是生产校准或性能资格。实际运行中 readout、kernel、FinalUse、双 WAL、journal/witness 与 canonical 验证均执行；Objective/NDU 输入、签名根和 calibration 数值由显式测试材料提供。这不是线上真实用户 objective 的生产 provider 资格。

九种实际 worker 集成场景：原缺失 signed evaluation 边界；同 Objective/NDU 但不同完整请求；同配置的另一 live owner；publication 后 owner generation 变化；原 FileWitness 排他写入；publication 后原 neural deadline 耗尽；将 publication 转交第二个完全相同 prefix；发 token 后退回纯 sparse port；真实资源弃权。另有两个 canonical currentness 协议测试及一个 neuron publication/witness 协议测试。

测试还断言只有一次实际 worker 执行、纯 sparse port 未被调用，canonical resume 不增加 control/worker/neuron journal 写入。Stage A 的 unknown、reconcile-only、恢复、超时与双 WAL 测试也包含在 v7 的完整回归中。

最终 scoped `just fix` 和 `just fmt` 均 exit 0。Clippy 只改了范围外既有 `compaction_checkpoint_host.rs` 两处方法引用，已保留 raw diff 并恢复原字节；没有其他范围外残留变更。

最终 16 文件与 v7 实测字节完全相同；4 文件仅被仓库 formatter 将 Rust grouped imports 拆成同一组单独 `use` 声明。因此不能声称最终 20 文件全部与测试版本逐字节一致。`final-source-relation.json` 和实际执行的 `check-import-equivalence.py` 对这 4 文件执行限定的导入展开，并核对展开后每一个 UTF-8 字节等于最终文件；完整 raw diff 随证据保留，方法体、声明、测试逻辑没有改变。遵循 AGENTS，最终 fix/fmt 后没有再次编译或跑测试。

全部失败与成功原始日志、命令、源码版本与摘要一并保留，不将不同轮次部分通过拼成一轮全绿。

## 仍未闭合的产品依赖

这是一条可执行、受控、可拒绝的数据通路，不是完整细胞自治系统。生产 provider 仍需真实 source/frontier/reservation、统一拥有的 live neuron、当前 run/WAL/trust 材料和独立评价 owner；这些不能由 factory、fixture 或摘要缓存替代。该片未添加通用 NDU owner，也未实现冷进程 continuation 重建。

历史 `reconcile_witness` 仍仅给出已发生的 publication 事实，不能构造当前 canonical token。当前 FileAnchorWitnessStore 的 `current()` 采用排他 owner 持有的原有缓存状态，并非每次重新扫描磁盘；新测试没有冒充支持绕过该 owner 的另一合法 writer。

原同步数学内核不能被宿主 timeout 硬抢占；原 cutoff 前后检查会拒绝迟到结果，已发生但不可接纳的 publication 仍按 Stage A 返回历史事实。此处执行的是既有 Q24 Reader，未将它称作 Q32/HIA 原生执行，也未将多个数值 head 称作七职责或 RSI 闭环。
