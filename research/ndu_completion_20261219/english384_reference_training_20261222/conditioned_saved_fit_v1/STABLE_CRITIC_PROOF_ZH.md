# f=0 English384 critic 的固定 200 步稳定拟合后继

## 1. 范围、原件和确定的问题

本包只替换 critic 的拟合算子，不重新训练 task 或 P，不创建 encoder，不执行任何 forward，不读取新的测试集，也不改变原 utility、同一 fit 条件 law、合法动作菜单、控制归一化、Q24 导出、±4 utility 裁剪或 tie-abstain。旧 task/P 的训练方法不因本包而取得新的收敛证明。所有新运行、算子资格及拟合实际仍为空。

父源是 normal 64cdeb5b5023c6ea96b1583662463299b5a081ca 的 tmpfs_successor_v2。english_pair_reference.py 的改动只有两个 hunk：critic_fit 新增显式关键字 fit_kernel（默认仍为原 fit_matrix），并把该函数内部唯一拟合调用转交给它。新的 saved-refit 入口显式传 conditioned.fit_matrix；不调用原 run_experiment、task_fit、preference_fit 或 acquire。

实际原始负结果保留在 normal 1159b7e8c22be908e9653dc280b8aea5f6e00fd5 与 0385ae3b1962dcf64904aad994c2ca1696dfb99a。TRAIN_CRITIC.json 的 200 步完整；其记录的是更新前 masked MSE，未加 ridge。前八值为
0.001448419801727141, 0.002677395020548636, 0.005155574453513777,
0.01013796073951584, 0.020161550204702547, 0.04031733771914708,
0.08087474520955178, 0.16247938878707627。
最后四值为
1.0671889764547926, 1.0671724135862928,
1.0671888342765883, 1.0671723275368494。
这说明实际原拟合 MSE 增长后在边界附近振荡，不是仅仅缺少证明。

另一个独立源码缺陷是把 L1 球投影实现为径向缩放。例子 v=(2,1), R=1：Euclidean 投影是 (1,0)，平方距离 2；径向点 (2/3,1/3) 平方距离 20/9，二者不同。这个反例不涉及原数据或校准结果。

## 2. 原步长存在超过 2/lambda_max 的方向

固定某一 refine 列，其合法历史只有根与另一 side 已完成的历史，各有 64 行，n_j=128。只在 32 控制坐标和偏置子空间中取向量；两个 P 坐标与全部 768 encoder 坐标的分量设零。这样该子空间不依赖真实 encoder 数值或 P 值，真实完整 Hessian 的 Rayleigh 下界仍成立。

令 a 为根控制加偏置，b 为另一 side 单次完成控制加偏置。所有控制使用原 Q24 RNE，而非把 1/3 当作精确实数。令 A=a·a, B=b·b, C=a·b。由固定 controls / nominal_budget 直接得到：

A = 17/2；
B = 2703332588825259 / 281474976710656；
C = 120236715 / 16777216。

该两类行对 MSE Hessian 的贡献为 aa^T+bb^T。取 v=a+b，其 Rayleigh quotient 是

((A+C)^2+(B+C)^2)/(A+B+2C)
= 41729892822508629502154338700857 /
  2569963524704693866428670935040
> 16。

完整 encoder/P 坐标不影响该选定 v 的计算，ridge 的贡献非负。因此真实原列 Hessian 的最大特征值大于 16，而 eta=1/8 使 eta*lambda_max>2。无约束二次步在这个方向放大扰动。原约束可截住振幅并形成振荡，因此不把必然无穷发散作为有约束系统结论。这个明确方向与保存 MSE 的行为一致；不据此虚构硬件故障或其他未观测原因。

## 3. 不变的目标与凸可行集

每个动作列 j 保持父源码实际使用的目标：

F_j(w,b) = (1/n_j) sum_i M_ij (x_i·w+b-y_ij)^2 + lambda ||w||_2^2，
lambda=1/1024，n=(320,128,128,320)。

偏置 b 不作 ridge。这里 x 是完整 768 个 Q24 encoder 特征与原 32 控制的精确 dyadic 值；y 是原 teacher rational 经原 real(q)/64 得到的 F64 值。精确下降门首先针对这个冻结的 F64 y。原 rational teacher 到 F64 y 的误差另列，不能混称原 teacher 实数目标已逐位精确。

可行集仍使用父源码的 inner=65535/65536：左右 384 权重各位于半径 inner/8 的 L2 球；32 控制权重位于半径 inner/2 的 L1 球；偏置位于 [-inner/8,inner/8]。这是直积闭凸集，目标、约束及零初始化没有更换。真实 P 与 history/budget 的构造也不改变；P0 只是原已声明的控制输入消融，不把 P0 另称真实偏好目标。

## 4. 逐列 Lipschitz 上界与固定步长

令 z=(x,1)，D=diag(I_800,0)。H_j=2 Z^T M_j Z/n_j+2 lambda D 是 PSD，故

lambda_max(H_j) <= 2 sum_i M_ij ||z_i||_2^2/n_j + 2 lambda = Lbar_j。

实现直接对 Q24 整数平方求和，保留包含偏置的 +Q24^2；每列除以自己的 n_j，不能用统一 320。Lbar 以整数有理数保存。选最小非负 k 使 2^k >= Lbar，eta_j=2^-k，因而 eta_j<=1/Lbar_j。步长只取决于原 fit 输入与 mask，不看 calibration/test/实际损失曲线，也不搜索或退避。|x|<=1、维度800 给出 Lbar<=1602+1/512<2048，因此 k<=11，范围检查是可证明的。

理想实数梯度与精确 Euclidean 直积投影给出
F_j(theta_next) <= F_j(theta) - ||theta_next-theta||^2/(2 eta_j)。
若完整执行理想算法，标准凸投影梯度有限步界为
F_j(theta_K)-min_C F_j <= ||theta_0-theta_star||^2/(2 eta_j K)。
零初始化与本凸集给 ||theta_star||^2 <= (19/64)*inner^2。

这个理想界不直接授予实际 NumPy 梯度加 F64 投影程序。实际梯度的舍入、L2 sqrt 包围及写回 F64 误差都存在。后述下降门只证明实际已接受迭代的同一 F64 目标不增；不证明 200 步已达到全局最小，也不保证所有未来硬件上 200 步都能通过。

## 5. 投影的精确性范围

L1：dyadic v 和 R 统一为整数尺度。若外部点，把 |v| 降序为 u，取最大 rho 满足 rho*u_rho > sum_{i<=rho}u_i-R，阈值 theta=(sum_{i<=rho}u_i-R)/rho，返回 sign(v_i)*max(|v_i|-theta,0)。源码验证 active/inactive KKT 和投影 L1 范数恰为 R。因此返回的 rational 向量是精确 Euclidean L1 投影。随后各坐标把精确幅度舍入到不超过它的 F64；保留负零。该 F64 向量仍在球内，但不冒称精确实数投影。实际误差以逐坐标精确差的 L1 和上界其 L2 范数。

L2：内部/边界 dyadic 点原字返回。外部点的精确 Euclidean 目标是 R v/||v||。令整数尺度下 S=sum v_i^2，l=floor(sqrt(S)*2^64)，u=l 或 l+1，源码用 isqrt 验证 l^2 <= S*2^128 <= u^2。先用 u 的有理径向缩放，再逐坐标向内舍入。由 u>=sqrt(S)*2^64，其实际 L2 范数不超过 R；最后以实际 F64 的整数平方再验证可行。非平方情形，径向包围误差不超过 R/l，再加实际向内舍入的 L1 误差。平方情形包围误差为零。没有把无理投影宣称可被 F64 精确表示。

偏置：对原 dyadic box 精确 clip，负零保留。任何非有限值、超域输入、投影证书不闭合或计量越界都首次失败退出，不回退为旧径向算法。

## 6. 实际 dyadic 下降门与失败前缀

每一步仍只用原两次 NumPy matmul 提案，同样的 ridge/偏置梯度公式；只改变每列 eta 与正确投影。四列候选先完整保存 F64 word。每一列把实际 F64 W/B/Y 统一成二进制整数尺度，按原 Q24 X 精确计算

(1/n_j) sum residual_integer^2 / common_scale^2
+ sum weight_integer^2 /(1024*weight_scale^2)。

不罚偏置。新目标与上次接受目标用整数交叉乘比较，要求 <=。四列全部通过后才共同提交；中间失败不提交部分列。允许真实相等，但仍完成固定 200 次提案，不以相等提前停止。首次增大即失败，没有隐式重试、降低步长、恢复旧 candidate 或 calibration 调参。

trace 分列 attempted/completed、两次 matmul attempt/return、projection attempt/return、exact dot reserved/completed 与 pending_row。last_accepted 保留上次完整参数，last_candidate 保留本次已完整投影参数；如在投影中失败，iteration/projection 前缀及上次接受参数仍在。candidate 字段的 iteration 决定它是不是当前完整候选，不把旧候选误写为本次完整。异常由调用者保留 trace/首错，不能把 completed_updates<200 算通过。

## 7. 量化与 selector 差距

原导出 RNE、8 个 typed384 heads、控制 Q24、bias Q24、同±1/16 normalized clip、乘回64 全保持。每个输入坐标绝对值<=1时，800 权重加1偏置的系数量化误差不超过 801/(2 Q24)。左右单行 head 各一次有效 dot RNE，控制总 dot 一次 RNE，另加 3/(2 Q24)。原 query/key 为零、value=local、单行 attention 恒等，不新添这几步的误差。head 的系数 L1<3 且偏置为零，输入<=1，所以 ±8 head clip 不活跃。最末 clip 是 1-Lipschitz。因此 normalized score 误差<=402/Q24，原 utility 单位误差<=25728/Q24。源码还保存逐系数实际更紧上界。

这些是同一 fitted F64 coefficient function 与其 Q24 执行的差，不是 teacher 拟合误差。teacher rational→F64 的误差以原 q/64 转换逐项另算，仅在896个保存 fit 标签上有效。n_j F_j 上界每一 fit 点的 squared F64 residual；乘64再加 rational 转换误差，能形成该已观察 fit 点上的保守误差界。没有据此认证 calibration、test 或自然总体的统一误差。

旧 selector 在多个最大值并列时选择 Abstain，即使 Abstain 自身不属于最大值集合。本修复不改变它。必须记录
alpha_selected=max_legal Qhat(a)-Qhat(a_selected)>=0。
在同一合法菜单、全动作 teacher_error<=epsilon、量化误差<=delta 且都用原 utility 单位时，真实局部 regret<=2(epsilon+delta)+alpha_selected。例 Qhat=(1,1,0,-1) 时旧 selector 选 Abstain，alpha=2；即便 epsilon=delta=0，也不能声称零 regret。唯一 argmax 若其估计 margin 大于对应两动作误差之和，则其顺序被保留。多步 utility 差必须另用同条件 law/菜单的递归 Lipschitz 运输；本包不跳过这个条件。

## 8. 固定新验证与工作预算

预定算子资格12例、60条命名检查，覆盖 L1 内点/反例/并列/零半径、L2 边界/有理外点/无理包围、bias、分列 mask+L、精确 objective+ridge、原步长反例、tie selector。只验证新算子，不触发 full fit、模型或旧13资格；本包未运行它。

一次 critic fit：固定200提案、400 matmul，409600000 dense logical terms（不是物理 BLAS FLOPs）；800 exact objective 返回、143360000 integer dot terms、179200 row residual、640000 ridge square terms；初始零参数仅896个 target square。投影2400块、640000坐标、800 bias box。L1仅32元排序；L2仅384维 integer norm/sqrt。输入 lattice/L 求和、检查、F64 编解码、证书保存和导出也有额外工作，不能当零。失败时仅保实际前缀，reserved 是有界已准入工作，不等于全部已完成。

outer 必须沿实际已观察 NumPy epoch，首末检查源、保存输入与加载映射；不能只凭旧 constructor observation 认证首次 matmul。复用原保存 task/P/teacher/cache，需要全字节 pins 和原 manifest 来源，不凭路径存在。拟议保持 H600/work540/final580、3GiB、CPU200、256MiB 输出；这是待 Root 批准的有限计划，不是已运行时长或性能保证。首次失败停止、不自动改预算。模型 forward=0，task/P fit=0，critic fit=1，旧测试集读取/重放=0。

修复后即使原32 calibration不再全部饱和，也不据此自动宣布 utility 改善、真实偏好学习、一般非线性 NDU 或自然分布泛化。任何可选保存 calibration 重算必须单独固定为已曝光诊断，并完整保留原 baseline、两输出风险与同 law utility 比较。
