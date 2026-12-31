# D=2 第二联合核与终止计数律相容性 V1

状态：SOURCE_ONLY。新源码、测试、格式化器、编译器、AST、数值参考、模型及 provider 均未执行。本稿是作者推导与源码合同，尚待 ROOT 独审和 Runtime 资格执行。

## 1. 闭合的问题与实际接口

现有 D2 控制器包 f65d3c2d550409ca2e0021c4f64c5a3762309226 会验证第一联合核的可见边际，却不含完整第二联合核。其 OUTPUT_AND_COST_SCOPE_V1_ZH.md（dd9a86782a13db6c08949eefc753faba78e78746）因此把“task 的第二阶段终止 count law 是所声明潜在模型的正确边际”列为外部前提。

本包新增 solve_research_terminal_kernel_history_controlled_v1(task, calibration, second, control)。它先检查全部第二核及精确相容性，随后在同一不可变 task/calibration 借用上调用一次原 solve_research_calibrated_history_controlled_v1，将实际返回的计划封装进私有字段结果。没有复制求根、NDU 备份、占用计算、策略枚举或另建 actor。

原 D2 结果的字段是 public，因而不能接受任意 caller 提供的旧 plan，再附一个 true 或摘要宣称完成绑定。新入口不接受旧 plan；新结果及相容性对象无公开构造器、可变 getter 或反序列化入口。plan() 只返回共享引用。由另一个实例克隆出去的旧 plan 不能装回这个封装。

无需修改原 D2、占用、moment、Cell 或 WorkControl 源码。接线只增加五个 Rust 文件及明确的 lib 导出。完整 before/after lib 是“已接受占用 lib + 冻结 D2 导出”的确定性合成基线；它不是当前仓库 HEAD 的冒充快照。

## 2. 有限输入与完整标签

沿原任务上限：每个菜单宽度 1..4，终端原子总数不超过 128，每个 count law 的总数 C 在 1..10^9，允许单个计数为零。原 task 的 label、loss、output contract、cost contract、参数及有序布局均经过原验证器和占用 binder。

第一阶段沿原接口：
- 隐状态 i,j 有 n 个，1<=n<=4；
- q1 在 1..20，Q1=2^q1；
- B_i 非负整数，sum_i B_i=Q1；
- T_a[i][j][y] 非负整数，每个实际 i 的 sum_{j,y} T_a[i][j][y]=Q1；
- 不活跃维度和 padding 均为零。

新输入固定保存 4*4*4 个可见行 (a,y,b)，每行完整保存 S[j][k][z] 的 4*4*4 数组，不按概率分母或隐状态编号扩展循环。第二终态隐状态 k 有 m 个，1<=m<=4；q2 在 0..20，Q2=2^q2。q2=0 明确允许，表示分母 1 的确定性核。

每个实际 (a,y,b) 和每个实际 j，都要求 sum_{k<m,z<Z(a,y,b)} S[j][k][z]=Q2。采用从 Q2 逐项 checked_sub 的归一化，不先累加潜在过大输入。所有 inactive j/k/z、可见行及标签 padding 必须为 0/None。即使 B、W 或整个历史质量为零，也不跳过核行验证。

每行四个 label 槽复用 ResearchMomentTerminalV1，逐字段等于 task 的同序终端，包括 observation_id、count、terminal_loss_ticks 和 output_contract_digest。不活跃槽必须 None。比较通过后，原 task 验证已保证 id 长度不超过 64；因此摘要编码不扫描未受界的错误标签。

第二核的 j 与第一核的 next-latent j 使用同一数组轴约定；(a,y,b,z) 的实际标签取同一个任务。这个数组约定和绑定会被完整记录，但接口没有从真实世界自动识别 latent 语义轴的能力。

## 3. 精确相容性定理

固定第一动作 a 和可见观察 y，定义整数：

W_jy = sum_i B_i T_a[i][j][y]，
M_y = sum_j W_jy，
A_z = sum_{j,k} W_jy S_{a,y,b}[j][k][z]。

原声明模型中 P_hat(j,y|a)=W_jy/Q1^2，因此 P_hat(y|a)=M_y/Q1^2。第一阶段占用 binder 已逐项证明这一可见律与 task 的观察计数比例完全相等；不兼容输入在本入口中先失败。

对 M_y>0，条件终止可见律为

P_hat(z|a,y,b) = A_z/(Q2 M_y)。

task 在同一 (a,y,b) 提供 C_z/C，其中 C=sum_z C_z>0。对每个实际 z 比较

A_z * C == C_z * Q2 * M_y。

两个分母均为正，故这组整数等式当且仅当两条终止条件概率律逐项相同。不执行除法、舍入、浮点转换或近似后验；归一化保证 sum_z A_z=Q2 M_y。零计数项仍需 A_z=0。

条件律不必是 dyadic。例如 Q1=4、B=[1,3]，令 T 的第一旧状态给 (j0,y0)=1、(j1,y0)=2、(j0,y1)=1，第二旧状态给 (j0,y1)=4。则 M=[3,13]。第二核按 j0 确定输出 z0、j1 确定输出 z1，Q2=2。y0 得 A=[2,4]，精确对应 task counts=[1,2] 的 1/3、2/3。不能沿第一边际的 dyadic 约束错误拒绝这个合法条件律。

各第二动作 b 的整行 S 都检查，随后原控制器枚举同一完整可见策略。策略第二动作仍仅索引 (a,y)，绝不向 actor 传递 i、j 或 k。因此每个被枚举策略在所有正质量可见历史具有与原 task 相同的第二终止可见律。

## 4. 零质量历史

M_y=0 时，由非负性有所有 W_jy=0，故 A_z=0。不存在可由该声明模型定义的条件后验；0=0 不被记录为通过了一条条件概率等式。

实现仍先验证该历史所有第二动作的标签、完整 S 行和 padding，并进行有限的整数收缩，保留 M=0、A=0 的联合质量。结果 checked_rows 将这类行单列为 zero-mass，positive-row equations 不增加。task 的计数律仍按旧 task 合法性要求检查，但新结果不为此处任意 counterfactual 条件律提供额外证明。

真实律进入一个近似零质量前缀的概率差仍属于原路径 TV 定理的初始律差或较早核替换预算；本检查不新加一步时钟、不删除历史、不伪造真实后验、不把 Unknown 半径变成 Known(0)。

## 5. 整数上界与执行容量

因为 B/T 每行归一化：
sum_{j,y} W_jy=Q1^2；
0<=W_jy<=M_y<=Q1^2<=2^40。

因为每个 S_j 行总质量为 Q2：
0<=A_z<=Q2 M_y<=2^60，
sum_z A_z=Q2 M_y。
因此 W、M、A、条件分母和总联合分母 Q1^2 Q2 都能用 u64 精确保存。实现仍使用 checked_mul/checked_add。

由于 C_z<=C<=10^9<2^30，两侧交叉积最多 10^9*2^60，严格小于 2^90，使用 u128 精确比较。最大位宽资格项取 q1=q2=20、单一结果 count=10^9，交叉积实际超过 u64，但处于上述 u128 界内。

固定输入第二核包含 4096 个 u64 和 256 个可选标签槽；本模块不增加无界 Vec，也不按 Q1、Q2、计数或训练样本数循环。旧 task 的 Vec 先由旧 binder 验证受界，旧 D2 的最多 1024 策略输出容量不变。Rust ABI、allocator 字节和完整 host 成本没有用逻辑计数冒充测量。

## 6. 原始输入、时钟与实际输出的绑定

所有第二核输入必须与 calibration 持有完全相同的 ResearchOccupancyBindingsV1。其已有私有字段 Eq 覆盖 cell scope/frontier、encoder、两阶段模型名、联合 outcome schema、calibration lineage/revision、物理/决策 clocks 及各自 at。任何一项不同即在 scope/D2 调用前失败。

每个实际第一动作都经原 binder 得到 canonical scope；这些身份覆盖实际 task、六个参数精确 f64 bit pattern、B/T 全数组、完整可见策略和所有 bindings。结果保留至多四个 scope，inactive 槽为 ZERO。

raw_second_kernel_identity 以有版本的定长/长度前缀编码覆盖 n、m、q2、全部 4096 个 S 元素、全部标签与 padding。它刻意保留完整 k,z 联合核，而不只保存 sum_k 的终止边际。

combined input_identity 覆盖 task_identity、实际旧 D2 返回的 calibration_input_identity、完整 raw_second_kernel_identity 和四个 canonical scope。它没有把运行时 deadline/取消句柄伪装成数学模型输入；work 与 elapsed 单独返回。

两个 S 可以具有相同终止边际，却有不同的 k 联合结构；它们可能给旧 D2 相同的旧 calibration 身份，新 raw/combined 身份按其不同字节分别计算；内容摘要不被解释为真实性认证。所以后续自然校准证据若只指向旧模型名或旧 calibration_input_identity，仍不能据此证明针对这份实际 S 的误差半径。本包不作这种推断。

## 7. 对原条件 NDU 结论的贡献与剩余前提

在本入口成功且使用冻结依赖的条件下，原声明任务与新提供的完整两阶段模型之间缺失的第二终止 count-law 相容性已经由精确整数检查闭合。原 D2 的值包围、逐策略占用半径和池内 regret 仍由原代码计算，结果从同一次真实调用封装，未重新实现另一套求解器。

这仍不是自然样本校准证明、真实物理模型身份验证或多模态 encoder 信息充分性证明。摘要绑定字节，不认证内容为真。联合 TV 半径必须针对这份实际 S 和完整共同 outcome/费用/失败语义，在所需同一置信事件上成立；共同 clock digest 也必须由外部证据支持实际物理映射。

task 的终止 loss 和 output contract 描述可见标签 z 的价值。若真实终止损失或随机费用还依赖没有纳入 z 的 k 或别的变量，这些语义没有被本合同自动补齐。完整 S 被保留并不等于实际遗漏的费用已经计价。

原计划 physical_calibration_verified=None、full_host_cost=None、authority=DENY_ALL 保持原义。没有新 CellKernel 调用、decoder、provider、训练更新或 owner dispatch。

## 8. 显式组合预算

WorkControlV1 不持有共享累加 counter。新入口为一次完整组合调用拥有自己的累加账本，不能仅凭共享 control 宣称全局累计。

每次 canonical bind 前先预留 378 个语义单位；最多四次，共 1512。调用原 D2 前，预留冻结源码成功上界 2,004,526 再加一个可能的失败数值 checkpoint，共 2,004,527。所有子调用复用同一个原始绝对 deadline 和取消句柄；不重新构造 control，不退还预留。

原 D2 返回成功或失败时，其报告的内部 counter 单独保存并核对不超过预留；不再次把它加入总预留造成双计。此后检验实际 plan task_identity，并封装共同身份。一次成功或失败均返回已发生的 started/completed 与账本，失败不返回半份相容计划。

新模块自身语义 checkpoint 上界为：
- driver 入场、至多四个第一动作及最终返回：6；
- 64 个可见槽 + 256 个标签槽 + 4096 个 S 槽：4416；
- 第一阶段 W 收缩：至多 256；
- M 累加：至多 64；
- 实际 history/action 行：至多 64；
- 第二阶段 A 收缩：n*m*终端原子数<=16*128=2048；
- 正质量交叉等式：至多 128；
- 检查收尾：1。

合计最多 6983。本次组合 budgeted_operations 上界因此为
6983 + 1512 + 2,004,527 = 2,013,022。

这是同一次入口内的组合上界，不是多个独立入口复用同一 control 后的生命周期累计；跨入口批处理仍需调用方的实际累计管理。局部语义单位包含有界比较/摘要/行内总数工作，不声称等于机器指令。预算预留不足时先失败，不进入对应子调用。下游源码版本改变必须重新证明其上界，调用后核 counter 本身不能替代入场前的源码界。

## 9. 可审边界与下一步

本包附原 D2 完整 39 件冻结包、合成 before/after lib、完整新源码、追加片段和 unified diff。逻辑审阅组为：API+driver 284 行；整数验证 131 行；独立测试及 fixture 372 行。Rust 新增 787 行，lib 增量 11 行，共 798 行；文档和元数据另列。

14 个测试源码项共规划 26 次新入口调用，其中 9 次应调用旧 D2（8 成功、1 旧 D2 失败）。包含最大维度 1024 策略、128 原子任务；所有执行计数目前为零。ROOT 先逐字独审，Runtime 才可按冻结依赖做格式化、编译和限定资格测试，并另存实际结果。

原 UNKNOWN 作业、provider 访问边界、其他未闭合研究前提完全不由本声明模型相容性结果推翻。
