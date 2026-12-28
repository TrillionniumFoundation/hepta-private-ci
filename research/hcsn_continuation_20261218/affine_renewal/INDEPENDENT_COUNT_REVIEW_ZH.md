# 仿射再生计数与导数的独立复核

复核者：`latest_audit`。这是对根代理实现的 `operator.py` 和 `reference.py` 的独立代数审阅；同一复核者另外编写了 `state.py/state_checks.py`，没有把对自己代码的检查称为另一位审阅者的审计。本阶段只做 AST 解析，没有导入或执行本模块数值函数。

审阅的 operator SHA256 为 `48c888b2066d59f9b2174ac7b44d3bf078b4584ccb1c194b4b612642d0d9ed50`，reference SHA256 为 `2737822df696c1ca0deb329892a478933daa7c2c970ea343f60534b2ad9ec809`。

## 首达 CDF 与密度偏导

令 z=(x+at)/(sigma*sqrt(t))，R=exp(-2ax/sigma²)Phi((at-x)/(sigma*sqrt(t)))，phi 为标准正态密度。独立求导得到

\[
F_x=-2\phi(z)/(\sigma\sqrt t)-2aR/\sigma^2,\quad
F_a=-2xR/\sigma^2,
\]

\[
F_\sigma=2x\phi(z)/(\sigma^2\sqrt t)+4axR/\sigma^3,\qquad F_t=f.
\]

漂移导数中的两个正态密度项通过 exp(-2ax/sigma²)phi((x-at)/(sigma*sqrt(t)))=phi(z) 抵消。源码 fx/fa/fs 一致；R 的 erfcx/log_ndtr 两分支也与反射项相符。

密度对 x、a、sigma、t 的偏导是 f 分别乘

\[
1/x-(x+at)/(\sigma^2t),\quad -(x+at)/\sigma^2,
\]

\[
-1/\sigma+(x+at)^2/(\sigma^3t),\quad
-3/(2t)+(x^2/t^2-a^2)/(2\sigma^2).
\]

源码的四个位置与符号正确。

## 再生链与连续不应期

第 k+1 次事件使用距离 x0+k*xr、有效时长 T-k*r。其 CDF 对六个参数 `(x0,xr,a,sigma,r,T)` 的链为 `[Fx,k*Fx,Fa,Fsigma,-k*f,f]`；密度链的 r/T 分量则为 -k*ft 与 ft。源码顺序正确，没有漏掉 reset 距离的 k 或不应期负号。

二阶矩权重为 2k+1；variance 的梯度为 second_gradient-2*mean*mean_gradient，正确处理了事件依赖。mean 对 r 的导数为 -Σk*k*f，因而非正；intensity 与 variance 不能套用相同单调性。

在每个 r>0 的邻域，可能的 k 有统一有限上界。新项在 T-k*r=0 处具有 exp(-c/t) 的无限阶平坦延拓，因此 floor 支持变化不产生遗漏的边界导数。严格正距离与扩散是必要前提。

## 参考与资格设计

reference 使用独立 erfc 公式和 mpmath 求导；再生采样逐次生成独立等待时间并加 r，没有使用计数尾和。a<0 时 inverse Gaussian 的 mean=x/|a|、shape=x²/sigma² 正确。a>0 时按 exp(-2ax/sigma²) 选择是否命中，条件时间分布等于漂移 -a 的等待时间；a=0 时采用 x²/(sigma² Z²) 的 Levy 表达，正确。

已阅读 qual_checks.py 的高精度偏导、空间首达卷积、采样直方图/均值以及取整延迟负对照。它们作用不同，保留原始结果并按冻结阈值判断，没有把采样均值当作解析导数 oracle。Monte Carlo 的有限置信带是随机资格，不能表述为确定性定理。

新增状态实现使用正值 cohort 公式；mass 通过独立概率差分别计算。状态资格在 reset 处分段积分密度，并用独立高精度时间卷积逐 cohort 核对；端点平方根奇性通过明确变量代换消除。三种漂移共 6 条状态记录，写入前没有执行。

没有发现阻断固定协议资格的代数错误，源码 AST 解析通过。浮点、Monte Carlo 与有限网格的实际结果仍须正式运行；本文件不提前报告通过，也不把仿射闭式结构扩展到任意反馈边界或未知暖态。
