# guard48 原字 dyadic u512 源码独审

## 结论与身份

结论为 **源码审查通过**。本审查允许进入另行批准的有界源码生成准备；它不授予 Core 编译、SDK、VM、native、真实数组或生产接纳权限。

被审树为 `50a2ac7a954eda99fcee22bb63456cac348ccea8`。SOURCE_FREEZE 为 5,037 字节，SHA-256 `d1f912ca67cb09354dae31878c48964d0859ae0339075a3f1bf96a4196bfd83b`。新 author 为 19,660 字节，SHA-256 `89c8365897aa6ab575d2a4e119924d217ea42de0c4801959cc4068e00b7512c3`；packet 为 2,275 字节，SHA-256 `be3e187fd0c72b4d0ad48f5e3071c560cabbca06214e23adf1e3d564b8c2a540`。22 个交付叶子的原字身份均已核定；不把其中每个旧文件说成重新完成全部语义验证。

## 原字解码与资格域

F64 使用符号位、11 位指数和 52 位 fraction。normal 写成带隐藏位的整数除以 2^(1075-e)，subnormal 写成 fraction/2^1074。允许幅度使 e<=1039，因此 select 两侧预求值也不会使 1075-e 下溢。F32 检查使 e<=143，150-e 同样非负。raw F32 值先限定为 u32，并把绝对值限定为 2^16；NaN、Inf 和超幅度字都被拒绝。

规范化只去除 numerator 的因子 2，分母指数减到 0 即止。零内部为 sign=0,n=0,k=0，输入的正负零原字不变。normal 最多 halving 次数为 F64 的 52 次、F32 的 23 次。RMS 必须严格正；mu 允许两种原字零。

行入口的附加范围为指数小于 1023，或指数等于 1023 且 fraction<=9007，对应原 F64 的 1+2e-12 门。后 24 列检查内部非负符号，但不因此证明 posterior 来源或归一化。逐列两行居中用规范 n/k 和相反符号；两种零都按同一数学零处理。

## 保护不等式

令 D=2^53-99。每列的 -s*h*w0 与 s*h*w1 分入 P,Q；先复制 V=P+Q，再将 mu 加入 Q。非零乘积的分母指数必须<=432，mu 也须通过尺度检查；零乘积不引入虚假的高指数要求。

固定尺度 2^432 上严格比较：

`D*P_scaled >= D*(Q_scaled+mu_scaled)+99*V_scaled+1`。

加 1 保留原正 underflow 小量的整数向上取整；N=0 仍拒绝。没有删除 TINY，也没有把原两个实际 F64 dot 换成一个。核实现的是精确 signed-lower 公式，原 F64 输出与误差检查仍须保留。

域内 P_scaled,V_scaled<2^456，Q_scaled+mu_scaled<2^457，两比较边及中间非负量<2^511。它是无符号 512 位幅度，不是带符号 i512 范围。

## 原父预算和辅助函数

当前与原 parent 都须逐列居中，故两行物理 RMS-L1 正好等于每列 `2*r*abs(w1-p1)`。源码按最大分母指数对齐原 F32 dyadic，按符号求绝对差，再乘原正 RMS 与 2；没有先作 F32 减法，也没有把候选重设为 parent。

零差可以直接返回，但仍先检查有限、幅度、居中和 RMS 正性。非零差要求选定对齐指数加 RMS 指数<=432。非最小网格可以保守拒绝有抵消的输入，语义为“不支持”，不是原预算失败。总成本<2^472，最终与 `4*2^432` 精确比较。

Fn 构造器文本与原 author 完全一致。旧 Core 前九函数为 zero_words、set_u64、copy512、get32、put32、add512、sub512、cmp512、mul_u64。新 author 克隆这些固定函数对象，不带入旧 NDU 业务入口。future caller 必须先核整个原 Core SHA；author 的名称与结构检查不能代替来源绑定。

add/sub 按八个 u64 limb 传播 carry/borrow；cmp 返回 0 相等、1 小于、2 大于；mul_u64 按十六个 base-2^32 digit 处理。失去高位的路径返回非零状态，业务入口不会把该输出当完成结果。逻辑左移至多 432 位，拆成至多七次、每次至多 63 位，通过旧 mul_u64 乘以 1<<step。F32 装载只移 0 或 32 位，其余符号/指数提取也在合法 u64 移位范围内。

## 工作区和 ABI

output 先清零；十二个 bigint 寄存器占 [64,832)，解码记录最高到 byte 951，写集全在 [0,1024)。budget 的 register8 保持零。输入没有任何 store。format/header 拒绝在清零前发生；其余失败可以改变 scratch，但必须整块丢弃。仅 Core return=0、completed=1 时 math_pass 有意义。

固定 329f borrowed-byte wrapper 在进入 Core 前检查 extent、null、地址加法溢出及含 mutable 范围的重叠。数字检查不能证明任意地址活性，原 owner 仍须提供真实注册缓冲所有权。消费者必须同时检查 ABI status 和 Core u32 status，不能只截取低 32 位。

行输入 816 字节、预算输入 1,184 字节，output 都为 1,024 字节；对应 max_buffer_bytes 为 1,024 与 1,184，均在原上限内。没有新增 opcode、浮点指令或参数写入接口。

## 计数、边界和下一门

每行至多 778 次 mul_u64、12,448 个 base-2^32 步；每预算至多 727 次 mul_u64、11,632 个此类步。这些是静态辅助函数界，不是完整指令数或已测 CPU/墙时。

workload.v2 最多 512 个 case。两表示各 354 行加一预算须分成两个 355-case subject。若完整执行各 subject 的 same-artifact baseline/candidate，计划为 1,420 VM 与 1,420 native case calls、4 次 compile。当前这些新调用均未发生，边界 toy 也不能代替真实 708 行及两预算资格。

后续分别冻结有界唯一 author 调用、派生 Core 审查与类型/CFG/借用/效果检查、实际环境/profile、原字段/parent/RMS/每行 sign/mu/特征原字、真实缓冲与实际终态。原 old24、完整容器、stage/CAS/AlwaysRestore 与实际 F64 consumer 条件都保留。本核不授予正向参数接受权。

本次只有 Git 原字读取、摘要核验、文本审查及已有 Core JSON 结构/函数清单读取。没有调用 author、packet 或数学病例，没有生成 Core，没有 Hepta parse/verify/compile、SDK/VM/native/H process、实际数组解码或 ref 更新。原作者 node --check 只作为继承元数据保留，没有冒称为本次执行。
