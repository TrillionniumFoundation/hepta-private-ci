# 一般 g 完整变分独审

最终对象：4714433b790932a7b876251674b690fae93ce0bd，307行21368B，SHA256 bab8543f50de67ae1e1e121bf869090da7443df309273133d8dbf3c06a4f8216。
先全文读305行39f556，再逐项核最终9处行差；没有AST、求值、模型、训练、H或refs操作。
结论：稿内明确的可微、可积、信息态与可行类条件下，未发现本范围数学阻断。

## 核对结果

1. HJB的sigma同时进入二阶项与z=sigma^T Dv；控制导数必须保留sum g_zj sigma_{j,a}^T p。
2. D=v(X)-Y的drift为-(A D+B·U+ell)，ell>=0；Gamma乘积的协变差抵消B·U，式(4)正残差积分及符号正确。正文要求的真鞅/可积性不可仅用Gamma>0替代。
3. P·dotX的Ito协变差给sum Q_j·dot sigma_j，故式(8)中的sigma_a及sigma_omega不能按噪声均值零删除。
4. P=Gamma p、Q_j=Gamma(q_j+p g_zj)代入后，d(Gamma p)漂移增加Gamma g_y p与Gamma sum g_zj q_j；移项即得式(9)全部符号及式(10)。平滑Markov分支q_j=D²v sigma_j与HJB导数相符。
5. 最终列梯度约定下bar g_omega=g_omega+pi_omega^T g_a、bar g_x=g_x+pi_x^T g_a正确。式(12)保留P0·DomegaE、terminal decoder和运行项，同一共享方向h贯穿全部位置。
6. 完整pathwise与同一law的score不能重复计入；硬mask、整数codec、F32边界不在该C1域。非凸spike控制与受控diffusion的额外二阶分析不能由式(10)取代。
7. 固定reset时点的式(14)链式完整；g=1、G=0、tau(omega)=omega的例子确实漏掉固定时点公式之外的停时导数1。QVI仍是附带真实completion和no-free-loop条件的候选形式。
8. Merton子类有效漂移d=mu+S kappa；A'=beta A，B'-beta B+A²D/2=0。B=D(A-A²)/(2beta)及beta=0分支均正确。
9. 当a*=A C^-1d可行，严格凹配方给最优；Gamma的Q_kappa倾斜给式(17)折现二次gap。mu=S=C=1、kappa=-2下a*=-1，错误a=+1的H为-3/2，最优为1/2，值差2T成立。
10. 共同噪声下affine forward/初值、凸控制域、凹G与联合凹g，在比较/可积条件下使J凹；神经参数化不保凹，J=omega²驻点反例成立。

## 范围

Prescribed-policy存在唯一性不保证classical HJB；充分信息态、selector、拼接、viscosity比较仍独立。
没有新真实innovation、一般g数值器、训练梯度误差或自然收益数据；本页不是完整多模态全局优化已闭合。
仅审本稿自导公式及最终差分，未重读作者末表全部历史原文，不冒领其NF/AoS/OR全文审计。
未改变既有entropic worker、历史失败或任何资源/权限合同。
