# MIB1 嵌套参数盒重绑定：固定有限验收 V1R1

状态：SOURCE_ONLY；这是冻结准备，不是执行批准或实际资格结果。候选 rebind.py 保持原 9,510 B / b2120304ab6b821eaf72c2d1b3dc1a305d499a0354ad9782d5bb0ad128576b3d；原 MIB1 的 4,387 B / 20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5 也不改。

## 1. 相对原验收设计的明确修订

原 7,700 B PROPOSED_ACCEPTANCE_PLAN_V1_ZH.md 保留在 history，另附全文 diff。修订只落本专用资格输入与观察器，未改候选。

1. P00–P07 的八个原数学输入保持。新增 P08：合法 65,536 字节 "+-" 重复历史，p 恰为 1/2，旧 h 全域、新 h 为 1/2，游标 65,536，状态为精确半概率。由对称转移保持均匀、等似然观测不改变后验的归纳证明直接构造，不重放这条长轨迹。
2. R11/R12 明确使用 P05 的旧 h=[4096,61440]。新 h 分别 [0,40960] 与 [24576,62000]；两者在合法 h 域内、非嵌套，预期 BOX_NOT_NESTED，不混作 BOX_DOMAIN。
3. K00 是独立计数的第二次重绑定：使用实际 P01 replacement，参数再收窄到 (50000,55000,6000,7000)，代数从 8 增到 9。R40 是实际 K00 replacement 对较早 P01 replacement 的 stale 检查；不隐藏在其他记录里。
4. S00 单列为语义反例：合法格式、伪造全模型包含声明时仍能产生条件提案，但各真实性/覆盖/提交标志必须全部 false。该条不是包含正例。
5. 每个构造器、三个验证器、重绑定入口、原 MIB1 codec、构造、step、ratio、decision、choose 都有预先静态展开的调用账。运行时拟通过代码对象 identity 的 sys.setprofile 观察，绝不替换候选函数。
6. 拒绝可发生在构造阶段。不得把 52 个值记录写成 52 次重绑定入口调用。

## 2. 固定正例与解析前提

Q=65536，M=1073741824。以下参数为整数 Q16 端点；区间为整数 Q30 端点。完整字节/代数及引用字符串见 QUALIFICATION_INPUTS_V1.json。

| ID | 旧盒 (pL,pU,hL,hU) | 已消费声明前缀 | 旧区间 | 新盒 | 旧代数 |
|---|---|---|---|---|---:|
| P00 | (1,65535,0,65536) | 空 | (M/2,M/2) | (49152,57344,4096,8192) | 0 |
| P01 | (16384,57344,0,65536) | + | (M/4,7M/8) | (49152,57344,4096,8192) | 7 |
| P02 | 同 P01 | + | 同 P01 | 同旧盒 | 7 |
| P03 | (8192,57344,0,65536) | +-+ | (0,M) | (16384,49152,16384,49152) | 2 |
| P04 | 同 P01 | + | 同 P01 | (49152,49152,4096,4096) | 7 |
| P05 | (16384,57344,4096,61440) | 空 | (M/2,M/2) | (32768,49152,24576,40960) | 12 |
| P06 | (1,65535,0,65536) | +-+-+- | (0,M) | (1,65535,1,65535) | 2^64−2 |
| P07 | (32768,32768,0,65536) | ++-- | (M/2,M/2) | (32768,32768,32768,32768) | 5 |
| P08 | 同 P07 | "+-" 重复 32768 次 | (M/2,M/2) | 同 P07 新盒 | 9 |

P00/P05 是 uniform X0；P01/P02/P04 的第一次正观察后 q=p，对每个旧 h 都成立；P03/P06 直接取全概率支持；P07/P08 用 p=1/2 的解析归纳。这些是作者构造的功能前提，不能认证某真实消费者曾消费这段历史，也没有外部标签 D。

K00 的旧状态来自真实 P01 提案，因此在同一功能前提内用子集关系继承包含。参数收窄不改变当前区间，不声称立即变窄。P02 应保持完整 32B 状态相同但 sidecar generation 增一。P06 正好到 u64 最大代数；R29 对原最大代数应拒绝。

S00 取 p=3/4,h=0、前缀 "+"、旧区间 [0,0]。独立两状态参考得到 q=3/4，明确不在旧区间；格式与引用文本仍可通过，所以它只能说明接口不认证外部命题。S00 不进入后继 step。

## 3. 固定拒绝及首次发生阶段

| 记录 | 首次阶段 | 精确拒绝码 |
|---|---|---|
| R00–R02 | entry | BOX_FORMAT |
| R03–R08 | entry | BOX_DOMAIN |
| R09–R12 | entry | BOX_NOT_NESTED |
| R13–R18 | entry | STALE_OR_DIFFERENT_SNAPSHOT |
| R19 | construct_current | CURSOR_HISTORY_MISMATCH |
| R20 | construct_history | HISTORY_ENCODING |
| R21 | construct_history | HISTORY_BOUND |
| R22 | construct_history | MODEL_CONTRACT |
| R23 | construct_history | INITIAL_LAW |
| R24 | construct_history | CONDITIONING_BASIS |
| R25–R27 | construct_current | MIB1_FORMAT |
| R28 | construct_current | GENERATION_RANGE |
| R29 | entry | GENERATION_EXHAUSTED |
| R30 | entry | PREMISES_TYPE |
| R31 | construct_premises | INCLUSION_SCOPE |
| R32–R33 | construct_premises | CALIBRATION_ROLE |
| R34 | construct_premises | INDEPENDENCE_SCOPE |
| R35–R38 | construct_premises | REFERENCE_FORMAT |
| R39 | construct_current | MIB1_FORMAT |
| R40 | entry | STALE_OR_DIFFERENT_SNAPSHOT |

R13–R18 分别改变旧参数、区间、同长历史、stream、初态实例和代数。R25–R27 分别是 bytearray、31 字节、错误 magic；R39 是 cursor=0 却不是半概率。R35–R38 分别空串、空格、513 字符、非 ASCII。R30 的 declared counts 字典不等于显式外部前提类型。R32 同轨标签及 R33 无标签 Y 均不能作为当前合同的 external-X 锚。构造器拒绝共 19 条，入口拒绝共 22 条。

## 4. 四条有限后继

每条 suffix 长四。每步对同一原区间起步的旧盒分支、新盒分支各调用一次原 MIB1.step；共 16 个比较记录、32 次 step。不重新运行原 116 行参数盒资格或任何旧面板。

| Track | 起始提案 | suffix | 固定真实 p | 固定真实 h |
|---|---|---|---|---|
| C00 | P00 | +-++ | 4/5 | 1/10 |
| C01 | P01 | --++ | 4/5 | 1/10 |
| C02 | P03 | +-+- | 2/5 | 3/5 |
| C03 | P05 | ++-- | 2/3 | 3/5 |

这里 p 和 h 均不在 Q16 网格上，并位于对应新盒。参考从输入 uniform X0 用两状态未归一化质量递推：先乘对称转移矩阵，再分别乘观测似然，最后正规化。它不导入候选，不复用四角/ratio/codec，也不从候选后验作为真实 q 的起点。

真实质量更新次数固定为：4 条原短前缀合计 4 次，加 16 个未来观察，再加 S00 一次，合计 21 次。P08 为 0 次质量递推、0 次候选 step。每个未来记录核对 q 同时落入新/旧区间，新分支区间包含于旧分支区间，游标各增一、参数不变、独立字节布局往返。每步对 baseline -1,+1 各核条件 0–1 风险差，共 32 项。风险前提仍限同信息集（或允许的独立随机化）与独立 D；这些有限值不是未知生成律的覆盖证据。

## 5. 完整调用账

固定共 52 个值记录：9 个解析前提正例、1 个实际链式正例、1 个非覆盖语义反例、41 个拒绝。另 16 个后继记录，两个原始 JSONL 均应恰好 68 行。

| 观察的 Python 调用入口 | 预期次数 |
|---|---:|
| ConsumedHistoryDeclarationV1.__init__ | 53 |
| validate_history | 181 |
| DeclaredMIB1SnapshotV1.__init__ | 62 |
| validate_snapshot | 128 |
| UnverifiedExternalPremisesV1.__init__ | 38 |
| validate_premises | 64 |
| SourceOnlyConditionalRebindProposalV1.__init__ | 11 |
| propose_nested_rebind_source_only_v1 | 33 |
| RebindRejected.__init__ | 41 |
| MIB1.loads | 135 |
| MIB1.__init__ / __post_init__ | 175 / 175 |
| MIB1.dumps | 43 |
| MIB1.initial | 0 |
| MIB1.step | 32 |
| ratio_bounds | 64 |
| decision | 48 |
| choose_or_keep | 32 |

EXACT_CALL_LEDGER_V1.json 按全部 68 行给每项分量；calls 是观察的具体候选代码对象，不包含 JSON/stdlib/Fraction 构造。四个原 MIB1 ValueError（R25–27/R39）在 validate_snapshot 内包为 RebindRejected，不能误称发生了额外重绑定入口。decision 的 48 次包含 16 个显式 decision 和 32 个 choose 内部 decision；43 dumps 是 11 个提案加 32 个后继分支。135 loads 中包含 8 个后继初始加载。175 个 MIB1 构造已包含合法 loads、11 个重新参数化状态以及 32 个 step，且 R39 的构造计为实际失败调用。

P08 不做 65,536 次滤波。长历史验证仍真实扫描原候选历史字节：在该正例中 validate_history 共五次。R21 超长 prefix 在长度门拒绝，不继续逐观察过滤。

## 6. 封存次序与失败规则

输入与解释器全文 pin → create-only INTENT 和 INPUT_SEAL → 唯一候选模块导入 → 52 个值记录及 16 个 step 比较逐条保留 → 全候选原 JSONL 与 CANDIDATE_SEAL → 读回封存字节 → 唯一独立参考导入 → 68 个只读核对记录 → 全输入后核 → child/result/final → parent 全原件、计数、生命周期和实际 exit 门。

profile 在参考期间仍开启；计数必须与候选封存时完全相同，作为“参考 0 候选调用”的实际门。参考独立解码 32B，用 int.from_bytes/to_bytes；不调用原 loads/dumps。profile 只观察，不替换函数、不更改类。原始返回里的 SOURCE_ONLY 状态与未认证标志不得改成“普通 consumer 准入”。

第一条意外值/异常/计数差必须保留；停止后续候选与参考。不自动修改输入、预算或重复运行。所有输出 exclusive create；命名空间已存在即拒绝。存在部分输出不能重新命名伪装首次成功。

## 7. 原资源与范围保持

沿用已审原监督器及 caf326e… owned helper。一个共享逻辑 CPU；child 512 MiB RLIMIT_AS、CPU 30/35 秒、正常工作 42 秒、child wall 45 秒；parent fork 前 CPU 10/35、fork 后 10/12、AS 128 MiB、wall 60 秒，必要 owned 清理 2+5 秒；外层工具观察 90 秒。这里是每进程 AS，不称合计 cgroup 额度。

单文件 1 MiB；候选 JSONL 256 KiB、参考 JSONL 1 MiB；child 总 2 MiB、收集原件 3 MiB、最终输出 4 MiB、准备加输出 5 MiB。精确 Fraction 整数门缩到 4,096 bit。全部是提前限额，不是已知实测时间/空间。

最长真实参考轨迹只有七步。固定 p/h 分母分别最多 5/10，各轨迹的未约分共同分母至多 2*50^7 < 2^41，可粗包络质量；临时分数运算仍有宽裕的 4,096 bit 门。没有长历史数值重放、网络、H、模型、Owner 或外部标签获取。候选原 ratio 最多 64*30=1,920 轮位除法；端点等号可提前返回，不把该上界误报实际项数。

新结果即使全部通过，也仅说明这个固定接口与作者构造前提的有限功能行为。真实标签/采样/D 独立性、新盒覆盖、旧全模型包含、真正消费者历史与原子提交仍是外部义务；当前没有普通 consumer 接线，没有参数校准或任务收益结论。

