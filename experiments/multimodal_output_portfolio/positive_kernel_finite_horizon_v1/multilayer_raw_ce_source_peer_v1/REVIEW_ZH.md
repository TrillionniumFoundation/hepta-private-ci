# 多层 raw／normalized CE 组合：独立源码与条件证明审阅

## 结论与范围

对 `ndu_multilayer_raw_ce_composition_v1` 的两个新实现、两个逐字继承依赖、完整理论／接口／协议和全部交付元数据完成只读审阅。在其**条件性的、精确有理输入有限图**范围内，未发现确定的数学或源码阻断；不要求修改这份冻结源码。此结论不是新组合器、六／七项 context 扩展、物理误差证书或 B2/N7 接线的实际资格通过。

本次没有导入候选、调用组合函数或底层 CE/LSE，也没有执行数值案例、exp/log/求根、模型、native、目标读取、H、Git、Rust 或 CI。独立脚本只核已有文件原字、JSON 引用和 Python AST；其检查数是元数据／源码身份观察数，不能当作数学实验数。完整读取清单、原字前后身份与脚本原件随本报告保存。

冻结锚点如下：

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| `HANDOFF.json` | 2820 | `476c38e572dc45ac44b1e32159ce3862344c65a3426200ffddb5601edc8745e6` |
| `SOURCE_MANIFEST.json` | 1331 | `70a0a26d3e4a921f751a87ef07a83ebfb99e10afc83dd9eb8a1ea76145dac211` |
| `source/raw_ce_composition.py` | 21865 | `cce545a24224c6468d34a60f48004362c99132516c9107fc9102997b386c5766` |
| `THEORY_ZH.md` | 10535 | `9311eb9bacf7047e58cee1bcac579cd72b0cba826eeef50313e5eab1697105df` |

## 1. 比较对象及必要前提

本版区分两个参考问题。`normalized` 比较同一有限控制问题的最优值与固定策略规范化 CE 值；`raw_log_words` 比较规范化最优值与保留原 log-mass 的策略值。后一个差可以为负，不能改称非负 regret。

固定节点的 log-mass 为 \(\ell_i\)，温度倒数固定为 4。令

\[
L=\log\sum_i e^{\ell_i},\qquad
\pi_i=e^{\ell_i-L},\qquad
b=L/4.
\]

则对同一实际支持，\(C_{\rm raw}(q)=C_\pi(q)-b\)。这里 \(b\) 可以为正、零或负。源码保留其区间和符号；不会以“概率应当已经归一化”为由删除保存 log 词对应的偏移。

本证明需要外部固定并认证：完整状态与滤过、动作菜单和支持、每个真实局部算子及其共同单调域、策略／law／owner／费用身份、终端共同值、局部误差以及 Lipschitz 常数。单个允许的 continuation 须在**双方及所有参与比较的中间后继值**上满足同一局部界；两个端点单独满足条件不足以替代共同域。图中给定的数值和布尔声明本身不证明这些前提。

`same_true_common_fee=True` 声明双方在本节点 max/CE 之后扣除的是**同一真实费用**。这不是“两个估计值相同”的替代条件；动作内费用、C0 前后位置和不同策略的真实费用差都必须另行计入正确的局部误差。源码拒绝非 True 声明，并始终保留条件性标志。

## 2. 单层 control 界与 signed raw 返回

记锚点为 \(U\)，近似动作值为 \(q_i\)，两侧误差为 \(e_i^*,e_i^P\ge0\)，实际共同后置费用满足 \(|c-\widehat c|\le\zeta\)。依赖 `action_errors` 先计算

\[
e_i^*=\epsilon_i+L_i\max_{j\in\mathrm{children}(i)}E_j^*,\qquad
e_i^P=\epsilon_i+L_i\max_j E_j^P.
\]

Stop 的孩子为空且 \(L_0=0\)；禁用动作也没有孩子。输入 \(\epsilon_i\) 已是值误差，并已包含必要的逆映射灵敏度，不能在这里再重复除一次。`raw_ce_composition.py:364–382` 直接复用冻结依赖计算两侧传播，没有重写第三套误差公式。

令 \(\gamma(q)=\max_{i\in\mathcal A}q_i-C_\pi(q)\)，以及

\[
M(e;q)=\tfrac14\log\sum_i\widetilde\pi_i(q)e^{4e_i},\qquad
\widetilde\pi_i(q)\propto e^{\ell_i-4q_i}.
\]

同一非负误差盒给出 \(|C_\pi(v)-C_\pi(q)|\le M(e;q)\)。下端损失等于该量；上端增益不超过它，由 \((\sum w e^x)(\sum w e^{-x})\ge1\) 得到。由此 control 的分解上界是

\[
D\le\gamma(q)+\max_i e_i^*+M(e^P;q)+\theta,
\]

其中 normalized 时 \(\theta=0\)，raw 时 \(\theta=b\)。源码使用每项区间的向外上端；allowed 菜单的最大值覆盖全部允许动作，而 CE 只对实际策略支持取值，二者没有混淆。

整盒上界／下界分别为

\[
\max_i(q_i+e_i^*)-C_P(q-e^P),\qquad
\max_i(q_i-e_i^*)-C_P(q+e^P).
\]

`control_node:184–210` 的减法端点方向正确。再取上述上界与 \(E^*+E^P\) 的最小值仍为上界，因为两侧都由同一锚点包围。normalized 下的零下界只在同一规范化问题的归纳最优性／单调性前提下有效；raw 分支不截零，`normalized_policy_regret_upper=None`。

只有 Stop 的特例正确依赖“同一真实 Stop”：normalized 差恰为零；raw 差恰为本节点 \(b\)，即使提供的对称误差盒很宽也不应制造动作差。源码对该特例使用 offset 原区间，没有删除负值。这不证明任意两个名称为 Stop 的外部物理实现相同。

## 3. context 不是 action max

context 的双方使用相同固定规范化混合 law，不再取动作最大值，因此没有额外 \(\gamma\)。它的分解式是

\[
D_{\rm context}\le M(e^*;U)+M(e^P;U)+\theta.
\]

`context_node:241–276` 的整盒界分别用规范化 comparator 端点和本模式 policy 端点；context 中心直接取相应 child 的 `anchor`，不会偷偷传入另一套无对应关系的中心值。两侧误差 tuple 完全相同时复用同一个返回对象，账只计一次；不同时分别保全和计数。1–5 项内部复用了 action-CE 数学 API，但其内部产生的 gap 被显式标注为不用于 context 界；6–7 项直接构造 context 式，`gamma=None`。这两种实现都没有把 context 变成可选动作。

## 4. 六／七项 LSE 的端点组合

`_lse_seven:67–87` 将项固定分为前五项和余下一／两项。若两组真实 log-sum 为 \(a,b\)，而保存子区间为 \([a_-,a_+]\)、\([b_-,b_+]\)，则 LSE 坐标单调性给出

\[
\operatorname{LSE}(a_-,b_-)\le
\operatorname{LSE}(a,b)\le
\operatorname{LSE}(a_+,b_+).
\]

因此下端父调用的下端与上端父调用的上端组成有效外包。没有用子区间 midpoint 冒充真实 log-sum，也没有重复实现 exp/log。每个完整 6/7 项表达式是两叶加两个父调用，共四次冻结 LSE；mass、center、lower_box、upper_box 四个表达式共 16 次。两侧误差不同时 context 最多再做另一组 16 次。

`_context_box:121–145` 中 \(C=(L-A)/4\)、\(M=(A_- - A)/4\)、raw 值 \(-A/4\) 和 lower/upper 盒的符号、端点方向一致。与 \([\min q,\max q]\) 或 \([\min e,\max e]\) 的交集是分别可证的范围收紧，不是丢弃不合意数值。

每次叶／父调用仍须通过原 span≤64 门。原输入项 span≤64 **不自动保证**经过 log-sum 后的两个父输入 span≤64；原门可能拒绝，源码没有放宽它。新的复合区间宽度也不能直接继承旧单调用资格的宽度数值。该扩展尚无本次实际执行证据，报告没有把它写成已通过。

## 5. 后继偏移与费用逐层传播

本节点 common fee 在 \((V^*-c)-(V^P-c)\) 中精确消去，因此 direct 公式不加 \(2\zeta\)。但两侧值区间仍各减 \(\widehat c\) 并加减 \(\zeta\)；相对锚点的半径进入父节点 `action_errors`。这样祖先仍承担费用不确定性，不能把本层 direct 消去误读为整棵树费用误差消失。

raw 节点的值区间包含自己的 \(b\)；其 policy 半径首先进入父 continuation 的局部误差传播，再进入该父节点的 max/CE。各后继不相同的偏移并未被平均后挪到根，也没有在经过非平移不变 C0 之前当共同费用消掉。源码没有实际调用 C0；它消费外部针对真实 C0 所证明的局部 \(\epsilon,L\)，所以这里只确认了接线顺序，不确认任何具体物理 C0 的误差预算。

## 6. 图与类型 ABI

| 接口约束 | 实现核对及实际边界 |
|---|---|
| exact Fraction、tuple、dictionary | 数值拒绝普通 float/int 替代；节点严格键集，五槽 control、1–7 项 context。类型检查不证明输入来源。 |
| postorder DAG | 唯一非空 id，最多 64 节点；孩子须已完成，拒绝前向引用／自环；root 必须最后且所有节点可达。 |
| Stop／disabled／continuation | Stop 无后继且 L=0；禁用动作无后继；允许 continuation 有界非空，L∈[0,1]。依赖原 ABI 与调用字段一致。 |
| 两种模式 | 图函数在单次调用中只用一种模式产生所有孩子误差；分别调用两个模式是两次新纯组合。 |
| backend 身份 | loader 核两份完整原字并一次性加载定义；组合函数本身只接受显式 backend，不声称认证任意注入对象。 |
| 有限结构 | 64／7／16 是结构限额；Fraction 分子分母位数尚不是本版执行预算。未来必须另冻结输入和资源。 |
| source-only 元数据 | 8 成员科学源清单、13 成员交付 index、完整 15 文件分别核对；原两依赖原字一致。 |

共享 DAG 子节点只有在其代表相同完整状态和参考问题时才可复用；相同字符串 id 不能证明不同历史可以合并。重复引用同一已完成节点在有限结果模型中可以合法存在，物理状态充分性仍由外部证明。root／可达性两项在数值循环结束后检查：未来失败账要保留这些检查之前已发生的纯计算，不能把最终拒绝改写成零调用。

## 7. 失败保全与后续执行器的具体要求

没有发现需要改变当前数值公式的修补。需在后续实际资格外层落实以下边界：

1. `CompositionFailure` 保存**完整已完成节点**、当前输入和异常类型／文字。它不是当前失败节点的逐底层调用 journal。例如一片 LSE 已返回而下一片拒绝时，当前函数尚未返回的 `leaves` 不会自动进入 `completed_nodes`。不能把这个 prefix 合同称为“所有已返回 primitive 已持久化”。若下一轮要求逐返回保全，应在调用的 backend 边界记录 request、完整 return／exception；不能据成功路径 counts 补造失败路径实数。
2. 当前返回提供的是成功路径具名 API 账，不等于全部 Fraction/helper 次数，也不等于物理或科学实验计数。完整返回内包含的原严格结果需要实际写入／读回后才有持久性；本组合器本身不提供文件 ACK。
3. 底层 span 拒绝、图最终拒绝、极大有理数资源失败都应保持原请求／异常和已完成前缀。源码已声明内存耗尽时不保证还能创建完整归档；本审不把结构上界升级为 wall／RSS 完成保证。

这些是未来执行闭包的准入要求，不是本轮已经发生的失败。没有调用候选来构造反例，也没有运行旧资格。

## 8. 物理证明标志及未覆盖事项

节点始终返回 `actual_certificate=False` 和 `physical_error_and_domain_premises_verified=False`；图返回的 `dependency_identities_verified_here`、`physical_error_and_common_domain_verified_here`、`actual_regret_certificate`、`production_IEEE_error_included` 均为 False。`actual_model_or_target_calls=0` 对这个纯组合接口的行为范围准确，不应被理解为上游数据从未接触目标。

本审确认条件公式、返回方向和图接线。它不提供真实 ε、不认证策略的前瞻冻结、不认证 B2/N7 状态或操作费用、不证明 hard codec 可微、不把 Fraction 精确输入冒充 IEEE 整图误差。真实 capture 适配器、六／七 context 新资格及执行器持久原件尚需各自明确的后续工作。

此前两原子 law peer 的 τ>0 与 F01/C03 接口文字更正属于另一份冻结交付的独立 corrigendum；本报告不改那份原件，也不把本组合器的条件性结论用作该原件的静默修补。
