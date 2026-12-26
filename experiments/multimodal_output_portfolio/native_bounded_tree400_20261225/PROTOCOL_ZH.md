# Tree400：同一完整 carry 的有界树 owner

## 本片要关闭的接口缺口

此前 Prepared400 已将一次初始化得到的完整 QVI 状态交由不可克隆的 owner 持有，再消费同一 carry 执行完整路线。但它的 `caller_declared_root_tests` 是外部声明，不能证明外部真正进行了几次阈值比较。本片新增独立 `Tree400`，把有限树、实际比较与计数放入 owner 内。原 Prepared400 接口、原 HCSNC002 的 cap38 合同和已完成的资格原件全部保留。

本片没有训练新树，也没有声称树能提高效用。两种已训练生成器沿用原 HCSNO002/HCSNC002 精确字节；资格的八棵树是事先固定的接口测试夹具，不是根据新输出选择的策略。费用树之前的负结果不改动。

源码完整发布前只做文本审读、AST/不导入的编译检查。所有 Rust 编译、九项新测试、十六例新原生执行和十六例 NumPy 参考执行，都留待根代理给出完整不可变冻结版本后首次进行。本文中的覆盖数量是预定合同，不是已通过的结果。

## 所有权、可见信息和模型绑定

`HcsnQviRoot15TreeV1::from_parameters` 或 `decode` 先检查整棵树。树的模型绑定包含 control digest，以及 checkpoint、previous checkpoint、run identity、output model 四项摘要。特征 profile 固定，全部摘要非零。节点数为 1 至 31，每条根到叶的路径最多四次测试；内部节点只读 feature 0 至 14 的有限阈值，叶只允许七条路线。根必须是节点 0，全部节点恰好可达一次，拒绝循环、共享子树、未使用节点、坏边和非有限阈值。

`model.prepare_tree400(observed, &tree)` 在任何初始化前核对树与当前模型的完整绑定。观察的 source digest、64 个像素的有限性、范围和固定缺失掩码也在初始化前核对。一次真实 encoder 与 ResetDeposit 产生初态。owner 同时借用不可变模型和不可变已验证树，内部保留唯一逻辑 carry；它没有 `Clone`、`Copy`、`Debug`、公开可变状态、替换状态、任意 callback 或接受外部决策 token 的方法。

在 `finish` 前只可读绑定和 root15。root15 的顺序是八个归一化初始边界、五个 encoded 特征、常数 0、常数 37/38。最后两项沿用训练特征定义；37/38 **不是**新 cap39 的实时剩余额度。初态有 400 个存储坐标、八条 cell 质量守恒约束，内点自由度为 392。只有成功消费后，结果才包含初态和终态诊断快照。

摘要建立内容对应关系，不证明外部训练来源的真实性。调用方可以事先构造一个满足合同的树；本接口保证执行该树时没有接受伪造的路线或计数，不提供对调用方其他程序的信息隔离。

## 实际比较和单次执行

`finish(uniform)` 消费 owner。终端 uniform 必须是有限的 `[0,1)`；其拒绝发生在初始化之后、任何新 predicate/tick/head 之前，因此仍保留初始化的一单位前缀费用。

所有节点读取同一份已经捕获的 root15；不会先计算输出头、读取目标标签或运行未来状态后再选路。比较实际调用 Rust 的有限 `f64 <=`，返回代码 1 或 0，并记录节点、feature、阈值的原始 u64 字、实际被比较 root 值的 u64 字。正负零按 IEEE 比较相等，但它们作为阈值的 artifact 原字仍不同。每次比较的 attempted/completed 计数在调用前后由 owner 增加，外部没有可写入该计数的入口。

到叶之后内部取得七条路线之一。每个 A/B 动作只对同一 carry 执行 16 次实际 QVI `model.step`，driver 是原 encoded 加原有有界 A/B offset；最多两段。最后仅执行一次真实 42 维融合投影，得到十类 categorical token 概率和 32 个缺失像素，保留可见像素，再按原 round-to-even 合同产生 8×8 uint8 图像。旧 actor 和旧线性 critic 都不执行。

成功费用为

\[
W=1+16d+2+k=3+16d+k\le39,\qquad d\le2,\quad k\le4.
\]

其中初始化一单位、每 tick 一单位、两项终端输出合计两单位、每次实际树比较一单位；单价沿用 0.0005。费用是固定抽象合同，不是硬件时间测量。`authority` 仍为 `DENY_ALL`。

## 失败账本：已计算不因状态回滚而消失

BoundaryCursor 的原事务语义保留：一段 advance 在局部候选 carry 上完成后才提交。新增可选的 crate-private ledger 在真正计算调用前后更新，放在事务之外。旧接口以 `None` 调用相同内层实现，不增加公开收费合同。

`attempted` 表示 wrapper 的前置检查通过后，已经进入初始化块、真实 `model.step`、真实融合 head 或实际 predicate；`completed` 表示该计算成功返回。它不等于“状态已提交”。例如第三次真实 tick 成功后发生外层事务错误，可以有三个 completed ticks，但 committed ticks 仍为零。借用的账本不随候选状态丢弃而回滚。

失败对象保存原因、完整调用账本、最后提交的 tick 数和已执行的比较路径。attempted 单位按 `init + ticks + 2*head + predicates` 计；completed 单位只作为诊断，不能用它给失败计算退款。一次失败调用可能在函数内部较早返回，不能把 attempted 解读为完成了与成功调用相同数量的浮点运算。

资格用三种清楚区分的情况检查账本：无效 depth/driver 在 wrapper 阶段拒绝，不进入 kernel；仅测试构建中在三次真实成功 tick 后注入外层错误；仅测试子模块直接损坏私有 encoder/state/head，观察真实错误返回的 attempted 与 completed 差别。后两种情况不能由公开模型构造器、活动借用或生产 fault 开关制造，也不声称合法模型自然会在第三步失败。

## 精确二进制合同

树使用新 magic `HCSNT400`，不重新解释旧模型格式。头长 184 字节，按顺序保存版本、feature tag、五项摘要、节点数和零保留字节；每个节点 24 字节。阈值是原 binary64 位字的 little-endian u64，边索引是 big-endian u32。叶节点未使用的边与阈值字段必须全零。最大树 928 字节；严格拒绝额外尾字节和非规范保留位。

probe 接收三个路径：原 output model、原 control model、新 tree artifact。请求另用 `HCSNB400`，固定 568 字节，只有版本、保留零、source digest、64 个 F64LE 观察像素和 F64LE 终端 uniform。请求不携带路线、比较数或目标。模型、control、树都需逐字编码回环相同。该格式专为本片新增，不改变旧 probe。

## 事先固定的资格矩阵

Rust 只执行名称过滤 `test(tree400_)` 的九项新测试；旧 356 项不重跑。测试覆盖七条完整路线的初始和最终 400 坐标与原静态路径对照、实际执行 spy、15 个坏树、五个错模型绑定、五个坏输入、四个坏 uniform、正负零与正负最小 subnormal 比较、输出头改变不能改变 root-only 决策、严格 binary decode，以及上述三项失败前缀检查。

新跨语言矩阵固定为两种 seed17 joint step240 模型，各八例，共 16 例。两模型使用同一个此前已保留的 synthetic case00，终端 uniform 沿用原 0.37 位字。树 0 至 6 分别选择 Emit、A、B、AA、AB、BA、BB，路径比较深度固定为 0、1、1、2、3、4、4。这些链使用 root13 常数与 `-0.0`、`-1.0`，覆盖等号和左右方向。树 7 使用真正输入相关的 root feature0 和 feature8，与 0 比较，在 A、BB、BA 三条叶路线中选择。该树的阈值在看到任何新结果后都不能调整。

准备器仅读整个旧 Prepared400 package 的不透明 SHA 身份，然后解压八个指定成员：旧 PAYLOAD、一个观察请求、两模型各三个 artifact。逐项核对固定模型/输入 SHA；不再重新审核或加载原 Adam 历史、训练 NPZ 或 517 个数据样本，也不执行模型。原训练来源已在此前资格中绑定，这里准确限定为复用原不可变 artifact。

NumPy 参考在导入之前核对 26 个旧源和三个旧 helper。新增组合器只复用原完整 QVI 算子：一次 `core.prepare`，一次 `q.initial_state`，从该状态构造 root15 并走树，然后对同一状态执行所选的 `q.step`，最后一次 `runtime.decode`。不能先算初态再调用会重新初始化的 `infer_static`。原物理和科学源码不改。

比较初始/最终各 400 坐标、root15、encoded5、八边界、42 logits、十类概率、64 连续像素、八事件计数和最大质量误差。固定缩放误差为 `abs(a-b)/max(1,abs(a),abs(b))`，容差 `1e-10`；离散路径、路线、身份、整数账本、uint8 与 sampled token 必须相同。native root 原字用于核对其自身路径 transcript；NumPy 的 root 原字可以有受固定数值容差约束的算术差异，但离散选择不能不同。保留每个 predicate 的阈值距离、两端 token CDF margin 和 CDF gap，不能借近 tie 放宽判据。这里不宣称所有输入逐位等价，也不提供每 tick 的原生状态 trace。

原生输出是 uint8 像素。比较器分别把原生和参考像素编码为真实 `L/8×8` PNG、解码验证、保存 token 文件；不称 Rust 已执行 PNG codec。没有新训练、调参、选择、数据集评价、原 56/72/1024 矩阵重跑。

## 首次运行与原件保全

完整源码和协议经根代理发布后，按唯一冻结版本执行 stdlib prepare。runtime agent 负责独立 native worktree 中九项 scoped tests、新 probe build、16 个请求；不得与硬件成本计时并行。新的 binary SHA、完整被测源和原始 build/test 日志必须保留。矩阵外层固定 180 秒、单子进程最多 30 秒；每个候选最多调用一次，异常和非零退出保留，不能自动重试。

比较器在每例 reference 前写 journal，先保存原 native JSON、请求和树。若 reference 抛错，保存最后成功的状态与完成调用计数；这不把失败的 kernel 算作成功。正常产出的完整数组、decision、PNG、token 在比较断言前写入。首个外层 wrapper 无条件保存 stdout/stderr、退出或超时、全部文件清单；后续封存包括失败前缀，而不是只保存成功摘要。

scoped fix 和 fmt 在首次测试之后进行，tested 与 final 两份字节及差异分开保存，按仓库约定不在格式化后重测。`SOURCE_MANIFEST` 始终绑定首次被测版本。将来 HEAD 发布格式化源码后，不能静默改旧 manifest 并称它已测；首次重放应使用本片不可变冻结 commit 或完整 source archive，再与已保留的原生完整 baseline 组合。最终维护字节若要用于新执行，需要新的源身份和正常门禁。

## HIA 的准确位置

本片实际 backend 是 Rust finite `<=`，HIA 实际调用为零。已有 `finite_le` ELF 的 ABI 接受两个 u64 F64 字，返回 0/1/拒绝2；它与本片 transcript 可以逐字对接，但尚未由此 owner 加载调用。后续桥接必须另冻可信 host 实现并校验原 ELF/ABI/返回码，不能把任意 callback 当作原证明，也不能称已证明整个 400 状态模型。

已有 route quote 的固定 critic 费用为四单位，只能对应树的零次或四次测试，不能静默用于一次、两次或三次节点费用。新实际计数已经消除了 caller-declared 的该项源码接口缺口；运行资格尚未执行，HIA artifact 消费和真实训练树端到端效用仍是另外的工作，不在本片宣布闭合。
