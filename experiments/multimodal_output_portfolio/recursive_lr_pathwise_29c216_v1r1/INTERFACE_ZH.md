# 逐节点 LR / pathwise 接线合同

## 1. 本包实际提供什么

提供四个标准库 Python 源：精确有理局部伴随、law 声明检查、九组固定代数资格和一次运行外层。作者仅做 AST/compile-only。它们不加载现有 MM4 参数，不读任何 target，不建立 native session，不产生新的随机生成 law。

可直接复用的是导数的有限算术组合；真实部署需要现有 producer 给出下表的原件和同点端口。没有这些输入时必须标为 proposal/条件导数，不能输出“全硬生成梯度已通过”。

| 节点 | 必需原件/输入 | 新局部接口 | 送往实际后端 |
|---|---|---|---|
| action/context CE | actual ell/value/η、raw/normalized、owner/节点身份 | ce_mass_vjp；η 用 ce_eta_vjp | value→真实孩子；log→实际actor；η→固定偏好或显式链 |
| log-softmax | 实际同点π、传入log bars | normalized_log_pullback | pre-normalized logits |
| C0 implicit jet | 同一精确参考y,tanh(z),ρ,κ,A,seed | c0_split_vjp | mean/z、偏好、外扣费用 |
| 两原子回归 | 原正raw weights、distinct increments、孩子、mean/z seeds | two_atom_regression_vjp | 两孩子、weight law、increment law |
| 标准化Bernoulli | 同一p的两条实际increment(p)导数 | probability_increment_chain | 两路相加后的pbar |
| 实际条件law | 固定支持、π、同owner score vectors、精确指数质量 | exact_finite_score_sum | 完整枚举law contribution；非抽样 |
| 共享参数 | 同forward点的具名路径与Jacobian列 | chain_vectors | 路径求和；不自行认证来源 |

Fraction端口拒绝隐式float转换。将F64返回词转换成Fraction只表示输入字值，不证明原实数exp/tanh/root的一致性。模块中的 `*_checked=False` 必须保留，不能无证据改为True。

## 2. 当前源码对应位置

`provenance/SOURCES.json` 保存逐项bytes/SHA及实际原路径，原源码副本只供审阅，不在新程序import链内。

`de_math.ce/c0` 和 `de_evaluate.row_value/context_value` 是数字端点精确定义：raw weights归一、固定increments、exact 1+rho_word、signed cubic、normalized routing/context law；不是旧F64图导数。

`modal_finite_objective.evaluate_row/aggregate` 是旧actual N2 raw-log F64图。其log-policy seeds明确只针对固定generator/hard payoff/state/event/fees。新接口不能把这个条件seed重命名为full joint。

`modal_native_adapter.forward/pullback` 使用真实live handle、increment_probability_derivatives及coefficient/state链；`ndu_weighted_driver` 提供原preference map与cubic。新增Fraction函数不使旧handle可重入。

`gc_cells` 保留raw/normalized CE具体调用；`gc_objective` 建立同图scalar/terminal关系；`gc_reverse` 连接policy/event/active/物理/common/input/initial。新bars必须进入这些真实节点与owner，不能另造独立图后仅在报告中相加。

## 3. 最小实际输入合同

后续 BoundNode 至少包含：

- source/objective/owner/forward/node身份；
- physical/raw/output/cache/budget同点身份、真实父子引用；
- 固定支持顺序、mask/Stop、law source、实际π或ell、零支持处理；
- payoff/terminal完整来源与四质量，注明硬常量、固定结果光滑函数或surrogate；
- ρ/κ/A/η的外生固定或state-dependent定义和同点值；
- 每个费用及child/current/root/critic确切位置；
- 后端一次消费或multi-VJP能力、真实handle与ACK；
- raw/output/state/owner/embedding各cotangent接收端。

`validate_law_contract`只核声明结构。合法SHA字符串不证明原件存在；它不认证sampler、forward或primal。一切source-only/primal缺口持续显式。

处理次序是：保留完整输入/law→绑定forward→调用真实局部VJP→保留完整返回→核身份/有限性/范围→汇入父节点。失败保留原前缀，不换支持/费用或重新抽样找好结果。

## 4. 同图反向顺序

根seed先进入context CE，保存context posterior；随后action payoff和log-law两路分开。J paid action进入C0；H_m gross路径进入自身条件CE。不要把它们当同一个terminal标量。

C0由同点y/tanh/coefficients得mean/z seeds，再穿两原子回归。若weights由q=1−p,p产生，接真实law；若increments也由p产生，把两条increment bars另加到p。不可只保留mean概率项，或用名义variance=1抹掉路径。

state bar累加物理、generator/readout、actor/event和已含preference ψ链。旧full_state含过的ψ不重复加；coefficient bars可单独留诊断。

raw与output cotangent是两个字段。inactive分别identity carry；active raw PB不再乘tanh。旧selected-previous-zero替换VJP不可冒作carry/gain反向。

四候选feature bars先合计，再单次共同readout PB，其state bar与物理直接bar相加。input与initial的embedding bars合计；missing没有真实encoder图。

## 5. 硬输出与真实sampler

当前确定性codec只支持给定硬常量的条件policy/event导数，以及独立端点比较后接受的proposal。generator改变后旧硬常量不构成变化后reward闭包。

真正LR硬生成训练须新增实际随机输出profile：固定结果空间、参数无关codec、实际conditional probabilities/logs、EOS/max-length、随机源/次数、全部费用。不可给旧greedy输出补未执行的law。

连续噪声路线还需实际密度、共同支配测度、可积微分。移动支持、top-k、threshold、零概率、终止规则变化均需另论。没有合法score时拒绝全梯度声明。

共享参数的likelihood与pathwise各接真正依赖；固定离散结果后的连续图可用pathwise，硬映射边界不能混进该段。四模态独立性不是默认假设，必须符合实际条件分解。

## 6. η、偏好和多质量

η=4可继续外生固定。若新profile学习η，须接直接ηbar、logits=ηm链、value/fee/state所有η路径，以及raw质量偏移的ηbar。

可训练效用会改变任务。未校准ρ/κ/A/η或reward head不得与actor共用“让J升”便宣称质量升。critic可以逼近固定目标；用户偏好/质量下限需独立保持。

真实五列可用固定乘子组成scalar seeds或分别输出，但same point/fixed support/完整资源与后端multi-VJP能力仍必要。H50/J90不外推generator/encoder Hessian。

端点接受与先验安全步长不同：实际J_trial.lo>J_current.hi和指定quality floor及完整资源可以接受任意proposal。缺统一Jacobian误差只阻断相应先验保证，不阻断所有有限步研究。

## 7. 拒绝和真实资格范围

局部代数拒绝非正质量、η≤0、重复/变化支持、span≤0、非零score均值、非Fraction输入、位数越门、重复路径。没有自动加精度、换law/目标或重跑。

实际graph还须拒绝不同owner/forward、错terminal/fees、复用消费过handle、未绑定sampler、将surrogate改标hard、将旧raw目标静默改normalized。

CPU/绝对wall/存储门失败只保已有durable前缀。九组仅资格有限代数，不证明真实生成收益或完整encoder训练。
