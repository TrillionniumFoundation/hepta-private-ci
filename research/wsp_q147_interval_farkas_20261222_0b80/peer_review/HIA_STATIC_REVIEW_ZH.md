# 固定 q147 区间 Farkas：独立源码静审

## 范围与结论

仅静读 `q147_interval_farkas_proposal_v1` 的六个核心/入口文件、五个共用依赖、两个 launcher、协议准备器、完整 draft 协议、输入引用清单与数学说明。未导入目标模块，未打开四个 CSR 数值载荷，未运行 LP、夹具、精确见证、模型、DP 或新参数生成。现有原 primal 两次尝试不变。

以 FULL_REVIEW_INDEX 的 17 项源码闭包为准，核心和最终 loader 绑定未发现阻断。合成和 actual 是分别冻结的事件；本静审不授权 actual。actual 仍须取得原合成事件的真实 durable 成功及完整 profile/result/source/END 绑定，由 ROOT 审后才可派发。

## 1. 证明方向与浮点包围

原问题是正尺度归一的 Au≤b、u∈[0,1]^147。对精确非负 λ，令 L_j=Σλ_i a^-_ij，U=Σλ_i b^+_i，则任意盒内点满足 λᵀ(Au−b)≥Σmin(0,L_j)−U。源码只有严格 δ>0 才给 verified；λ 不必归一或最优。负 λ、非有限字、无点与非正 δ 均不能升级为可行/不可行结论。

`neighbors` 对规范化绝对值≤1 的非零 binary64 字，用整数前后邻字产生有限端点，负数方向正确；最小 subnormal 到 signed zero 也被精确字解码覆盖。CSR 省略零与 RHS 存储零为精确零的结论，依赖原构造源码的“仅省略精确零、非零不得舍入成零”检查。区间包含原精确系数仍以标准 Fraction→binary64 正确舍入为信任前提；当前 qualification 不重新证明 Python 转换实现或重建全部原有理数行。

`ExactBudget` 在 Fraction 运算前核 numerator/denominator 乘加位界。16384 位操作数比较最多涉及有限的交叉乘积；它们不是逐项计入 800 万预算的算术调用，报告已明确有限比较边界。显式整数 IEEE 解码的 2100 位预扣保守覆盖单字构造，后续算术仍核 32770 位。没有以浮点求解器 status、objective 或 t 作为精确证明输入。

## 2. 资格轴和一次求解

四个系数各三值、两个 RHS 各三值、两个 λ 各三值，共 3^8=6561 个配置；每配置独立枚举四个盒顶点，共 26244 次。参考用原 1/3、1/5 的 Fraction 形式，而被审对象用存储 float 的邻点包围，二者不共用同一个分离公式。另有 12 个 IEEE 字、12 个非法输入拒绝和恰好一个已知最优值 −1/4 的微型归一对偶 LP。程序要求返回未经剪裁的两个精确 0.5 字及正的保守分离量。

actual 的新 LP 为 4716 变量、147 不等式、一个等式；−Aᵀλ−t≤0 与最小化 bᵀλ+Σt 的方向正确。`threads=1` 透传警告必须逐字匹配；这不是对 native 线程数量的独立观测。没有第二次求解、调参、负值剪裁或 primal 重放。

## 3. 保存 λ 与原矩阵的绑定

`saved_inputs` 闭合 12 个控制角色和四个数值角色，数值读取顺序由固定 ARRAYS 元组决定，JSON 键排序不承担语义。原 H job/key/request_digest/args 末尾协议 SHA、完整终态与日志、RESULT、复用记录、原 prepare RESULT/END、生成源码、MATRIX_SEAL 和四个数组字节全部交叉绑定。矩阵维数固定 4569×147、202321 nnz，完整数组共 2482684 B；CSR 行最多 98 非零，列排序唯一、指针全覆盖。

真实 λ 先通过 Writer 保存和 fsync，再用 Reader 按完整 SHA 读回并核原字，纯整数/Fraction 验证只接收这个读回 bytes。资格也核完整 source_files 与实际阶段相同，并将 start/status/logs/result/profile/protocol/end 七份原件联合绑定。原 `exact_row_sha256` 是历史流身份，不是假装当前重新生成了精确矩阵。

## 4. 资源、失败与口径

两个事件分别为 soft/hard CPU 15/16 与 40/41 秒，内部 alarm 20/45，外部 timeout 25/50，H 35/60；AS832MiB 与 H1GiB分别记录，不能混为一个内存测量。源码读取与前后两次各≤512MiB的数值 profile 读取计入同一事件 CPU/墙钟。科研 Reader 独立限制为 4MiB 单文件、8MiB总量、32次；见证至多12CPU/15wall且先取事件剩余预算。

Writer 对受控文件写前预扣8MiB，留1MiB终末空间；ONCE.lock 是外层零字节单次标识。最终摘要中的时间是 fsync 后、stdout 序列化/flush 前的快照，不能冒称该浮点时间值包含 flush 后全部成本；alarm 与外层 durable终态继续约束余下生命周期。数值包 profile只核加载集合，既有 Python audit hook 不是阻止任意 native 内存/系统调用的沙箱。

如果 LP 返回但无合格乘子，事件可以 complete=true、verified=false；这是“完成一次未获证明的尝试”，不是无解。精确预算或来源异常由外层保留 complete=false，已保存 λ/提案和 ledger 不重算。必须结合原 H 的完整 durable终态报告，不能凭中途 RESULT 认定成功。

## 5. 最终结论必须保留

即便 verified=true，也只排除固定 filtered_direct_q147 教师、固定隐藏表示、原坐标方向盒和 2^-40 充分胜出裕量的精确仿射系统。它不排除较小裕量、其他方向/教师/表示，也不排除未满足这项充分门而实际浮点动作相同的程序。不会生成权重修改、利润、风险或质量提升。

本审阅只判断源码与既定合同的一致性，所有执行结果均待原事件实际产生。
