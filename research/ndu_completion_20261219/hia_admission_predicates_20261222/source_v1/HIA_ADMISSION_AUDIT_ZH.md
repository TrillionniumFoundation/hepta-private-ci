# HIA 有限准入算术：真实能力审阅与两个窄原语

## 1. 可交付结论

现有实现足以承载两个**单函数、无内存、无循环的 u64 算术候选**：固定 S7／三分支风险行，以及单个资源坐标守恒／预留门。本包交出真实 `hia-asm.v1` 源码、固定 ABI、40 条手列边界输入和完整来源。作者没有调用解析器、Core verifier、编译器、证明器、reference evaluator 或 native evaluator；全部新实际结果仍为空。

完整 JS 准入器的 128 位 magnitude 有理数、256 位临时乘积、gcd、任意行置信额求和以及 Delta／critic／actor 递推，**尚未成为已验证 HIA 实现**。不能从 opcode 名单或旧 native 通过，推出这些宽度与算法已受机器精化覆盖。

本次固定的正常分支是：

- Hepta main：`e8e4620c38ddad64a57a8fc54aed027fb85b82b7`；
- hepta-runtime main：`ffc085a6bd719bad530e5b6ff3f2c7d221597a01`。

SOURCE_BINDINGS 给全部原文件的完整返回字节、blob、SHA256、正常 ref／路径和限定阅读范围。这里的“当前”指这两个已读取的固定源码版本；没有观察或替换当前机器的实际安装。

## 2. 原实现逐项映射

| 需要的原语 | 已读取的真实实现 | 本包可以使用的范围／剩余缺项 |
|---|---|---|
| 定宽整数与常量 | S01/S02 的类型表及 const；S03 的 whole-Core 检查 | i/u8、16、32、64，isize/usize 为64；没有 u128/i128/bigint/rational 类型。本包仅 u64 与 bool。 |
| 整数加减乘与溢出 | S05: checked-add/sub/mul 的实际 x86 降低；S07: reference 语义 | producer 实现 checked 乘法，不代表独立证明器支持；本包只用 checked-add，且先限域，证明所有中间值小于2^36。 |
| 独立机器精化 | S08 的 OPERATIONS、LIMITS 与独立 Core 模型 | 当前 unsigned single-function profile 包含 checked-add/sub、比较、布尔与分支，但不含 int.mul.checked、div/rem 或 shift。上限1函数、16 blocks、64 ops、6 ABI words。两个候选分别落在此源码子集内；实际 proof 尚未运行。 |
| 除法、余数、gcd | S02/S05/S07 实现 div/rem checked；无 gcd opcode | 循环 Euclid 可另行编程，不能宣称已受当前 acyclic Safe Core 覆盖。此处用整数不等式消掉除法，不实现通用约分。 |
| 左移作为乘法 | S07: int.shl.checked 只查 shift count，随后 wrap | 不能把 checked 名称理解为数学乘法无溢出。本包没有移位。 |
| 比较／控制流 | S03 的 typed closed blocks；S04/R03 的真实 v1 grammar；S05 unsigned condition codes | 精确 compare.eq/le/ge/gt、bool.and、branch、ret；无隐式 cast、布尔真值猜测或 F64。 |
| 线性所有权 | S03/R04 逐 CFG capability transfer 与 ordinary-return 清理 | 保护 buffer/loan 的语言资源，不自动证明 PEN 余额、已付 mask、completion、时间或结构 atom 来源。 |
| 工作上限 | S07 每 invocation/op/terminator tick；S09 有限 acyclic 分析 | 本包给精确语义路径计数；native 本身没有这些 VM gas 门。原 Owner 仍需提供调用／时间／内存和失败收尾。语义计数不是 CPU 指令或物理费用。 |
| 完整行与零频分支 | 当前 scalar ABI 可以保留三个 count 槽；原 session/目录提供身份 | 三个槽必须固定为完整 a0/a1/a2，含零；HIA 不能仅凭三个数知道调用者是否隐去了第四分支。 |
| 条件风险缓冲 | 固定有理数资本可交叉乘为非负整数比较 | 只支持本包的 c=(-1/16,7/16,0)、总 TV 半径1/16、parent=0；一般 span／别的半径仍用原已冻精确核。 |
| Delta、critic、actor、alias 与 coverage | 原 finite-sampling JS 合同及其相邻层证明 | 本包不代替这些门，不用本地 status0 填 full_admission=true；仍需同值盒、全部动作、合法 lift、全结构支与固定根 law。 |

### 2.1 一个实际反证边界

已读取原正常 ref `e0631b0eb29d2a8204b97813246a7e563b748226` 下的 Q30 源与结果。原内核真的使用 `int.mul.checked`。其补充资格记录 28,672 次 native call、整数差0，同时明确 `native_refinement_proved=false`。原 REFINEMENT_EVIDENCE 的实际 outcome 为 `unsupported`，原因是：

`E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked`。

因此不能拿旧 Q30 数值通过为完整整数乘法精化背书。当前 S08 的名单仍有同一界限。[A01–A05]

旧 at_q52 实际 HIA_NATIVE 记录618次 FFI returned/verified、completed=true，证明的是该已绑定旧 selector 与当时调用；它没有执行新计数／风险／余额函数。[A06–A08] 历史 JSON 文件自身 SHA 与内嵌 artifact URI 的 SHA 分开记录；本审阅没有重新捕获那些旧 HIA artifact URI，也不以结构字段代替其原始字节。

### 2.2 语言、producer、checker、实际安装是四个不同层

R01/R02 的已编入 catalog 声明输入／输出 schema；R03/R04 是实际 parser／verifier 源；S05 是实际 direct lowering；S08 是独立有限 checker。S10 的 `selected_capabilities` 明确从本次服务选择的 profiles 和 bodies 产生可用集合，不能由 registry-wide 版本扩大它。

R07 自己将 author-source inventory 限定为“no native or production qualification”，并列出默认 full_cost pin 缺项。R05 在真实 package capture／operator selection 下才装入 checker。R08 按原 subject、worker/backend/catalog、stdin、argv 和完整 installation inventory 绑定实际 Worker。R09 是 example，含 placeholder 不能当 actual。

新候选未来只能走 Root 观察并已获准的原 HIA 工作流。若实际 selected producer 只接受另外的 selfhost-u8、v8 typed object 或 compile-only profile，本包不能凭 catalog 支持 v6 就强行执行，也不能自行改装 compiler／Owner。

## 3. 固定 S7 与条件风险行

### 3.1 ABI 与规范

`ndu_s7_risk_row(n:u64,n0:u64,n1:u64,n2:u64)->u64`。

依次执行以下门，返回第一个失败的普通整数码：

1. `0<n<=2^32-1` 且每个 `ni<=n`；否则1。
2. `n0+n1+n2=n`；否则2。
3. `n>=986`；否则3。
4. `2*n0>=14*n1+n`；否则4。
5. 四门都成立则0。

ABI 已固定三个位置，不丢弃零 count。若外部输入是负数、非整数、额外／缺少参数，必须在原 typed workload/FFI 层拒绝，不能先转换或截断成 u64 再称为通过。全部十进制 ABI word 在 FIXED_CASES 中以字符串保存；最大 u64 不经 JavaScript Number。

### 3.2 S7 的精确等价

本 profile 永久固定 `k=3,q=8,beta=1/16`，所以已冻 S7

`20*n*a^2 >= 7*(k+q)*b^2`

恰为 `20*n>=19712`。因 n 是整数，恰为 `n>=986`。985只是不满足这一保守充分式；本包没有声称它是所有统计方法的必要下限。profile 常数不作为可变参数偷偷传入。

若恰好有预声明四个完整条件行，每行置信额1/256，则 union 的总额为1/64；这是固定目录的常量关系。多调用一个新数据行、改变 k/q/beta、或重复选择不同 count 表，均须回到完整合同，不能继续沿用这个置信额。本源码没有独立识别 iid 或真正的 sampler。

### 3.3 风险缓冲与整数化

令经验概率 `qhat_i=ni/n`，结构资本

`c0=-1/16, c1=7/16, c2=0`，

其 span 为1/2。总条件 TV 半径为1/16，因此 buffer=1/32。这个总半径必须覆盖实际比较的同一条件 law；任何额外表示／belief TV 不能未知地填0。

经验资本与缓冲为

`qhat.c + 1/32 = (-2*n0+14*n1+n)/(32*n)`。

由于 n>0，要求它不超过 parent0，恰是第四门。当真实 p 满足 TV(p,qhat)<=1/16，有限集合上的 span-TV 界给

`p.c <= qhat.c + (max c-min c)*TV(p,qhat) <= 0`。

该推导对任何满足该 TV 界的 p 成立，无需失败独立性；但 `status=0` 本身不证明该 TV 事件、完整条件样本假设或 c 的实际资源／风险语义。资本可为相对量，不能把这个负资本列误称为已验证的两输出错误概率。

### 3.4 所有 u64 输入的有界返回

进入任何 add 前，n 和各 ni 都已限域。归一化的两个和不超过3*(2^32-1)<2^34。风险侧最大中间量不超过15*(2^32-1)<2^36，左侧不超过2*(2^32-1)。所有算术用 checked-add；没有 wrap、除法、乘法、移位、exp 或 log。

于是对任意四个合法 ABI u64 word，域外值先普通返回1，域内每次 add 不溢出；按上述顺序得到规范返回。这个是源码数学证明；最终 Core 与 ELF 对应仍须原独立 checker 和固定调用来验证。

## 4. 逐坐标资源门与 protected-state 接口

`ndu_budget_coordinate(limit,used,held,remaining,cost,reserve)->u64`，六参数均 u64。

- 任一参数大于2^32-1：返回1。
- `used+held+remaining != limit`：返回2。
- `cost+reserve > remaining`：返回3。
- 否则返回0。

三项守恒和小于2^34，二项 need 小于2^33；因此所有合法域 add 不溢出。零余额／零 need 作为算术输入可以通过，但不授权真实 decoder 免费工作；真实 cost/reserve 必须来自原执行合同。

这里的 held、remaining 必须是**同一 owner、同一 snapshot、同一坐标**的实际值。所有15坐标要分别检查；每个结构上可能的 atom 都要检查，包括经验 count=0 的 atom。若每行3 atom、固定4行、每个atom15坐标，最多180次逐坐标调用加4次风险行调用，共184次。这个数量只是一个固定目录的 caller 上界，不是自动遍历实现或新的执行框架。

本组件不写余额、不释放 held、不授予 session token。调用前后由现有 Owner 在自己的互斥／序列化边界内完成：

1. 绑定模型／encoder／decoder／utility epoch 与完整 row/action/atom 身份。
2. 逐字保持剩余预算向量、used/held、paid-output mask、completion、Ready/Emitted/Failed 状态、精确时钟／deadline 以及合法菜单。
3. 确认输入 row 对应该 snapshot；金额单位、固定 profile 与资本列无混用。
4. 对全部结构 atom 和坐标完成门；任一 reject/unsupported/未知来源不转为允许执行。
5. 在执行前完成原 reservation，再调用原真实 step／paid Emit；在原操作发生处记费，保存错误／未决前缀。不得在检查后私自换 state，也不得把 post-Emit 恢复为免费 Ready。

如果并发修改可在检查和执行之间发生，只有这些纯函数不足以保护状态；须使用原 Owner 的原子准入／预约机制。这是一个明确接点条件，不是由 HIA 标量相等检查自动得到的权限。

## 5. 固定工作与40边界表

两个文件都是 Core v6 / asm v1，各自独立一个 module／一个 exported function，以保持1函数的原 Safe Core profile。没有 imports、call 指令、循环、buffer、动态 allocation 或 cleanup 分支。

| 项目 | 风险行 | 资源坐标 |
|---|---:|---:|
| ABI u64 参数 | 4 | 6 |
| blocks | 9 | 7 |
| 静态 ops | 29 | 21 |
| 静态 checked-add | 9 | 3 |
| 最长运行 op 数 | 25 | 18 |
| 最长经过 block／terminator 数 | 5 | 4 |
| 原 reference VM 最长 ticks（含一次 invoke） | 31 | 23 |

FIXED_CASES 保存24行风险边界与16行资源边界。预期40次普通 return、10个status0、30个指定拒绝；0 native trap。原 reference VM 若按 S07 对这些输入逐次调用，预期总872ticks（风险558、资源314）；这是手列路径数，不是实测 native 指令或时间。

表包含 n985/986、零频分支、风险相等／相邻两侧、归一化错误、2^32−1、2^32以及原字 u64最大值。资源例包含 held 守恒、Emit reserve 等号／差1和每一个域参数的超界。没有生成随机样本，没有运行此前11例或任何模型。

native 对 checked failure 的语义是进程 abort，通常不保留细分 trap code；这两个源码通过完整域保护在数学上不触发它。若真实运行仍发生 trap、加载失败、调用未返回、超预算或 Owner 未闭合，整项资格必须失败，保留已完成返回，不把它当普通 status 非零或自动重试。

## 6. 后续原工作流的最小验收

源码已经具体，不需要另写模拟器。Root 后续须绑定当前实际 manifest/grammar/selected producer/validation profile，再分别对这两件原字 source 做原 `hia_candidate` 与 Core admission。R01 的 schema 已明确区分 core、native_artifact、lowering_refinement；不得用 Core admission 代替 final ELF proof。

每件只允许一个固定 candidate 和一次 emit；保存实际 canonical Core、object、final ELF、build receipt。使用实际 profile 允许的独立 supplied-byte refinement；出现 unsupported 保留原因并停止该 proof 路，不称普遍证明。固定40表的 reference/native运行使用原已接受的工作流／Owner，不能另造 evaluator 或隐藏 compiler 重试。

在 source-only 阶段，以下均未发生：HIA import/admission、编译、SMT、ELF生成、加载、reference/native调用、采样、模型、H、host、ref写入。源码可落入已读 checker 的操作／形状名单，不等于该实际模块已经通过 checker。

## 7. 仍需哪一步才能接受完整 NDU 训练

完整准入结果还必须消费已冻 adjacent-layer 合同中的：完整 action coverage 与合法 lift、protected-state 原值、全盒 operator defect、alias下界／表示上界、每层 Lipschitz／monotonicity、terminal误差、critic residual/gap、严格gain、逐风险资本与固定根 law。两个函数只提供其中可精确落地的局部算术，不为未知项提供0或true。

下一项最窄工程工作，是在原 caller 里按同一完整目录绑定这两个数值结果与原 JS 其余门，而不是把整份 JS BigInt 算法重命名为 HIA。若确需全128有理算术，应另交有界 limb representation、carry/borrow、乘积／除法／gcd、溢出拒绝和独立机器语义范围；当前作者没有完成或声称这部分。

来源引用 [Sxx/Rxx/Axx] 均在 SOURCE_BINDINGS.json 中给出固定正常 ref／blob／路径与完整SHA；审阅仅涉及所列真实实现和历史实际，不涉及密码分析。
