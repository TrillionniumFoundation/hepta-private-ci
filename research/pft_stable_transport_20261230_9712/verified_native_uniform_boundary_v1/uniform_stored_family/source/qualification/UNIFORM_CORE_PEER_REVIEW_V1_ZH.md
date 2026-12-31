# 固定 rank-two 存储流水线统一界：独立核心资格 V1

## 结论

本次独立静态审阅及唯一一次有界合成执行通过。可批准冻结当前
`uniform_bounds.py`，SHA256
`9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd`。
执行前后源码身份一致。没有修改作者核心，没有读取真实 NPZ，没有
重新构造研究候选，没有执行模型、优化器、packet decoder 或实际全域实例。

此资格针对实现及其明确前提。实际实例须另外绑定同一固定几何的精确
平方范数、C/D、理想族有效全域下界 L，以及有限固定流水线中已接纳候选
的精确存储能量 U 与实际 F64 u。合成点检查不替代统一定理的证明。

## 独立性与审阅范围

对应 THEORY_ZH.md 的 SHA256 为
`82235778c709f75b8c4032b838340bc32d3cdbd1d9a419ac22ed29ad5097c406`。
该定理已有独立逐项审阅，见随包保留的
`UNIFORM_THEORY_V1_REVIEW_ZH.md`，SHA256
`e438c973cc95ee0630dee17823494dd48ac5909b9a0925bd3c034d2415e0f228`。

本资格实现独立的整数二分平方根，不使用核心的 `isqrt` 作为答案。
小矩阵流水线通过独立 NumPy 分步运算构造；所有原值和最终存储值均
用 `float.as_integer_ratio` 转为 Fraction 后相减、平方和。
未导入作者测试 oracle。公式比较来自此前独立核对的定理；它检验
实现与定理一致，原始流水线点检查提供另一条数值证据。

静态审阅确认：

1. 六个平方范数、C/D、L、U、u 必须是精确 Fraction；维数和序列边界
   在主计算前检查，bool 不作为有效整数维数。
2. δ=2^-53、η=2^-1075、ε=2^-24、ζ=2^-150 全程为 Fraction。
   没有先把 η 转为 binary64 而意外变零。
3. 128 位绝对精度平方根区间向外；P 使用 W 的下界，Q、R 以及误差项
   使用相应上界，u0 以精确有理数保守计算。
4. head 逐步舍入的乘法系数、两处 F64 次正规加性项和最后 F32 加性项
   与定理一致；得到 head_delta_norm ≥ P/u−Q，进而排除 u<u0 的竞争点。
5. κ_j 是非负仿射函数最大值；在 [u0,1] 上最大值由两端点覆盖。
   核心保持完整 C/D 列，既计入零分支，也保留每列最终端点最大值。
6. body 的 a_hat、κ_hat、两个外积、求和、加 parent、最终 RN32；
   head 的倒数、减一、乘 w、加 parent、最终 RN32，各步误差均已计入。
   `E_body` 与 `E_head` 组合后向外开平方，再与 sqrt(L) 的下界相减。
7. `candidate_u >= u0` 与未截断下界 `raw_lower <= U` 均为硬 gate。
   代码不会用 `min(U, raw_lower)` 隐藏一个与已接纳候选矛盾的下界。
8. 固定平方根精度不能证明正 P 时明确拒绝；不伪造一个正截断。
9. caller-owned trace 在异常时仍保留 attempted/completed 与位数极值；
   late bit cap 的已发生算术没有被失败终态清零。

未发现需要改动核心的数学或实现错误。

## 一次冻结、一次执行

冻结文件：`UNIFORM_INDEPENDENT_FREEZE_V1.json`，1512 bytes，SHA256
`94652fa6ce649d9952aa23af99a21c7b1fd9286c84535e5c59943512b083eafe`。
它绑定核心、定理、独立 oracle、执行封装、协议共五个不同 pathname。

独立 oracle：`independent_uniform_oracle_v1.py`，18236 bytes、397 行，SHA256
`669f0b5e6132a0de74214e25380e3dd43eef86e73710409a387bd86d8e57a729`。
执行封装：`run_uniform_oracle_v1.py`，4525 bytes、96 行，SHA256
`0914233dac5d5622b2db760ad5b0dc9cb725fb4b85e40720677512d835327e31`。
协议：`UNIFORM_INDEPENDENT_PROTOCOL_V1.md`，2421 bytes，SHA256
`5e919acebdded0ad0b157532f1c94b9b9b2176cf17cc569af1f386c6b7f476b3`。

限定：一个 pinned CPU，BLAS/OMP/MKL/NUMEXPR threads=1，nice 15，
512 MiB address-space，180 秒 child CPU/wall，单输出文件 8 MiB。
结果文件采用 exclusive creation；没有重提交、重跑或扩大预算。

## 实际资格覆盖与结果

| 部分 | 实际覆盖 | 结果 |
|---|---|---|
| 常数与平方根方向 | 8 个精确有理数，包括零、完全平方数、非平方数、2^-3000、2^500 | 通过 |
| 手算族 | 零 body 的 U=L=0；常数单位 body 的全域 L=U=1 | 通过 |
| seeded 几何 | 固定 seed 20261231，8 个 1–4 维小族，含正负参数和多约束 | 通过 |
| 次正规与有限域 | F32 半最小次正规量、F64 半最小次正规量；倒数溢出点明确排除 | 通过 |
| 输入资格 | 12 个错误输入，以及一次非空 trace 复用拒绝 | 通过 |
| 边界与方向 gate | 不合格候选截断、与 U 矛盾的 L、过小 W 的正截断精度失败 | 通过 |
| 晚期 bit cap | 合法 16382-bit 输入，在首个端点乘法形成 17640-bit 分母 | 通过 |

bound_family 共调用 29 次：12 次成功，17 次按预期拒绝。
17 次拒绝中有一次发生于非空 trace 的入口前置检查，该 trace 原样保留；
其余 16 次具有完整失败 trace。另直接检验核心平方根 8 次。
独立二分平方根 oracle 共调用 177 次。

实际进行 83 次独立合成流水线计算：82 个全程有限点和 1 个溢出排除点。
82 个有限点中，42 次属于 [u0,1]，检验 body/head 分别及联合误差界；
40 次低于 u0，确认实际存储能量严格大于已知候选 U。
71 次正的 head 下界另以精确平方比较确认。
其中 10 个点为各合成族的候选基准点；这些是资格用小矩阵，
不是实际研究候选。真实候选构造次数为 0。

F32 tie-to-even 例的精确 body 误差平方等于 ζ²=2^-300，
F64 tie-to-even 例等于 η²=2^-2150。有限域之外的倒数溢出点
没有被纳入统一界的断言。

晚期失败保持 `arithmetic_attempted=63`、`arithmetic_completed=62`、
`endpoint_line_evaluations_attempted=1`、completed=0、columns=0；
已接纳 Fraction 最大位数 16382，观察到失败结果位数 17640。
该控制同时确认输入通过资格后出现的失败仍会计入成本及部分进度。

## 真实计时与结果身份

唯一子进程 exit code 0。全 child wall 0.48294766999970307 秒，
CPU 0.477769 秒，peak RSS 26644 KiB；完整 operator wall
0.4877404019989626 秒。测试主体内部 wall 0.23204345500016643 秒、
CPU 0.231983712 秒。使用外层全 child 成本作为主成本；没有将
导入、初始化等时间从主成本中删除。

结果：`UNIFORM_INDEPENDENT_RESULTS_V1.json`，64737 bytes，SHA256
`348c1b4b9f75776c463730315029338c2cc8d05cb73a50aa263f26eaa2e5c4c9`。
Operator receipt：`UNIFORM_INDEPENDENT_OPERATOR_V1.json`，2640 bytes，SHA256
`3779bdb49e694e6d609e1362bfcaa1e410c5266c53465c89553547ecc0f8466a`。
stderr 空文件。冻结中全部五份文件在执行前后 SHA 和长度一致。

真实 NPZ 读取、实际研究候选构造、模型 forward、native 模型求值、
优化器调用、packet decode 均为 0。合成有理数运算和小流水线明确发生，
不称本资格为“零计算”。未单独测量物理或逻辑 I/O 总字节；文件长度
仅为身份元数据，不冒充 I/O 成本。

## 适用边界与实际绑定要求

定理只覆盖给定 a0/a1/v/w/C/D 及给定 parent 的有限、分步 RN64/RN32
流水线。提取后固定的 F64 系数按精确实数解释；本界不替代这些系数
与原约束之间的来源绑定或证明。FMA、重排、不同浮点格式、非
round-to-nearest 模式均不自动属于该固定流水线。

`candidate_energy` 必须是该流水线候选最终 F32 与 parent F32 的
精确实数差范数平方。`candidate_u` 必须绑定实际 F64 标量的精确
值。核心不会独自证明 caller 提供的六范数、理想 L 或候选可接纳性。
因此 adapter 仍须独立资格和冻结；本报告不授权自行读取真实 NPZ。

16384-bit cap 的对象是约分后的 canonical Fraction。平方根内部左移
的临时整数可超过该值，并由 `sqrt_integer_bits_observed` 单独记录。
没有把该 cap 描述为所有 Python 中间整数的硬上限。

`endpoint_maxima_private` 包含实际列数据，实际实例的公开报告应留在
private witness；公共可验证记录可绑定它的文件身份。
平方根精度为固定绝对精度，极小非零几何可能资格失败；这是显式限制。

最终结论仅是固定存储流水线参数族中的条件全域界。它不证明所有 F32
权重空间的全局最优，不把单点 stored–ideal gap 当作全域误差上界，
也不将原理想代理族的最优值直接移植到存储后的模型。
