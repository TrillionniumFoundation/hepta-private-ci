# 全可达联合图的有限期参考解与原生接口边界

## 目标及精确对象

对固定 eta>0、每个合法动作完整的联合 (net_reward,next_state) 计数律，定义 terminal 的值为零，并使用
V*(s)=max_a {-log(sum_(r,s') p(r,s'|s,a) exp[-eta(r+V*(s'))])/eta}。
所有费用已经包含于 net_reward；Emit 是付费终止动作，不引入免费的 STOP 或重复扣费。
本目录求固定经验联合律的有限期 entropic 最优值，既不拟合模型，也不把它称作一般 recursive NDU 的解。

Native V3 来源已固定：owner[O]、host[H]、entropic[E]、fixture[F]、joint law[J] 的完整文件均在此前审阅中实际核读。不可变路径、Git blob 和具体源码职责列于 SOURCE_BINDINGS.json。
Native 当前执行的是冻结 continuation 的逐步目标，数值误差字段为 None；它不构造后向归纳最优 continuation。本参考补上数学参考层，保持所有 Native V3 源字节不变。

## 图契约

图中节点只表示已确认 refinement 后的 Ready 状态；AwaitRefinement、AwaitOutputs 的等待及失败不是被悄悄忽略的随机状态，而是另一个尚待 backend 完成的契约。
每个状态绑定完整 MP1 配置、session、version、剩余注册 MAC、四模态 counts/latents、policy，以及 objective/body/reward-contract 三个上下文摘要。
state_id 按 H 的域、固定大端编码和 SHA256 原样构造；这里摘要只用于内容身份，不作为真实执行或权限证明。
当前注册配置固定预算 351232、初始化 3584、每次 refinement 8704、付费 Emit 330240、最多两次 refinement。
深度 d 的 Ready 必须满足 version=d、sum(counts)=d、remaining=347648-8704*d；rank=3-d。
Emit 只能到 terminal；每个 Refine 只能到对应 counts+1、version+1、remaining-8704 的已登记 Ready 后继，其他模态 latent 必须不变。
每个节点必须包含 owner 完整、稳定 Emit-first 的合法菜单；策略 Adaptive/Clean/Committed 严格按 O 过滤。缺少动作会被拒绝，不能宣称在完整菜单上最优。
每个联合原子保留 exact reward_raw、next_state_id 和正整数 count；仅相同 (next,reward) 可合并，概率为 count/N；不能把两个边际独立相乘。
图必须从初始 Ready 根完全可达、引用闭合，所有边严格降 rank。参考协议还拒绝不可达多余节点，这是比 Native 构造器更严格的离线合同。
每动作至多 1024 个原子、全图最多 128 Ready 节点/2048 原子/16384 源计数，均在运行前固定。
这些计数可表示经验律，但源 ID、evidence 或 latent 摘要本身不证明真实模型 provenance；实际 Native fit/readback 尚未进行。

## 有限期定理及包含式

假设表示状态对目标和条件转移充分，联合律固定，且政策类可按每个节点独立拼接；共享参数或跨路径不可分约束必须进入状态/菜单，否则此定理不适用。
令 Z(s)=exp(-eta V(s))。有限正 eta 给出 Z*(s)=min_a sum p(r,s'|s,a) exp(-eta r) Z*(s')，terminal Z=1。
按 rank 归纳，所有 child 的最优值先存在且有限，完整有限菜单取得最小值；选择其最优 continuation 可组成全局最优非预见政策。
这一归纳不依赖 gamma。CE 对 continuation 的 sup 范数是 1-Lipschitz，无折扣并不自动收缩，也不提供无限期固定点定理。
区间算子向外包围每个 Q，随后 [max_a lower(Q_a),max_a upper(Q_a)] 包含 V*(s)；相关 continuation 的共享依赖只会扩大包围，不破坏有效性。
只在单合法动作，或某动作 lower 严格大于所有其他 upper 时认证 argmax；其余重叠包括精确点平局一律 unresolved。
若某动作 upper 严格低于最大 lower，可以认证它非最优，但仍保留该动作的完整原子和区间。
只有所有实际可到达决策节点的动作都获合法最优证书，并且实际选择、反馈和 completion 契约满足时，才能把这张表用于全局最优政策声明。

## continuation 与联合律误差

固定 F64 continuation f 的数学 Bellman 残差满足 |f-T(f)|<=rho，且 f(terminal)=0 时，rank 为 h 的节点有 |f-V*|<=h*rho，当前 h<=3。
证明是单步 1-Lipschitz 加 rank 归纳；不存在除以 (1-gamma) 的步骤。导出协议同时直接记录 f 到原 V* 区间的误差上界，通常比 3rho 更紧。
若每节点 CE 计算另有误差 b、局部择优误差 delta，应在残差或有限期 regret 界中显式计入，不能把 Native 的 None 当作 0。
同一状态动作的两个联合律 TV 距离不超过 d，且共同结果 R+V 的 span<=L，则数学 CE 差至多 log(1+d*(exp(eta*L)-1))/eta。
不同 continuation 的 sup 误差与这个 law 项相加，有限路径按节点累计；共同终端总奖励的 path-law 界也可另用，但不能与同一误差重复计费。
本轮没有真实 law 误差标定，因此既不生成人口最优性证书，也不把计数拟合误差归零。

## 预算完成和费用分离

节点的 Native 结构预留需求是 W_eval(s)=3*sum_legal_actions(number_of_joint_atoms)。
要让同一不可重置 owner 结构预算覆盖所有可能决策路径，参考检查 W_need(s)=W_eval(s)+max_successor W_need(s')，terminal 为零，并要求根预算至少 W_need(root)。
这与离线枚举全部图的原子访问数、区间 Taylor/atanh 计数、进程 CPU/内存/墙钟均是不同指标，分别保存。
物理 eligibility 及注册剩余预算保证存在可付费的 Emit；它不证明真实 neural kernel 按注册 MAC 完成，也不证明网络、输出持久化或截止期内成功。
有限步数及结构工作预算只闭合相应抽象条件；需要 backend receipt、实际 deadline/failure 状态或足够真实执行裕量，才有现实 completion。

## 预定事实对照，运行前仅作为待核门

原 Adaptive fixture 含 26 个 Ready、51 个原子；根结构路径需求 36。旧冻结 root Text 的两项 R+barV 均为 0.75，因此旧贪心偏好 Text。
真实 child 值均为 0.25，根 Text 的真实 Q=0.25-log(cosh(0.5))<0.25，其他三 Refine 和 Emit 均为 0.25。
新表应排除 Text，并保留四项平局 unresolved；不能把这种排除证书写成原生自动选策已经完成。
Clean、Committed[Text] 分别固定 1/1、3/4 的节点/原子规模；Committed 根只有 Text，真实值仍应给完整包含区间。
fee_variant 对每个 Refine 的 net_reward 减 1/16，形成严格 Emit 对照；gain 对照形成真正可获益的 root Text，而零冻结值会选 Emit。
tiny 对照将 root Text 的奖励设为概率 1/1024 的 2^-32，其余零；真实收益严格正且至多 2^-42，小于 Native 1e-12 阈值。真实 F64 Native 未运行，不能报告其观测输出。
这些门若未由固定区间分开，必须保留未认证，不追加精度或事后修改夹具。

## 下一原生接线

1. 从实际 backend 或固定 empirical model 物化完整 reachable registry，按 owner 合法菜单对每个 (s,a) 实际 readback 全联合 count law；绑定 graph、model、dataset 和上下文。
2. 以 F64 原始位串调用 FrozenJointEntropicTargetV1::new，逐 entry 用 continuation_value(...).to_bits() 核读，并取得真实 Native target_digest；不能只复算 Python 摘要就声称已构造。
3. 增加原生数值误差证书或在收费前接 interval admission gate。当前 owner 的 “candidate > best+1e-12” 还需阈值与加法舍入证书，严格数学 argmax 不足以替代这一步。
4. gate、owner snapshot、model/target/context 身份应在同一次决策事务绑定；未解决重叠应按协议返回 unresolved，而非静默默认 Emit 或跳过动作。
5. 把 refinement/output 的真实 receipt、成本和 deadline/失败处理纳入执行闭环。HIA 可以描述此接口和状态机，但语法或摘要不自动证明这些义务。

任何尚未核实的项都在结果中保持 false/None；后续 root 可据此接入真实 backend。本轮没有运行 Rust 测试、模型、USPS、NPZ 或云 GPU。
