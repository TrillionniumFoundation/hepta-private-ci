# 参数边界与原生存储：两项合同闭合

## 本次增量

状态触发reset已经推导到事件时间、完整成本伴随和静态可编辑参数。精确仿射最优解到F32已经推导到直接整数RNE、全部原约束残差、能量和条件native门。两项均保留严格适用域，具体实际运行另记，不把文稿当作执行结果。

| 层次 | 已完成 | 仍需实际实现或额外条件 |
| --- | --- | --- |
| 确定性reset | 孤立横截事件的saltation、全部running/junction/time项、矩形reset伴随 | 真实事件检测、模式稳定域、F32及成本 |
| 静态可编辑阈值/reset | 显式参数项、连续加事件总梯度、恒速Cell阈值直接反解子域 | 实际Hepta/HCSN源码与合同对应 |
| Brownian首达 | 有效Markov/DPP/trace下的value matching及切向关系 | 一般随机pathwise导数、法向导数、hard endpoint可达性 |
| 精确解到F32 | 69行直接Fraction舍入源的静态终审、完整边界证明、132残差整数式 | 对已收取真实最优解执行后处理 |
| native门 | 原始浮点位值下的保护/margin/argmax/EOS条件、先验收紧充分条件 | 新候选native输出或覆盖Q32(B)的统一误差 |

## Reset 文稿

reset/source/ 保存原完整证明及三个来源/合同JSON。Root已全文读取并独立核对两套成本推导、所有反例；另读取原始研究论文的相关定理及公式。它使用 \(H=p^\top f-L,\ p(T)=-\nabla\Psi\)。

\[
S=R_q+\frac{(f^+-R_qf^- -R_t)n^\top}{g_t+n^\top f^-},
\]
\[
p^-=S^\top p^+-\ell_q+
\frac{L^- -L^++\ell_t+\ell_q^\top f^-}{g_t+n^\top f^-}n.
\]
无junction费用也不能自动删去两侧running cost之差。Brownian首达不能只凭漂移横截分母非零就套用该ODE公式；原稿给出了有限时域反例。

STATIC_PARAMETER_EVENT_DERIVATIVE_ZH.md 补入静态权重θ进入guard/reset时的贡献：
\[
G_{\theta,\mathrm{event}}=\ell_\theta-R_\theta^\top p^+-\mu g_\theta.
\]
还给一个已知两段恒速模型中由初值、终值直接解出阈值的完整可达子域；共享阈值的多输入目标仍须满足共同相容式。参数公式经另一agent独立符号核对；未将短核对称为全文peer。

## F32 文稿

f32/source/ 保留原理论、69行草案及原时间点身份；f32/independent_peer/ 是完整静态终审。RNE_CALL_CONTRACT_ADDITIONS_V1_ZH.md 是生效补充，明确：

- 32768约束规范输入Fraction的位数，外层还须约束解析、临时对象、CPU/RSS和输出。
- 统一native误差应覆盖舍入像集Q32(B)，因为舍入可能跑出原实数盒B。
- 更新平方范数与半平方目标分别为S/2^298、S/2^299；不可行stored点的较低能量不是更优可行解。

Root已读全部主稿、源码、peer和附属身份，并核验Git取回的字节及SHA。原稿提到的实际解在a70d423807d68f5ef85ccedc47e8e273e2614922已有完整归档；本次只发布理论/静态审阅，还没有新cast、模型、native或云运行。

## 证据与后续

原HCSN实现可能是离散step而非连续首达模型，当前正在按固定源码映射。不得用本目录证明替代实际实现身份。旧保持性失败、HIA负性能、历史UNKNOWN保留；本次不改既有科学目标、冻结源码或其状态。

