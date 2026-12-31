# API、依赖和原字节合同

状态 SOURCE_ONLY。没有资格 runner、RUN、实际端点或实际执行权限。

## 1. 唯一入口

`dyadic_endpoint_v1.quantizer.quantize_endpoints(spec, *, deadline_ns, operation_limit=65536)`。

`spec` 必须是本包 EndpointRequest 的确切名义类；base/end 是本包 Endpoint。b 轴为原状态索引；K[x][j][y] 是旧状态、后继状态、同一联合 outcome；C[y][i][j] 是该 outcome 的二次 critic 系数。所有容器是 tuple，Fraction 为确切类，输入分子分母规范。状态不能重排或合并，joint labels 不能当成独立模态似然后相乘。

SourceBinding 的四个 generation pair 分别是 encoder、generator、emission、critic 的 base/end 身份，均为 32 字节非零值。output_semantics_digest 是共同语义身份，innovation_id 是最多 64 ASCII 字符的长度定界标识。它们不赋予真实性。upstream_error_wire 是 None 或至多 1MiB 的原始 bytes；不能将缺失误差记成 0。

backend 的字段顺序、类型与原 JointDirection 一致：outcome_ids、belief、kernel、belief_direction、kernel_direction、critics、critic_direction、feasible_radius。输出从真实原类构造；没有本地同名伪类型或全局 monkeypatch。完整原包 __init__/contract/core/work 四件复制只是为了闭合其包导入图，量化器不会调用 core。

错误对象 BridgeError(code, work) 与 BridgeDeadline(work) 不携带半结果。无效顶层 deadline/operation_limit 类型或范围在建立 Work 前抛 TypeError/ValueError；此种边界没有伪造 WorkSnapshot。其他接口与算法拒绝具有当时真实 attempt/completed；一般宿主异常按原异常传播。

## 2. 输出的三个层次

| 字段 | 作用 | 不得据此推断 |
|---|---|---|
| backend | 64 位规范 Fraction 的合法仿射路径输入 | 已运行原敏感性核、Rust count law 或真实模型 |
| grids/errors/bounds | 宽有理原端点、量化误差及解析界 | 非线性生成元导数、自然校准、完整费用 |
| binding/identities/wire/work | 来源声明、完整数值原字节与实际逻辑/时间记录 | owner admission、付费凭证、执行许可 |

每个返回字段都是 frozen dataclass 或 tuple/不可变基础类型。普通 dataclass 的可变全局环境、防恶意修改不在受信单线程 API 的证明范围。权威输出字段固定 DENY_ALL，所有未取得的实际成本/校准/上游验证字段仍为 None。

## 3. 二进制格式

所有长度为四字节无符号大端。bytes/string 先长度再原字节；string 仅 ASCII。整数格式是 sign(0非负/1负)、幅值字节数、最短绝对值大端；零幅值恰一个零字节。Ratio 为 numerator 整数接 denominator 整数，分母正。数组长度由已写 N/Y 或显式 count 决定，不能截断后当完整。

source stream 的精确顺序：

1. 长度定界 domain `hepta.dyadic.endpoint-source.v1`。
2. 四个 u32：N、Y、q、r；随后 Y 个 outcome 文本，顺序不变。
3. binding：innovation 文本、语义 bytes、四个 pair 各两个 generation bytes；upstream presence 一字节，若有再写 bytes。
4. tau Ratio；base 后 end，每端先 b，再 K[x][j][y]，再 C[y][i][j]，各原规范 Ratio。

evidence stream 的精确顺序：

1. domain `hepta.dyadic.endpoint-evidence.v1` 和同一完整 header/binding。
2. source bytes 的 u32、source SHA256 的 ASCII 文本。
3. base_grid、end_grid 各依 b/K/C 顺序的有符号整数。
4. base_errors、end_errors 各依 b/K/C 顺序的精确 Ratio；随后 b_l1、N 个 K_row_l1、C_max_abs；dropped_belief count/indices；dropped_kernel count/各 x,j,y。
5. 六个解析界，依 contract 字段顺序。
6. backend b、db，随后 K、dK、C、dC，随后 radius，各为规范 Ratio。
7. 两个长度定界文本 `DENY_ALL`、`UNVERIFIED_UPSTREAM_ERROR_EVIDENCE`。

返回的 bytes 分块没有单独序号，它们本身是有序 tuple；串接顺序就是上述格式。未来传输若改变分块大小，必须仍校验相同完整 bytes/SHA。source 与 evidence 的完整原字节均可直接留存，不能只留数值摘要。格式没有自动放大输入/输出帽、压缩、浮点编码或 JSON 大十进制整数转换。

Work 包含 attempts、completed、按名称排序的各类计数、有效 operation_limit、elapsed_ns、deadline_ns、expired、maximum_integer_bits_observed。它的时间不写入数值 stream，未来执行收据须单独保留；不能用相同数值 SHA 推断相同宿主费用。

## 4. 版本和真实执行边界

本包只承接已经合法的端点，不负责生成它们。uniformization source/error 必须由外层逐字绑定和核验；本包不主动读模型、原生输出、owner、SQLite 或文件。参数语义若改变，generation 与下游校准必须作为新对象处理，不能沿用旧数值身份。

当前 Python 64 位 Fraction 准入与 Rust 总计数<=10^9 是不同接口。最终联合质量可能有 Q^2 分母；未来 native bridge 必须有单独规范、费用和误差。量化产生的矩方向与全 NN 训练之间仍有原物理规律、joint mass、NDU 递归、可观察信息和真费用的明确前提。
