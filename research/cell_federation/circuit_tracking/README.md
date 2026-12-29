# 有界漂移映射的异步 Circuit 跟踪

日期：2026-12-27，America/New_York。本交付独立于原固定映射的七项 gain tests，未修改根工作树或生产代码。

**结论：在共同状态空间上，统一严格收缩、有限读取延迟、公平更新、固定点漂移及实际更新误差界，可控制对移动固定点的跟踪误差。共同收缩不意味着共同固定点，也不意味着状态收敛到一个静止值。**

本次新执行包含 5 个满足假设的构造、3 个故意违反必要假设的反例，共 232 次 transition、240 行完整状态。全部数学量由 Python 标准库 Fraction 精确计算。它们检查证明索引和边界，不是用户数据、模型训练、真实 Cell 增益认证或 BP 速度比较。

## 1. 状态、时间和执行合同

有固定有限个坐标块 i=1,...,m，各为有限维赋范空间。选择固定正权重 w_i，定义
\[
\|x\|_w=\max_i\frac{\|x_i\|_i}{w_i}.
\]
共同域 \(\mathcal C=\prod_i\mathcal C_i\) 非空、闭合，因而在此范数下完备。域可以有界或为整个有限维空间。乘积结构保证不同时间的合法坐标拼成的 mixed read 仍在域内。

每个整数 t>=0 的 \(F_t:\mathcal C\to\mathcal C\) 满足同一非负分块上界 A：
\[
\|F_{t,i}(u)-F_{t,i}(v)\|_i
\le\sum_jA_{ij}\|u_j-v_j\|_j,\qquad
\alpha=\max_i\frac{\sum_jA_{ij}w_j}{w_i}<1.
\]
参数、拓扑和输入变化必须体现为同一空间上的映射序列，并满足共同 A、w。Banach 定理给出每个 \(F_t\) 的唯一固定点 \(p_t\in\mathcal C\)。另假定对全部时间，
\[
\|p_{t+1}-p_t\|_w\le\delta.
\]
不能只从几条观察轨迹的经验最大值宣称此统一界。

**Transition k 把 \(x_k\) 变为 \(x_{k+1}\)，实际调用当前映射 \(F_k\)。** 对更新集合 \(U_k\)，
\[
x_{k+1,i}=
\begin{cases}
F_{k,i}(x_{\tau_{i1}(k),1},\ldots,x_{\tau_{im}(k),m})+r_{k,i},
&i\in U_k,\\
x_{k,i},&i\notin U_k.
\end{cases}
\]

条件：

1. 固定整数 H>=1、D>=0。任意 H 个连续 transition 的更新集合并集包含全部坐标。
2. \(k-D\le\tau_{ij}(k)\le k\)，允许同次更新各输入块来自不同时间，禁止未来读取。
3. \(\|r_{k,i}\|_i/w_i\le\varepsilon\)。未更新坐标精确保留；额外后台改写须另纳入模型。
4. 实际状态、读取历史、扰动后的新状态均留在共同域。未扰动映射的域不变性不自动保证扰动后仍在域内。
5. 初始 D 步若允许负时间读取，须实际提供 \(x_{-D},...,x_{-1}\in\mathcal C\)。证明从 t>=H+D 开始，此后不引用负时间误差，也不要求定义负时间 p。本实验启动读取全部夹到时间 0，没有虚构 prehistory。

本定理无需样本独立性。自适应在线映射也须沿实际全路径满足条件；统计平均误差不自动成为确定性路径保证。

## 2. 最近更新推导及索引

令
\[
L=H+D,\quad e_t=\|x_t-p_t\|_w,\quad
B=(H+\alpha D)\delta+\varepsilon.
\]
则对 t>=L，
\[
\boxed{e_t\le\alpha\max_{t-L\le s<t}e_s+B.}
\]

任取坐标 i。公平性保证到时间 t 的最近更新 transition \(k_i\) 满足
\[
t-H\le k_i\le t-1.
\]
之后未更新，故 \(x_{t,i}=x_{k_i+1,i}\)。该次读取时间满足
\[
t-L\le k_i-D\le\tau_{ij}(k_i)\le k_i\le t-1.
\]
t>=L 保证所用 e 从时间 0 起有定义。

记 \(E=\max_{t-L\le s<t}e_s\)。逐读取块有
\[
\frac{\|x_{\tau,j}-p_{k_i,j}\|_j}{w_j}
\le e_\tau+\|p_\tau-p_{k_i}\|_w
\le E+D\delta.
\]
mixed read 不必等于某个整状态 \(x_s\)：逐块界与乘积域已足够。应用共同增益界，
\[
\frac{\|F_{k_i,i}(\mathrm{read})-F_{k_i,i}(p_{k_i})\|_i}{w_i}
\le\alpha(E+D\delta).
\]
加上更新误差和未更新期间的固定点漂移，
\[
\frac{\|x_{t,i}-p_{t,i}\|_i}{w_i}
\le\alpha(E+D\delta)+\varepsilon+(t-k_i)\delta
\le\alpha E+(H+\alpha D)\delta+\varepsilon.
\]
对 i 取最大值得证。

这里是 H，不是 H-1。即使 H=1、D=0，transition k 执行 \(F_k\) 后，误差仍与 \(p_{k+1}\) 比较，须计入一次漂移。异步未更新坐标的漂移由最后一项覆盖。

## 3. 滚动正超额收缩与长期半径

定义
\[
c=\frac{B}{1-\alpha},\qquad z_t=(e_t-c)_+.
\]
于是
\[
z_t\le\alpha\max_{t-L\le s<t}z_s,\qquad t\ge L.
\]
再定义滚动包络
\[
M_t=\max_{t-L+1\le s\le t}z_s,\qquad t\ge L-1.
\]
新进入窗口的 z 不超过 \(\alpha M_t\le M_t\)，故 M 单调不增；接下来 L 个新值均不超过 \(\alpha M_t\)，因此
\[
\boxed{M_{t+L}\le\alpha M_t,\quad t\ge L-1},\qquad
\boxed{\limsup_{t\to\infty}e_t\le c}.
\]
若 \(M_{\rm init}=\max_{0\le s<L}(e_s-c)_+\)，则
\[
e_t\le c+\alpha^{\lfloor t/L\rfloor}M_{\rm init},\quad t\ge0.
\]
alpha=0 时初始块采用 \(\alpha^0=1\)，以后正超额界为 0。初始化块的实际误差吸收启动历史，不作负时间固定点假设。

**不能推出 \(e_{t+L}\le\alpha e_t\)，也不能推出 e_t 单调下降。** 第 5 节有完全合法的精确反例。

## 4. 映射漂移与参数版本延迟

若同一域、范数及完整时间段上，
\[
\sup_{x\in\mathcal C}\|F_{t+1}(x)-F_t(x)\|_w\le\nu,
\]
则
\[
\begin{aligned}
\|p_{t+1}-p_t\|_w
&\le\|F_{t+1}(p_{t+1})-F_{t+1}(p_t)\|_w\\
&\quad+\|F_{t+1}(p_t)-F_t(p_t)\|_w\\
&\le\alpha\|p_{t+1}-p_t\|_w+\nu.
\end{aligned}
\]
所以可选 \(\delta=\nu/(1-\alpha)\)，得到
\[
\boxed{c_\nu=
\frac{(H+\alpha D)\nu}{(1-\alpha)^2}
+\frac{\varepsilon}{1-\alpha}}.
\]
这是实际固定点一步差的上界，不是要求任意人为声明的 delta 都必须小于它。若另有更紧、已证明的 delta，可使用更紧值。

对本实验的盒域仿射差
\(F_{t+1}-F_t=\Delta A x+\Delta b\)，\(|x_j|\le Rw_j\)，精确 sup 为
\[
\max_i\frac{|\Delta b_i|+\sum_j|\Delta A_{ij}|Rw_j}{w_i}.
\]
周期构造枚举完整周期覆盖全部时间；线性漂移构造 A 恒定、映射差恒定。有限输入抽样不能代替此 sup。

### 旧参数版本：仅推导，未新增执行样本

若 transition k 的某坐标实际调用 \(F_{k-r}\)，\(0\le r\le P\)，所有版本属于同一映射序列／状态域，连接版本的每步 sup 变化均至多 nu，则
\[
\|F_{k-r}(\mathrm{read})-F_k(\mathrm{read})\|_w\le P\nu.
\]
把它并入更新误差：
\[
\varepsilon_{\rm eff}=\varepsilon+P\nu,\qquad
c_P=\frac{(H+\alpha D)\delta+\varepsilon+P\nu}{1-\alpha}.
\]
若固定点漂移也由 nu 控制，
\[
c_{P,\nu}=
\frac{(H+\alpha D)\nu}{(1-\alpha)^2}
+\frac{\varepsilon+P\nu}{1-\alpha}.
\]

P 是定义好的映射序列版本步数，不是未经转换的墙钟延迟。所有使用的旧版本须有定义；没有负版本时要求 \(r\le\min(P,k)\)。平均输入误差和版本字符串均不能证明 sup 界。本轮轨迹全部调用当前 F_k；此版本延迟推论明确未测。

## 5. 保留的反例和锐性边界

### 5.1 共同收缩仍可有不同固定点和二周期

共同域 [-2,2] 上，
\[
F_{\rm even}(x)=x/2,\quad F_{\rm odd}(x)=x/2+1.
\]
两者收缩率均 1/2，固定点分别 0、2。从 \(x_0=4/3\) 开始，精确交替
\(4/3,2/3,4/3,2/3,\ldots\)，没有静止极限或共同固定点。

它满足本定理：delta=2、H=1、D=0、epsilon=0，c=4，实际 \(e_t=4/3\)。较松跟踪界与周期行为不矛盾。

### 5.2 合法延迟否定单点“每 L 步收缩”

取 \(F(x)=x/2\)，H=1、D=2、delta=epsilon=0、x_0=1。六次读取时间：
\[
0,1,2,1,4,4.
\]
状态：
\[
1,\tfrac12,\tfrac14,\tfrac18,\tfrac14,\tfrac18,\tfrac18.
\]
L=3 时，\(e_6=1/8>\alpha e_3=1/16\)，而 \(M_3=1/2,\ M_6=1/4\)，满足滚动界。这是合法定理用例，同时是错误单点表述的反例。

### 5.3 公平性不能省略

二维 F(x)=x/2，只更新坐标 0，初态 (1,1)。坐标 1 永远为 1，误差不趋零。记录标为 fairness 失败，不计作符合定理的轨迹。

### 5.4 有限读取延迟不能省略

F(x)=x/2，每次更新都读 x_0=1。之后状态永远为 1/2，延迟随时间无界。保留违反所声明 D=1 的全部记录。

### 5.5 共同收缩不能替代有界漂移

\(F_t(x)=x/2+2^t\)，域 R，各映射收缩率仍为 1/2，固定点 \(p_t=2^{t+1}\)，不存在有限统一 delta。从 x_0=0 开始，
\[
x_t=\tfrac23(2^t-2^{-t}),\quad
e_t=\tfrac43\,2^t+\tfrac23\,2^{-t}\longrightarrow\infty.
\]
有限轨迹逐行核对公式；无限结论来自解析表达式，不来自延长实验。

### 5.6 同步标量特例可达到半径

H=1、D=0、alpha=1/2、delta=1/16、epsilon=1/32，
\(p_t=t/16,\ F_t(x)=p_t+(x-p_t)/2\)，更新误差恒 -1/32，
\(x_0=-3/16\)，共同域 R。则
\[
x_t-p_t=-3/16,\quad
c=(\delta+\varepsilon)/(1-\alpha)=3/16
\]
对所有 t 精确成立。这个特例不能普遍删掉漂移项、误差项或减小半径；未声称一般 H、D 常数都最优。

## 6. 本轮新执行

run_id 为 **f83-drift-tracking-mac-20261227T190204.462000Z-e47cf048**。

Mac Python 3.9.6，于 2026-12-27 19:02:04.461691 UTC（纽约 14:02:04.461691）开始。生成器 durable job **1a2b8e1a0b8-49c7-b2a**，权威终态 succeeded、exit 0，stderr 为空。生成、精确检查及写到 SUMMARY 的记录耗时 36,061,625 ns；非性能基准，不含服务传输与后续收据写入。

| 构造 | transition | H,D | alpha | delta | epsilon | 精确半径 |
|---|---:|---|---:|---:|---:|---:|
| 三块时变、mixed read、轮流更新 | 96 | 3,2 | 1/2 | 1/64 | 1/256 | 17/128 |
| 达到半径的线性漂移 | 64 | 1,0 | 1/2 | 1/16 | 1/32 | 3/16 |
| 零增益与未更新坐标 | 24 | 2,3 | 0 | 1/8 | 1/64 | 17/64 |
| 单点表述反例，全部假设成立 | 6 | 1,2 | 1/2 | 0 | 0 | 0 |
| 不同固定点的二周期 | 8 | 1,0 | 1/2 | 2 | 0 | 4 |
| 不公平反例 | 12 | 声明2,0 | 1/2 | 0 | 0 | 不适用 |
| 无界延迟反例 | 12 | 声明1,1 | 1/2 | 0 | 0 | 不适用 |
| 无界漂移反例 | 10 | 声明1,0 | 1/2 | 声明0 | 0 | 不适用 |

前五项的所有可检查跟踪不等式、滚动收缩和瞬态界成立；后三项保留失败假设，不会把“预期反例通过”称为满足定理。每项 JSON 保留全部映射、固定点、更新坐标、逐块读取时间、误差、状态、边界与 slack，没有删掉不利时间点。

第二进程 verify_results.py 不导入生成器，从全部保存的矩阵、状态和读取索引重算。durable job **1a2b8e1c794-49c7-b2e** succeeded、exit 0，**1,989 项算术／一致性断言全部通过**，覆盖 240 行状态和 232 次 transition。这是同一作者的另一实现／进程，不是独立作者审阅，也不是 1,989 个独立科学样本。

## 7. 文件与复现

- experiment.py：构造、精确状态推进与全部结果；标准库，无 numpy，无未来特性导入。
- verify_results.py：单独实现的原始结果回放。
- results_mac_v1/PLAN.json：运行前冻结的构造、调度、源码身份。
- results_mac_v1/trajectories/：8 份完整轨迹及全部反例。
- results_mac_v1/SUMMARY.json、RUN.json：实际结果、时间和新身份。
- results_mac_v1/ARTIFACT_INVENTORY.json：生成器结果清单，排除自身。
- EXACT_REPLAY_CHECK.json：第二进程核查。
- THEOREM.json：机器可读公式、假设及适用范围。
- PROCESS_RECEIPTS.json：两个新远端进程的 launch/status/stdout/stderr 原件。

在此目录执行，使用新输出路径：

~~~sh
python3 experiment.py --output results_reproduction
python3 verify_results.py --results results_reproduction --output REPLAY_reproduction.json
~~~

已有输出拒绝覆盖。无需外部数据、权重或网络；数学部分全为有理数，计时与进程身份只作来源记录。

## 8. 对持续在线 Cell 的意义与边界

这是缓慢、受约束地改变映射后，状态仍可跟踪移动工作点的一种充分条件。漂移越大、调度越慢、读取越旧、增益越接近 1，保守半径越大。它没有把状态半径自动转换成任务损失或有用工作收益，后者需要额外已验证关系。

实际接线仍须证明：固定最大槽位及共同空间、坐标和单位、实际 Cell 增益、执行参数版本、域不变性、漂移 sup、最差读取延迟、公平调度与更新误差。活跃拓扑可变化，但不能因此改变状态维数／坐标语义或违反共同界。永久停更的槽位不自动满足 H 公平性。

本结果不自动覆盖 HCSN 阈值跳变／reset、无限维扩容、未受控的持续训练、任意编辑器、语义质量或生产准入。旧版本推论仅在第 4 节额外条件下成立且本轮未测。没有宣称新模型、foundation 能力、BP 替代或训练速度优势。
