# Encoder 有限时域递归 NDU：独立数学与 PEN 接口审阅

## 结论与范围

对最初 v2 的完整正文、合同及固定 PEN 两件原源码完成独立阅读后，发现四处局部问题；作者保留 v2/v3，并在 v4 关闭四项。我已完整取得 v4 正文与合同，逐项核对修订，独立正反重构其相对 v2 的两个文件差分。本限定范围没有剩余确定阻断。

结论是：有限时域误差与可执行目录定理在文中列明的前件下成立，PEN 的真实状态、预留和 paid Emit 可作为未来适配器的接点。本包没有实现或验证一个新的 encoder/belief/critic，也没有取得其统一算子误差、风险误差或完整物理成本界；不能据此宣称实际 NDU 已改善。

任务输入为 index fd94f9a502e7ce2920fe48b08ff99323b9e5a9b4。最终复核对象为 index f88ba939650a5a9679962a54c4c0f2e7bafedc95，主文 47bacc96428650654610249396819bfd7adc8766（40610 B，SHA256 f968d43d6e9b9cb1155c656af06fb85bf73eb5f10837f918cf891afc697b6c1f），合同 af3c9c9491085580cd19ac255ba9fe90033a3730（16567 B，SHA256 95e267b8a2e842d954dccf0b5469242e952909c617dbe9c0e1cf9251e7495e04）。

## 四项发现与关闭证据

1. **E25 的连续时间简化界须明确 L≥0。** v2 未写这一条件。取 N=1、h=T=1、Λ=1、k=0，真实算子恒为1、模型算子恒为0，终值0，d=1、真实 Lipschitz 常数0。若 L=-1，原列出的 L_t≤exp(Lh) 成立，但 Δ=1 不小于 exp(-1)。v4 在正文及 deterministic_bound 合同显式要求 L≥0；原一般有限递推不受此问题影响。

2. **实际调用类型名不一致。** 固定 S4 的真实类型是 HcsnPenPortfolioV1，未定义 HcsnPenPortfolioSessionV1。v4 正文和 execute_one 合同均改为原 HcsnPenPortfolioV1::step。未修改 Rust 源码。

3. **held 的失败描述过宽。** S4 的 used 增量核验在 settlement 前，失败时保留 held；随后 mode/result 合同检查在 settlement 后，失败时保留已结算的 used/remaining，不能再说 held 仍被保留。v4 正文与合同明确区分两种位置，保持原执行事实。

4. **E11 少计内置失败或 deadline 终值的近似误差。** 唯一 atom 为 failure、p=q=1、真实内置终值1而模型为0，成功分支 J/f 无差、TV=0 时，v2 的右侧为0而完整算子差为1。v4 新增 epsilon_term 及其统一域前件，并写入 E11、E12 和机器合同。成功分支误差由原 J/f 项界定，失败分支由 epsilon_term 界定，最后更换概率的误差由 model span×TV 界定；三项相加是有效保守界。若失败改成读取外置 terminal child，则误差走 child 的 e_N，不能同时在算子内再次放入同一个 G 差异。epsilon_term=0 需要两核终值相同的证据。

四项反例或源码定位在 STATIC_REVIEW.json 中保留。它们针对输入版本，不被后续修订抹除。

## 数学核对

**有限归纳与动作覆盖。** 对固定对应动作，加减真实算子作用于模型 continuation 的值，得到 d_t+L_t Delta_next；终端为 e_N。有限 rank 不要求收缩，L_t>1 的乘积仍保留。全历史 Bellman 最优性依赖完整正支、有限最大值和共同预算、时钟、风险承诺下的可拼接性；这些在正文作为前件列明。

双向动作覆盖给两侧最优值界，再与选中策略的合法 lift 误差相加得到2Δ。该因子不能普遍去掉：一阶段真实两动作值为1和0，模型都为1/2，固定 tie 选第二个时 d=1/2、regret=1。只有 abstract→true sound lift 时不能给真实完整菜单的上界；只有 true→abstract covering 时不能部署可能不可执行的模型 argmax。covering-only 归纳也不需要把算子扩展到盒外：对 x≤y+Δ 取逐坐标 min(x,y)，用盒内比较和 Lipschitz 即可。

**非线性递归、belief 与 critic。** E10 是明确的有限 stencil。h L_f_minus≤1 保证 J+h f(J) 比较，L_J(1+h L_f) 是合法 Lipschitz 上界；共同盒和模型比较性仍须分别成立。小 hidden 距离不推出小 TV；两不同确定性点质量的 TV 为1。改用 Wasserstein 时，统一 continuation Lipschitz 族必须覆盖所声称定理中实际使用的全部值函数。

Bayes 的2δ/κ是有效保守界；P(o)、Q(o)都须有正下界，另加投影误差后截断于1。原 rare 示例的 joint TV 为1/32，posterior TV 为1，数值和分母结论一致。未知或零模型分母不能通过删除真实分支处理。一般隐藏 driver 的条件均值不能自动替代完整非线性过滤算子。

E16 的 rho、alpha 分账和 E18 区间端点界成立。E24 的2K_Q距离项需要整个同一合法菜单上的 backup 连续性；仅最优 value 连续不能保证扰动后所选动作的 regret。训练样本误差和数学域上界没有被混同。

**根 law 与风险。** 同一真实 joint atom 上的 p 同时约束价值、时长、失败、费用与风险；每个真实正支都要有 child capital。sum(q*c)+span(c) TV(p,q) 控制 sum(p*c)，再由 terminal domination 和 tower 给根风险门。固定根权重的凸包可用顶点覆盖的是这些线性风险期望，而不是任意 recursive value。

一个独立静态反例支持 v4 的限制：两个已观察组各质量1/2，终端 G=(1,0,1,0)，权重顶点为(1/2,0,0,1/2)和(0,1/2,1/2,0)。对每组先条件期望，再作用 psi(y)=(y+y²)/2，根取两组平均。两个顶点值均1/2，中点值为3/8。因此一般 recursive worst-law 目标不能只核顶点。v4 正确要求同一个 policy 在整个 U 上的统一界，并保留非矩形 root-law 的限制。

## 与真实 PEN 的接合边界

本轮全文读取 S4 ac26a4f90343f55a19e6464cd8050efc78c16121 的254行，以及 S5 b421c3b84f95dacabecfe573ca8bff83eb82b56d 的318行。

S4 是两个非 Clone 私有 child session 的单一所有者。step 检查 Ready、输出未关闭、point/call 上限，先扣 remaining 并增加 held，再委托原 child；核实际15维 used 增量后结算。只有成功 Emit 和正确的 Emitted 状态才设置 paid/output；两路 paid 才 Complete。S5 在 refine 前保留一次 Emit，逐操作 debit；控制边界完成 finite-word 检查后才推进 point。原 Emit 保持 sum/8 与 latest last，以及声明的480 readout FMA、24 feature divisions。attempted_logits 不能冒充成功输出。

view/events 是观察接口，没有恢复 session 的入口。外部 snapshot/feature/critic/belief/lookup/复制和加载费用仍需另计。原代码没有实现本合同提出的条件风险资本、完整时钟/交付模型或统一误差认证。合同对此保持“proposed caller adapter”范围，因此不能把字段相接提升为新算法已经运行。

## 字节与差分核验

18个源/索引/历史修订对象，共286271 B，首末完整读取逐字相同。v1→v2 正文9 hunks、+26/−21；v2→中间v3 两文件8 hunks、+22/−13；v2→最终v4 两文件12 hunks、+37/−21，均独立正向和反向零模糊复原。v4 的正文、合同、bindings、MF与索引关联核同。

STATIC_REVIEW.json 保存13项数学核对、21项原接口文本核对、16项最终元数据与修订关联，以及四项发现。它们是静态检查，不是运行资格次数。

未执行新增有理示例，也未把其102个预期断言计为本审通过；该 JS 与执行计划未纳入本轮源码语义范围。未重新审原论文或整个连续 BSDE 理论；连续部分仅核本文件列出的条件和所给有限误差延伸。候选执行、H、宿主、模型、编译、数据读取与 ref 写入均为0；本审仅保存不可变报告。
