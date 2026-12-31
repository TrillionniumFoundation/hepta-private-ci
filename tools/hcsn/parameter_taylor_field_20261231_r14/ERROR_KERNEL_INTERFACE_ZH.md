# R14 误差核与参数查询接口

源码 error_kernels.py 固定为 Q192 向外有理区间，依据 TRIANGULAR_READOUT_ZH.md。区间是不可变二元 Fraction tuple。输入标量仅接受 int、Fraction 或整数字符串/分数字符串；bool、float、complex 被拒绝。实际 F64/F32 的 c 由调用方先按实际二进字节精确解码为 Fraction，再传入 d；本模块不生成或采用参数字段。

- kernels(lambda_, t, budget)：要求 lambda>0、t>=0、lambda*t<1；N=48 偶部分和上界与 N=49 奇部分和下界包围 e、phi、psi、chi、zeta，逐项 Q192 向外舍入，并与积分表示的非负界相交。
- error_bounds(lambda_, width, *, incoming, residual, true_R_bound, readout=None, budget)：返回末端 R/W 误差、面板 R 误差上界、名义 R 范数上界、K、实际核区间；readout 为相对本面板的 [t0,t1]，交集积分不新增 ODE 步。未请求读出时 integral_upper=None，明确请求空交集时才返回两个零。
- query_moments(m_nominal[7], v_nominal[7], *, numeric_l1, field_coeff_error, d, rho, beta, a, D, budget)：带向外 Horner、联合 L1 数值半径一次、逐系数场误差、有号七次余项，返回严格正 m/v 与 C=v/m² 的区间及分项账。

budget.tick(key, amount=1) 在入口、每项和舍入前调用。COUNTER_NAMES 给出全部名称。kernel_roundings/query_roundings 的单位是端点向外舍入一次；一次二元区间通常记两次。kernel_terms 是五个核共享的一次 Taylor 项 n，不把它说成单个标量运算；各入口计数是尝试次数。加减 Q192 端点仍精确落在同一格点，不重复记舍入。调用方须纳入其完整墙时、内存和运算预算。

whole_R_error_upper=Emax；whole_R_upper=BR+Emax 是名义 R 向量范数上界；true_R_bound 是调用方证明的精确 R 范数上界。数值积分误差、场误差和参数截断误差分别记录，模块不能把它们自动与其它误差账替换。

当前发布只含源码及 AST/hash 检查，未进行模块资格运行、R14 ODE、系数求解或参数字段构造。后续独立检查预先固定恒漂移有理解、非线性三角系统闭式、负参数位移、真实 F32/F64 解码和接口拒绝条件；检查源码和预算单独冻结，保留所有失败，不据此宣称完整 R14 已通过。
