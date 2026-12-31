# 锁定旧权重的非负 posterior 残差：冻结协议

## 范围与不可变输入

本方法由已见的 93a45fc 验证失败及 ec32807c 记录分析启发。那批验证 seed 已成为设计背景，本单位不读取其 ZIP、不重放其输入，也不再称其为独立测试。成功或失败均只覆盖同一旧 TRAIN 的固定可达性。

唯一科学任务是 HCSN、EWMA 各解一次 LP。共最多两次，不生成观察、随机种子、神经状态或 posterior，不重算 RMS、不换基。原 354 行、符号、margin、角色、顺序、原 24 特征、parent F32 权重及预算 4 保持；包括已知要求保留错误动态预测的原约束，不在失败后删行。

输入 1 为 R2 TASK_EDIT_RESULTS.zip，发布于 df3f58100c20be2fb38b35b4ebab4eda7898fa8b，SHA256：7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9。只解码 TRAIN_EPISODES 和原字段，不解码 calibration/heldout 成员。

输入 2 为 POSTERIOR_REACHABILITY_V1.zip，发布于 0a388cfbdf00ccbcd9adc0450d42b63611de8180，SHA256：19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d。读取原 354 行计划、parent、保存的 POSTERIOR.npz 和已完成的 INDEPENDENT_CHECK.json。

POSTERIOR.npz 的 SHA 为 de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e。其 joint 是实际存储的 384×24 F64 数组，不重算、不归一化、不补平滑。48 个 RMS 直接读取既有结果，不重新 mean/sqrt。contract.py 固定所有成员摘要，并核对 parent 旧 24 列与最初 R2 字段逐字节相同。

两表示共享同一 q、q 尺度、候选数、求解器与预算；旧 H/E 的 RMS 和父字段保留各自原值。本单位尚无未见数据资格。

## 12 变量、F32 存储与精确成本

记 P 为原两输出、48 列 F32 parent，其 q 列为零。固定父分数为 s0(h)=Σ_{k<24}(P[1,k]−P[0,k])h[k]。q 按 p 外层 (.6,.75,.9)、h 内层 (0,.02,.1,.3)，每分量依次 plus/minus 排列。

唯一可编辑分数为 s(h,q)=s0(h)+Σ_{j<12}a[j](q[j,+]−q[j,−])，a[j]≥0。**a 是两输出分数差的系数，不是单一输出行的权重。** 写入先取 t[j]=F32(a[j]/2)，不裁剪负数、不投影或重新优化：

| 位置 | 输出 0 | 输出 1 |
|---|---:|---:|
| q_plus | −t[j] | +t[j] |
| q_minus | +t[j] | −t[j] |

旧 24 列直接复制 P，逐字节锁定，包括 signed zero。新列中心对称、pair 反对称且 t≥0。有效存储系数是精确实数 a_store=2t。任何非有限/负 a 或 F32 overflow 都拒绝，不将小负数静默截断。

沿用 B(W)=Σ_k S[k]|(W[1,k]−W[0,k])−(P[1,k]−P[0,k])|。锁旧列后，**精确成本为 Σ_j(S[j,+]+S[j,−])a_store[j]，没有额外的 2**。两列已在 S_plus+S_minus 中，两输出差已在 a_store=2t 中。该中心存储下它也等于所有输出行的加权绝对改变量总和。LP 目标不能代替舍入后的实际成本。

当 a 非零时，residual 单独可解释为对原 bank 模型先验作非负重加权，归一化因子不改变符号；加上 s0 后并非整体 Bayes 决策。该解释不保证 bank 律等于真实任务律或未来质量改善。

## 唯一 LP

对每表示，原约束为 (i,s_i,μ_i)。记 d_{i,j}=q_{i,j,+}−q_{i,j,−}、c_j=S[j,+]+S[j,−]，求：

min Σ_j c_j a_j；
s_i(s0_i+Σ_j a_j d_{i,j})≥1.1μ_i；
a_j≥0。

12 变量、354 不等式。预算 4 是实际字段准入门，不加入 LP 上限，以保留超预算解及下界。D、s0、c、1.1 的 F64 运算仅产生候选；严格证明使用原 q 两列、原 margin 和 F32 parent 的有理数。

固定 linprog(method="highs-ds")；presolve=True、maxiter=10000、time_limit=10 s、primal/dual feasibility tolerance=1e−9、simplex_dual_edge_weight_strategy="steepest-devex"。Linux、NumPy 2.3.5、SciPy 1.16.3、x86_64 little-endian；CPU 亲和性和线程均为 1。每表示一次调用，不修改目标、options、budget 或候选数量后补跑。

只有 success=True 且 status=0 才物化字段。其他状态不采用中间 x。solver 返回后首先保存完整原对象、全部乘子、状态和耗时；候选生成后先保存 NPZ，再执行证明/资格。后处理异常不得丢弃它们。

## 存储、理想 q 与独立资格

主检查和独立 verify 分别从实际 F32 字段、原 F64 保存行构造精确有理内积，不依赖 LP 的浮点可行报告。门包括旧列字节锁定、中心/pair 反对称、非负有效系数、成本恒等式、实际成本≤4，以及所有 354 条**原未缓冲 margin**。

实际保存的 F64 两点积/相减须处于 gamma99×绝对乘积和+196×2^−1074 包络内，假设 round-to-nearest、无 overflow、渐进 underflow。TRAIN 的修复/回退、原正确 static、所选纠错行及 dynamic 旧预测保持均报告。存储行的线性算术单独记数，不叫神经核心前向。

理想 q 沿用先前独立整数过滤已经完成的最大误差 Fraction，检查身份为 353b1b69-7317-4bd7-b7ce-65f9f222cb8b，检查文件 SHA 为 3c9b7abab4f6043844356f2263cf7bc9c8fc54e111979e88498fecef6656b7b6。误差上界约 1.3851725665e−15；本轮重新核摘要和同一 q 载荷，不重算参考，也不把沿用证据叫新独立过滤证明。

旧 H/E 固定为存储行时，|s(q_star)−s(q)|≤epsilon_q Σ_{k≥24}|W[1,k]−W[0,k]|=2epsilon_qΣ_j a_store[j]。再从 margin 下界扣除此误差，全部 354 行仍达标才通过 ideal-q 门。stored_field_accepted 与 combined_accepted 分开；无候选时理想 q 字段门不适用。此界不包围旧核心状态误差，不推出未来轨迹或语义泛化。

verify.py 不导入 SciPy、main 或 guard，不运行任何 filter。它独立检查保存分数的包络、字段成本、margin、原始 solver 乘子与证据；先前 q 参考有效性是显式沿用的前提。

## 对偶与不可行语义

对未缓冲的原存储行问题，A_{i,j}=s_i(q_{i,j,+}−q_{i,j,−})，r_i=μ_i−s_i s0_i。因为 a≥0，对偶为 max r^Tλ，λ≥0、A^Tλ≤c。这里是**单侧上界**，不是不受限变量的绝对值界。

最优返回时，从保存的 −ineqlin.marginals 取非负候选，以精确共同尺度归一化。独审通过 A^Tλ≤c 后，r^Tλ 才是严格下界。大于 4 只证明这个锁父权重、非负 residual、存储 q、原 margin 子问题预算内不可达，不涉及先前允许负系数的 48 维成功结果。

solver status=2 默认只保留浮点 infeasible。另预固定一个**零 LP 单行检查**：按原约束顺序找首个 r_i>0 且 A_i 整行≤0 的约束；若存在，λ=e_i 是可独立检查的精确 Farkas 见证，证明未缓冲受限存储行问题不可行。没有见证就不升级数学结论；不另解证书优化、不扩大搜索、不推断理想 q 问题也不可行。

## 资源、归档与冻结入口

主程序 90 秒、独审 90 秒、科学总计 180 秒、实际外监督 240 秒。1 CPU、应用进程 1 GiB：包装器软 AS 64 MiB、唯一顺序 worker 960 MiB；不包含 provider 服务开销。每个 LP 自身 10 秒。超时只终止本任务进程组并保留部分结果，不启动替代运行。

全部 solver 失败、物化/预算/margin/ideal-q 拒绝和异常均保存。成功或失败封装为 NONNEGATIVE_POSTERIOR_V1.zip（≤32 MiB），包含两份原输入、全部来源、日志、所有已生成字段和独审。未准入字段也保留。

```sh
python -B -m tools.hcsn.nonnegative_posterior_edit_20261230_r5.execute \
  --training-archive TASK_EDIT_RESULTS.zip \
  --fit-archive POSTERIOR_REACHABILITY_V1.zip \
  --output-directory NEW_NONNEGATIVE_POSTERIOR_DIRECTORY \
  --source-commit FINAL_FROZEN_COMMIT
```

最终固定源、协议和依赖摘要完成根代理静审后才开始唯一科学运行；Colab/Kaggle 优先。未知状态只恢复原 request，不重派。源码阶段只做 AST/编译和手写小数组检查，不打开正式输入、不执行 LP。成功仅称固定旧 TRAIN 的受限非负 residual 可达；改变动态保护目标或 high-hazard 训练覆盖须另立协议，不能在本次失败后暗改。
