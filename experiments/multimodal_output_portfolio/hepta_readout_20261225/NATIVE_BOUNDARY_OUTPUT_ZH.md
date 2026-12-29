# HCSNO002：显式的全八边界原生输出版本

本片实现 `readout_model.py` 的 `all_boundary_last8` **推理**接口。它复用真实 HCSN/QVI 的 ResetDeposit 初态和 `Model::step`，以八个当前归一化边界为输出头特征。它不把 HCSNO001 的上四边界「平均值 + 末值」悄悄换成另一种读出，也不证明继续计算优于零步退出。

## 数学含义与版本边界

每个已登记退出深度 `d ∈ {0,16,32,64}` 使用

`h_i(d) = 2 * (boundary_i(d) - LOW) / SPAN - 1`, `i=0..7`。

零步时，原生初态满足 `h_i(0)=tanh((theta_init_i + A_i x + b_i)/2)`。因此直接模型 `tanh(x W + b)` 可通过 `A=2 W.T, b_initial=2 b-theta_init` 嵌入。这里的相等是实数函数相等；binary64 的累加、sigmoid 与 tanh 舍入仍需有限输入交叉核对。映射若超出参数盒 `[-16,16]`，导出拒绝，绝不裁剪来制造相等。

新类型 `HcsnQviBoundaryOutputModelV2`、`HcsnQviBoundaryOutputParametersV2`、`HcsnQviBoundaryPairedOutputV2` 均为独立类型。没有旧类型别名、隐式转换或 Deref。HCSNO001 的 codec、读出和拒绝行为不变。HCSNC001 控制器仍只接收旧 `HcsnQviOutputModelV1`；其入口不能接收 V2，且旧模型 decoder 拒绝 HCSNO002。此处没有一个已验证的 V2 动态控制器。

## 严格二进制合同

总长度 **7,208 字节**，由 80 字节头和 891 个 F64LE 原字组成。

| 偏移 | 字段 | 长度 / 语义 |
|---|---|---|
| 0 | magic | `HCSNO002`，8 字节 |
| 8 | version | u32BE `2` |
| 12 | readout tag | u32BE `1`，仅 all-boundary-last8；不是旧 arm 位 |
| 16 | checkpoint digest | 32 字节，映射后 NPZ 的 SHA-256 |
| 48 | source checkpoint digest | 32 字节，原直接模型 NPZ 的 SHA-256 |
| 80 | normalizer | 64 F64LE；仅可见 checkerboard 槽可非零 |
| 592 | encoder W / b | 320 + 5 F64LE |
| 3192 | QVI body | 76 F64LE；原 166 参数模型的其余 90 项为零 |
| 3800 | initial adapter | 8×6 F64LE；每行五输入系数，最后一个 bias |
| 4184 | paired head W / b | 8×42 + 42 F64LE |

两个 digest 必须非零；所有数必须有限且绝对值不超过 16；normalizer 必须在 `[0,1]` 且缺失槽为零。多余、截短、错 magic/version/tag 的输入均拒绝。所有参数字节在 decode/encode 中原样往返，包括负零与有限次正规数。

Rust 中 digest 是声明的来源身份，并不自行证明文件真实来源或映射关系。`export_boundary_output_model.py` 同时读取实际原始 NPZ 与映射 NPZ，核对来源 digest、所有原 F64 字、normalizer 和冻结映射公式后才导出。未来微调后的另一模型须另行明确其来源合同，不能冒充这个未经微调的保留映射。

48 个初态系数可以全零，表示该接口合法的 identity 初始化。`theta68..75` 与八个 adapter bias 在 conditioned 表达中仍有八个冗余平移自由度；该包不消除或重新优化它们。

## 真实执行与输出

观察输入沿用相同的 `HcsnQviObservedImageV1` / HCSNI001：64 槽 F64，可见32像素在 `[0,1]`，缺失32槽严格为零，另带非零来源身份。归一化后执行一次 64→5 encoder，建立一次合法 B3 ResetDeposit 初态；仅执行所请求的真实 QVI 前缀，然后对八边界做一次42维投影。没有先算64步再截断。

前10维定义完整 categorical token law；随后32维通过 sigmoid 定义缺失像素。可见32像素逐字复制。全部64像素用 binary64 乘255，再 `round_ties_even` 到模式 L 的8×8字节图像。token 使用调用方给定的 `U∈[0,1)` 做逆 CDF 采样；不是 argmax token。此片输出像素字节，PNG 容器写入仍由外层完成。

每例费用仍明确记为抽象 `3+d`（encoder1、每步1、两个输出2），单价0.0005，无 controller 费。直接模型与该零步映射的效用比较必须使用相同外加成本；旧直接模型 tariff4 与新 tariff3 的差异不构成计算加速或质量提升的证据。

输出保留模型、原文件、输入、初态来源身份，真实400个存储坐标（受8条质量和约束）、八个 event 累计值、质量误差及实际步数。全部权限为 `DENY_ALL`，未更改普通 host dispatch、MP1/Q24 预算或安装权限。

## 冻结资格与验证范围

`NATIVE_BOUNDARY_PROTOCOL.json` 固定两个保留映射（seed17、71），每个使用四个既有纯合成观察输入和四个退出深度，共32次原生请求。禁止读取验证/确认集来增减该资格输入。先发布源码与协议，再由隔离 Rust 主机运行目标 crate 的 `just test`、probe build/执行、scoped fix 与 fmt；最后两步之后不伪称测试重跑。

独立 `verify_native_boundary_output.py` 从原始 NPZ 和 HCSNI001 字节重建参考，逐字段比较初态身份、真实全状态、八边界、输出概率/图像、事件、费用和原权重字。零步另外对照原直接模型。既定浮点相对尺度容差为 `2e-11`；字节图像、token 样本、来源身份、计数和原 F64 权重要求精确。失败收据必须保留，不允许因结果改变数学容差。

这些是有限前向/接口资格。此包不调用 `readout_model.gradients`；该冻结参考在高度饱和区使用 `1-encoded**2` 的导数精度问题不由本次前向资格解决。此片不声称优化收敛、验证泛化、最优退出、多模态大模型质量或 Merton/NDU 全局最优性。实际执行结果单独留收据，本文件不预写通过结论。
