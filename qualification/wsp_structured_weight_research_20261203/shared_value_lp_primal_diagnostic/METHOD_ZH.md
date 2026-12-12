# 固定 LP primal 的一次只读精确诊断

状态：执行前方法，不执行新的 LP、NN、RN、DP、候选或参数修改。数值点已经由B唯一运行产生并固定，原始PRIMAL SHA256为`9552f6a01a8da3e5a427590eb8b518d8d8a8454bf6876dde464a70082d807311`。本稿制定时没有读取其逐坐标数值来选择诊断项目。

## 目的与范围

B数值LP返回epsilon=0、全部原inequality multipliers为0，精确证书未定。要区分这个点是否借用了原球多面体外包，是否仍含分数selector，以及McCormick是否没有实现真实乘积，不能直接把它变成一个神经头。

仍限原16已见开发图、原q0/R0、同一M134/0cc floor与A目标条件下的WAIT7/N/Ucut。没有fresh拟合、floor松绑或radius变化。这里是对同一保存数值点的后验描述，不是新的验收集、模型质量比较或最优性证明。

## 输入和重建

绑定B完整source/protocol/RESULT/owner cost/LP_PROPOSAL/exact recipes及PRIMAL全部字节。PRIMAL共8635个有限F64字，前8634个是原变量，最后epsilon只保留诊断，不进入原约束。

每个F64字按精确dyadic解释，signed zero原字仍保存。复用已审B的精确admit/System构造器，对原完整图、H、U/C及source49域重新核本地身份和保存等式。此明确是复用原B实现，不冒称独立重写的系数证明。不会调用B.main、System.build/emit、persist_system、run_lp或exact_certificate；不生成新的CSR数值提案。

用一个明确的原顺序recipe生成器逐行比对B已存24891行recipe/RHS/缩放幂/非零项数，常量12780行必须仍是精确恒等式。单例2730 score子系统另与A的完整RHS、H行及矩阵hash重绑。所有变量身份和有限盒必须与B exact recipes逐项相同。

## 全量诊断项目

1. 原delta147的精确平方范数、与R0²的差及比。这里只测保存delta，不做q0+delta序列化，不生成candidate checkpoint。
2. 全8634个box的精确上下slack，包括delta cube、2289个value、4882个z、1169个y及147个L1辅助t。按变量kind报告越界总数和最大违反量，所有逐变量结果私有保存。
3. 全4882个z的精确0/1/其他分类、越[0,1]数和距最近端点最大距离。另预声明`2^-20<=z<=1-2^-20`计数，区分显著混合和靠近端点的机器舍入；这个阈值只描述，不把任何近端点z修成0/1。全部2130个sum z=1残差按原有理数检查。
4. 全1169个非恒定product的真实残差`y-z*T_a(v)`，全部正/负/零及最大绝对值、world分布；3713个消元的常量product必须仍精确等于z*u。T_a(v)是对同一个保存v的仿射代入，非新DP求解。
5. 在全部2130歧义状态检查恒等分解`v-sum(z*u)=(v-sum y)+sum(y-z*u)`。保留原聚合等式残差与真实分数Bellman残差，说明product外包在这个点上的具体缺口，不把分数策略当部署策略。
6. 全24891原exact rows的`A*x-d`，按行类型完整报告negative/zero/positive、最差slack、abs总量。精确负slack永远算违反；再单列归一化后违反严格大于`2^-20`的数量，不能用描述阈值抹掉更小的真实违反。

所有原8634变量都有finite box；epsilon既不充当满足原行的补偿，也不被伪造有限bound加入原系统。全部归类在执行前固定，失败或缺失不能只报告部分成功项。

## 如何解释结果

- 如果delta在球外，只说明这个保存点不是原球内可行参数，不排除另外的球内点。
- 如果z显著分数或y!=zu，这个点不能直接作为所需整数策略/真实Bellman解；不推出原问题全域不可行。
- 如果原exact row存在很小负slack，说明solver的浮点容差点并非该有理系统的精确可行点；不能把数值epsilon0自动提升为精确LP可行。
- 多种缺口可能同时存在。单个point不能给出“只有哪一种松弛导致可行”的因果结论；若要判断收紧某一类约束是否足够，需另冻结消融或证明。这里不会据结果自动加cut、换整数分支或重求LP。
- 即使这个点所有已诊断条件都满足，score仍只是必要OUTER，且没有做实际参数存储/RN/政策DP，不能宣称模型质量或上线资格。

## 手检边界设计（不预先执行）

原球R²=1时delta=1应为boundary，delta=2应为outside。盒[0,1]内的1+2^-52必须算精确越界，不能由默认浮点容差消除。

取z=1/2,u=1/2,y=1/2，u范围[0,1]。四条McCormick均可满足，但真实乘积仅1/4，因此残差1/4；这是所诊断的包络缺口，不需新的模型样本。两个z各1/2满足sum=1但并非整数动作。原行x>=1、点x=1-2^-52的slack必须精确为负。

## 预算与失败

一个30CPU/45wall只读执行。根据B全过程15.54CPU、其中数值LP调用区间约4.95CPU的既有记录，为原件重建与723758项精确row乘积、全量残差输出和owner解压核对预留30CPU。此为执行前有限上限估计，不是实测承诺。

child全CPU28秒合作式保留、29秒soft/30秒hard，43秒wall guard；owner完整waited child+全RUSAGE_SELF必须<=30CPU，观测wall<=45。输出gzip和完整证据身份/extent核对计入，不只报矩阵点积时间。所有科学输出create-only，一次失败保留prefix与成本；不修点、不换input、不扩大预算重跑。

0LP/神经forward/RN/新DP/新参数/新world；有真实的精确标量运算，逐项计工作数。完成后公开聚合，原point、H、图、完整slack/盒/乘积证据保留私有。
