# 连续时钟 NDU：固定制造解的有限数值资格

## 1. 身份与范围

本目录是新的、独立的周期一维数值 profile。它只调用 Python 标准库，不导入旧 H1 kernel、不修改其 admissible domain、不调用 Hepta 400 状态物理、不读任何训练、验证、确认或自然媒体数据。旧 H1、固定决策时钟、reset/age 过程和已完成研究全部保持原样。

数学出处是已发布的 continuous_ndu_clock_20261225 完整证明及条件 essential supremum 附注，冻结提交：
7375be7da782e54683699cd15f6cafb0871fef7d。
母稿 THEORY_ZH.md SHA256：
f2ef96449639dcb0d27db41f0c8a89bc2e12623f87b7d01461766e1db95e58a5。

这里的研究问题很窄：在明确的光滑周期制造解上，物理扩散步和 NDU 决策步同时缩小时，正确的系数缩放是否表现出一致误差下降；两个故意错误的时钟缩放是否保留非消失偏差。数学一致性证明在前，以下是有限机器计算的可复查检查，不是 PDE/BSDE 一般收敛定理的替代品。

本稿和所有代码都在任何本 profile 求根、制造解求值或网格迭代之前固定。首次运行必须绑定完整实际发布 commit 和 SOURCE_MANIFEST。静态 AST/compile 不导入这些模块，也不构成数值资格。

## 2. 方程与制造解

在周期空间 x∈R/Z、t∈[0,1]，固定
rho=0.2，kappa=0.1，A=0.25，b=0，sigma=1。
目标方程为

V_t + (1/2)V_xx + r - rho V - kappa V³ - A V_x² = 0。

指定光滑函数

V(t,x)=0.3+0.1 sin(2 pi x)+0.02 t，

并由恒等式定义

r(t,x)=-0.02-(1/2)V_xx+rho V+kappa V³+A V_x²，
V_x=0.2 pi cos(2 pi x)，V_xx=-0.4 pi² sin(2 pi x)。

终端值为 V(1,x)。在理想实数算术中，此 V 由代入严格满足方程。|V|≤0.42，声明的统一终端界 G=0.5；利用 pi²<10、|V|≤0.5，可得 |r|<3，故采用 R=3。程序逐点用实际 host math.sin/cos/pi 计算，不把这些浮点值冒称严格实数取值或有向区间。

固定 M∈{8,16,32,64}，dx=1/M，h=dx²，N=M²，x_j=j/M，t_n=n/N。周期相邻 j±1。每个网格的 V、r 只计算一次并保留，三种方案读取相同的原字参考值，避免把相同参考重复工作计成三个独立来源。

## 3. 正确时钟和两个错误对照

令 u_-、u_+ 为下一时刻相邻值，z=(u_+-u_-)/2。先求唯一实根

a_h w + b_h w³ = (u_-+u_+)/2 - A_h tanh²(z)，

然后令 u_j^n=w+h r(t_n,x_j)。

三种固定变体如下：

| 名称 | a_h | b_h | A_h |
|---|---:|---:|---:|
| correct | 1+h rho | h kappa | A |
| risk_extra_h | 1+h rho | h kappa | h A |
| reaction_unscaled | 1+rho | kappa | A |

这是代码中的完整定义。错误对照不是另一个被声称正确的 NDU，也不用于重新选择系数。

对光滑 phi，z=sqrt(h) phi_x+o(sqrt(h))，所以 tanh²(z)=h phi_x²+o(h)。风险项已经是一阶 h 项；correct 的 A 不再乘 h。反之，risk_extra_h 将其降为二阶，极限丢掉 -A V_x²。反应项来自隐式逆映射；若不缩放 rho/kappa，则每个趋于零的物理步仍发生有限效用收缩，不能趋于本稿方程。

固定 x=0 的局部一致性检查保存
(S_h phi-phi)/h：
risk_extra_h 的缺项极限为 +A(0.2 pi)²。
另对常数 phi=0.3、r=rho phi+kappa phi³，correct 的缺陷趋零；reaction_unscaled 的单步有限收缩除以 h 发散。局部数值逐项报告，不替换下文完整网格对照。

## 4. 单调性、稳定性与求根的证据边界

对称二点核的全局 child 单调性由母证明给出；三变体的 A_h≤1/4，均小于对称全局阈值 3 sqrt(3)/4。各自 a_h≥1，b_h>0，因此严格递增三次多项式有唯一实根。常数比较在实数模型中给出

|u_j^n|≤G+R(1-t_n)≤3.5。

据此新接口仅接受 children∈[-4,4]、RHS∈[-8,8]；这些是本固定研究的新注册范围，不是放宽既有 H1 接口。若机器结果超出声明稳定包络加 1e-10 的诊断余量，保存已经返回的整层再失败，不改变范围继续运行。

实际求根采用奇对称 reduction、正半轴 bracket 内的 Newton 步，必要时回退二分。每根最多 64 次更新。停止条件为本机重新求值的三次残差
|residual|≤2^-49 max(1,|RHS|)。
每根记录值、带符号残差、更新数和多项式求值数；全局计数包含进入、返回、导数求值和所有更新。浮点 bracket 或 residual 不是严格实数包络。表示停滞、非有限值或迭代耗尽均显式失败，第一次失败原件不改、不自动重跑。

独立 scalar 对照用 Decimal.from_float 读取已保存的 RHS、a_h、b_h，即对这些 binary64 字的精确十进制表示，90 位工作精度作 320 次二分。它检验不同求根路径的数值一致性；90 位 Decimal 仍有舍入，报告不将它称为向外区间或通用误差上界。固定允许根值差 5e-13，同时检查实际 residual 门。

## 5. 固定矩阵、验收及完整成本

首次单次运行按以下次序进行，不根据中间结果调参：

1. 三变体 × 四 h × 六 RHS（-3,-0.3,-1e-6,0,0.3,3），72 个 scalar roots；12 个无效输入须在 root 工作进入前拒绝。
2. 四 h 的制造点三变体，加常数反应两变体，20 个局部 roots；共 12 次制造公式求值。
3. M 按 8、16、32、64 排列；每个 M 按 correct、risk_extra_h、reaction_unscaled 排列，共 12 完整 backward grids。

完整成功时网格 root calls 为 3 sum_M M³=898560；加资格 roots 得 898652。参考公式调用 sum_M(M²+1)M=299640，加局部 12 得 299652。Decimal 独立参考为 72×320=23040 次二分。每个多项式/导数和实际更新次数均使用实际 ledger，不从理论次数替代。没有生成器、QVI、encoder、actor、训练或梯度调用。

每个完整网格报告 t=0 的 sup/RMS 误差、全时空 sup 误差及位置、最大实际 cubic residual、最大绝对值和实际墙钟。所有三变体都完成保存后再判断以下事先固定的经验检查：

- correct 的四个 t=0 sup 误差严格下降；
- M=64 correct sup 误差小于 0.01；
- 后两段 log2 误差比在 [1,3]；
- 两个错误变体各自在 M=64 的 sup 误差大于 correct 的四倍。

这些是本制造例预定的有限验收线，不是已被运行确认的数值，更不是普适收敛率定理。只要有一项失败，完整结果依然保存，退出非零；不得看过结果后重订阈值。

## 6. 原件格式与失败保全

每个网格 terminal 保存 little-endian f64；每个 backward 完整层按 j 顺序，保存格式 <dddHH：u、w、带符号残差、更新数、equation evaluations。层文件按 n=N-1 到 0。参考文件格式 <dd 保存 V 和 r，按 n=0 到 N。整层写入、flush/fsync 后才计算该层误差、稳定性和后续断言。scalar 返回先写 journal，再作独立 oracle 和断言。

全成功的主 binary 大小可预先计算：898560×28 + 299640×16 + 3×120×8 = 29956800 bytes。另有小型 JSON、journal 和来源快照。每个文件上限16MiB、科学原件累计门64MiB。执行器对最终 ZIP 再检查32MiB运输门；该门是归档后的事实检查，不是成功前置保证。若运输超限，保留原 ZIP 和全部前缀并单列运输失败，不能擦去已完成科学或重跑。

保全只在操作系统 I/O 成功的条件下成立。异常时尽力保存当前已返回 rows、pending root 参数、ledger 和最后完整层；硬 kill、磁盘失效或写入失败可能只留下先前持久层，不能声称任何中途内存值已完整保存。returned/completed 计数与 durable bytes 分开报告。不会把被拒绝请求、失败 root 或丢失原件称为通过。

## 7. 实际执行与结果解释

supervise.py 在启动科学 Python 前读取 expected SOURCE_MANIFEST SHA，并逐一核全部源字节；把已核 bytes 写入新 source snapshot，再以 -I -B 启动单个 child。child 再核全部 source，之后才把该目录加入 import path。没有第三方依赖、没有自动重试。

计划使用实际可用且已授权的 rog 标准 native CPU，不伪称 Colab/Kaggle。它不是旧实验的同环境续跑；记录当前 Python/executable SHA、math extension SHA、platform/libc。请求单线程、native CPU quota100%、nice15、memory1GiB。child CPU100/105s、地址空间768MiB、协作100s；supervisor 从 Popen 返回起 wait120s，超时杀整个组并等待终止；native h 外层180s为归档留余量。这些是不同时间起点，不能说120s包含调用前排队、源准入和归档。

首轮先完整 source 发布，再根代理授权唯一执行。结果即使通过，也只支持本例的时间缩放实现及有限网格数值行为；不证明全模态大模型训练收益、一般连续 NDU 的 HJB comparison、自然四模态目标后验、HIA 连续算子、400 状态 reset/age 连续极限或全局神经最优。
