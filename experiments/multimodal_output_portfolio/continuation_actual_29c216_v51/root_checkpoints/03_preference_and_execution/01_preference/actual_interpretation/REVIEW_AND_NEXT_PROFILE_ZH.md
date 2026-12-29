# ψ 两切实际解释与固定外生偏好的后继建议

## 结论

这次已完成的 J-priority 保存表实验，把严格保存词参照中的正 J 增量清楚分离了：在指定切换顺序下，偏好系数赋值项 P1 解释约 **99.9325997483646884%**；固定基线偏好后，其余控制和硬表变化的合计增量仍严格为正，但只有 **1.3672242119703048×10⁻⁸**。这支持开展一个明确的新“固定外生评价偏好”对照臂。

它没有证明当前模型存在保持外部结果不变的可达作弊方向，也没有证明用户的偏好应该固定。四个 H 均不经过 ψ/C0，纯偏好替换对它们的实数贡献严格为零；原 J-priority 图像质量下降仍然存在，旧四质量门下的 HOLD 不变。原 producer、既有接受规则和当前迭代臂均不修改。

本报告只读取已保存结果、完整 normal 与冻结源码。执行的本地检查仅是元数据核对、已保存有理端点的符号检查和向外舍入显示；没有重新调用 evaluator、consumer、reader、exp/log/cubic、模型、native、codec、target 或候选，H 与 Git refs 均为 0。

## 1. 实际执行证据及它的边界

共同持久根为 `/workspace/library-files/hepta_private_ci_29c21622_work/`。

| 证据 | 已核事实 |
|---|---|
| `root_preference_two_cut_execution_v1/ACTUAL_*` 原 normal | producer `1a2bf581f77-49c7-ed6d`，成功 exit0/full/durable；stdout986字节逐字等于原 receipt，stderr0 |
| `terminal_decoded/RESULT.json` | 32528 B，SHA `8d476bfed579555d92613af612b092b5f85ade22f803e42e9a20f7bb82a001bc` |
| `terminal_decoded/RECEIPT.json` | 986 B，SHA `021e19d19ed324c7002928ab1b676f4dab8bffd69d9f22655de9531a536dc2d0`；passed=true、error=null、preservation_errors=[] |
| `terminal_decoded/PROCESS.json` | work156.570268331s，user4.357266s、system0.190128s；两次 evaluator 完成，无 work_expired/closing error |
| `SAVED_*` 原 normal | saved reader `1a2bf61dccc-49c7-ef05`，成功 exit0/full/durable；stdout984字节逐字等于 `SAVED_RESULT.original.json`，stderr0 |
| `SAVED_RESULT.original.json` | 984 B，SHA `e4d5f0fed08cb89ab816edc3bc7efd207e8f140168208989de46cec16bbef6a2`；310成员全CRC/EOF/SHA，两个136记录序列，原request/return ACK关系通过 |
| 被读归档 | 4015935 B，SHA `dd2d04628373c8b9142ceb2af97d00dac4229929f9cf5c4a0c26d4534a4becf4` |
| 冻结 source MF | `runtime_hia/state_preference_two_cut_outer_v1/SOURCE_MANIFEST.json`：`8826d74d632c047107f61909e1ca0b78a9c287e5fed0712a2a5dead893918673`；59 payload 全原字复核 |

实际新增了两个严格值评价，各保存136记录、报告288027项算术操作；没有重新评价旧三个角，也没有新增生成/codec/target/native调用。独立 saved-only 进程读取全部310成员，并重核保存有理分解一次，新增 strict evaluator 调用为0。

这一区分需要保留：saved reader 核的是完整原字、顺序、ACK、输入/result 与保存分解的连接。它没有独立重算每项288027基础算术，也没有重新证明完整神经网络或 codec 的 IEEE 误差。本报告没有再次打开远端4 MB归档，全文读到并核对了该完整读回的真实 normal/result；不得把这个范围写成第三次独立全档审计。

本轮177项本地检查及全部读取 pin 在 `SAVED_FACTS.json`；整数/Fraction 只用于已保存分数的比较、相除和十进制呈现，代码在 `CHECK_SAVED_FACTS.py`。`RATIONAL_DISPLAY.json` 保存向外舍入界，未将普通浮点近似当严格界。

## 2. 五个值表达的具体问题

沿原方法记

\[
K(r,u,\nu),\qquad \nu=(a,\kappa,A)_{i,m},\quad a=\operatorname{RN64}(1+\rho_{word}).
\]

r 是保存的 policy/context/event log、C0 raw q/p 与增量、原拓扑和费用；u 是18叶的五列硬值表。ν 是八个 C0 位置的偏好系数。所有输入词按冻结规范解释为精确实数数据；a 的 RN64 来源规则保留。J 使用原 raw-log CE，H 使用原 normalized gross CE；没有将两种目标混用。

三个旧角与两个实际新增切口为：

\[
\begin{aligned}
v_0&=K(r_0,u_0,\nu_0), &v_h&=K(r_1,u_0,\nu_1), &v_1&=K(r_1,u_1,\nu_1),\\
w_h&=K(r_1,u_0,\nu_0), &w_1&=K(r_1,u_1,\nu_0).
\end{aligned}
\]

新两输入完整保留 trial 的非偏好数值控制；wh另换入完整旧硬表，w1保留新硬表。八个事件只将ρ/κ/A三个词赋成对应 baseline 词，另建 source/mapping/family 身份。它们是已授权保存表干预量，不是新真实模型输出，不伪造旧 native 返回。

原 literal 数据严格固定为 baseline12530 B/SHA `b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0` 与 trial12511 B/SHA `03789da4495c570ea67c4b0c1db5e1b33a8ba4c65b0e2e6cfc73e4292e4831d7`。cohort、packet顺序、context词及全部费用数值相同；费用来源标签有差异，原件保留，不能要求两个来源元数据对象整体相等。

## 3. 实际 J 分解

定义

\[
P_0=v_h-w_h,\quad P_1=v_1-w_1,\quad A_0=w_1-w_h,\quad D_0=w_h-v_0.
\]

精确实数恒等式为

\[
v_1-v_0=D_0+A_0+P_1,\qquad
I=P_1-P_0=(v_1-v_h)-A_0.
\]

下表是保存有理区间向外舍入到24位小数的界，未重新评价目标：

| 项 | 严格下界 | 严格上界 | 所指切换 |
|---|---:|---:|---|
| ΔJ | 0.000020285149963060439164 | 0.000020285149963060439165 | 实际保存端点的总差 |
| P0 | 0.000020271477502368042899 | 0.000020271477502368042900 | 旧硬表下，仅赋值偏好 |
| P1 | 0.000020271477720940736115 | 0.000020271477720940736116 | 新硬表下，仅赋值偏好 |
| A0 | 0.000000010699541363619941 | 0.000000010699541363619942 | 基线偏好下，更换硬表 |
| D0 | 0.000000002972700756083107 | 0.000000002972700756083108 | 旧硬表/基线偏好下，其余控制改变 |
| I | 0.000000000000218572693215 | 0.000000000000218572693216 | 硬表与偏好赋值的顺序交互 |

所有六项都严格为正。直接用w1−v0所得的固定基线偏好净差在
`[0.000000013672242119703048, 0.000000013672242119703049]`。
P1/ΔJ 的百分比严格落在
`[99.932599748364688425%, 99.932599748364688426%]`。

这些结果支持“本次有限端点 J 增量在该切口顺序下主要来自偏好系数赋值”。它们不支持“条件梯度中99.93%来自ψ”——有限差贡献不是局部梯度贡献；也不支持所有 W、所有输入、FULL94、当前迭代起点或 NDU-only 端点的相同比例。D0−原条件线性预测也不能称纯固定偏好曲率余项，因为原预测本就含偏好链。

raw CE 的 log-mass 项依然存在。纯ν切口保持全部 log词与费用固定，因此P0/P1没有把概率总质量变化算进偏好赋值；D0仍包含原定义下的 law/mass 等控制影响。不能据本分解把原 raw J 改成 normalized J。

## 4. 四 H 的负对照与原 HOLD

四H的完整计算参数中没有ν、C0或现金费用。两次纯偏好赋值都保留全部terminal H、policy/event/context log词。实际返回的对应H区间端点也逐字相同，因此这里有源码和输入结构支持的**精确零偏好差**；通用区间相减产生含零窄区间，不是检测到一个非零影响。

原整个端点差仍为：

| 指标 | 实际严格净差，约值 | 偏好切口P0/P1 |
|---|---:|---|
| H_T | 保存区间包含0 | 结构精确为0 |
| H_I | −2.1367970696053775×10⁻⁷ | 结构精确为0 |
| H_A | +2.2155231723861361×10⁻⁷ | 结构精确为0 |
| H_V | +5.8867442975790072×10⁻⁸ | 结构精确为0 |

图像损失主要来自固定基线偏好下更换硬表的A0（约−2.1367968485974436×10⁻⁷），其D0也严格负但小得多（约−2.2100793389×10⁻¹⁴）。不能把图像下降说成ψ造成，也不能因为固定偏好J仍增，就将原四质量下界臂改为 ACCEPT。H_T这次仅按已保存区间报告不分离零，不额外宣称整体控制改变对其精确无影响。

## 5. 数学和规范上分别得到什么

原 `modal_native_adapter.forward` 确实从当前root400的前八词构造feature，再经固定ψ得到ρ/κ/A；共享W改变这些词，就可能改变系数。固定ψ权重不会冻结ψ的输出。原 `pullback` 的feature/full_state路径是这一定义的合法组成，并且原 `gc_reverse` 只应累计一次。

对固定费用/条件law的光滑实数局部表达式，

\[
ay+\kappa y^3=\mu-A\tanh^2z,\quad D=a+3\kappa y^2>0,
\]

\[
dy=\frac{d\mu-2A\tanh z\,\operatorname{sech}^2z\,dz
-y\,da-y^3d\kappa-\tanh^2z\,dA}{D}.
\]

当前原系数界ρ∈[.05,.125]、κ∈[.02,.0625]、A∈[.10,.25]以及原ContinuationBox[-.35,1]检查均保留。替换为同原域中的baseline系数没有授权扩大native law、root bracket或continuation域；新实际输入仍须按完整原门检查。上式不是RN64/codec/有限次二分程序的全域导数证明。

若风险偏好按合同应随真实、可解释状态改变，那么当前链可以是正确目标。如果系数应代表独立于可训练潜表示的外部偏好，当前实现尚缺这种表示不变性的合同。实际P1很大使这项规范选择变得重要，但它不是“reward hacking”定罪或用户偏好有效性证明。

## 6. 建议的最小后继：另立固定外生偏好目标

建议新增一个明确命名、独立冻结的研究臂，目标为

\[
\bar\nu(x)=\psi_{ref}(z_{eval}(x;W_{ref})),\qquad
\bar J(W)=K(r(W),u(W),\bar\nu(x)).
\]

W_ref和ψ_ref在看候选回报前冻结；z_eval只依已准入的可见输入及声明的观察状态，不读取target、候选输出评分或用row编号选择系数。若后续预算/时间/观察改变评价状态，必须明确其更新及owner；当前最小root-only臂可将两行系数在整次最多两proposal试验内固定。

### 6.1 前向要真正固定，不能只detach

每个current和trial的C0 forward都显式接收相同已冻结系数词，再用本候选真实child、q/p、increment、费用重新得到值。禁止“前向继续ψ(S(W))、反向只删ψ项”，那一般既不是原J梯度，也不是上述新目标梯度。

新的root-only接口可以只增一个显式、不可变 `PreferenceSnapshot`：profile/source、packet/cohort顺序、冻结评价owner/输入身份、ρ/κ/A完整F64原字、a来源规则、有效域和成本引用；每次C0 request同时绑定这个snapshot与当前真实generation owner。它不能冒用旧native token或把新coef写回历史回执。

### 6.2 反向只删除已经从新前向消失的依赖

对训练W有 D_Wν̄=0，因此新C0的**偏好feature路径**贡献为零；child utility、概率、increment、current fee和所有真实physical/actor/readout路径仍按同点原图反传。不能把整个生成state bar清零，不能重复加coefficient诊断项，也不能把native probability VJP当成唯一law导数。

实际 `ModalNativeAdapter.pullback` 的full_state项在该模块里来自ψfeature；后继实现应显式另版适配，而非monkeypatch旧owner。共享W仍按所有输出及两context累计一次J列；固定hard表的条件梯度仍是proposal，无法由冻结ψ补成hard codec梯度。

### 6.3 两端点、质量和费用同一合同

新臂必须为自己的初始W和每个trial完成真实generation、全部seal后目标释放及完整J/四H。新baseline不能拿旧状态依赖J替代；即使某个已保存ν̄选择恰好使初始值相同，也须由明确来源和同定义确认。

J-only接受与四H下界是两个不同合同。若交付要求每模态不退化，应预声明四个阈值并以完整新端点作有限验收；仅冻结ψ不会保证H不降。本轮不替root选择新的接受门，不把新臂与现行三臂结果混合，也不扩大最多两proposal或自动重试。

冻结评价路径若实际执行就应计入成本。可复用同一输入已准入的塔特征/cache，但须保留真实owner与新评价来源；不能把固定W_ref说成免费推理。成本位置沿明确的新合同逐项计入，不能默认新增内部费用会在非线性C0前后无条件抵消。

### 6.4 本轮结果可支撑的最小范围

仅用当前两条baseline系数表可立即定义**这两个已曝光开发输入的固定偏好对照**；它不是通用在线偏好器。一般化版本需在新输入上运行冻结评价编码器或已授权等价缓存路径，并对费用、域、状态更新重新给出真实合同。不能将packet→旧ν查表称为自然held-out泛化。

下一步最有价值的代码改动是上述显式snapshot前向/偏好切断反向/同定义端点接受，而不是继续增加解释性元数据。当前原producer的owner、费用、最大两次提案和接受逻辑继续冻结；新臂待root独立确认规范后再实现、审阅和唯一执行。本报告没有新producer、运行请求、成功标记或外部采用。

## 7. 最终范围

本次实际可成立的结论是：已保存J-priority有限比较中，P1严格占优；固定基线偏好的余下净增仍严格正；四H偏好差为结构零，图像下降保持。它们既不重标旧HOLD/ACCEPT，也不替代当前最多两proposal训练的真实结果。后继固定外生偏好建议是一个清楚的新目标与接口，不是对旧冻结实验的追溯修补。
