# HCSN 与真实 Hepta CellOwner 的 v2 接入报告

## 已得到的执行结果

本轮使用 main 提交 a09f6a410113eea200c5d4651d1c61d8dc7e0fea 中完整、未修改的 hepta-types、hepta-infer-core、hepta-neuron 三个 Rust crate，共 218 个文件。接入代码编译并链接真实 crate，实际调用 CellOwnerJournalV1、FileAnchorWitnessStore、NeuronInferenceControlPort、SharedEncoderOwnerV1 和 CellHeadV1。

最终原生验证通过：5 次物理 provider 执行，5 次 Cell journal 提交；冷启动续接、已提交操作的精确重放、原请求只读恢复、进程退出后的原始队列耗时恢复、缺失结果保留 pending、篡改结果拒绝、不同 scope/同 operation 改输入拒绝，以及独立 witness 检测 journal 回滚均有原始执行记录。该结果关闭了“仅有 Python shim，尚未进入实际 CellOwner”的接口验证缺口。

这仍是本地研究接入宿主。产品注册、远程调用者身份认证、产品级经验校准、完整原生内存分配测量、所有崩溃点的联合事务恢复，以及旧 0.1B/0.5B/1B 大张量的通用能力均未由本报告证明。v1 八维 profile 保留不变；本目录独立实现九维 bridge.v2。

## 真实调用顺序与状态归属

CellInputEncoderV1 的契约明确要求只读。因此编码器只把已接收的六个 Q24 数值解析成输入特征，不推进 provider 历史。实际的有状态 provider 调用发生在 infer_cell_with_clock 已持久化 admission 之后，由 NeuronInferenceControlPort 执行。

执行期间使用真实 SharedEncoderOwnerV1 与九维结果，再用真实 CellHeadV1 计算 stop、hold、emit 的 Q24 utilities。build_neuron_feature_receipt_v1 根据真实执行的输出与测量值构造 receipt；canonical InferenceControlModelPort 验证请求、模型、权重和运行时绑定。decide_cell 再调用真实 sparse kernel，commit_cell_step 将结果与状态写入真实 CellOwnerJournalV1。

Provider scope 固定对应当前宿主的 Cell scope。schema、request id、generation、encoder/input digest、expected revision、provider scope 和返回 model identity 均验证。模型实际代码身份绑定本次原生可执行文件、provider、journal、dynamics、knowledge/PFT、budget policy、相关数学算子和测量 wrapper 的源码摘要。设备与单调时钟 epoch 绑定 Linux boot id；跨同一次系统启动的进程复用同一个 CLOCK_MONOTONIC epoch。

## 动作和补齐维度的精确映射

Canonical SparseConfig 的最小宽度为 5，而此任务只有三个决策动作，所以显式补齐两个零坐标。定义中只有三个合法 candidate，补齐坐标没有 candidate：

| 稀疏状态坐标 | 输入来源 | 合法 candidate |
|---|---|---|
| 0 | 第 8 个特征乘 4 | stop，Abstain |
| 1 | 第 3 个特征乘 4 | hold，Action |
| 2 | 第 4 个特征乘 4 | emit，Action |
| 3 | 常量 0 | 无 |
| 4 | 常量 0 | 无 |

SparseConfig 使用 top_k=1，temporal_decay=0、threshold_rate=0、无 inhibition；主历史由 provider 的 HCSN posterior 保存。补齐位置没有正 drive，不能成为激活后的合法动作。验证程序逐次检查输出的两个补齐坐标均为零、policy 的 candidate 列表恰为 stop/hold/emit，选择结果只能属于这三者。

同轮预检发现了真实的范围不兼容：原 infeasible feature=-8，经头部乘 4 得到 -32，超出 canonical 输出范围 [-8,8]。Provider 分支将特征哨兵改为 -2，头部结果为 -8，stop=0 保持优先。RANGE_PREFLIGHT.json 明确将这一发现标为源码/契约预检，不伪称已执行的原生失败。修正后的零预算场景实际通过并选出 stop。

## 实际崩溃、只读恢复与防止重复执行

故障点位于 control port 内部：真实 provider 已提交，真实模型输出、运行时身份、成本测量和原始时钟采样已写入独立 execution record 并 fsync，此时宿主直接以状态 73 退出。CellOwner 的 admission 已持久化，而 infer_cell_with_clock 尚未来得及记录 host queue cost。

冷进程再次进入原操作时，真实 enter_cell_step 直接返回 InferencePending，在接触 control port 前拒绝重发。恢复宿主先调用 provider 的 SQLite mode=ro original-result lookup；此操作只检查原 scope、request id 和原请求绑定，绝不提交缺失请求。Canonical readback port 本身只读取已保存的原执行记录和该只读观察。

为了恢复未写入 CellOwner 的队列成本，执行记录保存的是 infer_cell_with_clock 实际调用的两个时钟采样：admission 前采样和 dispatch 前采样。恢复验证原请求和 admission 时间一致后，通过公开的 record_host_queue_age 写回原始差值，再调用 recover_cell_inference。这里没有把缺失成本填为零，也没有用恢复时经过的时间替换执行时成本。模型输出和 latency 同样沿用原执行记录。

最终恢复提交没有再次执行 provider。已提交后的重放返回 journal 中完全相同的 receipt。缺失原结果保持 pending；改动原结果中的特征值会拒绝恢复。另将一个已提交 journal 回退到头部、保留独立 witness，原生 open/recover 检测到 AcknowledgedHistoryMissing。最后直接只读审计 SQLite events，核对三个 scope 的真实事件数量，确保拒绝与恢复未额外推进模型状态。

## 成本和校准的证据边界

延迟来自实际单调计时。Provider RSS 是 Linux getrusage 的实际进程高水位；宿主还记录自身实际 RSS。Python heap 使用 tracemalloc，Rust 宿主使用计数分配器测量该调用期间的存活分配峰值增量。数值来源均明确记录；这些指标不声称覆盖所有 NumPy/BLAS 等原生库分配，因此 full_native_allocation_coverage=false。

Canonical calibration 字段使用明确标注的研究接入 fixture，错误上界填为最悲观的 100%，准入阈值只用于检查接口和合法动作流程。它不是拟合得到的可靠性证明，报告始终标记 product_calibration_qualified=false。prediction 向量明确为零参考，不冒充学到的多步预测；实际 action utility 由真实 HCSN budget head 给出。

## 保留的失败与仍待处理的具体边界

第一轮原生尝试走通了正常提交、冷续接、零预算和退出 73，但验证程序预期 pending 在 admission 阶段被拒绝。实际 canonical owner 更早在 enter_cell_step 返回 InferencePending，验证程序因未处理这个正确的提前拒绝而停止。第一轮文件完整保留。随后只修正验证宿主对真实 API 的错误预期，在全新数据库和 journal 目录重新运行，最终通过；没有修改 canonical Rust 实现。

当前已覆盖“provider 结果与完整执行记录都已落盘，但 CellOwner 尚未提交”的窗口。若 provider 已提交而宿主 execution record 尚未落盘，准确的额外成本观察可能不可恢复；正确行为仍是保持 pending，不能补造 receipt 或重新执行。该窗口要由更强的持久化执行监督器或联合事务协议闭合。报告因此明确 all_crash_gaps_closed=false。

Generation 编辑、adopt、rollback 的 provider 证据由父任务另行维护。本轮 CellOwner 验证冻结在 generation 1。Canonical CellOwnerJournal 的 admission definitions 固定，产品级跨 bundle 生命周期迁移、旧 owner 退役和新 owner 接管仍需宿主明确实现。

## 可重复执行入口

在具有经过验证的完整三 crate build cache 的 Pocket4 上，先运行 build_v2.py；再运行 qualify_v2.py --repo ISOLATED_PROVIDER_ROOT --executable NATIVE_EXECUTABLE --out FRESH_OUTPUT_DIRECTORY。验证要求全新输出目录，保留每次配置、stdout/stderr、独立 journal/witness、执行 receipt 和 SQLite 快照。

原仓库格式命令 just fmt --base 143a05e75e0c2bc3bb2b7d23196316dff5968eb0 已执行并通过。这里使用 cargo build/rustc 构建真实库与宿主，再执行集成验证；没有声称全仓 just test 或产品注册门禁通过。

最终可执行文件 SHA256：
3cd58660ba4b67b8ebe1eecc339f242737ddc8f8105d6220c87e41311e6dd961

最终 model identity：
eff7be5e858b450698e57025c81c807c897b940505ae90561d591ce49322b986

Provider SHA256：
6a876e5e0f3e9e6897ad339b842b40bc3fe2a906fc36029852b1e878272ed177

完整源文件、库、原始结果和哈希见 BUILD_RECEIPT.json、DELIVERY_MANIFEST.json 与 qualification/QUALIFICATION.json。

SQLite 审计同时区分初始化与模型事件：三个 scope 各有一个 revision 0 初始化记录；其余 5 个 encode 记录分别为 normal=2、fault=2、zero=1，总 journal 事件数为 8。初始化记录不冒充模型执行次数。
