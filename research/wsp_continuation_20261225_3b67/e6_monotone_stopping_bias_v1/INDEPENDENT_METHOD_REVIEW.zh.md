# 三bias停止方案与固定舍入反例：独立静审

本次仅阅读源码、协议与证明；未执行 ROUNDING_FIXTURE、Fraction检查、合成head、轨迹、任何实际数据/模型、参数候选或新阈值。根原文件保持不变。

结论：证明的主要命题和固定27次舍入反例未发现数学/算序阻断。后续执行须保留第6节列出的来源与失败记录边界；本静审不构成运行批准。

## 1. 核对来源

- PROOF_AND_PLAN.zh.md：9415 B，SHA256 `02d2ead215449007ce6b636a7cd6c66a2011dccb4a8368199095d704a55a6d80`。
- ROUNDING_FIXTURE.py：6372 B，SHA256 `0d62d82f1d670846fb32b1bbb5346bc7bcdea3f5502bbd7c409c835310c88aa5`。
- ROUNDING_PROTOCOL.json：1198 B，SHA256 `4bf84775e9cde877fe607fbd20bca5ecceca389476936d6dff0c8ec265482cfc`。
- 完整原 joint_deploy.py 从 `../e6_core_gauge_bridge_v2/source/joint_deploy.py` 读取：4445 B，SHA256 `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`，与SOURCE.json一致。

原predict确实使用四输出 `w2 @ tanh(w1 @ features+b1)+b2`，最后通过原标量sigmoid（clip±700）和Python float构造三个固定terminal分数。故保持W1/b1/W2、第四bias、表示及decoder的合同是必要的。这里只改变前三bias的讨论没有把它误称为159残差域或原生求解完成。

## 2. 理想共同下降与最低索引

在合法terminal集合非空、全部分数有限的前提下，给所有合法continuation共同减t，内部顺序包括tie都保持。原terminal winner不变；原terminal总winner也不可能被更低的continuation反超。

原continuation winner与terminal winner的差d≥0。当terminal winner是0时，原continuation胜出说明d>0，t=d已经因低索引STOP切换；当terminal winner是4/5时，continuation的索引更小，必须t>d才切换。正文严格/弱门正确。

同一law、同一世界与相同因果状态转移/费用核下，在同一随机环境上归纳：候选若继续就执行原动作，若停止就不再访问下一状态。因此候选访问前缀属于原前缀，inclusive调用数逐轨迹不增。环境费用非负时已累计费用也不增，但terminal答案的风险和收益不随之单调。

有限原正支持足够的理由确由前缀不变量给出。不能把这件事推广为一般候选只需检查旧occupancy。对于不同law，应分别覆盖相应原正支持，或事先冻结其并集。

固定有限支持的d断点产生开区间常策略，加上每个断点等号策略及端点，2K+3是保守代表数。STOP与SUBMIT的等号规则不同，因此单独保留断点是必要的。真实F64参数族的断点并未由此得到资格。

## 3. 实际三bias不共享同一精确变化

真实变化必须定义为 `F(RN64(b_i−t))−F(b_i)`。它们即使都非正，也不必相等。逐坐标单调性不能推出WAIT/READ/REPAIR winner保持。正文第4节的实际动作门足够：原terminal行保持同一动作；原continuation行只可保持原动作或改为原固定terminal winner；mask、表示、状态更新及固定terminal字的来源不变。对全部原正支持满足这些门后，逐轨迹调用数结论可再次归纳。

后续实际候选入口应显式要求t、写入bias和重放分数有限；溢出/NaN不属于“有限共同下降”的模型。t=0直接原字复用正确，不能靠有舍入的零修改计算冒充字节身份。缓存加法筛查必须先与原四输出逐字匹配，不能擅自改为逐行dot或parent_output+delta。

## 4. 固定反例的独立手工核对

设a=2^-52、t=2^-54。三个原bias为(a,−1,−2)。固定RNE下，新bias为(3t,−1,−2)：第二、第三坐标舍入回旧值，实际参数差为(−t,0,0)。这和“所有分数共同减t”不是同一策略族。

root的pre-bias值为(0,1+a,0)。原两个最高continuation均为a，最低索引动作1胜出；实际候选分别为3t和a，故动作2胜出。B的三个Q都为负，原/新均STOP；C的第一个Q均舍入为1+a并选动作1；D禁止continuation并STOP。原轨迹root→B含2次决策，候选root→C→D含3次。候选在原支持root处违反前缀门，反例因此证明“全部bias非增”不足以保证调用减少，而不反驳理想参考策略定理。

源码的 `max` 遍历动作0..5，平分时保留首元素，符合最低索引。27个检查正好为3次bias减法加2个参数版本×4状态×3个head加法；两条最多4步的固定DAG轨迹都明确终止。没有加载Hepta模型，也没有以合成路径代替原世界的收益。

`check_round` 从实际浮点字独立构造精确输入值与真实和/差，用相邻可表示值的中点界核最近舍入；恰在中点时要求结果LSB为0。正数用word±1，负数反向，方向正确。该固定菜单的结果有限且远离maxfinite端点，零符号分支未作为通用signed-zero资格使用；因此不要把这个局部检查器宣称为一般RN64/overflow/division oracle。现有固定例不需要这样的外推。

## 5. 冻结η的 pooled NDU 保证

若η0确为原完整pooled baseline的CVaR95最优阈值，则candidate CVaR不超过其同η0 hinge目标，得到 `ΔCVaR≤20ΔH`。原NDU风险权重1/4、逻辑调用价.01时，`ΔJ≥ΔM−5ΔH−.01ΔC`，符号与系数正确。需要分别以真实候选完整PMF/正确occupancy得到mean与hinge；calls的前缀单调性不能代替它们。

如果未来只冻结一个非最优η，应另加baseline slack `H_baseline(η)−CVaR_baseline`，不能沿用本节无slack结论。这里的CVaR必须在pooled混合PMF上算，不能平均逐world CVaR。

不同tick停止会改变后续occupancy，不能直接叠加原单tick反链改善。正文已经明确。参数硬argmax/NDU的分段常数说法只对固定奖励、law及转移核、仅变化score/bias的本域成立；若物理参数或law同时变化，行动相同也可能改变PMF与NDU。发现/枚举/head核验/DP/环境准备成本应另记，不能只把无backward当作无计算成本。

## 6. 固定微型入口的记录边界

fixture内部核了传入source SHA，单次读取protocol并记录其实际SHA；它没有在自身参数中接收预期protocol SHA，也没有末尾source/protocol after门。根的实际执行包装应在启动前绑定上述精确source/protocol，并在完成后重新核原字，才能声称完整来源前后未变。若外层不提供这些检查，结果范围只能是“记录所读protocol身份”，不能称独立验证了预注册protocol身份。

源码无统一异常收集器；断言、资源或写盘错误可能不形成RESULT。应保留原stdout/stderr/可信失败终态，不凭缺失输出说0次检查，也不自动重跑。成功输出以create-only方式写；CPU2/3、AS64MiB、FSIZE1MiB由代码请求，外层5秒仍须由实际入口实施并保存证据。

在这个固定菜单内，所有预声明政策、calls、实际参数差及27检查都有硬断言，不进行阈值/数据选择。实际执行通过后仍只能报告一次人工数学反例，不能报告真实模型质量提升、通用机器精化或新三bias候选成功。
