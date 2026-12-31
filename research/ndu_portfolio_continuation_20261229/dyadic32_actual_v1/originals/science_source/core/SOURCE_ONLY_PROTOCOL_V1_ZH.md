# 端点量化器首版源门与固定必要资格计划

状态：仅源码。本文预声明 8 正例和 16 拒绝，但本目录没有实际 qualifier/RUN，也没有任何候选、fixture、backend validate 或参考的调用。后续由 Runtime 在 ROOT 审源码、具体运输与资源门后唯一执行。

## 1. 不变的准入与预算

固定 profile：N,Y<=4，M=4，源整数 B=524288 位，内部 I=8389696 位，q>=1,r>=0,q+r+3<=64，tau=2^-r。每候选调用上限 65536 逻辑原语与 5 秒合作期限；失败仍记录已尝试、已完成和原异常。未取得真实时间/费用的数据为 null。

本源计划的唯一科学接口是量化表示；没有 HCSN、原生、根、训练、媒体或获取新校准数据。将来最多 24 次 quantize_endpoints；只对 8 个正常输出调用原冻结 contract.validate，一次一个新的原 Work，上限原 4096/5秒，单独计其原计数。不得调用 directional_moments 或把 validate 的原语数强行等同本包的计数。

未来实现先固定全 24 输入、源身份与人工锚点，再逐例保存 entered/增量 partial 和完整结果原字节；24 次候选阶段必须完整封存，才读取/运行独立检查部分。8 次 backend validate 和原字节/人工锚点检查在封存之后。最多 32 次有期限的调用，逐次 5 秒共 160 秒；拟科学 phase 至少 180 秒，另留监督/归档时间，最终资源/RUN 由 Runtime/ROOT 定，不据这个计划直接执行。

完整通用源/证据 wire 硬帽为 36/64MiB；固定 fixture 子集每条正常 source/evidence 各<512KiB。P07 只有两个源 critic 分母为 2^524287，其他字段小，因此此固定界不冒充满形状同时全宽输入界。8 个正常案例共 16 串原 wire <=8MiB；未来 JSON 必须只用安全小整数/有界十六进制或直接引用已保存 wire，不把全宽十进制转字符串开销省略。负例 R13/R14 原输入可能超过单正例大小，必须单独保留和计容。未闭合最终文件名单、AS/FSIZE、归档及异常交付前，不宣称具体运输可执行。

## 2. 八个固定正例

输入逐字见 fixtures/fixed_cases.py；人工锚点见 MANUAL_ANCHORS_V1.json。实际 runner 不可按结果换例、加 seed、选 q/r 或提高门限。

| ID | 必须核对的事实 |
|---|---|
| P01 | N=Y=1，b=K=1、C=-2，两端相同；所有方向与量化误差零 |
| P02 | N=2,Y=1，b=(1/4,3/4)、Q=2；余数 tie 固定索引得 (1,1)，C=-1/4 的 half-up 得网格 -1 |
| P03 | b=(1/16,15/16)，K 每行 flatten=(0,1/16,0,15/16)、Q=2；零项不出生、正小项明确缩减 |
| P04 | b=(1,0) 到 (0,1)、C=-4 到 0、tau=1/4；方向 (-4,4)、critic 16，端点及中间仿射合法 |
| P05 | q=61,r=0 最高网格；C 网格 -2^63 到 0，后端 C=-4、dC=4 |
| P06 | q=1,r=60 最高割线倍数；C=-4 到 0，dC=2^62，未约分中间方向分子有 64 位 |
| P07 | 源 C=-1/2^524287，恰 B 位分母；量化为零，signed error=1/2^524287，不作十进制大串 |
| P08 | N=Y=4，稳定平余数与完全反序余数两端；同时核全部 b/K/C 的原轴顺序及明确手算 grid |

每条还核：原 nominal JointDirection、各个后端 Fraction 规范且位宽<=64、概率基点/端点行归一和方向零和、critic 两端盒、原 label 顺序、共同 generation/opaque 原字节绑定；实际 per-coordinate error 和汇总满足解析界；source/evidence 原字节完整 SHA/长度；所有 DENY/null 字段和固定 scope；输入/源的 before/after 身份。backend.validate 只能证明对应原入口接受，不能写成实际模型或 Rust 接入通过。

## 3. 十六个首拒案例

| ID | 预声明首拒代码与实际覆盖 |
|---|---|
| R01 | SPEC_TYPE：bool 不是 EndpointRequest |
| R02 | FRACTION_TYPE：belief bool 不是 Fraction |
| R03 | PROFILE_Q：q bool 被 exact int 门拒绝 |
| R04 | PROFILE_BITS：q=61,r=1 超 q+r+3 门 |
| R05 | STEP_MISMATCH：声明步长不等 2^-r |
| R06 | BELIEF_SHAPE：list 不得替代 tuple |
| R07 | DUPLICATE_OUTCOME：重复 label 在后续 shape 以前拒绝 |
| R08 | KERNEL_SHAPE：错误嵌套层次 |
| R09 | BELIEF_RANGE：负概率，不进入“修复归一化” |
| R10 | BELIEF_NORMALIZATION：N=1 的总质量 1/2 |
| R11 | KERNEL_NORMALIZATION：整 K 行为零 |
| R12 | CRITIC_RANGE：C=-5 |
| R13 | INPUT_BITS_OR_DENOMINATOR：524289 位分母，先位门后 gcd |
| R14 | UPSTREAM_EVIDENCE_CAP：1048577 字节 opaque 证据 |
| R15 | DEADLINE：deadline=0；attempts=1、completed=0、expired=true |
| R16 | WORK_LIMIT：limit=1；attempts=2、completed=1、无半结果 |

R15 不宣称覆盖编码中途到期或单次 gcd 中断；R16 也不宣称完成半个量化器后故障。普通异常、全域内所有类型组合、晚期文件留存错误及恶意并发修改不在这 16 案的覆盖声明中。未来 runner 的资源/primary/secondary 错误必须使用已审监督范式，不能捕获到期后继续下一数值调用。

## 4. 独立判定与不成立的推断

人工锚点与统一误差证明不依赖候选的排序/取整函数。未来检查器按显式计数、精确端点等式及固定锚比对；不得只对候选 self-reported passed 作检查。全支持下的规范 Fraction 验证采用原入口，支持缩减和数值一致性以原 wire 与人工锚记录独立核对。

R13/R14/R15/R16 不触发后台 native 或模型。任何未预期错误都保留失败，8 正+16 拒不能靠跳过失败凑数。科学源前后和全部正常/失败原件须完整留存；超容量/未完成/未知状态不得报告整体 passed。

这项资格即使将来通过，仍只建立固定端点表示桥、错误与资源合同。真实 encoder→HCSN 物理核来源、非线性切向误差、joint-mass 支持、NDU 递归收益、原生 count-law、实际费用以及自然数据校准仍须各自证据。旧实际和 UNKNOWN 不改变。
