# q、同时资源与全局递归 NDU：共同 θF 上的最小可证伪设计

## 1. 先做哪件事

建议先把原共同 θF 三臂接线完成，并附加一个候选无关、只读已接收叶数据的小诊断。小诊断回答“现有概率和资源变量究竟控制什么”，不能代替三臂训练、九候选冷验或原 96 项质量接纳。

共同 θF 目前仍未在本稿中绑定。已完成 producer 的正常终态不等于本设计已经获得可行 seed；本稿不从任何 partial 点或冷验修复推填 θF。因此本包状态为 STATIC_DESIGN_NOT_DISPATCHABLE；不得用 full93、retained quarter 或仅 H/S 改善的点替换 θF。正文只固定未来菜单、判据和来源，不提供当前科学成功标签。

与 N 的分工已确认：N 负责真实 F64 collector、同 seed/B/A、三个目标 LP、九候选与全部 cold/角色选择；本稿负责 q / 资源 / 全局效用的语义辨别与一个固定数据诊断。N 的现行接线审计为 dd9805b025a52c8414245308869df616a50319ac，DEL 3620cd1049f8b3fc1c506f586d981e214d782328；本稿不把其中未闭合的执行连接称为已完成。

## 2. 三层变量不能互换

| 层次 | 当前可读实现 | 最小可检验命题 | 不能据此声称 |
| --- | --- | --- | --- |
| 单动作概率 q | 5 动作 categorical law：四种 refine 与 STOP；每次只选下一修订动作，所有 terminal 仍含四模态 | 固定同一信息状态与各动作后继核时，混合动作不胜最优确定动作；确定动作仍可有创新风险 | q 是同时资源份额；自由 simplex 顶点在原 actor/θ 球内可达 |
| 同时资源 w / 资源日程 r | 现实现有最多两次有序修订；没有一个把连续 w 作为实际资源输入、生成 wᵀY 的接口 | 固定有序日程可在现有 73 叶中重组；相同计数的不同次序是否产生不同值 | 后处理 payoff 权重就是算力/时间分配；min fee 控制组就是 Merton portfolio |
| 全局递归 NDU | 四输出联合 payoff，经真实 public 分组和有限递归后作为同一共享 θ 的目标 | 同 θF、同 B/A 和同预算的 NDU 提议，是否在实际 primary NDU 上严格超过整个合法 mean family | 固定 p 下凹性意味着共享 θ 全局最优；一次成功就是一般金融/连续时间最优控制 |

实际源 neural_media_tree.py（ae8ae423…）364–455 行先产生四输出，再枚举最多两次 refine；每次 refine 有 ± 创新分支。model.policy 的结果只参与 law/count，不作为该函数 emission/advance 的额外数值输入。固定 θ 和路径时 head→codec→feedback→state 链确定；θ 移动会同时改变这些量和策略，不能由“固定 policy 参数”推导配额或 cell 固定。

这里的 ± 与公共 alias 条件混合是当前有限模型里的随机性；尚未证明它们是从部署数据校准的外生收益扩散。完整树不调用 RNG，并不表示有限 law 没有随机性。

## 3. 采用现成的条件命题，不再造 toy

固定同一公共信息 h。对动作 a，后继随机值 Y_a 的 law 不随混合 q 改变，动作 A 按 q 独立选择后继创新。令 μ_a=E[Y_a|h]、v_a=Var(Y_a|h)，B_a=μ_a−αv_a。同一 F 及 α 下，

F(R_mix)=Σ_a q_a B_a−α Var_q(μ_a)≤max_a B_a，

故 R_mix≤max_a R_a。α>0 的等号要求支持上的 B_a 均达到最大且 μ_a 相同。确定动作保留其自身 v_a；不是把所有风险清零。该式在既有完整报告 497eb88a21f41df5582128854bb81d26581c36b3 §3 已证明，本稿不重复新证明。

实际 continuous/fine/legacy floor 均使合法动作正质量；有界 logits、公共 alias、全 96 κ、四保护块和原 θ0 球又限制可实现策略。由自由 simplex 命题不能推出本共享 θ 存在确定性可行点。若动作后继 law 自身依赖 q、约束跨状态耦合或换了公共条件信息，上式的固定核前提须重新核实。

## 4. 最小附加菜单：一个 θF、22 个 law、44 个递归值

只使用未来同一个已 ROOT/cold 接收的 θF 的 8 个 train context、每 context 原 73 叶、76 payload、9 actor records。读取已独立解码的质量/Q32/费用、原 TREE 身份与 literal public 分组；不重新 forward、codec、VJP、优化、改变 checkpoint 或扫描新的步长。

law 菜单固定为：

- 1 个原 primary legacy_hamilton16 law；
- 21 个“开放策略类、固定有序修订日程”反事实：空日程 1 个；单动作 4 个；二动作有序对 16 个。

日程在所有 context 使用同一动作序列，不看 target 或未来创新选择。它们是原 floor/shared-θ 类之外的诊断 law，明确不加入原九候选、强 mean 集合、自动部署或科学可行列表。

原叶索引提供精确且可审的重组。写 n=2a+s，其中 s∈{0,1} 对应首创新 −/+：

- 空日程：leaf0 的概率质量为 1。
- 单动作 a：leaf(1+9n) 各为 1/2。
- 两动作 (a,b)：leaf(2+9n+2b+t)，s,t∈{0,1}，各为 1/4。
- 其余叶仍保留在完整记录中，law mass 为 0。

必须先逐项核 TREE.path、payload_ids、first-action/sign、后续 head 索引、feedback/state 归属与这些索引相同；不能用另一路径的输出拼成未实际生成的 terminal。四输出、一次 terminal fee 和原 Q32 值全部保持。

对每个 law 固定两个 profile，F 均为 9u/8+u³/64：

1. risk_on：α=1/4，原 primary recursive kernel；
2. risk_off_same_F：α=0，只用于诊断风险项，其他非线性和递归结构相同。

总计 22×2=44 个 cohort 递归区间。另以精确叶加权和保存 22 个 mean 值、22×8×4=704 个训练质量位置和期望费用；这些质量位置是指定反事实 law 的描述，不是三种原 law 的 96 项接纳重算。原 θF 的完整 96 项资格来源独立保留。

每个有序日程已经真正对应现有路径的资源次数 r∈N⁴、Σr≤2。其 r/2 只能解释为两次额度的计数比例，未用额度为 1−Σr/2；不能把单次修订重新归一化成“使用了全部资源”。共有 15 个计数类；六个混合二动作计数类各有两种顺序，产生固定的 6 个次序对照。

### 不可达与公共信息

沿同一真实 public DAG/条件信息递归，不将 73 叶直接压成一次 R。保持所有 root/child alias 成员，先求每个分组的当前到达概率质量；到达概率质量为 0 的组保存完整成员及 zero_reach=true，局部值为 null，不调用 local CE，不除以 0，也不把质量或 continuation 造为 0。原 seed 的完整域/结构准入仍覆盖所有叶，不能靠反事实零质量隐藏原不合法叶。

到达概率质量正的组严格按原归一规则处理。公共类的多个物理 occurrence 必须使用同一确定动作，不能暗中选择隐藏 context 或未公开 sign。最后按原 root public class prior 平均；不同公共根不能先混成一个新的风险根。虚拟 mean 根不额外施加 F。

## 5. 预先固定的支持、否证与“不确定”判据

### Q：风险是否只有动作抽签一项

对每个反事实日程 s 保存两个全局区间 I_0(s)、I_α(s)，以及全部可达局部方差记录。固定 p 的单调性和 α≥0 给 I_0 所对应真值不小于 I_α 真值。若某个确定动作日程满足 lower(I_0)>upper(I_α)，则在该 θF/日程/有限 law 内，风险惩罚并未因消除动作随机化而消失；创新或公共信息内混合仍有贡献。这可否证“当前风险完全只是 q 抽签”的过强说法。

区间未分离不证明没有风险。固定 Q80 精度下记 NOT_SEPARATED；不事后增加精度、删日程、选择更有利 profile 或增加动作。若原件显示 q 还进入 decoder 的其他路径，固定后继核的诊断前提失败，记 SEMANTIC_ADMISSION_MISMATCH。

风险开/关都使用同一 F，避免把 a>1 或 cubic 的效应算作 variance 惩罚。此数据消融不证明训练中风险项的独立因果优势；那需要另一个有相同预算的 risk-off 训练臂，当前三臂合同并未包含第四臂。

### W：资源计数是否已足以描述物理控制

对六个 a<b 比较 (a,b) 与 (b,a) 的原 payload/state 指纹以及两类递归区间。若同一 r 的两个日程有不同 payload，或递归值区间严格分离，可否证“资源计数向量 r 已完整决定输出核”的说法；原 feedback/顺序是不可省略的状态。若均相同，也只是在该 θF 的六对记录上未检出，不是对所有 θ 的交换性定理。

连续 w 的物理接口目前不存在：没有已绑定的分配器、时间/算力单位、w→联合创新/质量的核、状态更新和真实资源测量。小诊断因此必须输出 CONTINUOUS_RESOURCE_CONTROL_NOT_IMPLEMENTED，不能把上述 21 日程或概率 q 改名为已部署连续 portfolio。

### G：全局递归目标是否带来实际优势

这项只由 N 原三臂、完整九候选与独立 cold 来回答。支持条件保持：
NDU 所选合法点的 primary NDU lower，大于所有合法 mean-family 成员连同 θF 的 primary NDU upper 最大值。资源臂仍是 min expected fee 控制组，不能替代强 mean。未分离、同一 checkpoint 的重复角色、无改进、无合法候选均完整保存。

上述结论只涉及该共同 θF、该固定有限方向/步长菜单和原 primary law/profile；不称共享 θ 全局最优。21 个开放日程不是原 class 的合法竞争点，既不能抬高也不能降低这个强 mean 门。

## 6. 协方差只回答一个限定问题

在原 primary law 下，按同一 root public class h 计算四模态分析变量 Y_m=q_m−fee 的条件均值及 Σ_h。这里 Y_m 是专门用于矩分析的定义，可能为负；不拿它替换原 NDU 的 [0,1] terminal。真实 φ=原 Q32(g(q)−fee)、g=sum(q)/8+min(q)/2 全部保留，费用只扣一次。

对预先固定的分析权重 w∈Δ₄，恒等式 Var(wᵀY|h)=wᵀΣ_h w 可检验。保存全 4×4 对称矩阵及固定 w=(1/4,…,1/4) 的完整方差/只保留对角项的差。它说明当前有限 joint-quality law 中的跨输出依赖，不证明存在能实际执行该 w 的资源分配器，也不是该 w 的真实“收益实验”。

不能把不同已知 root public classes 的均值差并进 Σ_h 后冒充同一状态的创新风险。原 g 的 min 非线性也不能直接改写成一个固定 wᵀY；它已经使实际 joint payoff 受联合分布影响。当前缺口是可控制的物理 w 与联合动力学接线，不是简单声称原 NDU 完全不含跨输出依赖。

## 7. 可执行化的最小边界与工作量

只需未来一个 stdlib 数据适配器，消费 ROOT 归一的 QualifiedSeed、完整原件和固定菜单。不要复制 N 的 collector/目标 LP 或重放科学。输入必须同时绑定 checkpoint/原 θ0/四保护块/96κ/cold、全部八 TREE 和独立叶/公共结构；数据 schema 明确后再冻结具体 source/INPUT。当前实际 pins 留空，拒绝 dispatch。

具体实现要避开两个已定位的旧核限制：

- actual_ndu_assessment.py 211 行把除 mean 外的所有 profile 都设成 α=1/4。不能只添加字符串 risk_off_same_F 然后声称已经关掉风险；新独立数据 adapter 必须显式传入有理 α，保留旧 assessor 原字。
- 旧 inverse cap=1440 不能直接覆盖本菜单的上界。为新诊断单列总计数，不无界重置旧 counter。此处不更改任何原科学 budget。

保守计数上界：每 cohort 最多 64 个 child public groups、8 个 root public classes；root 的上下端可各评一次，故每 profile 最多 80 次 local/inverse。44 个 profile 最多 3520 次 local/inverse、281600 次 Q80 位比较；加权条目访问最多 44×720=31680。精确乘积总帽建议 2000000，位宽帽 4096。输入两遍完整身份读取，各单件≤4MiB，总输入≤32MiB；数据输出≤8MiB。资源建议上限为 work20CPU/30wall、publication24CPU/40wall、RLIMIT24/25、512MiB、单核，最终由 ROOT 对完整源码和载体固定后才可生效；这些上限不是完成时间保证。无候选、无 LP、无新模型/codec/VJP/梯度文件。

限定输出：ADMISSION、完整 22-law 记录、44-profile 区间/局部记录、704 质量位置、6 顺序对照、至多8个公共根协方差矩阵、FINDINGS、RUNTIME、MANIFEST 与失败前缀。已有 case 不能为了输出帽删减；提前失败不得合成未完成 case。无建议 checkpoint、无自动 adoption。

N 原共同目标实现的 F64 原向量是 476422848 B，而旧接口 words_f32le/238211424 B 是历史约定；本诊断不消费这些梯度，也不借旧 512MiB 产物帽宣称三臂闭合。N 的最新来源/预算勘误继续独立生效。

## 8. 完成后的准确下一步

有实际 θF 后，先按 N 的原协议补齐同 seed 三臂，并允许本固定数据层并行解释该 seed 的语义。若三臂实际没有严格优势，就报告本固定尝试未证明优势；不能用 deterministic 日程上界、协方差图、H/S 下降或 R4 通过门数代替。

若目标进一步要求连续时间 Merton 资源控制，下一包必须给出明确物理控制 w、可观测状态与联合噪声/质量动态、预算单位和与当前 decoder 的接口。现有风险与 HIA 标量逆核并不能自动补上这些项目。关于加密时间网格时 F 的缩放，见同包 TIME_GRID_EXISTING_ZH.md：已定位既有理论及正常确定性缩放记录，当前缺口是实际媒体网格接线；不改本离散实验的原 F/α/κ。

本包没有新实际数据运算或科学请求，未触碰已完成的 R4 v2 producer 或任何 cold 作业。它限定什么结果能支持什么说法，并把未实现的 w 控制显式留在边界外。
