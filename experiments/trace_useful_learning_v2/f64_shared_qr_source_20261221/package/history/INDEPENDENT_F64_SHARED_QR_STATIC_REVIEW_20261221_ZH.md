# f64 shared QR 候选核心：独立静态复核

## 范围与结论

本次完整读取 core-v1/f64_shared_qr_v1.rs，22,744 B，SHA256 4310f2d895b8318cd70ed594cdc4ab7f90a980daf57ebae4f38588cd83c66f41，以及同目录 CORE_SOURCE_IDENTITY.json。原路径为 /private/tmp/hepta-p15-f64-shared-qr-d01ae8c518bc-v1/core-v1/。本报告没有编译、运行、拟合、计算新目标或读取新 CE。

21 个非 gain 列的置换、三个 RHS 的共同正交投影、两 gain 尾空间问题、四个 active face 和物理坐标恢复，在已读源码中一致。以下结论是代码与数学合同的静态核对，不能替代实际浮点输出的资格，也不表示该候选已经执行。

发现一个边界条件：V1 只要求 scaled gain floor 有限且大于零，尚未要求反缩放原字一致；极端指数差下非零 subnormal 舍入仍可能发生。作者已明确将其作为独立 V2 delta 补 bit round-trip 拒绝，V1 保留。这里没有声称固定实际数据已经触发该问题；尚未读取 V2 原件，不提前为 V2 盖章。

## 1. 坐标与 floor

源码对每列使用 s_j=2^d_j，对目标使用 s_y=2^d_y。定义 A_j=X_j/s_j，b=y/s_y，u_j=s_j theta_j/s_y，则 X theta-y=s_y(Au-b)。因此物理目标 SSE 与缩放目标仅差固定正倍数，不改变最优点。

原下界 theta_g>=ell 应变为 u_g>=ell*s_g/s_y。prepare 中 floor=FLOOR*power(d_g-d_y)，face 中 theta=u*power(d_y-d_j)，方向正确。FLOOR 是实际 binary64 1e-8，其精确有理含义由后续验证器读取实际位值确定，不能当作十进制实数 10^-8。

所有输入标量的缩放与反缩放均逐位核对，并拒绝非有限值、零设计列和不在冻结指数域的列。目标全零可用 exponent0。这是明确受限数值 profile，不是任意动态范围保证。

尚需补的 floor round-trip：ell_bar 乘回 2^(d_y-d_g) 必须与 FLOOR 位相同。否则 V1 的 active theta 强制设回 FLOOR，但非 gain 重构使用的是经舍入的 ell_bar，两者可能对应略不同的条件目标。拒绝这类情况比暗中裁剪自由 gain 更清楚；该补充无需改变原固定目标、rank阈值或算法。

## 2. 非 gain QR 与三 RHS

FREE=[0,1,2,3,4,5,8,...,22]。factor 的 factors=21，pivot 搜索、列交换只发生在这些设计列；每次反射同时作用于余下非 gain 列、gain0、gain1和目标三列。列交换包括之前的 R 上部，与 QR 的列置换一致。已经存放在早期列下部的 Householder 向量不会参与后续 R 三角回代。

令 A_F Pi=Q[R;0]，同时 Q^T A_G=[T;G_tilde]、Q^T b=[h;b_tilde]。upper_solve 分别求 v=R^-1 h 和 Rg=R^-1 T 两列。候选 gain g 给出置换坐标 u_F=v-Rg*g，源码随后以 qr.permutation[j] 回填原 FREE 索引，未把置换坐标误当原列。

所以约化问题是最小化 ||G_tilde*g-b_tilde||²。源码直接保存这些尾部列，不用 c-q^T K^-1q 的相减来获得小残差，也没有显式构造逆矩阵。

Householder 使用 alpha 与 x0 反号，divisor=x0-alpha，tau=(alpha-x0)/alpha；反射 v=[1;tail/divisor] 与常用表示一致。scaled norm 和补偿求和的失败均关闭当前计算，不偷偷加 jitter。

## 3. 两 gain 与四面

mask0 对两个尾部 gain 列再做带列置换的 QR。目标处于第三列，代码 rhs=[matrix[2],matrix[5]] 恰是前两行目标；其二列 permutation 随后还原到 gain0/gain1。

mask1 固定 gain0、对 gain1 求标量最小二乘；mask2 反向；mask3 两个都在 floor。标量分子是 column^T(target-other*active)，分母是 column^T column。非 gain 解随后使用同一组 v/Rg 恢复。

代码只把 active equality 的物理系数设为 FLOOR，不裁剪自由 gain。非法自由 gain 的候选也输出并标记，不据此称它可部署。某一面失败保留失败记录，其他已可求面仍处理；共享因子失败则四面均明确 blocked。

后续 exact checker 应使用已写出的真实 theta 字节作唯一候选输入，计算真实 SSE、gain可行性及自由驻点残差。对于 rho=X^T(y-Xtheta)，lower-bound active KKT 符号是 rho_g<=0；其他自由维应为零（实际浮点仅能检验残差或与 exact face oracle 的误差）。f64 诊断中的 rho 与 SSE 本身不是精确证明。

## 4. 资格与计量边界

rank_rel=64*(2560+23)*EPS、按冻结列基准设置阈值，是操作性的数值 rank guard，不是严格条件数证明。即便 NUMERICAL_OUTPUT_COMPLETE，也仍显式 exact_qualification=false。实际写出的有限且 gain 合法向量可以经原 exact moments 得到严格 SSE 上界；是否越过旧下界须由该后续实际比较确定，不能由 QR 成功推定。

计数区分 qr/face started 与 completed。正常完整范围是四 Cell、各2560行、23特征加目标、16面。错误路径允许只保留已完成前缀，不把缺少的面说成成功。核心不读 exact oracle 系数，也不择优复制 oracle。

stage_record 当前用 Instant，记录 wall_seconds；应与在线 Fraction 包记录的 CPU 时间区分。其长 QR 阶段包括缩放和逐行投影，而旧 cached-moment full_factor 从统计矩出发且为维护在线 P 做24 RHS。两者输入工作、算术类型和输出状态不同，不能直接作稳定速度比。本次0运行，没有新的性能结论。

## 5. 待后续静读的部分

本报告未读输入 materializer、独立 exact checker、最终 runtime/编译参数及执行 launcher；它们尚由作者准备。输入来源、16面实际候选的全部精确验证、失效前缀保存、前后 pins 和真实成本需要在那些文件及实际资格中另行完成。原 V1 与 V2 修改应分开保留；本报告不替任何尚未执行的资格宣布通过。
