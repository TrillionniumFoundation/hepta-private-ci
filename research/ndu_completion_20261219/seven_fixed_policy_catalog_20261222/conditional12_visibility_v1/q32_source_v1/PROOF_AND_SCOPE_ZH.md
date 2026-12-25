# 固定二状态 Q32 整策略选择：证明与范围

本包只交源码，未运行新资格、LP、模型、AD、RNG、H 或宿主操作。原七个 JS 依赖全文不变；28/4/8 旧资格、七列 LP、常数 Q32 均不重放。

## 固定来源与目标

原 12D 实际结果已发表于 d3099e89bafb2556159be05a16d3f5c0d82f97e7：RESULT 67269 B / dbaa22e4d9810a89d978d3c6a524fca8bb27443784197e17795cefd888517d92。FEATURE 31736 B / 9eb180178edc000d92eeac359163cddc219b8a6e77ba0dabba47b318f9877124；其独立实际 binding 867 B / b07a3da4847e74e97ef4bb7817e2dedfd7bf714c6151a16ca1c3b82c58298ef7。

原顺序是 initial_baseline、mean600、full_root600、raw_selected600、cv_n1_600、cv_n2_600、same_mu600。all-mean 是两个状态都选 mean600，不能误作 initial_baseline 或被消元后的零向量。P1078、C512、η5、ε1/512、全部2048 hard与512 raw均保持。

原 W* 在 state0 纯 mean；state1 的 full 权重 θ=36989144014054156088/207114912879008836611，mean 为 1−θ，其余为0。新入口重新准入同一个实际 packet/FEATURE，再检查保存的 D/N/M/basis 证书；不搜索 basis，不调用 Bareiss/Cramer，不凭旧 passed 字段放行。

## 舍入证明

Q=2^32，q=floor(Qθ)。新 Wq 在 state0 不随机，在 state1 按 q/Q 选 full、其余选 mean。令 α=q·207114912879008836611/(Q·36989144014054156088)，则0≤α≤1，且十四个坐标均满足：
Wq = α W* + (1−α) Wmean。

state0 两端都为 mean；state1 full 坐标为 αθ=q/Q，mean 坐标由和为1得到。源又逐十四坐标检查整数交叉乘恒等式。全 hard/raw 行与块边界均为同一固定分区权重的仿射函数，所以两个已验证端点可行才推出舍入点可行。代码仍直接核舍入点全表。q=0只是 all-mean 回退，不自动带来额外严格改善；固定实际入口要求0<q<Q及真实 strict-gain 条件。

线性目标满足 Φ(Wq)−Φ(W*)=(1−α)(Φ(Wmean)−Φ(W*))≥0，最后一步依赖原最优证书。Q32 点可能不再是顶点；本包明确不宣称它最优，也不搜索别的 dyadic 解。

## 新可行性接口

verifyConditional12Weights 先复用 checkConditional12Problem，要求正分母、两块各7个非负整数、各块之和等于分母。没有 basis/dual 输入；结果固定 optimality=not_claimed_given_weights、basis=null、dual=null。原最优性检查器一字不改。

每个合法权重点完整检查2062矩阵行、512 raw行、512 ratio行，共3086行。即使 hard/raw失败仍算全部比值。原证书、all-mean、Q32三点共9258行，三阶段各有原65536bit/工作帽和同一个20秒 deadline；没有新determinant或basis尝试。保存首错、部分工作和各阶段结果；失败不发 capability。

每个 μ 分母为同一个正 baseline moment，最大比值用全整数交叉乘比较。若 r=max Mq/Mbase<1，则 (1−r)/5≤最坏CE增益≤(1−r)/(5r)。原 normalized MAC 与 raw MAC 分开，不用一个代替另一个。

## 有限费用与位界

原每系数严格小于2^2120，权重分母/分子沿原25469bit帽。14项dot的保守幅度小于2^27593，ratio交叉乘及其它有符号比较低于2^55200；逐primitive仍经过原65536bit预约门。新floor参数限128bit；凸组合交叉乘只再增加约200bit，未出现13阶det或新消元。解析先要求canonical decimal、每项≤8000字符、总25项≤200000字符，再作BigInt和25469bit检查；该转换自身也在65536bit范围内。

四个12D工作实例是一个既有数据准入加三个验证阶段，逐实例原帽不变，全部共享20秒。旧seven admission的独立计数完整保留；新代码没有调用其solver。新固定三文本hash合计76610 B，门131072 B；原expected/FEATURE准入另计55517 B/131072 B。所有六输入合计1255657 B。各阶段原integer_ops≤1000000、integer_checks≤1500000、gcd_steps≤750000；这些是拒绝上限，不保证任意输入在时间内成功。

12新资格使用10个直接work实例，另一次有意坏binding的入口拒绝，最多16直接实例、20秒。六次固定小矩阵构造不是模型；其常量构造费用独立，逐次最多512个小BigInt primitive（总≤3072），不冒称已进入work计数。四次完整给定权重返回共104行，另有一次exact_rows帽的第1行尝试。预期9个成功建立的selector、15个指定异常、4个可行性返回对象（2可行、2不通过），都是待实际核的预期；本包没有填通过。输出各2MiB帽，合并入口也2MiB。合并入口只新12资格→一次固定表验收；两段各20秒，无新H。

## 请求与整策略接口

createRequest 只接受本进程 WeakMap 中由完整验收发出的原 capability。序列化副本或伪造对象不被接受。入参是原请求128个 little-endian float32的512字节，先复制，再只读第64坐标四字节；只接受+0、−0、1，完全不接收ID/label/target、也不先运行encoder。原producer已绑定x[64]为公开visibility；认证范围仍限明确提供visibility mask的prototype。

state0 dispatch 的ticket必须为null，直接调用一次完整mean策略；state1接受外部条件均匀整数ticket∈[0,2^32)，ticket<q选full，其余选mean。一次请求首次dispatch即被消耗；无效ticket或回调抛错也不允许换ticket重试。完整generator/actor及18参数/3buffer的来源取原已冻结bundle，深复制后冻结；没有层间混合、参数插值或先跑两网络再选。

选择器私有快照保留512字节和sha；回调得到冻结的512元素字节数组及原位值。此处只验证visibility坐标，不代替其余输入字段的既有准入。每个成功建立的请求记512B typed copy、512B hash input，另外分配512个数值元素；feature读取4字节。回调返回仅表示JavaScript调用返回，即使返回Promise也不证明模型/decoder完成。

外部ticket的真实均匀性、加载时完整参数/输入身份、内部真实路由law、owner结束和全部物理成本仍需原执行链承担。本包0内部RNG/encoder只描述选择核自身，不把回调内部工作计成0。保存表很小的slack不覆盖未经计量的ticket/加载/调度费用。

## 新资格的手算依据与旧结果边界

小矩阵有两个状态/两个上下文，baseline moment均10，state0 mean/full为8/6，state1为8/4。两vertex的状态系数是(3,1)/(1,3)。测试点state0纯mean、state1 full=1/4：均匀目标15/2、最大ratio31/40、pixel最大残差−1/4。给定权重的可行性不依赖任何basis等式。

pixel的紧行沿该射线为−4+12θ≤0。因此θ=1/3向Q32下取整q=1431655765余1通过；上取整使该行严格正而拒绝。另单改raw行得到matrix可行但raw失败。其余新例核domain、canonical整数、失败计费、state0无ticket、state1两侧边界、输入快照、单次失败、伪造cap与坏binding拒绝。

旧40项worker、音频caller以及旧v9失败不因本包改变；历史validation/test曝光不抹除，也未创建新评估runtime。最终结论只关于冻结binary64有限表与一次公开bit的完整策略选择，不外推端到端神经最优、总体泛化或全模态部署。
