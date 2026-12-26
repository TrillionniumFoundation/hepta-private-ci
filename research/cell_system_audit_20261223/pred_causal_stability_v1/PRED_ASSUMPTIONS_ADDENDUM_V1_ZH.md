# PRED 延迟更新合同的显式条件与量化终端界

本补充对应 `PRED_CAUSAL_TARGET_ZH.md` 的延迟梯度段，以及独立静审 `ARCHITECTURE_STATIC_REVIEW_V1.md`。原两篇文稿、六份产品源码、冻结清单和 16 项代数回执保持原字节；新增本补充不改写原执行历史，也没有重新运行数值程序。

## 1. 固定对象、参数域与度量

先固定同一记录或同一有限批次的特征、目标、损失权重和语义身份。单记录连续代理目标为

\[
F_p(\theta)=\tfrac12(\phi^\top\theta-y)^2+
           \tfrac{\lambda}{2}\|\theta-p\|_2^2,\qquad \lambda\ge0.
\]

所有范数、最近点投影和误差界采用同一个欧氏范数。步长必须是有限的 \(\eta>0\)。固定 \(\phi,y,\lambda\) 时，

\[
H=\phi\phi^\top+\lambda I,\qquad
\|H\|_2=L=\|\phi\|_2^2+\lambda.
\]

同一固定批次的均值损失将 \(H\) 换成均值 Hessian；可采用
\(L\le\max_i\|\phi_i\|_2^2+\lambda\)。这里没有允许把旧记录的特征换成新 encoder、Q/K、target、mask、归一化或坐标语义后继续沿用同一梯度身份。

设 \(\theta_t\) 是产生旧梯度的权重，\(\theta_s\) 是实际实施编辑前的当前权重。可行集合是声明的有界 Q24 格点，包含当前 \(\theta_s\)。令

\[
\theta_s+d\in\arg\min_{z\in\mathcal C}
       \|z-(\theta_s-\eta\widehat g_t)\|_2.
\]

这个条件要求实际实现是相应距离的最近点；任意近似投影、启发式裁剪次序或跨坐标耦合限制不自动满足它。A1 的逐坐标最近舍入再投影到格点对齐的 box 属于该情形。并列最近点可以采用固定的 ties-to-even 规则。

把当前 \(\theta_s\) 作为可行比较点，直接得到

\[
\|d+\eta\widehat g_t\|_2^2\le
\|\eta\widehat g_t\|_2^2,\qquad
\widehat g_t^\top d\le-\frac{\|d\|_2^2}{2\eta}.
\]

此步骤不要求格点集合凸，也没有把量化映射解释为连续可微函数。

## 2. 相同 parent anchor 下的陈旧项

必须给出针对上述同一连续代理目标的旧梯度误差界：

\[
\|\widehat g_t-\nabla F_p(\theta_t)\|_2\le\epsilon_q.
\]

由固定 Hessian，

\[
\|\nabla F_p(\theta_s)-\nabla F_p(\theta_t)\|_2
 \le L\|\theta_s-\theta_t\|_2
 \le L\sum_{j=t}^{s-1}\|\theta_{j+1}-\theta_j\|_2.
\]

结合平滑上界与最近点不等式，

\[
F_p(\theta_s+d)-F_p(\theta_s)
\le
-\left(\frac1{2\eta}-\frac L2\right)\|d\|_2^2
+\left(\epsilon_q+L\|\theta_s-\theta_t\|_2\right)\|d\|_2.
\]

当 \(L>0\) 时，取 \(0<\eta<1/L\) 可令二次项系数
\(a=1/(2\eta)-L/2\) 为正。但 \(a>0\) 本身不保证每次编辑严格下降：零编辑不会下降，非零编辑还需超过量化误差与陈旧漂移的线性项。

当 \(L=0\) 时，在 \(\lambda\ge0\) 的条件下必有 \(\phi=0,\lambda=0\)，该固定记录的连续目标恒为 \(y^2/2\)。此时不写未定义的 \(1/L\)；任意有限正步长仍可用于最近点不等式，但不可能由该常数目标得到严格改善。A1 已冻结的 bias 特征与 \(\lambda=1/1024\) 不属于这个退化分支。

## 3. parent anchor 改变时评价当前目标

若 parent 从 \(p_t\) 改为 \(p_s\)，且 \(\phi,y,\lambda\) 仍相同，应评价当前 \(F_{p_s}\)，不能将不同正则化基准的两个数值直接当成同一目标的下降。

\[
\|\nabla F_{p_s}(\theta_s)-\nabla F_{p_t}(\theta_t)\|_2
\le L\|\theta_s-\theta_t\|_2+\lambda\|p_s-p_t\|_2.
\]

因此当前目标的上界为

\[
F_{p_s}(\theta_s+d)-F_{p_s}(\theta_s)
\le-a\|d\|_2^2+
\left(\epsilon_q+L\|\theta_s-\theta_t\|_2+
 \lambda\|p_s-p_t\|_2\right)\|d\|_2.
\]

这个表达式不覆盖目标、样本集合或特征映射的同时变化。那些变化需要单独重建输入身份和误差界，或者在当前原对象上完成实际有限编辑复核。历史预测记录可以在原目标到达后评价；这种评价不恢复已撤销权重的 CURRENT 执行权。

## 4. 从连续代理到真实量化终端损失

设实际量化终端损失为 \(F_Q\)，且对编辑的两个端点分别有

\[
|F_Q(\theta_s)-F_{p_s}(\theta_s)|\le\zeta_s,\qquad
|F_Q(\theta_s+d)-F_{p_s}(\theta_s+d)|\le\zeta_{s+d}.
\]

那么

\[
F_Q(\theta_s+d)-F_Q(\theta_s)
\le-a\|d\|_2^2+b\|d\|_2+\zeta_s+\zeta_{s+d},
\]

其中
\(b=\epsilon_q+L\|\theta_s-\theta_t\|_2+
\lambda\|p_s-p_t\|_2\)。
两个端点的误差要相加；不能只写梯度量化误差就声称控制了真实终端损失。若 \(a>0\)，一个足够的严格下降条件是

\[
a\|d\|_2^2>b\|d\|_2+\zeta_s+\zeta_{s+d}.
\]

它是可检验的充分条件，并不保证当前可行格点一定含有满足条件的编辑。若不满足，应按实际有限编辑结果判定，不能补写为成功。

对已冻结 A1 profile，\(\Delta=2^{-24}\)、\(\eta=1/2\)、
\(L\le1057/1024\)，故 \(a\ge991/2048\)。
原 Reader 误差推导对半平方损失给出每端点不超过
\(7\Delta/4\)，所以两个端点合计为 \(7\Delta/2\)。
这项界依赖 A1 原 \(\theta\)、输入幅度、标签和 Reader 舍入合同；若改成 Brier 损失、改变输出域或更换特征构造，应使用相应的新界。固定正则项必须按同一 parent 和同一精度约定评价。

## 5. 下一实现的必要绑定

PRED/LEARN 记录应保留旧权重身份、当前权重身份、parent anchor、固定目标与特征身份、\(\eta,\lambda\)、范数/投影语义及误差来源。异步执行还需保存实际漂移或其有依据的上界；仅有时间戳不提供权重漂移界。

本补充与原 Sparse 反例相容：hard top-k 与自适应阈值的一般合法 profile 仍不能宣称全局一步收缩。原 \(D'\le3D/4+\Delta\) 只适用于声明的不变域和固定活跃集合；实际异步调度的共同分块界、公平性、最大陈旧度与不变域维持仍需证明。

这里完成的是显式数学合同与静态推导，不是新执行、不保证 NDU 全局改善，也不证明 RSI。任务收益仍须通过已冻结的数据、选择规则、真实 Reader/owner 接入和包含失败成本的对照实验判断。
