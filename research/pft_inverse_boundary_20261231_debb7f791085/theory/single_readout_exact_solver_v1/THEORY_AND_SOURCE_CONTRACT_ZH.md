# 精确单读出闭式求解器：来源、算术及验证合同

状态：R2 源码与有限资格设计；未运行求解器或资格，0 模型、native、真实矩阵/特征计算。原 4096 步 PDHG 与全部旧模型结果均保持原样。

## 1. 数学目标与有理核基

输入是固定的有理数 A、b、beta、对称半正定 Q，求
\[
\min_{Aw=b}R(w),\qquad R(w)=|\beta^\top w|+\sqrt{w^\top Qw}.
\]
维数 1≤d≤16、0≤m≤32。这不是当前真实 768 维 checkpoint 的执行入口。

作者解析稿固定版本是 single_readout_closed_form_v1/SINGLE_READOUT_STRUCTURAL_CLOSED_FORM_ZH.md，10975 B，SHA256 056b21e4bb99e13f1a6af34668a232a1baf6d0d2f6a398904ec39f4b76b18a9c；独立数学复核已给出非正交基延伸。

RREF 产生任意 particular w0 与满列秩有理核基 N，ran N=ker A，**不要求 NᵀN=I**。H=NᵀQN、c=NᵀQw0。对 u∈ker H，PSD 性给 QNu=0，从而 c∈ran H。任取 Hzbar=−c 的解，wbar=w0+Nzbar 满足 NᵀQwbar=0，且
\[
R(wbar+Nz)=|t_0+a^\top z|+\sqrt{q_0+z^\top Hz}.
\]
其中 t0=betaᵀwbar、a=Nᵀbeta、q0=wbarᵀQwbar≥0。

若存在 u∈ker H 且 aᵀu≠0，取 z=−t0u/(aᵀu) 消除均值。否则 a∈ran H，任取 Hv=a、rho=aᵀv。rho 与解的选择无关，且固定 aᵀz=t−t0 时
\[
z^\top Hz-(t-t_0)^2/\rho
=(z-v(t-t_0)/\rho)^\top H(z-v(t-t_0)/\rho)\ge0.
\]
这证明所有标量阈值仍然成立。秩亏本身不拒绝：只有 Aw=b 精确不一致才报告 InfeasibleConstraints。容量不足单独报告 CapacityError。

## 2. 一个实二次扩张足够

每个输出使用同一 D≥0，每个分量为 r+s√D，r、s、D 都是精确分数。

- 零二次成本消均值、固定均值两支：w 有理，D=q0。
- t*=0 分支：w=wbar−Nv t0/rho 有理，D=q0+t0²/rho。
- 0<rho<1 的内部支：D=q0/(1−rho)，w=wbar−sign(t0)Nv√D，R=|t0|+(1−rho)√D。此时 wᵀQw=D。

阈值只比较 t0²(1−rho) 与 rho²q0，不先求浮点根。D 是正有理平方时折叠成 D=0 的纯有理表示；否则保留非平方 D，不要求平方自由。D=0 时所有 radical 系数必须为零。符号比较把异号 r、s 的比较降为 r² 与 s²D 的精确有理比较；逆元用有理范数 r²−s²D。

q*=0 分支不做除零。零风险可取整个对偶为零；固定非零均值取 s=sign(t0)、h=0；q0=0、0<rho<1 内部支取 h=−sign(t0)QNv。

## 3. 独立接受谓词

optimality_validator.py 不导入 closed_form_solver.py，不读 rho、H、N 或分支结果作为最优性依据。它共享严格 codec、有理/二次域算术和通用线性方程消元，独立核：

1. Q 对称半正定、实际候选 Aw=b。
2. 令 t=betaᵀw、u=R−|t|，要求 u≥0 且 u²=wᵀQw。因此 R 是实际候选风险。
3. |s|≤1；消元给出 v_h 后，使用原 Q 独立复核 Qv_h=h，再要求 hᵀv_h∈[0,1]。因此 range-Q 接受不依赖共享 RREF 正确性。
4. g=s beta+h=Aᵀlambda。
5. gᵀw=lambdaᵀb=R。

第3项等价于 h∈ran Q 且 hᵀQ†h≤1；v_h 的任意核分量不会改变该值。故 h=Q^(1/2)u_h、||u_h||≤1。对任一可行 x，
\[
R(x)\ge(s\beta+h)^\top x=\lambda^\top b=R(w).
\]
这给出全局最优性，不需要相信求解器如何选择分支。标签仍做 schema 检查，但不参与数学判定。独立性是证明路径独立，不是两套大整数或消元实现的独立开发。

若有人给出另一同值最优解，验证器可以接受；没有强制它等于作者选择的那个点。它不检查额外物理球、F32/native 舍入、模型表现或全网络父身份；需要那些条件时必须另接外部合同。


## 4. 有界输入、临时量与存储

输入必须是原始 UTF-8 JSON bytes，先检查非空及 ≤131072 B，再 JSON 解析及完整原字节 SHA256。对象键不允许重复，浮点/NaN/Infinity 不属于接口。d/m 为真正 JSON 整数，不接受 bool。

每个分数恰为 {"n":"...","d":"..."}：规范十进制、有符号分子、正分母、已约分，分子绝对值和分母 bit_length 均≤128。最多 md+m+d²+d=816 个输入分数；每个整数最多39个十进制有效数字，完整合法维数/位宽表示可放入输入字节上限。维数或编码超界明确拒绝，不剪维度、不量化。

Arithmetic 对每个归一化分数的分子/分母执行 8192-bit 工作上限；每次求解或验证最多 1,000,000 个已定义的 rational operation。调用方可降低该上限，不可提高。计数仅覆盖 Arithmetic 方法调用。Fraction 构造/约分、isqrt、JSON/hash、代码中的直接比较、Python 运行时与其他工作不纳入此计数；它不是全部操作、机器指令、CPU 或 RSS 上界。CPU/AS/wall 另由完整监督器约束。

每次 Fraction 运算先检查两个操作数；未约分乘积最多16384 bit，加减分子临时和最多16385 bit。归一化结果重新受8192-bit门约束。后续乘法必须重新过门，不能先生成无限链再检查。isqrt 只接收已受限 D 的非负整数分子/分母。Python 任意精度保留精确值，没有固定机器字溢出语义。

这些容量不是“所有128-bit输入都可完成”的保证：消元膨胀或预算耗尽可能拒绝一个数学可行问题。容量异常不转写成不可行、非最优或 rank 失败。完整一次执行还需外部 CPU/AS/wall/单次终态门。

输出使用同一全局 D，最多 82 个 quadratic scalar 加一个 D，即165个分数。8192-bit整数十进制长度≤2467，加符号、JSON键与分隔后完整固定维数证据小于 820000 B；序列化及读回仍硬检查 ≤1048576 B。JSON 超深嵌套转为容量拒绝。输出不内嵌求解路径的大矩阵或日志。

## 5. 四个源码职责

- exact_arithmetic.py：受限 Fraction、共同二次域、精确符号、RREF 与 PSD Schur 检验。
- exact_problem.py：严格输入/输出 codec、字节与位宽门、问题原字节绑定。
- closed_form_solver.py：有理核基、二次中心化、ker H 均值消除、精确 rho 分支、显式对偶。
- optimality_validator.py：从原问题独立验证实际候选和同值上下界，不导入求解器。

所有模块 import 时不求解、不生成数据、不访问模型或 native。PSD 检验对零 Schur 对角必须同时要求剩余行全零；仅检查对角非负不足。

## 6. 有限资格准备

QUALIFICATION_PLAN.json 声明21个正求解例、4个已知精确算术恒等式、16个输入/容量拒绝、15个证据拒绝，共56个预设 family。重点为全部解析分支、非正交核基、q0=0/rho=1、rank冗余、单位输入位宽边界，以及真正有意义的独立拒绝。

正例既须通过独立接受谓词，也核独立写定的权重/风险等式，不只断言 solver 能验自己。证据拒绝在一份已验正证据上作明确修改；其中一项保留合法候选和合法但不紧的零对偶，验证器必须拒绝同值不成立。

预案内层 CPU10/12 s、AS128 MiB、wall15 s、1 CPU、nice15；外层20 s/256 MiB。最终执行须另冻结具体 checker、监督器、完整源SHA、host/Python身份和 create-only attempt。当前未创建执行终态，实际56项通过数为0。没有模型、native、旧资格、真实768维矩阵或任何云科学请求。

## R1 差量状态

R0 已仅作语法编译，未求解。R1 按作者指示统一 optimality validator / primal-dual witness 名称；数学路径不变。P12 明确覆盖 q0=0 且非零 t0 的核方向消均值，P17 明确 beta=0。R1 写定时执行环境 offline，因此未声称已编译 R1，更未运行资格。完整 checker、监督器与 host 合同仍待补齐后审阅。

## R2 完整有限接口

qualify_exact.py 已写定 56 个 family、112 条正常 STARTED/VALIDATED ledger：21 正求解；4 已知算术恒等式；16 输入/容量拒绝；15 witness 拒绝。新增 C15 临时替换共享求解 helper 为错误的零 preimage；原 Q 乘法必须拒绝，finally 恢复。正常预期 solver 36 attempted/21 returned/15 raised，validator 同为36/21/15；这不是0求解的执行报告，当前实际仍未运行。

run_once.py 保留已审几何资格监督器的 PDEATHSIG、固定未回收 PID/starttime/会话、受控进程组清理、唯一 reap、外部 protocol SHA、源及计划两端核验，改动集中在本资格的产物验证与源/字段名。不得仅凭内层成功报告结束；必须有外层明确终态及完整112条ledger、21份原始输入/输出 witness 与身份连接。

protocol.template.json 中 task_root/host/affinity 为 null，明确不可执行；最终只能由真实只读 host/Python 观测形成新的私有协议。当前执行环境 offline，R2 未编译、未导入目标模块、未运行任何资格。源码/模板的固定 Git 提交用于审阅，不是一次运行许可。原 R0/R1 源身份及所有旧实验保持。
