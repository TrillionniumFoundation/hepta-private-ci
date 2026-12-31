# Gate 顶点归约、整体重加权与对称类：独立源码审阅

状态：SOURCE_ONLY_READ_REVIEW。只读取已保存源码、做纸面代数与文本身份接合；0 AST、0 import、0 候选/参考执行、0 risk/H/model/provider、0 普通 ref 修改。本稿不把源码审阅当作有限资格运行。

## 1. 结论和全文范围

在主稿所列固定 state、完整 continuation W、同一事件费用、共同 clock/profile/setup、全盒正归一和共同 H 逆域条件下，没有发现阻断式数学错误。128 行 gate_vertex_law.py 与所述精确有理 law 分解相符，未发现确定的类型/调用计数/失败前缀错误。32→16 是原对称实数盒的符号等价类结论；当前模块仍完整保留最多 32 个角点，并没有执行 16 类压缩或 NDU 比较。

逐字读取的四件新原件：

| 文件 | bytes | SHA256 |
|---|---:|---|
| GATE_VERTEX_REDUCTION_DRAFT_ZH.md | 6387 | 2957666a40bf667cfa004d1dadae05ba106fd2b3d0bd1cb80149c7a12a839972 |
| gate_vertex_law.py | 6411 | eb61429c9fcc34ae1eb02bea1d3c6f4b0f426fea523c1dc1d09494f692c0e9ec |
| BARYCENTRIC_LAW_APPENDIX_ZH.md | 1868 | fc89569bcc3cdeab4ce278aa0aae6f2de98c8eb0b1237eecfaa4bcb24ac19d42 |
| SYMMETRIC_16_CLASS_APPENDIX_ZH.md | 1381 | a7323a4b69dd0709d997ea9d68c80950b653feea41b40a10e3740d3c66e0b978 |

本轮还全文重读了已接合的 allocation_control.py 后继 12003 B / a459bc2531565e78e766784dd411d394f81e1e879226e3dcb28439ced4c44373，blob 441f18c51bfedffc10e22dc4f95ea48b051b505c；以及原 PUBLIC 中 composite_training.py 10670 B / 136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9、composite_costs.py 4332 B / a5e6bd85b13e32e1f488d2f59ddcf2e8c91d02516e87cd1f471dcb0626cefa24。这次没有重新读取或执行 Torch、H 内核或任何真实数据。

## 2. 原参数族与 law 凸性

固定有限事件值 y、beta>=0、delta>0，
F_delta(p;y)=mu_p+beta*delta-beta*sqrt(delta)*sqrt(delta+v_p)。

对 p_t=(1-t)p_0+t p_1，
v_t=(1-t)v_0+t v_1+t(1-t)(mu_1-mu_0)^2。
方差先不小于端点方差的凸组合，再利用平方根的递增及凹性，确有
F_delta(p_t;y) <= (1-t)F_delta(p_0;y)+t F_delta(p_1;y)。

因此固定或 law-linear 的 rate 可以加入 RHS；共同严格递增 H 的逆保留两端最大值支配。这里不需要 H 的逆凹或凸，也没有证明 Q 本身凸。原 F 在 payoff 方向的单调性与本固定-payoff、law 方向凸性是不同命题：此顶点代数本身不要求 beta*span<=1；若再对不同 continuation 逐层比较，仍须另满足原递归保序前件，不能用本稿替代。

最小严格性例是 y=(0,-1)，两端 law 各确定一个事件。等权混合产生方差 1/4，beta>0 时 F 严格小于两端 F 的平均，但仍不超过最大端点。该例仅纸面说明，未求平方根或运行风险原语。

## 3. 正归一化必须在每个参与角点成立

五个 gate 坐标分别进入 Bernoulli mixture 的多仿射 raw q；固定 state 和预算所选合法 index 是线性选择。对完整角点集，
q_g=sum_v lambda_v q_v，
Z_g=sum_v lambda_v Z_v，
p_g=sum_v alpha_v p_v，
alpha_v=lambda_v Z_v/Z_g。

lambda 非负且和为 1；alpha 亦如此。必须每个需要定义 p_v 的 Z_v>0。仅当前 Z_g>0 不足以定义所有角点 law。此缺口没有出现在当前原稿：主文第 1 节已给整个 G×[0,1] 的 budget1 Z>=3/4、budget2 Z=1；actual allocation_control 同样检查这些界，且 zero-mass mask 只在声明实数目标中保留。无需额外删掉角点。

可精确复核的重加权反例：x=1/2，budget=1，latent0 rates=(1,1)、latent1 rates=(0,0)，w∈[0,1]。w=0 的 raw=(1,0,0,0)、Z=1；w=1 的 raw=(1/4,1/4,1/4,1/4)、Z=3/4。w=1/2 时 raw=(5/8,1/8,1/8,1/8)，Z=7/8，条件 law=(5/7,1/7,1/7)。raw 插值权重 (1/2,1/2) 若直接用于条件 law，会错得 (2/3,1/6,1/6)。正确条件权重是 (4/7,3/7)。当前 conditional_mixture_weight 正好实现正确式。

## 4. 32 个角点与 16 类的量词

整体角点插值直接给每个固定 x 的 Q(g,x)<=max_v Q(v,x)；不依赖某次贪心坐标比较能找到全局最优角点。保留全部角点再取最大值即可。若 Q 对 x 连续且全部 RHS 在共同 H 逆域，则紧域允许写 max；机器碎裂或开放合法域仍只按其独立合同讨论 sup/可部署见证。

原 JointGate 的六个 real logits 都在 [-4,4] 时，两个 softmax logits 的差完整覆盖 [-8,8]，且 d 可用 (d/2,-d/2) 实现。其余四个 sigmoid logits 独立。因此状态级实数输出盒确为
w∈[sigma(-8),sigma(8)]，
(a0,b0,a1,b1)∈[sigma(-4),sigma(4)]^4。
这不是当前固定网络或共享参数在所有 state 可以同时达到的断言。

在 w 端点互补、两个 latent 的 rate 区间相同、事件费用和 reward 不区分 latent 标签时，
S(w,a0,b0,a1,b1)=(1-w,a1,b1,a0,b0)
保留整个 x∈[0,1] 上的 raw/Z/conditional law。所有五轴非退化时，角点位串映射
(b0,b1,b2,b3,b4) -> (1-b0,b3,b4,b1,b2)。
c<1/2 时没有固定点，32 角点分成 16 个二元轨道；c=1/2 时 weight 轴本来已退化，最多 16 个角点。其余退化轴只会继续减少。代码当前不做该商集，故不能报告实际 16 次 law 或 value 调用。

若 latent 标签还带未投影的随机费用，则只保持 mask 边际不够，必须扩展 joint event index 与 payoff；当前 theorem 固定 y_mask/费用的前件已经排除了这种偷换。相同 (A,B,C) 的精确有理合并是另一种充分等价关系，不是浮点近似相等。

## 5. gate_vertex_law.py 调用与失败路径

1. box 必须是五个二元 tuple，Fraction 精确类型，端点在 [0,1]；gate 同样严格 Fraction 且逐坐标属于 box。bool/float 不会悄悄转成数值。
2. vertices 以固定 product 顺序产生 ID；退化轴仅 bit0，未重复角点。
3. 先把 target/box/gate/positions 和 expected IDs 放入 journal，再启动 base mask_law；base_journal 在调用前已保存。
4. 正常非强制状态一条 base 加全部角点，最多 33 次 mask_law。每角点 row 与 inner journal 在调用前已追加，started/completed 分别计实际进入和正常返回。若中途失败，已返回内层结果及进行中的 row 保留，外层 first_error 不把未完成角点伪装成功。
5. 强制 STOP 只返回 DIRECT_STOP_REQUIRED，保留一次 base 调用及 0 continue-value 标记；它没有给出 STOP 数值，也不声称完成 32 角点归约。
6. raw_reconstructed 使用 lambda，conditional_reconstructed 使用 lambda*Zv/Zg，分别检查精确归一和与 base 相等。正常输出明确 original_machine_domain_established=false、NDU dominance 尚依赖独立固定目标定理、shared neural realizability=false。
7. 工作有理数门限是资源拒绝边界，不是保证所有 2048-bit 外部输入都被接纳。所调用 mask_law 仍有独立 16384-bit 工作门；wrapper 的 131072-bit 门不会放宽它。所有运算仍需外部 CPU/AS/输出限额。当前源码没有 CPU owner，也没有实际时间/内存成绩，不应从 33 次有限调用推导其 walltime。
8. 新鲜 journal 的入口拒绝在 try 外，目的是不覆盖调用方原有记录；后续所有异常都有 FAILED_OR_REFUSED 与 first_error。未发现与所宣称失败前缀相矛盾的确定路径。

## 6. 与真实费用和完整策略的接合边界

原源码对随机 gate 的每次 continue 都计 gate MAC，包括 00；FixedMask 路径不计算 gate。两类策略不是同费用路径。本定理用于固定 gate-family 或共同参考费用目标，不能用其上界直接声称比 FixedMask 的实际净值更高。

原 setup_cost 会看规划 gate 数、backup 数和模型前缀工作；不同支持可能访问不同后续状态。状态级固定 W 的等价或支配不自动保持最终 setup。应保留同一参考 setup，或在原完整策略重评后比较净值。STOP 在原代码中直接 terminal，而 continue 经过 H；本模块不把 STOP 混入 gate simplex。

机器端点存在 logits/log(p)/signed-density/H/Trace/fence 准入以及两次归一化舍入。Fraction 的盒角点只属于其声明实数目标；原 machine control set 可能不包含这些角点。用它们给实数上界仍需目标与误差桥，用它们作机器 lower 必须有真实合法见证。

## 7. 有必要保留的反例与后续有限资格点

- 省略 Zv 重加权：第 3 节给出全部精确概率反例。
- 非线性 gate 奖励：beta=0、H=identity、常数 payoff，额外 -(w-1/2)^2 使内点严格优于两个端点；主文已保留该反例。
- 跨状态共享约束：同 features 强迫两个 state 使用相同 w，一个偏好 w=1、另一个偏好 w=0，则两个独立状态 oracle 的和一般不可由共享网络达到；主文已限定此量词。
- 机器失效角点：不能从某角点 log 门失败删除全部盒内点；也不能把其声明实数分解结果当部署 PASS。
- 最小源码资格可用上面的 budget1 重加权例、budget2 无重加权例、全退化盒、单退化轴、gate 恰在端点但仍保留其他零 lambda 角点、forced STOP、第二角点内层拒绝的保存前缀。以上是待冻结菜单建议，未新增或执行任何候选。

本次不要求修改当前四件原稿/源码。数学接受仅限上述声明实数目标与条件定理；可执行资格、严格价值带、全部角点 cover、机器部署桥及共享训练可实现性仍分别验收。
