# 解析头更新与投影 GD 的公平比较合同

状态：SOURCE_ONLY。这里没有具体模型、数组、执行预算值或任务派发；只规定下一次比较必须保持相同的数学与机器合同。正文为 PROJECTED_HEAD_GD_EQUIVALENCE_V1_ZH.md。

## 1. 比较对象与共同输入

输入必须固定：
- 父 W_0、全部相关 buffers/结构/generation；
- 可编辑 head 行与维数 m×d、共享或绑权关系、body 不变条件；
- 完整保护 H、目标 K、T 的来源，以及 R=T−W_0K 的生产过程；
- 正交保护投影 Π 或零空间正交基 N；数值实现的来源、误差与 rank 规则；
- loss 的整体比例、样本权重、范数/度量、ridge/球/结构限制；
- storage 和 native 图、输出顺序、完整保护/目标竞争/停止/恢复门；
- 输入、输出、步数、位长、CPU/wall/内存、原件与失败保全上限。

若采用本文原型，m,d,n≥1，H 可以零列；m/d/n 是输入合同，不从任一已有模型的 head 维数借用。编辑变量 U_0=0，父 W_0 不清零。

固定平方损失为 f(U)=1/2||UZ−R||_F²，Z=ΠK，UH=0。原问题若采用中心化 logits、不同输出行、容差保护、margin-only 优化或深层 body 编辑，应另行冻结相应算子；不能仅以“都编辑 head”为名混为同一比较。

所有数组必须来自声明来源。字节身份只说明本次读到同一对象，不自动证明 hidden、保护域或目标构造的数学有效性。输入生成、采样、target 选择及全部完整竞争分数读取均是费用的一部分。

## 2. 三种明确不同的解法模式

### A：解析 / 分解路径

计算 Z 的声明分解或等价线性求解，形成 U_A=RZ†。报告：
- 分解/求解成本、rank 处理与精度；
- 可行部分与不可拟合残差；
- 最终 UH、UK−R、预算与参数范数；
- 存储与 native 验证。

不能因为函数名叫 pinv 而把整个分解成本计成“一次常数操作”。数值截断或 ridge 不等于精确伪逆。

### G：普通 full-batch 投影 GD

使用 U_{t+1}=U_t−η(U_tZ−R)Z^T。没有动量、隐含 weight decay、随机 batch、warm start 或 factor 参数化，除非合同明确新增并另作比较。

一种不预先求 SVD 的安全步长来源是：

η=1/||Z||_F²，前提 Z≠0。

因为 σ_max²≤||Z||_F²，故该 η∈(0,2/σ_max²)，并且全部谱方向的因子非负且小于 1。单目标时 ||Z||_F²=||z||²，这一步恰与 rank-one 解析式相同。一般多目标可有较慢收敛；没有 σ_min 下界时，不凭这个步长捏造统一步数保证。求 Frobenius 范数的读取与运算也计入。

若另用精确谱界、线搜索、估计谱范数或预先调参，必须计入获取过程并保存全部尝试，不能只保留成功的 η。停止可按已声明原问题残差、梯度范数或最大步数；达到最大步数只说明这次预算内未建立目标，不能当一般不可行证明。

普通 GD 不必先获得完整 SVD。公平比较不能把解析路径需要的分解偷偷设为双方免费共同输入，再宣称 GD 本来必需该成本；反过来，若分解确实已被独立生产并准许复用，也不能只允许一支复用。

### P：预条件梯度路径

使用 C=(ZZ^T)† 的单位步长。数学上从零一步得 U_P=RZ†。完整构建/应用 C 或其等价分解的成本归入此模式。这个模式与 G 分列，不把预条件构建藏到“初始化”之后就报告只做一次廉价梯度。

对同一个 Z 的多个 RHS，可使用共同预处理，但 A 与 P 都得到同一复用条件；真实 K、Π、body 或 generation 变化时重新核是否仍可用。

## 3. 公共阶段、每支阶段与摊销

需要同时报告两个口径：

1. **独立完成该任务的完整费用**：各支若从已声明入口开始，须包含其实际所需共同输入生产、求解、存储、验证与恢复。
2. **同一配对比较中的增量费用**：共同阶段在真实实验中只执行一次时，单列 C_shared，再列 C_A、C_G、C_P；不要把共享阶段重复加到观察到的总 CPU，也不要把它从“独立任务费用”中永远删除。

这里的加总须基于不重叠的真实成本范围。嵌套进程 whole wait4、外层 prefix CPU 与已有子阶段不应不加区别地相加。所有未知字段为 null。理论 O(mdn)、迭代数、样本数与机器秒不是同一量。

R 的生成包括 T 的来源。若目标只给 token/margin、另需求一个最小分数改变量，目标选择属于共同阶段或各支明确不同的任务阶段。R 已给定与仅给原始 input/output 是不同入口，不可交换。

同样，保护投影需要 H 的完整可用性、正交空间/数值误差与存储；采用 N 基可避免显式 d×d Π。比较应给两支相同的 reduced 表示机会，不故意为一支加入冗余 dense 工作。

## 4. 可核但未执行的伪码

~~~text
COMPARE_FIXED_HEAD_SOURCE_ONLY_SPEC(context, frozen_inputs, limits):
    verify complete context/input identity and exact shape/type limits
    establish common frozen body, H/K/target/R and permitted edit coordinates
    bind loss, weights, metric, capacity, storage and native graph
    keep immutable W0 and record U0 = 0

    COMMON_STAGE:
        obtain or verify protection basis/projector
        produce Z and R under declared arithmetic
        record all source costs and allowable reuse

    BRANCH_A:
        run declared factorization/solve under its own fixed budget
        retain full returned candidate or complete failure prefix

    BRANCH_G:
        run declared step-size production
        for at most frozen T_max:
            compute the same full-batch projected gradient
            update under the declared storage/precision rule
            retain declared checks and all stopping/late-failure facts

    BRANCH_P if explicitly enabled:
        construct or bind the charged preconditioner
        run its declared update and retain all work

    FOR EACH BRANCH:
        measure original-problem residual/protection/structure before rounding
        materialize absolute W0+U by its fixed storage pipeline
        validate the same full native graph and all protection/target/stop gates
        preserve original/final source and parent identities, complete raw output
        restore or prove unchanged all required state

    return separate mathematical, stored, native, utility and cost outcomes
~~~

这段是输入与阶段合同，不是已实现的 runner。任何 future implementation 都应先固定唯一 namespace、完整源与资源，再由有权调度者准入；本文不授权执行。

## 5. 退化、失败与结果命名

- Z=0、R=0：零更新已满足目标；不要计算 reciprocal norm。
- Z=0、R≠0：在本保护子空间内目标不可行。
- rank Z>0 但 R(I−Z†Z)≠0：解析/GD 都有不可拟合部分，必须报告最小二乘与精确命中两个不同结果。
- 某一有限迭代 budget 未达 residual：只拒绝该次候选或记未建立，不证明所有 GD 步长或所有编辑不可行。
- 近似 projector 造成 UH≠0、存储超限、native margin 不足、恢复失败、超时/UNKNOWN：保留原状态；不能用理想式 (4.1) 覆盖。
- 目标是在可编辑行以外、共享/绑权破坏固定 body、loss 与 R 不一致：首先拒绝不匹配的比较合同。
- 使用 LoRA 双因子、非零初始化、momentum 或 CE：另标算法与问题差异，不伪称本定理已证明其相同结果。

成功结果应注明：实数代数等价、数值容差一致、存储字节一致、原生完整输出一致、目标/保护通过或任务效用改善中的哪一层。前一层不能自动填充后一层。

优化步 t 只是求解器的迭代索引，不是 token 时间、网络深度或 FBSDE 的状态时间。

## 6. 当前记录

无模型选择、无真实 H/K/R、无分解/GD/投影/梯度调用、无控制与 benchmark。不存在新的 CPU/RSS/速度比较或 rank 观察。下一次若实际比较，须完整保留各支的失败、partial 与共同输入成本，不从本稿选择性继承“闭式一步”作为胜负结果。
