# HIA、HeptaRuntime 与首达通道的实际接线

## 执行入口与本次观察

2026 年 12 月 14 日 20:25:02（纽约），经 HeptaRuntime 配置的 Linux 计算节点调用已安装的 `hepta-compute evaluate --accelerator T4 --timeout 120 --json`。[按提供方保留的观测](hia/compute_evaluation.json)已移除账号和身份摘要。三个 Colab 配置均通过身份、配置绑定和公开 T4 资格检查，三个 Kaggle 配置均返回 `AUTH_INVALID`。该次查询未轮换账户或分配设备。先前分支的[历史观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/RUNTIME_AUDIT_ZH.md)已经过时，资格也不能推断科学程序能跑通。

[HeptaRuntime 计算适配器](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/tools/cloud-compute/README.md)把提供方绑定、调度、产物回收和释放交给配置了客户端的 Linux 节点。实际部署的 CLI 版本和已发布的离线测试需要分开核对。实验应先用 `plan` 绑定单一提供方、请求 ID、源码、设备、时限与产物，再以同一 ID 执行、查询和回收。成功判断需要核对设备、计算结果、源码及产物哈希。环境就绪或任务进入终态只解决其中一部分问题。

## 与仓库的关系

| 已核实的接口 | 对新算子的影响 |
| --- | --- |
| [主线 QVI 的相位场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L120-L141) | 风险项已经使用 $e(2-e)$，其中 $e=\exp(-ky)$。本轮复用这一二次组合，输入改为有限期限首达概率 $F$，并同时输出一阶导数。 |
| [先前 HCSN 的 HIA 实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/hia/README_ZH.md) | 旧实验在整数标量后端验证了 Q24 外围恢复力的 49 个操作。本次算子的函数、ABI 和测试集均不同。 |
| [TaskFlow 驱动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-automation/src/hcsn_taskflow.rs#L39-L58) | 现有驱动由调用方注入 supervisor。新算子仍需绑定模型版本、定点常量、神经元数、输入时钟、任务和检查点。 |
| [主线仿射编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/weight_edit.rs#L20-L25) 与 [BP 候选发布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs#L118-L143) | 前者限制特征宽度 256、输出 16、约束 512。后者核验训练规则、步数、梯度参数与细胞数。直接解发布需要独立结果类型，披露可观测量、线性系统秩、残差、保留集和回滚结果。 |
| [HeptaRuntime 的权重工具](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/docs/rea-native/UNIFIED_RUNTIME.md) | 对支持格式可生成和还原不可变权重补丁。权重补丁解决存储与可逆变更，编辑方向仍需从目标和数据求得。 |

[HIA 接口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/docs/HIA_AGENT_NATIVE_MCP.md)提供显式程序、目标、验证范围、机器产物和负载测量之间的绑定。现有计算入口与 HIA 编译器各有职责。本文没有更改任何既有 HIA 分支、全局基线或在用模型。

## 首达门与斜率的定点实现

给定浮点求出的 $F\in[0,1]$，[17 操作 HIA Core](hia/passage_pair.core.json)计算

$$
P(F)=1-(1-F)^2,\qquad D(F)=2(1-F).
$$

这是神经通道的变换。在 $F=1$ 的接触点 $D=0$，即使 $F_x$ 的左右导数不同，组合通道仍能与吸收区常值作一阶连接。若把 $P$ 解释为两路触发至少有一路到达的概率，需要两路独立同分布的附加假设。

设 $Q=2^{24}$，$R_b=2Q+1$，输入为最近整数 $q=\operatorname{round}(QF)$，进入算术前钳至 $[0,Q]$。程序只使用整数、比较与选择，打包两个结果以适应单标量 ABI。

$$
r=Q-q,\quad
v=\left\lfloor\frac{q(Q+r)+Q/2}{Q}\right\rfloor,\qquad
d=2r,\qquad
o=v R_b + d.
$$

接收方以 `divmod(o, 2*Q+1)` 还原 $v,d$，分别除以 $Q$。因为 $0\le d<R_b$，解码唯一。$q(2Q-q)\le Q^2$，加上半个单位后仍小于 $2^{49}$。结果上界 $Q R_b +2Q<2^{50}$，可安全放入有符号 64 位整数。上述钳位允许处理极端整数；输入越界时返回的是对应端点的解析斜率。

### 总体误差与量化不可微性

对于整数输入，半单位舍入平局要求 $q^2\equiv 2^{23}\pmod {2^{24}}$。这会使平方的 2 进赋值为奇数 23，与整数平方性质矛盾，因此加半取整与 ties-to-even 一致。由 $P$ 的 Lipschitz 常数 2 和输入舍入误差 $1/(2Q)$ 得

$$
|v/Q-P(F)|\le 3/(2Q),\qquad |d/Q-D(F)|\le 1/Q.
$$

令 $a=(r_f-\delta)/\sigma^2-1/2$，$s=\sigma\sqrt{m}$，$r_f$ 表示无风险利率。对 $x>0$ 的有限期限首达解求导，记 $\phi,\Phi$ 为标准正态密度和分布函数，

$$
F_x=-2\phi(x/s+as)/s-2a e^{-2ax}\Phi(as-x/s).
$$

第二项的指数与分布函数乘积是首达解的非负一部分，至多为 1。因此采用浮点 $F_x$ 时，斜率回传误差至多 $(\sqrt{2/\pi}/s+2|a|)/Q$。这些界只覆盖本门的输入输出舍入，未计入求 $F,F_x$ 的数值误差或长递推的误差传播。

[生成器](hia/gate.py)按 Core 指令用 NumPy 穷举 $[0,Q]$ 全部 16,777,217 个定点输入，以独立恒等式 $Q^2-(Q-q)^2$ 检验。网格上最大函数值误差 $8388607/2^{48}\approx 2.98\times10^{-8}$，斜率误差为零。[与 HX 的组合实测](hia/hx_grid.json)覆盖 73,731 个 margin，最大值误差 $8.90\times10^{-8}$，最大对 $x$ 的斜率误差 $1.09\times10^{-7}$，均在上界内。

定点值在 $x\approx9.46\times10^{-5}$ 以内已舍入到 1，返回的解析斜率仅在约 $1.63\times10^{-8}$ 以内为零。两者之间，前向值看似饱和，解析斜率仍可非零。训练时应明确采用实值导数的量化近似。直接对整数舍入求导无法得到这一回传规则。

### 量化误差在时间方向的传播

设 $h$、$\epsilon$、$\rho$、$s_b$ 和 $d_u$ 分别为 [递推程序](flow.py) 中的 DT、RATE、RHO、SCALE 与 DRIVE。$g,k$ 表示风险增益与恢复增益。固定输入与参数，把同一时刻实值和量化轨迹的 $x,a,m$ 之差按坐标取绝对值，记成三个非负行向量 $X,A,M$。初值相同。假设两条轨迹都留在区间 $I$，记

$$
J=\sup_I |1-h(1+kC'+gP')|,\qquad L=\sup_I |P'|,\qquad b=3/(2Q).
$$

以真实浮点通道对应的连续函数作为理想参考，在其余算术精确且仅本门量化时，逐分量有

$$
\begin{aligned}
X^+&\le JX+hA+hd_u M |W|+hg b\,\mathbf1,\\
A^+&\le |1-h\epsilon|A+h\epsilon g(LX+b\,\mathbf1),\\
M^+&\le |1-\rho|M+\rho X^+/s_b.
\end{aligned}
$$

证明时先在量化轨迹的同一输入点加减未舍入的门值，将误差分成不超过 $b$ 的局部舍入与实值通道的状态扰动。对实值递推中仅依赖 $x$ 的合并项使用中值定理，对输入分支使用 $\tanh$ 的 1-Lipschitz 性和逐元素非负矩阵 $|W|$。最后一行直接来自消息更新。这样不需要假设阶梯形量化函数有有界导数。

由初始零上界递推所得的包络记作 $\bar M_t$。对第 $i,j$ 两类，若浮点领先类别 $i$ 对每个 $j\ne i$ 的 logit 优势均严格大于

$$
\left[\frac{1}{T}\sum_{t=1}^T \bar M_t,\ \bar M_T\right]
 |W_{\rm out}[:,i]-W_{\rm out}[:,j]|,
$$

则这一样本的分类保持。此充分条件随递推长度、反馈矩阵、增益与分类间隔变化。下表直接比较两种实现的输出，未把经验一致性当作对所有输入的证明。

默认系数下可得到完全显式的全域常数。这一段按[金融推导](HX_DERIVATION.md)的符号，把债务系数 $Q$ 改记 $Q_d$，把恢复斜率 $D(F)$ 与金融系数 $D$ 分开。取 $A=\sigma^2/2$、$z=z_{r_f}$，并令

$$
U=\max\{1,(K+D-Q_d)/(r_f B)\},\qquad V=(D-Q_d)/(2Az B).
$$

因为 $D\ge0$、$Q_d\le0$，$0\le H_q\le1$，有 $0\le J_q\le (1-e^{-\kappa x})/r_f$。代入股权解，在正半轴上得到 $E/B\ge\max(0,e^x-U)$。另一方面，$E'$ 满足取零边值的导数方程，其源项是 $\delta B e^x-D F'+Q_d H_R'$。其中指数项给出 $B(e^x-e^{-\kappa x})$；后两项非负且在正半轴的积分和为 $D-Q_d$，这是因为两条首达变换都从 1 单调降到 0。带吸收边界的 Green 核被无边界核上界控制，后者不超过 $1/(2Az)$，由 $z>|a|$ 即得。因此 $E'/B\le e^x+V$，从而

$$
0\le C'(x)\le\frac{e^x+V}{(1+\max(0,e^x-U))^2}\le U+V<5.1 .
$$

最后一个分式在 $e^x\ge U$ 上单调递减。负半轴的导数为零。上文的理论推导第 4 节还给出 $L<1.88$。据此可用

$$
J\le\max\left\{|1-h(1+5.1k)|,\ |1-h+1.88hg|\right\}.
$$

全域常数会忽略实际轨迹，遇到类别分数很接近的样本时可在该步的余量区间 $[x-X,x+X]$ 上收紧导数界。以下按单个神经元书写，令 $u=\max(0,x+X)$、$Z=e^u$、$v=Z+1.6$，由 $E/B\le Z$、$E'/B\le v$ 和股权方程可得

$$
\begin{aligned}
L_{C'}&=2v^2+2|a|v+
 2\{(r_f+\delta)Z+(K+D-Q_d)/B\}/\sigma^2,\\
f_*&=\sqrt{2/\pi}/s,\qquad
L_{P'}=2f_* (f_*+u/s^2+2|a|).
\end{aligned}
$$

其中 $a$ 为金融漂移参数。第一行先上界 $|E''|/B$ 再对归一化函数求导；第二行用 $a<0$ 时 $|F'|\le f_*$ 及
$F''=2x\phi(x/s+as)/s^3-2aF'$。两通道的一阶导数在零点连续，故分段的二阶导数上界给出跨接触点的一阶 Lipschitz 常数。由此可逐分量替换

$$
\begin{aligned}
J&\gets |1-h(1+kC'(x)+gP'(x))|+h(kL_{C'}+gL_{P'})X,\\
L&\gets \min(1.88,|P'(x)|+L_{P'}X).
\end{aligned}
$$

对输入分支，令 $z$ 为实值轨迹进入 $\tanh$ 前的激活，$Z_m=M|W|$。其传递扰动界可由 $Z_m$ 收紧为 $Z_m/\cosh^2(\max(0,|z|-Z_m))$。全域和局部两套有效上界在读出端可逐项取小。

[传播不等式的数值复核](hia/propagation.json)得到 $U=3.35671$、$V=1.55864$、$U+V=4.91535$（向上取整至五位小数）。全域不等式覆盖 17,991/18,000 个测试组合，余下九个只用同一实值基准和解析导数界作局部收紧后均通过，最小剩余分类间隔为 $3.76\times 10^{-4}$。这里的“覆盖”只表示浮点计算所得不等式为真。证明针对其余算术精确、仅首达门舍入的模型；数值复核未对实值参考轨迹的浮点舍入误差建立区间包络。

### 训练后权重回放

[整数门回放](hia/network.json)使用两种风险增益、两个数据集、五个配对随机种子的 20 个检查点。浮点基准为直接求值的完整 HX 场。改变的仅为每一步 $P,D$ 的输入、输出舍入和打包，保留浮点 $F,F_x$、Call、固定中心常数、其余动力学和反向递推。用每个版本自己输出的 softmax 构成平均交叉熵，按相同顺序拼接全部权重与偏置的导数。相对误差分母是浮点梯度的二范数。

| 比较项 | 跨检查点最坏结果 |
| --- | ---: |
| 传递消息最大绝对差 | 2.13e−6 |
| logit 最大绝对差 | 3.57e−6 |
| 权重与偏置梯度最大绝对差 | 4.30e−7 |
| 梯度向量相对二范数误差 | 5.71e−7 |

18,000 次检查点与样本组合中，预测类别改变 0 次。同一测试样本在不同种子和模型下重复计入。该实验采用 NumPy 模拟定点运算，测量已有短序列上的数值敏感性。它没有改变训练过程，也没有测量 HIA 吞吐。

### 精度消融

在开发集上另做[六档小数位扫描](hia/precision.json)，每档 8,390 个检查点与样本组合。全部采用相同舍入、打包和解析导数近似，其余计算保持浮点。小数位数与算术字长应区分开来，本次 HIA 程序使用有符号 64 位算术。

| 小数位 | 相对浮点基线改类数 | 最大 logit 误差 | 最坏相对梯度误差 |
| ---: | ---: | ---: | ---: |
| 4 | 281 | 2.827 | 0.644 |
| 8 | 20 | 0.140 | 0.0119 |
| 12 | 0 | 0.00925 | 7.53e−4 |
| 16 | 0 | 0.00117 | 2.29e−4 |
| 20 | 0 | 5.24e−5 | 7.83e−6 |
| 24 | 0 | 2.60e−6 | 3.88e−7 |

这里 12 位已有相同分类，梯度偏差却明显高于 24 位。训练核验要保留导数比较。该扫描未用于重选测试集精度。

### HIA 后端

[回执摘要](hia/operator_receipts.json)记录运行状态与内容摘要。HIA 已接收 [Core](hia/passage_pair.core.json) 和 [24 个参考输入输出](hia/workload.json)。提交目标文件的一次操作未确认终态，随后读取已存在的同一目标并核对完整内容和 SHA-256。首次建立执行上下文超时，同请求再次查询后已确认完成。Core 通过接纳检查，`hia-direct` 生成了 13,720 字节的共享对象，随后同一后端的重编译、链接和符号核验通过。编码检查没有独立证明编译器对所有输入的语义保持。

[本次机器码结果](hia/measurement.json)保留服务回传的完整 `native_runs` 字段。冻结的 24 个输入包括越界、端点、半区间和接触附近样本。两个运行位置使用同一机器产物，各自 24/24 个返回均与独立有理数参考逐位一致，值和斜率解包无误。两次运行只有 24 个不同输入。目标为文件大小，结果 `unchanged`，没有采用为运行时基线。没有从重复调用同一产物计算提速。

[独立复核](hia/verify_native.py)会核对冻结程序、输入、目标与成本摘要、两个检查项目、产物哈希、原生结果摘录和每个整数输出。第二页初次观察曾报不可用，按原游标读取后，两页共 96,843 字节。采集时已重算全文 SHA-256 并与服务声明吻合，核对了上下文、输入序列、产物和完整的原生返回列表。这里只保留原生返回和分列的两个摘要，离线脚本可重算摘录哈希。

### 从标量接口走到网络

可先把固定金融参数、查表范围和步长、值与斜率、舍入方式及消息坐标共同绑定为一个版本。主线的 QVI 仍读原有模型。新版本的第一层验证用相同 $F$ 和 $F_x$，逐个比较接触点、单步更新、整段消息和损失梯度。第二层才把 $F,F_x$ 与 Call 一并换成批量查表，联合测量插值、缓存、数据搬运、回退和验证成本。若每例逐次经进程边界调用标量函数，调度成本会盖过少量整数运算。生产实验需在同一进程内融合状态更新，并为整批输入提供明确的内存布局、精度与越界处理。只有同质量的训练总时间与峰值内存测试才能回答提速问题。HIA 的当前作用是固定并核对数值语义，BP 的学习信号或无 BP 的可观测性条件仍由模型给出。

## 复现入口

在包含 `flow.py` 的目录执行以下命令，可离线复核。

```sh
python3 hia/gate.py --exhaustive
python3 hia/verify_native.py
python3 -m hia.check_hx
OPENBLAS_NUM_THREADS=1 python3 -m hia.check_network --checkpoints ../ckpts --audio ../audio
OPENBLAS_NUM_THREADS=1 python3 -m hia.propagation --checkpoints ../ckpts --audio ../audio
OPENBLAS_NUM_THREADS=1 python3 -m hia.precision --checkpoints ../ckpts --audio ../audio
```

后三项读取按 [比较方案](PROTOCOL.md)运行 `experiment.py` 并传入 `--checkpoints ../ckpts` 生成的 20 个已训练检查点。代码只做回放，不更新参数。
