# Matrix-free 分层伴随：精确 Fraction 参考实现 v1

当前状态：SOURCE_ONLY。源代码已写成并按 Git blob 全文回读；尚未 import、解析 Python AST、运行自检或计时。没有本地/H/模型/native/云执行，也没有创建 Git tree、commit、ref 或 PR。

## 直接入口

将 matrix_free_adjoint.py 与 self_check.py 的精确原件放在同一新目录，受审阅的 Python 3 标准库解释器可直接运行：

    /usr/bin/python3 -B self_check.py

这是待执行命令。文件没有网络、subprocess 或第三方依赖；没有自行调度/改变现有任务。成功时 stdout 为一个完整 UTF-8 JSON，含每个正例的精确数据、所有负例输入及实际拒绝原因、实际成功断言数和最大实际残差。输出超出 2 MiB 会拒绝成功对象。任何失败的 stdout/stderr 和进程资源限制由未来执行外层保存/实施，本包不冒充进程监督器。

## 数学与接口

父主稿 blob aa7acb2f35a74c48f6967e1b75e46d6db494c536、强化尾界 blob e39043a7981694961564a912f4cae6a0b47bc97e 原字随包保存。本实现接收同一固定图/策略/参数/精确前向 V 上的 A；不求解前向 V，不构造 q、law cotangent、sqrt 或 logcosh。

| 接口 | 精确边界 |
|---|---|
| Row(fuel, kind, edges) | 原始记录，供 prepare 完整复制 |
| prepare(rows, kappa) | 返回 frozen Graph/Layer/Row 和 tuple；不保留任何可变 raw row、edge 列表或 pair |
| solve(graph, nu, n) | 非空 fuel 降序，共同 n，稀疏增量，完整真实精确残差 |
| true_residual(graph, nu, candidate) | 任意有符号候选的 nu+A^T candidate-candidate |
| arbitrary_candidate_error_bound | 返回真实残差、l1 范数和 C_K 倍范数 |
| contract_vjp(result, callback, parameter_count) | 只调用一次 callback(frozen_lambda_hat)，异常不重试 |
| gradient_error_bounds(result, B_b) | 仅在外部已证明完整 b 的 B_b 上界前提下成立 |

所有节点数、原始边数、fuel、n、child、parameter_count 拒绝 bool 和非 int；表示范围显式为 0..2^31-1，n/节点数至少 1，child 小于实际 N。这不是运行时间或内存保障。权重、nu、b 的 callback 输出及 B_b 只接受 exact int 或 Fraction，拒绝 float/bool。标量 bit 长度没有统一上限。

Flow 非负、同层、规范行和 <= kappa < 1。重复 child 精确求和后去零，规范顺序保持首次出现次序；不同顺序可表示同一 A。Reset 必须在这种规范化后恰有一个权 1、严格较低 fuel 的 child；例如同 child 的两个 1/2 合法。Stop 任何显式边都拒绝，零边也不例外。零 Flow 边去除后不构成实际转移。

nu 在全图非负且总质量精确为 1，可以同时在多个 fuel 层；代码从不按层归一化。所有层统一 n，不能直接传各层 n_k 套强化界。

## 稀疏算法与残差

每层 u 是原 nu 加已完成高层的截断 Reset 入流。n=1 直接物化 u；n>1 先 t=B u、delta^(2)=t，再在 Flow 目标集合 J 上推进 delta=t+B delta。只在最终物化一次 u+delta，随后一次 Reset scatter。全图完成后单独扫描全部 Flow 和 Reset 边，计算真实 r=nu+A^T lambda_hat-lambda_hat，不用相邻迭代差代替。

令 K=max(fuel)，C_K=K+1/(1-kappa)。返回：

- posterior_state_error_bound=C_K||r||_1；
- 有正 Flow 边时，uniform_state_error_bound=C_K kappa^n；
- 全图没有正 Flow 边时，直接用精确零尾界并标 ZERO_FLOW_EXACT，完全跳过 n 轮与幂计算；未宣称 0=kappa^n；
- 其他情况标 COMMON_N_KAPPA_POWER。每层完整 u 和实际残差坐标单独保留。

代码检查非负残差及强化尾界；真正执行后才可获得这些检查结果。本次没有执行。

## 复杂度与运行时计数

N 为节点数，L 为非空层数，E_raw 为原始 edge 槽数，E_F/E_R 为合并并去零后的 Flow/Reset 非零边数。不能把归一化的 E_raw 开销偷换成规范边数。

prepare 仅排序非空 fuel 标签。通常字典索引模型下初始化为 O(N+E_raw+L log L)，不扫描 0..K；Python 哈希、精确比较及 Fraction 约分的 bit 成本另计。

solve 的 Steps 保存明确代码循环计数：

- Flow multiply-add 为 (n-1)E_F；n=1 为零；
- Reset unit-add 为 E_R；最终节点加法为 N；
- 完整残差扫描另为 E_F+E_R 次 edge multiply-add 和 N 对坐标加减；
- target_zero_slots、target_copy_slots 是目标字典的实际初始化/复制槽数；
- 非空层、零 Flow 层和增量轮数分别记录。

这些不是全部 CPU 指令计数；规范化、尾幂、范数、比较和 Fraction 内部 gcd/大整数乘除没有伪装成已计尽。除初始化和完整外部 VJP 外，状态算法 arithmetic 成本为 O(nE_F+E_R+N)。E_F>=1 时 O(log n) 尾幂乘法被这个上界覆盖；E_F=0 时已跳过。没有 bit complexity、吞吐或硬件提速结论。

Graph 保存 O(N+E_F+E_R) 稀疏索引；状态迭代与保存的各层向量额外 O(N)。参数输出 O(P)、AD 工作区、模型权重、激活、decoder、图构建和 callback 的全部成本另计。

## 完整参数 VJP 前提

callback 必须提供相同 V/theta/策略/law/费用下的 sum_i lambda_hat_i D_theta T_i，求局部参数导数时 V 与 lambda_hat 固定。b 须含所有共享参数路径；隐式 H^{-1} 的导数不能丢，未除 H' 的 aggregator 导数不是该 b。

参数维度和 exact scalar 检查不验证 b 完整性、B_b 上界、前向值精度或 callback 副作用。若 b 有误差 epsilon_b，须另加 ||lambda_hat||_1 epsilon_b；参数化 nu 和额外初始风险层也须另接。参考实现不反传有限迭代器，不把这样的导数与固定点导数混同。

## 独立自检源码

8 类图、21 次正例 solve：Stop、零 Flow、多层 nu、kappa=0、n=1、重复 Flow/Reset child、Flow→Reset→低层、同层 cycle、稀疏 fuel 空档与两个 sharp 边界。

预期 dense A 直接从原始边精确累加，未调用参考实现的 normalization/action。独立 Fraction Gauss-Jordan 解 (I-A) 及其转置，另用 dense 全向量层 Neumann 迭代核有限截断。两维有符号完整 b 验证 primal/adjoint 恒等式及误差界。

44 个拒绝例完整保留输入与实际拒绝原因。另检 prepare 后原 list/pair 变更不影响 Graph，以及失败 callback 不重试。额外两个 tiny fixture solve 加上正例，预期成功 solve 调用总数为 23；只是源码计数，未填 actual。大 n=2^31-1 只用于零 Flow，独立 dense 对照也先检零块而跳过循环。

最终活跃代码共 697 行：实现 314 行、自检 383 行。旧测试草稿 blobs 03cad430e06a746f6bba2ed7f7abdeab7c994467 与 8b3904859bf3ef1b339ff0ab83a080f2074e6c09 独立保留；正式 self_check.py 只认 4a34c446d78951cde9de87378ecde1c7eef44d34。相对 8b390 仅新增两条逐 case 的独立 dense primal/adjoint 原方程检查，防止两个 oracle 的共享错误在对偶等式里抵消；图和全部负例未改，实际断言数仍在执行后计算。

## 保全与未执行范围

本包由不可变 UTF-8 blobs、父原文、两次完整 Git FETCH 返回封套、manifest 和读回索引组成。没有声称本地目录或 ZIP 已写成。所有实际/根审 flags 为 null/false。root 后续可以据精确索引独立恢复、审阅和运行；本轮不创建 workflow 或启动 CI。
