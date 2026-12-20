# 固定第一轮dual的纯有理诊断合同

只读取原FINITE_PROPOSAL.json（804612 B，SHA256 89d15b74cd0de4dbd34f3164c68090063bca950422dd7423064bfc4f3b27c4de）及原producer源码身份，不import源码。原作业1a295681260-d253-ed9正常保存该文件，ROOT完整字节接收0fe5a2；不把它等同独立重算2304个神经梯度收缩。

## 固定数学对象

先从原48×48保存矩阵、96个原行标签和表示deficit重建全部G∈Q^(291×97)、b、初值x̄=(0,t₀)。同时核保存κ/Q0/target的内部公式与精确RNE表示；不声称重新从codec验证这些κ/Q0。约束为Gx≥b，u± simplex及0≤t≤t₀完整保留。t₀≤1给diam(C)≤√3<2。

只使用原第一轮291个保存dual λ，逐项核λ≥0，不剪裁、不换轮、不求解。η=1/8，数学上y=x̄−ηe_t，原origin的F64减法不作为该等式。

\[
D(\lambda)=\lambda^\top(b-Gy)-\tfrac12\|G^\top\lambda\|^2
\le \min_{z\in C}\tfrac12\|z-y\|^2.
\]

在精确可行x̄处P=η²/2。gap=P−D≥0。投影p的强凸性给||x̄−p||≤√(2gap)；投影变分不等式给

\[
t_0-\min_Ct\le(1+2/\eta)\sqrt{2gap}=17\sqrt{2gap}.
\]

程序只用一次整数isqrt形成√(2gap)的最小Q80有理上端，并检查两侧平方。它不是NDU cubic R调用，也不计算投影点。再与完整96单行下界max(d_j−||A_j||∞,0)取max，得到保存模型min t的区间[lower,t₀]。

第一轮保存iterate可能微小不可行；程序完整计算其291个残差并如实报告。没有用这个点作为feasible primal，不能把primal残差直接充当projection gap。

## 工作与预算

固定31403个保存F64词、64个RNE邻居、113393项有理dot乘法、4608个行最大值比较、1次整数sqrt上端。只用标准库、单CPU/nice≥15、256MiB地址空间。工作6CPU/10wall；发布8CPU/14wall，CPU软8硬9。正常5个payload加manifest，共6件；每件≤1MiB、合计≤4MiB。无solver、模型、VJP、codec、网络、新NDU逆或新candidate。

源码未执行/AST/compile/import。SOURCE完整静态peer：Git 41fa1839d5995863729ffd6132c85612363879ef，DEL ad01e6f7906f66fab7b9ac6cc640a03a9dd2fe78，绑定源码SHA71b7caed…；peer不等于运行或矩阵真实性证明。ROOT唯一审源和执行。

## 输出解释

成功仅说明保存有限模型及该dual的有理结论成立；不能声明原全θ问题不可行、原NDU gap闭合或实际质量改善。若脚本返回UNKNOWN_INCOMPLETE_DIAGNOSTIC/exit1，表示诊断不完整，保留原运行和前缀；不把正常收到的非零进程退出误报为控制层job UNKNOWN。若工具调用终态未知，ROOT只查询同一session，不重放。

