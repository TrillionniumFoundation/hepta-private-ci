# 三个原始来源的真实 gen4 训练与再次使用：有界资格结果

## 结论和范围

本轮完成实际 A+B 的 gen3 被新 Prepare / ParentUse 消费、原始来源 C 的新 ModelUpdate 驱动第三次真实 fit、gen4 签名发布，以及 gen4 后续使用必须重新取得 A/B/C 各自当前权限的限定接缝。完整原生轮 11/11 通过；新增“真实 ACK 已落盘后撤销 A，再进入独立观察阶段”反例 1/1 通过。Memory 混合旧 origin / 新 Replay 的边界测试 15/15 通过，包含 5 个新增测试和 10 个已有回归。

生产代码针对固定 gen3(A+B) → gen4(A+B+C)。这不是一般递归谱系、任意模型起点、gen5、跨用户独立训练、Evaluation、模型采用、PoUW 或结算的完成证明。所有数值产物和权限观察维持 DENY_ALL。来源描述、摘要 JSON 和历史 ACK 不能发放新使用权。

基准为本地 Stage9 证据提交 4a960166a2db059433eb60dc6aae7bcdfac9ff40；codex-rs tree 为 2594fa38a5625e9fe744d445882c08b92435a6f9，与已发布 #8108 的 e737822e02d69c60ca89247b6f8802160c0d8ee0 相同。旧 Stage9 工作树与它的原始结果不变。本轮开始前先冻结 M1 / H1–H4 合同，再在独立 worktree 实施。

## 真实数据与权限链

1. 复用真实原 A owner / journal 得到 gen2，再由 B 的原 owner / 新 ModelUpdate 得到已经签入 A+B 的 gen3。A 原 Replay 先自然过期并实际拒绝，未延长旧 grant。
2. 两个原 Memory registry 分别签发新的 aggregate Prepare。新目的 cell.head.aggregate-prepare-successor.v1 与 ParentUse 分离，精确绑定来源描述、原 owner、consumer、Artifact CURRENT、prepare intent 与预算。
3. 在原 A/B 的 Current / 元数据和原 C 的 Current / Replay 同时持有时，实际 strict preview 构造不可序列化、不可 Clone 的 PreparedSuccessor；它绑定真实父模型、预览结果和精确新 work。Prepare 本身没有训练权。
4. A/B 分别签发这个新 work 的 ParentUse，C 原 registry 签发 ModelUpdate；实际原 C training journal admit / run 与 strict learner 执行 gen4 fit。只在真实完成后构造私有 successor seed，不能从外部 JSON 生成它。
5. gen4 描述保留完整 A+B 描述、真实 gen3 发布身份和 manifest、C 的实际完整 owner / origin、完成 work、gen4 artifact / binding。固定前驱闭包有三项，核对 baseline、gen2、gen3。三来源 profile 与两来源 profile 分域；原 two-domain 签名语义保持不变。
6. 由真实 Artifact owner 签名发布 gen4，拿到实际 durable ACK，结束这次完整三 owner guard 和各自后验。
7. 第二次完整进入原 A/B/C 的 Current / registry / 元数据 / Replay，再观察实际 ACK 并产生可保存的来源描述。中间 ACK 明确不授予任何新模型使用权。新加入的阶段间撤销反例证明这次进入确实重新检查 A。
8. 后续读取 gen4 作为父模型时，不再使用过期原 Replay，而是从三个原 registry 各自取得 three-source ParentUse。新目的为 cell.head.three-source-parent-use.v1，destination 为 hepta.neuron.three-source-published-cell-parent.v1，绑定完整 origin、来源索引、原 owner、consumer、精确 successor work 和新的 Artifact CURRENT。
9. 丢弃易失 published / shadow 值后，实际关闭并重开原 Artifact owner 与原 C journal / independent witness，再从真实原记录和实际 ACK 恢复模型父读取。三个 Memory owners 保留；未声称完整进程冷恢复。

原始来源权限的限定不变量是：新的 gen4 使用同时满足三个原 registry 的本次专用 lease、三个来源当前策略、三个 owner Current、真实 Artifact 当前状态及精确 work 绑定。把完整来源描述压成摘要或只保留最新 C 都不能替代这些逐源检查。该不变量目前被固定三来源类型和实际反例支持；尚未构成任意 n 的归纳证明。

## 实现边界

| 文件或模块 | 责任 |
|---|---|
| hepta-memory/src/shared_experience_origins_replay.rs | 旧 derived metadata 与一个真正新 Replay 共用边界。全局确定锁顺序、单一预算与 deadline、独立后验、回调结果保留。 |
| cognitive_current_cut_aggregate_preparation.rs / preparation_entry.rs | A/B 的专用 Prepare 与原 registry / Current / metadata 进入。 |
| cell_head_source_authority_preparation.rs | 实际 gen3 原 ACK / 当前 Artifact 恢复与准备父模型读取。 |
| cognitive_current_cut_aggregate_replay*.rs | A/B 继承来源与 C 新 Replay 同时持有；公开入口就启动相同截止时间，不在中层重启计时。 |
| cell_head_source_authority_successor.rs | 私有 PreparedSuccessor、精确新 work、原 journal admit / fit、完成后私有 seed。 |
| cell_head_source_authority_commitment.rs / three.rs | 闭合 TwoDomain / ThreeDomain 类型、完整三来源描述、签名 manifest、真实完成及发布。 |
| cognitive_current_cut_three_source*.rs | 三个原 owner 的新 ParentUse，完整当前授权及独立后验。 |
| cell_head_three_source_authority_consumer.rs | 实际三来源 ACK / 原 journal 恢复与父模型回调；无 C-only 普通产物出口。 |
| tests/cell_head_gen4_source_authority.rs / support/cell_head_gen4_*.rs | 真实 lineage、精确工作、独立撤销、阶段间撤销、完整证据保存。 |

Memory 辅助层最多 16 个总 grants、16 MiB 内容及 30 秒边界；模型层仍固定三来源。实际本轮每次入口预算始终是 10 秒。全局原 owner / canonical regular single-link SQLite 路径和 dev/ino 检查、确定锁顺序、BEGIN IMMEDIATE、每源 Current / metadata / authority 后验和 release 后验均保留。

现有 CellHeadSourceSetModelUpdateLeaseV1 接受宿主提供的 AuthorityVerifier；当前测试传入实际 C 原 registry verifier。它是已有可信宿主装配边界，不能将此测试描述成任意不可信调用方都不能替换同名 registry 的证明。新增三源 ParentUse 从各个实际 Memory owner 取得原 verifier，并绑定完整 recovery owner。

## 全部原生尝试

所有测试通过仓库 just test / nextest。H1、H2、H3、H4 各自生产 check 成功，但 check 不算实际 fit。每次输入合同、源码 freeze、原始 stdout / stderr、实际 DB / journal / witness / ACK / 模型 bytes 均保留；失败与中断不改为 PASS。

| 尝试 | 实际结果 | 解释 |
|---|---|---|
| m1-test-attempt01 | 测试编译失败，0 fit | 新测试两个 i64/u64 时间类型错误；保留原 stderr。 |
| m1-test-attempt02 | 15 passed，308 skipped；测试 2.186 秒，含构建 wall 19.178532042 秒 | Nextest 865695f1-9bb7-44d1-b378-750f37bf6978。仅覆盖选择器内边界测试。 |
| native-test-attempt01 | 1 failed；测试 52.817 秒，含构建 wall 185.199405833 秒 | C 初始 20 秒合同下第三次真实 fit 已成功且真实 gen4 ACK 已落盘，后续 Replay 到期导致后验拒绝。该合同保持失败。 |
| native-test-attempt02 | 2 timeout、2 SIGTERM、7 未运行；无 PASS | 原 Nextest 单测试 60 秒 watchdog 不足覆盖真实过期等待和多重负控。确认问题后只取消本轮自己启动的 job；保存 INTERRUPTION.json 和四条已发生实际 fit 的部分 lineage。 |
| native-test-attempt03 | 9 passed，2 failed，0 skipped；测试 445.259 秒，含构建 wall 462.319346375 秒 | 完整发布+观察放在一次 10 秒入口时，两个实例在总 Current deadline 拒绝。修正了公开入口前置工作未纳入 deadline 的缺陷，并将两阶段改为真实独立完整重入。 |
| native-test-attempt04 | 11 passed，0 skipped；测试 529.044 秒，含构建 wall 550.925674542 秒 | Nextest 53c26295-eced-4cb3-b1cc-e9b80af174e0。7 个 gen4 实例与 4 个 Stage8/9 回归。 |
| native-test-attempt05 | 1 passed，7 skipped；测试 55.880 秒，含构建 wall 68.863845125 秒 | Nextest 9880766d-bb30-472f-a317-e9db9f3d8863。只新增发布/观察间撤销 A；25 个 src 文件与 attempt04 逐项相同。 |
| just fix / just fmt | 均 exit 0；93.487952541 / 1.429394792 秒 wall | 原警告完整保留，不宣称零警告。两个无关既有自动格式化文件已恢复。 |

Native04 与 Native05 合计 12 个不同资格用例，32 次实际 fit 与 44 次 publication requests，0 provider calls。计数来自原回归 summary、8 条 gen4 lineage 的三个实际 journal / candidate 和摘要，包含每条 lineage 重新建立祖先的重复成本。它们不是 32 个独立学习任务，也不是吞吐基准。Native01–03 的已发生工作另外完整保留，不能从失败成本中删除。

新的 C 实例从 attempt02 起以 60 秒初始 Replay window 创建；这是新夹具合同，未续期或修改 attempt01 的原 20 秒 grant。B 新 gen4 夹具以 20 秒初始 window 创建，已有 Stage9 默认 60 秒未变。新增 gen4 test binary 的 Nextest watchdog 为 180 秒且同组只运行一个，只有测试控制范围改变；运行时单入口 10 秒预算未扩大。

## 正负控结果

| 控制 | 真实结果 |
|---|---|
| A/B 的专用新 Prepare 与精确 ParentUse + C 原 ModelUpdate | 实际新 gen4 fit 成功；696 字节 payload SHA256 为 48e3a99700804b5be7a579ead7353866bf663dee277acfe1718e2f8e9b422368。 |
| 两个独立 prepared 值绑定同一 work | 第一个实际 fit；第二个原 journal 返回 AttemptAlreadyAdmitted，learner receipt 为 None；journal 和 independent witness bytes 不变。 |
| Prepare 与 ParentUse 互相冒充、旧 work、改 prepare bound / work | 在实际边界拒绝，没有对应 fit 进入。 |
| 原 A、B、C Replay 全部自然过期后重新使用 gen4 | 旧 Replay 各自实际拒绝；只有三个原 registry 的新专用 ParentUse 与新 CURRENT 才进入。没有旧 Replay 续期。 |
| 缺少 A/B/C 中任一授权、错 work / CURRENT / consumer、替换实际原 owner、来源删减/换序、错 purpose | 实际 typed 原 owner 边界拒绝；原始错误和 callback_entered 分开记录。 |
| 只用 C 普通读取实际三来源 tagged ACK | original publication manifest or payload 拒绝，不能降格为 C-only 产物。 |
| 缺实际 child ACK、缺 gen3 前驱 manifest | 恢复拒绝；源描述本身不能补齐原始记录。 |
| 回调内分别撤销 A、B、C 的新 ParentUse lease | 已进入回调结果分别保留 71 / 72 / 73；被撤销来源的后验独立失败，其余后验分别记录。 |
| 在干净实例中独立撤销 A / B / C 来源策略 | derived origin policy revoked or changed；模型回调之前拒绝，其他 Current 保持不变。 |
| 来源合法时独立撤销 gen1 或 gen3 Artifact dataset | 来源元数据入口可进入；实际 Artifact 当前性拒绝父模型回调。 |
| 已有真实 gen4 durable ACK，阶段间撤销 A | 第二次完整 observation callback 未进入，原 Memory 拒绝；C-only actual ACK recovery 也拒绝，没有生成 origin 或新 gen4 使用权。 |

正例 95.736 秒与全旧 Replay 过期用例 106.838 秒包含祖先重建、明确等待、重复使用负控和耐久证据记录，不能当成线上一次模型更新的 SLA。

## 时间证据与未解决的性能问题

正例 attempt04 的以下记录来自实际 API 周边单调时钟。阶段包含嵌套协议和夹具证据写入，不含该阶段记录文件自身的写入；阶段内没有人为过期等待。嵌套时间不能与外层相加。

| 阶段 | 单调耗时（秒） | 该阶段结束的原 clock Unix 毫秒 |
|---|---:|---:|
| C 原 owner / 初始 Replay 创建 | 0.585914584 | 1796639540521 |
| 三 owner strict preview | 2.849388208 | 1796639543378 |
| C ModelUpdate 签发 | 0.047873125 | 1796639547246 |
| 真实 fit 入口至全部后验 | 6.404414459 | 1796639553767 |
| 其中 learner attempt（fit + retention） | 0.000466125 | 独立原生 receipt，无额外 wall 时间声明 |
| 完成 journal 读回 | 4.349104791 | 1796639561667 |
| 签名 publication proposal | 0.016056041 | 1796639561741 |
| 第一次发布入口至后验 | 5.201690958 | 1796639566983 |
| 其中真实 publish call，产生 ACK | 3.976795208 | 1796639566667 |
| 第二次完整进入并观察 ACK 至后验 | 8.377291208 | 1796639575389 |
| 其中 observe_origin | 7.239621916 | 1796639575133 |

人为等待另列：正例等待原 A Replay 到期的实际 sleep 为 11.932291875 秒。全过期用例 A / B / C 的实际 sleep 分别为 12.511251916 / 4.813583132 / 20.382678125 秒。B/C 等待循环还调用了实际 clock，随后检查旧 Replay 确实拒绝；该测试控制部分也不能算为线上更新开销。没有用“测试总时间减 sleep”伪造纯授权成本。

attempt01 原 C 20 秒失败已保存 TIMING_AND_ACK_DIAGNOSIS.json：ModelUpdate 原 registry 签发为 1796638311560 毫秒；原生 learner 为 468667 纳秒；真实 acknowledged checkpoint stage=4 的 owner 秒时间为 1796638323。最后 Replay 后验在原到期后失败。部分时间取自原文件 mtime，是事后诊断点，不是 API 单调计时；不能与 attempt04 的直接阶段计时混用。

目前尚未将数秒区间分摊为 crypto、原 clock、磁盘同步、协议重复读取及夹具记录。下一轮在独立源码身份下做实际采样或无语义变化的子区间测量，不延长 deadline、不去除原 owner 检查、不删除 fsync / witness / journal 耐久性以获得表面提速。

## 源码整理与证据完整性

全部预定测试完成后执行 scoped just fix 与 just fmt，此后没有重跑测试。36 个冻结 pre-style Rust 文件用同一仓库 rustfmt 参数转换后，逐字节等于最终交付源码；5 个非 Rust 文件原样保持。每项 tested / final SHA256 位于 style-review01/RESULT.json。这是源码变换审查，不是另一次测试声明。新生产模块均小于 500 行；已有较长 facade 文件只接入私有模块和显式 exports。

所有 review slices 是同一耦合栈，只有完整组合经过上述资格。各中间提交用于审阅，不声明各自独立可运行、可合并或已通过测试。完整封包保存合同版本、每轮源码、原始错误、超时与中断、实际人工 DB / journal / witness / ACK / signed CURRENT / candidate、最终源码和 SHA256 manifest。依赖 cache 与可重建大型测试二进制不纳入；原命令、Nextest 身份、源码 tree 和参数完整保留。测试私钥在内存生成，不读取或保存用户凭证。

## 仍然开放的 blocker

- 任意递归深度、gen5 再次加入新来源、来源合并/去重、一般 DAG 与非固定 baseline 的可审定义和证明。
- 原 Memory owners 全部关闭后的完整进程冷恢复、崩溃与网络分区、跨主机长期持有及撤销传播。
- 独立 Evaluation-purpose 从首次实际模型/特征读取开始的完整授权，与 Chain 留出标签原 owner、预承诺 clustered usefulness ledger 的真实接线。
- 原授权/恢复/发布路径的实际成本分解、同等耐久语义下的扩展性。
- 真实独立用户、不同教师轨迹、新任务分布、路由组合、学习质量/遗忘/迁移、与最强单模型和 ensemble 的公平比较。
- 生产 adoption / routing、公开 Proof-of-Useful-Work 与经济结算。

当前测试仍从精确 hash 约束的 14 inputs / 2 actions 人工 baseline 开始，C 使用与 B 同一人工数值家族；这不是 CellHead 推理类型的宽度上限，也不是独立统计学习增益。宿主可信装配、固定三来源和保留 Memory owners 的边界必须随交付保留。
