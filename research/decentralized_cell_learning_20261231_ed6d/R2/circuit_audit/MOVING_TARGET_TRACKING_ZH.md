# 异步 Cell 在线编辑：移动固定点的显式跟踪界

固定审计源码：hepta-private-ci 8f002e40209b849d55f56a33a35f3e006a63bf70。本文是对现有收缩论证的运行契约细化，不提出新的通用训练算法或数学优先权主张。经典背景是 Bertsekas (1983), Mathematical Programming 27, 107–120；时变目标背景是 Bernstein and Dall'Anese (2018), IEEE CDC, 3236–3243, DOI 10.1109/CDC.2018.8619430。下面给出本项目符号下完整、可独立检查的初等推导。

## 1. 当前工程对象

在固定源码中：

- CellCircuitRoutePolicyV1 绑定同一 encoder、generation、输入和 batch roster，先运行原生 router，再只运行选中的一个 child。它是冻结的稀疏数值路由。
- CircuitDefinitionV2 的同轮边必须是 DAG，反馈边显式带 round delay。它具有固定 max_rounds/max_activations、端口 schema、owner、Fleet lease、恢复和完成重放。
- CircuitActivationCompletionV2 的 selected_edge_id 只有一个值；complete_circuit_activation_v2 每次最多创建一个 next_activation。Join 接受有界去重的外部 receipt 集合，但这不是在该 run 内启动多个数值分支。
- 因而控制流程已经存在；不能从这些类型直接推断出分布式递归数值网络的并发吞吐、全域增益界或更新公平性。

源码：
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-intelligence/src/cell_circuit_route.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-automation/src/circuit_v2.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-automation/src/circuit_v2_recovery.rs

以下定理服务于未来数值数据面的 admission；不改变上述执行、效果授权或持久化入口。

## 2. 精确假设与时钟

取非空完备笛卡尔积域 X，权重 w_i>0，范数 ||z||_w=max_i ||z_i||/w_i。每个逻辑事件 k 使用映射 F^k:X→X，且对所有 k、x,y∈X，

\[
\|F^k(x)-F^k(y)\|_w\le q\|x-y\|_w,\qquad 0\le q<1.
\]

同一 w、同一 q 必须对全部已接受版本有效。各 F^k 有唯一固定点 p(k)。不同 k 不要求共同固定点。

在事件 k 更新的坐标 i 执行

\[
x_i(k+1)=F_i^k(x_1(\tau_{i1}(k)),\ldots,x_n(\tau_{in}(k)))+\xi_i(k);
\]

其余坐标保持不变。所有实际状态，包括带数值误差的输出，仍在 X；由于 X 是笛卡尔积，混合陈旧坐标组成的向量也在 X。要求：

1. 消息年龄：k-D≤τ_ij(k)≤k，D≥0；
2. 更新覆盖：每个坐标在任意 B 个连续事件内至少更新一次，B≥1；
3. 数值误差：||ξ_i(k)||/w_i≤ε；
4. 目标移动：||p(k+1)-p(k)||_w≤v。

p 与初始历史 x 在 [-D,0] 上有定义；移动界也覆盖负时间到零的相邻点。若数值误差会离开 X，必须另行证明不变量或使用有依据的投影。k、τ、B、D 均为整数事件索引，B≥1、D≥0，ε、v≥0。更新必须实际使用事件 k 的 F^k；参数或路由版本陈旧须按第 5 节另计。B、D 是逻辑事件数，并不等于毫秒。实际部署需另加最慢事件和通信时间的墙钟约束。

## 3. 跟踪定理

令 e(k)=||x(k)-p(k)||_w，L=B+D，

\[
\eta=\varepsilon+(qD+B)v,\qquad
S=\frac{\eta}{1-q},\qquad
H=\max_{-D\le s\le B-1}e(s).
\]

则每个 k≥B 满足

\[
e(k)\le S+
q^{1+\lfloor(k-B)/L\rfloor}(H-S)_+.
\]

q=0 时这里的指数始终至少为 1，故没有 0^0 歧义。特别地 limsup e(k)≤S。这里 H 包括完成首次更新覆盖前的真实状态，不能只拿 x(0) 替代。

### 证明

固定 k≥B 和坐标 i。它最近一次更新发生于 u∈[k-B,k-1]。从 u+1 到 k 该坐标保持不变。利用 F^u(p(u))=p(u)，

\[
\frac{\|x_i(k)-p_i(k)\|}{w_i}
\le
q\max_j\frac{\|x_j(\tau_{ij}(u))-p_j(u)\|}{w_j}
+\varepsilon+(k-u)v.
\]

每个 τ_ij(u)∈[u-D,u]，故右端至多

\[
q\max_{k-L\le s\le k-1}e(s)+qDv+\varepsilon+Bv
=
q\max_{k-L\le s\le k-1}e(s)+\eta .
\]

对 i 取最大值得到有限窗口递推。又 qS+η=S。第一块 k∈[B,B+L-1] 的窗口由初始历史和已更新点组成，归纳得到 e(k)≤S+q(H-S)_+。每过 L 个事件，窗口中不再包含前一块之前的状态，再乘一个 q。对块数归纳即得结果。证毕。

## 4. 将在线权重编辑变成算子差异预算

若相邻已接受映射在整个合法域满足

\[
\sup_{z\in X}\|F^{k+1}(z)-F^k(z)\|_w\le\delta,
\]

则

\[
\|p(k+1)-p(k)\|_w
\le q\|p(k+1)-p(k)\|_w+\delta,
\]

若负时间目标历史也满足这个 v（或在 −D≤s<0 数学延拓为 p(s)=p(0)），可取 v=δ/(1-q)，进而

\[
S\le \frac{\varepsilon}{1-q}
+\frac{(qD+B)\delta}{(1-q)^2}.
\]

给定稳态跟踪预算 R，满足 R(1-q)>ε 时，充分的逐事件编辑上限为

\[
\delta\le
\frac{(R(1-q)-\varepsilon)(1-q)}{qD+B}.
\]

该上限来自全域算子差异，不等同于某层参数的裸 Frobenius 范数。有限锚点残差、训练 SSE、单个 Jacobian 或单点 R9 参数通过均不足以证明这个全域上限。需要从具体算子的解析界、输入域和权重映射推导。多个编辑若在一次事件同时生效，应使用合成映射的差异上界；不能把每个单独预算分别用满。

相同精度预算下，q 接近 1 时编辑速度受到平方分母放大；更大 D 或 B 也会降低允许的在线编辑幅度。增加用户数并不自动提升网络稳定性。应把高频反馈限制在具有共同时间和资源契约的局部器官内，远程连接传递稀疏版本化消息或统计量。

## 5. 陈旧参数版本须独立计账

若一次更新实际使用一个完整版本 F^{κ_i(k)}，其中 0≤k−κ_i(k)≤P，则坐标消息的 D 并不自动控制这个版本差。一次调用中从不同版本拼接层、端口或参数的混合映射，不自动满足下面的 Pδ 界；需要原子版本租约，或另行证明该混合映射的差异上界。假设同域、共同 q/w 的相邻映射差界 δ 覆盖所有被读到的完整版本，三角不等式给出

\[
\sup_{z\in X}\|F^{\kappa_i(k)}(z)-F^k(z)\|_w\le P\delta.
\]

可把它计入每次坐标更新的数值扰动，令 ε_eff=ε+Pδ，得到

\[
S\le\frac{\varepsilon}{1-q}
+\frac{[B+qD+(1-q)P]\delta}{(1-q)^2}.
\]

相应充分编辑幅度上限是

\[
\delta\le
\frac{[R(1-q)-\varepsilon](1-q)}
{B+qD+(1-q)P}.
\]

δ 必须覆盖整个映射变化，包括外生输入、路由变化、同时生效的编辑。只限制权重文件变化，不会自动限制持续变化的 Agent 目标。若拓扑或维度改变，还需显式公共状态嵌入与同域不变量。这个界并不支持把外部工具副作用作为数值反馈任意重放。

## 6. 标量精确性检查

令 B=1，F^k(x)=qx+(1-q)vk，固定读取延迟 D，且每次数值误差 ξ=-ε。取整个初始历史

\[
x(t)=vt-S,\quad
S=\frac{\varepsilon+(1+qD)v}{1-q}.
\]

代入更新式得 x(k+1)=v(k+1)-S。误差对所有时刻恒等于 S。故在这类模型中，延迟与目标移动项不能删掉。这个例子取 X=R，映射差异仍为有限 δ=(1-q)v。

另取 q=0、D=0 且 p(k)=vk，同步更新有 x(k+1)=p(k)，因此 e(k+1)=v。若错误地使用固定目标的 ε/(1-q)=0 界，会立刻失败。在线编辑即使完全无数值噪声，也不能自动继承固定权重的零误差极限。

## 7. 验证范围

simulate_tracking_controls.py 只运行明确标记的 Fraction 数学控制：一个三坐标、固定公共增益矩阵、移动偏置、轮换更新和有界延迟的仿射系统；三个标量精确达到上界的消息延迟条件、一个陈旧参数版本条件；以及删除目标移动项会失败的控制。数据与真值都在脚本中公开定义。

这不是 HCSN 原生网络实验、真实用户轨迹、异步多机系统、生产路由或模型效果改善。没有调用真实模型、梯度、超参数搜索或持久化 runtime。数学定理是条件性结论，合成控制核对具体代数及时间索引，不替代证明。

原始参考：
- https://www.mit.edu/~dimitrib/Distr_Comp_Fixed.pdf
- https://doi.org/10.1109/CDC.2018.8619430
- https://research-hub.nlr.gov/en/publications/asynchronous-and-distributed-tracking-of-time-varying-fixed-point-3/
