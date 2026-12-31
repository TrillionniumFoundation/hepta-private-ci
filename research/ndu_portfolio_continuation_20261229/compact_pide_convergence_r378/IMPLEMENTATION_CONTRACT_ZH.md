# 紧致非局部 NDU 后继的实现与验收合同

状态：SOURCE_ONLY。本文件把 COMPACT_PIDE_COMPARISON_ZH.md 和 POSITIVE_SCHEME_CONVERGENCE_ZH.md 的数学前件映射为可以逐项审阅的接口，不宣称已有 runtime 满足这些条件。新科学执行、风险求值、模型／训练、native、provider 调用均为0；不新增实际菜单或重跑既有菜单。

## I1. 最小模型记录

一次模型定义必须完整、固定地提供：

| 字段 | 数学要求 | 不足以替代的材料 |
|---|---|---|
| mode table | 有限 prefix／budget 标签、STOP-only 标记、直接 g_i | 仅一个 encoder 向量 |
| latent domain | 明确采用周期 T^d；周期坐标／接缝实现一致 | 未定义边界行为的有界 box |
| admissible controls | 每个模式固定紧 A_i；包含真实资源约束 | 随 continuation value 改变的候选集合 |
| joint labels | 固定有限完整情景 k，目标 mode、latent reset、cost、物理 charge 同行 | 仅各模态 marginal 概率 |
| coefficients | b、σ、λ、R、r、c、C 的原始函数／源码身份及共同正则性界 | 只在 visited states 的数值导数 |
| policy profile | 固定 β、κ、ρ、λ_H，逐节点 barF_h／H_h 次序 | 运行时为提高值调整风险偏好 |
| initial-state contract | encoder 保留的完整状态及必要 belief／age／budget，或严格误差模型 | 表征维度足够大的经验直觉 |
| termination | 所有 STOP-only 行直接输出 g；其余包含可选 STOP | 把 g 再送进 H，或对空动作集默认 max |

budget 是有限离散标签。每个 label 的 charge 必须逐支撑合法；不得将超预算结果的正 nominal mass 删除或把 budget 私自连续化。随机生成器中的 joint label 可包括共享 shock 后所有输出的完整联合结果，不能用单模态随机选择替代。

## I2. 前件的可核材料

C1 的 b／σ Lipschitz 常数必须覆盖整个 latent 域和全部合法动作，可由解析原语、严格区间传播或独立完整证明给出。对其他系数应给联合连续性或明确统一连续模；有限 lookup 中相邻点接近不能证明连续函数实现的全域性质。

风险参数和 H 至少给出 ν=κ+ρ−|λ_H|>0、m_h≥1/2、m_h−exp(−κh)≥νh/2 的有效 h 范围，以及完整 Λ_max、费用／reward／STOP 界。严格正的 ν 不能只从一个点处 H' 推出。

λ 可为零；实现有限风险原语只在正 nominal 支撑上计算密度，仍保留原联合 label 的身份。理论允许 λ→0，没有为通过求解而添加人为 probability floor。若在实现中添加 floor，必须作为不同模型并重新计入 law 误差。

真实 reset 若由硬阈值触发，需先分清：

- 固定有限强度 jump 核适用本文；
- regular diffusion 的首达边界可能在边界层产生 O(1) 单步触边概率，不适用 p_jump=hλ 的统一展开；
- 连续动作造成跳跃式 mode／charge 切换时，必须额外证明相应分区／覆盖结构，不能直接使用本文的连续 action-grid 合同。

## I3. 网格与求解接口

正式候选在运行前应冻结 h 列表、周期空间网格、noise stencil、动作网格及 tie-break。有限量的 h 只能验证这些离散任务，不能用 observed trend 代替 h→0 定理。

正插值需要保存或形式证明：所有权重非负、和为1、节点位置局部、局部仿射重现、周期坐标正确。先插值每个 noise／jump 分支，再调用 barF；禁止把插值节点概率并入风险 law 后声称目标不变。需要核 ε_x²/h→0 的整个族；若只有一阶插值，改用真实误差/h 条件。

最小求解顺序是：

1. 对同一完整网格 W，逐状态／逐合法 action 构建完整 joint payoff rows。
2. 以固定 h、β 和该 nominal law 调用单调风险原语，保留严格值区间及任何活动面／支撑边界。
3. 在该同一 rhs 上求 H_h 的严格逆区间；记录根预算、真实 H 评价包围和失败状态。
4. 与直接 STOP 比较，按预先声明的 tie-break 形成新的 W 或 candidate policy。
5. 在完整网格计算同一 frozen W 的 residual 和 evaluator error；未达 (S14) 的界不得宣称值误差达标。
6. 如需全连续动作 gap，另外核 (S13)；只枚举当前 finite action grid 的最优不能自动改称连续动作最优。

这一顺序是算法合同，不是本轮新增可执行科学或一次已完成资格。可复用现有单调有限 law 原语，但 h 缩放、成本次序、目标 H 与资源 owner 均须新绑定。

## I4. 数值误差预算及停止语义

所有误差必须指向同一目标 profile 和同一 W。risk 包围、H inverse residual、payoff／cost 的算术误差、完整 nominal law 误差、STOP 误差和动作覆盖分别记录，之后按 (S16) 在正确层合成。

固定 h 的充分接受式是

\[
 E_{\rm value}=(\eta_h+e_h)/(1-a_h)\le\varepsilon_{\rm requested}.
\]

要声称整个族收敛，需证明这些输入界随 h 满足 o(h)，或另给更强的稳定性误差论证；不能把当前一组 float tolerances 原样带到所有更小 h。若根预算／空间预算／时间预算先到，保留实际 residual 和区间，状态为未达要求，而不是通过减少动作／状态／支撑重新定义目标。

两条精确区别：

- 数学收缩保证存在唯一 fixed point，不保证某个固定 CPU 秒数足够。
- 真实 residual 已达标可以给当前有限网格的值界；它不自动证明 encoder、nominal law 或物理 boundary 的正确性。

## I5. 固定模型全局值与真实生成控制的接合边界

本文 S19／S20 给的是同一有限递归算子下的策略值损失，coverage 只加一次。连续空间解是这些指定算子的唯一粘性极限。若要认作一个真实连续时间 joint generator 的全局反馈值，还需另外交：

- 正确的完整 Markov 状态和受控过程存在／唯一或合适弱解合同；
- 可执行策略类、信息结构、矩形可拼接性和相应 DPP；
- 与本文相同的递归风险、费用、H、STOP 和物理时钟；
- 初态与输出 readout 的真实身份及模型误差；
- 有真实 boundary 时的吸收／反射／first-passage／reset 条件及比较论证。

连续 allocation 一般改变 next-state law 和 W(R)，因此不继承静态 α 暴露问题的凹性。本文通过完整 max 与 action coverage 处理；没有证明共享 NN θ 的全局最优或宣称 HIA 本身会产生这些数学前件。

## I6. Encoder 全初值的一个严格但有限的推论

若 encoder 确实输出相同合法模式 i，并把真实初始 x 近似为 \hat x，且 dist(x,\hat x)≤e，则唯一连续 U 在紧域有连续模 ω_U，故 |U_i(x)−U_i(\hat x)|≤ω_U(e)。

这只给存在的模。要作数值初值界，必须另给可计算的 ω_U 或 Lipschitz 上界；本稿没有证明 U 的 Lipschitz／C² 正则性。若 mode、prefix、预算、belief 或 age 错误，latent 距离小不控制该误差。

若另有一个真实初态 coupling，使“模式一致且 latent 距离≤e”的概率至少1−δ，并且 U∈[−B,0]，则对固定初态分布的普通平均 readout，

\[
 E|U(S_0)-U(\widehat S_0)|\le\omega_U(e)+B\delta.
\]

δ 和 coupling 的来源仍须外部验证。这里没有把 E_x[conditional recursive NDU_x] 换成对混合 input／output law 一次性风险；后者是另一个目标，不能直接使用本式宣称完整 NDU credit 已闭合。

## I7. reset 连续性缺失的具体例子

即使严格 proper，也不能省掉 reset 的连续性后照称得到一个连续值。取环面一维，一 active mode 和一强制 STOP mode。STOP mode 的终值为 G(x)=(cos(2πx)−1)/2∈[−1,0]；active 的直接 STOP 为−2。设 β=0、κ=λ_H=0、ρ=1、b=σ=r=c=0、jump rate=1、jump cost=0。

令 active reset R(x)=0 当 0≤x<1/2，R(x)=1/2 当 1/2≤x<1，按周期解释。这个 R 不连续。pointwise continuation 方程为 G(R(x))−2U(x)=0，给 U=0 或−1/2，且都高于直接 STOP；不存在满足它的连续 U。有限 h 的同一 E/H fixed point 也恰为 G(R(x))/2。

这不是对一般不连续系数粘性理论的反驳，而是说明本包的连续解／统一收敛结论没有越过 C1 的前件。真实 hard reset 需要匹配边界或分区模型，不能只把距离 guard 作为连续 feature 就忽略触发规则。

## I8. 本次闭合与仍未闭合

已闭合为纸面定理：

- 有限 jump、可零 nominal intensity 的严格 proper 周期系统比较；
- 完整非局部半松弛收敛、唯一连续解和一个共同值盒；
- 可核 residual／求解误差／动作覆盖的精确放大因子；
- 同一有限递归模型的全局 grid policy 含义及适用范围。

仍未作为实际资格闭合：

- 任意真实 HCSN first-passage 边界、非周期 age／budget 连续流；
- 实际全模态 decoder 的完整 joint law／encoder 充分性；
- 连续时间 stochastic control value 的 DPP 身份；
- 神经参数训练的全局优化；
- 新 h 族的源码实现、机器包围与实际运行；
- finite-h 真实任务的时间／空间成本。

这些开放项不是通过重新命名现有 R377 结果消除。本包新科学执行计数明确为0。
