# 状态依赖时钟的五矩算子与二参数解析编辑

本节给HCSN一个条件明确的时钟扩展。它不把任意theta-process自动等同于普通时间变换，也不宣称已完成theta-theory从机械生成元出发的证明。这里的可编辑时钟形状参数记为 \(\vartheta\)，与环境或界面性质参数分开。

## 1. 固定操作时间动力学与物理时钟

操作时间u中的距离过程在0吸收：
\[
dX_u=b(X_u)\,du+\sqrt{2D}\,dB_u,\quad X_0=a>0,\quad
\tau=\inf\{u:X_u=0\}.
\]
假定D>0，b局部Lipschitz且 \(b\le-\beta<0\)，所需无穷端为自然边界。每次事件后等待固定物理不应期h>0，再从同一a重启独立周期。令连续有界基函数 \(0\le f\le1\)，并选
\[
\kappa_{\vartheta,s}(x)=s[1+\vartheta f(x)],\qquad
s>0,\quad |\vartheta|\le\bar\vartheta<1.
\]
该时钟严格正且有上下界。活动段的物理时长是
\[
A_{\vartheta,s}=s(A_0+\vartheta A_1),\qquad
A_0=\tau,\quad A_1=\int_0^\tau f(X_u)\,du.
\]
h不乘s：本模型保留现有HCSN的固定物理不应期约定。操作时间和物理时间的单位不可混用。

严格递增的累计时钟及其逆将X变成物理过程Y。对紧支撑光滑测试函数，先对X使用Itô公式，再按逆时钟局部化，得到物理生成元
\[
\mathcal L^{\rm phys}\phi
=\frac{b\phi'+D\phi''}{s(1+\vartheta f)}.
\]
因此漂移和扩散系数同时按时钟改变。若theta-theory实际导出的时钟是路径依赖或含额外随机状态，须先扩充状态和滤过，不能直接套这个一维公式。

## 2. 一次构造五个周期矩

令
\[
m_i=E_a[A_i],\qquad V_{ij}=\operatorname{Cov}_a(A_i,A_j),
\quad i,j\in\{0,1\}.
\]
只需五个数 \(m_0,m_1,V_{00},V_{01},V_{11}\)。由有界f和负漂移首达时间的有限矩，这些量存在。与同噪声常漂移−beta过程比较，tau不大于其首达时间，因此在0附近有有限指数矩；有界正时钟保留所需的所有周期矩。

置 \(f_0=1,f_1=f\)，并把初始点暂记为x。其Green导数为
\[
R_i(x)=\frac1D\int_x^\infty
 e^{\int_x^y b(z)/D\,dz}f_i(y)\,dy,\qquad
m_i(x)=\int_0^x R_i(y)\,dy.
\]
协方差的导数为
\[
W_{ij}(x)=2\int_x^\infty
 e^{\int_x^y b(z)/D\,dz}R_i(y)R_j(y)\,dy,\qquad
V_{ij}(x)=\int_0^x W_{ij}(y)\,dy.
\]
证明可由 \(\mathcal Lm_i=-f_i\) 及
\(\mathcal LE[A_iA_j]=-f_im_j-f_jm_i\) 相减得到
\(\mathcal LV_{ij}=-2D R_iR_j\)。这里V是协方差，不能用未中心化的二阶矩代替。

每个W矩阵都是非负权重下的向量外积积分，因此V半正定。正时钟对应的 \(R_0+\vartheta R_1>0\)，故活动时长方差严格正。在固定b、f及a下，全部时钟参数共享这五个周期矩，没有逐目标重解动力学的数学需要。

若b在x≥L恒为c<0、f在尾部恒为f∞，尾初值精确为
\[
R_i(L)=f_i^\infty/(-c),\qquad
W_{ij}(L)=2D f_i^\infty f_j^\infty/(-c)^3.
\]
两个R和三个独立W构成五状态三角边值系统，另有五个积分读出。金融场不恒定时，五矩仍须真正构造和验证；公式不会凭空产生它们。

## 3. 连续神经读出与二次方程反演

写
\[
m(\vartheta)=m_0+\vartheta m_1,\qquad
v(\vartheta)=V_{00}+2\vartheta V_{01}+\vartheta^2V_{11}.
\]
物理平均率和长期计数Fano为
\[
r=\frac1{h+s m(\vartheta)},\qquad
F_\infty=\frac{s^2v(\vartheta)}{[h+s m(\vartheta)]^2}.
\]
这些renewal极限使用周期独立，以及这里已保证的负漂移、有界正时钟和周期矩条件；持续耦合或未重置的环境变量不能未经处理仍称独立周期。

消去s得
\[
C(\vartheta)=\frac{F_\infty}{(1-hr)^2}
 =\frac{v(\vartheta)}{m(\vartheta)^2}.
\]
给定 \(0<r_*<1/h\) 及Fano目标，令 \(C_*=F_*/(1-hr_*)^2\)，则 \(\vartheta\) 必须满足
\[
(V_{11}-C_*m_1^2)\vartheta^2
+2(V_{01}-C_*m_0m_1)\vartheta
+(V_{00}-C_*m_0^2)=0.
\tag{1}
\]
选取满足预先固定分支和正时钟条件的根后，
\[
s=\frac{1/r_*-h}{m_0+\vartheta m_1}.
\tag{2}
\]
这给出固定表示族中的直接解析权重候选，不调用BP或梯度下降。二次项退化时必须处理线性/常数方程，负判别式意味着该固定族不可达；不得从两个根中事后选择未登记分支。区间矩、平方根、实际F64/F32编码和终点误差仍须验证。

## 4. 唯一性与不可辨识的精确条件

定义
\[
A=m_0V_{01}-m_1V_{00},\qquad
B=m_0V_{11}-m_1V_{01}.
\]
则
\[
C'(\vartheta)=\frac{2(A+B\vartheta)}
 {[m_0+\vartheta m_1]^3}.
\tag{3}
\]
在预先固定区间I上，只要 \(A+B\vartheta\) 保持严格同号，C即严格单调。由于分子是仿射函数，严格区间界只需控制I的两个端点；五矩存在误差时，要对完整表达向外包围，不能只看中点。

映射 \((\vartheta,s)\mapsto(r,F_\infty)\) 的Jacobian行列式为
\[
m(\vartheta)r^2(1-hr)^2C'(\vartheta).
\]
因此式(3)是这个二参数表示族的局部可辨识条件。在单调分支内，目标C位于端点值之间时，根全局唯一，s也唯一。

若f恒为q，则 \(m_1=qm_0,V_{01}=qV_{00},V_{11}=q^2V_{00}\)，A=B=0；\(\vartheta\)只和s合成一个总尺度。两个输出不能识别两个独立参数。若再同时释放漂移c，两个观测一般也不能识别三个自由参数，需要真实第三个约束。这保留了参数场识别中的规范问题，没有将全部网络权重可辨识作为前提。

## 5. 指数Put型时钟的完整闭式控制

取常漂移 \(b=-\beta<0\)、\(f(x)=e^{-\alpha x}\)、alpha>0，令 \(z=e^{-\alpha a}\)。上述五矩有完整解析式：
\[
m_0=a/\beta,\qquad
m_1=\frac{1-z}{\alpha(\beta+D\alpha)},
\]
\[
V_{00}=2Da/\beta^3,\qquad
V_{01}=\frac{2D(1-z)}{\alpha\beta(\beta+D\alpha)^2},
\]
\[
V_{11}=\frac{D(1-z^2)}
 {\alpha(\beta+D\alpha)^2(\beta+2D\alpha)}.
\tag{4}
\]
这些来自Green积分中一项或两项指数的直接积分；不存在ODE求解。指数形状也正是常系数贴现首达Put通道的一种形式，但alpha及其金融/神经单位必须事先定义。

式(4)可作为新时钟族的独立控制与解析基本算子。它只覆盖该常漂移控制；真实连续金融反馈需要前节的五矩构造。Put较大的近阈区域在\(\vartheta<0\)时消耗更少物理时间，因而加快该处动力学；有界正时钟不改变操作过程是否最终命中0的事件集合。

## 6. 有限时间与实现边界

状态时钟改变完整首达时间分布。其Laplace变换满足
\[
\mathcal Lu_\lambda=\lambda\,\kappa_{\vartheta,s}u_\lambda,\qquad u_\lambda(0)=1,
\]
并需相应无穷端条件。非恒定kappa一般不能由旧常时钟CDF直接缩放得到。五矩解析闭合不等于有限时间通量、任意持续反馈或完整多模态模型已闭合。

本文件是理论和原始构造方案，当前零新五矩求解、字段写入、训练或采用。下一验证应先固定分支、目标、格式与资源，验证式(4)、协方差正性、唯一性及实际编码终点，再扩展到原金融场。所有离线矩构造和验证成本必须计入与其它编辑法的公平比较。
