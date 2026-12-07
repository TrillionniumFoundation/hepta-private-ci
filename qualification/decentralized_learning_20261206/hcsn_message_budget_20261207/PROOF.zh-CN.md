# HCSN 有向消息量化、过期与有限 40 步误差证书

## 结论及适用对象

本候选给出了原 HCSN 消息切口上的可回放误差预算。比较双方为：

1. 已封存的原 NumPy FP32 稠密反馈轨迹 \(\widehat x_t\)，其 Thomas / escape / reset 步骤已经与原生 Rust 实现逐位对应，并有逐路径的完整局部缺陷 \(\eta_{i,t}\)；
2. 从相同精确初态出发、使用相同已存 FP32 参数与输入作为实数锚点、对外部 Cell 消息作规定量化及过期处理的**精确实数**非线性轨迹 \(x_t\)。

本候选没有执行一个新的、带网络通信及浮点解码器的原生反事实系统。因此已有 \(\eta_{i,t}\) 只在原实际轨迹上使用；它不是对任意新轨迹都成立的浮点舍入常数。

固定的 63 组协议全部完成；独立 Fraction / Decimal 实现核验 241,920 条状态更新上界与 756 条最终读出上界。初始候选位宽集合中，无过期的 20 / 24 / 32 位以及抽象 exact 模式通过两项描述性门限。随后单独冻结的精确有理分析证明：对同 12 条轨迹、40 步以及相同语义量化契约，**所有整数位宽 \(b\ge18\) 都足够**。18 位结论来自充分不等式，不是“实际安全位宽的最小值”。

所有已测试 \(P\ge2\) 周期持有及最大消息年龄 \(D\ge1\) 的误差证书均未通过这两项门限，包括 exact 消息。这是当前上界未能认证，不是反事实轨迹必然失稳或任务失败的证明。

## 1. 固定来源、协议及观测范围

基础候选：

- 原生 population port：[PR 8077](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8077)，提交 `97605d7faa9f945edb5fa809ed3662b792993662`。
- 真正非线性闭环及源锚点核验：[PR 8078](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8078)，提交 `fd29c60b50bd730042a8ebcd3f3a63615504ad11`。
- 原算术后端来自提交 `951e6f06b6b5a0595a3714df7767426f8e71c546` 的 `qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py`，文件 SHA256 `fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696`。

三个训练 parent 为 65201 / 65203 / 65209；每个只用已封存的 `train_x[:4]`，共 12 条 40 步序列，8 个 Cell，每个有 26 个 active 坐标及 2 个 age 坐标。没有新增样本、拟合、目标数组解码或任务评分。NPZ 容器会被做文件哈希，且读取其中输入和参数；“不读目标数组”不等于“不打开包含目标的训练 NPZ 容器”。

`TABLES.json` 仅提供已固定物理量、reset 及 feature 字节；本次实际参数来自 `CAPTURE_RESULT.json` 的已核验 anchors，**没有使用 TABLES 内另外列出的 parent 参数代替它们**。独立检查确认当前三组 anchors 的 56 条外部有向边都存在非零系数。

初始协议 `PROTOCOL.json` SHA256 为 `58659f480e3ac2861e82084bbc93750a956f0bca3a9e10eb216d476d0b8e7b39`。预先指定：

- 每分量位宽 \(b\in\{8,12,16,20,24,32,\mathrm{exact}\}\)；
- 周期 \(P\in\{1,2,4,8\}\)；以及独立的任意有界年龄 \(D\in\{0,1,2,4,8\}\)；
- 每步状态半 \(L^1\) 误差不超过 \(10^{-3}\)，最终读出绝对误差不超过 \(10^{-2}\)；
- 所有结果及不通过门限的结果都保留。

这两个门限描述数值误差，不代表任务效用、模型准确率或 PoUW 资格。物理参数中的 \(h\approx0.025\) 是模型步长，未被解释为真实网络的 25 毫秒交付窗口。

### 实际消息来源

`capture-source-v1/capture.py` 在不修改原算术方法的条件下，使用 Python line observer 读取 `Network32.forward` 内实际局部变量 `y` 与 `raw`。观测点是原代码第 94 行，即 raw 已计算、tanh 尚未执行的位置。它不重算消息。每次观测同时把所有源状态位与既有 trace 比较。

实际执行为 3 个 parent 各 plain / observed 两次 forward，总计 6 次。所有最终 features、prediction、state 与旧 anchors 逐位相同；全 3,840 条原步骤帧 SHA256 仍为 `34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230`。新增 480 条网络消息记录 SHA256 为 `a1b5835a24459a5523f7573a1d679b4ff388aa5938772051b7b7e50969bd52f9`。

这是实际后端的 24 分量 feature 向量切口及 8 分量 raw 输入。按边加权的标量是对这个切口作的精确语义分解；它不是原程序已经发出的物理网络包，也不是原 FP32 matmul 的每个局部累加寄存器。

## 2. 单 Cell 的必要数学前提

沿用基础闭环证明。令 \(T(u)\) 为固定控制下的精确 active-resolvent、escape、两级 age 及 reset 的完整线性步。非负跳跃率、顶端 up 为零、reset 总和为 1，使 \(T(u)\) 非负且列随机。因此：

\[
T(u)\Delta\subseteq\Delta,\qquad
\frac12\|T(u)z\|_1\le\frac12\|z\|_1
\]

对任意有符号 \(z\) 成立，其中 \(\Delta\) 是 28 维概率单纯形。完整 age 状态下没有被证明严格的一步收缩。

真实反馈 \(\psi(r)=30\tanh(r/30)\) 满足 \(|\psi'|\le1\) 及 \(|\psi|\le30\)。原 Bernoulli rate 结构满足

\[
B(z)=\frac{z}{e^z-1},\quad B(-z)=B(z)+z,\quad -1\le B'(z)\le0.
\]

由增广 generator 的列范数及 resolvent identity，对概率状态 \(x\) 有

\[
\frac12\|(T(u)-T(v))x\|_1
\le h\beta|u-v|,\qquad
\beta=\frac{\mathrm{diffusion}}{\mathrm{top}\,\mathrm{dx}}.
\]

这些结论在参考系统所有可达概率状态上成立，不只在采样点成立。消息量化及过期会改变 raw，但 soft saturation 仍把控制限制到上述域。因此反事实参考轨迹在全程保留概率状态不变域。

原实际轨迹未被假定精确守恒。每步实际质量误差显式保留为

\[
m_{j,t}=\left|\mathbf1^\top\widehat x_{j,t}-1\right|.
\]

旧 \(\eta_{i,t}\) 包含完整 Thomas / escape / age / reset 的残差及原实际 raw、tanh、rate 算术影响；它已由两个不同实现逐条检查。仅使用 solve 残差会漏掉真实误差，基础候选已保存相关负控。

## 3. 有向边及量化契约

设固定 feature 矩阵 \(F\in\mathbb R^{28\times3}\)，外部有向边 \(j\to i\) 权重为 \(W_{ij}\in\mathbb R^3\)。定义 combined observable

\[
c_{ij,k}=\sum_{a=1}^3 W_{ij,a}F_{k,a},\quad
L_{ij}=\max_kc_{ij,k}-\min_kc_{ij,k},\quad
M_{ij}=\left|\frac{\max_kc_{ij,k}+\min_kc_{ij,k}}2\right|.
\]

对误差 \(E_{j,t}=\frac12\|\widehat x_{j,t}-x_{j,t}\|_1\)，中心化给出

\[
|c_{ij}^\top(\widehat x_{j,t}-x_{j,t})|
\le L_{ij}E_{j,t}+M_{ij}m_{j,t}.
\]

证明是减去坐标极值中点后，剩余系数绝对值不超过 \(L_{ij}/2\)。第二项绝不能在实际 FP32 质量漂移存在时直接删除。

每个 feature 的固定范围为 \([\ell_a,u_a]=[\min_kF_{k,a},\max_kF_{k,a}]\)。概率状态的 feature 必在此范围。\(b\) 位量化器有 \(2^b\) 个均匀等级，包括两端点；量化到最近等级，恰好中点时按偶数 index；解码为精确有理等级值。于是对域内所有值：

\[
|Q_b(y_a)-y_a|\le \epsilon_a(b)
=\frac{u_a-\ell_a}{2(2^b-1)}.
\]

接收 Cell 的量化 raw 输入预算为

\[
q_i(b)=\sum_{j\ne i}\sum_a|W_{ij,a}|\epsilon_a(b).
\]

self 边是本地当前精确参考 feature，无量化或过期。abstract exact 模式令 \(q_i=0\)，不为它分配有限编码成本。

原实际消息也进行了域与量化误差检查：11,520 个实际分量在 6 个有限位宽上共 69,120 项均满足契约。但是证明采用上述全域半步长，不用观测到的较小误差代替全域界。将来若使用 FP32 编码、解码、加权和或非理想网络，还需加入相应实现误差及交付条件。

## 4. 过期消息的过去状态误差

当前步 \(t\) 的边 \(j\to i\) 使用 \(s=t-a_{ij,t}\) 的源状态。原实际轨迹给出严格可计算的变化量

\[
V_{ij}(t,s)=|c_{ij}^\top(\widehat x_{j,s}-\widehat x_{j,t})|.
\]

把当前实际观测、过去实际观测、过去反事实观测及量化值依次相减，得到

\[
|c_{ij}^\top\widehat x_{j,t}-W_{ij}^\top Q_b(F^\top x_{j,s})|
\le V_{ij}(t,s)+L_{ij}E_{j,s}+M_{ij}m_{j,s}
+\sum_a|W_{ij,a}|\epsilon_a.
\]

这里状态误差与质量项都属于 **过去时刻 \(s\)**，不能错误地用当前误差或当前质量替代。所有变化量来自真实 native trace 的 before 状态；没有假定状态变化足够慢。

周期契约在 \(t=0,P,2P,\ldots\) 发送，发送当步在使用前送达，故 \(a=t\bmod P\)。任意有界年龄契约允许每条外部边在每个时刻独立地采用任意 \(a\in\{0,\ldots,\min(D,t)\}\)。这是一个假定的交付契约，尚未证明某个网络实现保证它。

把每边允许年龄上的最大值相加，构造

\[
D_{i,t}=q_i+\sum_j\max_{a\in\mathcal A_{ij,t}}
\left[V_{ij}(t,t-a)+L_{ij}E_{j,t-a}+M_{ij}m_{j,t-a}\right].
\]

self 的年龄集合只含 0。边上的 max 再求和支持边年龄不一致，因此覆盖异步情况，可能偏保守。

## 5. 逐路径缺陷为什么可以用于此比较

令 \(\widehat r_{i,t}\) 为原实际状态在**精确实数公式**下的稠密 raw，\(\widehat u_{i,t}=\psi(\widehat r_{i,t})\)。旧证书已经证明

\[
\frac12\|\widehat x_{i,t+1}-T(\widehat u_{i,t})\widehat x_{i,t}\|_1
\le\eta_{i,t}.
\]

对于新语义通信参考的控制 \(u_{i,t}\)，恒等分解为

\[
\begin{aligned}
\widehat x_{i,t+1}-T(u_{i,t})x_{i,t}
={}&[\widehat x_{i,t+1}-T(\widehat u_{i,t})\widehat x_{i,t}]\\
&+T(\widehat u_{i,t})(\widehat x_{i,t}-x_{i,t})\\
&+[T(\widehat u_{i,t})-T(u_{i,t})]x_{i,t}.
\end{aligned}
\]

第一项仍然只在旧实际状态上求值，第二项用固定控制非扩张，第三项把 kernel 差作用在**新参考概率状态**上。因此旧 \(\eta\) 的复用合法，且没有声称它是新 native 程序的统一舍入界。

由前节，\(u_{i,t}\) 位于 \(\psi([\widehat r_{i,t}-D_{i,t},\widehat r_{i,t}+D_{i,t}])\)。三个分别成立的上界可取最小：

\[
\delta u_{i,t}\le
\min\left\{60,D_{i,t},
\max_{v\in\psi([\widehat r-D,\widehat r+D])}|v-\widehat u|\right\}.
\]

于是

\[
E_{i,t+1}\le E_{i,t}+\eta_{i,t}+h\beta\delta u_{i,t}.
\]

又由非负状态及参考质量 1，

\[
E_{i,t+1}\le\frac{\mathbf1^\top\widehat x_{i,t+1}+1}{2}.
\]

取两者最小仍是有效上界。初始化两边相同，\(E_{i,0}=0\)；对 \(t=0,\ldots,39\) 归纳，形成有限时域证明。最终读出使用同一中心化法，加上原实际输出相对于实际状态精确读出公式的已核验算术缺陷。

主实现采用 Q256 向外整数区间和旧已审 Taylor exp / tanh 包络。独立实现从 IEEE32 字节恢复精确 Fraction 系数，用 Python Decimal 的正确舍入 exp 合约和 120 位精度、相邻数向外扩展复核。该实现不导入主量化 checker 或主整数区间模块。[Decimal exp 合约](https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.exp) 是明示依赖；本候选不是编译器或硬件形式验证。

## 6. 固定 63 组结果及负面结果

无过期 \(P=1\) 与 \(D=0\) 的 7 个候选逐位相同。exact 两组共 7,680 个 Q256 状态半径和全部读出界与既有闭环证书完全相同。

| 每分量位宽 | 最大状态半 \(L^1\) 上界 | 最大最终读出上界 | 两项门限 |
|---|---:|---:|---|
| 8 | 0.053630149902 | 5.521966552079 | 未通过 |
| 12 | 0.003251221836 | 0.337497202212 | 未通过 |
| 16 | 0.000213042780 | 0.022180173824 | 读出未通过 |
| 20 | 0.000023752701 | 0.002565903912 | 通过 |
| 24 | 0.000012062606 | 0.001340147350 | 通过 |
| 32 | 0.000011286318 | 0.001258750017 | 通过 |
| exact | 0.000011283274 | 0.001258430812 | 通过 |

因此初始表内“8 个通过 profile”是 \(P=1/D=0\) 两种等价契约各 4 个条目，不应当成 8 个独立新方法或 8 种有限编码。20 位只是**初始测试集合**中第一个通过的位宽。

下面列 exact 编码仍不能通过的配置；有限位宽的完整结果也全部保存：

| 契约 | 最大状态上界 | 最大读出上界 |
|---|---:|---:|
| 周期 2 | 0.007615537911 | 0.801148041611 |
| 周期 4 | 0.019127506676 | 2.008186631170 |
| 周期 8 | 0.033436656635 | 3.499175431150 |
| 最大年龄 1 | 0.013776186819 | 1.441964301439 |
| 最大年龄 2 | 0.024347092300 | 2.540781690832 |
| 最大年龄 4 | 0.039959157878 | 4.160668879075 |
| 最大年龄 8 | 0.060235488210 | 6.274546628648 |

真实消息的一步 feature 变化最大约为 \(0.014742,0.009257,0.009996\)，单边 combined observable 的一步变化最大约 \(0.0341181\)。20 位量化的各 feature 全域半步长约为 \(4.7684\times10^{-6},1.0279\times10^{-6},9.1354\times10^{-7}\)。这解释了本次预算中 staleness 项明显大于量化项；它不是任务误差或网络速度测量。

## 7. 独立后续冻结：精确充分位宽公式

完成 63-profile study 后，单独保存 `ANALYTIC_PROTOCOL.json`，未修改原协议或结果，没有新增 forward。其 SHA256 为 `aa598619a7837b9186201954ad42c9007775a82fd445ec84f114ba367e537b02`。

### 必须先排除旧 cap / branch 的偷换

旧 global 半径计算曾允许 min60 和质量 cap。不能仅因旧半径有效，就直接把它当成未截断的线性 supersolution。新 checker 从源字节精确重建 \(L,M,h\beta\)，逐 3,840 条验证实际记录 \(G_t\) 满足：

\[
G_{i,t+1}\ge G_{i,t}+\eta_{i,t}
+h\beta\sum_j(L_{ij}G_{j,t}+M_{ij}m_{j,t})
\]

以及 \(G_{i,t+1}\ge G_{i,t}\)。检查的是这个**没有任何 min 或 cap 的完整右侧**。全部通过后，才使用下一步公式。12 条旧 global 输出上界 \(C_0\) 也各自与最终 \(G\)、质量项及读出算术缺陷作精确比较。任何一个前提不成立就会中止，不能拿较小的 capped 数替代 supersolution。

### 正线性增量及整数门限

令 \(N_b=2^b-1\)，并定义不含位宽的向量

\[
c_i=\frac12\sum_{j\ne i,a}|W_{ij,a}|(u_a-\ell_a),\qquad
A=I+h\beta L.
\]

\(A,c\) 非负，量化 raw 预算为 \(c/N_b\)。从 \(z_0=0\) 递推

\[
z_{t+1}=Az_t+h\beta c
\]

后，通过归纳得到

\[
E_b(t)\le G_t+\frac{z_t}{N_b},\qquad
|\widehat y-y_b|\le C_0+\frac{C_1}{N_b},\qquad
C_1=\sum_jL_{\mathrm{out},j}z_{j,40}.
\]

本公式只用 \(\psi\) 的全局 1-Lipschitz 性，因此通常比主 checker 的 tanh endpoint 界宽。\(G_t\) 与 \(z_t\) 都逐分量不减，故最后时刻的状态条件覆盖前 40 步所有状态。

在已验证的正余量 \(C_0<10^{-2}\)、\(G_{i,40}<10^{-3}\) 下，充分整数条件是

\[
N_b\ge
\max\left\{
\left\lceil\frac{C_1}{10^{-2}-C_0}\right\rceil,\ 
\max_i\left\lceil\frac{z_{i,40}}{10^{-3}-G_{i,40}}\right\rceil
\right\}.
\]

所有数都以 Fraction 的精确整数分子、分母计算。12 条轨迹取最大得到 **\(N_b\ge252873\)**。所以 \(2^{18}-1=262143\) 足够，并且全部更大整数 \(b\) 也足够。18 位时全序列最大状态上界 \(9.81323124540468\times10^{-5}\)，最大读出上界 \(0.00970853669743992\)。

17 位时本充分公式在 4 条序列未通过；这不排除更紧的证书或真实运行在 17 位仍可接受。这里的“least sufficient b”仅指**这条固定充分公式**的最小整数解。

### 不同实现复核及增长界

`growth-source-v1/growth.py` 不导入任何旧 checker，直接以整数方式解码 IEEE32 位。它采用 9×9 增广矩阵

\[
\begin{pmatrix}A&h\beta c\\0&1\end{pmatrix}^{40}
\]

的二进制幂核对第一实现的逐步递推结果；3 组系数和 12 条整数门限全等。

若 \(\ell=\|L\|_\infty\)，则对所有有限整数 \(T\ge0\)：

\[
\|z_T\|_\infty\le
h\beta\|c\|_\infty\sum_{k=0}^{T-1}(1+h\beta\ell)^k
=
\begin{cases}
\|c\|_\infty((1+h\beta\ell)^T-1)/\ell,&\ell>0,\\
T h\beta\|c\|_\infty,&\ell=0.
\end{cases}
\]

三组 parent 的精确源系数给出：

| parent | \(\|L\|_\infty\) | \((1+h\beta\ell)^{40}\) | 实际向量 \(\|z_{40}\|_\infty\) | 行范数上界 |
|---|---:|---:|---:|---:|
| 65201 | 58.0749323761 | 30.6644116305 | 6.6038717458 | 15.3009728543 |
| 65203 | 52.5676312650 | 22.4383711212 | 5.5981736589 | 10.1545427715 |
| 65209 | 89.6182619863 | 175.2955714630 | 21.2043501593 | 81.0253087736 |

粗行范数公式要求 \(b\ge21\)，向量公式要求 \(b\ge18\)。这些放大因子是保守的有限时域上界，不是测得的 Lyapunov 指数。它们不证明无限时域收缩。

此公式揭示扩展 Cell 数量的约束：需要控制 incoming coupling 的绝对行和、feature 振幅、读出范数及时间跨度。仅增加用户与 Cell 并不会自动保持这些量有界。如果每 Cell 入度、单边权重和 observable 振幅有统一上界，\(\ell,c_\infty\) 才可能不随总 Cell 数增长；若固定强度的 dense fan-in 随数量增长，本公式给出的预算会变差。形成高效 circuit 还需要路由、局部表示、耦合约束或经过证明的收缩机制。

## 8. 成本的准确范围

原切口每个外部有向交付为 3 个 FP32，即 12 个语义字节。12 条序列、40 步、56 条边有 26,880 次逻辑交付。没有声称原 dense NumPy 程序实际发了这些包。

- 20 位：每消息 60 bit，按消息字节补齐为 8 byte；总 215,040 byte，对比原 322,560 byte，减少三分之一。
- 本次充分的 18 位：每消息 54 bit，补齐为 7 byte；总 188,160 byte，即原语义字节的 \(7/12\)，减少 \(5/12\approx41.67\%\)。

这两种有效域都要求每 tick 新鲜送达，没有减少发送次数。本 study 未给 header、认证、nonce、TLS、路由、重传、排队或跨宿主吞吐成本；位宽节约不能直接转成总网络吞吐或训练时间加速。

实际主证书内部约 49.9913 s、外部进程约 50.1565 s；独立 63-profile 重放约 111.1742 s；精确位宽后续分析约 0.8493 s；独立矩阵幂与增长界约 0.3469 s。这些是当前 Mac 环境的一次实际资格化耗时，包含数学检查，不是 native 模型或训练性能 benchmark。

## 9. 封存、重放与未闭合项

本目录的 manifest 逐文件绑定冻结协议、五份源程序、输入依赖哈希、实际 command / stdout / stderr、完整 63-profile 结果、7,983,360-byte Q256 状态账本、全部 480 条实际消息、两级独立检查结果及压缩证据。输出 hash 是执行后绑定；不会被叙述为执行前的输出承诺。源 manifest 与进程请求各自保留，旧基础 source / result / archives 未修改。

原完整数据依赖从 PR 8077 的 native archive、PR 8078 的 closedloop archive 与 anchor supplement 恢复。脚本目前使用记录在命令中的 Mac 绝对路径，以保留实际运行身份；移植需显式调整路径并新建执行目录，不能把迁移后运行冒充旧 receipt。

本轮已经封闭的范围：真实消息来源、有效的逐路径通信扰动比较、完整有限时域上下界重放、可行的无过期位宽以及可复核的增长约束。

仍未封闭的范围：实际 native 编码 / 解码与传输实现、真实 bounded-age 交付保证、新 rounded 反事实轨迹的局部舍入缺陷、可认证的周期稀疏发包、更长时域 / 新任务 / 新 parent 泛化、在线学习或权重更新后的稳定性，以及任何训练效用、PoUW 经济权限、全模型去中心化训练或 foundation model 能力结论。本候选不会借用另一条 gated_hold / sparse-memory 实验的成功来填这些缺口。
