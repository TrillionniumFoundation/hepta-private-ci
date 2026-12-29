# Secondary 单 law：全 η 的 Q64 Bellman 外上界

状态：冻结前设计，尚未执行。本文件不改写固定 η=1 的 q1、其失败或成功工件、旧共同策略证明、旧概率 law 或原预算。执行仍须 root 完整审阅本源码和协议，并单独保存批准记录。

## 1. 本轮问题及现有缺口

同一个 archived_independent 源 law、396 节点、437 条受控边、1453 个合法 node/action。原目标为

J(π)=E[R]−CVaR_0.95(−R)/4−E[N]/100。

三个原预算分别要求 mean≥E6 mean、CVaR≤E6 CVaR、calls≤E6 calls=7。增益参照始终是本 law 自己的 root SUBMIT_0，记为 J_root；E6 只供预算，不能把相对 E6 的改善计成本轮 root 相对增益。

已完成的固定 η=1 q1 没有找到严格正增益策略，且该固定 hinge 子问题的上界约为1.42e−15。这个上界不覆盖其他 η。本轮重新证明完整 η 覆盖，再计算一个不要求 mean/calls 预算、也不逐策略施加 risk 行的较大策略类上界。若它为正，只给出外上界，不能据此报告存在正容量。

计算是新的有限时域 Bellman 上界递推，必须计作新的 backward bound passes。它不是 LP、模型/BP、世界采样、完整策略 PMF 传播或旧 DP sweep 的重跑。

## 2. 原始材料的固定身份

十个运行输入包括原 q1 的七项原输入，以及 q1 SOURCE、PROTOCOL 和已完成 RESULT。原七项是概率源码、SUPPORT_INPUT ZIP、POTENTIAL_Q1 ZIP、共同 Q1 RESULT/FRACTIONS、旧 NDU RESULT、共同完整 history 范围证明。

运行复用 q1 的 unpack_potential、bind_graph、bind_baselines 原函数。原 SOURCE 只以固定字节导入为非 main 模块；不调用其 run、LP、candidate、PMF 或旧 sweep 函数。

完整绑定包括：

- SUPPORT_INPUT 原 manifest 和全部29成员；
- 原 closure 的833个精确标量、396 state/fee/tick、437边；
- 原 secondary 规则：每一保存概率按原 F64 精确有理数解释，再除以该行精确总和；不改成 primary 概率；
- 两 law 分别的792个终端 posterior，以及已保存437个 rho 加权边残差；
- 原已保存可达性和无 state+fee alias 的源资格；
- 旧 E6 PMF 只解码一次；root 只从当前源 node0/action4 的两个终端原子直接计算一次；
- mean/CVaR/calls/J 与旧共同 Q1 的完整有理数字典、旧 NDU SHA/Q64 一致；
- q1 已完成、输入 after 门通过、选中 own-root、零 actual/hinge 增益；其四项 root 指标重新与本次来源绑定的值相等。

这仍是既有已曝光 law，不是新的 holdout。零 rho 加权残差不等于两个转移核相等，本轮也不使用“路径 TV 很小”的错误推论。

## 3. 完整 canonical history 的条件合同

本轮针对源模型中的 randomized history 策略类。固定受控核 T(v'|v,a) 必须仍是给定完整 canonical history 和动作后的条件核；终端 K(R|v,a) 必须仍是给定该完整 history 和终端动作后的条件核。策略可有独立内部随机化、记忆和不同历史下不同的动作概率。

原有限 DAG、经验聚合表或本轮数值绑定本身，均不能证明真实世界满足这一条件充分性。它是沿用的源模型合同。若添加能预测当前 episode 未观测环境/label 的新观察，条件核可能改变，本轮上界不自动覆盖。

对给定 history，当前节点/动作的条件收益和后继核由该合同确定。因此后面的 Bellman 动作上界可以逐 history 归纳，无需先把两 law 分别 Markov 化。这里只有一个 law；并未构造共同两 law 控制器，也未宣称159参数可实现。

## 4. 为什么 η 只需来自有限损失支撑

令 L=−R，α=19/20，

H_η(π)=η+20 E_π[(L−η)_+]；
CVaR(π)=min_η H_η(π)。

每个策略的终端损失支撑都包含于集合 S：对全部396节点、全部合法终端动作0/4/5，取原终端核中严格正概率原子的 loss，去重排序。某个节点即使对某策略不可达，保留其原子只是扩大 S，不破坏覆盖。

有限支撑概率分布的 H_η 是连续分段线性凸函数。至少一个最小值可在该分布的支撑原子处取得，包括最优区间端点的情形。因而总能选取一个 η*∈S，使 H_η*(π)=CVaR(π)。

对任意 η，都有 H_η(π)≥η。若原 risk 预算可行，即 CVaR(π)≤C_E6，则所选 η*≤C_E6。因此

E={η∈S:η≤C_E6}

覆盖所有原可行策略的某个最优 hinge 参数。本轮完整派生 E，不能沿用只适用于 primary 的旧276项筛选。运行若 |E|>512，按冻结资源合同失败，不截断、不抽样、不自动换界。

ETA_COVERAGE 保存全部 S、每个原子的首个正概率来源、精确 C_E6、被纳入和被 cap 排除的每一项。原 cap 保留来源中的精确浮点有理数，不能擅自替换为21/20。

## 5. 固定 η 的真实标量目标

定义固定 hinge 增益

G_η(π)=E[R]−5E[(−R−η)_+]−E[N]/100−η/4−J_root。

当 η 为该策略 CVaR 的最小点时，G_η(π)=J(π)−J_root。其他 η 只有 G_η≤J−J_root，故单个 η 上界不能独自覆盖真实 CVaR 目标。

每个动作都产生一次 inclusive logical call，成本1/100。终端 reward 已包含原累计 fee，不能在 continuation 再扣一次 fee。−η/4−J_root 是整个 episode 的常数，只放在唯一终端动作一次。

这由 finite DAG 保证：每次 continuation 严格把 tick 增1，tick0到6，tick6没有 continuation，所有完整 episode 必在至多7次动作后终止。对任何合法策略终端质量为1。因此把全局常数按终端质量加一次恰为原常数；若把它加在每个节点，会造成错误的时间依赖目标。

## 6. Q64 上界递推

令 Q=2^64。保存的是整数 U_v，表示上界 U_v/Q，不是浮点数或实际参数。

逆节点顺序，对每个合法动作计算精确 Fraction：

终端 a∈{0,4,5}：
A(v,a)=Σ_(r,p) p[r−5(−r−η)_+]−1/100−η/4−J_root。

Continuation：
A(v,a)=−1/100+Σ_w T(w|v,a) U_w/Q。

然后

q(v,a)=ceil(Q A(v,a))；
U_v=max_(a legal) q(v,a)。

每个 action value 的有理数算完以后才向上取整。程序核对
(q−1)/Q < A ≤ q/Q，
不会在概率或乘积中先作近似舍入。每个 node 上界再取全部合法动作的最大值。

在 η=1、root SUBMIT_0 上，原基线满足 CVaR=H_1=1，调用数1，因此原表达式精确为零。程序先在有理数层核零，再取 ceil；不把分开舍入的 J_root 与回报相减，也不强行把根的最大值置零。其他动作若仍有正上界，根上界必须保留为正。

所有 U_v 以十进制整数**字符串**存储，避免经过 JS Number 丢失低位。新的有理数记录同样把 Q64 两端写成字符串；原历史记录只按原 Python 整数无损解码。

## 7. 对历史策略的上界证明

先在 terminal 节点逐动作成立。对任意完整 history h ending at v，若选择终端动作，源条件核给出的 G_η 后续贡献正是 A(v,a)，且≤U_v/Q。

若选择 continuation，归纳假设保证每个后继 history 的后续贡献≤U_w/Q。由同一条件转移核，
当前后续贡献≤−1/100+Σ_w T(w|v,a)U_w/Q=A(v,a)≤U_v/Q。

随机化是这些逐动作上界的凸组合，仍≤U_v/Q。有限 DAG 逆向归纳到 root，得到对任何合法 randomized history 策略

G_η(π)≤U_root(η)/Q。

这里不需要 mean 或 calls 的约束；删去这些约束只扩大被界定策略类。risk 只用于第四节证明 η 覆盖，未声称 Bellman 最大动作自动满足 H_η≤C_E6。

若记实数、无预算 fixed-η Bellman 最优值为 V_v，则每次 ceil 的误差<1/Q。另作逆向归纳可得
0≤U_v/Q−V_v < (7−tick(v))/Q。
源真实预算容量与这个无预算 V_root 仍不同。这一统一量化宽度不允许把一个正 U_root 直接改判为零。

## 8. 独立逐动作核验

递推器用原 terminal_atoms 列表；核验器不调用该列表或生成器的 terminal-value 函数，而从原 fee f、posterior p 显式写条件均值和 hinge：

STOP：
mean=−f；hinge=(f−η)_+。

SUBMIT0/1：win 分别为1−p或p，
mean=2win−1−f；
hinge=win(f−1−η)_+ +(1−win)(f+1−η)_+。

终端逐列核
U_v−Q[mean−5hinge−1/100−η/4−J_root]≥0。

Continuation 逐列核
U_v+Q/100−Σ_w T(w|v,a)U_w≥0。

每 η 必须核全部1188个终端动作、265个 continuation，共1453条原始动作不等式。另用 divmod 的独立整数上取整形式重新求每动作 ceiling，核所有396个 node max 与保存 U 一致。保留最小精确 slack 和对应 node/action；完整 U 与原图足以让另一个验证器重新展开全部列。

“独立公式”指同次程序中的分离数学表达式与完整逐列检查，不冒称另一个执行器或 peer 已经独立重算。后续 root 若另写原字节 verifier，应单独登记成本和资格。

## 9. 全 η 合成及结论门

只有 E 完整、每个 η 的全396节点和1453动作均核验、所有输入和控制文件 after pin 通过后，才形成

U_global=max_(η∈E) U_root(η)/Q。

任何原三预算可行策略 π 可选第四节的 η*，所以
J(π)−J_root=G_η*(π)≤U_global。

原 root SUBMIT_0 本来可行且增益0，给出容量下界0。因而最终可信区间是 [0,U_global]。在 η=1 时，root SUBMIT_0/action4 的增益精确为零；STOP 是 action0，不能把两者混称。

- 若 U_global=0，则在本源模型/观察合同/原三预算内，secondary 单 law 严格正增益容量为零。
- 若 U_global>0，则只保留正外上界；本轮没有任何正增益策略见证。
- 若任何来源、完整性、资源或数值精确门失败，则 global=null；已算前缀不是全域结论。

不从 root 所属 η 的局部结果、绝大多数负界、某个固定 η 零界或四舍五入显示零推导全域零。

## 10. 独立 law 识别信号的含义

若本轮得到零容量，则只识别 law、并在给定该 law 后与本 episode 原环境条件独立的额外信号，无法创造该 law 的原目标严格正增益。固定 law 后，信号只是选择或随机化原合法 history 策略；第七节已覆盖这个较大类。

这不否定带来当前 episode reward 相关新信息的观察，也不覆盖改变预算、目标、fee、调用价格或环境条件核的任务。这些必须另定义，并计信息采集和执行成本。若本轮上界仍正，关于 secondary 真容量及新信号的可行性都不能据此闭合。

## 11. 工件、计数与失败保留

每个完成 η 先把完整396整数向量和证书写入本任务专有 jsonl 并 fsync，再进入下一点。固定8点一组生成 gzip（mtime0）；末组允许不足8点。保留原 jsonl 与 gzip 两种原字节，gzip不是以覆盖前缀换节省空间。

保存精确源图、合法动作表、全支撑覆盖、每η摘要、块清单、before/after、环境/资源和分项成本。软失败尽可能 flush 已完成组并保存当前部分 U；硬 kill 可能只留下已落盘前缀，由原 durable job 终态判定，不自动换 key 重试。

最大512个 η：
- 512次新 backward bound pass；
- 202752个 node Q64 words；
- 743936次生成动作 ceiling；
- 743936次独立动作不等式；
- 202752次独立 node max 相等检查。

LP/新世界/模型/梯度/新完整策略PMF/原生权重写入均为0。来源 E6 保存PMF解码1次，root原终端2原子直接指标1次；1188次来源 terminal-kernel 提取另计，不混称完整 PMF 传播。

固定 /usr/bin/python3 -I -S，使用标准库 Fraction，无包安装。CPU软/硬45/50秒、AS1GiB、alarm60秒；H请求75秒/CPU100%/512MiB/nice19。记录 getrlimit、affinity、nice 与源运行计时；H请求不是独立运行中 cgroup enforcement 证明。

每文件（gzip解压后亦然）最多8MiB，全部产物最多64MiB；有理分子/分母最多65536bit、Q64整数最多256bit。达到限制即失败，不以换后端、放大预算、截断 η 或提高容差消除失败。

## 12. 复现顺序

源码、证明、协议原字节冻结 → root与peer静审 → 独立批准记录 → stable request一次启动 → 全before门 → 原图/基线绑定 → 支撑枚举 → 全η生成及独立动作门 → 全after门 → 原结果/块原字节回收 → root独立审计或公开派生。

本文件冻结时处于源码/协议阶段。没有新 Bellman、LP、PMF、world 或模型执行；不能提前把上述条件命题记为实测结果。
