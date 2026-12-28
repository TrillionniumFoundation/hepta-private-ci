# 同一私有 cohort 的固定单位行连续坐标反传

状态：source-only。本文与本包 Rust 增量均未编译、未运行；不继承原 585、201、HIA 或任一正常门的执行结论。

## 1. 精确范围与来源

设计父是 41dd8b12a7ed197fad2129ec3e2c4d6d8472d2c1 内 NEXT_INCREMENT_CONTRACT.json。primal 父是 75b530a8b420984c642fe59d1308f83e58520e36：单一不可变来源、每原始行质量为一、原公开 Done/StillPending 分组、固定 post program、同一 EpisodeCohortV2 私有 completed valuation。数值父是 492e1c29068e214c251939afa4f0b7a6d05ea1d5 的 riccati_credit_bounds.rs 及含两个原测试的 riccati_credit_bounds_tests.rs。

本次仅返回冻结公开结构附近的平滑 Riccati 坐标导数的 outward Q32 区间。它不返回真实共同 θ 的完整导数，不提供 law/posterior/概率 Jacobian，不求任意加权 primal，不优化策略，不把离散 Q32 程序的取整导数当作模型梯度。

旧 profile 的观察前件全部继承：当前 tick 的 held preference、时长和 u 是该公共 history 下可测的量；该服务原子内部没有未建模的新公开信号、控制或运行费用，完成处才按原公共 Done key 揭示 mark、public next state 和 fee。声明字段本身不认证真实世界过滤或 law。当前源仍 synthetic=true、DENY_ALL。任何额外披露都需要另一个 profile，不能由本 pullback 忽略。

## 2. 同一 owner 与同一账户

公开入口只有 EpisodeCohortV2::continuous_coordinate_pullback(&mut self)。调用者不能传入 detached receipt、样本权重、任意 primal、counter 或新的预算。新的 credit progress 是原私有 State 的一个字段。

入口通过原 operation 闭包获得同一独占 WorkMeter 和原累计 work。它只读原 source、partitions、valuation；原 valuation 已完整成功且 receipt、source、assessment、policy、units、terminal assessor 与每行记录接合，才可开始数值反传。所有新的读取检查、分配、复制、算术和最终报告都按冻结费率预收，同原账户累计。未创建新的 EpisodeCounter、WorkControl 或 LocalWorkMeter。

在 source 尚不存在时，原 owner 拒绝并保持 credit 尚未开始。source 存在但 valuation 未完成时，credit 保留 started/first_error，仍拒绝。完成的 credit 不能再次运行；原成功 receipt 可作历史取证，原 owner 的后续拒绝不会撤销其历史，但也不允许继续采用一个已失败的 episode。

## 3. 原 primal 及连续链式法则

设 N 个原始单位行。age a 的存活集合大小 n_a>0，下一 tick 的 StillPending 大小 s_a，原顺序公开 Done 组为 b，各大小 n_b>0。原公共费用为 c_b，共同初始累计费用为 C0；terminal gross 为 g_i。每个原始行只属于一个最终 Done 组。

同一私有 primal 已计算：

- y_i = g_i − C0 − c_b，且 y_i∈[-4,0]。
- m_b = (Σ_{i∈b} y_i)/n_b，W_b = F(E_b,m_b)。
- μ_a = [s_a V_(a+1) + Σ_b n_b W_b]/n_a，V_a = F(E_a,μ_a)。
- root J=V_0；没有对每个 Done 分别再套一次当前等待 tick 的 F。

其中 F(E,m)=4Em/[4−(E−1)m]。令 D=4−(E−1)m：

A=∂F/∂m=16E/D²；
B=∂F/∂logE=4Em(4+m)/D²。

在 E≥1、m∈[-4,0] 下 A>0、B≤0。本增量直接读取每个原运输行中已经保留的 mean_interval、E_lo/E_hi 和原结果；不再调用 exp_bounds、flow_endpoint、terminal assessment 或 forward valuation。

反向种子 λ_0=1。按 age 0,1,… 原等待方向：

α_a=λ_a A_a，β_a=λ_a B_a；
λ_(a+1) += α_a s_a/n_a；
λ_b += α_a n_b/n_a。

只转移真实存在的原边；若某 tick 没有 Done 而 StillPending 比率为1，仍保留该运输与导数行，不压掉等待时钟。随后按原 Done program 顺序：

α_b=λ_b A_b，β_b=λ_b B_b；
τ_i=α_b/n_b，i∈b。

因此 dJ/dg_i=τ_i、dJ/dy_i=τ_i、dJ/d(C_i)=-τ_i；共享成本坐标为

dJ/dC0 = −Σ_i τ_i，
dJ/dc_b = −Σ_{i∈b} τ_i。

最后两个和严格按原 source row 顺序累积，重复出现的同一公开组回到同一个 accumulator。terminal cumulative-cost credit 与共享 C0/Done-fee credit 是同一链式法则的两种视图，不能在下游把它们同时作为独立项再加一遍。源码不会再次扣除任何费用。逐行 cumulative-cost credit 只是链式法则的诊断视图；它不授权把同一公开组的 fee 按 hidden row 分开改变。实际可行变动仍须维持该组的共同公开费用、公共分组和固定 program，或另行重建已改变的 primal/law。

## 4. 为什么区间反传包围原连续坐标导数

原 mean_interval 和 Q48 E 区间包围各未取整平滑节点的真实 m、E。492e helper 的 A、B 区间是这些输入盒上的 outward 包围；其 body 与两个原测试逐字不变。

对等待行从 root 种子开始归纳：incoming λ 为非负区间；局部乘积用原四角有符号 product；每条概率比直接以原整数 count/total 做 floor/ceil，绝不先转换为 ProbabilityQ32。于是转给下一 age 或 Done 的区间包围对应实数 adjoint。Done post 同理。terminal 使用精确单位比 1/n_b；成本负号交换并取反上下端；原行序的区间加法包围共享成本和。

区间相关性被放松只会增宽，不授权缩窄。若 helper 的既有诊断范围、checked 算术或任何 domain 门拒绝，整个当前 credit 失败，不 clamp、不返回伪梯度、不改旧 helper。整个路径归纳使用原公共 partition 与固定 program；不假定任意共享 θ 的 Bellman pasting。

这些是平滑 F 的坐标导数区间，包含原 primal 数值外包误差；不是把 mean rounding、exp 定点递推或 clip 的程序导数设成所需导数。未进入可微邻域的 active constraint、离散 clock、branch/selector 边界也不因此可微。

## 5. 单位与零时长

返回 interval 的 raw 值除以 2^32，得到对 real gross/net/cost 或 dimensionless real log(E) 的导数。units digest 原样绑定。

若下游改用 raw Q32 坐标 n，real y=n/2^32，必须再应用 dy/dn=2^-32；本返回 raw c 对 raw n 的真实导数为 c/2^64。原 exponent numerator u 的 real log(E)=u/2^38，故其 raw-tick 链式比例是2^-38。本次不自动组装 preference、时钟或模型参数梯度。

post duration=0 的原 E=1、forward 为恒等，但对连续 log(E) 的偏导 B 通常不为0；源码仍保留该导数。实际 admissible E≥1 边界只能作对应可行方向解释，不能据此修改离散 duration。

现有 MAX_CLOCK 为11；单次 post duration≤9。不得把“某推导条件下累计 duration≤9”误加为本来11的 source 门，也不能将单步 u≤54Q 当作所有等待加 post 的累计指数界。增量不改这些前件。

## 6. 保序、失败与 publication

原 primal age 数组是倒序。反传只以 iter().rev() 正向访问；每 age 的边按原 edges 次序访问，post 按原 done 数组，terminal 按原 source row 顺序。未排序、未合并、未重采样。

每个本地数值 attempt 先预收费，再保存原 arithmetic 和 incoming，随后每个实际返回的 A/B、mean、logE 依次留在 progress，最后 checkpoint，成功后才 complete=true。edge 和 terminal 同样先留输入，分别保留 contribution、after、fee sum、C0 sum，再 checkpoint。局部结果不依赖栈上临时 buffer 才能取回。

solve 在首个 fallible 工作前置 in_flight；normal Err 写 first_error，unwind 保持 poison。原 Episode OperationGuard 同时拒绝同账户并封闭句柄。失败时旧 valuation prefix 不删除，新 credit partial rows 不被成功 receipt 替代。最终 receipt 只在全部行完成、计数吻合与最终 checkpoint 成功后生成。

这不是 durable 文件协议；进程 abort、内存耗尽或主机丢失后的落盘责任仍属于未来宿主。本文只承诺存活 Rust owner 对正常错误及可 catch unwind 的保留行为。

## 7. 与未来代码组合的边界

新增五个生产子模块、三个测试子模块，薄改 cohort_event_source_v2.rs、cohort_episode_v2.rs 和 lib.rs。共享 helper 两文件不改原字；不改 graph credit 的任何算术、类型公开语义或已有 GraphProgress，不新增 Cargo/BUILD 依赖。

helper 文件在 cohort 私有词法作用域中用两条 type alias 对接原类型名；不创建图对象。若后继与492e/c609合并，物理 helper 两文件必须 exact-equal 去重，lib 只合并薄增量，不能用本包旧 lib 整文件覆盖当前生产父。

仍未闭合：正常 Rust gate、75b V2 与此增量的组合资格、真实 public-observation/source 认证、任意权重 primal/law 导数、全 θ 概率与 posterior/选择边界项、模型 VJP、owner采用及真实成本/时钟测量。测试源码里的本地 fixture 为建立同一私有 owner 会执行原 primal；这仅是未来测试设置，不是 production pullback 重算 forward，更没有在本轮执行。
