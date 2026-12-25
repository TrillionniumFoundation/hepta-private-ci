# 正支持格点组件：接口与后继资格草案

状态：SOURCE ONLY；本阶段仅写入文本、AST 和字节身份。没有构造概率表、选择 cell、导入组件、运行数值例或接入模型；不是正式执行协议或 SOURCE_FREEZE。

## 接口与版本

1. 新模块 positive_midpoint.py 提供 compile_positive_midpoint(probability, grid_size=2**52) 与 select_cell(table, cell)。
2. 概率必须是长度 1..10 的 list/tuple，每项为实际 Python float、有限且在 [0,1]；精确 binary64 总质量距 1 不超过 2e-13。原输入顺序和 zero/mask 槽保留。
3. grid_size 必须为非 bool 的 int、1..2**52 的二次幂。正权重个数 K 超过 Q 时拒绝；R=Q-K 不受二次幂限制。
4. schema 固定 hepta.positive-support-midpoint.binary64-ratio.v1。旧 exact-midpoint、浮点 q52、旧编译表和其缓存键不得冒充这个 profile。
5. table 返回 input_hex、精确 w/W、K/R、residual 和最终 counts/boundaries、质量、支配比例及工作计数。质量解释为 Q 上的离散 q+，目标输入解释为 P*=w/W。
6. cell 为外部提供的非 bool 整数 0<=cell<Q。select_cell 只消费本组件未变更的返回表；不验证任意外来表。没有 RNG、网络、Torch、文件或模型调用。
7. 所有正 P* 类至少一格；原零类仍为零。上游合法概率若已下溢到零，调用者必须单独拒绝或另定数值合同；本组件不能恢复未表示的信息。

## 预声明八个有限后继案例

固定输入、Q、counts 和手工预期见 THEORY_ZH.md 的 P8 八行，依该顺序保存。包含 R=0、R 非二次幂、K>Q、原零槽、2^-80 稀有类，以及支持修复比旧中点更偏和 TV>(K-1)/Q 的负例。
这八行是待实现资格的固定案例，不是已执行结果。此交付没有指定检查总数，不能把八例标题当作通过八例；独立 qualifier、精确 PLAN、拒绝输入表和执行封套必须另外完成并先冻结。
独立参照须按 Fraction 条件 (j+1/2)/R < F_i 计数；小 R 全 cell，大 R 用直接有理不等式二分。不得调用候选的 ceil/边界函数作为参照。R=0 单独按 uniform positive support 检查。
数值检查使用精确有理数零容差，逐一保存 weights、W、boundaries/counts、精确 TV/CDF 差和全部负项；派生浮点展示不替代这些原件。

## 接线前提与费用

支持保证只针对被表示的 P*；原 P、旧浮点 CDF、不同批形计算核与 P* 的差仍需另证。实际 PRNG 字和 LHS batch 的条件联合律仍须独立声明。
把新组件接入路径前，须绑定同一参数/输入/状态/概率核；若要换测度，先定义可微目标族与完整目标 gradient integrand，不对整数 counts 求原目标导数。
全支持完成见证需覆盖原 P* 每个正概率分支；新编译、抽样、检查、失败、传输与实际时长必须在动作前预留并在账本记录。若改变 deadline、信息或物理核，重新分析，不能只添平均 fee。
候选 work 字段只记录该函数明确发生的 ratio/整数除法/边界数量和整数位宽；不是 wall 时间、字节流量或全部调用者成本。中间大整数没有声明可用 u64/HIA 原生执行。
不改任何旧99候选或 MNIST 接受值、缺失 mask、结果、c 或数据划分。以后在同一已观察数据上复评必须标为后继方法；此阶段没有模型成效、速度或训练收敛结论。

## 下一步最小交付

先完成并审阅独立组件 qualifier 和精确工作预算；实际有限资格后再考虑保存概率上的纯编译审计。路径采样或模型前向是另一份需固定来源、费用和评价规则的实验，不由这次 AST 身份记录替代。
