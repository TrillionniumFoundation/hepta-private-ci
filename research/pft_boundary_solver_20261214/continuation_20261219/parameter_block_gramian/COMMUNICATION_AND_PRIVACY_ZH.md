# 两行全参数 Gramian 的真实 owner 通信账

日期：2026-12-19。本文仅核算既有结果与推导，不运行新模型、owner 或测试。新增量是图计算与分片交换量；标准最小范数公式见同目录 DERIVATION_ZH.md。

## 1. 可核验的实际尺寸

来源为任务工作区 audit/FULL_PARAMETER_INVERSE_RESULT.json，SHA-256 ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d；原科学 freeze 为 73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f。字段为 experiment.state_identity、jacobian_artifacts、counts、gram。

|观测量|值|
|---|---:|
|canonical 参数 \(n\)；tensors|14,067,712；76|
|F32 参数 bytes；buffer bytes|56,270,848；16|
|固定标签 log-prob 坐标 \(m\)|2|
|完整 J 的 F64 array bytes|225,083,392 = \(8mn\)|
|J 的 NPY 文件合计 bytes|225,093,120；headers 合计 9,728|
|一个完整 F64 参数向量 bytes|112,541,696 = \(8n\)|
|J 实际构造|一个带图父 forward、两次 reverse autograd|
|观测 batch；context；hidden；词表|2；128；128；50,304|

J 是原 F32 反传结果提升到 F64 存储；不是经证明的精确实数导数。下述等价性先指固定的 J 和 \(Q=I\)。两个 embedding/head 各 6,438,912 参数，其余合计 1,189,888；不能按 76 个 tensor 等分就声称负载均衡。

## 2. 参数列 owners 的充分交换量

\(J=[J_1\cdots J_p]\)，各参数坐标唯一归属，\(Q=\operatorname{diag}(Q_j)\succ0\)。同一参数快照、同一有序输出、相同 metric 下，
\[
K=\sum_jJ_jQ_j^{-1}J_j^\top,\qquad K\nu=r,\qquad
\delta_j=Q_j^{-1}J_j^\top\nu .
\]
精确等式仍要求 \(r\in\operatorname{Range}J\)。跨块 metric 耦合或重复参数不能直接套此式。

在各 owner **已经拥有正确 J 块**时，一份对称 K 的紧凑 F64 表示是 \(4m(m+1)\) bytes，乘子为 \(8m\) bytes。当前分别为24和16。协调者也是一个 owner 的直接 gather+broadcast，共 \(40(p-1)\) bytes 数值载荷；前提是 r、坐标顺序和 metric 已共享。若采用标准 ring all-reduce，共享 \(S\) bytes 的 K 时每 rank 发送 \(2(p-1)S/p\)，全网 \(2(p-1)S\)；这是该构造的计数，不是 Hepta 已实施证明。

这里的“最小”仅指所选 dense 对称表示的充分载荷，不是任意协议/压缩方式的通信下界。三个既定 epsilon 可共享 K，但原实验分别求解并存储系数；理论缩放同一解不自动复现原浮点安装字节。中心先算225 MB J再分发，是分布式后处理，不能计作去中心化生成 J。

模型、输入、源码、激活/伴随张量、启动、回执、失败与真实候选验证另计。源码 SHA 标识和 JSON 元数据本身就可能超过24 bytes；这些不是 TCP 实测字节。

## 3. 数据行 owners 必须保留交叉项

若 \(J=[(J^{(1)})^\top\cdots(J^{(s)})^\top]^\top\)，则
\(K_{ab}=J^{(a)}Q^{-1}(J^{(b)})^\top\)。本地行 Gramian 只给对角块，不能相加代替全 K。

不显式存 K 的标准实现，对 \(v=(v_a)\) 执行
\[
b_a=(J^{(a)})^\top v_a,\quad
b=\sum_a b_a,\quad u=Q^{-1}b,\quad
(Kv)_a=J^{(a)}u .
\]
此处跨数据 owner 的主归约对象是 **n 维参数向量**，当前 F64 为112,541,696 bytes，而非两维输出。若用 ring，按上述式乘拓扑系数；分布式 Krylov 的全局内积还需标量归约。各 row owner 保有完整模型时还要计参数副本、同步与每个本地 JVP/VJP；改成F32归约会改变本次固定F64算子数值，必须计误差。

二维网格 \(J_{a,j}\) 更清楚：
\[
b_j=\sum_aJ_{a,j}^\top v_a,\quad
u_j=Q_j^{-1}b_j,\quad
y_a=\sum_jJ_{a,j}u_j .
\]
数据轴分别归约 \(n_j\) 维块，参数轴分别归约 \(m_a\) 维输出；单份对象尺寸加总分别是 \(8n\) 与 \(8m\)，实际流量仍需乘各轴拓扑/副本次数。不能把两种分片的低维优势同时免费使用。

## 4. 真正矩阵自由：图内 JVP/VJP 的成本

“每个 owner 自己算 \(J_j^\top v\)”不意味着只运行其本地层。对层链
\(h_\ell=f_\ell(h_{\ell-1},\theta_\ell)\)、\(F=g(h_L)\)，记
\(A_\ell=D_hf_\ell,\ B_\ell=D_\theta f_\ell\)。固定父状态的 primal forward 建立局部所需 tape 后：

\[
\bar h_L=Dg^\top v,\quad
\bar\theta_\ell=B_\ell^\top\bar h_\ell,\quad
\bar h_{\ell-1}=A_\ell^\top\bar h_\ell;
\]
\[
u_\ell=Q_\ell^{-1}\bar\theta_\ell,\quad \dot h_0=0,\quad
\dot h_\ell=A_\ell\dot h_{\ell-1}+B_\ell u_\ell,\quad
Kv=Dg\,\dot h_L .
\]

一次核乘法需要真实 reverse VJP、局部 metric solve、真实 tangent forward JVP。父 tape 可复用时不重做 primal，但需保留内存；重计算方案要显式计 forward。跨 owner 发送真实 primal、cotangent、tangent，不能发送两个输出数就假定拥有整图导数。官方 JVP/VJP 语义见[PyTorch JVP](https://docs.pytorch.org/docs/2.16/generated/torch.func.jvp.html)、[VJP](https://docs.pytorch.org/docs/2.16/generated/torch.func.vjp.html)；这些页面说明算子定义，不替代本实验固定2.13版本的实际资格证据。

纯顺序 layer 分区可用一次全局 tangent 链直接得到 Kv，无需每个参数 owner 再独立跑整个网络、再做一次 m 向量求和；那会重复计算。任意 tensor 分区则要额外列出其局部乘法/归约拓扑，不能套用顺序链成本。层分区、microbatch 与重计算的已知实现结构可对照 [GPipe，NeurIPS 2019 正式论文](https://proceedings.neurips.cc/paper/2019/hash/093f65e080a295f8076b1c5722a46aa2-Abstract.html)。

当前一个内部 residual-stream 边界若完整传 \(B=2,T=128,d=128\) 的F32张量，是131,072 bytes。显式两行 J 通过两次 reverse 构造，在固定 tape 的简化层链中，每条边界有一次 primal加两次cotangent，即393,216 bytes；matrix-free 每次核乘在初始 primal之外再有一次cotangent和一次tangent，即262,144 bytes。均不含重计算、额外分支、协议开销或验证forward，不是已测网络流量。

只观察最后token时，head前切分有可能只发送 \(2\times128\) 的1,024-byte隐状态；不能据此替代内部层所需全部context。最后token完整logits是 \(2\times50304\) 个F32，即402,432 bytes，可保留在完整head owner内部而不跨线传输，但全词表归一化计算仍必须发生。词表分片另需正确归约。输入token IDs是2,048 bytes，两个int64标签16 bytes，输入分发也不能漏计。

## 5. 多 token 的尺寸增长

m 是实际约束坐标数，不自动等于 context 长度。以下固定同一 \(n=14,067,712\)，是整数公式核算，不是新模型测量；均为 bytes。

|m|完整dense J：\(8mn\)|对称K：\(4m(m+1)\)|乘子：\(8m\)|
|---:|---:|---:|---:|
|2|225,083,392|24|16|
|16|1,800,667,136|1,088|128|
|128|14,405,337,088|66,048|1,024|
|256|28,810,674,176|263,168|2,048|
|2,048|230,485,393,408|16,785,408|16,384|
|8,192|921,941,573,632|268,468,224|65,536|

在2个128-token context的每个位置各选一个标签，可形成至多256个这样的坐标；仍不等于匹配所有词表输出。显式 J 通常需 m 个独立 reverse seeds；批量化不把这些导数坐标的内存/运算变为免费。存下 J 后，dense 局部核形成约 \(O(m^2n_j)\)，而 matrix-free 每次以 \(O(mn_j)\) 存储矩阵乘或真实图内AD替代；迭代次数取决于谱和容差，不能假定常数。

若约束某位置完整 log-softmax 向量，\(p^\top J_{\rm logprob}=0\)。任意给全部log-prob同时加同一个正数的目标不满足这一线性可达性条件；增加行数也不消除可达性、rank或参数零空间问题。保护坐标进入等式会增加m；一般不等式保护还需独立可行性算法，不能把它隐藏在原2×2核中。

## 6. 隐私暴露与精确等价的边界

参数留在 owner 并不使 transcript 自动私密。K公开了按给定metric计算的输出梯度长度和相互内积；本次两个梯度的余弦为
\(5664.013732180248/\sqrt{114164.66072669662\cdot890523.2789287484}\approx0.017763797513\)。
各局部 \(K_j\) 还披露具体参数块的贡献。r、乘子、log-prob、标签、激活、伴随及J块具有不同暴露范围；必须逐项列出实际接收者。这里不推导任何数据恢复攻击。

确定性数值压缩没有给出差分隐私预算；其定义要求相邻数据集的输出分布约束，参见 [Dwork–Roth，Definition 2.4](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf)。访问控制、传输保护或成熟安全聚合可减少谁看到哪些中间量，但最终公开统计的泄露仍需单独界定；额外机制的计算、通信和误差不能计为零。本文没有设计或审计密码机制。

精确算术的等价要求同一 \(J,Q,r\)、输出顺序、规范参数分区和同一快照。浮点归约顺序变化并不保证逐字相同，应报告实际 \(J\delta-r\)、核/局部解误差与安装读回。异步 owner 使用不同权重快照时，这些块一般不再是同一点的 Jacobian；不能仍宣称精确中心等价。F32更新保存与部署也要跨owner形成可核对的一致版本。

总成本至少分成
\[
C_{\rm total}=C_{\rm setup}+C_{\rm primal/AD}+C_{\rm Gram/solve}
+C_{\rm install/validation}+C_{\rm receipts/failures}.
\]
每项分别记bytes、调用数、CPU和wall，保留实际拓扑与阶段；没有带宽测量不换算速度。ring公式默认payload可等分，整数分块/填充也需计入。完整参数向量或checkpoint若集中汇总，应在setup或install额外记 \(4n\) 或 \(8n\) 及实际副本次数。

已有固定特征 CE 行分片的六标量归约属于另一个可分目标；它不能代替全参数 J 的图计算与通信证据。当前全参数结果证明了单机完整反传与局部线性逆构造；真实参数owner的下一证据必须覆盖同一父图的激活/伴随交换、正确J或matvec、规范分区、实际更新与全图输出验证，而不能只展示24-byte核报文。



