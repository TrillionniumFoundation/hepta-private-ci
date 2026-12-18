# CE/logmoment v1：执行前固定的方法与数据合同

## 1. 此轮的问题

已完成的预算势变换保持全局目标并控制指数U续值权重，但大eta P下U本身仍可能舍入到1/eta，且CE反演失效。本轮实现直接CE/logmoment坐标，并验证其风险时钟、联合law和费用条件。这里没有新内容、骨干调用、采样训练或参数拟合。

理论限于entropic NDU。DERIVATION_ZH.md给完整Bellman、beta supnorm、有限层head误差、TV条件law误差与预算势共轭证明；不会把任何有限数值通过数称为全域学习误差保证。

## 2. 原始输入和独立性

登记law复用父目录 a9629157a68ac36a921380ed2c1b3925b4795c02 的 case_laws.py；完整路径oracle复用同一冻结提交的 path_reference.py。它不导入CE或预算势backend，逐完整路径独立验证费用、终端和概率质量，使用70位mpmath计算原/变换指数矩。

新 scalar_reference.py 也不导入backend，使用直接指数矩计算标量边界参考。程序共享已登记的原始joint atom输入；并未共享CE函数、中心、分支、payoff backup或策略得分。libm生成的discount按其准确binary64有理含义进入参考，不偷换成另一个理想连续系数。

core已舍入的local X、eta D、势平移与全路径实数参考可能不同，真实差值必须报告。70位参考和2e-12阈值是有限profile数值约定，不是严格舍入包围。

## 3. 固定64个两层profile

风险为0、binary64(1e-20)、binary64(1e-14)、binary64(1e-10)、1/8、1、2、16；lambda为0、1/4；kappa为0、binary64(log(2)/32)；discount模式为ordinary、coupled。固定B=8、L=1/4、Q=1。共8×2×2×2=64个profile。

每个profile有root FINISH/A/B；A与B各含两个可观察后继，每个child有两个合法终端动作，共9个完整确定性策略和34条完整路径。不是任意合并DAG的策略枚举。首个严格最大binary64得分决定选择，完全相等取原顺序；容差不改变动作。D0忽略的child选择取合法默认0，其真实完整尾段费用仍保留在独立路径账本中。

每profile输出：

- 1条完整联合law准入，验证11个动作law及全部原子。
- 9条完整策略比较：原CE、变换CE、原logmoment、变换logmoment、CE势平移，共45个数值比较；每条保留全部原始完整路径。
- 1条DP最优策略比较：原/变换最优CE及两种实际选中完整策略的独立regret，共4个数值比较。
- 1条CE Lipschitz检查：同终端条件，child常数0与1/8。beta取本树全部实际discount上界；原U权重即使超过1也不改变CE的beta界。
- 1条有限层近似检查：child的0/1动作分数分别加/减1/32；root A加1/16、FINISH/B减1/16。真实终端准确，S2=1/16+beta/32，分别检查近似值对真最优和实际greedy策略的误差<=S2，真regret<=2S2。该构造是固定误差注入，不是数据训练。

因此主体有832条记录、3,136次数值比较、1,728个布尔检查、2,176条完整路径。

## 4. 固定40条边界记录

|类型|记录|数值比较|布尔检查|
|---|---:|---:|---:|
|P65表示损失，eta=1/8,1,2,16|4|32|12|
|准确1/10概率归一，全部8个风险|8|16|16|
|sup-event TV=1/8、payoff跨度7/2|8|16|8|
|两层非零终端误差传播|8|24|8|
|D0与p0合法物理输入|2|2|6|
|固定非法输入拒绝|10|0|10|

P65例两个完整物理构造的原回报为-3/4与-3/4+2^-20，平移后64.25与64.25+2^-20。这四条专门检查scalar表示；物理参数表来自已证明的合法构造，并不冒称执行了模型owner。eta>=1预期U同值且log1p反演域错误，CE仍保留严格顺序；eta1/8是未饱和控制。原始float矩也完整报告，允许大eta下为0，不用它来反演CE。

概率案例把10个准确1/10权重赋给预定dyadic payoff。顺序float加法及直接矩得到的naiveCE仅作为保留的诊断，不能取代独立参考；核心必须以准确概率质量计算。eta=0使用准确加权均值一次round；非零近零eta必须保留完整修正。

TV案例比较固定三个payoff及两条准确概率law，不从结果选取其distance或跨度。终端误差案例有实际两次费用各1、discount3/4与1/2，terminal E0=1/8，真实传播为3/64，且不超过beta^2 E0=9/128。

非法输入依次为p0超预算、p0退款、p0非有限reward、负probability、float probability、不完整mass、负eta、正eta低于1e-30、非有限child、有效child eta低于数值域。拒绝必须是ValueError；不得静默clip、退款、重置为eta0或读取本应跳过的child来掩盖错误。

## 5. 总数、资源和输出

总计 **872条记录、3,226次数值比较、1,788个布尔检查、2,176条完整路径**。绝对容差统一2e-12，Python3.12.16、mpmath1.3.0、70位精度。所有输入/方法/误差尺度及分支在首次运行前固定。所有失败原样保留，不自动重试，不改tol。

资源上限90秒墙钟、60秒CPU、512MiB、BLAS1；正常Colab资格满足且外层具体冻结时优先，否则由root根据实际资源准入授权同源primary wrapper。不能因为等待资格变成重复科学派发；科学进程最多一次。

RUN_ONCE.py校验全部新源、两件父目录依赖、协议、精确运行时，建立唯一execution_v1 CLAIM并保存stdout/stderr、进程END和前后SHA；科学verify.py建立唯一results_v1，先写ATTEMPT，每条CASES append/flush/fsync，最终RESULT或FAILURE包含完整失败与计数。

## 6. 审阅阶段和未闭合事项

七个Python单元分别121、107、89、35、113、71、141行左右；按core/输入/参考，比较器/记录器，理论/协议三个小阶段交根发布。AST-only检查不导入模块、不计算科学数值。

本轮无内容独立性宣称、无训练收敛结论、无全模态骨干权重解。CE坐标避免U饱和不代表条件law或稀有失败概率已知；预算势的LS重加权可能使Gram更病态。本轮也不会改变已冻结旧head、新8偏好、144选择或其全FINISH0事实。
