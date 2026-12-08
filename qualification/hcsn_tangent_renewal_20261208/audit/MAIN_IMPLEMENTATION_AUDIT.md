# HCSN 主线实现、实验与计算入口审计

审计主线：`494689d10dde0883f9140b9ed6c42f1c97833fac`。本文件是主线专题审计；其他研究分支由父任务单独核对，不能将主线缺少某文件解释成全仓历史不存在该研究。

## 1. 已有具体实现

| 路径与符号 | 实际行为 | 当前范围 |
|---|---|---|
| `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs:60–217`, `HcsnPenPhaseV1` | 10,664-byte 冻结模型；1025×2 金融值表插值；Call/Put增益；解析首达与reset；phase readout | 8个二维坐标点，24个cell，10类；每次predict从零初始状态开始 |
| 同文件174–194 | `signal=g_put*table_put-g_call*table_call`; `drive=.15+1.7 sigmoid(signal)`；阈值0.5、dt=.2；解析求hit后剩余时间 | 阈值固定；在线ODE不是He–Xiong GBM债务/权益PDE；表来源与状态方程的角色不同 |
| `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs:470–488` | 实际actor处理LoadPenPhase/PredictPenPhase | 已有真实daemon数值调用路径，不能说只存在独立研究脚本 |
| `shared_terminal_pen_runtime.rs:59–101`，`hcsn_pen_model.rs:160–267` | Replay来源、注册artifact、实时撤回/过期状态验证；缓存和取消；调用24-cell模型 | 不提供动态边界训练、任意长度持久HCSN状态或多模态训练循环 |
| `codex-rs/hepta-neuron/src/continuous_time.rs` | 显式时间区间规划、dt换算、子步数量、时钟/状态身份 | 文件首行明确非数值kernel；生产源码检索没有其planner的外部执行caller |
| `codex-rs/hepta-neuron/src/runtime.rs:328–426` | `model.execute`后仍构造SparseTick并提交SparseJournal | 旧Q24稀疏机制；不是新HCSN流求解器 |
| `multimodal_stem.rs:1–7,124–174` | 每模态有界Q24仿射投影、缺失模态mask、digest绑定 | 不是原始文字/声音/图像/视频的已训练全模态encoder |
| `shared_encoder.rs:143–150` | host提供SharedEncoderDriver；一次forward的不可变输出共享给所有cells | 具备正确接口位置，但接口自身不等于一个模型或训练收益 |
| `hcsn_shadow_readout.rs:247–371` | 7个冻结physical特征到标量的线性头；精确artifact/graph绑定 | 只读head，不生成特征、不训练、也不adopt候选 |

### 主线PenPhase的等价性质

设电压为v、滤波脉冲为z。在不发生hit时，`v'=d-v`, `z'=-z`；hit将`v=.5`重置为0，同时z增加1。因此`q=z+2v`的跳变恰好为0，且在两侧均满足`q'=2d-q`。输出是`q+.2 bump(2v)`。具体bump为`exp(4−1/[phase(1−phase)])`，实现对分母设1e−7下限；理想实数形式在phase端点平坦，所以不能仅因内部存在硬if就断言消息不可微。但训练仍须处理解析事件时刻的导数，frozen Rust入口未提供梯度接口。去掉bump后，整个消息严格等价于普通一阶线性滤波作用于非线性drive；phase机制的额外贡献必须由有/无bump、相同drive和相同预算消融来测量。此独立推导与研究分支e94的PROTOCOL.md所述性质一致，不构成本轮新发现的原创主张。

`e94e29626db3bf8acedb68d4da7fcfeb9053bb7b`分支的TABLE_REGENERATION.json已报告原表逐bit重生相同，boundary=67.44151539060368。主线表不能说没有解析来源。该分支SOURCE_MODEL_MAPPING.md和MULTIMODAL_PRIOR_AUDIT.md引用的`runtime/PHASE_ALGEBRA_AND_INTEGRATION.md`在所读e94树中缺失，实际等价说明在PROTOCOL.md；属于可修正的文档链接问题。

## 2. 独立复算冻结实验

对主线`tests/fixtures/hcsn-readout-artifact.json`和48条`hcsn-readout-rows.json`的IEEE754原字节解码，独立用NumPy重算：

| 指标 | 本轮复算 |
|---|---:|
| frozen head MSE | 0.043619512098774745 |
| baseline MSE | 0.026641954926823152 |
| MSE比值 | 1.6372489263112808 |
| 与冻结Torch输出最大绝对偏差 | 1.1102230246251565e-16 |

这是“算子/迁移数值正确”与“端到端任务收益”并不等价的直接实例。主线测试`tests/hcsn_shadow_readout.rs:47–81`也保留了这些不利指标。本轮没有把held-out数据用于拟合，也没有据此筛选模型。

PenPhase完整模型hash独立确认`2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`；大小10664字节；readout最大绝对权重19673.232421875。较大读出系数解释了为何需严格关注FP32累加顺序、类平局和设备差异，但不单凭大系数判为错误。fixture文档报告全量原始3498条中scalar对CPU Torch最大logit差0.009765625，row1313为class tie；主线仅保留8条回归样本。8条迁移测试不是完整分类质量复现实验。

head contract引用的12个Python生成/训练源码路径未在main保留，原研究分支另有来源恢复；主线复现必须显式取固定研究提交，不能仅凭图中hash假设工作树已经含全部训练代码。

## 3. WSP现存能力与最值得补的工程

`qualification/wsp_hcsn_phase_repair_20261201`实际与PenPhase reader同包名，主要增加冻结encoder特征导出；它不是完整自主checkpoint编辑器。`wsp_reset_resolvent_20261201/physical.rs`实现受限10态reset组件与QVI根求解；`wsp_boundary_transport_20261201`实现边界切换的旧坐标pullback和一次切换成本；`wsp_exact_policy_guard_20261202`实现明确提供的有限非负权DAG上的精确policy improvement。它们有具体数学作用，但保证只在各自显式模型和数据范围内，不能等同全网络NDU改进或真实任务非退化。

`plasticity/temporal_credit.rs`、`real_time_credit.rs`已经区分动作时刻、反馈可见时刻、冻结评估和局部调制量；输出的是候选统计量，不能把NDU的Z或eligibility直接当完整权重梯度。

最小高价值工程增量应沿现有owner/模型接口落地：

1. 对真实可训练HCSN kernel补充完整状态及线性化接口，包括boundary、reset、年龄/不应期、内容写入和观测law，不再只暴露最终分类logits。
2. 把其版本化状态接入已有时钟规划、artifact/runtime identity、journal及恢复链。不能将旧SparseJournal的Q24状态解释为新流的checkpoint。
3. 将原来按16方向逐一正负重放的Jacobian构造改为同一状态轨迹的批量forward JVP，严格验证和原reverse/finite difference一致；仍需把矩阵求解、feature重算、数据取得与验证成本计入总训练时间。
4. 原48行readout失败提示，局部更精确导数或更小拟合误差必须继续通过固定held-out和retention目标验证，不能只闭合数值误差就升级任务收益结论。

## 4. 本轮计算入口的可公开结论

真实 HeptaRuntime 连接、官方资源评估与任务准备均已使用。Kaggle 提交被 provider 以 HTTP 400 / INVALID_ARGUMENT 拒绝，未取得成功科学执行回执；后续只读对账保留了不确定性。Colab 初期第一次选到一个既有且非本轮拥有的 assignment，它在绑定前消失；第二次在分配前返回 EXISTING_RUNTIME_INVENTORY_REQUIRED。正式配对分类任务在云端的提交和执行数均为 0。

随后继续检查，实时 inventory/eligibility 恢复。原 provisioning 身份的只读对账确认无已存 record 后，同一身份成功完成一次标准 CPU allocation 与一次本轮拥有的 kernel bind。预先冻结并提交云数学协议后，四个 unchanged 数学/独立区间程序全部完成；通过官方接口取回原 artifact，并独立核验 26,295 bytes、SHA256 `65c3d2ed46e26ad48becc84198b67055ed7aec5eb08a03d9f4149c9b907febf9`、输入和各输出 hash。科学 wrapper 用时 4.063725323 秒，未包括分配、绑定和取回开销。因此 Colab CPU 实际执行与回收链已验证；原 Kaggle 失败、初期 Colab 失败和本地配对结果仍分别保留。当前拥有的研究 runtime 后续按同一受管身份管理，不能沿用初期“无本轮 runtime”的状态。

相同封存包随后在当前 Linux CPU 环境执行：第一次在拟合保存时发生 ENOSPC，尚未封存或读取测试标签；失败记录保留。存储检查后，在新目录用未改变的数据、算法、预算和验收规则重跑，完整 study 用时约 218.673 秒。该时间包含三 parent、四算法、两预算的整个比较，不是单一算法训练时间。

运行账号、宿主路径、任务标识和完整原始回执另行私下保存；本公开文件只保留研究结论所需的错误类别与执行范围。未把准备完成、资源就绪、提交或对账当成云训练成功。

## 5. 证据解释

根 docs/STATUS.md 的旧静态基线不能否认当前源代码中已存在的 PenPhase 实现；反过来，文档条目关闭也不能代替训练、动态边界与任务收益。主线源码审计不声称本轮运行了完整 Rust 测试套件。新增 Python 数值研究的具体复算记录另列。
