# Native finite-law VJP → 已有 recursive NDU：最小研究接线

状态：source-only 候选。没有编译新 binary，没有运行 native 命令、Python 数值模块、模型、银行、资格或训练。原 409 的 10 项导数测试及原 25 项不重复。生产 RunStart、admission、Q24 消费者和权限完全未改。

## 1. 实际缺口与改动位置

原 Python 路径是 `ntrain_proposals.run → natural400_objective.evaluate_proposal/cotangents → HcsnWeightedAdapter → ndu_weighted_driver`，然后 `natural400_adjoint.proposal_pullback`、17 块梯度展开和四 batch 风险敏感 pooling。原 driver 自己闭式计算两点 mean/z/child/p 导数；409 原生有限-law 的构造、Cholesky、VJP 没有从这条路径被调用。

本候选增加一个有界 Rust 数值 binary 和 Python 客户端、一个 native adapter；三个研究副本的差分只涉及显式 admission、context binding、目标限定、模块 import 和 upstream cotangent 保存。没有另一套 cubic 求根器、动作调度器或 RunStart。原 `legacy/` 全部按既有 packet 原字保存，真实默认 import 仍是原模块。

| 原实际接口 | 新研究入口所作的事 | 未改变的部分 |
|---|---|---|
| 完整 400 状态 → boundary8 偏好输入 | 复用原 adapter._snapshot 和原 affine/sigmoid map | 原 q.State 准入、rho/cubic/A 的固定映射 |
| 条件两支、真实 kernel p | 发出原 q/p/x/y 全部 F64 字，调用 409 原生 finite-law constructor | 不把两原子当等权样本；不使用 action π 充当 p |
| mean/z → 隐式值 | 使用 native 返回的实际 ν 与 Z 调用原 driver._solve_cubic | 原 tanh²、rho/cubic、固定偏好与 18P 外扣位置 |
| 隐式反向 | 同一个 native factor，一次 mean_utility + Z 联合 VJP | 不再叠加旧闭式 children/p 导数 |
| child/p/state cotangent | 原 objective 的 credit、kernel pullback 与 full400 adjoint | 20 条边、唯一 initial_pullback、held sum 及输入链 |
| 四个 N2 batch | 原同 η=4 的 proposal-root tilt，仅换导入的 objective 类型 | 每 batch 内两行 tilt 已包含，不多乘一次 |
| 当前 CE restoration | 不提供 native external_ce 反向入口 | 原 external_ce 完整物理路径分支保持原代码 |

`external_ce` 的反向本来不调用 C0。本片不能声称解决其恢复瓶颈。无扰动 external CE 数值仍可作为同一个 native Objective 中的独立硬风险诊断；请求其 native 反向会明确拒绝，调用方必须使用原 CE 路径。

## 2. 实数链与新的 F64 profile

令原 kernel 字为 p，q 的字由 1.0-p 产生，二者正且 p∈[1/16,15/16]。请求的 raw weights 是 (q,p)，increment 字是

- x_minus = -sqrt(p/q)；
- x_plus = sqrt(q/p)；
- utility 是两个已经包含子树费用的 continuation 值。

原生模块自己进行最大质量缩放、population 中心化、C/B 计算和 Z=B C^{-1}；不伪造 ConditionalMoments，也不强制 C=1。理想实数、精确归一化两点律下，μ=0、C=1、Z=sqrt(p_normalized q_normalized)(y_plus-y_minus)。实际 F64 的 C、B、ν、Z、归一化诊断及 digest 全部保留；不声称与原 Step.mean/z 的运算次序或原字相同。

新 profile 使用 `Increment`、1,000,000 微秒的**模型参考 h=1**。这不是 16 个 QVI tick 的物理 dt，也不是真实 wall time。原 actor 的 clock 特征不改变。RatePerSecond 的一般接口仍在 409；本片不另测、不自动换单位。

设原固定 map 产生 rho,kappa,A，令
`(1+rho) u + kappa u^3 = ν - A tanh(Z)^2`，
`D=1+rho+3 kappa u^2`，`gZ=-2 A tanh(Z) sech²(Z)`。
给上游 b，只向同一 native linearization 发送
`barν=b/D`、`barZ=b*gZ/D`；其余 mean_increment/C/rawB seed 为零。
原 coefficient 局部 seed 仍为
`b*(-u/D,-u³/D,-tanh²(Z)/D)`，
经过原固定 sigmoid/WEIGHT 回传到 boundary8；其他 392 局部状态坐标为零，后续真实 child carry 仍会加到全部 400 坐标。

native raw-weight bars 和 increment bars 的 p 链为
`barp=barw_plus-barw_minus+barx_minus*x_minus' + barx_plus*x_plus'`。
本实现保留完整
`slope=(1/p+1/q)/2`，
`x_minus'=x_minus*slope`、
`x_plus'=-x_plus*slope`；
不在有限词合同中无条件以 1/(2pq) 替代，因为精确实数解释下 q_word+p_word 不必严格等于 1。这里是 ordinary-real map 的数值导数近似，不是 IEEE round/sqrt 指令的导数。

current fee 继续在反解之后扣一次，cotangent 是 -b。子值已扣过的 emit/更深 refine 不再扣。root init/setup/copy 与 actor/kernel 的路由导数由原 objective 负责，各传一次。

## 3. 共同域、数值拒绝与身份

复用原 ContinuationBox[-.35,1] 和 exact Fraction 的 2*A*width<1 准入。理想归一化两点律上该门支持正 child 导数；本片不把这个门冒充 F64 outward 证明。反向收到的实际 child bars 必须具有与非零 b 相同的符号；零 b 要求零 child bar，非有限值拒绝。原 cubic 残差门 32*epsilon*(1+|rhs|) 不变。

原生 profile 限 d=u=1、increment eigenvalue 下界 .5、condition≤2、|sample|≤4、|Z|≤2、线性残差≤1e-12，方向/输出上界 1e6。这只是内部两点专用域；端点退化或 d>1 不被本桥接准入。两个原子无法提供一般 d>1 满秩协方差。

每 scalar 绑定真实 tree/owner/input/node/kernel/path/action/row、400 个状态字、features、children、原概率及 increment 字、fee、native binary/build 身份。native request 是 source digest；返回的 law/estimate/receipt digest 和 session handle 共同绑定同一个私有 factor。Python pullback 只接受本 adapter 实际签发并仍在进程中的同一 NativeScalarStep 对象。digest 与 type 检查是研究记录身份，不是生产不可伪造证书或 learned-law 校准证明。

## 4. 训练与输入边界

`NativeRecursiveScope` 要求已经激活的原 `nobj_support.Patch`，只增加新 objective/native adapter 的请求返回捕获，不重复绑定已有物理算子。它不读取 bank，不取 eval，不恢复 owner，不选择训练 phase，不提交参数。入口可计算已保存 hard scores 的新-profile actual Objective，也可消费已有 Gaussian pairs，或显式运行原 168 pairs/336 次 ±compose 的一个 recursive proposal。后者仍须另有执行协议授权。

原 4×N2 proposal 在每 batch 内先产生完整 cotangent，之后以同一个 proposal 的外层 η=4 tilt 合并 17 块参数；不能拿 actual-hard root 的 tilt 配 proposal bars。新的 proposal 返回保留每 batch 的 embedding/missing bars，并各乘外层 tilt 后按原 8 行顺序连接。foundation encoder 不更新；missing bar 也不是授权修改二值可见性 mask。

natural400 的输入是四模态已有 embedding 经 4×4 stem/5 个融合坐标送入 initial state。full400 是 8 cells×(boundary1+active40+age8+escape1)，不是 400 个神经元。当前输入桥/冻结 foundation forwards 不构成 foundation end-to-end 训练。

硬 codec 仍有 argmax/round。Gaussian 头提案经过有限样本 nonlinear C0/CE 后是有偏 plug-in，既不是硬目标导数，也不是固定 epsilon 下硬样本标量的精确导数。后续任何实际训练必须用同一个新 numeric profile 的 actual-hard NDU 对候选与 incumbent 作一致比较，同时保留原 external CE/B 门与同 θ static；旧动态 NDU 字不能无声明地作为新 profile 的同字参照。

## 5. 边界与后续唯一必要验证

本包没有改变冻结默认训练、旧 external_ce、参数/数据/费用、actor floor、可见 kernel、生产 gate 或 RunStart。所有 native return 保留 DENY_ALL。不得以此声称 HIA 认证、一般 ConditionalZHead、全网/共享神经策略全局最优或自然样本外收益。

源码审阅后，必要验证应限于新数值 transport 与真实已保存 C0 输入/continuation 的有限结合，以及实际保留图的 cotangent 接线。不要重跑旧 25/10 项，不增加新玩具模型。当前没有声明新资格通过、没有运行计划中的 native subprocess。
