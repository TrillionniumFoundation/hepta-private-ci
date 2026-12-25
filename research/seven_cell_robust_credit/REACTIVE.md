# 允许后续反应时，怎样快速判定单次写入是否值得

[事先登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcd71e6668484468e079e68b9b71f4fd85dc2f4b/research/seven_cell_robust_credit/REACTIVE_PLAN.md) · [动机与定点误差](WRITE_CREDIT.md) · [算法](reactive_credit.py) · [检查与计时](reactive_check.py) · [边界测试](test_write_adjoint.py) · [逐来源结果](reactive_result.json) · [第一次](reactive_time.json) · [第二台机器](reactive_repeat.json)

**建议用于已结算的离线配对审查。** 允许删除后重做决定，682 个写入的后续调用数差与原生 HIA 重放逐项相符。连续代理与正向有理数展开完全相等。误差界直接确定 679 个符号，MarkDollar 有两个、auscafe 有一个需要精确复算。合计 682 个符号均与完整整数重放相同。未做数值回退的点只提供有界近似金额和符号。不能据此在写入瞬间预测未来真值。

## 从一次写入跳到下一次

对外生输入 \(x_i\) 和固定半径 \(r\)，若写入 \(m\) 或保留旧值 \(m\)，从下一步起首次触发时点恰为

\[
j(i,m)=\min\{k>i:\ |x_k-m|>r\}.
\]

未命中时取计分终点 \(E\)。在存有区间最小、最大值的树上，自左向右枚举后缀的标准分解。完全处于闭区间 \([m-r,m+r]\) 的结点不含触发。首次超出的结点优先下探左子树，返回最早超出时点。末端填充不会制造越界。第一次实现曾在走完右边界后重新回到根，已修正并为每个长度 1 至 6 的三值序列逐后缀和半径穷举核对。

设 \(M_i\) 为原路径记忆，\(s\) 为进入当前步的时间迹差。若保持到 \(j\)，则 \(s'=a s+b(m-M_i)\)。沿用[误差推导](WRITE_CREDIT.md)，把当步两个预测的连续代理平方差之和记为 \(L_i(s',m-M_i)\)。定义永远保持同一值的后缀差

\[
H_i(s,m)=L_i(s',m-M_i)+H_{i+1}(s',m),\quad H_E=0.
\]

每一步是仿射代换与二次式求和，所以 \(H_i\) 只有六个系数。预先计算 \(a^k\) 以及原记忆的折扣和。从 i 保持到 j 的入口差为

\[
s_j=a^{j-i}s+(1-a^{j-i})m-b\sum_{k=i}^{j-1}a^{j-1-k}M_k.
\]

代码对 \(\tau+1\in\{2,4,8,16\}\) 用整数与二进制移位表示分母，区间折扣和由两个前缀得到。令 \(J_i(s)\) 是当前一定写入、此后按阈值做决定的后缀差。于是

\[
B_i(s,m)=H_i(s,m)-H_j(s_j,m)+J_j(s_j),\qquad
J_i(s)=B_i(s,x_i),\qquad J_E=0.
\]

第一项包含整段保持，第二项准确去掉触发后的旧尾部，第三项接入新尾部。由于 \(j>i\)，倒序计算时三个量都已知。\(J_i\) 仅是一元二次式。另存每个后缀的写入数 \(N_i=1+N_{j(i,x_i)}\)，\(N_E=0\)。对每个真实写入 t，先查验 \(J_t(0)=0\)，然后用 \(B_t(0,M_{t-1})\) 及 \(N_{j(t,M_{t-1})}\) 得到删除后的预测差与新写入数。后者与原写入数的差乘二即为调用数变化。

对一个来源，索引和全部二次计算共用 O(n log n) 次算术与区间操作、O(n) 个系数和树结点。整数位数随长度增长，不能声称同阶位复杂度。误差界中的 M 取原起始寄存器与计分后缀输入合在一起的极差。落在误差带内的点需单独精确重放，最坏情况下重新达到二次步数。读出若使用第二维迹、权重在干预中更新、写入带有额外随机性或行动能改变输入，本推导均要重做。

## 同一符号任务的时间

| 任务 | 逐次整数重放中位 | 索引加回退中位 | 配对比值中位 | 更快轮数 |
|---|---:|---:|---:|---:|
| 机器一，十二来源 | 102.482 ms | 24.519 ms | 4.396 | 12/12 |
| 机器二，十二来源 | 28.504 ms | 6.637 ms | 4.292 | 12/12 |

计时包括构建索引、求二次式和三次回退。整数后缀重算步数由 47,045 降到 329，此外仍有预处理工作。两边都排除固定的输入、拟合和原路径准备。第二台机器缺少完整数值构建链引入的依赖，采用[独立 CPU 入口](reactive_cpu.py)在临时副本中省去三条计时分支不使用的导入，核对原文件、派生文件、步数和所有输出符号。两机复用相同任务。长度 64 至 1,024 的密集写入额外实验有明显机器波动，第一台 512 步仅 3/4 更快。计时没有测量生产请求、训练速度或推理时延。

## 复核

按[联合构建记录](CANDIDATE.md)准备变量。先重做 2,432 个固定日历写入和 682 个配对重决策，再单独核查后者。独立比较另行调用 171,592 次寄存器与 51,536 次合并更新。四个新测试包括 2,396 个小规模写入。连同原套件共 69 项通过，旧制品完整性测试保留原九库清单。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B "$lab/write_interventions.py" "$work/image21" "$extra" > "$work/credit.json"
cmp "$work/credit.json" "$lab/write_result.json"
python3 -B "$lab/reactive_check.py" check "$extra" "$work/image21" > "$work/check.json"
cmp "$work/check.json" "$lab/reactive_result.json"
python3 -B "$lab/reactive_check.py" time "$extra"
python3 -B "$lab/reactive_cpu.py" "$extra"
(cd "$lab" && python3 -B -m unittest test_write_adjoint)
```
