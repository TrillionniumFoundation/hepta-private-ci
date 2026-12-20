# HIA 本地恢复复核：376 项实际 ABI 调用全部相符

## 1. 结果与执行顺序

这是一份**新执行的恢复复核**：根代理先发布 [check_requalification.py](check_requalification.py) 和 [PROTOCOL.json](PROTOCOL.json)，提交为 [`12886385b5754a044cb6e9069a9a31b06506f33e`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/12886385b5754a044cb6e9069a9a31b06506f33e)，随后实际运行一次：

```text
python -B check_requalification.py requalification_results.json
```

运行 ID 为 `12749e3c-c127-4e11-b572-a9d525338683`。结果原件记录 376 次调用全部正常返回，376 个不同输入元组及其唯一 case ID 均保留，**原生结果与独立 Python 参考的 mismatch 为 0**，原工作负载注释值与该参考的 mismatch 也为 0。`complete=true`、`passed=true`。[完整结果](requalification_results.json)含每项参数、解包字段、独立参考、真实返回值和四项来源摘要；[逐例日志](requalification_results.json.cases.jsonl)保留调用前后记录。

旧结果在准备这次复核前已经知道。因此这次不是首次实验、不是盲测，也不声称新增未见案例的泛化验证。新源码和新协议在这次新调用之前发布，与原 HIA 研究输入在原执行启动后才发布的事实分开记录。

## 2. 固定输入与独立参考

调用对象是已保留的原生 ELF 共享库，SHA-256 为 `31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206`，没有重新编译、修改或优化。工作负载 SHA-256 为 `000bd8b87ad1af8c0c6c6d6e42a85f567bd228a7763ac812d9368568787d4cea`，保持原 376 案例和顺序。源码、协议、工作负载与原生文件在调用结束后的摘要检查均保持一致。[来源记录](requalification_results.json)

检查器先核对 ELF64 little-endian、x86-64 ET_DYN 和导出的 `choose` 函数，再对字节完全相同的临时快照使用 ctypes。ABI 为：

```text
choose(u32 budget, u8 allowed, u64 p0, u64 p1, u64 p2, u64 p3) -> u32
```

参考实现独立使用 Python 整数 `divmod(p_i, 2**32)` 得到价值与费用，只选 mask 允许且费用不超过 budget 的动作；按编号迭代，仅在价值严格更大时替换当前最优，因而并列保留较小编号。全不可行返回 4。它没有导入 HIA rank 实现、旧冻结脚本参考函数、丢失的旧读回程序或动态 portfolio 参考；原 workload 的 `expected` 只是被检查的注释，没有参与参考答案选择。[冻结协议](PROTOCOL.json)

所有 u64 参数以及解包价值、费用均以十进制字符串保存在新结果中。376 个案例中有 **110 个**至少含一个大于 `2^53` 的参数，因此不能先转为 JavaScript Number 再做比较或身份核验。[只读结果核对](readback_checks.derived.json)

## 3. 完整逐项结果核对

本代理完整读取结果和 756 条日志，另用位移／掩码解包与按 `(-value, index)` 排序的整数参考表达式复核了全部已记录返回值。这个后续操作只读取文件，没有加载原生库，没有新增任何 native 调用。[派生核对记录](readback_checks.derived.json)

核对包括所有参数与冻结输入一致、每个 case ID 与完整输入指纹一致、376 个 ID 和输入元组均唯一、四项来源摘要一致、调用前后的日志与对应结果行一致。日志序号恰为 0..755，最后一条记录绑定完整结果文件的 byte count 和 SHA-256。原结果和日志在只读核对前后未改变。

| 返回值 | 案例数 | 含义 |
|---|---:|---|
| 0 | 115 | 选择动作 0 |
| 1 | 101 | 选择动作 1 |
| 2 | 59 | 选择动作 2 |
| 3 | 40 | 选择动作 3 |
| 4 | 61 | 没有可行动作 |

返回 4 仍只是选择核的无可行动作标记，不自动授权 Emit 或停止。以下八个冻结边界案例也均与独立参考一致：[边界记录](readback_checks.derived.json)

| Case index | 已冻结的边界 | 实际返回 |
|---|---|---:|
| 304 | 所有打包字均为 u64 max，费用等于最大预算 | 0 |
| 305 | 所有打包字均为 u64 max，但预算不足 | 4 |
| 306 | unsigned 高位价值次序 | 1 |
| 307 | 合法免费零价值动作与非法 sentinel 区分 | 0 |
| 308 | 无允许动作 | 4 |
| 309 | 量化价值并列时选较小编号 | 0 |
| 310 | 一单位价值差 | 1 |
| 311 | 排除费用超过预算的最高价值动作 | 1 |

结果和日志均以 exclusive-create 创建。检查器没有覆盖、续写或复用旧运行文件；即便出现 mismatch，也会保留对应记录并继续剩余案例。本次实际没有 mismatch 或 Python 调用异常。

## 4. 环境与时间的解释

结果记录的环境为 Linux x86-64、Python 3.12.16、glibc 2.41、8-byte pointer。运行开始与结束时间分别为 `2026-12-20T06:51:07.535438+00:00` 和 `2026-12-20T06:51:09.835382+00:00`。[结果原件](requalification_results.json)

从启动到检查和逐项日志完成，记录 wall time 为 **2.2999844449986995 s**、CPU time 为 **0.229924486 s**。这些时间包括 Python 解析、摘要核验、ELF 检查、临时快照、376 次调用以及每例日志 flush/fsync，排除最终报告序列化和末尾日志。它们不是内核微基准；本次没有第二个性能实现或独立性能基线，也没有计算加速比。

## 5. 闭合的证据范围与仍保留的缺口

本次新增了完整、可下载且有逐案例参数和日志的本地原生资格检查原件。它提供同一固定选择核在这 376 个冻结输入上的实际 ABI 结果。连同已有的独立 Core/x86/ELF 模型验证和另一个 17 状态 Bellman 接口检查，能够支持这个有限控制核的特定功能链。[原 HIA 报告](../hia_portfolio_kernel_20261220/REPORT_ZH.md)与[17 状态接口研究](../hia_portfolio_bridge_20261220/)保留各自的假设和范围。

**旧的两个本地 376 读回文件仍然丢失。** 本目录的文件来自新的独立运行，没有恢复或重建旧原件，也没有把新运行 ID 冒充旧运行身份。

**原远端 measurements 的读取 unknown 仍未闭合。** 原远端评估已有完整终态回执，但逐案例 artifact 只收回按读取顺序保留的七页；第八页原读取任务的 `HIA_OPERATION_UNKNOWN` 没有因这次本地复核而改变。这里没有创建新的 HIA 请求、查询该 unknown 任务、修改 cursor 或重做远端评估。[原读取缺口记录](../hia_portfolio_kernel_20261220/publication/measurements_readback_status.derived.json)

选择核输入仍限于非负量化价值、公开可行 mask，以及已知费用或已成立的费用上界。这次结果不证明 learned critic 的价值估计准确，不证明 encoder 状态充分，不证明真实联合多模态生成核，也不提供全模态训练、推理或 HIA 性能优势结论。

## 6. 主要原件身份

| 文件 | Bytes | SHA-256 |
|---|---:|---|
| `requalification_results.json` | 759,902 | `c240b43bae8f24f8f979a592ad612d5813854243d91bf5e86b94ac979f53b691` |
| `requalification_results.json.cases.jsonl` | 1,130,752 | `9f6222426b23ff9da87c222b0d9a956d1c75b58e95375a5f502cffbff60dad37` |
| `readback_checks.derived.json` | 2,359 | `84fcdf0bb7dcdb08afb712016e82b9070f1a23d5437430a7f9d00ef864ad6f27` |

完整文件清单与来源提交见 [MANIFEST.json](MANIFEST.json)。其中结果和 journal 为本次原始运行产物，readback 文件与本文是后续派生说明，两类身份明确区分。
