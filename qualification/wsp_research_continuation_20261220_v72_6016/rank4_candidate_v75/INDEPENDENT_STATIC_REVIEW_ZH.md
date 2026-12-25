# 固定 rank4 候选诊断的独立静态审阅

## 结论与绑定

结论：**PASS_FOR_ONE_FROZEN_DIAGNOSTIC_EXECUTION**。在下列完整源码、协议和既有输入绑定下，没有发现需要阻止一次既定候选诊断的公式、转置、组顺序、精确尺度或显式乘积计数错误。这是源码及推导审阅，不是候选已执行、精确约束已满足、生产权重范数通过或模型质量提升的证据。

审阅者：`/root/hia_recovery_v72`。阅读两个新源全文及原 `modular_cloud_binding.py`、`cloud_numeric_runtime.py`，核对原满秩结果字段；仅用标准库读取字节、计算 SHA、核对路径闭包。没有导入 NumPy、没有执行 SVD/矩阵运算/模型/训练/HIA，没有重新计算原有限域证明。

| 本次冻结件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| candidate_worker.py | 16282 | fc0c699956ac25a4228c7f8d4ad98de3ec203ce447f7b739f3553169fd9aa050 |
| local_entry.py | 9302 | 2450b53be909f2ace240e5e44c45f98c3c748bd822d9c1bc59ccab2b035eb65f |
| PROTOCOL_FROZEN.json | 10695 | d05e717e469cbd2896decdceef5c493b6b5ec5f318fa657767cb1c7279c36f85 |

27 个 `bound_files` 的实际 size/SHA/规范路径逐件匹配，其中包含原 7 个源、14 个输入、原 protocol、原 rank result/terminal，以及新 worker/wrapper/builder。原 `admit/recheck` 所需读取全部落入 Runtime 的 task-path 集合。审阅时 `actual/` 不存在。

## 数学构造与目标顺序

原 packed 输入按 PRICE32、ACT40 排列，每个样本七个 768 维行。整数路径以 224 行切开再拼接，浮点路径以 32 个样本切开再 reshape，两者都得到列顺序 ACT280、PRICE224 的 $K=[G,N]$，维度 $768\times504$。F32 输入转 F64 本身精确。

记 $B=[B_c,B_p]$、$F_0=[A_c;0]$，目标为
\[
T=\begin{bmatrix}-A_cG&0\\A_pG&0\end{bmatrix}.
\]
若精确实数 $\Delta K=T$，则 $(F_0+\Delta)G=[0;A_pG]$、$(F_0+\Delta)N=[A_cN;0]$。左乘固定 $B$ 后，ACT 响应为 parent，PRICE 响应为 current，和源码的 desired 拼接一致。

原满列秩证明允许理想实数构造 $\Delta_*=TK^+$。它是最小 Frobenius 因子增量；有效四行权重增量也为 $B\Delta_*=(BT)K^+$。任一可行有效增量与该行空间解之差满足 $ZK=0$，两部分在 Frobenius 内积下正交，所以它也是相应有效权重线性约束的最小实数解。这里用的是相同行空间约束，**没有把因子范数当作有效权重范数**。

实际程序只构造上述实数解的数值近似：先把精确整数内积转换为 F64，再对 K 做一次未截断的 thin SVD，并计算 `(T @ VT.T / s) @ U.T`。广播除法沿 504 个奇异值列，转置与维度正确。奇异值全部严格正且有限才继续；描述性阈值不控制截断，不存在第二个求解器、重试或候选搜索。记录重构、两组正交性、约束残差及行空间残差，而不据它们宣称机器最优性。

F64 因子一次转 F32 后重新检查有限性；固定 B 直接保留原 current/parent F32 字节。真实原理想实数目标、数值 F64 构造和落盘 F32 候选三个层次保持分开。

## 精确存储响应与 CPU 参考

`i149` 对每个有限 F32 单词给出严格整数 $2^{149}x$，正常数与次正规数的指数移位正确，并拒绝 exponent=255。负零与正零在实数契约中同为零；后续机器单词比较仍能区分其存储位。

A 与 K 的整数乘积按 $2^{-298}$ 解释；再乘 B 后的全部 4×504=2016 个响应按 $2^{-447}$ 解释。desired 直接取 parent 的 ACT 前 280 列与 current 的 PRICE 后 224 列。候选误差是这些原整数的逐项差，平方和尺度为 $2^{-894}$；`maximum == 0` 才报告严格约束满足。最大误差、平方和的完整整数字符串保留，浮点显示值不替代精确判定；reference 平方和为零时相对误差显示为 null。

四个 CPU 参考均按原 72 个 [7,768] 样本做两次 F32 NumPy 乘法：current rank2、parent rank2、扩维 current rank4、candidate rank4。扩维基线和原 rank2 的单词一致数单独记录，没有假定数学等价必然推出 CPU 运算顺序相同。组目标在原 sample 顺序上仅把 ACT32:72 替换成 parent，与精确路径一致。

这些是低秩分支响应，不含 base weight/bias、非线性、后续电路或模型 forward。NumPy CPU 参考不证明 Pocket4 ROCm 的实际 GEMM 逐位一致，也不提供训练/收益/泛化对照。

## 独立显式计数推导

以下只按源码形状手算，没有执行被审科学运算。

| 范围 | 乘积项 |
| --- | ---: |
| current/parent 各两行 A·K | $2\times2\times504\times768=1548288$ |
| current/parent 各四行 B·(A·K) | $2\times4\times504\times2=8064$ |
| 候选四行 A·K | $4\times504\times768=1548288$ |
| 候选四行 B·(A·K) | $4\times504\times4=8064$ |
| 整数总计 | 3112704 |

13 次构造/诊断 NumPy matmul 的 scalar-product 项合计 526988928；四参考臂各 72 样本、每样本两次乘法，共 576 次及
$72\times7\times(768+4)\times(2+2+4+4)=4669056$ 项。
因此完整成功路径恰为 **589 次、531657984 项**，与 CAPS 一致。

SVD 仅一次，LAPACK 内部迭代与 FLOPs 未计入显式 matmul 项；转换、reduction、哈希同样不冒充已计数，均仍受实际 CPU/wall 限制。每项先 reserve，失败可能留下 conservative attempted 前缀；成功才增加 returns，并且完整结果必须满足 attempts=returns=CAPS。

20 个精确整数输出行的前后事件为 40 条，589 次 matmul 为 1178 条，SVD 两条，总共 1220 条，低于 2048 条 journal 上限。最大显式二进制单文件 U 为 3096576 字节，VT 为 2032128 字节，都低于 4194304 字节上限。整体上限是非 journal 16 MiB 加独立 journal 1 MiB；协议明确分开，没有把两者合称 16 MiB。

## 入口、绑定与产物

资源限制在任务模块导入前设置：CPU45/46、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单核、nice≥15；合作预算 CPU40/wall55，alarm60，协议要求外层 TERM65/KILL grace2。它们是单进程限制，不声称对子进程或聚合资源的额外保证；程序同时禁止创建新进程与网络。

所有 q.bound_files 先校验 size/SHA，再导入任务模块，且核对模块实际 __file__。专属 pycache_prefix 必须不存在，禁止写 pyc。实际 NumPy/stdlib/动态映像由原 Runtime 观察并冻结，完整后再检查来源、浮点环境与单线程池。它不声称环境和 Pocket4 相同。

原 `admit` 保留 72 个 capture、全输入、六因子、base/adapter 身份、原 B 联合秩前提与 marker/qtype 检查；finally 的 `recheck` 加新 bound-files 检查保持原输入/源码不变。新 protocol 自身也前后按冻结 SHA 检查。这里的来源边界是审阅过的固定、自有源与输入，不是任意同 UID 攻击者的隔离证明。

两个 safetensors 包只替换 scorer.1 的 A/B，其他四因子逐字/shape 比较；rank4 容量参数数 3072+16+769+66=3923，原 2379。header 明确隔离诊断、不获生产 loader 批准。自写自读只证明本解析器结构及全字节保存，不额外证明第三方生产 loader 兼容性。

输出 create-only、0600、完整写/fsync/readback，journal 两个 SVD 边界立即 fsync。异常仍保存操作前缀与 terminal；非有限的最终 JSON 数值由 allow_nan=False 拒绝。硬 CPU/外层 KILL、磁盘写入或 fsync 故障仍可留下不完整证据，协议已如实保留此边界，不应把 controller 退出与未写 terminal 推断成正常完成。

## 结果解释的必要边界

`COMPLETED_CANDIDATE_DIAGNOSTIC` 表示固定诊断正常走完；它不等同于 `actual_real_contract_after_F32_storage_satisfied=true`。应同时展示精确残差、F64 数值诊断、F32 CPU 基线漂移和 runtime/terminal 是否完整。若精确残差非零，按原契约报告不满足，不能临时改容差。

生产有效全权重 norm gate、生产 rank4 loader、完整模型状态传播、端到端收益、未见数据泛化均没有在此诊断执行。没有发现本次 scope 内的必修源码问题；对外报告必须继续保留上述限定。

