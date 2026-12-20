# 固定有理向量与假设必要性检查

## 执行范围

这是独立的新菜单。四个步长、五个面板全部执行，不搜索、不抽样、不优化，不重放旧确定性20例。除计时元数据外，所有概率、值、期望、方差、比例与比较都使用整数/Fraction。没有 exp、tanh、cubic inverse、模型或 LP。

令 \(\alpha_0=1/4\)，固定：

| n | h | s=√h |
|---|---|---|
| 2 | 1/16 | 1/4 |
| 3 | 1/64 | 1/8 |
| 4 | 1/256 | 1/16 |
| 5 | 1/1024 | 1/32 |

下面的每个参数化向量，在此四组精确有理 h,s 上各取一次；不存在其他参数。实际输出保存所有原子值、概率和全部一至四阶原始矩，不只保存布尔判断。

## A. 同均值/协方差，quartic 残差不同

两 law：

\[
\begin{array}{c|ccc}
\text{rare values}&-1&0&1\\
\text{probabilities}&h/2&1-h&h/2
\end{array}
\qquad
\begin{array}{c|cc}
\text{diffusion values}&-s&s\\
\text{probabilities}&1/2&1/2
\end{array}
\]

均值均为0，方差均为 h，但 \(E[\xi^4]\) 分别为 h、h²；局部 quartic 的扩散生成元在0等于0。残差除 h 分别为1、h。绝对三阶矩分别为 h、hs，显示 rare 核不满足所需的 O(h^{3/2}) 条件。

每步长两条 case，共8条。有限向量上直接评价四次幂；光滑有界 extension 与反例的极限结论见已冻结证明附录，不由四个点单独推出。

## B. 偏斜三阶矩与 O(h²) 的额外条件

\[
\begin{array}{c|cc}
\text{skew values}&-s&2s\\
\text{probabilities}&2/3&1/3
\end{array}
\qquad
\begin{array}{c|ccc}
\text{symmetric values}&-2s&0&2s\\
\text{probabilities}&1/4&1/2&1/4
\end{array}
\]

均值均0、方差均2h。signed 三阶矩分别 \(2hs\)、0；四阶矩分别6h²、8h²；绝对三阶矩分别 \((10/3)hs\)、4hs。偏斜 law 的 cubic residual/h²=2/s，故仅有前两阶精度和绝对三阶扩散尺度，不给统一 O(h²) 余项。

每步长两条 case，共8条。所记录的发散形式为精确代数式，其渐近解释来自附录。

## C. 随机 reset mark 的两部分风险

当前值 \(v=1/2\)，hazard \(\lambda=1/2\)，无事件条件 law 为 \(v\pm s/4\) 各概率1/2；reset mark J 为0、1/2各概率1/2。完整四原子 law 为

\[
\begin{array}{c|cccc}
Y&v-s/4&v+s/4&0&1/2\\
p&(1-h/2)/2&(1-h/2)/2&h/4&h/4
\end{array}.
\]

全部值在 [0,1]。另外分别保存两个条件 law 的有理原子及矩，避免把混合均值误当条件均值。

\[
E Y_D=v,\quad Var(Y_D)=h/16,\quad E J=1/4,\quad Var J=1/16,
\]
\[
(EJ-v)^2=1/16,\quad E(J-v)^2=1/8,\quad
\Gamma=1/16+(1/2)(1/8)=1/8,
\]
\[
EY=v-h/8,\qquad VarY=h/8-3h^2/64.
\]

完整方差另按条件总方差直接核对：
\[
p_0Var(Y_D)+p_jVarJ+p_0p_j(EJ-EY_D)^2.
\]
将 J 换成均值会遗漏风险率1/32，只保留 mark variance 同样遗漏另一项1/32。四条 case；每条包含完整 law 及两个条件 law。

## D. 风险系数直接作用于一步 variance 时的尺度

重复使用 C 已保存的完整方差，不创建新 law。每 h 取三个固定系数：

| 直接乘 variance 的系数 | 风险罚项除 h 的精确值 |
|---|---|
| \(\alpha_h=1/4\) | \(1/32-3h/256\) |
| \(\alpha_h=h/4\) | \(h/32-3h^2/256\) |
| \(\alpha_h=1/(4h)\) | \(1/(32h)-3/256\) |

共12条 case。逐一保存 \(2\alpha_h\) 并核共同域 [0,1] 的充分单调性门。第三种在四个固定 h 上均不满足该门；这不是声称所有固定 law 都不单调，而是不能援用该共同域保证。有限数值只验证恒等式；极限尺度由冻结附录证明。

## E. 稀有分支不能免除全支持单调性门

取相同两点概率 \((1-h,h)\)：

\[
X=(0,5/2),\qquad Y=(0,3),\qquad \alpha=1/4.
\]
逐点 \(X\le Y\)，但
\[
C_\alpha(Y)-C_\alpha(X)=h(11h-3)/16<0.
\]
共同支持 [0,3] 的 \(2\alpha D=3/2>1\)。四条比较 case，同时完整保存8条二点 law。逆函数严格递增保留反序是解析结论；本菜单不计算 inverse。

## 总菜单及独立算式

主 law28条，共72个原子槽位；C 的条件 law8条，共16个槽位。合计36条 law、88个原子槽位。每 law 分别计算原始矩方差、中心化方差、两两平方差方差，并逐一核相等及非负。

合计36条主 case：A8、B8、C4、D12、E4。D 只复用 C 的方差，不把重复读值计为新 law。完整原始矩求和352项，绝对三阶88项，中心方差88项，两两方差72项。这里是显式菜单计数，不是 Fraction 内部整数操作次数。

这些检查不产生新 NDU incumbent/upper，不验证真实数据或 learned kernel，不证明 PDE 比较、共享 θ 全局优化、encoder Markov 性或原 κ 门。全部原科学结果与阈值保持原义。
