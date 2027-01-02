# 固定候选集的 NDU 费用区间 consumer

`finite_cost_envelope.py` 将已证明的费用区间包络接到可调用接口。输入是完整冻结候选集、每条策略固定的原尝试数、逐尝试净终值区间及来源标识；输出包含每条候选的经验端点矩、总体 NDU 外区间，以及任意已评价选择的同类遗憾上界。源模块只依赖 Python 标准库，不调用模型、网络、云端或文件系统。

## 数学接口

采用 J(Y)=E[Y]−βδ(√(1+Var(Y)/δ)−1)，要求 β≥0、δ>0、Y∈[L,U]、β(U−L)≤1。经验方差的分母固定为 n。完整固定候选集含 K 条策略，同一策略列的 n 次完整尝试须按同一目标分布独立同分布；不同策略列允许共同随机数。候选、分布、权限及固定样本数必须在评价前确定。函数检查结构和算术前件，外部采样及费用来源真实性仍由调用者提供证据。

统计见证使用精确有理数 α、t 和非负整数 q：2^q α≥4K 且 2nt²≥q。因为 log(2)<1，t 至少覆盖 √(log(4K/α)/(2n))。所有候选共享两矩事件，并显式合并费用区间的同时覆盖失败预算。不能用局部、逐条覆盖率代替全部尝试的共同覆盖率。

对每个候选完整计算 J_n(l) 和 J_n(u) 的有理外界，应用同一个统计误差，再计算 max_j upper_j−lower_selected。这已包含选择不足，不额外重复加求解器 gap。候选必须全部有固定 n 条记录，且所选策略属于这个集合。

总体区间还与 [L,U] 相交。该相交有效：令 X_s=L+s(Y−L)，沿 s∈[0,1]，对任意非负方向 H，导数为 E[(1−β(X_s−E[X_s])/√(1+Var(X_s)/δ))H]≥0；系数由 β(U−L)≤1 保证。同理沿 Y 到 U 的路径也单调。于是 J(L)≤J(Y)≤J(U)，即 L≤J(Y)≤U。有限样本对应同一偏导论证。δ>0 与有界支持使这里的求导、期望交换合法。

平方根使用整数 isqrt 和 dyadic 网格。下端点减去风险上界，上端点减去风险下界，统计误差使用平方根上界。最终输出不会把浮点近似冒充向外区间。

## 调用与失败语义

从模块导入 `AttemptInterval`、`Candidate`、`EnvelopeRequest`、`enclose_candidates`。所有数值参数及区间端点使用 `fractions.Fraction`；候选及尝试集合使用 tuple。传入新的空 dict 作为 `journal`，成功返回同一个 dict。测试文件含完整调用示例。

标识符采用最多 128 个 ASCII 字符；共同场景的不同候选仍应使用各自唯一的原尝试 ID，并可在证据 ID 中关联共同来源。证据 ID 是来源引用，模块不会凭字符串宣称账单已核验。

任何缺失端点、遗漏尝试、重复 ID、无效统计见证、域外参数或算术上限均抛出 `EnvelopeError`。失败保留已记录操作、首个错误及完成的候选前缀；不生成可使用的全类 regret。调用者须只消费状态 `CONDITIONAL_ENCLOSURES_COMPLETE`。UNKNOWN 尝试必须以有依据的完整净终值区间占据原分母；None 不被解释成零。

源码保持 `physical_law_admitted`、`paid_cost_admitted`、`physical_information_admitted` 为 false。返回的条件区间本身不能认证真实模型分布、结算、部署漂移、连续神经参数全集或缺失反事实数据。

## 有限工作与数值范围

固定上限为 16 条候选、每条 256 次尝试、256-bit 约分有理数、50,000 条受检算术记录、0–64 位根精度、0–512 的置信指数。每次受检运算先留存操作数，再记录结果并检查约分位数；超出范围即拒绝。中间整数乘加至多 513 bits，根缩放整数至多 384 bits，置信指数比较至多 768 bits；这些暂存整数不冒充已通过的 256-bit 有理数。

由循环正文逐项计数，成功执行有 22+K(8n+30) 条受检算术记录；最大为 33,270，小于 50,000。平方根调用恰为 1+2K。比较、准入及整数见证内部运算不逐个计作日志步骤，故此数不是机器指令总数。位数检查仍可能在更早位置拒绝。这里是固定尺寸的参考 consumer；没有宣称硬实时 CPU 保证或 HIA 原生产物资格。返回 Python 对象，后继持久化 owner 还须固定序列化格式及字节预算。

## 已执行验证

13 项功能回归全部通过，覆盖论文二尝试例子的风险取整、27 个区间盒内部点、零宽支持、好/坏候选选择、缺失值、原分母、重复 ID、单调域、统计见证、错误类型、联合预算、未评价候选、运算溢出及旧 journal 保护。stdout、stderr、退出码及源码执行前后 pins 全部保留。测试仅使用合成数学输入，不计为物理模型或 Colab 科学实验。

该模块 source SHA256 为 c9f3edb940b6136a35278e0c152815491f4a7a1d55bc24b41f85b7517f9db415；测试 source SHA256 为 1718530d1887f7b144f9ee61edfde9b2f62c0f63403f65976e694ca4988d8c87。执行前后源码一致。

## 推导来源

- [有限样本两矩、费用及求解器桥接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/872b871757c5e0f5925d24f9c7c82ffb38fa71e7/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/moment_cost_bridge_v1/MOMENT_COST_SOLVER_REGRET_BRIDGE_ZH.md)
- [真实费用区间的经验终值包络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/349c0b0c3f8c546af41467682e71f7f7fcc6fb5b/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/moment_cost_bridge_v1/EMPIRICAL_COST_INTERVAL_ENVELOPE_ZH.md)
