# 最小 API、来源与接线边界 V1

## 包与依赖

候选包：science_repo/joint_mass_sensitivity_v1。
公开符号：
- JointDirection
- BranchResult
- SensitivityResult
- directional_moments
- SensitivityError
- SensitivityDeadline
- WorkSnapshot

模块依赖只使用标准库 dataclasses、fractions、math、time；__init__ -> contract/core/work，contract -> work，core -> contract/work，work 不反向导入。qualification_reference 下两文件不被候选导入；它们也不导入候选。当前只有作者手读依赖关系，没有执行 AST、import 或任何语法/数值资格。

## 输入字段

| 字段 | 精确形状与含义 |
| --- | --- |
| outcome_ids | Y个互异ASCII字符串，1..32字符；联合观察符号 |
| belief | N个Fraction；当前旧隐藏状态分布 |
| kernel | [N][N][Y] Fraction；单个已声明动作的联合核 |
| belief_direction | [N] Fraction；已归一化belief路径的切向 |
| kernel_direction | [N][N][Y] Fraction；已归一化联合核路径的切向 |
| critics | [Y][N][N] Fraction；本方向固定的二次系数 |
| feasible_radius | Fraction，0<tau<=1；右侧仿射可行区间 |

所有外层、矩阵与行均为exact tuple。相同名义 JointDirection 不能由任意dict或同名class替代。已创建的 Fraction 必须是exact类型、正分母、规范约分、分子/分母位宽合格。

这不是不受信任wire解码器。调用者构造Fraction时已经付出的gcd/内存/时间成本在core之外；若未来接受原始整数对，必须在Fraction构造前另做原始位宽和输入容量门。当前固定fixtures的构造由未来资格host计量，不隐去其成本。

输入必须在调用期间保持不变；这是受信单线程API。tuple/frozen dataclass和标准Fraction的正常不可变用法不等于防任意object.__setattr__、运行时代码替换或恶意并发的安全边界。未来实际执行仍须完整source/module-origin和输入前后身份门。

## 返回与失败

正质量分支的普通posterior、critic、g和两个mass adjoint完整返回。零质量分支这些字段为null；如果一阶质量新生，另外返回birth_posterior和birth_critic_value。ZERO_FIRST_ORDER_MASS只描述一阶量，不隐去潜在二阶新生。

SensitivityError携带code和不可变WorkSnapshot，不携带部分SensitivityResult。SensitivityDeadline是TimeoutError子类，携带DEADLINE及当时计数；外部TimeoutError不被catch或改写。非法控制参数可在创建Work前直接抛TypeError/ValueError，该路径不声称已有attempt计数。

核心只有完整表或异常。完成后的输出固定DENY_ALL；这个字符串只是结果范围声明，不是实际owner的可验证receipt。任何人自行构造同样dataclass或布尔“通过”都不能授予神经、native、storage或预算执行权限。

## 与现有理论和真实链路的关系

本模块解决有限声明的joint mass从b/K可行方向到两矩方向的可复现计算。没有执行风险平方根或NDU逆函数；未来若接入完整NDU，应继续使用同一合法profile、clip边界及已验证的隐式链式法则，不能把本模块的精确Fraction结果自动称为浮点梯度误差界。

实际encoder输出初值、HCSN控制核及其导数是否等于输入的b/K/db/dK尚未证明。参数变化后的物理P、learned Q、旧数据传输、observed-history充分性、reset/首达、失败和全host费用保持原独立边界。未知的自然校准和全成本分别为null。

固定8+18计划和独立oracle源随本包封存。实际资格入口、source-origin admission、进程监督、具体RUN及真实结果均未生成，需ROOT审完源后由Runtime继续单次资格准备和执行；作者本轮只有文本/文件身份工作。
