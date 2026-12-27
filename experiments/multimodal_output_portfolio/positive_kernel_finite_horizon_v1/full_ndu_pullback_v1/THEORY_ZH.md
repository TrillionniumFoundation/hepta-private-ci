# 固定同律两原子 NDU 的完整 pullback：数学、实际图与边界

## 0. 状态与结论

本包是独立 SOURCE-ONLY 设计。没有导入或调用候选数学函数，没有模型、native、目标、codec、FD/VJP、优化器或远端运行。AST/compile 只证明语法可编译，不能追认为反传资格。旧 B2、严格 C0、原训练及已封存费用均不改。

目标符号以实际源码为准：

\[
F_{\rho,\kappa}(y)=(1+\rho)y+\kappa y^3
=m-A\tanh^2 Z,\qquad A\ge0 .
\]

任务消息中的加号已由根确认是笔误。本实现没有加号模式。SOURCE_PINS.json 绑定实际文件与阅读范围；本文所有“现有实现”判断仅指这些固定版本。

完整结论分三层：

1. 对固定有限支持、正 raw weights、非退化二原子增量、固定费用位置和声明的可微终端，能给出整个递归 NDU 实数表达式的链式 VJP；本包实现有理区间标量组合接口。
2. 对当前 MM4 图，原连续局部 primitive 足够接回生成头、四模态残差、物理16步、初值、输入桥及 embedding cotangent。本包另给新的浮点 live 接线源码；它需要新的 native 前向/句柄及后续资格，不能消费旧 factor。
3. 硬文本 argmax、整数 round、codec、离散掩码和质量评分没有因此变成可微。用固定 affine/smooth terminal 得到的是该明确替代终端的完整 NDU 梯度，不是原硬生成目标的全模型真梯度。已有 inference-mode encoder 也没有可复用的 autograd 图。

## 1. 同律二原子的独立输入导数

设 raw weights \(w_-,w_+>0\)，\(S=w_-+w_+\)，
\(q=w_-/S,\ p=w_+/S\)，增量 \(x_-<x_+\)，
\(d=x_+-x_->0\)，child 值 \(v_-,v_+\)。

\[
m=qv_-+pv_+,\quad
C=pq\,d^2>0,\quad
B=pq\,d(v_+-v_-),\quad
Z=B/C=(v_+-v_-)/d .
\]

这组恒等式使用同一规范化 raw law。既不假定 raw total 为1，也不把 covariance 强设为1。固定 \(x,v\) 时 \(Z\) 与权重无关；一般多原子不能这样删去权重的 \(Z\) 导数。

令 \(R(z)=\tanh^2z\)，
\[
D=F'(y)=1+\rho+3\kappa y^2>0,\qquad
R'(z)=2\tanh z(1-\tanh^2z).
\]
对任意有符号上游种子 \(\beta\)，隐函数微分给
\[
\bar m={\beta\over D},\quad
\bar Z=-{\beta A R'(Z)\over D},\quad
\bar\rho=-{\beta y\over D},\quad
\bar\kappa=-{\beta y^3\over D},\quad
\bar A=-{\beta R(Z)\over D}.
\]

六个独立 atom 输入的完整 cotangent 为
\[
\begin{aligned}
\bar v_-&=q\bar m-\bar Z/d,&
\bar v_+&=p\bar m+\bar Z/d,\\
\bar x_-&=\bar Z(v_+-v_-)/d^2,&
\bar x_+&=-\bar Z(v_+-v_-)/d^2,\\
\bar w_i&=\bar m(v_i-m)/S\quad(i=-,+).
\end{aligned}
\]

证明只需对 \(m\) 的商法则和 \(Z=\Delta v/d\) 微分，再代入隐函数公式。它同时给出三个有意义的独立检查：

\[
\bar x_-+\bar x_+=0,\qquad
w_-\bar w_-+w_+\bar w_+=0,\qquad
{\partial y\over\partial v_-}+{\partial y\over\partial v_+}=1/D.
\]

前两个分别是平移增量和共同缩放 raw weights 的不变性。第三个不等于1，不能把 NDU child credit 当普通概率 reach。非零种子可为负；实现不把负梯度裁为正。

费用 \(c\) 若在 \(F^{-1}\) 后扣除，\(T=y-c\)，则 \(\bar c=-\beta\)，而不是 \(-\beta/D\)。若 child 先含 \(v_i=G_i-e_i\)，则 \(\bar e_i=-\bar v_i\)。同一个公共 fee 参数出现在不同位置时，先各按实际位置求导，再对同参数求和。

### 1.1 概率还控制 standardized increments 时

独立 raw-weight 导数不等于实际 \(p\) 的总导数。如果映射定义为
\[
w_- =1-p,\quad w_+=p,\quad
x_-=-\sqrt{p/(1-p)},\quad x_+=\sqrt{(1-p)/p},
\]
则
\[
x_-'=x_-\,{1\over2}(1/p+1/(1-p)),\quad
x_+'=-x_+\,{1\over2}(1/p+1/(1-p)),
\]
\[
\bar p=\bar w_+-\bar w_-+\bar x_-x_-'+\bar x_+x_+'.
\]

原 ModalNativeAdapter.pullback 正是这两条链相加；不能只保留概率质量条，也不能额外再加一次由 \(Z=\Delta v\sqrt{p(1-p)}\) 算出的同一条。

另须区分：严格模块把保存的 raw \(w,x,v\) 字解释为独立实数点；其区间 bars 是这个问题的导数。实际 Python 用 F64 的1−p、sqrt与随后舍入；原 native 的 p-chain 是源表达式局部导数的浮点实现，不是 IEEE 整程序的经典导数。纯接口 affine_chain 只组合显式给定、另有来源的 Jacobian，不把保存 increment 字自动认作理想 sqrt 实数值。

### 1.2 系数依赖真实状态

当前固定 \(\psi\) 从 root boundary8 得
\[
f_i=2(s_i-\mathrm{LOW})/\mathrm{SPAN}-1,\quad
r_j=b_j+\sum_iW_{ij}f_i,\quad
c_j=\mathrm{BASE}_j+\mathrm{SCALE}_j\,\sigma(r_j).
\]

因此
\[
\bar f_i=\sum_jW_{ij}\mathrm{SCALE}_j\sigma'(r_j)\bar c_j,\qquad
\bar s_i=(2/\mathrm{SPAN})\bar f_i .
\]
其余392 state 坐标没有这条直接系数边；它们仍可能经 readout、物理 dynamics 和生成器影响目标。pb.full_state 已含这条 \(\psi\) 链；把其系数诊断再次转为 state bar 会双计。固定 \(\psi\) 常数不是新的可训练参数；若将来训练它们，需要新的参数/费用/目标合同。

## 2. 全盒单调门与严格区间导数

固定比较盒 \(I=[a,b]\)，宽 \(W=b-a\)，固定 law/coefficients。由于
\[
|R'(Z)|\le2|Z|\le2W/d,
\]
若
\[
\delta=\min(p,q)d^2-2AW>0 ,
\]
则两个 score child partial 至少为 \(\delta/d^2>0\)，从而
\[
{\partial y\over\partial v_i}\ge{\delta\over d^2 D}>0,\quad
\sum_i{\partial y\over\partial v_i}=1/D\le1/(1+\rho).
\]

单调门用于有序区间前向和正 child credit；隐式导数本身在 \(D>0,d\ne0,w_i>0\) 已存在，不应把门失败误称“所有导数不存在”。当前严格模块选择拒绝无共同单调域的情形，是明确的接口范围。

strict_pullback.c0_forward 对精确 child 点调用原严格 C0；对 child 区间，用下端点二元组与上端点二元组分别调用原严格前向，因单调性包住根。求导用的
\[
Z\in[(v_+^{lo}-v_-^{hi})/d,\ (v_+^{hi}-v_-^{lo})/d]
\]
必须取交叉角，不能仅用两次有序角的 \(Z\)。新源码显式处理这一点。

已有 c5bdcc79… exp 和 f0eb790d… C0 源逐字继承，固定192次二分、原 exp 域与 bit 门不变。对根和 tanh 的包络做有理区间加减乘除、立方和跨零平方，包住上节所有偏导。求逆的分母严格正；没有以浮点 tanh/cubic 替代证明。相关变量的依赖会使包络偏宽，但不会使其失真；分别相加得到的区间不必以字节恒等呈现精确守恒式，守恒式另以代数说明。

这不提供训练参数整个盒的 Hessian 界，也不证明某个步长改善实际硬质量。所有未来资格都须保存首个拒绝，不自适应放宽门。

### 2.1 组合区间的固定舍入

新 rational_intervals 只对非退化组合区间使用固定192位二进制向外取整：下端点取 floor(2^192 a)/2^192，上端点取 ceil(2^192 b)/2^192。它保持集合包含，单次每端额外宽度小于2^-192；精确点有理运算不舍入。因而可用归纳证明有限图的每个值及cotangent包络仍包含该精确实数表达式。不能把单次舍入界不加传播地称为全图总误差。32768位拒绝门、原严格exp与C0源码不变；资格另外检查各返回宽度，失败不加精度或重跑。

## 3. raw / normalized CE、控制以及 context 的完整 VJP

固定支持 \(A\)，\(\eta=4\)，有限 log mass \(\ell_a\)；支持外用 None 表示真正零质量，不给一个大负有限数冒充零：

\[
C_{\mathrm{raw}}(\ell,Q)=-{1\over\eta}
\log\sum_{a\in A}e^{\ell_a-\eta Q_a},\quad
\alpha_a={e^{\ell_a-\eta Q_a}\over\sum_be^{\ell_b-\eta Q_b}} .
\]
任意种子 \(\beta\) 给
\[
\bar Q_a=\beta\alpha_a,\qquad
\bar\ell_a=-\beta\alpha_a/\eta .
\]
若目标显式规范化，
\[
C_{\mathrm{norm}}=C_{\mathrm{raw}}+
{1\over\eta}\log\sum_ae^{\ell_a},\quad
\pi_a={e^{\ell_a}\over\sum_be^{\ell_b}},
\]
则 \(\bar\ell_a=\beta(\pi_a-\alpha_a)/\eta\)，value bars 不变。

若另以真实正权 \(w_a\) 为自变量并明确 \(\ell_a=\log w_a\)，raw 模式给
\(\bar w_a=-\beta\alpha_a/(\eta w_a)\)，normalized 模式给
\(\bar w_a=\beta(\pi_a-\alpha_a)/(\eta w_a)\)。
新增 weighted_ce_forward/pullback 用原严格 log 点区间构造这一映射，固定零支持的bar只作0占位，不允许从0增加质量的方向。它不把保存的任意 log 字强行认作某个外部 F64 p 的精确对数。

当 \(\ell=\log\operatorname{softmax}(\tau_c \widehat Q)\) 是明确的实数控制映射，
\[
\overline{\widehat Q}_a
=\tau_c\left(\bar\ell_a-\pi_a\sum_b\bar\ell_b\right)
={\beta\tau_c\over\eta}(\pi_a-\alpha_a).
\]
此式没有把 critic 的预测 \(\widehat Q\) 当成真实 action value \(Q\)：一条边调路由，一条边经 C0/终端调真实价值，两条必须同时保留。预测误差的 uniform 资格仍是另外的问题。

若恰有同一参数同时给出真实 Q 与控制 logits=αQ，则两条链不能择一。种子1时总导数为

\[
{dC\over dQ_a}=\alpha_a+{\alpha\over\eta}(\pi_a-\alpha_a).
\]

这里右侧带下标的 α_a 是后验，未带下标的 α 是控制温度。α=η 时总导数恰为prior π；α>η 则可有负分量和大于1的绝对行和。因此“固定π时CE正权非扩张”不能直接用于策略随值变化的耦合映射。纯资格P06分别验证温度4与8；8只用于反例，不是修改实际critic的温度。P07共享terminal输入也送入一条policy logit，检查同一命名输入确实汇总两路。

原可见 critic 用五维 sigmoid 值再 softmax，\(\tau_c=4\)。梯度继续经其 sigmoid、weight/bias 和22个输入特征。现有训练只消费 weight/bias；新接线同时把前16 feature bars 送回 root readout。missing4 和整数资源2的 ambient bars 保留报告，不当离散掩码/预算梯度使用。

### 3.1 context 不能省略

两行真实递归值 \(V_i\) 的 context CE 有自己的 posterior \(\omega_i\)。全局种子1下：
\[
\bar V_i=\omega_i,\quad
\bar Q_{ia}=\omega_i\alpha_{ia},\quad
\bar\ell_{ia}=-\omega_i\alpha_{ia}/4 .
\]
每个 C0 的 child credit 再乘其隐式 child derivative。不能用固定 \(\pi\) reach 或 external terminal posterior 替换这串递归 credit。

实际 _context 生成的是 F64 \(-\log n\) raw log word，不是一个无误差的数学 \(1/n\) 归一化证据。历史 B2 小 RESULT 缺该 log word。新 live 接线在调用 _ce 前保留新实际 context log 数组；不从旧根值反推原字，不把新计算的 \(-\log2\) 冒称旧字。纯 DAG 则要求调用方显式给 raw log 输入或选择 normalized 模式。

### 3.2 raw 偏移穿过非线性 C0

同一组 log 的公共偏移 \(b=\log\sum e^\ell/\eta\) 满足 \(C_{\rm raw}=C_{\rm norm}-b\)。若它只是最外层固定 context 常数，则参数导数中消掉该常数；但较深层值偏移进非线性 C0 后不能统一移到根抵消。纯 DAG 在每个节点保留 raw/normalized 模式和费用位置，没有指数矩 tower 的隐式塌缩。

固定正权 posterior 的区间由共用 shift 后的正 exp 上下界作比值得到；归一概率每项都严格为正（支持外0）。源码的每项区间端点不必各自相加为1，但它们包围同一个规范化真实向量。logsoftmax_pullback 只接受来自该声明 logits 的概率证明，不能混用不相关的保存 F64 p。

## 4. 递归图、共享参数和停止边界

有限有向无环图的每个实际节点保存自己的 primal/tape。先做拓扑前向，再逆拓扑汇总所有消费者的 bar，随后该节点 pullback 一次；同一 child ID 被两条边使用时要加两份边的 bar，不能因“共享”丢掉一条。相反，root initial/state 的已经汇总 bar 不能再分别调用 initial 多次后又合并一次。

finite_graph.py 实现 leaf、C0、明确位置的 subtract_fee、raw CE、normalized CE、controlled CE。context 是普通 CE 节点。最多128节点、1024命名输入、每CE最多5支持；这不是任意 N7 context 的现成接口。控制 logits 可共享同一参数名，reverse 会求和。该纯图没有暗中执行 codec、max、离散支持筛选、资源门或 encoder。

硬 max 若有严格唯一赢家且本地保持分支，可取该分支导数；平局时任取一个分支梯度不是所有方向的导数。参数盒投影、static mask选择、argmax、终止/继续支持变化也一样。当前 MM4 固定支持的随机 policy 与 pre-entry Stop/menu 最优控制是不同问题；本包不把它们偷换。

终端质量中的 min-bottleneck 在唯一活动模态且有严格间隔时有相应分支导数；平局可谈方向导数/次梯度，但这不消除前面的硬 codec 跳变。费用随 visible_count、missing集合、选中 mask、实际工作单位变化是分段离散合同；conditional VJP 固定这些对象，不能把“该分支费用导数0”推广为改掩码或改支持的总导数。

## 5. 当前 MM4 真正缺的链以及新接线

实际 mm4_training.build 的发生顺序和范围如下：

|现有路径|实际更新|未覆盖的完整目标边|
|---|---|---|
|文本 DP 后固定标签 CE|T weight/bias 方向|真实 NDU terminal credit、feature/readout/state/encoder；不是硬文本梯度|
|数值 raw Huber|numeric weight/bias 方向|真实 joint quality、C0 credit、previous output、head raw、feature/state|
|paid 正负 gross 对比|drive finite contrast|不是16步物理 pullback，也不是已核FD梯度|
|固定 hard action values 的 critic VJP|critic weight/bias|丢弃 readout/missing/budget bars；没有 action-value/C0反向|
|按块 L∞归一化再一步|固定有限 proposal|不再是未经说明的单一全局梯度；仍须实际终点比较|

新 mm4_live_reverse.py 是实际当前 N2、每行四 continuation×两分支的一层物理图接线，不冒充旧21节点 Tree 的重封装。对于声明 smooth/affine 终端：

1. 每行取得 Stop15 和8 paid 的真实 output/tape，并由明确 terminal provider 给值及完整四输出 gradient。18个 provider 返回先保全；不从硬质量猜梯度。
2. 新 live native session 做8个 C0 forward；保留真正 StateStep/private factor，只以 _step_record 公共投影保全。旧 evaluate_row 的 local live_steps 不返回，旧 B2 帧不能替代此新入口。
3. context CE → row action CE：得到 value/log bars；critic pullback 同时回参数和feature bar。
4. 每个 C0 一次 native VJP：children、raw-law/inc 组合后的 p、\(\psi\) 的完整state bar、current fee。系数 bars 只诊断，不再次加state。
5. p-bar →原 FrozenInnovationKernel.pullback：其15输入是 boundary8、encoded5、clock2。原 core.actor 仅提供返回 tuple 的第0项；这个特征数组根本不依赖旧 actor_w/b/actor_mass。旧 driver_raw 也被新 modal drive 替代。因此这四个旧参数块在当前图有结构性零 bar，不能因为 owner 枚举有23块便宣称它们都被训练。
6. paid terminal-output bar → modal actuator continuous PB（包含被选模态 raw-head、残差参数、feature 和 previous-output carry）→该 paid readout一次→16步 q.pullback一次。16个 paid trace 的body/drive/encoded/root state bars 汇总。
7. 所有 paid 的 previous-output carry 加 Stop15 output bar，再对共同 root 的四 actuator 按逆序反向。未被替换的旧输出进入原 head PB；被替换的 numeric raw bar 绕过第二次 tanh 导数。
8. root生成器、critic、event的 feature bars 合并后 root learned-readout每行一次；其state bars再加物理/系数bars，initial.pullback每行一次。
9. initial.encoded 加 held-drive 和kernel encoded bars 后 input.pullback每行一次；embedding总bar = bridge.embedding + initial直接embedding。missing同理再加critic ambient missing一次。共享参数跨两行最终求和。

初值 mix端点、learned-readout mix端点和 gain盒需保留原 mode/单侧条件。保存 forward 的确切零分支不能据此把正确的一侧 mix bar 清零。已合格的局部规则不自动证明新整条连接。

接口返回 base23、actuator9、critic2 共34块的结构，词数按原布局为829287+16140+115=845542；其中上述四个旧块为结构性零。32词事件核在本profile冻结，仍把 p-bar 通过其固定权重传回输入；若要训练kernel权重需另加参数owner与权重bar合同，不能把当前返回当已包含其训练。

新增 mm4_training_port.build_conditional 已把这套live反向接到原11块proposal ABI：T两块、I/A/V六块、modal_drive、critic两块。它保全完整34块梯度，而此次proposal明确只更新这11块、固定原23块；原按块L∞归一化、step=1/16及owner投影是优化器规则，不再声称投影后的方向等于未经变换的全梯度。该入口不改原mm4_training，也不打开目标或启动native。新完整Direct训练与硬输出验收仍需独立profile，不能由本端口的存在追认。

## 6. 外部 CE 与递归 NDU 是两套反传

若真实完整路径 \(h\) 的终端净值 \(G_h-d_h\) 与概率 \(P_h\) 给
\[
J_{\rm ext}=-{1\over4}\log\sum_i\mu_i\sum_hP_{ih}e^{-4(G_{ih}-d_{ih})},
\]
则外部 posterior \(\chi_{ih}\) 给终端质量bar为 \(\chi_{ih}\)，路径 log 概率bar为 \(-\chi_{ih}/4\)。本profile的事件 \(p\) 此时从 \(p\) 与 \(1-p\) 的路径质量边得到
\(-(\chi_+/p-\chi_-/(1-p))/4\)，再加终端本身的参数依赖。这里没有 C0 damping 或 risk partial。

递归 NDU 则按每个局部 CE 和 C0 链传播，child bars 不等于上述全路径 posterior。不能把原外部 CE 的actor梯度或 terminal M 当成 NDU generator梯度；也不能由 NDU 改善宣称外部CE/硬质量改善。本包 live adapter 实现递归 NDU 路线，外部 CE 仅给接口推导，没有另启动第二个目标。

## 7. 硬生成目标：能够说什么，不能说什么

确定性文本 argmax 和整数 round 在严格不换决策的邻域内通常是常值输出，故纯硬评分对生成logit/数值输出的 pathwise导数为0；边界可能无普通导数。把 smooth代理梯度或 straight-through 赋给它，是目标或估计方法的另行选择，不是修正一次链式法则便得到真梯度。

可实施路线必须先声明一种：

- 固定 hard payoff：允许真实 C0/控制/状态系数梯度，生成输出边按定义不存在。不能据此声称改善生成质量。
- 固定 anchor 连续扩展：\(\Gamma(o)=G_{\rm anchor}+g_{\rm anchor}^{T}(o-o_{\rm anchor})\)。同一anchor/同一gradient用于基点与所有FD/候选。其完整NDU梯度是真实 \(\Gamma\)-目标梯度；只在anchor值与硬G吻合，离开anchor不保硬收益。
- 明确定义的可微终端损失：本包可连接它，但必须在整体所有模态、所有同时生效参数和真实费用下做硬终点验证；无全局共享NN最优结论。
- 新随机生成分布：有限/可积且可交换导数时，硬收益期望有 likelihood-ratio 导数。例如 \(M=E_\theta e^{-\eta G}\)，\(\nabla[-\log M/\eta]=-E[e^{-\eta G}\nabla\log P_\theta]/(\eta M)\)。有限样本估计的 numerator/denominator 比值通常有偏；递归非线性 plug-in 还引入偏差。必须另定采样、支持、计费、方差/偏差和实际输出保全，不称现有确定性缓存已实现。

硬收益 adoption 仍需同信息、同参数容量、独立优化的 Direct 与 Stop/static菜单，以及预冻结的 prospective 流程。本包不更改现有价格、窗口、目标或N7四臂。

## 8. Encoder 接口的真实剩余条件

当前 input bridge 接受保存的4×768 unit-F32字精确提升到F64。完整本地图反向可得到该输入向量的 ambient cotangent，不自动得到foundation参数梯度。

现有 CPU encoder源码明确在 torch.inference_mode() 内执行model和pooling，之后保存 raw/unit F32。保存的tensor字不携带完整 autograd 图。连续参考上，若
\[
r={\sum_t m_t h_t\over\sum_t m_t},\quad e=r/\|r\|,\quad \|r\|>\epsilon,
\]
则
\[
\bar r={\bar e-e(e^\top\bar e)\over\|r\|},\quad
\bar h_t={m_t\over\sum_s m_s}\bar r .
\]

encoder_port.py 用192次有理sqrt二分包住norm并给这个活跃归一分支的interval PB；不对 F32 cast、tokenizer、attention mask 求导。未来foundation训练要新grad-enabled forward或明确checkpoint重计算、全参数/源/设备/精度绑定、新预算、actual backward tensors与参数bar保全。把旧unit字当连续embedding的定义，与对原F32量化字程序求导，必须分别写清。

## 9. 下一次能修复的范围

一轮受限资格可以验证：固定two-row物理tape与一个事前固定连续terminal；8 fresh native LINEARIZE+8 VJP；18 readout PB、16 physical PB、2initial、2input、2critic、8kernel；明确34块/embedding联合方向及局部解析参考。这能关闭“代理/固定payoff训练遗漏完整NDU链”的实现缺口，但仍是新连续terminal问题。

它不能在同一轮免费关闭硬生成真梯度、foundation autograd、全参数空间误差界、支持切换、资源离散化、实际部署控制/费用校准或泛化。原严格C0保存点已显示数值误差很小；根报告的shared NDU、external CE与best static属于不同目标，必须各自同口径比较，不能靠消除舍入误差解释主要策略/生成器缺口。

本包只提出资格矩阵和源码，没有给这个未来向量资格执行授权。依赖/target/normal/资源的完整执行封口仍须另版，尤其retain回调的真实durable receipt不能由本模块的普通函数返回冒充。
