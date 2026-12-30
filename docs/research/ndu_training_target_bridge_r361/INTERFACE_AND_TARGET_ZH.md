# 从现有内容实验接合完整 NDU 训练目标

状态：源码与数学接口审阅。两个代数例子已独立核对；本页没有新增模型、梯度、测试或云运行。旧科学目标和已保存结果保持原字。

## 一、现在实际运行的对象

冻结内容实验中的 `qualified_implicit_ndu.py` 求解一个有号根：

\[
H_{\mathrm{old}}(v)=(1+\delta\rho)v+\delta\lambda\log\cosh v
=\mu-\delta\beta\left(\sqrt{1+\sigma^2/\delta}-1\right)+\delta\,\mathrm{rate},
\quad v\in[-B,0].
\]

其输入为 continuation 值、softmax logits 与费用 rate。当前 image/speech bridge 将各自四个训练样本的重建质量作为四个 atoms，logits 为零，rate 为零；每种模态独立求一次根。image 使用 \(-1/4-\mathrm{MSE}\)，speech 使用 \(-1/4-\mathrm{MSE}/2\)。两个量纲由实验分别固定，不能仅把四项拼接就视为同一个跨模态质量分布。

源码确实实现了隐式反向：continuation、logits、rate 均有输入梯度。每次固定80步二分；浮点 residual 门是数值诊断，未被解释为向外舍入界。该模块只支持一阶反向，不能据此声称存在二阶自动微分资格。

在这个有号区间，
\[
H_{\mathrm{old}}'(v)
 =1+\delta\rho+\delta\lambda\tanh v
 \ge 1+\delta(\rho-\lambda)>1.
\]
所以可用的统一逆导数界是
\[
[1+\delta(\rho-\lambda)]^{-1}.
\]
直接把它写成 \((1+\delta\rho)^{-1}\) 不成立，因为 \(v<0\) 时 \(\tanh v<0\)。

本页的两件内容实验源码来自完整冻结14F源包及其R354/R355父身份。固定审计提交85f上的同路径读取返回404；这两份实验成员不据此被冒记为该提交的main源码。实际候选发布器与测试则从固定85f全文读取，身份在SOURCE_EVIDENCE中分别保存。

## 二、完整动态控制目标的不同定义

R360使用当前可交付质量 \(g\) 与非负继续优势 \(A=V-g\)：

\[
R(U)=E[U]-\delta\beta\left(\sqrt{1+\operatorname{Var}(U)/\delta}-1\right),
\quad H_a(A)=(1+\delta_a\rho)A+\delta_a\lambda\log\cosh A,
\]
\[
V_k=g_k+\max_a \left[H_a^{-1}\!\left(R(V_{k+1})-g_k-c_{k,a}\right)\right]_+.
\]

STOP的价值就是 \(g_k\)。费用 \(c_{k,a}\ge0\) 为完整步费用，属于当前所选控制；输出组合改变联合生成律和后继状态。正优势分支上 \(\tanh A\ge0\)，因此其逆导数上界才是 \(\alpha_a=(1+\delta_a\rho)^{-1}\)。

两个目标不能通过更改名称等同。取 \(\beta=\lambda=c=0\)、\(\rho>0\)、\(\mu=g=-1\)。旧根给
\[
V_{\mathrm{old}}=-\frac{1}{1+\delta\rho}>-1,
\]
而优势递推给 \(A=0,\ V_{\mathrm{new}}=g=-1\)。在这个例子中，没有质量改善的继续没有额外优势；旧有号效用折现的数值增加不能用作后继STOP目标的生成质量收益。

更一般地，在 \(\mu>g\)、\(\beta=\lambda=c=0\) 的继续分支，
\[
V_{\mathrm{old}}=\frac{\mu}{1+\delta\rho},\qquad
V_{\mathrm{new}}=g+\frac{\mu-g}{1+\delta\rho},
\]
\[
V_{\mathrm{old}}-V_{\mathrm{new}}
 =-\frac{\delta\rho g}{1+\delta\rho}>0\quad(g<0).
\]
以上来自两式直接解方程，不是重新运行旧实验。旧实验关于其自身目标的正、负、零结果均保持有效。

## 三、后继原语需要给出的完整导数

固定控制，令 \(p_i\) 为softmax概率，\(\mu=\sum_i p_iU_i\)，\(r=\sqrt{1+\operatorname{Var}_p(U)/\delta}\)。严格继续分支上，
\[
d=[1+\delta\rho+\delta\lambda\tanh A]^{-1},\quad
\omega_i=1-\beta(U_i-\mu)/r.
\]

输入导数必须同时包括
\[
\frac{\partial V}{\partial U_i}=d\,p_i\omega_i,\qquad
\frac{\partial V}{\partial g}=1-d,\qquad
\frac{\partial V}{\partial c}=-d.
\]
令 \(T_i=U_i-\beta(U_i-\mu)^2/(2r)\)，则
\[
\frac{\partial V}{\partial\ell_i}
 =d\,p_i\left(T_i-\sum_jp_jT_j\right).
\]

严格STOP分支上 \(\partial V/\partial g=1\)，当前continuation、logits和cost的局部导数为零。STOP平局、控制平局或随参数移动的可行边界须显式处理；不能无条件沿任意一个分支返回“精确全局梯度”。

对于实际参数，\(g_\theta,c_\theta,U_\theta,p_\theta\) 的依赖必须全部接回同一图。将 \(g_\theta\) 当常数会丢掉 \((1-d)\partial_\theta g\)；把已编码 \(Z_0=E_\theta(x)\) detach则会丢掉初始状态项。使用抽样矩还须加入R361的采样误差条件，不能把同批插件估计称为无偏。

这组公式定义的是后继原语的审阅标准；当前冻结14F继续运行原有号根，结果不能自动计入该后继资格。

## 四、训练规则与候选发布的真实接合点

固定85f的 `codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs` 提供 `prepare_hcsn_publication_v1`。它核对预先保留的job binding、固定宽度handoff、完整receipt摘要、模型payload、manifest与lineage，然后交给既有owner发布Candidate。它明确只接受 `TaskLossBackpropagation`。原测试明确要求 `NduCredit` 和 `EligibilityModulation` 返回 `LearningRuleMismatch`。

该发布器已经有实际身份和持久发布接线，不能称为不存在实现；它也明确不证明导数正确、独立评估或NDU增益。测试采用synthetic task-BP fixture，这次只读其正文，没有把它当新训练运行。

后继训练合同需要把三个概念分开：

| 维度 | 需要冻结的内容 |
| --- | --- |
| 目标 | signed one-step或positive-advantage Bellman的精确定义、质量尺度、联合law、费用、STOP、期限与预算 |
| 导数 | 路径导数、概率score、隐式/伴随解、critic及采样误差、encoder初态项、参数快照 |
| 更新与保存 | 优化器或其他更新规则、预定步数/半径、所有实际调用和费用、候选张量、完整失败与负结果 |

BP可以作为全局NDU目标的求导工具；NDU也不是“无需求导”的算法标签。原枚举同时含目标与更新机制，所以简单放开一个 `NduCredit` 值并不能完成上表接合。新的目标/导数binding应在dispatch前冻结，并由真实worker返回相匹配的完整产物；候选发布和后续选中/采用仍分别执行。

## 五、下一步的可核查完成条件

1. 保留14F原目标，完成两项同run控制和十二固定候选的正常私有通道运行，全部正负零结果与调用、存储工作量可核查；物理费用仍需另行校准。
2. 对typed Z0的实际前向、反向和编码次数做同run等价验证，明确forward不再读取raw与训练tape可能保留raw的区别。
3. 新增positive-advantage原语时，用严格继续、严格STOP、两类平局、非零 \(g_\theta/c_\theta\)、概率变化、encoder链式项覆盖完整导数；它需要自己的冻结源码与实际资格。
4. 在同一个共同任务定义中接入多模态联合质量和真实费用，再训练该目标；四个历史输入和两种独立重建目标不能代替这一步。
5. 最后按新的训练binding接合候选发布、独立评估及下一请求消费。任何一个标签、摘要或有限数值菜单均不替代未执行的阶段。

源包全文、Git GET原件、冻结科学来源与404观察均保存于SOURCE_EVIDENCE.json。本文不增加全仓已读计数，不改变旧源，也不声称新原语或发布合同已部署。

