# 从闭式控制到真实金融漂移：五矩构造与误差传递

状态：本文件是新推导，尚无新五矩数值构造、ODE、参数字段或实验。它补充936c275c的状态时钟理论；37790bba资格源仍只处理常漂移指数控制。下述充分条件要由待执行的金融场实例实际验证。

## 1. 共同负漂移下的 Green 扰动

令两个操作生成元为
\[
 \mathcal L=b(x)\partial_x+D\partial_{xx},\qquad
 \widetilde{\mathcal L}=\widetilde b(x)\partial_x+D\partial_{xx},
\]
都在0吸收，\(D>0\)，自然无穷端，并在整个半直线上满足
\(b,\widetilde b\le-\beta<0\)、
\(\|b-\widetilde b\|_\infty\le\eta_b\)。
奖励 \(f_0=1,f_1=f\) 及对应近似奖励满足
\[
 |f_i|,|\widetilde f_i|\le M_i,\qquad
 \|f_i-\widetilde f_i\|_\infty\le\eta_i .
\]
对本文指数状态时钟，两边均使用同一精确
\(f_1(x)=e^{-\alpha x}\)，可取
\(M_0=M_1=1,\eta_0=\eta_1=0\)。

对 \(y=x+t\) 定义
\(K_b(x,y)=\exp(D^{-1}\int_x^y b(z)\,dz)\)。
由指数函数的中值积分式及两边各自的负漂移上界，
\[
 K_b,K_{\widetilde b}\le e^{-\beta t/D},\qquad
 |K_b-K_{\widetilde b}|
 \le \frac{\eta_b t}{D}e^{-\beta t/D}.              \tag{1}
\]
这里不把只对一边成立的\(\beta\)冒用到另一边；若已知原漂移裕量\(\beta_0\)和误差\(\eta_b\)，可先实际核验
\(\beta=\beta_0-\eta_b>0\)。

令
\[
 R_i(x)=D^{-1}\int_x^\infty K_b(x,y)f_i(y)\,dy,
 \quad
 W_{ij}(x)=2\int_x^\infty K_b(x,y)R_i(y)R_j(y)\,dy .
\]
用(1)逐项积分得到
\[
 |R_i|\le M_i/\beta,\qquad
 \|R_i-\widetilde R_i\|_\infty
 \le {\eta_i\over\beta}+{M_i\eta_b\over\beta^2}
 =:\Delta R_i.                                    \tag{2}
\]
把核差和乘积差分别展开，使用
\(|R_iR_j-\widetilde R_i\widetilde R_j|
 \le\Delta R_i M_j/\beta+M_i\Delta R_j/\beta\)，得到
\[
 \|W_{ij}-\widetilde W_{ij}\|_\infty
 \le {2D(\eta_iM_j+M_i\eta_j)\over\beta^3}
       +{6D M_iM_j\eta_b\over\beta^4}.              \tag{3}
\]
故reset为\(a\)时，
\[
 |m_i-\widetilde m_i|\le a\Delta R_i,\qquad
 |V_{ij}-\widetilde V_{ij}|
 \le {2Da(\eta_iM_j+M_i\eta_j)\over\beta^3}
       +{6Da M_iM_j\eta_b\over\beta^4}.             \tag{4}
\]
这些是中心化协方差的误差，不能换成未中心化二阶矩。

同一精确指数奖励下，两个均值误差均不超过
\(a\eta_b/\beta^2\)，三个协方差误差均不超过
\(6Da\eta_b/\beta^4\)。在已合格金融插值场上，若其既有合同给出
\(\eta_b=2\epsilon\delta_g\)，可将该已证明的数直接代入；本文件没有重新求\(\delta_g\)或金融值。

## 2. 指数奖励的精确尾数据

设金融漂移在\(x\ge L\)确实为常数 \(c<0\)，记
\(\beta_c=-c\)。指数奖励在此尾部仍然变化，不能将它截成常数。
直接积分可给五个在\(x=L\)的精确初值：
\[
 R_0(L)=1/\beta_c,\qquad
 R_1(L)={e^{-\alpha L}\over\beta_c+D\alpha},
\]
\[
 W_{00}(L)={2D\over\beta_c^3},\quad
 W_{01}(L)={2D e^{-\alpha L}\over
                 \beta_c(\beta_c+D\alpha)^2},\quad
 W_{11}(L)={2D e^{-2\alpha L}\over
                 (\beta_c+D\alpha)^2(\beta_c+2D\alpha)}.       \tag{5}
\]
这里W是协方差的空间导数，所以最后一式的分子为\(2D\)；
继续对空间积分后，原闭式\(V_{11}\)才因\(2\alpha\)分母消去因子2。

令 \(u=L-x\)。在有限区间中只需五个动态分量：
\[
 \dot R_0=(bR_0+1)/D,\qquad
 \dot R_1=(bR_1+e^{-\alpha x})/D,
\]
\[
 \dot W_{00}=bW_{00}/D+2R_0^2,\quad
 \dot W_{01}=bW_{01}/D+2R_0R_1,\quad
 \dot W_{11}=bW_{11}/D+2R_1^2.                         \tag{6}
\]
随后在 \(u\in[L-a,L]\) 读出两个均值和三个协方差积分，不能改成
\(u\in[0,a]\)。尾部指数的数值误差属于初值误差，必须保留。
例如固定\(\alpha=1,L=16\)时，未来实现可先严格包围\(e^{-1/2}\)，再做五次有向平方获得\(e^{-16}\)；本文没有执行该核或平方。

## 3. 复用三角残差传播的条件

对(6)写\(R=(R_0,R_1)\)、\(W=(W_{00},W_{01},W_{11})\)。
每个物理宽度\(w\)的面板中，稳定率为
\(\lambda=\beta/D\)，真实参考解满足
\(\|R\|_1\le B_R=2/\beta\)。
映射
\(C(R)=(R_0^2,R_0R_1,R_1^2)\)
满足
\[
 \|C(R)-C(\widetilde R)\|_1
 \le(\|R\|_1+\|\widetilde R\|_1)\|R-\widetilde R\|_1. \tag{7}
\]
证明：其Jacobian两列绝对和为
\(2|R_0|+|R_1|\)与\(|R_0|+2|R_1|\)，均不超过\(2\|R\|_1\)；
沿\(R\)与\(\widetilde R\)之间的线段积分即可。

原R14三角核因此可用于两个R分量的总L1误差和三个W分量的总L1误差。
若整面板名义R范数上包为\(\widetilde B_R\)，取
\(K=2(B_R+\widetilde B_R)\)，则误差比较不等式为
\[
 D^+E_R\le-\lambda E_R+\epsilon_R,\qquad
 D^+E_W\le-\lambda E_W+K E_R+\epsilon_W.             \tag{8}
\]
这里\(D^+\)为上右导数；初值/拼接误差另加，不能把数值误差初值设成零。
精确积分核和任意部分读出由原TRIANGULAR_READOUT_ZH.md给出。
本式不声称整个五维非线性系统在统一范数下收缩。

若多项式近似指数强迫，应把相对精确\(e^{-\alpha x}\)的全区间误差并入
\(\epsilon_R\)，且不得又在(4)的奖励误差中重复收费。
若另选近似奖励作为参考模型，则由(4)计入其\(\eta_1\)。
漂移插值、数值ODE残差、奖励近似误差各只计算一次。

## 4. 传到实际编码字段的误差

五矩给出的\((m_0,m_1,V_{00},V_{01},V_{11})\)不是新网络全部权重。
在已经固定的状态时钟子族内，它们使每次参数编辑只需二次反演和显式尺度。
实际解码的\(\vartheta\)下，矩误差逐项传播：
\[
 \Delta m_\vartheta\le\Delta m_0+|\vartheta|\Delta m_1,
 \quad
 \Delta v_\vartheta\le
 \Delta V_{00}+2|\vartheta|\Delta V_{01}+\vartheta^2\Delta V_{11}. \tag{9}
\]
同一精确指数奖励的漂移误差贡献分别不超过
\((1+|\vartheta|)a\eta_b/\beta^2\)和
\(6Da(1+|\vartheta|)^2\eta_b/\beta^4\)。
实际计算优先保留完整区间，再调用原五矩时钟反演和编码端点门。

若真实与参考均值都不小于\(m_*>0\)，方差都在\([0,v^*]\)，则
\[
 |\Delta C|\le{\Delta v\over m_*^2}
                   +{2v^*\Delta m\over m_*^3}.             \tag{10}
\]
对已解码的同一\(s>0\)，令\(H_*=h+sm_*\)，由中值公式有
\[
 |\Delta r|\le{s\Delta m\over H_*^2},\quad
 |\Delta F|\le{s^2\Delta v\over H_*^2}
                   +{2s^3v^*\Delta m\over H_*^3}.          \tag{11}
\]
这些误差仍对原来固定的物理rate/Fano目标计算，不能通过移动目标吸收。

一般金融漂移下，不能沿用常漂移指数控制的\(A<0\)特殊恒等式。
必须重新用实际五矩区间验证
\(A=m_0V_{01}-m_1V_{00}, B=m_0V_{11}-m_1V_{01}\)
在预先固定分支上使\(A+B\vartheta\)严格同号，并验证目标端点包围。
如果此门失败，该分支尚未可辨识；“存在二次方程”不自动给出唯一解。

## 5. 执行范围

下一真实金融实例可以复用已严格验证的157片普通紧凑场、固定五维系统及原三角误差核，而不需要为每个目标重新跑一个ODE。只有新的五矩构造、全部残差/尾误差、分支、字节端点和完整成本都实际通过后，才能报告该实例的编辑结果。本文件没有提前关闭这些数值门。

本推导仍假定固定操作漂移、固定reset、独立重启周期和严格正状态时钟。持续跨层耦合、移动边界、隐藏环境记忆和有限时间spike流量需另一个状态/误差合同；长期五矩不替代完整瞬态状态。本文没有新的运行结果，也没有由这些低维算子推出通用多模态训练优势。
