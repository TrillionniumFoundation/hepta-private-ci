"""Build the complete descriptive report from immutable final aggregates."""
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent


def load(name):return json.loads((HERE/name).read_text())


def run():
    fresh=load('fresh_evaluation/AGGREGATES.json')['all']['arms']
    old=load('old_evaluation/AGGREGATES.json')
    pooled=load('fresh_evaluation/pooled_risk/RESULT.json')['laws']
    pairs=load('fresh_evaluation/TRANSPORT_VS_TEACHER.json')
    refs=[('adam_lr1e3_step1000','A1'),('adam_lr1e3_step5000','A2'),('adam_lr3e4_step1000','B1'),('adam_lr3e4_step5000','B2')]
    alias={'e6':'E6','r3':'R3','utility_minimum_norm_read49':'READ49 效用守卫','cost_minimum_norm_read49':'READ49 效用+调用守卫'}
    order=['e6','r3','utility_minimum_norm_read49','cost_minimum_norm_read49']
    for teacher,short in refs:
        alias[teacher]='BP '+short;order.append(teacher)
        for ridge,label in [('ridge1e3','λ=1e-3'),('ridge1e6','λ=1e-6')]:
            arm='transport_'+teacher+'_'+ridge;alias[arm]='传输 '+short+' '+label;order.append(arm)
    fmt=lambda x:f'{x:+.8f}' if x else '0'
    text=r'''# Hepta Neuron：八个闭式表示传输编辑与第二批独立 64 世界

## 结论

本轮完成了八个直接读出编辑、四个真实端到端 MLP 反向传播模型、两个既有 READ49 守卫编辑及 E6/R3 的共同独立评测。**八个新编辑和四个 BP 模型在第二批 64 世界上，相对 E6 的平均任务效用在两个 law 下全部为负。两个 READ49 编辑的根收益再次严格为零。没有模型获准采用，也没有丢弃负世界或再抽一批来制造成功。**

有两项更有限但可复核的发现。两个闭式传输模型在本批次上改善了各自 BP 教师的平均效用，但仍落后于 E6；部分传输明显减少调用数和混合分布尾部风险，因此在足够高的、明确指定的计算或风险价格下，可以提高本固定候选族内的 NDU 分数。这不能等同于任务能力提升，更不能代替生产目标的定价和独立确认。

这是使用真实存档 E6/R3 权重及真实 Adam 训练产物的 Hepta Neuron 研究基准。新世界来自原研究生成器，是合成有限 DAG；它不是 Pocket4 的真实行情队列或实盘回报。没有修改正在运行的 HeptaTrader 权重。

## 1. 做了什么，为什么要这样比较

前一阶段的 READ49 编辑只改变 READ 的 48 个输出权重和一个 bias，能在固定开发状态上满足双 law 的策略改善充分条件，但第一批独立 64 的根改善为零。独立的 8 组合参数消融又显示，BP 的表示、Continuation 和 Belief 组件之间存在协同，单独替换一个组件不能复现完整模型的结果。

本轮据此检验一个具体的 Weight-Space Programming 假设：能否保持 E6 的隐藏表示和解析核心不变，用一次闭式读出重构承接已经训练过的教师的四个原始输出？这是局部协方差重构思想的表示传输适配，不是完整 ASPIRE 剪枝/蒸馏流水线的复现，也不是从零获得无需训练的模型。

设每个开发状态的 E6 隐藏表示加常数坐标为 49 维向量 h，四列原始输出为 WAIT、READ、REPAIR、Belief logit。世界等权、世界内状态均匀的权重矩阵为 D。对每个已经冻结的 BP 教师输出 Y_t，求

\[
\Delta\Theta=(H^TDH+\lambda I)^{-1}H^TD(Y_t-H\Theta_0).
\]

四个教师分别取 Adam 学习率 `1e-3`、`3e-4` 的 1000 和 5000 步检查点，简称 A1、A2、B1、B2。两个预先固定的岭系数为 `1e-3` 和 `1e-6`，全部八个结果保留。它们均修改全部 196 个读出 F64 word；W1/b1 和解析核心逐字不变。没有施加 READ49 的半径约束，L2 改变量为 2.308–10.341，所以不能把这些模型与受限 READ49 当作相同搜索空间。

双终端通道仍由同一个 Belief logit 构造：`q4=1-2*sigmoid(logit)`，`q5=2*sigmoid(logit)-1`。互补恒等式保持，并不保证 Belief 校准或相对 Continuation Q 的行动排序正确。

独立审查重新读取全部冻结源和开发输入，复算了 76,984 个 E6 输出与四个教师。E6 输出原字差为 0；八个头的独立驻点残差不超过 `3.886e-16`，解析核心和 W1/b1 一致。这个审查没有重新拟合或调用求解器，证明的是数值解和修改支撑符合声明，不是端到端质量。

## 2. 先冻结，再取得第二批新世界

| 工件 | SHA256 |
|---|---|
| 传输拟合协议 | `742b34a8453e3b6d200d55330d18e230a262f4d9b53485f249db01965aa57c0c` |
| 全 16 模型家族 | `96e7fbd58530b9eaa46a09661b111cda2129bfc2fdc8d44e746cff69af2785a4` |
| 第二批采样协议 | `587b7acb6447ae709f25ca5feb49828d5969fac5a6014f2ffd82cd51fef33c3a` |
| 唯一新 entropy tape | `45bdef009c429baae4d2d2e99932a27d28bfc50739795589813be82e8f1fb7d1` |

只有开发 177 世界进入 BP、READ49 或传输拟合。旧 305 和前一批新 64 已曝光，全部保持原标签。第二次采样排除 4,432 个已登记历史签名，固定抽取 32 IID 加 32 OOD。一次 131,072 字节 tape，64 个 proposal，384 次原始 choice，历史拒绝和同批重复均为 0。不存在根据分数重抽。

全部 64 个 public、31,099 个状态及 128 个 law 图先封存，生成阶段零 Actor predict。随后全部 16 模型的动作先封存，再做精确 DAG 评测。后续只读采样重放使用同一个已保存 tape，逐字复现全部 public 和 proposal 日志，零新 entropy、零新图、零预测；不是第三批测试。

所有 BP 候选都用自己的 W1/b1 重新计算完整 MLP，未借用 E6 隐藏层。候选前向只读允许视图，未读 oracle 真值。E6 原 Actor 与重构完整 MLP 输出逐字一致；READ49 的冻结输出也逐字一致。

## 3. 第二批 64：完整候选族结果

下表均相对 E6。效用越高越好；调用数和 loss CVaR 越低越好。调用数与两项风险列使用 independent law。`负根数`是 64 个根中效用严格下降的个数；没有用它替代全局 NDU 目标。E6 本批 independent 的平均效用为 `0.1930389333`，平均调用为 `4.3868856468`，平均逐世界 CVaR95 为 `1.1048909662`，等权混合 CVaR95 为 `1.2229360849`。

| 模型 | 效用 Δ：learned | 效用 Δ：independent | 调用 Δ | 逐世界风险 Δ | 混合风险 Δ | 负根数 |
|---|---:|---:|---:|---:|---:|---:|
'''
    for arm in order:
        a=fresh[arm]['learned'];b=fresh[arm]['independent']
        values=[a['mean_utility_gain']['display'],b['mean_utility_gain']['display'],b['mean_inclusive_call_delta']['display'],
            b['mean_per_world_CVaR95_delta']['display'],pooled['independent'][arm]['pooled_CVaR95_loss_delta']['display']]
        text+='| '+alias[arm]+' | '+' | '.join(map(fmt,values))+f" | {b['negative_roots']} |\n"
    text+=r'''
两项 READ49 在第二批有 4 个动作变化，却都不改变根轨迹，所以根效用、调用和风险差严格为 0。但它们并没有取得全状态推广保证：两个 law 各有 7 个负状态，最差条件状态损失约为 `-0.36553247`（independent）和 `-0.37802671`（learned）。这些状态在本批候选和 E6 的根轨迹上不可达，不能冒充实际根损失；同样，根零差也不能冒充普遍安全。

前一批 A2 的 independent 平均效用改善为 `+0.0330085342`，第二批变为 `-0.0213394813`；learned 从 `+0.0268623773` 变为 `-0.0268895165`。这次没有复现首批正均值。两批保持分别报告，不能挑第一批，也不能把选择了新方法后的两轮重新标记为一个预先固定的 holdout。

![第二批完整候选族的效用、调用和两种风险](report_figures/second64_complete_family.png)

## 4. 直接编辑相对各自 BP 教师

这组比较回答的是“在已经支付教师 BP 成本后，闭式重构相对教师如何”，不是“没有训练成本是否胜过训练”。

| 传输模型 | 相对教师效用 Δ：learned | 相对教师效用 Δ：independent |
|---|---:|---:|
'''
    for arm in order:
        if arm in pairs:text+='| '+alias[arm]+' | '+fmt(pairs[arm]['learned']['mean_utility_gain']['display'])+' | '+fmt(pairs[arm]['independent']['mean_utility_gain']['display'])+' |\n'
    text+=r'''
A1/`1e-3` 与 B1/`1e-3` 在两个 law 下比各自教师好；其余六项均更差。前两项仍然落后于 E6。预先冻结的主比较包括 14 个非基准模型对 E6，以及 8 个传输对各自教师，各有两个 law，共 44 项。固定配对效用差范围 `[-4,4]`、每域 32 次独立抽样的单侧 Hoeffding 联合界半径为 `1.8411846604`。没有一项确认正的总体平均改善。

这是一轮条件于此前研究的 95% 同时界；前一轮也使用自己的 95% 界。不能声称整个多轮研究仍有未调整的 95% 家族置信度，更不能对事后胜者作未校正显著性解释。

## 5. 旧 305：复用旧比较对象，只计算八个新模型

旧 305 均为回顾性分析，包含开发 177、旧验证 64、旧确认 64。八个旧比较对象的完整结果逐字校验后复用；只对八个新模型做 1,073,688 次完整 MLP 前向及 4,880 次各类 DP/PMF 评测。

| 新传输 | 开发 177 效用 Δ：independent | 旧 305 效用 Δ：independent | 旧 305 效用 Δ：learned | 旧 305 调用 Δ：independent |
|---|---:|---:|---:|---:|
'''
    for arm in order:
        if arm not in pairs:continue
        d=old['development177']['arms'][arm];a=old['all']['arms'][arm]
        values=[d['independent']['mean_utility_gain']['display'],a['independent']['mean_utility_gain']['display'],a['learned']['mean_utility_gain']['display'],a['independent']['mean_inclusive_call_delta']['display']]
        text+='| '+alias[arm]+' | '+' | '.join(map(fmt,values))+' |\n'
    text+=r'''
八个模型连开发集的平均根效用也都下降，因此不能把问题简单归因于测试域偏移。训练/传输的状态均匀原始 logit 平方误差与根策略价值并不相同；降低该平方误差没有保证行动排序或最终收益改善。这里证明的是具体目标的错配结果，没有声称所有闭式编辑都失败。

## 6. 调用降低来自什么

事后机制归因只读已经封存的动作和精确占用率，未新增前向、图求值或拟合。每个 world/model/law 都验证了各动作占用之和等于调用数，以及三个终止动作的总质量等于 1，共 4,096 个有理数恒等式。

| 模型 | 根 WAIT | 根 READ | 根 SUBMIT0/1 | 平均 WAIT 次数 | 平均 READ 次数 |
|---|---:|---:|---:|---:|---:|
| E6 | 41 | 0 | 23 | 2.67699805 | 0.66863166 |
| BP A2 | 43 | 5 | 16 | 2.41189102 | 1.06929052 |
| 传输 A2 λ=1e-3 | 18 | 4 | 42 | 0.94801628 | 0.40428482 |
| 传输 A2 λ=1e-6 | 12 | 6 | 46 | 0.55415507 | 0.26191767 |

本批所有模型根 STOP 都为 0。成本下降主要伴随更早的双方向提交，而不是更多弃权。这个结果定位到了 Continuation 与终端双通道之间的相对排序变化；由于四行都被修改，它不能单独归责于 Belief 行或某一个 Continuation 行。解析核心和互补结构正确，仍然不足以保证提交时机合理。

## 7. 两种尾部风险及 NDU 条件

平均逐世界 CVaR95 与 64 世界等权混合后的 CVaR95 是两个不同目标。例如 B2/`1e-3` 的平均逐世界风险改善 `-0.02138460`，混合风险却恶化 `+0.04684697`（independent）；learned 的混合恶化为 `+0.04928969`。因此，逐世界尾部改善不能作为全局混合尾部改善的替代。

分别保留了以下两个目标的全部精确 Fraction 系数：

\[
J=\overline U-c\,\overline N-\lambda\,\overline{\operatorname{CVaR}_{.95}(L)},
\]

以及将最后一项替换为等权混合分布的 CVaR。`c`、`λ` 都非负，计算成本未放进 tail 内。没有赋予它们未经测量的生产价格。两个 law 分别报告，不把它们的差异隐藏在任意平均中。

在 `λ=0` 下，固定候选族的效用—调用上包络为：

| 成员 | independent 的 c 区间 | learned 的 c 区间 |
|---|---|---|
| E6 与两项 READ49 根指标相同 | `[0, 0.0158279915]` | `[0, 0.0178368724]` |
| A2 传输，λridge=1e-3 | `[0.0158279915, 0.0650747899]` | `[0.0178368724, 0.0666759771]` |
| A1 传输，λridge=1e-6 | `[0.0650747899, 0.0921894560]` | `[0.0666759771, 0.0872967148]` |
| A2 传输，λridge=1e-6 | `[0.0921894560, +∞)` | `[0.0872967148, +∞)` |

在 `c=0`、使用混合风险时，E6 的首个风险价格边界为 independent `2.1478414999`、learned `2.5490609260`。随后是 A2/`1e-3`，再到 A2/`1e-6`。这些是本批 16 个冻结候选之间的精确条件比较，不是对所有神经网络、所有未来市场或总体 NDU 的最优性保证。

`pooled_ndu_regions` 保存了完整二维表示：每个候选对每个竞争者的 `ΔU-cΔN-λΔR>=0` 有理数半空间，并给出两个 law 各自相对 E6 非回归条件的交集。没有把未经求解的 minimax 排名当成已经求出的结果。

## 8. 覆盖优化尝试也保留了失败

同轮还尝试用 E6 未分歧流、首次分歧效用下界和标准 MILP 联合覆盖更多开发根状态。145/108 个固定候选分别对应效用/调用保护。两个冷启动均无 incumbent；成本臂曾发生地址空间 `bad_alloc`，唯一资源修订仍无解；效用臂标准 `setSolution` warm start 接受了完整 775 维原有正 incumbent，却没有改善已有策略，最后复核触及累计墙钟预算。

累计效用臂 `203.279847 CPU /359.625503 wall` 秒，成本臂 `193.601783 CPU /271.647131 wall` 秒，均保留旧失败和共享准备费用。实际 READ 动作与旧 utility 编辑逐字相同，没有新获准覆盖模型。完整记录已发布为 `research/wsp_e6_firsthit_coverage_20261221_a467`，提交 `7aa6270ad07b375fe70ffeaa19f0b0301af87d94`、`6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f`。详细证明和失败清单在相邻的覆盖实验中。

## 9. 计算费用和验证范围

| 工作 | CPU 秒 | 墙钟秒 | 主要调用 |
|---|---:|---:|---|
| 既有四 BP 候选 | 29.765298 | 31.182223 | 10,000 Adam steps；2,560,000 BP rows |
| 八个传输拟合 | 8.089370 | 17.341885 | 307,936 教师完整前向；615,872 缓存头前向；0 新 BP |
| 独立传输审查 | 4.759625 | 5.686348 | 307,936 教师前向；76,984 E6 前向；0 solve |
| 旧 305 新八模型前向 | 81.208088 | 151.187276 | 1,073,688；旧模型前向 0 |
| 旧 305 新八模型精确评测 | 369.646196 | 598.916658 | 4,880 canonical/legacy/PMF；旧模型 DP 0 |
| 新 64 生成 | 51.719027 | 92.991472 | 128 graphs；0 Actor predict |
| 新 64 全族前向 | 51.335498 | 74.930089 | 62,198 原 Actor；466,485 完整 MLP |
| 新 64 全族精确评测 | 178.189040 | 274.659858 | 2,048 canonical/legacy/PMF |

这些费用按阶段报告，不把不同参数支撑和目标包装成计算量相等的比较；传输的因果成本包含既有教师训练。并行运行时各任务墙钟会重叠，不能简单相加冒充整个会话持续时长。

旧 305 另验证 4,831,596 个状态策略差恒等式、10,980 个占用恒等式、610 个存档 E6 值相等。新 64 验证 1,990,336 个状态恒等式和 4,096 个占用恒等式；所有完整 PMF 的均值及调用数与 DP 相同。解析和数值计算链通过，不表示候选质量通过。

## 10. 已关闭和未关闭的缺口

本轮关闭的是：实际四个端到端 BP 对照、全部八个闭式读出传输、一次严格新采样的全族比较、旧比较对象复用、全 44 条条件轮次比较、平均/混合尾部风险区分、完整有限候选 NDU 条件，以及失败保留和自动弃权。没有以 mock 改善替代真实检查点计算。

仍未关闭的是：相对 E6 稳定的独立任务效用提升；对开发域外所有状态的策略改善保证；在生产计算价格和风险偏好下的真实 NDU 收益；将本研究基准结论迁移到 Pocket4 实际市场检查点。READ49 的开发充分条件不能外推，教师原始 logit 的闭式最优拟合也不能替代真正的全局策略目标。下一项方法若继续，需要先针对这些明确失败机制定义新的开发目标和修改支撑，而不是在本批结果上调参后继续称为同一个 holdout。

## 11. 工件与复现

`FAMILY.json` 固定全部模型和原始执行源码；`fresh_generation` 保留完整协议、历史签名、唯一 tape、public 与双 law 原图；`fresh_applied` 保留每个模型的原始输出与动作；`fresh_evaluation` 保留每个世界的有理数值、占用、完整 payoff 分布、负世界、全部聚合和 44 条比较。`old_evaluation` 保留八个新模型的全部结果及旧结果的身份引用。追加的采样重放和机制归因均单列为只读审查或事后分析。

新的私有 delta 工件不重复先前 100 MB 包。它引用 `Hepta_E6_Guard_BP_Prospective64_20261221_a467.private.zip`，SHA256 `f7fd96918a2ce8f48629b0d1957065ae6e93aba92fcc87680db9359c346d7884`；旧 305 原始输入还依赖已存档的 152,472,944 字节比较包，SHA256 `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641`。按目录结构叠加这些工件即可核验每个冻结输入。

原协议使用绝对输入路径和排他输出创建。移到其他工作目录时必须明确记录新的路径冻结，不能改历史协议后继续使用旧摘要。复算同一确认批次应读封存图、动作或 tape 重放；`generate` 是取得新 entropy 的入口，不能用来重试已经曝光的统计批次。

公开 GitHub 只提供源码、协议、聚合、图表和私有输入身份；原始权重、状态、世界和 entropy tape 留在 Library 私有工件。没有生产采用声明。
'''
    (HERE/'REPORT.zh.md').write_text(text)
    print(json.dumps(dict(report='REPORT.zh.md',bytes=len(text.encode()),lines=text.count('\n'))),flush=True)


if __name__=='__main__':run()
