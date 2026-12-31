# Exact affine lift 核接口 V1（源码待审，0 执行）

公开入口为 `affine_lift.audit_affine_lift(K,P,B,Y,binding,dual=None,stored_f32=None,trace=None)`。三个模块仅依赖 Python stdlib Fraction/hashlib；没有模型、文件、网络或浮点求解调用。

K 为 d×m，P/Y 为 k×d，B 为 k×m。固定 cap：1≤d≤128、1≤m≤44、1≤k≤3；保护计数≤32、目标计数≤12且二者和为m。shape carrier 只接受 exact list/tuple。每个标量只接受 exact int（排除bool）、exact Fraction，或 `('dyadic', mantissa, exponent)` 表示 mantissa·2^exponent；禁止 float/Decimal/NumPy标量。每个规范输入 Fraction 的分子/分母至多2048 bits，dyadic中间移位另有2048绝对指数门。

唯一目标为 `||X-P||F²/2`，约束 `XK=B`，physical mu=1；概率目标不重求。先形成完整 G=KᵀK、q=B−PK、r=B−YK，再一次消元同时求 q/r 的至多6 RHS。消元同时保留行变换；不可达时回查原 G 的左零空间见证及非零 RHS 配对，记录后抛 `UNREACHABLE_EXACT_CONSTRAINTS`。可达时取自由变量0的精确解，rank0同样处理。

返回 optimum、到可行集的最小范数 correction、repaired、精确范数/目标/距离与dual lower/gap。每个 RHS 都核 G 系统，再逐项核 optimum/repaired 的全部原约束。可选 dual 是 k×m 的共同精确向量；不提供时用已求的optimal dual。physical blocks 是对K物理坐标行的完整不重叠分片；同一dual下才按块平方。constraint-column轴拒绝，Gram保留全部约束间交叉项。

## 共同身份字段

binding 必须恰有17键：`schema,version,axis,metric,input_role,parent_sha256,features_sha256,protection_sha256,objective_sha256,constraint_order_sha256,problem_sha256,head_row_ids,protected_count,target_count,physical_blocks,stored_f32_sha256,stored_lineage_sha256`。

- schema=`pft.exact-affine.context.v1`；version=`exact-affine-lift-v1`；axis=`physical_parameter_coordinates`；metric=`euclidean_mu1`。
- input_role 是 `synthetic` 或 `provided_exact_values`；六个非stored SHA均为64位小写hex。head_row_ids是k个递增、唯一、0到50303的整数。
- physical_blocks含1到16个 `[first,end)`，首块从0开始、相邻首尾一致、无空块、最终到d。它没有授权重复拥有共享物理坐标。
- stored缺席时两个stored pin都为None；存在时为完整bytes/SHA与外部lineage记录SHA。身份只绑定字节和声明，不独立证明source语义、ownership真实归属或原模型来源。

problem_sha256 针对规范ASCII流：首先 `pft.exact-affine.problem.v1\n`，依次K/P/B/Y/dual；每个矩阵以 `名称:行数:列数\n` 开始，按row-major逐标量写 `分子小写hex/正分母小写hex\n`。负号保留、无0x前缀、无前导0；每个Fraction先约分。缺席dual只写 `dual:none\n`。此digest绑定数值矩阵与dual选择；其他来源、顺序和owner字段另作为context保留，不自称身份认证或来源真值证明。

## 位预算、部分失败与F32边界

每个 arithmetic result 的规范分子/分母限32768 bits；每次操作先计attempted，预算允许才admitted，算式实际返回后计returned，再通过位门才validated。总准入工作cap为1,500,000；超cap的末次attempt计入，但不执行算式。它是显式算术/比较/输入准入账本，不是全部CPU指令，Fraction内部GCD、Python分配、hash与序列化不假装免费。两个已准入Fraction的直接乘除或比较涉及至多65536-bit整数，加减交叉分子至多65537 bits；规范结果仍可能超32768而被拒绝。维数在cap内不保证在bit/work门内成功。

输入hash累计最多8 MiB，流式更新，不拼接一个无限字符串。trace包括各stage、Gram block、pivot、消元行、每RHS复核、完整原约束与stored位解码计数。数学/预算异常保留caller-owned partial trace，completed保持0；非空或非exact dict的trace在入口拒绝且不修改原值。进程被杀或无法更新dict的资源故障由outer独立终态记录，不能只靠Python finally。

stored_f32只接受恰好4kd B、little-endian、全部finite的原bytes。逐word按单位2^-149精确解码，保留raw SHA和负零word计数。报告的是实际stored值的 `WK−B`，不是先把差重舍入。它不自动做F64→F32 cast，也不证明输入bytes确由某proposal cast得到：`cast_relation_verified=false`。非零stored residual可以作为分析结果正常返回，但 `equalities_exact=false`，其最优gap字段为None；不能把核心计算成功当作F32可行。

所有结果仍是固定矩阵的理想实数结论。native输出、来源真值、全模型outside/body不变和物理网络性能均未由本核验证。只使用同进程串行、正常不可篡改Python对象的合同，不是安全沙箱。当前小资格与operator仍在准备，尚无测试/大实例/模型运行结果，也没有更快的实测结论。
