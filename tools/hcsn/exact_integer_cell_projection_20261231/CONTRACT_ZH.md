# 两段 HIA 查询组合的边界

本模块保留已冻结 R2 的 `NativeIntegerState`、`BoundExactBank`、checkpoint 格式、模型/权重/config/budget/runtime 五项状态身份和可执行 horizon 检查。R2 源文件没有改动。新类 `BoundProjectedNDUHead` 重新准入完整 NDU 权重归档，并以新的组合运行时身份绑定查询实现。

一次 query 顺序执行 HIA 精确整数投影与 HIA alpha 评分。投影输入是原始 EIS1 payload，输出是独立 EIP1；alpha 消费该实际输出的 Q30 向量。默认查询不调用旧 `legacy.project`，也不调用投影 oracle。host 对返回 q 检查 qᵢT≤Dmᵢ<(qᵢ+1)T，不计算用于决策的 floor 商。Fraction 只用于精确误差报告、值区间和已存储系数的解释。资格期间显式禁止两条旧 host floor 函数被默认路径调用。

新运行时包含绑定源码、R2 源码及完整项目依赖、三种 HIA 源码、投影 ABI、两个实际查询 image/source/installation、原始投影 profile、既有整数 bank runtime 与 Python/Numpy/机器/字节序信息。查询只接受已资格的投影和 alpha image。模型、归档、预算等数据身份单独出现在不可变状态与决策结果中。此身份检查不是外部 Python 对象的权限机制；实际执行权限仍由 HIA owned slot 提供。

## 数值保证

精确联合分布 pᵢ=mᵢ/T；原生向下投影 qᵢ=floor(Dpᵢ)，D=2³⁰，S=Σqᵢ。alpha 使用归一化分布 qᵢ/S。L1 误差 ε 按实际整数状态与实际原生 q 精确计算，且 ε≤2(D−S)/D。

每行存储 F32 alpha 在 Q24 上精确可表示。原生整数评分去掉共同偏置、除以 Q24·S 后，得到存储行在 q/S 上的精确值。完整 head 准入重新生成 Bellman 语义，并验证每行最大系数误差 δ。因此该行的真实模型值与原生查询值之差至多 `span(stored_alpha)*ε/2+δ`。所有行区间的最大值给出最优值区间；所选行的后悔上界为最大上端点减去其下端点。不同首动作区间严格分离时，报告首动作稳定。

该保证只适用于指定模型、目标和显式 horizon 的一次有限查询。`child_rows` 是已编译策略的分支索引，本模块不保存对分支的执行承诺。默认 horizon 是当前可执行上限；连续调用默认 query 不会自动形成原 horizon 的 episode。没有 episode 剩余步数状态，也没有环境 observation 的费用账本，不能由单次查询结果推出连续任务回报。

## 直接 gene 编辑的已验证边界

资格使用完整 dense64 head 的 F32 observation cost，从1/64直接改为1，然后依据相同模型与 Bellman 方程重新编译完整 head。准入重新核验所有存储系数、目标、模型和编译器身份；没有梯度、拟合或任务样本选择。之后重新加载原始完整归档，检查原 head 身份与同一状态下决策恢复。该往返是不可变 head 归档的重新准入与重载，不是生产 owner active pointer 的原子采纳/回滚，也不更改概率 bank 或旧状态。

所有查询及其数值拒绝都不改变精确状态。资格另外在查询后执行一次真实32→33递推，核对其输入仍是原精确状态、输出仍等于独立整数参考；这不扩展为一般外部任务执行保证。
