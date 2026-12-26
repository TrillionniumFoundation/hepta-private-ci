# 同一真实 full400 parent 上的可选查询：实现合同与首次资格

本目录是独立的新接口实现。当前状态是**源码候选、尚未执行**。既有观测图的37图资格不是本目录的通过结果；这里也不读取旧 fit、selection、evaluation 或任何真实数据。

## 1. 复用范围与新增对象

`qualified_observation/` 完整保留已发布并资格通过的24个源成员和原 manifest，SHA 为 `15f4a0e36d1e4a6bbcb37347dc45bc3ff505316bb2a82e765140e5a936e9c24d`，Git pin 为 `42d4bcf2d86c7a6f4be0397cadf8d78051297750`。加载前先核每个字节；原4个数值上游仍由原 loader 核准。没有修改旧源码、旧结果或旧资格入口。

新增对象是：真实 parent16 的停止 head、仅读取决策入口15个特征的 sigmoid gate、明确的两动作 root CE 偏好扩展、完整双目标反向，以及实际不调用 gate/channel/child/implicit 的 static stop19。全部 forward 使用真实 HCSNQ001 full law：每个 state 有400个存储坐标，受8条质量守恒约束；不是将 tanh encoder 当成 Hepta 动力学。

两个 query child、stop head 和 gate 共用**同一次** encoder、ResetDeposit、parent16。gate 在通道和两个 child 之前调用。完整反事实计算为了比较动作会同时计算 stop head 和两个 query child；这不是按实际抽样分支节省计算的在线推理器。本片没有实现新的原生 owner、HIA 调用或实际 lazy controller。

## 2. 信息与时间合同

生成接口接收可见 `observed`、参数、固定先验与固定通道，不接收 ScoreSupport、目标 label、目标图像或 realized Y。未知目标有三个有序假设；先验来自固定可见输入映射。二值通道 K 依赖同一个隐藏目标及 parent state；其参数冻结不令 dK/dh 为零。

gate15 依次是8个归一化 parent boundary、5个 encoded input、clock=1/2、**进入决策时**余额23/40。K 使用同一历史快照，不把 gate 支付后的22/40替换进去。实际路径余额另按费用计算，不把历史特征称为当前余额。停止的目标律与查询完全共用由原 F64 prior 经 Fraction 归一化后所得的表示；两者不能仅因原 prior 是 softmax 而假设逐字相同。

`ScoreSupport` 仅传给离线 scorer。可见图像区域的输出与目标假设都复制同一输入，因此该区域 squared-error 的输入导数抵消；这一合同不推广到任意 target-law map。原先验的输入导数、后验→held input、通道状态导数、所有400状态余切仍完整保留。

full-X 无计算约束 oracle 的信息上界不表示便宜的实际 Emit 能实现该 oracle。这里查询改变可见信息；同一输入下受计算预算限制的 refinement 仍是不同且有意义的研究问题。当前接口不把新增观察 K 的收益算作原无观测策略类的改善。

## 3. 真实调用与抽象价格

固定 eta=4、price=0.0005、cap=40。前缀 encoder1+parent16=17，head2，gate1，query1，child16。一个真实 gate 调用替代原 query profile 的 controller1，没有额外调用旧 controller。

|入口或计算图|费用|执行对象|
|---|---:|---|
|独立 static stop19|19|encoder、initial、parent16、一个 head；无 gate/K/child/H|
|gate 后停止|20|同一 prefix17、gate1、stop head2|
|gate 后查询|37|同一 prefix17、gate1、query1、所选 child16、head2|
|完整反事实图|57/context|共享 prefix17、gate1、query1、两个 child32、三个 head6|

归一化、Bayes、scoring、implicit、reverse、哈希及保全的实际调用/CPU/时间/字节另列，不用57替代其硬件成本。原先抽象 query55 增加真实 stop head2，故57。先验、初始化等虽有实际计数，继承价格模型没有另加独立单位；不是声称这些操作免费。资格会保存全部 entered/completed 计数及完整状态，不把枚举代价报作在线单路径37。

两个 child 的未来值为 `T_e - 18*price`；固定 query 的 NDU 是 `H(children;p)-19*price`。停止吸收，不经过 H：static19 为 `T0-19*price`，收费停止为 `T0-20*price`。由于 H 不平移不变，不能将 query 费用从 H 内移出。无信息 dummy H(v,v) 通常不等于 v，资格保留这一反例。

若另一个实现只有 query 额外调用旧 controller1，其费用应为20/38；只有两分支都付共同 gate2 才是21/38。此处只实现共同 gate1、无额外 controller 的20/37合同。

## 4. 两个目标与精确链接

记 stop/query 完整 NDU 为 V_s、V_q，gate 查询概率 q，均匀 context prior alpha=1/n。明确选择以下有限策略彩票偏好：

\[
U=-\frac1\eta\log\sum_i\alpha_i[(1-q_i)e^{-\eta V_{si}}+q_i e^{-\eta V_{qi}}].
\]

这是一项声明的 root CE 扩展，不是一般连续 NDU 唯一指定的随机策略法则。`PolicyValue` 同时提供 static_stop19、charged_stop20、fixed_query37、gate 四种数学评价；后三种/前一种端点采用精确0/1 action 权重，绝不截断 sigmoid 冒充纯端点。端点数学评价共用完整枚举图，因此不能据此声称实际执行了成本19/37的 lazy 路径；真实 static19 单独运行。

NDU 的 branch credit 为 context×action 完整 tilted mass。gate logit 的导数为

\[
\bar z=(qW_s-(1-q)W_q)/\eta.
\]

实现用等价的稳定 raw sigmoid derivative 形式。Query 的 child/event/preference credit 来自原 H 的完整 pullback，乘新的 query action weight；stop credit直接进入 parent terminal，不调用 H。

外部 CE 独立按完整 action×event×target×token law 积分。stop 分支费用20和query分支费用37在指数矩内，不能在 CE 外减平均工作。外部 reverse 不使用 H 的 preference derivative。180个完整原子对应2 contexts×3 final branches×3 targets×10 tokens；表保留每个概率、总路径工作与净reward。

两个 query terminal/head/child 的完整余切、stop terminal/head、gate state/input、通道 state/input、preference state，先合流至同一个 parent，再 parent reverse一次、initial reverse一次。先验归一化分别接 stop 与 query 的余切，再共同通过原 softmax 的输入VJP。新增 gate_w15+gate_b1 加到原847存储坐标，共863；这不是可辨识维度声明，原8个初态 gauge 未消除。

静态 baseline 参数冻结不等于其输入导数为零。`optional_static.pullback` 返回真实静态参数/输入VJP；资格将它与完整图中 exact stop19 的零 query/gate credit 比较。当前API返回两个独立效用，不把外部 CE 约束差当成已训练或可行的结果。

## 5. 首次固定资格与保全

固定原合成两context fixture，加一个事先给定的16参数 gate；不读取任何 retained data。7个方向覆盖 gate_w、gate_b、body+adapter、encoder、driver+belief_driver、head、可见input；两个预定步长2e-5/1e-5，分别比较NDU和external CE，共28标量比较。基图加28扰动图，共29个新完整图；另实际执行一次 static19 prefix。旧37图不重跑。

6个固定遗漏反例分别删 gate score、gate state、stop head、event、belief、belief-driver，保存坏梯度后才比较。其余覆盖完整180原子与独立 math.fsum/exp、同一 normalized prior、query端点、19/20费用差、真正 bypass 的零gate/K/child/H、baseline input VJP、dummy H、target扰动仅进入scoring、无信息同输出时event/belief抵消及随机费用严格损失。10前向入口拒绝和8reverse/owner拒绝均应在 operator 调用前发生。

精确预定 entered=completed：encoder/prior/initial各30，qvi_step1408，gate29，channel29，head88，terminal93，implicit61，implicit_reverse2，terminal_reverse30，qvi_reverse28，initial_reverse10。2816 forward tick-examples、896 reverse tick-examples。共享前向抽象工作3344单位，offline scorer/reverse另列。

全部数值 operator 使用已修复的15f4 Ledger/Store：先预留返回空间，返回后先完整typed NPZ fsync/readback，再写返还日志或作quota检查。复用的最大返回结构仍不超过原32768B数组门，gate返回仅两组2元素数组。派生诊断与原operator返回分开，OS写入失败仍可能导致计算完成但原件未保全，并必须显式记录；不保证任意系统故障下全部原件一定可存。

64MiB科学前缀、单文件4MiB、32MiB完整传输、CPU85/90s、AS2GiB、NOFILE64、child90s、outer120s都固定。复制/准入后在Popen前重查期限；期限是入场/等待计账，不是父I/O硬实时中断。0重试，首次任何失败保留源快照、stdout/stderr、journal、计数、已返回原件和完整归档。科学成功而传输超限也不是整体通过。

## 6. 仍未证明的内容

该有限资格不训练 gate 或生成器，不证明观察有净收益、外部绝对可行门可满足、人口风险改善、自然四模态效果或真实传感器校准。不证明全局Merton解、连续FBSDE/PDE收敛，也不把策略彩票叫连续资源敞口。尚无真实 lazy online/原生/HIA调用；Python对象身份和摘要用于合作式研究接口，不构成恶意宿主认证或生产权限边界。

