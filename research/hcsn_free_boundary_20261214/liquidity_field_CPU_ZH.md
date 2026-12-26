# 动态流动性系数场：CPU 资格与接口

七节点、六阶流动性系数场已通过 **23/23 项有限 CPU 验收**。实际检查 1,446 个独立评价点、8,676 个 Jacobian 元素、205 个近接触正侧点，以及四组两单元短轨迹。源表、协议和误差门槛均未因结果修改。完整数值见 [CPU 回执](liquidity_field_cpu_recovered_v1.json)。

**本算子只有一个可变金融物理参数：流动性 $\ell$。** 另外七个参数固定为原 CENTER 的 binary64 值；它不是原八参数金融核的通用替代。当前资格属于 NumPy；lazy Torch 接口已经实现，但本回执没有执行 Torch、GPU、优化器或 BP 训练。

## 1. 所解决的计算问题

现有向量核的 GPU 加速证据使用一段序列中固定的物理参数。自适应状态令 $\ell_t=.035+\epsilon\tanh z_t$ 每步变化时，需要评价新的边界和通道系数。本候选将该一维参数族预先插值成静态表；每次 RHS 根据真实当前 $\ell_t$ 评价表，不把流动性冻结在初值。

固定参数顺序为 $r,\delta,\mathrm{tax},C,P,\sigma,m$，值为 $.08,.02,.27,6.390000000000001,61.68,.23,1$。最后这些数是实际 binary64 来源值，不另称旧精确十进有理模型的同一参数。

工作域为 $\ell\in[.0345,.0355]$、$x\in[-1,.3]$。每时刻评价的是已定义的参数化神经场；这里没有求解流动性随时间变化的完整金融定价 PDE。

## 2. 静态表及接触结构

[生成器](liquidity_field_build.py) 只运行一次：在七个 Gauss-Chebyshev 节点调用闭式边界模型，生成 degree32 正侧状态级数，再解一个 $7\times7$ 插值系统。[表文件](liquidity_field_table_v1.json) 保留原节点、实际舍入后的归一化坐标、节点目标、全部 $7\times64$ 系数及来源 SHA。

令 $t=(\ell-\ell_c)/d$，表使用 $T_0(t),\ldots,T_6(t)$。$\ell_c=(\ell_{\min}+\ell_{\max})/2$，$d=\max(\ell_c-\ell_{\min},\ell_{\max}-\ell_c)$。真实归一化端点是

$$
t_{\min}=-1,\qquad t_{\max}=\frac{72057594037927}{72057594037928}.
$$

表同时保存 lo、hi、mid、half 和 $L=.3$ 的 binary64 hex。列 0 是直接插值的 $b=\log(B/B_0)$，列 1 是 $\rho=s/M_\infty$；其余为 $P_0,\ldots,P_{30}$ 与 $Q_0,\ldots,Q_{30}$。

若归一化权益级数系数为 $a_n$、债值级数系数为 $m_n$，则

$$
P_k=a_{k+2}L^k,\qquad Q_k=-\frac{m_{k+2}}{M_\infty}L^k.
$$

运行时 $u=x_+/L$，按以下同一 $\rho(\ell)$ 构造两个通道：

$$
A=x_+^2P(\ell,u),\qquad
R=\begin{cases}
1-\rho-\rho x+x^2Q(\ell,u),&x>0,\\
1-\rho e^x,&x\le0.
\end{cases}
$$

因此在精确实数意义下，接触面两侧共同满足 $A=A_x=A_\ell=0$、$R=1-\rho$、$R_x=-\rho$、$R_\ell=-\rho_\ell$，得到联合 C1；不声称 C2。若保持绝对坐标 $a$、使用 $x=a-b(\ell)$，接触处的链式导数是 $R_\ell|_a=-\rho_\ell+\rho b_\ell$。不能把固定 margin 的偏导当作固定绝对状态的偏导。

[并行结构证书](chebyshev_structure_v1.json) 用整数/Fraction 对**这张固定表定义的精确近似算子**给出全域充分界，包括：

| 量 | 向外舍入后的简明界 |
|---|---|
| $\rho$ | $.88571699<\rho<.88580702$ |
| $b_\ell$ | $8.5702<b_\ell<8.6534$ |
| $\rho_\ell$ | $-.090058<\rho_\ell<-.089943$ |
| $P(\ell,u)$ | $2.4237<P<3.5761$ |
| $A$ | $0\le A<.32185$ |

这些界不包含真金融函数的统一逼近误差、浮点执行误差或轨迹误差。$\rho_\ell$ 非零说明固定 margin 时 Risk 仍随流动性变化。证明的完整范围见 [结构合同](CHEBYSHEV_OPERATOR_CONTRACT_ZH.md)。

## 3. 可复用运行接口

[原冻结运行核](liquidity_field.py) 提供独立的静态准备、当前流动性条件化及状态评价。Torch 仅在调用相关函数时导入；表张量是常量，$\ell$、$x$ 以及上游状态和参数的计算图继续保留。

    static_cpu = prepare_numpy(table_path, expected_sha256=table_sha)
    static_gpu = prepare_torch(static_cpu, device, dtype=torch.float64)
    conditioned = condition_torch(static_gpu, ell)
    b = conditioned["b"]
    x = absolute_a - b
    values = channels_torch(conditioned, x)  # [...,3]: b, A, R

静态上传只做一次；condition 每个 RHS 做一次 Chebyshev 基与矩阵乘，返回 b/rho/P/Q。channels 用有限幂、乘加和负侧 exp 评价。所有域、dtype 与有限性 guard 均保留，未来计时必须把它们算入完整成本。没有在逐步评价中重新生成金融系数、进行求积或解插值系统。

NumPy 提供相同的 condition_numpy/channels_numpy。便利 evaluate 接口支持 absolute=True。独立审查发现原便利接口可能在 a−b 时先把 float32 坐标提升为 float64；[原始缺口诊断](liquidity_field_dtype_diagnostic_v1.json) 保留该事实。新增 [严格坐标层](liquidity_field_strict.py) 在转换前检查 dtype/device/非空，随后委托原运算。原运行核、表及 split 接口均未改。使用便利接口时应导入 strict 层；这不是 FP32 资格。

## 4. 独立有限对照

[冻结协议](liquidity_field_protocol_v1.json) 采用 41 个流动性格点与 29 个 margin 值的笛卡尔积，另加固定 seed 的 257 个独立随机点。参考每次直接计算闭式模型和原 16 点 Green 求积；负侧使用精确形式 $1-(s/M_\infty)e^x$，参考不读取拟合表或状态级数系数。

[资格程序](liquidity_field_check.py) 比较值、对 $\ell/x$ 的 complex-step 导数、候选自身有限差分、接触共同值/斜率、近接触行为和域外/dtype 拒绝。scaled error 定义为 $|v-v_{\rm ref}|/(1+|v_{\rm ref}|)$。

| 输出 | 最大 scaled 值误差 | 最大 scaled $\ell$ 导数误差 | 最大 scaled $x$ 导数误差 |
|---|---:|---:|---:|
| b | $7.465\times10^{-16}$ | $9.899\times10^{-13}$ | 0 |
| A | $1.837\times10^{-16}$ | $2.901\times10^{-12}$ | $7.619\times10^{-16}$ |
| R | $8.547\times10^{-16}$ | $1.062\times10^{-11}$ | $2.318\times10^{-15}$ |

205 个 $0<x\le10^{-6}$ 近接触点的 Call 最大相对误差为 $1.222\times10^{-15}$。接触共同公式的浮点残差为 $1.111\times10^{-16}$；在 $\pm10^{-9}$ 处测得的一阶导数变化为 $7.121\times10^{-9}$。后一个数是有限距离的导数变化，不是接触导数存在跳跃。候选有限差分与 complex-step 的最大 scaled 差异为 $6.669\times10^{-9}$。

两单元绝对状态 $(a_1,h_1,z_1,a_2,h_2,z_2)$ 使用原 $w=.2,\eta=.7,\epsilon=.0004$，逐个 RK4 stage 更新真实流动性。分别检查原 $.2/64$ 步配置和计划 GPU 工作负载的 $.24/12$ 步配置，每种配置都有 fixed_a 与 fixed_x 初值策略。

四组整条离散轨迹的状态最大差异为 $1.471\times10^{-15}$；完整离散轨迹对 $w,\eta,\epsilon$ 的 complex-step 损失梯度最大 scaled 差异为 $6.146\times10^{-13}$。参考还与既有短轨迹 degree16 实现对照，最大状态差异为 $6.939\times10^{-18}$。这里是完整 NumPy 离散轨迹导数，不冒充 Torch 反向传播验收。

## 5. 失败、恢复及身份

首次计算到写回执时遇到 ENOSPC，留下 0 byte 文件；该次科学状态记为 unknown。原 traceback、空文件 SHA 与同源恢复关系保存在 [恢复记录](liquidity_field_cpu_recovery_v1.json)。原残片仅改名为 [first write partial](liquidity_field_cpu_first_write_failed_v1.partial.txt)，没有改写为成功结果。

随后使用完全相同的源、表、协议和参数，只将输出位置改到任务专属内存盘，执行了一次恢复运行。23/23 条件通过，约 2.888 秒；成功回执、stdout、空 stderr 已按原字节拷回仓库。该时长是资格程序总耗时，不是运行核吞吐或训练速度比较。实际环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。

| 身份 | SHA-256 |
|---|---|
| 冻结表 | 917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8 |
| 原运行核 | 807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903 |
| 严格便利层 | dcf3f7bad1459b14d90a9ce6ff3663e01cc2d7c1f295602a30424d54c766ec82 |
| CPU 成功回执 | e48ef7fea011392e2c421108d58ef7075cf459d4c0c40d54e70689501c09b240 |

完整源码、协议和产物列表见 [publication manifest](liquidity_field_manifest_v1.json)。

## 6. 仍未覆盖的范围

有限点集误差不构成真金融函数的统一逼近界。结构证明针对固定近似算子，CPU 轨迹对照也不证明长时间入轨、周期延续或全网络稳定性。当前没有八物理参数的训练梯度；改变固定参数需要另一张表或不同算子，并另行处理表对这些参数的依赖。

新的动态参数 GPU 资格仍需实测全部准备、前向、反向、同步和 guard 成本。现有整序列固定物理参数的加速比不能移用于本候选。即使未来算子工作负载更快，也还需要相同任务质量、完整训练流程与资源成本的证据。
