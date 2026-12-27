本目录的 bounds.py 只实现第 7 节条件敏感性公式及其 tail/动作/滚动组合；第 6 节通用 planner 适配器仍是另一个设计，不属于此实现。全部常数是声明假设，未从数据估计 uniform TV。首次资格尚未执行。

# 无限折扣规划：截尾、区间、闭环与模型误差

**只推导、只设计。** 本稿不改 bounded_action_v1 六源，不执行新的 planner、资格、native、D/E 或训练。数学结论针对固定的声明模型，不是已实现的无限规划器或生产 MEM 收益。

## 1. 冻结前提与阶段界

沿用 finite_future.py、moment_future.py、bounded_action.py：hidden tag 的有限 event/payload/observation 联合核固定，且不依赖控制动作、实际 MEM 或理想 MEM 的值。策略只使用已出现的可见 history；未来最小化在相同 (observation,payload) 的隐藏来源合并之后进行，不能读取未来真 event。

决策时已知当前 payload、已确认的实际 first/latest/valid 和理想 MEM/tag belief。先执行当前实际 MEM 动作，再与当前理想 MEM 比较；下一隐藏 event 更新理想 MEM并产生下一可见分支。两槽共用有效位，无效值为零，数值在整数网格 [-L,L]。HOLD、WRITE、RESET 的 calls 为 2、4 或 5、4。代价 g 为当前可分二次/validity 损失加 c*calls/5，c∈[0,1]。

已有上界 C=4/5+c。调用数至少为 2，所以还有公共下界 m=2c/5，范围宽度 C'=C−m=4/5+3c/5。这是冻结 transition 的确定推论，不是实验调参。每阶段减去 m 不改变最优动作。

h=future_steps 表示当前之后 h 步，总长度 h+1。无限目标要求固定 0≤γ<1。令 x 包含 moment belief、实际 MEM、payload：

Jπ(x)=EπΣ(t≥0)γ^t g(x_t,a_t)，
V*(x)=infπJπ(x)，
Q*(x,a)=g(x,a)+γE[V*(x_1)|x,a]。

m/(1−γ)≤V*,Q*≤C/(1−γ)。有限价值单调有界，统一几何尾界趋零；Bellman 对有界函数差至多放大 γ 倍，得到唯一有界解。七矩有限阶段充分性也延伸到一致极限，因为事件线性、核不依赖被省略的理想状态细节、损失可分二次。hidden tag 仍不能丢弃；动作依赖或值依赖新核没有自动获得同一闭包。

## 2. 截尾与一次动作误差

Q_h 是 h+1 阶段、零终端值的动作值。任意第一动作 a 满足：

γ^(h+1)m/(1−γ) ≤ Q*(x,a)−Q_h(x,a) ≤ γ^(h+1)C/(1−γ)。

所有策略的尾阶段都在 [m,C] 内；统一下界加到有限代价再取 inf 得左界，有限最优策略接任意合法未来策略得右界。

根质量 W>0 时，Q̄_h(μ,a)=WQ_h(μ/W,a)。原有限区间 [L_h,a,U_h,a] 可转换为：

L∞,a=L_h,a+Wγ^(h+1)m/(1−γ)，
U∞,a=U_h,a+Wγ^(h+1)C/(1−γ)。

有限下界还可提高为 max(L_h,a,WmΣ(j=0..h)γ^j)。有限 ε_h 动作的无限 Bellman regret 至多：

ε_h+γ^(h+1)C'/(1−γ)。

证明分别对选中动作用尾上界、无限最优动作用尾下界。用 C 替代 C' 仍正确但更松。有限 exact_action 不能直接称无限 exact_action。

完整求得的截尾区间随 h 嵌套；不同预算的部分区间不自动跨 h 嵌套。只在全部 context 相同时才可相交旧证书；不同实际时刻的 belief/MEM/model 不能混用。

## 3. 原始 prefix 质量与区间

节点 μ 质量为 s，child μ_z 已含根到该可见 prefix 的概率，Σ_z|μ_z|=s。合并相同可见 z 后：

Q̄*_a(μ)=ḡ_a(μ)+γΣ_z min_b Q̄*_b(μ_z,actual_after_a,payload_z)。

child 已有 raw mass，不能再乘 P(z) 或 |μ_z|。calls 项也须乘 s。不同动作的实际 MEM 后继不同，不能因 hidden branch 相同就合并动作值。

未展开无限节点的每动作区间可设 [sm/(1−γ),sC/(1−γ)]。完整展开取即时 ḡ 加 child 的 min/sum；非负 γ 和 min/sum 单调性保证包含关系。ḡ∈[sm,sC] 与质量守恒还保证旧区间内单调收紧。

γ^d s C'/(1−γ) 可作深度 d 节点的计算优先级，只是启发式。分支概率 1/4、归一化续值 1/2 时，父贡献为 γW/8；多乘一次概率会误成 γW/32。正比例缩放只对成功返回且资源未触发的路径保证齐次；位数/预算拒绝不要求等价。零质量只提供形式零值/HOLD，不授予 owner 动作。

## 4. 严格 tie、停止与闭环累计

候选 a 取最小上界，平上界按 HOLD、WRITE、RESET 顺序。只有对 b<a 有 U_a<L_b，对 b>a 有 U_a≤L_b，才能证明与无限参考的固定 tie 动作相同。例如 WRITE=[1,1]、HOLD=[1,2]，真实二者可能相等，WRITE 的成本 regret 为零仍不符合 HOLD 优先。

一般 Δ=U_a−min_bL_b 给出 0≤Q̄*_a−min_bQ̄*_b≤Δ。仅 Δ≤εW 才有归一化 ε 证书，可交叉相乘比较。ε=0 仍要求严格 tie；ε>0 可与参考 tie 动作不同。未满足时 action=None/status=unresolved，candidate 仅诊断。

无限目标不保证有限预算必定证明动作。真实 tie、很小 action gap、γ 接近 1 或深度太小，都可一直 unresolved。不能移植有限资格“最大预算必须完全收敛”的要求。

在同一正确模型的真实执行中，δ_t=Q*(x_t,a_t)−V*(x_t)。Bellman 等式逐步相消给出：

E[Σ(t<T)γ^t g_t+γ^T V*(x_T)]−V*(x_0)=EΣ(t<T)γ^tδ_t。

V* 有界且 γ<1，令 T→∞：Jπ−V*=EΣγ^tδ_t。每轮若 δ_t≤ε_t，总界是 EΣγ^tε_t，统一 ε 时为 ε/(1−γ)。若每轮只是同 h 的有限 ε_h，则：

Jπ−V* ≤ ε_h/(1−γ)+γ^(h+1)C'/(1−γ)^2。

直接覆盖无限 Q* 的区间证书已包含尾部，不再另加截尾项。一个 tag、实际/理想均有效 (0,0)、payload=0、event 永远 HOLD 时，HOLD/WRITE 都保持同状态，但 WRITE 每轮多花 2c/5；单动作误差 2c/5 会累计成 2c/[5(1−γ)]。

固定 episode 的参数编辑单调性不是这条定理。本稿不保证外部 NDU、模型不断变化时的学习收益或 RSI。真实 owner 未提交动作时，下一轮必须读已确认状态，不能把提案当成执行结果。

## 5. 失效条件

γ=1 时，仅有界阶段代价不足以控制无限尾部；c>0 时每轮至少 2c/5，所有无限总成本发散，∞−∞不是 regret。须另有吸收/终止及可计算剩余代价界，或另立目标。有限 h 的 γ=1 仍是旧接口合法输入。

若 READ/WRITE 改变下一观测，资源延迟改变 event，或用户/工具响应依赖动作，当前三个动作共用 predict 的实现失效。正确 action-conditioned 核可另建合同，但当前七矩和代码没有自动合格；核依赖遗漏的理想 MEM 高阶细节时，七矩本身也可能不充分。

observer belief/模型失配时，声明模型区间不是现实逐轨迹保证。每轮换模型也不能用同一 V* 望远镜相消，须另加漂移合同。当前 calls 是 projected MEM calls，不包括规划、日志、网络、issuer、重试或真实执行成本。

## 6. 下一实现合同

先独立 discounted_tail_v1 薄适配器，固定旧六源，保留 h∈{0,1,2}，无限目标只接收 γ<1。调用有限 planner 后加精确 tail、重新做无限判据，输出有限/尾部/无限区间、regret、context 身份和预算消耗。先明确哪些情形 unresolved，再另开版本加深 prefix；不能只删旧 horizon 检查。

同总预算须有联合账本：tail、证书比较、root scaling、预测和失败空间尝试都按冻结规则计费，不得每个候选或每次加深刷新完整预算。跨 stream 比较还需 episode 总 work 账本。逻辑 work、节点和检查点位数不等于机器指令、全部 Fraction 临时数或硬 wall 上限。

storage_limit 保留最后完整区间；work/bit 失败沿用旧合同不返回计划。若想异常后回传旧证书，须另实现原子保留，不能导出中途更新树。

建议预声明 γ=0 退化、无限 γ=1 拒绝、解析 self-loop/吸收模型、γ∈{1/2,9/10,99/100}、c∈{0,原 COST,1}、严格 tie/分离/必须 unresolved、W∈{1,1/17,2^-60}、稀有分支/零质量、同联合预算的前缀/拒绝，以及有限 T 望远镜恒等式。具体计数在实现后、首次执行前冻结；有限 Q_h 不是无限真值。这一建议没有新 D/E、native 或 owner 调用。

## 7. 统一条件模型误差

两个模型须在相同完整可见 history/action 下满足：条件期望代价差≤e_c，下一可见 kernel TV≤e_p，两边代价∈[0,C]，0≤e_c≤C、0≤e_p≤1，并有共同合法 history-policy 类。kernel 必须覆盖策略可见的全部下一输入，包括若可见的 reward/cost；不能只选一个较小的 observation 字段。条件对所有相关 history/action 统一成立；有限 D 平均预测误差不够。按所有状态表述时需补全零概率 history 的条件核；随机策略在共同 history 使用共享随机数。

最大耦合保证前 t 步 prefix 仍相同的概率至少 (1−e_p)^t。相同时条件期望代价差≤e_c，不同时至多 C。因此第 t 阶段差≤e_c(1−e_p)^t+C[1−(1−e_p)^t]。耦合对象是 history，代价使用其条件期望函数；不要求随机代价逐样本也耦合到 e_c。

令 S_H(q)=Σ(t=0..H)q^t，得到：
B_H=C S_H(γ)−(C−e_c)S_H(γ(1−e_p))。

H=0 得 e_c，e_p=0 得 e_c S_H。由 1−(1−p)^t≤tp，上界为 e_c S_H+(C−e_c)e_pΣtγ^t，也蕴含常用 e_c S_H+C e_pΣtγ^t。

可达例固定为策略仅观察 good/bad 状态，cost 是评价统计、不作为策略观测：真实 good 每步以 e_p 到吸收 bad，good cost=e_c、bad cost=C；名义 good 永远 good、cost=0。共同 bad 状态上两边均定义 bad 吸收且 cost=C，使状态合同完整。真实 t 时 good 概率为 (1−e_p)^t，逐项达到差界。若把不同 cost 直接提供给策略，其完整观测 kernel 的 TV 会改变，不能沿用 e_p。它是声明条件的敏感性例，不是 MEM/scorer 实测。

同一策略值差≤B_H，共同策略类取 inf 后最优值差≤B_H，固定第一动作 Q 差也≤B_H。名义 δ 次优动作的真实有限 regret 通常≤δ+2B_H，不能只加 B_H。H=0、e_p=0、名义两动作 costs=(b,b)、真实 costs=(2b,0)、0<b≤C/2；名义 tie 选首动作。每动作模型误差≤b，真实 regret 恰为 2b，说明一般双边合同不能删除这个 2。

真实无限第一动作 regret 可由名义有限 δ、模型误差和真实 tail 合成 δ+2B_H+T_H，T_H=γ^(H+1)C/(1−γ)。若真实阶段还共同有下界 m，可取 T_H=γ^(H+1)(C−m)/(1−γ)。B_H 比较有限 H+1 阶段，T_H 补无限目标；不能把 B∞ 与 tail 重复叠加。每轮重复使用仍须按第 4 节累计。

γ<1 时：
B∞=C/(1−γ)−(C−e_c)/(1−γ(1−e_p))
≤e_c/(1−γ)+Cγe_p/(1−γ)^2。

余项精确为：
B∞−B_H=Cγ^(H+1)/(1−γ)
−(C−e_c)[γ(1−e_p)]^(H+1)/(1−γ(1−e_p))，
它非负且≤Cγ^(H+1)/(1−γ)。

γ=1 仍允许有限 H 的敏感性界，不允许无条件无限结果。若两模型共同满足 [m,C]，可对减去 m 的代价使用范围 C−m，并取不超过该范围的有效 e_c。本稿没有估计或认证真实 uniform TV，也不把 action-dependent 核当成当前七矩闭包。

## 来源身份

冻结源清单 SHA-256：d0b9e16ded26e7cd7445c867eb53a45370f222e7af9dc8f68db9c38789da4f92。
bounded_action.py：1147d8bd8ea6292bbdce502aa8768b11dfdeefdaffea0cf18344633d2dc1cb54。
旧 THEORY_ZH.md：799e76c2f2e24f1748db608b31e6f10100cc03b081dc31856b4d030c62c8004f。
finite_future.py：4ccfb2d27bdc598f668f8b8e34ed3b2d1a8ea62f8f11acec097189e4ad6837fb。
moment_future.py：cfe8caa9a80b1b0e4d920e39724fd606a83cef40bd969c5e7e7f761a322daefe。




