# 共享 current 的多 cell 首达与输出组合

本稿补 FIRST_PASSAGE_BUDGET_DERIVATION.md 第9节的共享噪声缺口。在一个明确的秩一相关族中，给出同时事件、预算、reset和联合质量的精确连接；不声称自然生成器已经辨识为该族。

## 1. 对齐秩一扩散

冻结原子内参数，令
\[
Z_u=\mu u+\sigma W_u,\quad X_m(u)=x_m+a_mZ_u,\quad
a_m>0,\ x_m<b_m,\ \sigma>0.
\]
协方差sigma²aaᵀ为秩一，drift为mu a。只有共享W而drift不成比例时，归一化边界会移动，下面固定阈值公式不适用；负a则需要双侧退出。其生成元是mu(a·grad)+sigma²(a·grad)²/2，不能套可逆协方差的Merton内点公式。

设h_m=(b_m-x_m)/a_m>0、h=min h_m、J={m:h_m=h}。第一事件必为Z到h，赢家集合确定为J；非赢家状态为x_m+a_m h。若有并列，整个J同时命中，其概率为P(tau_h≤T)，不能沿用独立噪声下“同时命中概率零”。J按精确参数相等定义，不能用浮点容差改写。

## 2. 联合核与费用

工作率c=sum c_m>0，reset费k_m≥0，交付预留e≥0。固定动作的同时reset费为K_J=sum_{m∈J}k_m。取
\[
B\ge e+K_J,\qquad T=\min\{H-t,(B-e-K_J)/c\}.
\]
不同候选动作须分别计算J，不能用独立模型的max_m k_m代替总费。

一维首达密度和killed密度为
\[
f_h(u)=\frac{h}{\sigma\sqrt{2\pi u^3}}
e^{-(h-\mu u)^2/(2\sigma^2u)},\qquad
p^h(T,0,z)=\varphi_{\sigma^2T}(z-\mu T)
[1-e^{2h(z-h)/(\sigma^2T)}],\ z<h.
\]
令R_J只把赢家坐标换为r_m<b_m。对任意有界测试函数phi，定义
\[
K_H(\phi)=\int_0^T f_h(u)\phi(u,R_J(x+ah),B-cu-K_J,J)\,du,
\]
\[
K_N(\phi)=\int_{-\infty}^h p^h(T,0,z)
\phi(T,x+az,B-cT,\varnothing)\,dz.
\]
timeout状态是沿一维曲线的pushforward，不是M个独立Gaussian，也通常没有M维Lebesgue密度。

**证明。** 连续共同路径不能先触及高阈值而未触及最低阈值。一维反射原理给int f+int p=1，故两核构成概率。由cu≤cT≤B-e-K_J，所有hit/timeout分支均保留交付费；timeout不收未发生的reset费。T=0定义确定timeout，接合法交付/失败而不允许无限零时长继续。

两个并列cell的reset费各1、e=1、c=2、B=3时，正确cap为0。错误地只预留max k=1会允许cap=1/2，近cap的同时hit将无法支付交付费。这是合同错误，增加积分精度无济于事。

## 3. 同一全局风险时钟

令r为原子内已定义的净即时reward，D=e^{-delta u}，后状态与预算保持上述联合核。采用本分支
\[
U_\eta=(1-Ee^{-\eta R})/\eta,\quad
g_\eta(r)=-\operatorname{expm1}(-\eta r)/\eta
\]
及eta0连续延拓，备份为
\[
\mathcal T_aU=E_K[g_\eta(r)+D e^{-\eta r}
 U_{\eta D}(t+u,x',B',\text{交付状态})].
\]
该式由指数乘积恒等式与条件期望直接得到。event、u、r、D、x'、B'留在同一积分；不能用平均耗时替代随机D或重置子风险。实际decoder交付还需自身完成核与费用，神经元hit不是文字/波形/像素交付。

## 4. 固定deadline的联合完成质量

另注册一个无reset、所有cell持续工作到T的探针；费用为cT，不提前停算。完成标记I_m=1{sup_{u≤T}Z_u≥h_m}。把不同阈值排为ell_1<...<ell_L，记F_ell=P(tau_ell≤T)。完成集合只有空集及阈值前缀，概率依次为
\[
1-F_{\ell_1},\quad F_{\ell_1}-F_{\ell_2},\ldots,
F_{\ell_{L-1}}-F_{\ell_L},\quad F_{\ell_L}.
\]
并列cell同时加入。边际仍为F_{h_m}，但相乘边际会发明不可能的“高阈值完成、低阈值未完成”事件。

两个cell、w1,w2≥0、eta>0，令p_m=F_{h_m}。加性质量G=w1 I1+w2 I2的指数矩满足
\[
M_{\rm common}-M_{\rm independent}
=(1-e^{-\eta w1})(1-e^{-\eta w2})
[\min(p1,p2)-p1p2]\ge0.
\]
证明展开两个Bernoulli指数因子即可。故共享噪声的CE较低；eta0时加性期望相同。若任务要求两种输出都完成，G=I1 I2，则真实成功率min(p1,p2)≥p1p2，CE反而较高。错误独立性既可能乐观也可能悲观；全局质量的互补结构与joint law必须同时明确。

## 5. 多次reset与不爆炸

再冻结整个episode内的mu、sigma、a、b及r_m，d_m=(b_m-r_m)/a_m>0。第m个cell在同一连续Z坐标下的触发水平依次是h_m+n d_m，n≥0。第一次命中后其下一个阈值增加d_m，归纳即得阶梯表示；并列水平全部一起触发。下一不同水平的增量可用真正命中时的强Markov性质重新构造首达核；mu<0的未命中质量不能删掉。

任何有限T的连续Z路径有有限最大值，每个正间距阶梯在有限高度以下只有有限项，有限M给出事件次数有限。此证明不需要虚构Brownian持时的正下界，即使不同阶梯间距无统一正下界也成立。

每cell期望事件数为sum_{n≥0}F_{h_m+n d_m}(T)，由计数指标与Tonelli得到。该和有限：ell>max(mu,0)T时，用Z_u≤max(mu,0)T+sigma sup W_u及反射原理得到可求和Gaussian尾。若控制可任意改变阈值或使reset距离趋零，须另证，不在本结论中。

## 6. 实现范围

几何、并列集合及预算先以精确有理数确定，再进入数值首达核。固定赢家的开区域可沿已有law导数链式求导；赢家切换、同时事件边界不自动具有普通光滑梯度。HIA整数层可管理排序、赢家费用与状态合同；CDF、指数和神经张量须使用其已实际支持的数值后端。

数值核验将固定源码/输入，对照独立密度积分、killed质量、精确预算及联合质量的两种方向。当前此稿是推导，程序尚未执行。一般满秩相关、多cell交互drift、自然law辨识、真实多模态质量和共享权重最优仍有独立工作。

