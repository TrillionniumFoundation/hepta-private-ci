# 固定存储家族统一界：来源绑定与执行协议

## 1. 目标与边界

uniform_bounds.py 给出固定 rank-two、固定父权重、固定行索引、固定舍入顺序的一维存储家族能量上下界。THEORY_ZH.md 已给出条件定理；本协议把定理中的六个平方范数、C/D、理想全域下界 L、已实现候选能量 U 和该候选的 stored-u 连接到已冻结材料。

本实现不构造新候选，不重新读取旧或新 candidate NPZ，不运行 packet decoder、优化器、模型 forward、SVD 或 inverse GELU。U 继承已经完成的 strict 精确范数核验；L 继承已经完成并独立审阅的固定理想家族全域求解。当前新工作是来源核验、必要数组解码、精确范数/Gram、统一误差界与其成本。

全域对象是 THEORY 所定义的有限 nearest-even、逐步乘加、保留次正规数的固定存储流水线。不同基、不同 gauge、不同父权重、不同约束或任意 F32 权重集合都不是本次优化域。给出家族下界和候选次优差上界，不称精确求出了所有 F32 参数的最优值。

## 2. 请求结构

uniform_adapter.audit(request, trace={}) 接受精确四键：schema、source_roots、artifacts、dimensions。schema 为 hepta.uniform-storage.request.v1。

source_roots 恰含 original、global、strict 三个绝对源码目录。三组冻结身份为：

| 角色 | 清单 | SHA256 |
| --- | --- | --- |
| original | JOINT_SCALE_SOURCE_MANIFEST.json | ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d |
| global | GLOBAL_FREEZE_V1.json | c3dc7e2f3fcec8e61c1a37c14bab3b1a90846e2fee50cef81acaf4c9ca4964fa |
| strict | OPTIMIZED_STRICT_FREEZE_V1.json | a982c6b42596db81f004e5be633d1ff3f4503be83dfbfadb10f79125ab6d9585 |

三组分别有26、26、18个源/资格文件；全部70项及三清单都重新核验。global 内的 packet.py、coefficient_model.py、scalar_global.py、run_global_candidate.py 必须出现，且由完整固定清单绑定。只读取旧源码证明流水线身份，不执行这些旧构造器。

dimensions 恰含 feature、selected、constraints。此次固定家族取 d=768、m=764、n=42；实现允许控制用5≤d≤768、m=d−4、0≤n≤43，并将 arange(4,d) 的 int64 字节身份与新 manifest 的 selected_rows 核对。

artifacts 恰有下表十项，每项只有绝对 path、整数 bytes、完整小写 sha256。单文件上限128 MiB；JSON与源文件读取上限4 MiB。禁止符号链接文件与不一致的大小/摘要。

| 角色 | 文件与用途 |
| --- | --- |
| input | 原 LAYA_GELU_INPUTS.private.npz |
| analytic | 原 JOINT_SCALE_ANALYTIC.private.npz |
| coefficients | 新 FIXED_COEFFICIENTS.private.npz |
| input_manifest | 原 GELU_INPUT_MANIFEST.json |
| analytic_manifest | 原 JOINT_SCALE_CANDIDATE_MANIFEST.json；不读其旧 candidate NPZ |
| candidate_manifest | 新 GLOBAL_CANDIDATE_MANIFEST.json；不读新 candidate NPZ |
| global_public | 新 GLOBAL_PUBLIC_RESULTS.json |
| global_witness | 新 GLOBAL_SOLVER_WITNESS.private.json |
| strict_public | 已完成 OPTIMIZED_STRICT_PUBLIC.json |
| strict_witness | 与它关联的 OPTIMIZED_STRICT_WITNESS.private.json |

## 3. 三归档、十成员与未解码内容

| 归档 | 仅解码的成员 |
| --- | --- |
| input | base_w1、base_w3、head |
| analytic | C、D、original_selected_head |
| coefficients | a0、a1、v、w |

每份归档先核完整文件 SHA，再核完整 ZIP/NPZ 成员 roster，随后从同一已核字节流以 allow_pickle=False 只取上述成员。成员名不允许目录或路径，禁止重复成员，至多256成员、声明解压总量至多256 MiB。每个 manifest 数组记录须为受限 shape/dtype/SHA；元素至多768²、维数0至3。

使用的十个数组逐一重新核 shape、dtype、C序字节 SHA 与有限性，并设为只读；完成数学计算后再次核十个数组身份。未使用成员由完整归档摘要与完整 roster 绑定，但本次不解码、不声称重新核验了它们各自的数组字节 SHA。

成功时恰三次 np.load 调用和十次成员读取。processing attempt、np_load_invoked、np_load_returned、members_attempted、members_completed、used_identities_qualified 分开记录；ZIP或文件摘要门拒绝不是一次已经执行的 np.load。

## 4. L、U、u 与同一个数学家族

完整 original artifact 表须在 global freeze、global public、strict freeze 和 strict public 中一致；完整 new artifact 表须在 strict freeze 和 strict public 中一致。当前使用文件与相应表逐项匹配，global manifest 的 coefficient archive、solver witness、候选与两个 packet 身份也交叉绑定。

strict witness 的 public 字段与 strict public 去掉 private_witness_sha256 后相等；该 SHA 必须等于 witness 的完整文件摘要。witness 的 original/final 十字段记录须分别等于 global manifest 两张表；parent_id 为原十字段身份表的规范 JSON SHA。十字段均须为 F32，另外八字段身份必须保持。

strict witness 的 source_and_input_before 与 source_and_input_after 两张完整表，须同时等于从三组已核源清单和 strict freeze 原/新 artifact 表构造的90项预期身份表。这包含过去已经验证、但本次无需重新读取的旧/新 candidate、packet、旧结果等身份。继承身份的比较不冒称本次重新读取了全部旧文件。

U 使用 witness.exact_norms.joint_update_squared 的精确十六进制 Fraction，且须等于同 witness 的 body_update_squared+head_update_squared。strict 已完成状态、六组严格准入、六组 argmax、head 位绑定、原八字段保持、精确范数计数与源码身份都要通过。此 U 是同一有限流水线候选的存储能量上界，不来自 F64 显示值，也不是重新构造候选得到的量。

L 使用 global public.scalar.global_lower，须等于 solver witness.solver_answer.global_lower。上下界、gap、stored-u 的理想能量也交叉一致。solver 的 full_positive_domain_covered 和 truncation 对应标志必须为 true，公共 domain 必须与 witness domain 相等；窄域结果不能冒用为整个0<u≤1的下界。

u 将公共 u_binary64 按精确 binary64 实数转为 Fraction，须等于 global witness.u_binary64_exact；构成单成员 F64 数组后的 SHA 还须等于 candidate manifest 的 u 身份。此操作仅核对一个 scalar 身份，不构造权重候选。

## 5. 精确几何与两类 head

固定系数 a0/a1/v/w 必须为指定维度的 F64；C/D 为 n×m 的 F64。w 必须逐位等于 analytic.original_selected_head 和 input.head[selected_rows]。这核验已冻结的存储 F64 方向，不在这里重新计算 effective head。

原 input 的 base_w1/base_w3 按既有原参数映射的 F32 转换语义复制，完整两个 F32 缓冲区的 shape/dtype/SHA 必须等于 global manifest.original_fields。parent_body 是这些原始 base_w1 选行的精确平方范数，parent_head 是原始 base_w3 选项的精确平方范数。它们不是全矩阵范数，也不是 effective head 或 w 的范数。

精确整数算法直接解码 IEEE 字：F32 用2^-149单位，F64用2^-1074单位；次正规数的整数为尾数字，正规数为补隐含位后的尾数左移 exponent−1，负号直接作用于整数。平方和与点积在整数上完成，最后分别除以2^298或2^2148并约分。signed zero 的数值为0；源身份仍保留原始位。

三个 F64 向量的完整3×3 Gram 在同一2^-1074单位下计算；所有交叉项，包括负项，都与 global solver witness 精确相等。w平方和须同时等于 witness.c、solver_answer.c 与 truncation.c。六范数平方恰为 a0、a1、v、w、parent_body、parent_head 六键。

整数及 Fraction 最大16384位；完整操作有 attempted/completed 与最大位数记录。C/D逐元素转为 exact Fraction，随后只调用一次 uniform_bounds.bound_family。没有浮点求和代替精确平方范数，也没有假设 Gram 正交。

## 6. 统一结果与私有内容

核心根据已实现 U 截断可能改进的存储点，再在截断区间两端取每列仿射上包络最大值，给出统一舍入距离上界和固定存储家族能量下界。候选能量 U 与该下界之差，是这个家族内的候选次优差上界。

endpoint_maxima_private 不写入公共结果。适配器仅记录它的个数与规范序列 SHA，并输出核心已有的聚合平方范数/误差常数。数组、权重、C/D和完整端点向量不复制到新的公共文件。

无论上下界数值多紧，结论都不自动扩展到别的 basis、K、gauge、父权重、约束集、整个 LLM 或未给定 decoder 路径。输出/保护条件若定义此固定家族的子集，已有候选在子集内时同一上下界可以继承；实际输出准入由既有 strict 结果单独提供。

## 7. 执行、冻结与费用

唯一入口 run_uniform_operator.py 接受 --request、--freeze、--freeze-sha256、--out。out 必须不存在。执行 freeze schema 为 hepta.uniform-storage.freeze.v1，包含 files 相对源表、request={bytes,sha256}、qualification.passed=true、upstream_source_freezes={original,global,strict} 三摘要及精确 profile。

profile 为 cpus=1、threads=1、memory_bytes=536870912、file_bytes=8388608、cpu_seconds=180、wall_seconds=180、Python3.12.16、NumPy2.3.5、SciPy1.17.0。八执行模块均须冻结；core固定9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd。子进程实际 affinity、soft/hard资源限制、版本和四线程变量再次核验后才进入文件层。

只有一次启动，不自动重试。启动、回收、超时、来源改变与部分算术工作分别记录；普通异常保留 trace，源和使用文件结尾重新核验。硬终止没有结果时记录 partial_child_work_unknown，不能补零。

operator 费用包含整个子进程的导入、JSON和源哈希、三个归档十成员解码、原 base 转换、精确 norm/Gram、统一界、复核与序列化。内部时间是嵌套范围，不能再相加。python_read_bytes 只代表相应文件读取函数返回给 Python 的字节，不是全部逻辑或物理 I/O；两项总 I/O 继续 null。

## 8. 已完成资格与尚未执行事项

uniform core 保留 root 原字节并通过独立资格：7组、29次 API（12成功、17预期拒绝），82个 finite 合成流水线点；独立报告/冻结/执行身份在来源清单中绑定。

适配器与封装25/25控制一次通过。包括三归档仅十成员、完整来源/Gram/u/U/domain拒绝、parent选行与effective方向分离、精确整数与独立Fraction oracle、F32/F64次正规和不同views、晚发生文件改变、partialtrace、固定profile、启动失败/超时/中断回收与成功结果所需三加载十成员计数。tiny fixture 的源摘要仅在测试进程内替换；另有控制验证生产 pin 会拒绝 tiny 源链。23项旧 storage-gap 控制未重跑。

新 uniform 入口还真实运行过一次 operator→CLI 非法schema拒绝控制：真实导入和资源profile通过后在文件层 validation 拒绝，文件层引用读取、NPZ、几何与 uniform计算均为0；这不是实际 uniform 审计，也不是 mock。

本子任务没有解码真实 NPZ。实际请求与执行 freeze 由 root 在独立审阅此包后建立，再进行一次实际只读计算；当前source freeze不代替该步骤。
