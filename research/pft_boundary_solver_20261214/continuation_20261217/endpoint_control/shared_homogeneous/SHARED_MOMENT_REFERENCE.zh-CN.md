# 共享矩阵端点可达性：精确 Fraction 参考实现

## 作用与输入语义

本参考实现将共享齐次控制的充分统计判据变成可执行的精确有理数诊断：

\[
\dot H=A(t)H,\quad H(0)=X,\quad H(T)=Y,\quad T>0.
\]

A 是允许随时间变化的实矩阵，控制只要求有限 L² 能量；没有整数、幅度或时间不变限制。输入是相同坐标系统中的真实配对行 (x_i,y_i)，在数学约定中它们分别组成 X、Y 的列。代码接口则接收常见的 n×d 行列表。

实现使用 Python 标准库 Fraction。外部系数必须是 int 或 Fraction；不接受 float 或 bool，不使用 rank 容差。输出为可达性决定、精确最小二乘残差以及一个正行列式末端映射 F 的见证。它不计算一般情形的最小能量控制路径，也不把 F 称为恢复出的 LLM 权重。

数据入口 moments_from_rows 按对齐行计算

\[
S=\sum_i x_ix_i^\top,\qquad
B=\sum_i y_ix_i^\top,\qquad e=\sum_i\|y_i\|^2.
\]

SharedMoments.merge 精确相加这些数值，并要求 dimension 与 coordinate_contract 字符串完全一致。coordinate_contract 是引用程序的语义标签，不是身份认证或模型来源证明。接口没有样本 ID 去重协议；调用方必须按其任务合同处理分片覆盖与配对关系。本实现不改变任何现有 native 入口。

## 精确伪逆的构造与证明

对真实配对行，S 是 PSD。取 S 的独立列组成 C∈Q^{d×r}，其中 r=rank S。定义

\[
C^+=(C^\top C)^{-1}C^\top,\qquad
R=C^+S(C^+)^\top.
\]

当 r>0 时，R 为正定矩阵，且

\[
S=CRC^\top,\qquad
\boxed{S^\dagger=(C^+)^\top R^{-1}C^+.}
\]

证明令 P=CC^+，它是 range(S) 的正交投影。S=PSP 给出上述分解。将候选 S† 与 S 相乘，两侧均得到 P，所以四条 Moore–Penrose 恒等式成立。所有矩阵运算只涉及整数或 Fraction；不需要数值正交化、特征值或浮点伪逆。r=0 时 S†=0。

源码在构造完成后实际检查四条精确 Moore–Penrose 恒等式。对绕过行构造器直接给出的对象，还检查若干必要前提，例如 Gram PSD、rank S≤row count、B 是否消去 Gram kernel，以及最小二乘残差非负。违反这些前提抛出 MomentAssumptionError，不伪装成对一个真实配对数据集的“不可达”结论。这些检查本身不认证统计的外部来源。

## 判据及决定分类

令

\[
F_0=BS^\dagger,\qquad
\varepsilon=e-\operatorname{tr}(BS^\dagger B^\top).
\]

真实配对统计满足

\[
\varepsilon=\|Y(I-X^\top S^\dagger X)\|_F^2.
\]

程序据此依次检查：

1. ε>0：报告 linear_relations_incompatible，表示不存在同时满足所有端点的线性映射。
2. ε=0 但 rank B<rank S：报告 rank_collapse，表示存在精确线性拟合，却不能由可逆基本解实现。
3. 满 row rank 且 det F_0<0：报告 orientation_reversal。
4. 其余符合条件的情形：报告 reachable，并构造 det F>0 的末端映射见证。

第三步中满 rank 的 F_0 是唯一可能的末端线性映射。低于满 rank 时，将输入基 C 和输出基 F_0C 分别补齐；由两个完整基定义 F。如果行列式为负，只翻转一个未约束输出补基方向。该操作保留所有受约束方向，同时把行列式变正。

每个返回的见证都再次精确检查

\[
FS=B,\qquad
\operatorname{tr}(FSF^\top)-2\langle F,B\rangle+e=0,\qquad
\det F>0.
\]

在真实配对统计前提下，第二个等式正是 ||FX−Y||²_F=0。测试还会使用原始行，直接逐点检查 Fx_i=y_i，而不是只复述矩方程。

r=0 时，零目标能量给出恒等映射见证；非零目标能量会被残差条件拒绝。empty_moments 是合并的零元，表示没有端点约束，不改变已有非空样本的诊断。

## 最小使用例

~~~python
from shared_moment_reachability import moments_from_rows, diagnose_reachability

stats = moments_from_rows(
    [(1, 0, 0), (0, 1, 0)],
    [(1, 0, 0), (0, -1, 0)],
    coordinate_contract="state-frame-v1",
)
decision = diagnose_reachability(stats)
print(decision.as_dict())
~~~

这是 rank 2<3 的取向修正例子。数学上可选的见证为 diag(1,−1,−1)，其行列式为正。若把问题改为二维满 rank 的 diag(1,−1)，则无法借助未约束补空间修正取向，必须拒绝。

同 S/B、不同 e 的必要反例也保留在测试中：X=(1,1)，Y=(1,1) 与 Y=(0,2) 都产生 S=2、B=2，但分别有 e=2、4，故残差分别为 0、2。仅凭 Gram 与 RHS 不能区分这两个情况。

## 测试设计与冻结回执

测试套件包含 12 项。执行状态必须以冻结回执中的实际结果为准，源码文件的存在不等于测试已经运行。

独立穷举部分遍历所有 81 个 2×2 初态矩阵与 81 个目标矩阵，元素取自 {−1,0,1}，共 6,561 对。oracle 从原始列行列式和堆叠 row space 的 2×2 minors 判断可达性，不调用 S/B/e 判据、RREF 或伪逆实现。每个被接受的输出还逐行核对原始端点，并通过 Leibniz 行列式核验其正取向。

分片部分使用一个预先声明的正行列式有理 4×4 映射、22 对合成有理样本以及 4 个分片。检查 24 个分片顺序与 3 种合并树，共 72 个完整诊断。它们必须得到完全相同的统计量、恢复完全相同的唯一末端映射，并逐点满足全部 22 个原始行。

另有定向测试覆盖零 rank、空合并元、满 rank 负行列式、rank collapse、低 rank 补空间翻号、局部均可达但合并后冲突、非正交列基下的精确伪逆，以及无单一实矩阵对数但允许时间变化时可达的 diag(−1,−2)。

冻结命令：

~~~bash
python3 freeze_shared_moment_reference.py --executor-label ACTUAL_EXECUTOR_LABEL
~~~

runner 对 source 与 tests 的 Git blob 固定校验，记录执行前后 SHA256、Git blob SHA、实际 Python 与平台信息、unittest 原始输出、成功/失败数和结构化检查证据。失败或 source pin 不匹配时不记录成功。运行所需 Python 版本为 3.10 或更新，只依赖标准库。

## 范围边界

所有决定都明确标记 source_authentication_established=false、sample_identity_or_overlap_verified=false、historical_weights_recovered=false。完整判据是对同坐标真实配对行的条件性数学结论；声明统计通过 PSD、形状或精确代数检查，不能替代数据来源、样本配对或有界整数行真实性的证明。

这一实现支持共享 Hepta 参数块的精确统计合并研究。它不把局部 cell 的成功等同于全局共享成功，不改变原 ridge 求解器与 scalar affine 路线，也没有据此声称原生性能、实际模型训练收益或网络传输成本已经得到改善。

完整数学证明见 [SHARED_ENDPOINT_CONTROL_PROOF.zh-CN.md](../SHARED_ENDPOINT_CONTROL_PROOF.zh-CN.md)，Git blob c0ce012c83ddbd27aef0726d128a7c23458c447a。

## 本次实际执行

[冻结回执](SHARED_MOMENT_REFERENCE_RECEIPT.json)记录 Mac / Python 3.14.3 / arm64 实际运行：12 项全部通过、零失败/错误/跳过。6,561 对中，可达 1,409、线性关系不相容 2,384、秩塌缩 1,616、满秩取向反转 1,152。全部 1,409 个可达返回值通过原始端点与独立行列式检查；22 对四维样本的 72 个合并结果也全部相同。约 1.074 秒仅描述此次合成代数测试耗时，不是模型训练性能测量。

原始执行包装见 [MAC_EXECUTION_EVIDENCE.json](MAC_EXECUTION_EVIDENCE.json)，源码/测试/runner 固定来源见 [SHARED_MOMENT_REFERENCE_FREEZE.json](SHARED_MOMENT_REFERENCE_FREEZE.json)。根审阅另行读回四份原件及三份源码，校验字节、摘要、嵌套回执和执行前后来源绑定；见 [ROOT_INDEPENDENT_READBACK.json](ROOT_INDEPENDENT_READBACK.json) 与 [review_shared_moment_readback.mjs](review_shared_moment_readback.mjs)。这次读回没有重复上述 Python 测试。
