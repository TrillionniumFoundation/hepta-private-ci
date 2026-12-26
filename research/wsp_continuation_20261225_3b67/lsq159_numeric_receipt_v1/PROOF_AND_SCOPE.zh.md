# LS159 只读数值回执：证明、接口与范围

## 1. 本切片的结论边界

本目录准备一个只读 Python 标准库模块，接收已经封存的固定 λ 输入、原请求、完成回执与工件读取器。它验证内容之间的身份关系，并对实际返回的 1,272 B residual δ 计算精确证书。它不是求解器、Runtime provider、任务质量门或回滚执行器。

所有结果固定保留 decision=null、quality_evaluated=false、adoption_authority=null、production_eligible=false。即使数值证书成立，也只说明声明的、已经编译为 F64 的二次目标上的可行性与次优性上界。原合同没有 gap ε 门，不能自设一个阈值将候选自动接受或拒绝。

当前资格只使用合成记录。fixture 的 kernel 字节明确不是可执行文件，MemoryReader 不连接服务。origin=synthetic_fixture 不得改称 owned HIA 实测。完整 53 维原生 LDL 核尚需其自己的源码、预算、Core/native 资格及可信终态；本模块不会填补这些证据。

## 2. 原始二次目标和精确常量

三个 53 维块组成 159 个 residual 坐标，目标为

F(δ) = c + Σ_a (δ_aᵀ G_a δ_a − 2 b_aᵀ δ_a)，且 Σ_a ||δ_a||² ≤ R²。

G、b、c 都指原文件里有限 IEEE binary64 字的精确有理值。G 已由原 gram.py 完成对称化和 1/65536 ridge 加法；这里不重建理想实数 Gram，也不重复添加 ridge。

固定常量：

- m = 1/131072；
- R = 708199901541993/1125899906842624；
- reservation = 1099511627775/1099511627776。

reservation 只用于原优化器搜索工作半径。最终证书检查原 R，不把工作半径擅自变成新的证书限制。原 solve.py 的 exact_spd_certificate 与 solution_certificate 是数学来源；exact.py 实际负责 teacher/decoder，不是该证书的定义文件。全部来源原字另存 reference/，由 SOURCE_ORIGINS.json 绑定来源路径及 SHA。

GRAM.json 的完整 binding.fit_constraints 必须与管理员提供的合同规范 JSON 相等，不只检查上述三个字段。合成 fixture 另有明确 synthetic 字段，不冒充真实训练清单。

## 3. F64 与字节布局

输入 68,696 B：G[3,53,53] 的 67,416 B，随后 b[3,53] 的 1,272 B，最后 λ 的 8 B；全部 C-order、little-endian binary64。workspace 为 13,144 B；实际输出是 1,272 B 的 residual δ[3,53]。

解码逐字使用符号、指数、尾数，直接构造 Fraction。正规数为带隐藏位的整数乘 2^(e−1075)，次正规数为尾数整数乘 2^(−1074)。拒绝指数全 1 的 NaN/∞。正负零在数值对称检查中相等，但 lambda_hex、原请求输入、工件 hash 和候选身份仍严格区分其原字。

λ 必须有限、非负，而且必须与原调用最后 8 字节完全相同。三个 G 块按 Fraction 检查数值对称。λ、输入和输出均从已绑定实际 buffer 读取，不能以 host 预期向量替代。

现有 decoder 直接存储 residual δ，再按 parent + δ·φ 计算分数。这不是对另一份 159 维 θ 的增量。未来若改为写 θ′=RN(parent+δ)，必须对实际 θ′−parent 重新核验；本模块没有这个模式。

## 4. 正定性证书

对每块 M_a=G_a−mI 做无主元精确 LDLᵀ 分解。按固定行列顺序计算：

D_i = M_ii − Σ_(k<i) L_ik²D_k；
L_ji = (M_ji − Σ_(k<i) L_jk L_ik D_k)/D_i。

每个 D_i 必须严格正，且保留的 Fraction 分子和分母不超过原 MAX_BITS=16,384 位。超限直接终止认证，不截断、不夹紧，也不把数值近似 pivot 当精确证书。完整 L 的严格下三角与 D 都包含在回执内。

若全部严格正，则每个 G_a−mI 正定，进而 G_a ≽ mI。后文使用较弱的非严格谱下界 m，因而不会放大结论。

## 5. 原坐标残差、球与 gap

先计算 S=Σδ_i²。若 S>R²，结果为 NUMERICAL_INADMISSIBLE / EXACT_BALL，不输出一个可能因负松弛而无效的 gap。该状态仅是已声明数值可行域上的失败，不是模型质量 REJECT。

若 S≤R²，令 H_a=G_a+λI，r_a=H_aδ_a−b_a，Q=Σ||r_a||²。全部用原 F64 字的 Fraction 值重新计算，不读取原生核内部的舍入残差。返回

gap = λ(R²−S) + Q/(m+λ)。

证明：对任意 λ≥0，二次目标球约束的 Lagrange 对偶下界是
d(λ)=c−λR²−Σ b_aᵀH_a^(-1)b_a。
对实际 δ 展开平方可得
F(δ)−d(λ)=λ(R²−S)+Σ r_aᵀH_a^(-1)r_a。
由 H_a≽(m+λ)I，可将最后一项上界为 Q/(m+λ)。最优球内目标 F*≥d(λ)，故
0≤F(δ)−F*≤gap。

此结论不要求 λ 是最优乘子，也不要求残差为零或互补松弛。正 λ 与球内点会产生正松弛项；大的 gap 仍是有效但可能很松的数值上界。fixture 显式覆盖 gap=8192 仍不得产生质量决定的情况。

## 6. 实际记录绑定与信任边界

模块不接受路径并自行寻找候选。外部管理员/受信记录加载器必须提供封存的合同、GRAM/c、原 intent/done 字节和只读 reader.get(reference, kind=...)。

核查顺序包含：

1. 完整合同键集、原约束、原 GRAM/c 的字节数和 SHA；
2. 原 intent/done 的精确 pin，原 request/session/plan 与唯一 role/function/三个 buffer 参数；
3. done.request_sha256 等于按 Runtime 规范序列化的原 intent 摘要；
4. termination_confirmed=true、status=returned、整数状态字、原 artifact/generation/lease；
5. kernel image bytes、完整 metadata 规范摘要和函数名；
6. 三个实际捕获工件的 argument、种类、extent、SHA、原 lease/artifact/generation/function metadata；
7. 实际 readbuf 与原调用输入逐字相等；成功输出直接成为候选；已完成非零状态须保持原输出哨兵不变；
8. 在数值核验后，逐个重读 kernel 和三个 buffer，要求字节及完整 metadata 的规范 JSON 都相等。

metadata 使用规范深副本和规范字节比较。因此 bool true 变成 int 1 不会被 Python dict 的数值相等掩盖。

以上是内容关系验证，不能独自证明调用服务器身份、HIA 编译源码到 image 的对应关系、原生地址不别名、服务权限或某个原始进程真的可信终止。合同 expected pins 和只读加载器必须来自已有受信 owned journal/管理员层。模块明确输出 service_authentication_performed_here=false、kernel_source_to_image_relation_proved_here=false、buffer_aliasing_proved_here=false，不把自声明 origin 当执行证明。实际接线必须在这些外部门全部成立后提供记录；本次不注册新 provider。

## 7. 失败与权限

- NUMERIC_CERTIFIED_PROPOSAL：原球可行，精确 SPD、r、gap 都已构造；仍无质量或采纳决定。
- NUMERICAL_INADMISSIBLE：实际 δ 超出原 R 球；只报告数值不可行。
- NUMERIC_REFUSED：可信完成记录带非零核状态，且实际输出保持哨兵原字；不计算证书。
- NOT_EVALUATED：缺失或不合格的字段、pin、数值域、精确正定条件等，不能当作模型 REJECT。
- UNKNOWN：原执行未确认终止、原 readbuf 被改、已完成拒绝却写输出，或数值核验前后工件变化。即使早先已算出证书，after 失败也覆盖为 UNKNOWN，保留 prior_status 供诊断。

这些状态都不返回 rollback、inverse 或 close 指令。未知调用如何恢复，仍由原生命周期/原 intent 机制负责，不得在本模块中换 key 或重新调用。

## 8. 有独立答案的合成资格

预声明 14 个 unittest 方法、17 次只读 receipt review，均是合成内容。数学成功控制包含零解、带固定 λ 的对角精确解、一个嵌入 53 维块的非对角 2×2 精确解、非零残差、原半径边界以及 signed zero。答案直接写成独立手算 Fraction，不调用被测模块计算期望。

具体数学例：

- G=I、b=δ=0：S=Q=gap=F=0。
- G=I、b₀=1/4、δ₀=1/8、λ=1、c=1：S=1/64、r=0、gap=R²−1/64、F=61/64。
- 首块左上 [[2,1],[1,2]]、b=δ=(1/8,−1/8)、λ=0、c=1：S=1/32、r=0、gap=0、F=31/32，其余维度为单位对角。
- G=I、b₀=1/4、δ=0、λ=0、c=1：Q=1/16、gap=8192、F=1；仍不授质量决定。
- δ₀=b₀=R：恰在原球边界；随后那个 F64 正数明确在球外。这里没有搜索或选择真实候选。

拒绝控制覆盖 G−mI 的零 pivot、实际候选 NaN、原请求摘要错误、after 的 bool→int 类型变化、原终态未知、拒绝输出被写、实际 readbuf 被改和 generation 布尔冒充整数。

MemoryReader 刻意返回共享 metadata 对象，after 测试因此同时检查 snapshot 深复制和完整 JSON 类型身份。失败输入重新生成相应合成 pin，目的是触发内部关系门；不是篡改真实资料后宣称来源成立。

## 9. 资格资源和留档

资格代码固定 -I -S 标准库执行，独立目录 run_q1 create-only、一个 operation_key，不自动重试。提议资源为 1 CPU、256 MiB、nice 19、H 外层 60 秒；内部 wall alarm 50 秒，CPU soft/hard 45/50 秒。内部 alarm 解除后的记录写入仍受外层监督；不把内部 50 秒称整个流程的绝对上限。

执行前须有独立根审批准文件，精确绑定 protocol 与 FREEZE。读取并重核全部 16 个冻结源/协议/证明/参考文件；加载新模块和 fixture，但不导入原 solve.py、Torch、NumPy 或 HIA 服务。资格仅进行合成精确数学与内容校验，真实 model/Core/native/owned/BP/teacher/TEST 调用各为 0。14 方法、17 review 与实际 CPU、wall、RSS、store read 计数分别留存；fixture store read 不计为 owned 调用。

每次 review 的完整输出证书与输入摘要留在 REVIEW_RECORDS.json，测试断言和失败原文留在 unittest.txt，RESULT.json 保留完整 source before/after、执行环境和终态内部标志。可信进程终态仍由外部原 job 状态单独收集，不能只根据脚本 stdout 认定成功。总输出限定 32 MiB。

runner 在自己的进程内将整数十进制转换限额设为 100,000 位，覆盖原 16,384-bit Fraction 的序列化。模块不修改调用方全局设置；其他集成若缺少这一环境条件，只能失败关闭为 NOT_EVALUATED，不能截断证书字符串。

## 10. 尚未闭合的接线

本切片不会证明完整核可运行。当前完整 53 维 Core 核受到既有 10M steps 上限约束；只有原生算术已通过的资格不能代替完整 LDL 核的服务预算与终态证据。本目录不修改该预算，不构造伪造的 actual receipt。

未来的受信 loader 还要绑定原 kernel source/compiler/image、原 owned 操作 key、完整 actual buffers、原 request/lease/可信终态以及源前后身份。只有这层完成后，才能将 origin 标为 recorded_owned_receipt。数值证书后仍需独立的训练/验证数据分区合同、任务质量门、候选到真实参数写入的精确关系与事务恢复权限。当前 ACT2 的 9,988 B / 72 行 / 三固定 profile 质量路线不能直接替代 NDU159 评价；本次不会扩展它。
