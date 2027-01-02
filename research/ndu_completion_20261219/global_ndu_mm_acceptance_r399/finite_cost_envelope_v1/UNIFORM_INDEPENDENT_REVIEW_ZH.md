# uniform_moments 独立源码与已保存功能证据审查

## 结论与先说明的限制

完整阅读新核267行、10项测试165行、原Arithmetic256行、实际功能owner及保存结果。
没有发现共同支持/同时事件前件下的数值公式、正常成功路径或总受检运算界的确定阻断。
本审查没有导入、调用或重跑任何候选、测试、统计采样或模型。

一个确定的证据范围必须保持：test_uniform_moments.call() 的 finally 只将
status/completed_rows/arithmetic_total/batch_count/first_error 写入 CASES；
成功返回的完整 journal 和第65行失败时的原操作数/超限结果没有写进实际 CASES/RESULT。
原owner也只序列化 tests.CASES，并未另存这些内存对象。
因此原10PASS是有效功能测试事实，不能升级为“所有实际完整journal已独立保存数据复核”。
本审查没有重建缺失journal或复跑以补齐。原实际保持原字。

## 1. 精确来源与阅读范围

- research发布身份：c6e20e5a5671956618a4a39d12c6c99d56ec7124（根提供）。
- uniform_moments.py：13732 B /
  156f5aa2fb17a6d2718beccb5c1b88a0b4d486783c7e6200c248578e362acaa7。
- test_uniform_moments.py：8818 B /
  ab598d36cff706658f9e8481339b55e9982289a8333a7c356ad4b1aa036f5b07。
- finite_cost_envelope.py：11818 B /
  c9f3edb940b6136a35278e0c152815491f4a7a1d55bc24b41f85b7517f9db415，
  与既有模块和本轮line-search依赖完全相同。
- 原理论 c54056c832f8e8df52324d9ca41a0b294044b882 及已封独审
  32c3b94cb3aed4f242076bd2f03411869c68b7f6 已完整阅读；本报告不把该定理重算为新贡献。
- 当前本地所有原文件在本包完整保留。原FUNCTIONAL_RESULT/CASES/双流/owner只读，
  不是本代理的新执行。source before/after 与本次完整原文的针脚接合。

## 2. 条件数学与实现

所有通道的真实净终值与观测值必须共同位于同一 [L,U]，D=U-L。
机制、encoder、cohort及净终值语义须固定，真实完整联合行在目标law下iid。
n及统计失败预算也须预先固定，或有另外已证明的同时/停时覆盖；本固定n界不自动允许看数据再改n或alpha。
不要求同一行的通道独立。source中的字符串标识和行SHA只做字节身份，
不证明这些物理前件；五个admitted标记保持false是正确的。

中心 h=(L+U)/2，Z_i=X_i-h。
均值坐标d个，上三角原二阶坐标d(d+1)/2个，M为两者之和。
中心值范围宽D，乘积范围宽≤D²/2。联合Hoeffding事件给
所有均值误差≤Dτ，所有中心二阶误差≤D²τ/2。
τ=min(1,t)；t>1时用原支持的确定界是保守的。

实现对每行累加全部中心值与上三角乘积，再恢复对称矩阵。
所以后续 wᵀSw 包含完整off-diagonal两份；不是误把上三角和当全矩阵。
对任意simplex w，非负系数绝对和为1，均匀有
mean误差≤Dτ，variance误差≤min(D²/4,3D²τ/2)。
权重依该批数据选择仍在同一同时事件内；不需要对最终w再做数据独立假设。

给定所有行/通道测量误差同时覆盖，令 r_k=max_i radius_ki，
R1=n^-1Σr_k，R2²=n^-1Σr_k²。
逐行组合误差≤r_k；中心投影的L2收缩给经验标准差变化≤R2。
两侧标准差均≤D/2，故方差扰动≤D R2。
代码取R2上包围，不低估该项。
测量区间可以数据依赖，但其全cohort同时覆盖事件必须成立；
若只有概率覆盖，联合失败预算是alpha_stat+alpha_measure，无需事件独立。

故代码
e_mu=min(D,Dτ+R1)，
e_v=min(D²/4,3D²τ/2+D R2_upper)
安全覆盖真实总体矩与观测经验矩之差。

令 K(v)=βδ(√(1+v/δ)-1)，β≥0、δ>0。
K递增、凹且K(0)=0，所以
|K(u)-K(v)|≤K(|u-v|)。
代码的统一目标误差 E=e_mu+K(e_v) 用外向root上端再放大，
不需要βD≤1。β=0分支正确只取e_mu。

均值/协方差均从同一完整矩求出，gradient
g_i=Ehat X_i-β Covhat(X_i,Y)/√(1+Varhat(Y)/δ)。
有号协方差分别除根上下端后取min/max，方向正确。
凹性给完整连续simplex的经验gap
g=max_i gradient_upper_i-Σw_i gradient_lower_i。
因此总体regret≤g+2E；所选目标区间为经验目标区间±E。
这里的g已经是求解候选的全simplex误差，不能再将一个任意局部停机值替代它。

## 3. 准入与未知费用

类型门拒绝非Fraction、bool维数/精度、None半径、负半径、缺行、
重复row_id、少通道和越界observed value；固定分母不会删除UNKNOWN行。
真实值支持不是从observed value检查自动证明的外部事实。

缺失费用不能被置0。若有可信的有限成本/净终值区间，
可另由真实producer给合法anchor和覆盖全误差的radius，保原行数；
若无有限支持或结算/单位/动作对应关系，不能凭本API把物理准入改true。
共同随机费用必须已经在同一行各列的净终值内，后续协方差不得移除。
categorical routing、随权重改law、共享NN重训和启用成本跳变不在本affine simplex law内。

## 4. 逐段精确操作上界

设 p=d(d+1)/2。以下只数_Arithmetic.begin受检调用，
不把hash、输入比较、整数confidence比较、序列化或gcd/isqrt内部步骤说成免费CPU。

准入与共同中心：d+6。
每行：d次中心化、d次累加、2p次乘积/累加、3次半径量，即
2d+2p+3=d²+3d+3。
一批最多64行，d≤16时64*307=19648<原每Arithmetic的50000门。

最终计算：
- β=0：2d²+p+10d+19；
- β>0：2d²+p+15d+35。
最宽d16正β最终923，加准入22，为945，低于预留2000。
n≤16384时行运算最多5029888，全调用最多5030833<5100000。
原Arithmetic虽分批创建，但completed批数计量与active/final合计、准入静态总界
共同阻止把分批reset当成无界总工作。

7562行/d4：每行31，行总234422，准入10，final137，合234569；
与原保存摘要相同。
d16/n1/β0：307+22+827=1156；
d3/n1/β100/宽0：21+9+104=134。
d2/n2/正β：26+8+76=110。
这些是独立源码计数，不是本代理重新运行候选所得。

每个成功调用始终有一次RMS root；β>0再有经验risk和误差risk各一次，总≤3。
即使RMS为0也真实调用原isqrt。参考coarse测试另有一次Decimal.sqrt；
不能把参考根混入候选3根上限。
Fraction接受结果仍≤256位，临时加法可到513位、乘除512位；
q≤512与alpha≤256位的直接整数置信比较可到768位，未冒称也是256位Fraction。
root缩放整数≤384位，均是有限的另外整数工作。

## 5. 失败前缀的实际范围

当前API journal保完整不可变request、completed批的累计精确矩/行顺序摘要；
完成批的逐操作trace按合同删除，只保当前批与final_arithmetic完整trace。
输入和累计批次随n增长，整体内存不是O(1)；有界的是单个active操作日志。

第65行用 1/(2^200+1) 的原回归：
此前64行centered sums为0；该批832ops，加admission8；
新行中心化2、sums2、首平方乘法进入后超位宽，合845。
原Arithmetic先保result再验位宽，因此源级调用者可取得失败原值。
实际测试确实断言了该内存前缀，但持久化CASES只保它的摘要，这是本报告首项范围限定。

最终结果字段在所有运算结束后整体update；此前发生的拒绝仍有final_arithmetic操作轨迹。
这些轨迹不一定提供友好的逐阶段命名字段，但数学操作并非被默默重算。
如果未来owner引入可捕获的异步异常，completed_batches.append与del active_batch之间
应避免把同一批同时计两次；当前功能owner超时用进程组SIGKILL，
本报告不把该未来边界写成已发生失败，也不据此否定正常数值计数。

## 6. 原实际与建议

完整原stderr给10 tests OK、无失败；已保存record列23个记录：
9成功、14预期拒绝，另一个nonempty journal测试故意不进入CASES。
那次调用在API起点拒绝，保原非空dict不改。
原source before/after、0字节stdout和1481字节stderr的pin与本次完整读回相同。
这些只是保存字节/来源接合，不是重跑10例，也不是补造缺失原journal。

后继需要可独立复验的真实消费时，建议保存完整输入一次、
每个完整批的精确统计/哈希、最后语义返回/根见证，以及失败active trace；
不要只沿用本功能测试的CASES摘要。应新设明确物理/输出预算，
不倒填这次未保存的值。
后继主动搜索可直接消费这些同批一二阶矩，需新的moment-only入口和总预算；
不能把旧256场景checker的限额改标签后用于7562行。

本报告未更改原source、原执行或任何普通Git ref；新增候选、模型、H、CI调用均0。
