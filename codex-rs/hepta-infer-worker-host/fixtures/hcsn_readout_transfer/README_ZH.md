# HCSN 读出头后继：完整状态转移与原 owner fence

本增量提供显式选择后的库级状态转移，解决 `with_readout` 只生成不可变候选、旧 checkpoint 无法直接在新 config 下继续的问题。宿主仍负责候选选择、校准接纳、模型 artifact、RunStart、原时钟 epoch、运行目录和能力许可；这里没有自动部署或 Agentd 路由切换。

## 数值与身份

支持封闭的两个类型：`HcsnLeasedConfigV1` 和 `HcsnProjectedNumeric32KernelV1`。后者沿用真实 registered numeric32 → Q24 affine provider → 本地 leased HCSN 的双模型路径。数值 core、宽度、层数、15 模式归一化谱、输入 profile/编码、状态 schema、候选端口、资源限额必须不变；readout 必须变化，generation 严格加一。Projected 类型还比较完整 affine 对象，包括两个注册 profile 和全部矩阵/偏置。

新旧定义属于同一 agent/cell/principal，后继使用不同 run identity；后继 writer epoch 为当前源 epoch 加一，source frontier 保持实际源当前值。源和目标完整语义定义、源 journal header/anchor、源操作/request、当前 revision/epoch、完整源 checkpoint、目标定义/table 均进入 genesis 的身份。目标 calibration 必须覆盖下一数值序号，但校准数据的科学有效性仍由外部选择者承担。

转移本身不执行数值事件。完整 F64 状态 b/a/q、receipt 状态、cursor、物理时间累积值、数值 sequence、权威 u64 monotonic/origin 均逐位保留。新 checkpoint 明确绑定新 config/scope/body 及完整 genesis。数值 predecessor 保持原值；跨代父边由独立 genesis/fence 记录承担，因此 sequence=1 的合法零 predecessor 无需伪造一条历史事件。下一事件从派生 checkpoint 正常推进。旧 checkpoint 字节在新 config 下仍被拒绝，接口不接受任意调用者提供的数值状态。

两类时间沿用原语义：每个事件更新 renewal，实际微秒差驱动 memory。相同 monotonic 时间允许事件继续、物理 elapsed 为零；时间回退被拒绝。累积 `physical_time` 是 F64，不是整个长期历史的精确微秒换算证明。未来数值一致要求原有相同算术环境，不能据此宣称 F64 严格收缩或任意平台等价。

## owner 路径

1. `prepare_readout_genesis` 从实际 source journal 读取当前已提交且经 witness 核实的 checkpoint，拒绝 pending 或已被新操作取代的源。返回只读 `CellHcsnReadoutPlanV1`；它不能打开目标。
2. 宿主明确提交 `CellHcsnReadoutFenceRequestV1` 和预期 genesis 身份。`fence_readout_genesis` 重新核实实际源，使用既有 parent-fence record、journal 锁、独立 witness 和容量预留。成功后才产生私有字段的 `CellHcsnReadoutGenesisV1`。
3. `open_with_readout_genesis` 在宿主选择的原目标 journal/witness 中写入唯一首帧，安装完整派生 checkpoint。新的 `CellHcsnReadoutReceiptV1` 是状态转移 receipt，不是 inference、decision、校准或权限 receipt。
4. 后继的新输入仍经原 registered event、opaque preparation、Assigned control、Unix FinalUse、sole worker claim、双 WAL、Cell decide/commit 路径。源 partition 的原 fence 在 cold replay 后继续阻止新输入及已准备但未 admit 的旧 token。

新 genesis payload 使用独立 `0x07 + HPTAHG01` 域。原 CJ03、HLSC0001 和 Temporal split 的序列化字节不变；共享内部 receipt 新增明确 variant。旧 Temporal 三项回归只验证这些共享 hook，没有重新运行原 provider 九项。

`GenesisV1` 可克隆，不是全局一次性授权。宿主必须把目标 scope 固定到原 journal/witness，不能用同一材料反复打开不同 fresh 文件并宣称唯一 owner。原 source fence 持久且不自动回滚；目标写入或恢复失败后须保留原 source/target 文件、witness、所选定义和同一转移身份。冷恢复从实际已 fenced 的源重建同一材料，再打开原目标文件。这里没有丢失原 source 历史后的无依据恢复，也没有新的公共 checkpoint setter。

## 本轮资格范围

首次执行前的协议是同目录 `RUST_PROTOCOL.json`。新增三项 worker-host 测试预计执行八次真实 affine/FinalUse 调用；源和目标均使用 W=4、L=1 的实际 projected HCSN。测试中的 readout 是明确的手工候选，独立 issuer 使用测试密钥和校准 fixture，不是生产发行方或学习质量证据。

完整状态、数值序号、双时钟与 receipt 均采用精确相等断言。覆盖非零物理时间的源、零 elapsed 的后继首事件、后继正 elapsed、cold source fence/target 恢复、完成事件不联系 issuer 的 retry；另覆盖十一类不兼容目标、stale source/expected identity、pending 源、旧字节直解新 config、旧源 token、资源容量不足、acknowledged genesis 丢失及时间回退。失败分支比较实际 owner snapshot 和所有 fixture regular-file 字节，不只检查 error 名称。

“cold”在本轮指关闭并重开真实文件 owner，未增加新进程验证。W64 全规模资格、真实宿主 artifact/校准采纳、生产路由切换和服务部署仍未完成。直接 leased 类型的 trait 支持不等于新增了真实外部 provider。

日志只打印真实 provider 记录的 latency/RSS/queue age：latency 包含当前 affine/向量分配及 RSS 采样，RSS 是进程当时值。没有填报未知的本地 HCSN、fence、重放或整条请求总成本。全模型其余部分仍为 Rust/F64；本增量未动态加载 HIA ELF，不是整个模型 HIA，也不是 RSI 已实现的证据。

本文件冻结时尚未运行本轮测试。实测结果、首败和规范化分别保留，不能以这里的预期代替执行证据。
