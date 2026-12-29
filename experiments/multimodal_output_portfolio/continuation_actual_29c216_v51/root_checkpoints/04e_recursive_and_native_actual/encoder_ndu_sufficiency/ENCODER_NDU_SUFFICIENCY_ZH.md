# Encoder 初值的决策充分性：状态压缩误差与递归 NDU 损失

## 1. 问题与范围

把文字、声音、图像、视频编码为 forward process 的初值，首先解决输入接口。如果两段历史被压成同一个初值，却需要不同的后续输出组合、停止时间或预算动作，增加下游 actor 的参数和训练次数不能恢复已经丢掉的信息。本文给出有限动态控制问题的一项充分条件、一项定量误差界及一个含 Stop 的反例，让 encoder 的验收对应到递归 NDU。

现有共享 actor 包已经推导固定同一 actor 的局部动作误差如何向根传播；本文进一步纳入 encoder 所诱导的抽象控制问题与真实历史控制问题之间的误差。不改变旧 C0、费用、实际记录或已有实验的接受规则。

主分支语音报告显示，两种学习重建器在已观察的持出 speaker 上的 PCM MSE 均劣于静音和 train-only 平均波形。这提示需要检查表示是否保留内容，但不能单凭 PCM MSE 推断 NDU 或下面的统一算子误差。本文未读取或重算该实验的私有 PCM、权重和逐条输出，也未将旧测试录音重新当作新确认集。

## 2. 历史、预算与抽象状态

令 S 为有限决策图。具体状态 s 包含决策所需的完整已知历史、真实 neuron/cell state、raw/output/cache、剩余预算与费用计数。整数 rank r(s) 在每个继续动作的每个可能后继 s' 上严格下降。Stop 无后继。rank 可来自固定有限时域，或来自每次继续至少消耗 k_min>0、预算无补入且保留输出费用的路径界。固定费用不会自动产生连续时间 HJB。

合法动作集 A(s) 包含原问题中可行的 Stop 和便宜 baseline。继续算子 T[s,a] 把后继价值数组变成当前动作价值；费用在 C0 内外的位置保持。Stop 是零后继算子，值 G(s) 包含原终端效用和原费用。

    V*(s) = max_a T[s,a](V* on successors).

encoder 与保留的显式字段共同定义 phi:S->Z。抽象图 Z 有自己的降秩结构、动作与算子 Tbar[z,a]。预算、事件历史与输出状态若不由 encoder 保留，就要单独传入。要求：

1. rank 相容，不能把当前节点与自己的未来节点合成循环。
2. A(s)=Abar(phi(s))，动作标签表示相同操作，Stop 与 baseline 保留。
3. 每个具体后继映射到抽象动作声明的后继，事件对应由协议给出。
4. 具体最优值、固定策略值、抽象值及比较线段均在声明值域内。

这些是待验证条件。预算误差可能改变动作集；没有已证明正 slack 时，预算和 mask 必须精确计算。

## 3. 一步算子误差

假定具体算子单调，并在合法值域内满足

    |T[s,a](v)-T[s,a](w)| <= lambda[s,a] max_child |v-w|,

其中 lambda 非负有限，Stop 的 lambda=0。抽象算子也有对应性质。有限图归纳不要求 lambda<1。

对抽象后继值 w，定义拉回 Lw(s')=w(phi(s'))。假定存在 epsilon[s,a]>=0，对全部被比较的合法 w 有

    |T[s,a](Lw)-Tbar[phi(s),a](w)| <= epsilon[s,a].             (A)

Stop 时即 |G(s)-Gbar(phi(s))|<=epsilon[s,Stop]。单个保存端点相近不能推出统一条件 (A)。若只证明了足够的特定比较值上的条件，应列明每个值及其闭合关系。

latent Euclidean 距离、重建 MSE、embedding 维数或 padding 干预均不会自行给出 epsilon。严格后继价值 Lipschitz 界、事件耦合及费用误差可以用来推导它；缺少这些量时，接口仍未完成。

## 4. 定理：最优值的抽象误差

按 rank 定义

    E(s) = max_a [epsilon[s,a] + lambda[s,a] max_{s' under a} E(s')].       (B)

零后继最大值为 0。则

    |V*(s)-Vbar*(phi(s))| <= E(s).                                       (C)

证明：rank=0 时只有零后继动作，由 (A) 和有限 max 的非扩张性直接得到结论。假设更低 rank 的结论成立。固定动作 a，先在具体算子内将具体最优后继值换成 L Vbar*，Lipschitz 界给出 lambda[s,a] max_child E；再用 (A) 将具体算子换成抽象算子，差至多 epsilon[s,a]。相同动作集合上两个最大值之差不超过各动作差的最大值，得到 (B)。严格降秩使归纳终止。

这里允许具体最优策略在不同具体状态选择不同动作，没有先把它限制为 encoder 可表达策略。

## 5. 定理：同一可部署 actor 的真实损失

固定实际可部署的确定性共享 actor pibar(z)，整条轨迹使用同一参数。具体策略 pi(s)=pibar(phi(s))。只沿该策略动作递归：

    E_pi(s) = epsilon[s,pi(s)]
              + lambda[s,pi(s)] max_{s' under pi(s)} E_pi(s').            (D)

固定动作归纳得到 |V^pi(s)-Vbar^pibar(phi(s))|<=E_pi(s)。若抽象 actor 已有损失界 0<=Vbar*(z)-Vbar^pibar(z)<=B(z)，则

    0 <= V*(s)-V^pi(s) <= E(s)+B(phi(s))+E_pi(s)
                        <= 2E(s)+B(phi(s)).                             (E)

证明：在同一差式中插入 Vbar* 与 Vbar^pibar，分别应用 (C)、抽象 actor 界与 (D)。左侧由具体最优值定义和 pi 可行得到；E_pi<=E 由 (B)(D) 按 rank 归纳。

该证明不要求共享神经参数类允许逐状态独立拼接。V* 是完整有限可行策略类的最优值，pi 是固定、真实可部署的共享 actor。共享参数类中的局部训练解不能直接被写成 V*。

现有 actor 包的 B 可以接入：从已资格化的最优动作 Q 区间得到实际选择的局部后悔 delta(z)，再计算

    B(z) = delta(z)+lambdabar[z,pibar(z)] max_child B(z').

无需重算原 C0，但 Q 来源、实际 actor 返回和 mask 必须绑定。encoder 误差 E 不能从旧三个 actor 训练点的零残差推断。

## 6. 当前 tanh 型 C0 的常数

沿用现有公式

    C(v-,v+) = F^{-1}((v-+v+)/2-A tanh^2(z)),
    F(y)=17y/16+y^3/32,  A=1/8,  z=(v+-v-)/2.

令 D=17/16+3y^2/32，隐式导数是

    dC/dv- = [1/2+A tanh(z) sech^2(z)]/D,
    dC/dv+ = [1/2-A tanh(z) sech^2(z)]/D.

在原 continuation 盒 [-7/20,1] 内，两分子至少 133/320，分子和为 1，故 L-infinity Lipschitz 常数可取 16/17。没有将饱和风险项换成 variance，费用仍不穿过非 cash-invariant 的 C0。

若每步误差不超过 epsilon、每步 lambda<=16/17、根最大剩余边数为 H，则

    E(root) <= epsilon sum_{j=0}^H (16/17)^j <= 17 epsilon.

由 (E)，真实 actor 损失不超过 34 epsilon+B(root)。epsilon 包括 Stop 误差；Stop 精确时，逐状态递推可更紧。34 是条件解析常数，不是现有 encoder 的实测误差。

lambda=1 时同样有 E<=(H+1)epsilon。连续时间步长趋零而 H 趋无穷时，不能忽略 epsilon 的步长尺度。固定费用的冲量控制、真实时钟与连续方程比较原理仍分别处理。

## 7. 从费用和参数差异构造 epsilon

本节提供推导接口，不声明当前神经参数误差已测量。考虑两套等概率双事件算子

    F(y)=a y+k y^3,  RHS=(u-+u+)/2-A tanh^2((u+-u-)/d),

其中 a,abar>=a0>0，k,kbar>=0，A,Abar 在 [0,Amax]，d,dbar>=dmin>0。两个逆解绝对值不超过 R，同一输入的跨度 |u+-u-|<=W。因 F'>=a0，固定输入下

    |C(u)-Cbar(u)| <= [R|a-abar|+R^3|k-kbar|+|A-Abar|
                       +2 Amax W |d-dbar|/dmin^2]/a0.                    (F)

证明：将 ybar=Cbar(u) 代入 F，并减去 C 的 RHS。多项式系数差由 R|a-abar| 和 R^3|k-kbar| 控制。风险项先分开 A 的差，再用 |(tanh^2)'|<=2 和 |1/d-1/dbar|<=|d-dbar|/dmin^2。最后用 F 逆函数的 1/a0 Lipschitz 界。无需对沿参数线段求导，R 和正性前提须独立成立。

若外部费用差<=e_out、内部两事件费用的最大差<=e_in，后继值经事件对应由同一 w 精确拉回，且抽象 C0 在两组内部费用输入之间的线段有 lambda_bar Lipschitz 界，则

    epsilon[s,a] <= e_out+lambda_bar e_in+parameter_bound(F).

比较次序是先固定具体内部输入比较 C0 参数，再在抽象 C0 内比较内部费用输入。(F) 必须对这个具体输入成立，抽象输入比较线段须合法。内外费用分别计账。如果后继不能精确耦合，还需加入对全部合法 w 的后继误差；缺少该界时不能填 epsilon=0。

## 8. 含 Stop 的信息丢失反例

两种真实历史 s0,s1 的观测为 0 与 q，其中 q>0 可任意小。encoder 将二者压成同一个 z，decoder 总输出 q/2。等概率重建 MSE 为 q^2/4，随 q 趋零。

两状态动作都是 {Stop,A,B}。Stop 价值为 0，A、B 均支付 1/4。s0 下 A 的 gross payoff=1、B=0；s1 下相反。最优值均为 3/4。同一 z 的确定性 actor 必须选择同一动作：

| 共享选择 | s0 后悔 | s1 后悔 | 最大后悔 |
|---|---:|---:|---:|
| Stop | 3/4 | 3/4 | 3/4 |
| A | 0 | 1 | 1 |
| B | 1 | 0 | 1 |

这种 actor 的最小最大后悔为 3/4，与 q 无关。重建误差趋零不保证决策损失趋零。Stop 始终保留，在已丢失信息的策略类里恰是稳健的最佳选择。这是有限一阶段数学构造，不是自然语音实验。

一般地，若两个历史具有同一 phi 和合法 mask、唯一最优动作不同，且各自相对任何其他动作的 gap 至少 Delta0、Delta1>0，则确定性的 phi-actor 在至少一处的真实损失>=min(Delta0,Delta1)。同一 actor 至少一处选错，实际后继策略价值不超过该动作配最优 continuation 的 Q。随机 actor 必须先定义随机性位于 NDU 的哪一层，不能直接搬入线性期望的随机后悔公式。

## 9. 训练与推理接口

训练数据应保存真实输出分支、费用、mask、事件与后继。有限图上先取得同一 NDU 定义下的 Q 区间与动作 gap，再识别被 encoder 混叠却要求不同动作的历史。由这些反例驱动表示扩展，显式加入丢失的事件、预算或内容状态。

encoder/抽象模型的候选目标可围绕 E(root)，actor 的候选目标围绕 B(root)。最终仍用原真实完整端点和 (E) 的已证明条件评价。平滑代理仅用于提案；有限训练集的代理最小值不等于全输入空间的 epsilon 界，也不能据此删掉 Stop、改费用或取消不利端点。

推理先构造精确资源字段与 mask，再由同一 actor 提议组合动作。历史属于已验证有限图时才使用对应 E、B 和 gap；未覆盖时不沿用旧输入的零误差。下一轮数据须预先划定未曝光确认集。

HIA 可实现冻结 encoder/actor 的数值核、mask、有限误差递推和最终选择，绑定 generation 与实际返回。Core 到机器码证明解决实现忠实性，(A) 解决状态是否保留控制问题；二者互不替代。

## 10. 来源与执行状态

直接来源为工作区 `ndu_theory/finite_shared_actor_fit_v1r1/THEORY_ZH.md` 的 C0 与 actor 损失段，以及 `root_main_ndu_reaudit_v1/SPEECH_README_ZH.original.md`。语音报告对应 main 提交 `f8348ee430fcb6ec201c673b10bda82125c4d060`。实际全文身份见 SOURCE_BINDINGS.json。

(A)–(F) 是本次数学推导，其前提未由语音 MSE、旧 actor 或机器码资格被认定满足。本文未新增 encoder 训练、模型推理、HIA 调用或自然数据实验，也未宣告整仓语义审计或原多模态目标的全部 blocker 闭合。
