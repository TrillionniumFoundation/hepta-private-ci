# HCSN 两状态算子的连续编辑准入

本阶段把已有精确仿射准入器接到仓库真实的 HCSN event-stem Q24 renewal 路径。代码在
`tools/hcsn/direct_stem_20261227/hia_renewal/edit_admission.py`；
实验入口为同目录的 `qualify_edit_admission.py`。
准入依赖逐字来自 `dc4ed7662e012940e38609116c063721e48cf98f`，
SHA256 为 `6c6db5e367939692becc91626d12e9a89f4d4895137f6e1832575449c0029d98`。
真实系数准备、原生核心和返回日志来自 main
`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。

## 确切对象与单位

实际状态是归一化的边界分数 \(b\) 与 ready 分数 \(a\)，都在 \([0,1]\)。
模型对外的 boundary 为 \(6(b-0.375)\)，不能与这里的 \(b\) 混用。
编辑参数是 `drive_pre/time_pre`，调用原有 `prepare` 和 `quantize`，没有重写通道或
修改系数以满足阈值。本实验不编辑 dense 权重，也没有执行完整 Torch stem。

\(Q=2^{24}\)。五个 Q24 整数系数对应的未舍入物理映射是

\[
b'=d_b b+g a+r_b,\qquad a'=d_a a+r_a.
\]

这里公式中的系数已除以 \(Q\)。令 \(y=(b-1/2,a-1/2)\)，准入器实际接收

\[
B=\begin{pmatrix}d_b&g\\0&d_a\end{pmatrix},\quad
c=\left(r_b+\frac{d_b+g-1}{2},\,r_a+\frac{d_a-1}{2}\right).
\]

这是同一物理映射的精确坐标平移，代码使用整数与 Fraction；不是另造的测试矩阵。
系数 floor 已包含在映射定义中，状态 half-up 舍入带来
\(\epsilon=1/(2Q)\) 的实际更新误差。

固定合同为 \(R=1/2,w=(1,1),H=1,D=2,P=2,E=1/16\)，以及

\[
A=\begin{pmatrix}7/10&1/20\\0&3/4\end{pmatrix},\quad \alpha=3/4.
\]

每个真实 source/candidate 都检查 \(|B|\le A\)、精确盒不变性和扣除
\(\epsilon w_i\) 后的物理误差余量。原 native 的 \(122/125\) row guard 仍保留；
本合同覆盖其中一个更严格的共同增益区域，不声称覆盖所有合法的物理参数。

## 转移、代次和拒绝

一次 transition \(k\) 是从 \(x_k\) 生成 \(x_{k+1}\)，两个坐标全部更新。
初始 map 是尚未完成任何转移时的 anchor。每次 stage 只设置一个待执行 endpoint；
同一 transition 的所有候选都对照上一条已完成 map，而非对照上一个待定候选。
替换待定候选仍只允许 source generation + 1。snapshot CAS 同时绑定 transition、
active、staged 和 state；锁串行化 stage 与执行。

拒绝保留原 active generation，并保留此前已通过的 staged endpoint；
拒绝本身不调用后端，也不推进时钟。执行时才发布一个完整的 map/state 结果。
后端异常、越域或舍入误差过大都会永久 poison 该实验 session，不重试或回退。

参数年龄 \(p\) 选择实际 map 序列中的 \(F_{k-p}\)；
两个状态年龄分别选择 \(x_{k-d_b,b}\) 与 \(x_{k-d_a,a}\)。
年龄不是 generation 差，也不是墙钟时间。没有新编辑的 transition 仍推进年龄。
所有历史状态与版本都来自同一合同，历史存储只保留下次合法读取所需的有限窗口。
该 owner 是进程内研究执行器，不是 HeptaRuntime 的持久化槽位 owner 或认证机制。

## 预算与移动目标

采用已有合同公式，得到

\[
\nu_{\max}=\frac{(1-\alpha)^2E-(1-\alpha)\epsilon}
 {H+\alpha D+P(1-\alpha)}
 =\frac{524287}{402653184}.
\]

真实 `time_pre=0` 给出 duration \(0.525\)。从 drive \(0\) 到 \(0.01\) 的漂移是
\(21333/16777216\)，从 \(0.01\) 到 \(0.02\) 的漂移是 \(21593/16777216\)，二者分别小于预算。
同一 transition 从 \(0\) 聚合到 \(0.02\) 的漂移 \(21463/8388608\) 超预算，必须拒绝。
drive \(-5\) 的真实 \(d_a\) 超过共同上界 \(3/4\)，会保留 gain 拒绝证据。

准入对象是未舍入仿射 map。舍入后的有限状态机器本身没有被证明为严格压缩映射。
若这些运行条件持续成立，令 \(p_k\) 为 \(F_k\) 的固定点，
\(e_k=\|x_k-p_k\|_\infty,L=H+D=3\)，则采用已有移动映射定理：

\[
e_t\le\alpha\max_{t-L\le s<t}e_s+
 \frac{(H+\alpha D)\nu_{\max}}{1-\alpha}+\epsilon+P\nu_{\max}.
\]

窗口正超额每 \(L\) 步至多乘 \(\alpha\)，得到 limsup 跟踪误差不超过 \(E\)。
这不表示从第一步起误差就小于 \(E\)，也不表示不断编辑的系统收敛到同一个固定点。
实验用 prestate \(x_k\) 对照当前逻辑 map \(F_k\)，避免错误地将 \(x_{k+1}\) 当作 \(x_k\)。

## 执行与保留

```sh
python3 -m unittest tools.hcsn.direct_stem_20261227.hia_renewal.test_edit_admission -v
python3 -m unittest tools.hcsn.direct_stem_20261227.hia_renewal.test_qualify_edit_admission -v
python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.qualify_edit_admission --backend integer --output /new/integer-run
python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.qualify_edit_admission --backend native --output /new/native-run
```

native 入口仅支持 Linux x86-64，使用现有固定 SHA256 的 HIA ELF。
它会真实调用两个 native 函数，但不宣称产生了新的 native 算法或新的代码生成结果。
整数入口明确标为 reference，失败不会切换入口。输出目录必须新建。

预先冻结 256 条连续编辑与状态/参数年龄，保留所有 proposal、拒绝、实际转移、独立整数、
Float64 与 RK4 比较。native 路径使用 a09 的逐次 request/return fsync 日志。
每次科学断言都在相关观测保留之后；失败写 FAILURE，完整读回日志后才发布 QUALIFICATION。
保留实际 wall/CPU 时间；未知模型与发现成本标为 null/incomplete，不推断成零。

本闭合范围是两状态固定坐标算子的准入与执行条件。跨 cell 学习、表示对齐、拓扑变化、
hybrid reset、完整网络权重编辑收益、proof-of-useful-work 和 foundation-model 能力仍需各自证据。
