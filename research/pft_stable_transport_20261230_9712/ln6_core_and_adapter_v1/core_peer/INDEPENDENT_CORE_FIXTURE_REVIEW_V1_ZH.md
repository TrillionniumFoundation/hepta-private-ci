# 六对 LayerNorm 整数包络：独立静态审阅 V1

## 结论与身份

已全文读取 integer_envelope.py（10737 B，SHA256 31be27167b4738643b9b95e26719f8a818eabaff20831a4b9020fde13c166110）和 test_integer_envelope.py（12334 B，SHA256 aea272d9beb68ba1ba0ca4f0403478a74a65ddc7fb4d3c3a77de0256714088e8）。没有导入、执行资格、读取参数数组或调用模型；源保持原字节。限定范围内未发现实质数学、七个正例或 planned major ledger 阻断。

## 数学及位宽

binary32 exponent/mantissa 解码到 2^-149 单位整数正确，exponent255 立即拒绝；±0 数值均为0但原输入字节仍被哈希绑定。行增量由两个真实存储整数精确相减，不另行做 F32 差。三个编辑行加 outside 零，恰形成六个不同类别的 pair，outside 非空由固定 scope 声明。

每 pair 计算 A=Σuβ、s=Σuγ、C=128Σ(uγ)^2−s²，C≥0。isqrt 的 q²≤C<(q+1)² 独立重核；perfect-square 使用 q，否则 q+1。六个下端/上端各取 max 后宽度≤1；最终 KL_upper 分母2^599 等于振幅分母2^298的平方再乘8。

有限 F32 整数幅<2^277，行差<2^278，pair差<2^279，积<2^556，A/s幅<2^563，平方和<2^1119，C<2^1126。q+1≤2^563，故其平方可需1127 bit；同时 |A|≤2^563−1，|A|+q+1≤2^564−1，最终平方严格<2^1128，1128 bit 上限合法。core 对更松的中间 bits caps 逐步检查并未缩窄真实合法域。

## 七个正例

zero 与 signed_zero 的六项均为零。beta_only 的系数0/1/−2/3、首坐标β=2，最大振幅分子10·2^298；constant_ug 虽非零但投影常量方向消失，C=0。单个最小 subnormal u 与 γ 给 C127，isqrt11，包围11/12；两个反号坐标给 C256，根16精确。

maximum_finite 以 f=(2^24−1)·2^253、系数0/2/−2/0、γ正负交替、β同正号：A=128Δc f²，s=0，C=A²，最大振幅分子1024f²，最终最大幅宽1128 bit。该闭式期望没有调用被测 reduction helper。

## 静态计数

1024 decode；384 行差加6×129 pair/C差=1158 sub；6×(128×3+3)+1=2323 mul；6×(128×3+3)=2322 add；6 scale-shift、6 isqrt、10 max、6 pair。这是源码指定 major ledger；decode 内部的掩码/移位、比较、哈希/JSON、内存分配及 Python 底层成本不在该 ledger，不应宣传为所有机器操作数。

资格计划为7返回、19绑定/长度拒绝、4非有限拒绝、1非空trace拒绝，共31 API/10组。四个非有限入口的 decode completed 应为0/384/768/896，attempted多1。此处是静态核算，不是测试通过记录。

## 不扩张的范围

固定 scope/lineage 是外部声明和来源摘要，core 不证明 body、outside、bias 真正未变，不证明 LayerNorm ε 或原生运算误差。返回字段明确 scope_evidence_verified_by_core=false 与 native_population_KL_guarantee=false，符合当前信息边界。算式只给理想实数 LayerNorm/exact-softmax、温度1 条件下的全域幅度/KL上界，不是原生总体风险实证。父 operator 的终态和实际资源资格不在本审阅范围。
