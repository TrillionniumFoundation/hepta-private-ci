# R378 保存反馈策略的精确最优性

本件是有限冻结模型的新数学后继；没有新risk、H inverse、isqrt、模型或HIA执行。下述0 regret结论必须与原风险/H包围资格及完整vertex定理一起审阅，不能只凭保存输出中的布尔字段采纳。

## 1. 明确前件

对象是R377原完整同事件joint核：context=0，四个二元progress，budget≤2，horizon=0或2，remaining≤horizon；每次CONTINUE使budget与remaining各减1。随机费用在风险内，reward在风险后且H逆前，STOP直接给g(s)。状态与模型参数、latent law、profile均不变。allocation顶点也会生成其它坐标的base成功事件，不是只选一个模态抽样。

对grid动作a∈{STOP,e0,e1,e2,e3}，原GRID_OPTIMUM区间[L(s,a),U(s,a)]包围以**同一节点下层最优grid continuation**计算的真实Q_grid(s,a)。这是已审原求值器和数值资格的前件，不由一个JSON字符串自行证明。

已审一阶段定理给rank=min(budget,remaining)=1的全simplex顶点最优性；R378全部15个rank=2节点的完整Bernstein条件也已通过。前者涵盖全部45个非完成一阶段状态，后者保留同一未知真实V1在完整保存区间内的依赖，没有用中点代真值。全完成状态STOP最优；rank=0强制STOP。

因此按rank归纳：连续控制最优值等于四顶点grid最优值。每一层的原grid区间可以用作真实连续最优continuation的包围，而不是任意冻结critic。

## 2. 严格动作分离

设原保存选择为a_s，且

L(s,a_s) > max_{a≠a_s} U(s,a)。

则对每个竞争候选，
Q*(s,a_s) ≥ L(s,a_s) > U(s,a) ≥ Q*(s,a)。
所以a_s是候选集合唯一最优；结合全域vertex结论，它达到连续动作最大值。

本固定模型完成坐标转移严格改善，未完成face上的交换凸性也是严格的：具有至少两个正未完成坐标的内部动作严格劣于某端点。故本次严格候选分离还排除了连续内部并列最优。H只使用严格递增传递排序，不要求H逆保持凸组合。

## 3. 完整反馈策略归纳

定义π(s)=a_s；协议强制状态取STOP。rank=0时Vπ=V*=g。若全部较低rank已有Vπ=V*，当前任一继续动作的所有next states均具有较低rank，因此π的完整随机continuation、风险、同事件费用和H与Q*的定义相同。第2节保证π当前选择最优，故Vπ(s)=V*(s)。

此归纳覆盖完整域，而不仅是初始轨迹：horizon=0的48状态全强制STOP；horizon=2的144状态分成80强制STOP、4全完成、45一阶段非完成、15二阶段非完成，共192状态。

价值仍可只有非零宽度区间；策略选择正确不要求先把价值求到一个点。例如原初始区间保持
[-877443123/4294967296,-54840195/268435456]。
原3/2^32数值差距上界和更旧upper=0原件不改；在本后继的完整动作分离与归纳前提下，真实policy regret可进一步确定为0。这不是把值区间中点宣布为真值。

## 4. 保存原件提供的完整有限前件

EXTRACT_SAVED_POLICY.py只读原ZIP/ROWS及第二次Bernstein RESULT，未导入原evaluator。它核所有状态索引、四个GRID_OPTIMUM候选、STOP值、chosen指向的区间、grid上下界，再做有理区间减法；不是重跑risk/H或新benchmark。

实际保存关系投影：2,883检查，192状态，128强制STOP，64非强制决策。64个决策全部严格分离，unresolved为空。最小间隔为
59535/268435456>0，
位于progress=0010、(budget,remaining)=(1,1),(1,2),(2,1)，所选e1。这个量是所选lower减其它四候选upper，不是近似点值之差。

完整192行：
SAVED_POLICY_ORDER.json，57,024 B，
SHA256 b5f51e738d0b92fd1ecd4f12f2b1ba78b84499370054038bbe6c0d35883d5402。

原ROWS：2,558,691 B /3ac30e98f6cf29b20a8b1c6e7f9cadb3b8ad73feb42d4e4e6f17482fb8cfd22d。
原ZIP：3,195,335 B /31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0。
第二次Bernstein RESULT：15,884 B /68de7a42a649c0201660cde1ae89ae34b1e8d017554f44aa01264221820f46ae。
全部第二次原件已在不可变包e79be5a1c530776d3cd52ca69948ae3ab27c1a74及Library保存；第一次临时原件丢失仍如实保留。

## 5. 适用边界

这是冻结两tick有限状态的递归NDU/H最优反馈，不是flat episode风险、真实encoder充分性、全模态语义性能或全NN参数最优。更改law、cost、H、reward、STOP、预算或horizon可能改变动作排序。有限顶点的正间隔也不能自动排除修改后的连续内部最优。

conditional_owner_r376的纯纸面窄审核同上述归纳，要求共同最优continuation、全域pipage和128强制STOP协议前件明确；已经全部写出。该同行没有运行原件或HIA。Root应全文独立复核后再将此后继提升为项目结论。
