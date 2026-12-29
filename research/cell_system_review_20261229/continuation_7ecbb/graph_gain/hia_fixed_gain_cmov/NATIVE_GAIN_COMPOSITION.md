# 固定 gain 原语到条件异步比较界的组合

对象是六词固定系数原语及冻结的七维**比较图**，不是七类生产细胞的实测增益。
本次仅作整数推导与已有记录的只读重算；没有执行 native，也没有重跑 Rust。

## 1. 精确数学域与返回值

令 \(U=2^{32}-1\)、\(Q=2^{29}-1\)、\(H=2^{30}-1\)。合法参数满足
\(0\le x,y\le U\)、\(0\le\eta\le H\)、\(m\in\{0,1\}\)，且
\(x=8q_x+r_x,y=8q_y+r_y\)，\(0\le q_x,q_y\le Q\)、\(0\le r_x,r_y\le7\)。
原 checked guards 唯一确定 \(q_x=\lfloor x/8\rfloor,q_y=\lfloor y/8\rfloor\)；错误 witness abort。
记 \(a=4+m,b=2-m\)，则 \(a+b=6\)，原语应返回

\[
F_m(x,y,\eta)=\left\lceil\frac{ax+by}{8}\right\rceil+\eta.
\]

证明：\(ax+by=8(aq_x+bq_y)+N\)，其中 \(N=ar_x+br_y\in[0,42]\)。
六个严格比较产生 \(C=\sum_{k=0}^{5}\mathbf1[N>8k]=\lceil N/8\rceil\)，
故返回 \(aq_x+bq_y+C+\eta=F_m\)。N=0 和 N 为 8 的倍数均覆盖。
\(aq_x+bq_y\le6Q\)、\(C\le6\)，数值累加不发生 u64 溢出。
mode mask 的 \(0-m\) wrap 是有意的模运算；其 XOR/AND 选择恒等式另经独立复核。

## 2. 完整 u32 box 闭合，而非只覆盖抽样轨迹

由系数非负，所有合法输入均满足

\[
0\le F_m\le\left\lceil\frac{6U}{8}\right\rceil+H
=3\cdot2^{30}+(2^{30}-1)=2^{32}-1=U.
\]

上界在 \(x=y=U,\eta=H\) 对两个 mode 都达到，不能再放宽 noise 上界而保留全 box 闭合。
若完整初始延迟窗均在 \([0,U]^7\)，每次更新取合法历史、传入正确 quotient，未更新坐标保持，
则逐事件归纳得到所有后继状态仍在该 box；这一不变性本身不要求更新公平性。
这不把非法 witness 的 abort 当作图更新；host 必须正确构造参数并按错误合同处理失败。

## 3. 32 条冻结轨迹的只读映射检查

输入是 [原归档](../../cloud_graph/graph_result.zip) 与 [原 RESULT](../../cloud_graph/RESULT.json)。
归档 SHA：`8f9ce84c8a815fbed943225ddab1471c6e615686b2ae677d750896366f058654`。
独立扫描核对全部 32 个压缩/解压 SHA、长度及四个冻结源文件 SHA；没有 import 作者 generator/checker。
逐 event 按冻结 seed 重建 mode、49 个 delay 和 noise；对每个 active 坐标 i，令
\(j=(i+1)\bmod7\)（mode 0）或 \(j=(i-1)\bmod7\)（mode 1），读取
\(x=e_i(t-d_{ii}),y=e_j(t-d_{ij})\)，取 divmod(x,8)、divmod(y,8) 得到 witness。
逐项检查 \((ax+by+7)//8+\eta\)、quotient/六阈值公式和保存的 next[i] 完全相同。

| 扫描项目 | 实际结果 |
|---|---:|
| 轨迹 / 转移 / 对应原语参数组 | 32 / 13,440 / 53,760 |
| mode 0 / mode 1 参数组 | 27,057 / 26,703 |
| x、y 最大值 / quotient 最大值 | 117,441,385 / 14,680,173 |
| 更新输出最小值 / 最大值 | 7 / 85,983,878 |
| noise 范围 / 最大舍入残差 / 最大总扰动 | 0…8 / 7/8 / 71/8 |

所有参数组均在上述合法域，inactive hold、D∈{0,1,3,9} 和滑动公平性也逐项通过。
scanner SHA 为 `85fb6ca619efb8f1ef8ae9ddf97767a1a33259d457d87ab8fbfb4280da84efbd`。
[独立扫描脚本](COMPOSITION_CHECK.py) 和 [结果](COMPOSITION_CHECK.json) 保存了归档、四源文件及 32 条轨迹的身份。
复现命令为 `python3 -B COMPOSITION_CHECK.py <repo-root> <new-output.json>`，只用标准库读取冻结数据并做整数计算。
这些参数组由旧记录构造，**不是 53,760 次 native 调用**；原轨迹仍是 Python 合成资格。

## 4. 接入现有异步定理需要什么

整数分子给出舍入残差 \(0\le\delta\le7/8\)。在这组轨迹的 \(\eta\le8\) 条件下，
\(e_i(t+1)\le(a/8)x+(b/8)y+9\)。两 mode 共同使用 \(w_i=1,q=3/4,R=9\)，
故 [现有定理](../../ASYNC_THEORY.md) 的半径为 \(S=R/(1-q)=36\)。
全 box 允许的更大 noise **不**自动满足 R=9；S=36 仅用于该受限扰动比较系统。
若任意连续 B 个逻辑事件都更新每个坐标、所有延迟≤D、其余坐标保持，则

\[
e_i(t)\le36+(3/4)^{\lfloor t/(B+D)\rfloor}M_0,\quad
M_0=\max_{-D\le s\le0,i}(e_i(s)-36)_+.
\]

冻结 synchronous 用 B=1，round_robin 用 B=7；不是仅对齐块公平，也不是墙钟延迟界。
同步 active 更新须读取同一 old snapshot 或模型允许的历史，不能顺序原地写回后混入当前事件的新值。

## 5. 原生精化到整图的边界

机器层必须绑定 canonical Core `1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83`
及精化回执的 ELF `525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31`，
并保留回执的 ABI、调用方、栈、loader、abort 和模型/solver 假设；不能换成未证明的字节。
这一精化把每次合法原语调用连接到 F_m；host 的输入编码、历史索引、读写原子性、调度及未来公平性仍需独立资格。
若 e 表示真实神经状态误差，还须另证其受该非负比较递推支配，覆盖门控、学习、量化、reset 和模式切换。
当前七维系数不能移作七类生产细胞增益；完整图尚未实际通过 HIA 执行，TemporalTrace V2 也未由此获资格。
有限 32 条前缀检查不保证未来轨迹；原语精化与 self-baseline unchanged 不证明任务收益、后继采用或生产 RSI。
