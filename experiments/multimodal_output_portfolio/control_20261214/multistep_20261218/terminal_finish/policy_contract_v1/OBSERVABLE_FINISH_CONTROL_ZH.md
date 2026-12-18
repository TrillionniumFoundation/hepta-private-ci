# 可观测 FINISH、步长与实际预算：下一步真实控制契约

状态：源审计和数学/数据设计；没有执行新模型试验、训练新策略或宣称泛化收益。现有 FINISH 结果已被研究人员查看，属于开发资料。新动作和策略比较必须另冻结执行源、输入清单、评价矩阵、参数与失败规则。

## 1. 源决定的控制单位

PrefixCursor 绑定 commit 764dce2d039e41249d0b403cb08f64d840a6a2de；TerminalAction/runner 绑定 commit 5a5f5233ede3fd57b75df5cc5a190e46d9804f19。前者要求 context/initial_noise 为 CPU float32 的 (8,1,768)，后者输出 (8,768)。目前一次动作作用于整批八张。逐图事后选最佳 k 再平均 NFE，没有对应的已验证执行路径。

逐行停止需要另验证实际执行：继续整批到最大 k 并按整批调用付费；或者压缩活动行，重新验证动态形状、CFG 分支、输出等价性和每种形状的成本。现有固定形状 MAC 公式不能直接套到压缩批次。

当前 3 个 flow seed × 2 个 posterior 类型 × 2 个 context 类型仍是同一八图。元数据确认 astronaut、camera、chelsea、clock_motion、coffee、grass、hubble_deep_field、rocket。48 个终止结果、384 个逐图评分不是 384 个独立内容任务。cyclic_shift_1 又连接目标 i 与条件 i+1；按噪声、cohort 或数组行切分不会自动获得内容独立测试。

## 2. 决策信息与评价信息分离

历史 H 包含实际到达的模型时钟 u、当前输出空间状态 z、合法 encoder context、已执行动作与已观测状态、实际剩余预算、已测资源消耗、任务公开要求和冻结模型配置。策略只能读取预注册特征 phi(H)。

| 信息 | 允许范围 |
|---|---|
| u、剩余/已花 decoder NFE、合法动作 mask | 由同一运行账本生成 |
| 当前 z、context、历史 z/动作 | 仅已到达路径，固定 shape/dtype |
| z 的 RMS/范数、坐标统计、历史增量 RMS | 允许；缩放器只用训练部分拟合 |
| 历史增量除以已走模型时间 | 允许，但不是当前免费速度探测 |
| 已付费的速度、嵌入误差 | 未标定数值特征，携带调用收据 |
| 任务公开要求 | 与部署时可取得的信息一致 |
| 文件路径、原图名、seed/cohort ID、matched/cyclic 标签、内容 hash | 连接/审计层，不进入 actor 特征 |
| target_standardized、评分用 raw CLIP target、未来 FINISH 输出/评分、最佳 k | 只进入评价/训练标签视图 |

context 与 z 同为 768 维不证明坐标空间相同，不能仅凭维数定义它们的余弦为质量。当前任务是特征自重建：输入图与评价目标本来相关。context 可用不等于评分目标特征可免费进入策略。若产品允许直接访问目标特征，须另定义信息更强的任务与基线。

存储分为 decision_view、evaluation_view、audit_manifest。actor 只收到当前 decision_view 的允许字段；重放器仅在动作执行后开放新状态；评价器在动作/输出承诺后取标签。排除 ID 无法阻止通过 context 记忆内容，真正内容分离仍不可替代。这是受审计程序的信息流契约，不声称任意 Python 程序都已被隔离。

## 3. 局部数值误差不能充当质量回报

设固定已学速度场的精确终点为 z_*，数值算法终点为 z_s，目标为 x。在 RMS 对应的内积下：

    ||z_s-x||² = ||z_*-x||²
                + 2 <z_*-x, z_s-z_*>
                + ||z_s-z_*||².

因此积分误差下降不能保证目标 MSE 下降。标量 z_*=0、x=1：近似终点从 0.5 变为 0.1，积分误差从 0.5 降至 0.1，目标平方误差却从 0.25 升至 0.81。更多调用、较小 dt、较小局部误差都没有天然质量单调性。

局部 Euler/Heun 差只涉及已学场的离散化，不能识别目标方向误差或偏好。两个在开发样本上完全一致的条件质量规律，可以在未观测内容上不同；没有新配对标签或已证明的结构约束，有限目录不能识别这种差异。这是统计识别限制，不是声称 encoder 必然无法预测质量。

若新研究明确选择 q_x(z)=1/(1+MSE(z,x))，则 q 在 RMS 距离下全局 Lipschitz，常数 9/(8 sqrt(3))：径向导数 2r/(1+r²)² 在 r=1/sqrt(3) 最大。因此独立证明全局积分误差 <=epsilon 后，有

    |q_x(z_s)-q_x(z_*)| <= 9 epsilon/(8 sqrt(3)).

CE 的一致范数 1-Lipschitz 性可继续传播此界。当前嵌入差不是全局误差界；还缺速度场稳定性、局部截断误差与累计传播的可靠界。即使有误差保证，也只保证接近已学场的质量，不证明该场最优。q 变换是新的明确偏好，不等价于原 MSE/余弦指标。

## 4. 旧目录可立即进行的精确重放

限定 K=(0,1,7,25)，动作只有 FINISH 或沿冻结 25 网格继续到下一 K 节点。条件/初始噪声确定后，前缀轨迹固定；FINISH 在 clone 上运行，不改变前缀。原件校验后，旧目录具有这个受限动作图的全部终止潜在结果。

对固定且仅依赖允许历史的随机策略，p_ij 为路径 i 在节点 j 停止概率，d_ij=product_{l<j}(1-p_il)，P_ij=d_ij p_ij。最终或无法合法继续时强制 p=1。eta>0、固定权重 w_i、工作惩罚 lambda 下：

    J_hat(pi) = -log[sum_i w_i sum_j P_ij
                    exp(-eta (q_ij-lambda W_j))] / eta.

eta=0 取同一混合的期望。W_j=(2,4,16,50) 是完整单路径 decoder NFE，不是 FINISH 新增调用数。该有限目录评价不需要重要性权重或新增生成器调用；它不等于总体最优或新内容泛化。

训练 actor 时标签可参与损失。固定生成器和此受限图后，精确 actor 梯度为

    grad J_hat = -sum_i,j w_i P_ij exp(-eta r_ij)
                        grad log(P_ij) / (eta M),

M 是上述指数混合，r=q-lambda W；零概率项用概率导数或合法极限处理。这不是 encoder/生成器的全导数。按标签查表选最佳 j 只能作为有未来信息的评价上界，不能充当在线策略。

改变 dt 通常立即改变 z。25 网格 z_k 不能当 uniform-7/8 或自适应 dt 的中间状态；旧目录不再给出新动作的全部反事实。

## 5. 旧图的预算与完整成本

物理预算单位为整批 decoder forward 次数。CFG=4 时一个 Euler 速度需要 conditional/unconditional 两次；一次 batch NFE 对应八次 sample NFE。预算不等于损失中的 lambda。

FINISH reserve r(k)=2 (k<25)，r(25)=0。继续 k→j 要求：

    b_remaining >= 2(j-k)+r(j).

FINISH 要求 b_remaining>=r(k)。预算 2/4/16/50 对应旧图最深终止点 0/1/7/25；中间预算允许留下余额。

TerminalAction 单次标志只约束该对象。重包装、恢复 checkpoint、分叉状态不得重置实际单路径账本。控制器应有唯一 path ledger，所有 decoder 入口共用计数器，先预留最坏调用数，失败仍记已进入/完成调用，不将状态回滚当退款。目录 acquisition 与模拟在线成本分列：已有 600 次前缀调用和 72 次 FINISH 调用不是免费历史。

## 6. 新图：联合控制 dt、方法与终止估计

冻结 FlowSampler 在 noise_scale=1、v prediction、CFG rescale=0 下 tau=u，Euler 为 z'=z+(u'-u) v_theta(z,u,context)。必须保留源操作顺序和 dtype；代数相等不保证重写后逐位相等。

新动作是 (u',method,terminal_flag)，u<u'<=1，method∈{Euler,Heun}。只有 u'=1 才交付合法终点；直接交付 u<1 的噪声态不属于该任务。Euler FINISH 一跳到 1；Heun FINISH 用两个斜率。后者是新动作，不能用旧 Euler 收据宣称已验证。

第一版禁用跨动作斜率缓存，以使实际账本可审计：

| 动作 | 新 batch NFE | 合法条件 |
|---|---:|---|
| Euler 到 u'<1 | 2 | b>=4，包含后续 Euler FINISH reserve |
| Heun 到 u'<1 | 4 | b>=6，包含后续 Euler FINISH reserve |
| Euler 到 1 | 2 | b>=2 |
| Heun 到 1 | 4 | b>=4 |
| 已到 u=1 交付 | 0 | 不再调用生成器 |

决定动作前若请求当前 v，探测本身花两次调用。Heun 先算 v1、Euler trial z_E，再算 v2 与 z_H；嵌入差为 (u'-u)(v2-v1)/2。它在两对 CFG 调用之后才可观察。拒绝步、选 trial 或回滚都不能抹掉费用。v2 在 z_E 而不是接受的 z_H 上评估，不能无条件作下一步斜率。

将来缓存须以模型、原始状态 bytes、context、位置、时钟、class/CFG、dtype/precision 等完整输入键证明复用，并分开记 probe 与后续复用；这不是当前功能。

模型时钟候选集合 U 应在预算外冻结，预算只作费用 mask。初始 U 可取 uniform-1/7/8/25 的原 float32 时钟并集，再预注册有限细化。每步严格前进，禁零时钟循环。只按当前预算重新生成一套网格，不自动满足动作集合嵌套，不能据此声称最优值预算单调。

## 7. 同初值、真实同预算的基线

旧 k=7 FINISH 走七个约 1/25 的短步，再跳约 18/25，完整成本 16 NFE；uniform-7 完整走七个约 1/7 的步，成本 14 NFE。它们不是同网格，也不是严格同预算。更多调用不能先验推出更高质量。

新矩阵至少保留共 context、共初始噪声、共模型/精度的下列真实路径：

- B=14：完整 uniform-7 Euler；候选耗 14 NFE 才作严格等调用比较。
- B=16：完整 uniform-8 Euler、旧 prefix-7 加 Euler FINISH、完整 uniform-4 Heun、冻结的 16 NFE 候选。
- B=50：完整 uniform-25 Euler，作为已有完整参考。
- 早停候选报告实际 NFE 分布及质量/费用联合结果，并与同上限可选的完整网格基线比较。

新验证集上挑最好 dt/方法/阈值后，不能再称该集合为独立验证。已有结果可指导探索；候选、参数、数量及标准冻结后才进入独立阶段。大终跳造成结构性劣势是待检验机制，不是现有均值已经证明的原因。

## 8. NDU/Merton 对应的半马尔可夫目标

用实际历史 H、实际预算 b、实际持续时间 Delta 构造条件 CE：

    Q_F(H,b) = CE_{rho(H)}[-c_U,F + exp(-delta Delta_F) R(Y_F,X) | H,F],
    Q_a(H,b) = CE_{rho(H)}[-c_U,a + exp(-delta Delta_a)
                          V(H',b-C_B,a) | H,a],
    V(H,b) = max_{a in A(H,b), including F} Q_a(H,b).

费用、持续时间与后继/终点保留同一条件联合律，不能以平均时长代入折扣。随机策略的价值不能写成 Q 的普通加权平均。模型时钟 u 与墙钟 Delta 不同，把 u 当实际等待时间就是改变目标。

第一版只用 decoder NFE、delta=0、常数 eta>0、c_U=lambda C_B 时，可学习正条件指数矩，无需声称已校准整个分布。令 M=exp(-eta V)：

    M_F(H,b)=E[exp(eta lambda C_B,F-eta q_F) | H,F],
    M_a(H,b)=E[exp(eta lambda C_B,a) M(H',b-C_B,a) | H,a],
    M(H,b)=min_a M_a(H,b).

这给出可实施的风险敏感 critic 目标。压缩特征只有满足信息状态条件时才是精确 Bellman 状态，否则是待测近似。改变 rho、使用随机折扣或多种偏好需要相应指数矩族/联合模型，不能直接套上式。

与 Merton 的联系是受资源约束的动态输出组合、继续/终止选择及预算边际价值，不是把金融协方差公式变成模态权重。当前真实动作只涉及图像特征 flow，没有因此获得文字/音频/视频联合质量律。一般信息状态证明已有 ENCODER_INFORMATION_STATE_NDU_ZH.md，本文不重复。

## 9. 墙钟数据的真实缺口

run_prefix 只有整条 case wall_seconds 和 checkpoint_io_seconds，没有每段 0→1、1→7、7→25 的独立时长。FINISH action wall 又不包含恢复/构造/评分全流程。这些边际数据不能拼成已验证的质量—时延联合律。

旧目录第一版只报告 decoder-NFE 预算下经验目标，delta=0。研究时间 NDU 必须在同一次路径记录每段 forward、策略特征/推理、checkpoint/恢复及进程总时长，区分冷启动和热运行。CPU/GPU 分开；相同 NFE 不保证相同墙钟。

## 10. 独立数据的三层门槛

A. 旧八图与已查看的所有 seed/结果：开发集。可调特征、损失与阈值，报告开发拟合；事后切分不能追认成此前未看过的验证。

B. 同八图的新种子：先冻结策略和种子规则，再一次执行，可检验固定内容条件下的噪声重复性/执行正确性，不能声称新内容泛化。mean/sampled、matched/cyclic 是不同预定义层，不混成 iid 内容池放大样本量。

C. 新内容验证：在生成条件、批次、cyclic 配对前，按原始内容/来源/近重复组划分训练、选择、验证。所有同源帧、裁剪、变换、配对依赖和生成噪声留在同一分区；每个八图批次来自同一分区，条件—目标依赖边不得跨分区。看过验证后若改策略，另开新验证。

当前源绑定只确认旧八图，尚无可核验的新内容群清单。新清单须有来源、许可/使用依据、原始/解码 hash、去重规则、内容 group、抽样总体与划分算法。新 seed 的同图不能填这个门槛。这里的独立性针对策略开发过程，不声称已经排除基础预训练数据重合。

最小可行性演示应有不重叠的开发/选择/测试内容组，但这是结构条件，不是统计充分性；不能承诺“再加八张就证明泛化”。

## 11. 声称收益的统计单位与界

冻结 M 个策略/基线，以真正独立抽取的内容批次为单位。各 seed 按预先权重在其内容组内汇总指数观测 exp(-eta r)，不能先平均 r 再指数化。比较策略在同一内容组内共享初始噪声；不同独立内容组使用独立噪声流，或将明确固定的公共噪声条件写进所估计的总体。

若 r∈[r_min,r_max]，L=r_max-r_min，eta>0，则 Hoeffding 和对数的 Lipschitz 界给出：

    n >= ((exp(eta L)-1)^2 / (2 eta^2 epsilon^2))
         log(2 M / alpha)

足以令所有 M 个经验 CE 误差同时 <=epsilon，概率至少 1-alpha。证明：平移 r 后 Y=exp(-eta(r-r_min))∈[exp(-eta L),1]；要求样本指数均值误差 <=eta exp(-eta L) epsilon，并取 M 个事件并集。组内有限种子加权平均仍落在同一区间。

条件是 iid 内容组、固定策略、有界回报与正确分组；该保守充分界不是当前手选八图的置信区间。两个策略差的误差 <=2epsilon；希望差值误差 <=epsilon 时，每项用 epsilon/2。eta=0 取连续极限。

严格相同 NFE 下成本惩罚是共同平移，L 可只取质量范围；早停必须包含实际成本范围。更多同图 seed 可降低条件噪声误差，不能替代内容覆盖。可以预注册配对区间/顺序规则，不能看结果后改统计单位、阈值或停止规则。

## 12. 可立即实现的工作顺序

1. 从已恢复的源/数组构建 decision/evaluation/audit 三视图，验证 actor 输入键、历史时间顺序与账本，保存缺失/失败及数组 hash。
2. 实现旧 K 图的确定性/随机策略回放与精确经验 CE/actor 梯度；固定路径与预算 mask 做身份检查。输出明确归属开发目录，不当作新生成试验。
3. 实现共享实际账本的变步长执行器，验证与 uniform-1/7/8/25 Euler、uniform-4 Heun 的源操作一致性、预算失败、终点和费用。这是工程资格验证。
4. 将已知观察标为探索；冻结有限策略族、偏好矩阵、特征缩放器、成本口径、独立种子/内容清单，再执行真实候选和同 NFE 基线。
5. 只在独立结果支持后升级训练/推理建议；保留不改善、超预算、数值异常、质量下降，不能用局部误差曲线替代它们。

若使用 q=1/(1+MSE)，整批回报候选明确为八个逐图 q 的等权均值，原 MSE/余弦/排名也全部保留。eta、lambda、层权重和早停收益标准必须在新科学执行前冻结；本契约没有暗中替用户选定唯一全模态效用。

HIA 可承载不可重复消费的预算 token、可观测状态与评价标签的不同类型、FINISH 后不能继续、动作 NFE 上界和 source/precision 绑定。当前编译器是否已证明这些性质需另核对；示意类型不等于已有保证。

## 13. 可立即冻结的最小真实 dt 探索轮

不训练新停止网络，也不先选嵌入误差阈值。复用已有 12 个完整 cohort 的精确 context 和 initial_noise，各运行两条新完整路径：uniform-8 Euler 与 uniform-4 Heun。每条恰为 16 batch NFE，到 u=1 后直接交付，不额外 FINISH。与已取得的 prefix7+Euler FINISH（同为16 NFE）逐 cohort 配对；完整 uniform-7（14 NFE）和 uniform-25（50 NFE）保留为非等成本参照。

这是 24 个新输出，384 batch NFE、3072 sample NFE。若仍为原固定八图/37层条件、35层无条件、每对完整 CFG，则预期新增 Linear MAC 为 210788941824；仍应从实际 hook/层形状核验，失败后的已进入调用不得删除。这里的数值是源结构的成本预算，不是已经执行的结果。

这轮只检验“同一16 NFE采用不同步长/终止构造会怎样”，属于受既有观察启发的开发探索。全部输出、原 MSE/余弦/检索指标及实际成本都保留，不要求改善才通过；不把24输出或192逐图值当独立内容样本。若探索后选了更好方法，至少再做预先冻结的新噪声条件验证；需要内容泛化时必须满足第10节的新内容门槛。

冻结前尚需具体执行源与 runner、实际时钟 tensor bytes、资源/超时上限、输出路径和执行环境绑定。应优先用 HeptaRuntime 可用的 Colab/Kaggle；这里只给真实工作量和判定契约，不声称某云资源已可用，不启动轮询或定时续研。

## 14. 精确源与已有理论

- [共享 PrefixCursor/runner](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/764dce2d039e41249d0b403cb08f64d840a6a2de/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/shared_prefix_20261218)
- [TerminalAction/runner/协议/设计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a5f5233ede3fd57b75df5cc5a190e46d9804f19/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish)
- [FlowSampler blob 1a159225ca2c8322f024a24d00e5d55afc52e662](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/1a159225ca2c8322f024a24d00e5d55afc52e662)
- [质量契约 blob 3483f8f79bc9b66949f51962c85ebb1925ed2df7](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/3483f8f79bc9b66949f51962c85ebb1925ed2df7)
- [八图元数据 blob 38ab722bfa3531142a2feee3e753cdbdd3582685](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/38ab722bfa3531142a2feee3e753cdbdd3582685)
- [信息状态与真实媒体动作契约](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3fc00eec30838ddff415cb8ed4e1e8c99484f5ce/experiments/multimodal_output_portfolio/control/continuation_20261217)
- 上级 CONTROLLED_DURATION_AND_BUDGET_ZH.md：可选时长、嵌套动作网格和预算单调性的条件。
