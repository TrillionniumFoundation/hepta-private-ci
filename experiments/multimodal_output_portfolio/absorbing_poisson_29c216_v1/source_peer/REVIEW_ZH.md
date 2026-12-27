# 吸收 Poisson adapter v1：独立源码与数学接线审阅

## 结论和审阅层级

审阅对象是 `runtime_hia_saturated_jump_adapter_v1` 的冻结清单
`c95a7fda58a93b1e8803b8362e1110ae8283f5b63708849d643bc8fcfd69ece4`。
在本报告逐项列出的源码范围内，未发现阻止其**两行保存开发值、单个 Stop-gross
锚点处局部 Hamiltonian 分析**的确定数学或接口阻断。这个结论是源审阅，
不是两个案例已通过，也不是全时域控制器已实现。

本次没有导入候选模块、调用输入准入函数、解码原数值、计算 risk/QP/ODE，
没有模型、native、codec、新目标、远端 H 或 Git 操作。源/输入文件的 SHA
校验只处理字节身份；B2 输入正文未在本审阅中重新解析为数值。旧严格 risk、
QP 与 exp 源以既有证明及字节继承为基础；本次重新全文检查 risk 和 QP 接口，
不把 AST 或哈希核同当成重新数学资格。

当前实现明确返回 `finite_horizon_ODE_solution=None`、`feedback_policy=None`。
共同**任意策略**盒、固定步长积分、在线事件执行、累计资源状态没有由这个包
闭合。它们是下一层真实缺口，文稿和返回标志已经如实保留。

## 1. 来源、端点与信息边界

`jump_input.admit` 先要求完整 B2 原 JSON 的 1,311,551 字节及
`1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`，再核
原 B2 source/executor/commit、`study.shared`、P18_08/P31_06、ordinal 2/3、
两个 row/packet、同旧 base23/kernel/shared actuator/critic 身份。

固定选择每行 static15 和按 `(modality, sign)` 排列的八个 paid 端点；原24项
完整输出键集也核对。每个选择项的四个 payload 描述、Frame/output、完整返回
receipt 与旧 generation metadata 关联；exact joint 重新以四项已保存质量的
`sum(q)/8+min(q)/2` 作算术一致性门。它没有搜索其他 static mask。

这些门验证新解析器消费的是指定旧返回。旧 `durable:true` 与 payload SHA
描述本身不能重新证明旧完整 journal 或192份 payload 的真实读回。源码、
`INPUT_BINDING.json` 和主稿都把上游实际 normal/归档/typed 准入留给已有原件与
root；本报告不扩大这一证据层。已有目标监督已曝光，两个输入是 development，
不能变成 N7、未曝光测试或在线免费 payoff oracle。

原 `native_primal.input_words` 的两个质量词按手工 IEEE binary64 规则转为精确
Fraction，再除以**精确 raw 总质量**。另外三个 rho/kappa/A 由公开 JSON float
重新编码为 binary64；它们被明确标为 public projection，不冒充本次重读原
typed capture。四个动作必须来自同一保存 root400 和同一组系数。

## 2. 费用坐标逐路径闭合

源码形成

\[
C=\mathrm{static}_{15}+\mathrm{critic},\quad
e_m=\mathrm{dynamic}+\mathrm{current}_m+\mathrm{terminal}_m
       -\mathrm{static}_{15},\qquad Y_{ms}=G^{gross}_{ms}-e_m.
\]

故 `Y-C` 正好等于旧保存 paid 外部净值；未跳 Stop 的 `Gstop-C` 也与原第0项
净值相同。`jump_model.build` 对完整九项做等式门，fee identity 和完整 fee record
另在 `jump_input` 校验。没有只比约化小数或只比单项费用。

原 `mm4_fees.py` 的完整公式进一步给出（PRICE=P，emit=e，refine=r，原 common=B）

\[
\mathrm{static}_{15}=10P+e+B,\quad
\mathrm{dynamic}=11P+B,\quad
\mathrm{terminal}_m=e+P,\quad\mathrm{current}_m=r,
\]

所以当前固定价格下 `e_m=r+2P`。这是源级代数恒等式，不是本次执行所得数据。
两个 context 的 B 可不同；不能把同一 fee policy 写成每行 fee 数额完全相同。

新二次强度成本 `sum(r_m^2)/2` 是单独新增的规范 utility-rate cost，不是旧硬件
tariff，也没有再次扣除每事件原费用。`-rho*u-kappa*u^3` 在新内部 u 坐标作用，
公共 C 在新求解后外扣。路径现金相等不证明与旧非线性 C0 各层收费等价。
若另用净值 w=u-C，耗散必须写 `-rho*(w+C)-kappa*(w+C)^3`；不能只把数据减 C
却继续声称使用同一个净值方程。

## 3. 一跳 law 到 a/v 的接线

每模态的旧 raw 质量严格归一为 `(w-,w+)`，每一项正且两项和为1。对
`u_anchor=Gstop_gross`，源码逐项构造

\[
\Delta_{ms}=Y_{ms}-u,\quad
a_m=\sum_s w_{ms}\Delta_{ms},\quad
v_m=\sum_s w_{ms}\Delta_{ms}^2.
\]

这是补偿 Poisson 跳鞅的非中心二阶矩率所需的 v，不是条件方差。完整 moment
块先写 retainer 再检验；还保存 `v- a^2` 并核非负。符号端点、对应输出/Frame
与四模态质量没有与其他行混用。

这一步新定义独立 Poisson 机会时钟和首次事件吸收。原 scalar native 的 x±
没有被用作400维 Brownian 坐标，原16 tick 没有被当作新机会时间。该模型能复用
旧真实离散端点，但不是旧 C0、旧 QVI、Brownian profile 或已经上线的时钟。

## 4. 共同盒、单调性与尚未接入的时间层

实现逐项返回并检查 `0<=e_m<=1/4`、全部 Y/终端在 `I=[-1/4,1]`、固定非负
rho/kappa/A、同根系数一致，以及 `2A*(5/4)<=1`。旧 whole-box 诊断未被偷换
成这些新门。

对固定可行 r 和全部 u,Y 在共同盒中，令 S=Σr E[(Y-u)^2]，则

\[
\partial_{Y_{ms}}h_r=r_mw_{ms}[1+2(Y_{ms}-u)g'(S)]\ge0,
\quad \partial_u h_r=-\sum_{ms}\partial_{Y_{ms}}h_r-\rho-3\kappa u^2\le-\rho.
\]

取控制最大值仍保留该衰减比较；不需要假设最优选择器可微或唯一。含0的控制集
给最优 H 在 I 两端指向盒内。**固定非优策略**在下端可能因二次强度费用离开
I，因此 I 不能自动用于反馈损失比较。adapter 主稿已明确这一点。

当前函数只在一个锚点返回 local bounds。没有为任意后续 u 重建 a(u)/v(u)，
没有共同策略盒、时间网格、局部截断余项或 chosen-policy 历史。故不能直接将
这个局部 gap 乘 T 后称整条策略的真实 regret。旧
`ndu_absorbing_poisson_theory_v1` 给出的条件性纯组合公式仍需这些实际输入。
`r=0` 只是仍受耗散的等待，不是立即 Emit；Stop 要独立加入控制定义。

## 5. 原资源计数与强度约束

原 `fixed_limits(k)` 精确等于 prefix+controller+finish+四分支的逐轴最大值。
所以此固定 k=4 接口的剩余额就是该逐轴最大值。对每个模态和每个轴，原单个
branch 工作量不大于剩余额；剩余额为0的轴，各 branch 也为0。每分支共同的
actor/kernel/q_step 等轴达到该最大值，因此本固定来源可从源码推出各有效
`k_m=1`、cap=1。adapter 仍保留通用 zero-axis 拒绝/禁用路径。

于是 `Σ k_m r_m<=1` 确实推出每个轴的 `Σ work_lm r_m<=remaining_l`。它只约束
新机会时间的**强度**。单事件成本可行性来自上一段的独立原路径公式，而不是
由“小概率发生超预算事件”来满足期望约束。该区别在当前固定来源已闭合。

多次事件以后，原剩余额不能重复使用；每个真正可能发生的 mark 都必须先通过
整数资源余额门，然后在跳转时扣除。若要每时间资源消耗，还需连续预算状态或
有误差界的离散化，不能把现在的强度约束误称全路径累计预算保证。

## 6. 旧 risk/QP 的局部全局界

三个原数学源字节不变：risk_bounds、allocator、kl_portfolio_once。固定原门为
QP输入256 bit，risk能量[0,1024]、A∈[0,1]、192-bit sqrt/strict exp；正能量
sqrt 下端为0时拒绝，不提高精度。代码没有调用旧 KL optimizer。

a/v 的24-bit dyadic 代表值只是 QP 接口值，exact 原值仍保留。完整

\[
E=\sum_m\bar r_m(|a_m-\bar a_m|+A|v_m-\bar v_m|)
\]

是整个可行控制集上的 Hamiltonian 代表误差。`rate_solve` 用正能量33点、零能量
1点，不自适应。每个 q 先取严格 g/g'，再调用原 QP，并在返回的真实候选能量处
另求 g，形成可行 lower。QP dual、KKT、容量、实际能量和返回原件分别保留。

上界取固定网格 Taylor 余项、相邻 cell 单调上界、去掉负风险与容量的二次上界
的交集；exact 输入再使用 E 和原 exact a 的独立二次界。推荐非零候选必须有
`best_lower>E`；否则推荐零并如实保留 gap。rho/kappa 常数在最后只加一次。
这一来源与 witness 对应成立，未将 tangent 值当作原非线性可行收益。

## 7. 运行/返回边界的有限源码检查

本次完整阅读六个新增运行模块及引用接口，检查 runner 的包路径、先验资源门、
source-before/after、逐调用 request/return、typed readback、ZIP 和最终 receipt
成功条件。runner 插入 source/vendor，原预算模块的 bare imports 与调用图相符。
normal 成功仍要外部实际核验，不靠内部 `passed_before_archive` 单项。

两行成功路径的 named boundary 上界为594，risk132、QP66、sqrt130、exp260；
实际解析/中间 Fraction 指令不是这些 named boundary 的同义词。全成功普通
checks 为16，其他中间记录另计。零能量分支不补虚假 exp。资源上限和输出上限
是实际硬门，不是当前已测耗用或完成保证。

本报告没有替 root 重新审全部上游原归档，没有确认运行 host，也没有赋予任何
科学 START 权限。若原输入 SHA、上游实际准入、域门、资源门或完整返回封存
失败，必须保留失败；不能改盒/价格/网格/样本后继续同一资格身份。

## 8. 交接结论

可接受的当前范围：在指定旧保存来源和实际准入门成立时，运行这两个固定开发
锚点的新 Poisson 局部数学分析。没有发现必须修改 c95a7fda 冻结源的确定问题。
待运行的各门仍然是待运行，独审没有填写任何候选结果。

下一层推广的状态、费用坐标、合作型 Bellman 系统及误差接口见本目录
`MULTIJUMP_EXTENSION_ZH.md`；它是另一个模型合同，不把本次单跳局部包追认为
已具备多次实际生成、最优停止或生产控制。
