# 首版接口与身份设计

状态：静态提案，与 root 的 congruence-work/head_congruence_moments.rs 草稿对齐；没有把本稿当作已编译 API。实际最终字段、源码 SHA 和运行状态须由后续交付记录。

## 1. 最小类型

新增私有字段类型 HeadCongruenceMomentsV1，保留以下数据：

- 已验证 HeadLearningContractV1 和其摘要。
- 非零、互异、总数 1..65536 的 sample ID 集合。
- 原坐标 row-major Gram、action-major RHS。
- row-major i32 的 d×d 下三角 C；每词绝对值≤2^20，所有对角非零。
- 完整重算 CGCᵀ 后的最小弱 SDD margin。

constructor 参数可以保持与 HeadSddMomentsV1 相近，在最后追加 transform。它不接受外部声称的 transformed Gram、最小特征值、浮点分解或“通过”标记。

与当前草稿相同，全部 C 元素可以有符号。下三角非零对角已经证明可逆，不能为了判断可逆而先算可能溢出的 determinant。

## 2. 准入顺序

1. contract.digest() 校验维度、action 数与唯一性、非零语义摘要；容量和 ID 检查。
2. 精确 shape 检查；原 Gram 的 bias、范围、对称性；RHS 的范围和 bias 整除条件。
3. C 的 i32 范围、上三角全零、对角非零。
4. 先 CG、再乘 Cᵀ；每步 checked_mul/checked_add；不信任外部给出的 B。
5. 每行先拒绝负对角，再从对角逐项减去非对角绝对值；超额立即拒绝；允许零余量。
6. 保存原矩和 C，返回不透明类型。

理论保证合法有限域内步骤 4 不会溢出；checked 运算仍用于抵御内部前提失配。步骤 5 不先形成可能超过 i128 的完整 offsum。

错误类型可以沿当前草稿：InvalidContract、Capacity、InvalidSample、DuplicateSample、Shape、MomentRange、BiasMoment、AsymmetricGram、TransformRange、NotInvertibleLowerTriangular、NotTransformedDiagonallyDominant、ArithmeticOverflow。

NotTransformedDiagonallyDominant 应解释为“提交的有限见证未通过”。它不是负曲率证明，也不能据此认定真实样本损坏。

## 3. 编译器接法

新增 compile_head_congruence_ridge_v1 可只负责把上述已检查类型转为现有私有 RidgeMoments 视图。需要保留该私有视图只能由已有 row-constructed、SDD 或新 congruence-PSD 类型到达的不变式。

以下逻辑均复用现有实现，不由 C 修改：

- contract.require_head、objective/prior digest 检查。
- H=G+n ell Q I 和 h=Qb+n ell Q p0，bias 一并正则化。
- 浮点 Cholesky/有限 refinement 提案。
- 原坐标 Q24 参数范围、精确 i128 residual。
- ceil(d maxabs(residual)/(n ell Q)) 的每 action 误差门。
- 全 action 参数平方改变量和原预算。
- 同代次、同 encoder 的 CellHeadV1 候选；不自动交给生产 owner 采用。

新的 transformed margin 不应传入原编译器当 curvature。它只证明原 G PSD。不能在这一首版添加 H-only 入门，因为 H SPD 单独不足以支持原来的 H≽n ell Q I 界。

## 4. 身份

草稿的新摘要域是：

    hepta.head-moments.congruence-psd.q48.v1\0

后接 contract digest、n、排序 sample IDs、原 Gram 与 RHS 的 big-endian i128 字节、C 的 big-endian i32 字节。最后一段使不同见证属于不同已核验声明身份；这是有意的表示身份，不改变同一 G/RHS 对应的数值目标。

不复用 from_rows 的统计摘要域，避免把无行声明伪装成行构造对象。不复用原 SDD 摘要域，避免隐藏新的见证与准入规则。当前域字节与具体序列必须由最终源码固定，不能仅靠中文名称。

摘要一致能绑定传输字节，不能证明 encoder 语义、样本 ownership、分配排他性、目标真实性或隐私。若与真实 packet 连接，仍要绑定 packet/common/candidate 原字节 SHA 及规范坐标运输证据。

## 5. 合并范围

首版可以暂不暴露 merge。将真正已合并的规范统计和一个 C 一次送入 constructor，已足以验证这份矩阵。

若后续增加 merge，必须明确选择以下一种：

| 模式 | 数学依据 | 额外要求 |
| --- | --- | --- |
| 同 C 合并 | 弱 SDD 锥对正和封闭 | 相同完整 contract、同 C、ID 不重叠、总 n 有界 |
| 合并后重新核验 | constructor 重算总 G 的 CGCᵀ | 提交一个总矩见证；不沿用任何一片的通过标志 |
| 已核验 PSD 和类型 | PSD 锥对正和封闭 | 私有类型追踪来源与闭包，不能假装存在一个未核验的总 C |

不同 C 的输入不自动蕴含某一个 C 仍可核验总矩。动作重排、仿射坐标运输和 prior 关系也不能用“都 PSD”替代。

## 6. 与行可实现性、来源真实性分层

这一新类型承诺有限域、Gram 对称 PSD、格式和 ID 集合检查。它不承诺：

- rank(G)≤n；对已有 finite-row truth 必须另外核验必要条件。
- RHS 属于与给定样本数、bias、幅度及 Q24 格点兼容的共同数据集。
- source packet 的统计由诚实采样或真实训练产生。
- ID 的外部 owner 分配、撤销状态或独占权。
- 统计不泄漏单样本信息。
- 在完整非线性模型中获得相同质量、成本或泛化收益。

可信 owner 行条件下的随机矩乘积核验是另一个已独立研究的机制，须保持声明先固定、挑战独立、可信行来源的前提。它不是本 constructor 的隐含操作。

## 7. 采用范围

本提案没有新增生产权限、依赖或自动修补。遇到见证失败、整数前提不成立或候选数值 unresolved 时返回错误。不能自动增大 lambda、截断负特征值、改 Gram、改 prior、减小 n 或丢弃样本来把拒绝改成通过。
