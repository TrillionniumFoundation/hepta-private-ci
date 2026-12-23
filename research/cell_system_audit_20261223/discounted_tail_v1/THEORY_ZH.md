# h≤2 的无限折扣动作区间适配器

## 已实现的范围

discounted_tail.py 只调用一次冻结的 bounded_action_v1.plan，h 仍限定为 0、1、2；在有限区间上加精确几何尾界，然后重新判定动作。它没有执行无限树搜索、MEM、训练、模型估计或 owner 事务。无限目标只接受 0≤γ<1，γ=1 即使 cost=0 或根质量为零也拒绝；旧有限接口仍支持其原有 γ=1。

信息合同与旧模型一致：固定被动 tag/event/observation/payload 核；未来只按可见分支选择动作，先合并隐藏来源再 min。真实模型依赖动作、MEM 值或未保留高阶状态时，不能直接使用本合同。所有 guarantee 都针对声明模型的期望。

## 精确尾界

冻结 loss 在 [0,4/5]，calls 为 2、4 或 5、4。故阶段代价范围为 [m,C]，m=2c/5，C=4/5+c。h 为额外未来步数，包含当前共 h+1 步。对每个动作，有限 Q_h 与无限 Q* 的差在

[γ^(h+1)m/(1−γ), γ^(h+1)C/(1−γ)]。

任意策略的所有尾阶段都落在同一范围内；取 inf 保留下界，有限最优策略接任意合法后续策略给出上界。无需知道真实未来 event。

根质量 W 的有限区间 [L_h,U_h] 变为

[max(L_h,WmΣ(j=0..h)γ^j)+Wγ^(h+1)m/(1−γ),
 U_h+Wγ^(h+1)C/(1−γ)]。

旧 planner 已在 child moments 中保留原始 prefix 质量，本适配器不再乘分支概率。它只在根区间加一次 tail。W=0 仍校验原输入，得到形式零值及形式 HOLD，不能授权真实动作。

完整有限展开的各 h 区间形成无限值的嵌套上下界；部分展开时只保证同 h、固定 context 的预算前缀单调收紧。正比例质量缩放在数值/资源检查均成功时保持区间同比例、展开路径及归一化判据；并不要求位数拒绝随缩放等价。

## 动作与重复规划

候选 a 是最小上界且索引最小的动作。对每个较早动作 b<a 必须 U_a<L_b，对较晚动作 U_a≤L_b，才证明与完整无限目标的 HOLD/WRITE/RESET tie 顺序一致。

否则 gap=U_a−min_bL_b 给出候选的未归一化 regret 上界。仅当 epsilon>0 且 gap≤epsilon*W 才发行 epsilon_action；epsilon=0 仍要求严格 tie。未证明时 action=None；candidate、normalized_regret_upper 和 repeated_regret_upper 仅为条件诊断，没有发行动作。

若真实每轮都在同一个正确模型、已确认实际状态下执行候选，并且每轮有相同归一化 regret 上界 ε，则相对无限最优策略的期望总损失≤ε/(1−γ)。它来自 Bellman 残差逐步望远镜相消，而不是单步界自动等于 episode 界。模型改变、状态提交失败或实际选择了其他动作时，不能沿用这个数值保证。正式输出注释明确了 unresolved 的这一限制。

## 一个联合逻辑预算

适配器先计其 checked scalars、comparisons 和几何项，固定预留 40 个后处理单位。只给一次旧 finite_plan 传入 B−prework−40；stop_when_decided=False，避免有限目标提前“证明动作”被误作无限目标证书。返回后把 finite.work_units 加回同一账本，再计后处理，不刷新预算。

当前控制流的后处理：三个动作的下界比较和上下界检查共 9；选候选和最小下界 4；gap 检查 1；strict-tie 比较 2；exact 情形最后重复界检查 1，共 17。非 exact 另加归一化/threshold/接受比较 3，总计 20。预留 40 足够，但不声称最优利用预算。

单位是代码显式 charge 的逻辑计数，不覆盖所有输入验证、构造器、Python 对象、Fraction 临时大整数、哈希、序列化或资格 oracle；不是 CPU 指令、RAM 或硬 wall 上限。位数上限只约束输入和选定检查点。任何数值/work 异常不返回计划；storage_limit 可以保留旧完整有限区间，再加有效尾界，可能仍 unresolved。

专门预注册的 B=64、h=2、γ=1/2、c=原 COST、W=1、零展开案例，预期 pre=15、finite=9、post=20、total=44；保留 40 是预算分配而非伪记实际消耗。这个案例核对实际联合账本，不宣称所有数学上可算的 B 都一定被接受。

## 独立无限值 oracle 的小范围

四个 fixture 的理想 MEM 永远不变，下一可见输入固定为 (0,payload)，belief 不因未来观测变化；评价 loss 不提供给策略。实际 MEM 的可达状态分别只有 2、3、2、4 个。独立 oracle 字面实现 transition/loss，不导入被测 transition 或 loss。

它枚举 9、27、9、81 个 stationary policies，对确定性函数图逐一计算有限前缀和折扣周期，随后逐状态验证 min_a[g+γV(next)]=V。γ<1 的有界 Bellman 解唯一，因而所回传三动作 Q 是该小类的无限真值。此范围不等于通用部分可观测无限规划。4个fixture×4个γ×3个c，共48个oracle、1512个stationary policies。

## 冻结资格与限制

固定 2,641 个合法 planner 调用：

- 2,160 个预算前缀：4 fixture×4 γ×3 c×3 h×3 W×5 expansion budget。
- 432 个 epsilon=1、expansion=13 调用。
- 36 个形式零质量。
- 12 个 storage_limit：最后一个 mixture fixture、γ=1/2、c=1、h=2、三质量×节点1/2/4/12。
- 1 个上述联合预算64边界。

正质量2,605个、独立无限值包含关系7,815项；预算前缀比较1,728组、质量比较1,440组、完整有限展开跨 h 比较288组。前缀只要求有效区间；无限目标不承诺最大预算都 exact。

另48个持续 WRITE 的短闭环望远镜检查：aligned_zero 的实际和理想都为有效(0,0)、payload=0，WRITE不变状态但每步比HOLD多2c/5。γ四值、c三值、T=1/2/4/8。核对有限 T 的累计代价、终端最优值和逐步残差，而非把单动作误差当总损失。

15个拒绝涵盖无限γ=1的三种形式、类型/范围、共享work边界及4096-bit合法输入导出超宽 power。总记录2,752行=48 oracle+2,641 legal+48 telescope+15 rejection。源、协议、旧依赖前后哈希和全部失败都保留；不自动提高预算、改案例或重试。

没有新 D/E、训练、native 或 owner 调用，没有加速、真实 uniform TV、生产收益或 RSI 结论。调用数与时间由实际资格记录后报告，当前冻结协议不是已通过的结果。

