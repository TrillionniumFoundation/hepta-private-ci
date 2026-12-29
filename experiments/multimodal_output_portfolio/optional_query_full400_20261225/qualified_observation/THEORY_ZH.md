# 三节点真实 full400 的付费观测、Bayes 与隐式 NDU 接线

## 1. 本片对象与范围

这是新的有限、合成、带付费观测的参考 profile。它接通一个真实 16 tick
HCSNQ001 parent、二值观测和两个条件 16 tick child；每个状态包含
8 boundary、8×40 active、8×8 age、8 escape，共 400 个存储坐标，
受八条逐 cell 质量守恒约束。它使用原 full-law QVI 的 moving boundary、
first-passage、B3 reset 和 FIFO 算子及其完整余切，未以 tanh body 代替 QVI。
tanh 仅用于已有的输入 encoder 与有界 actuator。

没有训练、自然媒体、真实 sensor、codec、native Rust、HIA 或生产激活。
两个合成输入均只暴露 checkerboard 的 32 个可见像素，缺失位置严格为零。
输出头是十类 token 概率和 32 个缺失像素的连续预测；可见像素复制输入。
本片不把连续评分称为实际 PNG/token payload 资格，也不是四模态效果结果。

所有新数值资格必须在完整 source/protocol/executor 发布之后首次执行。
本文件不宣称计划中的差分、拒绝或消去例已经通过。

## 2. 可见信息与新观测

记可见输入为 x，847 个可训练坐标为 θ。其八块依次为 body76、
adapter48、encoder320+5、driver5、belief-driver15、head336+42。
847 是存储参数坐标数，不是可辨识自由度：body 初态与 adapter bias
仍有八个冗余平移方向；固定缺失输入行也不给 encoder 对应行提供信号。
初始 encoder e=tanh((x−mean)W+b)，只进行一次 ResetDeposit 初始化；
parent 在同一个 e 的 held input 下执行 16 个真实 tick。

初始信念 β(x)=softmax(x Wβ+bβ) 具有三个有序 target ID。Wβ、bβ
在本片固定且只读取可见输入；它们不是经过真实数据校准的概率估计器。
离线 ScoreSupport 给每个 ID 配置 token label 和 32 个缺失像素模板。
模板与 label 仅进入评分函数，generate 没有 ScoreSupport 或 realized Y 参数。
target ID 以及已声明的测量似然不等于读取当前样本的真实 target。

parent 的八个归一化边界、e 的五个坐标、clock=1/2、
付费前 remaining/cap=23/40 组成 query15：

K₊(y | h,e) = 1/16 + (7/8) sigmoid(query15·WK[:,y]+bK[y]).

K₋=1−K₊。这是一个预先声明、依赖真实 parent 状态的合成环境测量律：
同一个隐藏 Y 产生观测 O，然后才允许控制器访问 O 和对应后验。
它不是从大模型自行采样的输出 token 推断出的额外 target 信息。
固定 WK 并不令 dK/dh 为零。此导数以及 dK/de 全部保留。
上下界保证本 profile 的两个事件均有严格正概率；通用 Bayes 边界
另外明确拒绝零概率事件的后验或人为注入的余切。

本接口为完整条件树训练计算：显式枚举两个合法事件，不实际采样 Y/O，
也不宣称实现了线上只执行一支的 affine owner。环境可见历史由 request、
parent state digest、owner 和事件标号绑定。普通 Python 对象身份用于防止
错误接线，不是对恶意 Python host 的认证或安全证明。

## 3. 同一隐藏 target 的联合律

用输入 F64 概率的精确 Fraction 归一化表示初始 β，并构造：

w[y,o]=β[y] K[o,y]，p[o]=Σy w[y,o]，βᵒ[y]=w[y,o]/p[o]。

两支沿同一个 parent 的全部四组状态继续。事件后的 held input 是
e + 0.25 tanh(driver + βᵒ·belief_driver + sign(o)·DELTA)。
因此后验既影响真实 child 状态，也影响末端的未知目标评分。
两支都使用同一个 θ，不能在不同节点拼接另一套隐藏目标律。

child 的全部八个当前边界输入同一个 42 维 head。联合 reward 为
Q=.5·1[token=label(Y)]+.5·(1−MSE64(image,target(Y)))。
token 按十类完整分布积分，image 在该有限 profile 中是确定的连续输出。
可见 target 像素也由同一可见 x 复制，所以其输入 VJP 与可见输出复制
在 squared-error 项精确相消；缺失 target 模板只属于离线评分端。

令 π 为 token softmax，a=exp(−η/2)−1，η=4：

ℓ[o,y]=−η/2·(1−MSE[o,y])+log(1+a·π[o,label(y)])，
L[o]=log Σy βᵒ[y] exp(ℓ[o,y])，T[o]=−L[o]/η。

这个末端是在每个观测后先对同一联合 target/output law 积分，
不是对不同 Y 分别求非线性 NDU 再平均。

## 4. 两个不同目标与费用位置

| 工作 | 单位 |
|---|---:|
| 一次 encoder + parent16 | 17 |
| 当前 controller + 付费观测 | 2 |
| 一个 child16 + 一次 fused head | 18 |
| 单条实际路径总额 | 37 |
| 完整枚举两支的 forward 图 / context | 55 |
| 直接初始化读出并 Emit 的价格参照 | 3 |
| parent16 后直接 Emit、无 query 的价格参照 | 19 |

price=0.0005，cap=40。参照两项只给明确价格，没有在此次资格中执行
额外 direct/prefixed baseline 或作性能选择。它不是原 cap38/cap39/cap40
actor 或 HIA tariff 的隐式别名。这里没有旧 actor、linear critic 或 ELF 调用。
计费单位是声明的抽象工作；实测时间、实际调用数及数据字节单独保留，
不能从 37/55 推断硬件成本公平性。

隐式 NDU 用 child v[o]=T[o]−18·price：

(1+ρ)u+κu³=(1−p) v[−]+p v[+]
              −A tanh²(sqrt(p(1−p))·(v[+]−v[−]))，
NDU_row=u−19·price。

ρ、κ、A 由原固定 preference map 读取 parent 八边界，仍保留其状态导数。
复用原有 bounded driver、[-.35,1] continuation box 与 2 A R<1 准入。
parent/current 的 19 单位在本层 driver 外扣；future 18 单位在 child 内，
都只扣一次。由于非熵 driver 不具平移不变性，这个位置是新 profile 的
精确定义，不能随意改成最终再扣平均费用。

同时报告、分别求导的完整外部 CE 为

CE_row=−log Σo p[o] exp(L[o])/η−37·price。

两种 row value 各自以等权两 context 的 root entropic CE 聚合。
外部 CE 与隐式 NDU 是两个目标；不把前者的梯度冒称后者的全部信用。

## 5. 完整 VJP

对于已得到的 p̄[o] 和 β̄ᵒ[y]，

w̄[y,o]=p̄[o]+(β̄ᵒ[y]−Σj βᵒ[j]β̄ᵒ[j])/p[o]，
β̄[y]=Σo K[o,y] w̄[y,o]，
K̄₊[y]=β[y](w̄[y,+]−w̄[y,−])。

归一化的原始 F64 β 还经过一次 simplex normalization pullback；
其后接原 softmax 与可见 x。不存在 stop-gradient posterior。
固定 channel map 的状态链为

K̄raw=K̄₊·(7/8) sigmoid′(query15 WK+bK)，querȳ=K̄raw WKᵀ。

前八坐标回 parent boundary，接下来的五坐标回 encoder；
clock 和本固定价格 profile 的 remaining 是常数，无可训练梯度。
末端 T 的 probability cotangent 可以加任意同 event 的常数 gauge；
实现使用 −credit·expm1(ℓ−L)/η，Bayes 的减均值移除该 gauge。

每支 head VJP 回到 child 全状态，q.pullback 返回 body、每 tick held input
以及完整 previous400。两支 previous400 四数组相加后，再加 parent preference
和 K(state) 的余切，进行第三次 q.pullback。仅最末一次 q.initial_pullback
把初态 boundary 与 B3 active deposit 回传到 body[68:76]、adapter 和 e。
e 同时用于初始化、parent held input、两个 child held input 与 K；
这些导数相加，不能漏掉任何一支，也不能重复初始 deposit。

所有 API 返回正 utility 的导数；若用 loss=−utility，调用方仅整体取负一次。
此片没有 optimizer。冻结 channel/prior 的参数不加入八块训练参数，
但它们对可见输入/状态的导数不可丢弃。

## 6. 不利用观测时的消去及新信息范围

若两事件使用同一固定输出，外部指数矩满足
Σo p[o] Σy βᵒ[y] exp(−ηQ[y])=Σy β[y] exp(−ηQ[y])。
因此对 K 的完整梯度为零，通常非零的 event 与 Bayes 两项相消。
资格用同一个实际 head 返回的输出固定两支，直接检查两项与总和，
不重做 QVI。这个 tower identity 不自动成为非熵 cubic NDU 的恒等式。

若输出/child actuator 使用 O，K 能带来真实新增 target 信息。
新 profile 的结果因此不证明原无付费观测模型变好。full-X oracle 的信息上界
也不意味着当前廉价 Emit3 已经实现该 oracle；相同输入下、受计算预算
约束的 refinement 仍可能有价值。此片只闭合可审查的接线，不做效果选择。

## 7. 有限数值资格与剩余边界

固定一个两 context fixture，9 个方向（八参数块各一、可见输入一），
两个步长 1e-5/2e-6，36 次扰动 forward，加一次 base，共 37 图。
同一 returned pair 同时用于两个目标，共 36 个标量中央差分比较。
五个遗漏只复用 base 图反向，使用已保存的同方向差分作为负对照，
不再增加物理 forward。完整 counts 见 PROTOCOL。

F64 算子与原 128 步/min-residual cubic solver 被原样保留；VJP 是其
平滑实数方程的有限精度实现，不是对离散 F64 字映射的全局导数证明，
也不默认机器实现全域单调。有限方向检查不覆盖所有参数或数值边界。
包含 zero-event 契约拒绝不代表本固定 positive-floor 图已支持该事件的
隐式端点导数。质量非负/守恒采用原 q.State.validate 的既有容差。

线上采样 owner、真实观测/后验估计、离散 codec 反馈、自然四模态、
21 节点长程控制、全局训练最优性以及 continuum/Merton 求解不在本片内。

## 8. 运行前的返回值保全修订

原候选 manifest 8cb3c336 的 Ledger 在返回后先写 quota-checked 事件，
可能在 caller 保存返回数组前失败。原源码/协议/ZIP 全部保留，未运行过。
本维护版本不改任何物理、概率、目标或 VJP 公式，不增加 forward/方向。
注册算子先预留 128 KiB 返回与两份各 4 KiB 的事件额度；真正调用前才
增加 entered，返回后增加 completed，完整返回对象以纯数据 NPZ 先 fsync，
再写 returned 事件与 caller 诊断。Python float 用 F64LE 原字保存。
不支持的返回布局、序列化或 I/O 失败单独标记“计算完成但保全失败”，
不把 completed 当作完整原件证明。新加三项纯存储合同夹具，无模型调用。
