# B54：数值 router、memory-cell 与当前四输出 NDU 的真实接线

## 结论与证据范围

本批 50 个文件已经逐段完整阅读，508,520 字节、12,173 行、122 个完整主范围。以下是固定 `9b849ab60cb26677831b3fcac409317093e9585e` 源码的静态调用关系；没有在本批运行训练、NumPy、Rust、HIA、模型或测试。源码能说明某个消费者确实调用了某个接口，不能代替该次调用的实际运行回执。正式审计仍为 B36 的 1,793 个固定路径与 DD25 快照的 1,795 个路径；本批完成后的 2,693 个路径仅为待 ROOT 独立接收的作者候选。

本批确认了两条有实际数值消费者的研究路径：其一是缓存特征经过 ridge 拟合与 Q24 profile 进入 Rust NativeInferencePort；其二是 memory-cell 的参数训练、发布、读取、源版本失效及重建。它们都值得继续整合，但没有因此成为当前 827,123 参数、四输出递归 NDU 模型的产品后端。第三条 native stem-cell 路径确实读取旧 f32 参数并进行 CPU forward，且明确保留未接入 ModelDriver 的状态。

## 1. 当前主研究模型的边界保持不变

沿前批冻结的 B53 主目标附录（不可变 Git blob `3aad84f4fba26eb8b14d795d236b0d35c11cd0b6`） 及其 B52 精确输入引用，当前 Python 主模型的每个叶子已经包含文字、声音、图片、视频四个完整输出，最多两次 refinement；联合质量使用 `sum(q)/8 + min(q)/2`。不能再把它写成“只选一个模态、尚无联合四输出”。

初值消费的是 bank 中四路 768 维预编码 embedding 与 mask，再由适配器形成 16 维初始状态；训练该适配器不等于重新执行或联合训练基础 encoder。当前主链还包括输出 codec、一次成本扣除、Q32 ties-to-even、条件分组与组质量、mean−variance/4，以及 `h(u)=9u/8+u³/64` 的递归反解。这里援引的是前批固定源码关系，没有新增 encoder forward、候选训练、质量分数或 θF 采用结论。旧有限实验的上界也不能自动套到改变了 full-θ 或 law 的新类。

## 2. Q24 cell router：确有小规模数值训练到 Rust 消费链

### 输入及拟合对象

[export_router_data.py 14–127](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/export_router_data.py#L14) 绑定既有 selected、encoder、缓存和 head 的内容身份。它选择 8 个 fit 与 8 个 selection whole-episode 成对入口，核 A/B 首个 student 状态及 observation 一致，并从同一份已保存 npz 字节读出 6×512 的 int64 Q24 特征。监督目标来自旧 whole-episode success 与 calls；这是已有观测的数值再利用，没有新原始媒体编码、teacher 调用或新 held-out episode。

[router_math.py 13–58](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/router_math.py#L13) 在 8×3073 的设计矩阵上执行 ridge 拟合，先限制 int64 Gram 的安全范围，再 float64 求解，并以独立 fsum 累加检查参数、预测与正规方程/dual 残差。参数界为 8；进入 Q24 时使用半远离零，输出整数计算在加 bias 后单次向零除法。这个数值合同不能悄然替换当前主模型的 Q32 ties-to-even。

### 实际消费者

[fit_router.py 14–114](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/fit_router.py#L14) 固定三个 ridge λ 与两种 route 规则，共六个候选。每个候选先通过 NativeInferencePort 计算，再用独立整数路径核 router 与 child logits。native 失败的候选不参与选择；选择依据是已观察 whole-episode 成功数、调用数和固定次序。

[build_native.py 21–88](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/build_native.py#L21) 不是仅声明“可用 Rust”：它解析真实 Cargo JSON artifact stream，固定三个产品 crate，按编译 profile 筛选九个所需 rlib，并以显式 extern/native search path 链接研究驱动。此前 B53 完整读取的 NativeInferencePort 消费 v2 numerical profile，执行 prepare/resume。这里有真实数值 profile 与实际 crate API 的源级调用链；本批没有执行该构建或 native 调用。

[qualify_native.py 53–180](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/qualify_native.py#L53) 还定义了两进程 prepare/cold-resume 的小 fixture，验证决策、selected child 和持久 Circuit 行为。该程序明确没有新增 encoder、learning utility 或生产权限。因此可得出的结论是“研究端口存在具体数值调用与冷恢复验证入口”，不能得出“全模态 NDU 已在产品 cell 中训练和推理”。

### 最小整合断点

若后续把当前 NDU 主模型送入这条端口，需要新增并实测一个明确的数值桥：绑定 827,123 参数及 16 块结构、bank/原始输入身份、Q32/float 的舍入顺序、四输出 codec 与一次费用、递归组质量和伴随梯度。现有 router 的 3072 输入、两专家旧成功标签与 Q24 舍入不满足这些约定。最小交付应当是同一固定输入和 checkpoint 下，Python 与 Rust/HIA 的 forward、utility、梯度及冷加载逐项比较，不能只增加语言类型或符号名称。

## 3. Memory-cell：参数记忆链存在，语义输入和生产接线各有边界

本批正常测试源码明确穿过 `train_snapshot → ArtifactOwner.publish → MemoryRuntime.parameter_read`，并覆盖 source epoch 变化、撤销、clean replay、序列化再加载以及参数运算。其功能不限于词典读取；但不同测试验证的层次必须分别保留。

- [test_memory_cli.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/tests/test_memory_cli.py) 的 write/train/read/inspect/revoke 流程确实调用参数接口，router_loader 明确注入 InterfaceRouter stub。该用例不能证明真实自然语言 encoder 或 learned router 的准确率。
- [test_router.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/tests/test_router.py) 与 [test_transfer.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/tests/test_transfer.py) 定义 lexical router、bounded typed task graph、参数化 expert 与反馈权重的普通回归。组合已支持的 primitive 不等于获得新的自然语言意图或任意多模态生成能力。
- [test_runtime.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/tests/test_runtime.py)、[test_lifecycle.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/tests/test_lifecycle.py) 明确保留 writer 更新尚未被 runtime 观察时的旧值边界；不能宣称持续撤销服务已经自动接通。
- [held/author_corpus.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/held/author_corpus.py) 是作者生成的相关任务族。该研究的 single-op 或多输出限制不能反向否定当前 Python 主模型已经有四个联合输出。

[learning.py 30–105](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/v6/learning.py#L30) 的原 writer 合同还解决了一个审阅疑问：最新 source 被撤销后，key tombstone 永久阻止同 key 的新事件；同 event 重放不恢复该 key。撤销较旧 source 则可保留较新的合法 correction。结构审计保留 tombstone 与该合同一致，本批没有把这点误报为需要修复的功能缺陷。该文件早已计入覆盖，重新查看两段只增加上下文证据，唯一覆盖仍为零。

## 4. Memory→Rust context bridge 不等于数值模型后端

[native/bridge.rs 25–160](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/native/bridge.rs#L25) 从 bounded JSON 读 canonical request/readout，由 MemorySourceVerifier 核 scope、entity、cut 与撤销，真正调用 revalidate，再把完整 readout 的内容身份作为 UntrustedEvidence 交给 context compiler。它检查没有 trusted instruction、authority 或 omit。这是实际模块 API 的消费。

但 owner 是本地静态 fixture，compiler 收到的是 readout 的摘要身份，不是新数值权重；这条桥没有重新执行 encoder，也没有接入当前递归 NDU 的 forward/adjoint。它有价值的部分是来源、失效和上下文隔离合同，不能替代模型运算合同。

[native/qualify.py 42–242](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/memory-cell-v6/native/qualify.py#L42) 的 leaf workspace 实际复制六个 crate、约束外部依赖为原锁子集，并执行限定库测试与 bridge 构建。它只对 leaf 范围有效。对 nextest 的 absent-package override 过滤也是精确的 leaf 准入处理，不能用来放宽完整产品测试。这份源码已经被用于 F52 standalone gate 的静态合同校正，本批并未运行它。

## 5. Native stem-cell：有真实参数 forward，active32 的覆盖要收紧

[V24 176–190](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/stem-cell-v1/native_v24_packed_head.rs#L176) 与 [V25 176–190](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/stem-cell-v1/native_v25_stack_tile.rs#L176) 为每个 physical slot 分配 1540 个 f32，并交替复制两份旧 trained head。完整 bank 的数值比较确实覆盖两组已保存参数。四个输入来自旧 mmBERT features，源码显式记 encoder forward count 为 0。

两版在 64、256、1024、4096 slots 上均用 ACTIVE=32，选择 `i * slots / 32`。这些 stride 分别为 2、8、32、128，全部为偶数，而原 physical_bank 选择 `heads[slot % 2]`。因此 active32 的所有参数均来自旧 head0。这不否定 full-bank 比较，但 active32 的时序范围没有覆盖两份参数，更不能把 physical slot 数当成独立学习 skill 数。

V25 将每 tile heap Vec 改为固定 16×4 f64 栈 scratch，结构大小为 512 字节，保持各 output 的维度累加顺序；源码保留 bitwise/非零值回归。结构上的临时空间减少还不是实际硬件带宽、cache miss、能耗或产品 SLA 结果。两版都明确 `worker_model_driver_integrated=false`、Q24 parity=false、DENY_ALL。不能据这些文件宣称模型已经进入生产 cell。

## 6. 文档、CI、持久 schema 的作用

[hepta-algorithm-docs.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/scripts/hepta-algorithm-docs.py) 约束论文摘要的确切身份及 nonclaim：abstract 不支持 theorem/equation，Hepta 工程扩展不归为原论文定理，claim ladder 仍固定 L0/D0/N0/SI0。闭合文档结构不等于关闭科学或产品能力 blocker。

[native_source_bindings.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/module-execution-dossiers/native_source_bindings.py) 检查同一 HEAD/tree 的 committed registry、原始 bytes、root 与符号词项，返回 `consumerCallsitesProved=false`、`productExecutionProved=false`。符号存在不能代替调用点、数值执行或训练接线。

本批 CI 测试很多使用受控 Cargo/just/Node stand-in、临时仓库与模拟 artifact。它们有助于检查 source identity、producer-consumer 依赖闭包、原始门和跨 crate binary 前置，但本批静态阅读没有产生真实 native pass。四个 automation migration 则补充不可变历史、owner/fence、UNKNOWN reconciliation、attempt rollover 的持久合同；正常恢复能力也不等于 NDU 优化器已经消费该调度层。

## 7. 下一步的可核验产物

最接近用户目标的下一层接口，应把“同一 encoder/bank 输入 → 同一初始状态 → 同一完整四输出 forward → 同一递归 utility → 同一 θ 更新 → 同一数值 checkpoint 冷加载”作为一份具体合同，分别给 Python 与候选 Rust/HIA 消费者。每一跳必须附实际调用、dtype/舍入、预算、拒绝及终态记录。现有 source binding、memory source revalidation、Circuit cold-resume 与 lease/UNKNOWN 合同可承接相应职责，但不能跨越数值接口空缺。

本批两项可修普通缺陷是资格比较的结果基数和异常等待的进程所有权，详见 FUNCTIONAL_FOLLOWUPS_ZH.md。它们有利于使后续真实比较可审计；修复它们本身不会证明全模态训练或 Merton 式全局最优已经完成。