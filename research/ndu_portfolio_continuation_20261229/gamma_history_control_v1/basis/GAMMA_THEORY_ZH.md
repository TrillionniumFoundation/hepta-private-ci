# 未知恒定速率的四相 Gamma belief

## 模型域

一段内 rate r 恒定；新段显式重新声明先验。相位按 0→1→2→3→0 跳转，0/1 为正类。
声明 r~Gamma(alpha,beta)，采用 shape/rate 参数化，beta 单位为秒；本实现固定 alpha=2、beta=2。
初始相位均匀且与 r 独立。观测时间表外生，不因 r 或未建模隐藏状态选择。
观测为离散 ±1；给定当时相位后条件独立，发射不额外依赖 r。
逐位使用原 authored_weights.json 的三路 F32 发射；原固定 rate 不是未知 rate 的观测。
本组件做声明先验后的贝叶斯状态推断，没有梯度、参数拟合、外部模型或 GPU。
它不拟合 Gamma 先验，不处理段内 rate 漂移，不支持任意先验族。

## 闭合的非负混合

令 n=N(t) 为段起点以来总跳数，i 为当前相位，Y 为已有观测。
给定 n，条件跳时分布及相位路径的组合权重不含 r；时间表和发射也不含 r。
联合密度对 r 的依赖始终为 r^(alpha+n-1) exp[-(beta+t)r]，因此

    r | n,i,Y ~ Gamma(alpha+n,beta+t).

保存未归一非负系数 w[n,i]=P(N(t)=n,phase(t)=i,Y)。
乘对应条件 Gamma 密度后求和，得到 r、相位及观测的联合密度。
下一时长 h 内新增跳数 k，积分掉 r 后为负二项分布：

    a=alpha+n, b=beta+t, p=b/(b+h), q=h/(b+h)
    B(k;a,p)=Gamma(a+k)/(Gamma(a) k!) p^a q^k
    w'[n+k,(i+k) mod 4] += w[n,i] B(k;a,p).

观测 y、传感器 s 到达时，w'[n,i] 再乘实际 F32 发射 ell_s(y|i)。
本实现不缩放 joint evidence；若别的实现缩放，w 与所有遗漏质量必须同时缩放并记录尺度。
beta+t 按真实累计秒数推进，不按观测条数推进；它不是离散 hazard 的 Beta 回合模型。

## 截断与单调量

只保存 n=0..M；N(t) 单调，越界路径永不返回保留域。
一次预测新增越界量 d=sum[n,i] w[n,i] P(k>M-n | n,Y)。
整数 a 的 NB 尾可用正项有限和，避免浮点 1-CDF 消去：

    m=M-n+1
    P(k>=m | n,Y)=q^m sum[j=0..a-1] binom(m+j-1,j) p^j.

当前遗漏 joint evidence 为 D=P(N(t)>M,Y)，保存同一尺度的 D_L<=D<=D_U。
预测时二界都加 d；观测时使用该次发射的最小/最大值：

    D_L <- (D_L+d) ell_min
    D_U <- (D_U+d) ell_max.

D 不是单调量；条件后验遗漏比例也可能增减，不能称“单调丢弃后验”。
另记 C=sum_j d_j，其中 d_j 用首次越界时点之前的观测前缀加权。
首次越界事件在同一完整路径空间中互斥，所以 C 单调不减，且 D<=C。
该结论使用离散发射 ell<=1，不能直接搬到可能大于 1 的连续观测密度。
保存 C 的上下界并显式维持它们单调不减。先验尾 U(t)=P(N(t)>M) 同样单调，C<=U(t)。
alpha=2 时有闭式：

    p0=beta/(beta+t), q0=t/(beta+t)
    U(t)=q0^(M+1) [1+(M+1)p0].

当前遗漏上界可取 min(D_U,C_U,U_U)，不改变保留状态。

## 完整模型预测的区间

forecast 在状态副本上推进，不修改保存的 observation-time posterior。
设 S=sum w，A=sum[n,i in {0,1}] w。完整正类概率为 (A+x)/(S+D)，0<=x<=D。
实数精确递推给出

    P(plus|Y) in [A/(S+D_U), (A+D_U)/(S+D_U)].

宽度为 D_U/(S+D_U)，也界定保留域条件后验与完整后验的总变差误差。
A/S 仅是“给定 N<=M 的条件近似”，不是完整 Gamma 模型的精确 posterior。
S=0 不可输出 A/S；本实现要求保留 evidence 下界为正，否则拒绝。
D_L 一般不能只凭总量进一步收紧任意事件区间。

## F64 与数学截断分开

候选存 w 的逐项 lower/upper，正加乘除逐操作向外 nextafter；整数幂由正乘法实现。
NB 尾用正项公式，不用 1-sum；S、A、D 用相容方向生成概率区间并限制在 [0,1]。
单独报告遗漏比例预算、仅保留域的 F64 数值区间宽度、完整概率区间宽度。
外包依赖 IEEE F64 正常舍入及渐进下溢；本次 Fraction 案例只做有限机器资格，不构成全平台证明。
理论尾小于舍入时，不能把只考虑尾的极窄区间当机器覆盖保证。
独立一维 Gamma 积分是数值对照；quadrature error estimate 不是严格积分误差证书。

## 资源与结论范围

M=256 时保留 257×4=1028 个系数；两份 F64 外包共 2056 个数。
预测工作 O(4M²)，动态状态 O(4M)，临时 NB 矩阵 O(M²)；任何缓存须有硬上限。
仅做六条各 12 观测轨迹、两种 forecast，不重复已有 12000 条已知 rate 实验。
可验证的是声明 Gamma 不确定性在连续物理时间下的正混合推断和遗漏界。
不能声称未知 rate 被拟合为正确真值、真实设备 calibration 完成或 RSI 实现。

## 来源

发射原文件：research/hcsn/20270101_phase_type_stem/evidence/authored_weights.json。
SHA256：e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b。
权重 identity：370ad8c2bd3d64bfd4dc8e8bc49b47bd707ae27f38bdbc4f9cfdc4ea75f90712。
数学为独立推导；同组独立审阅确认了条件共轭、遗漏递推和单调量适用条件。
