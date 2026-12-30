# Native QVI v1.2.1 的独立保存数据审计

## 结论与适用范围

本次原封不动执行已审阅的独立保存数据核验器，实际结果为 **16,707 行检查、0 行失败，1,754,704 次标量比较**。其中 **1,965 行明确标为 receipt-only**；其余 14,742 行为字节身份、布局、有限性、保存向量之间的算术关系等检查，不应称作 14,742 次独立科学实验。4,664 行是直接数值比较。

审计结论是 `SAVED_ARITHMETIC_PASSED_WITH_LIMITED_SCOPE`。这闭合了已实际运行的六个固定基点、196 条固定方向曲线的保存数据独立核验；没有将一点的方向二阶导数提升为整段 Hessian 上界，没有新增全局 NDU、神经 encoder 或联合 output portfolio law 的资格。

原资格菜单由 Root 经正常 Colab 执行并收集。本子任务仅对已保存数据运行 Python 核验器，候选 import、候选重放、forward、JVP、second jet、训练、采样、新求根、求逆、provider 操作、普通 Git ref 写入均为 0。

## 已实际执行的唯一保存审计

- 配置 host：`rog`。
- 唯一实际 job：`1a2c84d5182-49c7-26549`。
- 稳定键：`ndu-native-second-jet-saved-audit-282018-v1`。
- request digest：`a6f8c7f3c7afc998de7f2c14c65afb62a48f0e3c8cd3ec49acd6be59cdd37416`。
- 实际可执行文件：`/usr/bin/python3`，参数 `-B -c` 后为完整保存数据封装；其中仅有一个子进程调用原审计器。
- 资源约束：外层 120 秒、CPUQuota 100%、MemoryMax 1,073,741,824 字节，内层审计 timeout 105 秒，H 并发不超过 1。
- 实际终态：succeeded、exit code 0、timed_out false、output_complete true、output_durable true。
- 外层 stdout 192 字节、stderr 0 字节均完整收回；审计器 stdout 221 字节、stderr 0 字节均完整收回。
- 原有 5 个审计 Python 模块与 3 个辅助文件在 ROG 上全文读回，与运行前已审不可变包逐字相等。
- 封装校验 53 个源/输入文件的前后身份；两份完整快照逐字相等。比较字节、SHA256、device、inode、mode、nlink、size、mtime_ns；读操作可能影响 atime，未作 atime 不变声明。
- 归档映射在新目录采用 create-only 字节复制、fsync、全文回读；未使用 hardlink 或 symlink，原件不改。

第一次提交使用相对 executable `python3`，工具明确返回预启动 `INVALID_ARGUMENT`（必须使用绝对路径），没有 job ID、没有进程和审计执行。随后仅修正为 `/usr/bin/python3`，保持稳定键、源、输入和资源限制不变，获得上述唯一实际 job。失败回执完整保留在公共观察记录中，没有掩盖为一次成功启动。

## 固定身份

| 对象 | 字节数 | SHA256 或不可变 Git blob |
|---|---:|---|
| 已审保存核验器完整原包 | 53,316 | blob `a4f4c05f2e39d00aaa85e9b324a8636bcd3ef09a`；SHA256 `13fe41e423564abad5f3a2cb8b006f89b8333201f145040a2f95b91589606aeb` |
| 保存数据封装源码 | 10,057 | blob `535c086f1a63633fdb5417601e314c0c82788eaa`；SHA256 `4bc5643330b331204653b65bed41bdd579423e9b5781ac40cf1de0e6454f9c1d` |
| Native v1.2.1 source manifest | 8,642 | `31fbfd0edc0b14462ea7d91a2e46b254ea3b0b1f3b6ed6120d2fe775e0bb31bc` |
| 正常收回 ARCHIVE_PARTS.json | 1,179 | `f5e5e8cc68935f14342c5291cb77f1e6578a7e30d224b10f158a775c9e9f3a3a` |
| 4 个 transport 分片拼成的逻辑科学 ZIP | 8,355,038 | `965bcb413528eddb47699a7f5fc46b278f355bacfa2013bb867ee6bdeadfd8c1` |
| 原生生产前向 hcsn_qvi.rs | 18,313 | blob `2494aed61430e9b3b712dd669d8b1e8de253cc67`；SHA256 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28` |
| 完整审计 JSONL 逻辑字节流 | 3,296,194 | `bd9a5e4c4eb4cb30ae3a5068bdcd836d73dbc3cc786c47584d6f8ad7e9808891` |
| 审计摘要 | 3,125 | `91fc4eb9a241cb8ddf73914e5f4079850f974892fbeaa88fd1277566c1d19041` |

生产源明确是 Rust `Model::forward`。没有以未取得完整来源的 Python `forward_full` 替代它。原 manifest 的 SOURCE_ONLY 状态是封源时的历史状态，保留不改；实际执行证据另存，不反向涂改原件。

## 正常运行与构建来源的边界

Root 提供的正常 Colab adapter 为 `4c027b81-6a42-4692-824d-57782ab26773`，状态 COLLECTED、released；Root 报告科学运行耗时 2.193382182 秒。本保存审计未自行观察 provider 的释放，因此自身回执仍明确写 `not_observed_by_saved_auditor`。

实际入口为 `pinned_static_prebuilt_from_rog`。读取的 OUTER_RECEIPT 明确标记 `compilation_executed_here=false`。Root 提供的静态二进制身份为 1,486,832 字节 / `f27203789b5544cd10f879678bc04767999076d1ebe1b62b84d890d3256b60a7`，构建来源回执为 1,477 字节 / `7581260450a1c0713575e85c6c63a85af91179a47ed606ad7609d9e5735617a4`。Colab 上没有编译；build_return_code=0 表示 ROG 已完成的静态构建。审计器关于 BUILD.json、return code、字节上限和 source_review 的检查均是回执行，没有称作独立编译证明。

## 固定菜单及实际保留范围

六个基点是：

1. trained_raw，第 0 个开发样本，80 ticks；
2. trained_raw，第 1494 个开发样本，80 ticks；
3. trained_anchored_folded，第 0 个开发样本，80 ticks；
4. trained_anchored_folded，第 1494 个开发样本，80 ticks；
5. teacher，第 0 个 holdout16 样本，16 ticks；
6. teacher，第 1 个 holdout16 样本，16 ticks。

每个基点包含 zero、parameter_dense、input_dense、joint_curved、pure_acceleration 五条曲线，共 30 条；另在 trained_raw_0 上包含 166 条参数坐标方向，共 196 条。审计直接按冻结公式重建方向数组，与保存的方向逐元素严格相等，并检查指定半径 1/16 下完整二次曲线的参数/输入 box 及 raw gain 下界。

所有 2,532 个保留数组均被读取并咨询，逻辑 f64 文件 18,140,264 字节，9 个物理分片。检查了无重复、无缺口、无重叠、无尾部多余数据、全部有限值、源 fixture 的参数与输入逐字节身份，以及两组 teacher 完整 golden trace。

实际保存的数据支持：

- 196 条曲线的最终 426 维一阶、二阶及 legacy 一阶向量；
- 6 条 joint_curved 的完整一阶、二阶 trace；
- 6 个基点的完整 primal trace；
- 每条曲线两个固定差分半径 h=1/1024、1/2048 的正负最终 primal 与 path-first；
- joint_curved 的正负完整 primal trace；
- 8 个 B3 knot 上与两侧的完整值、一阶、二阶向量；
- 12 个删项 mutant 的最终一阶、二阶向量；
- 14 个拒绝分支的精确错误回执。

其它 190 条曲线的完整中间 jet/shift trace 未保留；重复 primal 调用的另一次输出、完整 zero 中间 trace、straight 的一阶向量未单独保留。对应 claim 保留在回执范围，没有补造独立重算。

## 独立算术结果

全部 16,707 行的完整 JSONL 分 51 个不超过 64 KiB 的读取块收回。每块绑定第一块返回的文件 version，逐块检查 offset、长度和 SHA256；两个完整物理文件再核对原摘要的 SHA256。之后对收到的全量行重新计数，得到与原摘要完全一致的 16,707 / 0 / 1,965 / 1,754,704。

独立核对包括完整 head 的值、一阶和二阶乘积交叉项，curve acceleration 的分解，最终和完整已保留 trace 的质量守恒，boundary box、非负性、feature 拼装、event 累加、旧状态到新 boundary、target 到 velocity、bottom kill、top escape 与 remaining-age FIFO 的线性关系。未重算任何非线性 primitive 或初始 deposit。

对最终向量和实际保留的 full trace 直接由原正负输出构造中心差分。所有容差均在运行前冻结，没有依据这批结果调宽。最大独立 tolerance ratio 为 **0.03492163232775353**，来自 trained_anchored_folded_0 / pure_acceleration / h1 / saved_second_from_final_values；该行最大绝对误差为 **1.0860484445235352e-6**，使用原定 atol=3e-5、rtol=3e-5。这个 ratio 小于 1 只表示本次有限差分比较通过，不是浮点误差或真实导数余项的严格区间上界。

### 12 个负对照的可观测性

| 删项 | 保存最终向量相对完整 jet 的最大差异 |
|---|---:|
| InputWeightCross | 0.00007513529046223981 |
| GainObservationCross | 0.0001250594516764205 |
| SelfFeedbackCross | 0.00040701423635085797 |
| LayerFeedbackCross | 0.0020374620518497427 |
| ObservationMassBoundaryCross | 0.000010013218632590887 |
| TransportMassVelocityCross | 0.000020924482597690724 |
| ResetMassBoundaryCross | 0.000047570477748442403 |
| ResetCurvature | 0.00010257566154534274 |
| OldBoundaryResetDerivative | 0.00007398890193387138 |
| InitialDepositDerivatives | 0.004546657659222389 |
| HeadCross | 0.0007403673525782353 |
| CurveAcceleration | 0.015103671839328812 |

12 项均超过预设 1e-12，因此可观察到删项影响。没有独立对每个 mutant 执行或证成 FD 拒绝；“可观测”与“独立拒绝”不是同一个命题。

14 个输入/参数/半径/形状/非有限方向拒绝均按原字符串核同。它们全部保持 receipt-only，不把原运行留下的错误回执冒充本核验器重新触发了拒绝分支。

## 尚未闭合且必须继续推进的条件

1. **Whole-curve 上界。** 本次一点方向 2-jet 与两个差分半径不能替代整段 supremum。已交付并由 Root 审阅发布的 exact-rational whole-curve 递推尚未实际运行。下一项是取得实际 PhaseFields 常数的完整来源快照，并正常资格整段上界入口。
2. **Real lift 与浮点程序。** 理想实数原语、冻结 f64 系数的实数解释、实际浮点/libm 实现是三个不同对象。当前结果不提供三者间足以闭合 S23 的误差界。
3. **完整训练参数映射。** 原生 166 个独立参数的方向资格不能替代 anchored training map 的 p(theta)、p'(theta)、p''(theta)。尤其 anchor offset 的参数依赖仍须完整传播。
4. **实际 neural encoder。** 外部“normalized”说明不提供全路径输入界，也不提供真实 encoder 的一阶、二阶界；必须覆盖真实可达状态和完整更新路径。
5. **真实 law 与全局 NDU。** 原生 400 维状态包含 8 个 marginal laws 及 boundary，不自动给出联合 output portfolio law。边缘归一化不能推出跨 output 协方差或全局 NDU credit，受控 law 的参数导数仍须接入。
6. **目标和策略合同。** conditional NDU 的训练分布均值与混合输入/输出 law 的单一 NDU 不能互换；retained-policy 的策略保留、旧 gap、部署误差和实际参数曲线条件仍须逐项满足。当前源没有资格其它 HCSN hard reset / first passage 的经典 C2 Hessian。

这些缺口不会被本次 PASS 擦除。此批证据的作用是把原生方向二阶实现从 SOURCE_ONLY 推进为“固定菜单已正常运行且完整保存数据已独立核验”，为下一个整段/encoder/law 接合提供可追踪的基础。

## 包的内容与保全

本审计包包含原 8 成员审计源码、完整封装源码、两个完整 JSONL 检查分片、原摘要、完整 stdout/stderr、原 source/input 前后身份、映射、重计记录、外部归档 manifest、原 source manifest 与本报告。原科学 ZIP 及其 18 MB 逻辑向量不重复复制进此审计包；它们以正常收回的全字节 hash 和原 ROG artifact 路径为来源，保留在 Root 的科学原件归档中。包不包含私有 provider 控制 JSON 或凭据。

单文件及完整包分别写入不可变 Git blob并全文读回；普通 Git ref 的发布由 Root 管理。本报告不声称本子任务已写普通分支，也不将 SOURCE_ONLY 的 whole-curve 后继记作已执行。
