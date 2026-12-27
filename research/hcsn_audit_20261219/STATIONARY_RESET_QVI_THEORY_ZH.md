# 常参数 reset QVI：内生阈值、verification、两 regime 与解析观测量

## 1. 明确定义控制问题

活动阶段 \(dX_t=\mu dt+\sigma dW_t\)，\(\sigma>0\)；reward 为 \(a(X_t-c)\)，\(a>0\)，discount 为 \(\rho>0\)。干预时立即支付 \(K>0\)，随后进入固定时长 \(r>0\) 的 refractory：reward 为零，期间禁止再次干预；结束后 reset 到固定 \(H\)。没有额外的永久 shutdown、免费放弃、吸收终止或可选择 reset level 的动作。所有参数均为常数。

活动状态价值为
\[
U(x)=\sup_\pi\mathbb E_x\left[\int_0^\infty e^{-\rho t}a(X_t-c)
\mathbf1_{\rm active}\,dt-\sum_n e^{-\rho\tau_n}K\right].
\]
合法策略可以依赖过去，但相邻干预时刻至少相隔 \(r\)。剩余 refractory 时间为 \(d\) 时，价值是 \(e^{-\rho d}U(H)\)。因此
\[
q=e^{-\rho r}\in(0,1),\qquad \mathcal MU=-K+qU(H),
\]
\[
\max\{\mathcal LU-\rho U+a(x-c),\mathcal MU-U\}=0,\quad
\mathcal L=\mu\partial_x+\tfrac12\sigma^2\partial_{xx}. \tag{1}
\]
式 (1) 的干预算子依赖 fixed \(H\)、零 refractory reward 及禁止 refractory 内干预，不能省略这些语义。

## 2. Continuation 解与正 gap 分支

定义
\[
D=\sqrt{\mu^2+2\sigma^2\rho},\qquad
\lambda=\frac{\mu+D}{\sigma^2}>0,\qquad
\tfrac12\sigma^2\lambda^2-\mu\lambda-\rho=0. \tag{2}
\]
在线性增长条件下，continuation 区的解加 smooth fit \(U'(b)=0\) 给出
\[
U(x)=a\left[\frac{x-c}{\rho}+\frac{\mu}{\rho^2}\right]
+\frac{a}{\rho\lambda}e^{-\lambda(x-b)},\quad x>b, \tag{3}
\]
在 \(x\le b\) 取常数 \(U(b)\)。其右侧导数
\(U'=a(1-e^{-\lambda(x-b)})/\rho\)，
\(U''=a\lambda e^{-\lambda(x-b)}/\rho\)。
所以 \(U\) 整体为 \(C^1\)、分段 \(C^2\)，在 \(b\) 处二阶导数从 0 跳至 \(a\lambda/\rho\)。

先要求 reset 位于 continuation 区 \(H>b\)。令
\[
y=\lambda(H-b)>0,\quad Z=H-c+\mu/\rho,\quad
\chi=1+\lambda[(1-q)Z+\rho K/a].
\]
Value matching \(U(b)=-K+qU(H)\) 等价于
\[
y+qe^{-y}=\chi. \tag{4}
\]
左侧在 \(y=0\) 等于 \(q\)，在 \(y\ge0\) 的导数
\(1-qe^{-y}\ge1-q>0\)。因此 \(\chi>q\) 时唯一正根为
\[
\boxed{y=\chi+W_0(-qe^{-\chi}),\qquad b=H-y/\lambda.} \tag{5}
\]
因为 \(qe^{-\chi}<qe^{-q}<1/e\)，主分支参数属于 \((-1/e,0)\)。
另一实分支 \(W_{-1}\) 对应负 gap，不能代替正根。
\(\chi=q\) 时只有 \(y=0\) 的非负根；\(\chi<q\) 时没有正根。

当前实现只接受 \(\chi>q\) 的正 reset-gap 子类，并另设数值 gap 与 denominator 余量。对 \(\chi\le q\) 显式拒绝是域限制，不是宣称完整控制问题无解。

## 3. 立即循环 regime

若 \(H\) 本身处于行动区，则 \(U(H)=U(b)\)，matching 给出
\[
U(H)=-\frac K{1-q},\qquad
b_{\rm cycle}=c-\frac\mu\rho-\frac1\lambda-\frac{\rho K}{a(1-q)}. \tag{6}
\]
恒等式
\[
\chi-q=\lambda(1-q)(H-b_{\rm cycle}) \tag{7}
\]
说明 \(\chi\le q\) 恰好对应 \(H\le b_{\rm cycle}\)。
在 \(x>b_{\rm cycle}\) 使用式 (3)，在其下取式 (6) 常数。
策略进入行动区后立即干预，等 \(r\) 后 reset 至 \(H\)，再立即干预，每隔 \(r\) 循环。它无 Zeno 累积，折现成本为 \(-K/(1-q)\)。
在 \(\chi=q\) 时两分支以 \(b=H\) 接合。

## 4. QVI 与所有合法策略的 verification

在 continuation 区，式 (3) 满足线性方程，且
\(U(x)>U(b)=\mathcal MU\)。在行动区内部，
\[
\mathcal LU-\rho U+a(x-c)
=a(x-b)-a(\mu/\rho+1/\lambda)
=a(x-b)-\frac{a\sigma^2\lambda}{2\rho}<0. \tag{8}
\]
其上确界为 \(-a\sigma^2\lambda/(2\rho)<0\)，而 \(\mathcal MU=U\)。
在 \(b\) 处应采用 a.e. / viscosity QVI 与整体 \(C^1\)、分段 \(C^2\) 的广义 Itô 公式；不声称全实线经典 \(C^2\) 解。Smooth fit 令 local-time 项系数 \(U'_+-U'_-\) 为零。

由于干预间隔至少 \(r\)，
\(N(t)\le1+t/r\)，\(\sum_n e^{-\rho\tau_n}\le(1-q)^{-1}\)。
以活动时间拼接 Brownian 增量，可对任意合法策略估计
\[
|X_t|\le |x|+|H|+|\mu|t+2\sigma\sup_{s\le t}|W_s|.
\]
所以 \(\mathbb E|X_t|\le C_0+C_1t+C_2\sqrt t\)，折现绝对 reward 可积。
候选 \(U\) 在行动区有界、continuation 区至多线性增长，refractory 剩余价值也有界，故
\(e^{-\rho T}\mathbb E|\bar U(\text{完整状态}_T)|\to0\)。

对任意合法策略，逐活动区间应用局部化广义 Itô 公式；等待阶段使用 HJB 不等式，干预时使用 \(U\ge-K+qU(H)\)，refractory 阶段使用其精确折现剩余价值，最后令终端项趋零，得到策略 reward 不超过候选 \(U(x)\)。
阈值策略在 \(x>b\) 等待首次到达 \(b\)，在 \(x\le b\) 立即干预；上述不等式全部取等号。因此它取得该常参数问题中所有合法适应性策略的最优值，不仅是在几个 stationary barriers 中挑选。

这不外推到时变 \(\mu,\sigma\)、耦合网络、可变 refractory 或可选 reset level。
也不能默认增加 shutdown：例如 \(\mu=0,\sigma=\rho=a=K=r=1,H=c=0\)，正 gap 条件成立，但
\(U(b)=-1+qU(H)<-1+1/(e\sqrt2)<0\)。若允许免费永久停止，值 0 优于该候选，需要另一 QVI。

## 5. 解析神经观测量：平滑通道与真实事件统计分开

令 \(s=x-b\)。恢复 surplus 为
\[
C_n(s)=\frac a\rho\left[s+\frac{e^{-\lambda s}-1}{\lambda}\right]\quad(s\ge0),
\qquad C_n(s)=0\quad(s<0). \tag{9}
\]
它等于 \(U(b+s)-U(b)\)，非负，\(C_n(0)=C_n'(0)=0\)，整体 \(C^1\) 而通常非 \(C^2\)。

另定义独立平滑 risk observable
\[
P_s(s)=(1+\lambda s)e^{-\lambda s}\quad(s\ge0),\qquad
P_s(s)=1\quad(s<0). \tag{10}
\]
它位于 \([0,1]\)，单调不增，右导数
\(-\lambda^2s e^{-\lambda s}\) 在零点为零，故整体 \(C^1\)。
式 (10) 不是折现 hit transform 或普通 hit probability；其平滑性来自观测量设计。

对严格活动状态 \(s>0\)，真实折现首达变换为
\[
R_\rho(s)=\mathbb E[e^{-\rho\tau_b};\tau_b<\infty]
=e^{-\lambda s}. \tag{11}
\]
普通 hit probability 则在 \(\mu>0\) 时为 \(e^{-2\mu s/\sigma^2}\)，在 \(\mu\le0\) 时为 1。
对 \(s\le0\) 的立即干预，式 (11) 应接为 1。它连续，但左导数 0、右导数 \(-\lambda\)，有 kink。

正 gap 子类中，折现 renewal 计数
\(\mathcal N_\rho(x)=\mathbb E_x\sum_n e^{-\rho\tau_n}\) 为
\[
\mathcal N_\rho(b+s)=\frac{e^{-\lambda s}}{1-qe^{-y}}\quad(s>0),\qquad
\mathcal N_\rho(b+s)=\frac1{1-qe^{-y}}\quad(s\le0). \tag{12}
\]
每轮比率为 refractory 折现 \(q\) 乘从 \(H\) 首达的 \(e^{-y}\)。它是折现期望事件数，不是概率或 terminal flux，同样存在阈值 kink。
立即循环 regime 的分母须改为 \(1-q\)，不能把负 gap 代入式 (12)。

恢复 surplus 不是 He–Xiong equity 价格的重命名。本子模型给它新的控制目标和价值解释；由此获得的通道也不自动证明网络层间稳定性。

## 6. 八参数解析微分

对 \((\mu,\sigma,\rho,r,H,c,a,K)\) 的微分，在正 gap 域内有
\[
dq=-q(r\,d\rho+\rho\,dr),\qquad
\boxed{d\lambda=\frac{\lambda d\mu+d\rho-\sigma\lambda^2d\sigma}{D}.} \tag{13}
\]
设 \(Z=H-c+\mu/\rho\)，\(S=(1-q)Z+\rho K/a\)，则
\[
dZ=dH-dc+d\mu/\rho-\mu\,d\rho/\rho^2,
\]
\[
d\chi=S\,d\lambda+\lambda\left[(1-q)dZ-Z\,dq
+(K/a)d\rho+(\rho/a)dK-(\rho K/a^2)da\right].
\]
隐式微分式 (4) 得
\[
\boxed{
dy=\frac{d\chi-e^{-y}dq}{1-qe^{-y}},\qquad
db=dH-\frac{dy}{\lambda}+\frac{y}{\lambda^2}d\lambda.
} \tag{14}
\]
分母大于 \(1-q>0\)。若 \(\rho r\to0\) 且 \(y\to0\)，不能忽略条件数；固定正下界的紧参数域才给统一非退化余量。

几个直接符号检验为
\[
b_K=-\frac{\rho}{a(1-qe^{-y})}<0,\quad
b_c=\frac{1-q}{1-qe^{-y}}>0,\quad
b_a=\frac{\rho K}{a^2(1-qe^{-y})}>0,
\]
\[
b_H=\frac{q(1-e^{-y})}{1-qe^{-y}}\in(0,q).
\]
这与本模型“成本提高则延后干预”的 reward 定义一致。

令 \(E=e^{-\lambda s}\)、\(ds=dx-db\)、\(f=s+(E-1)/\lambda\)。
严格活动区内
\[
dC_n=\left(\frac{da}{\rho}-\frac{a}{\rho^2}d\rho\right)f+
\frac a\rho\left[(1-E)ds+\frac{1-(1+\lambda s)E}{\lambda^2}d\lambda\right], \tag{15}
\]
\[
dP_s=-\lambda sE(s\,d\lambda+\lambda ds). \tag{16}
\]
行动区内这两个观测量的微分为零，式 (15)、(16) 在阈值右极限也为零，故在边界参数可微时具有联合 \(C^1\) 拼接。

真实事件统计只在严格活动区使用
\[
dR_\rho=-E(s\,d\lambda+\lambda ds),\quad
D_r=1-qe^{-y},\quad dD_r=e^{-y}(q\,dy-dq),
\]
\[
d\mathcal N_\rho=-\mathcal N_\rho(s\,d\lambda+\lambda ds)-\frac{E}{D_r^2}dD_r. \tag{17}
\]
阈值处不能宣称唯一普通导数；行动区的计数只含分母参数导数。

价值还满足一个精确 envelope 检验：
\[
\boxed{\partial_K U(x)=-\mathcal N_\rho(x).} \tag{18}
\]
在活动区可由式 (3) 与 \(b_K\) 直接得到，行动区由边界价值导数得到；立即循环 regime 以分母 \(1-q\) 得到同式。这与每次干预支付单位 \(K\) 的控制语义一致。

## 7. 两 regime 的相变光滑性

这里仅为理论拼接，不扩大当前 v1 正 gap 执行接口。
令 \(\delta=H-b_{\rm cycle}\)，式 (7) 写成
\(\chi-q=\lambda(1-q)\delta\)。
在界面 \(\chi=q\)、\(y=0\) 上
\[
d\chi-dq=\lambda(1-q)(dH-db_{\rm cycle}),\quad
dy=\lambda(dH-db_{\rm cycle}),
\]
所以正 gap 一侧式 (14) 给
\(db_+=db_{\rm cycle}\)。因而最优边界的两个分支以 \(C^1\) 拼接。
在其他参数固定、沿 \(H\) 变化时还有
\[
y=\lambda\delta-\frac{q\lambda^2}{2(1-q)}\delta^2+O(\delta^3),
\]
\[
b_+=b_{\rm cycle}+\frac{q\lambda}{2(1-q)}\delta^2+O(\delta^3).
\]
Cycle 侧 \(b=b_{\rm cycle}\)，所以一般不是 \(C^2\)。

边界价值恒等式
\[
U(b)=-\frac K{1-q}+\frac a\rho(b-b_{\rm cycle})
\]
在两侧成立，故它也参数 \(C^1\)。再由
\(U(x)=U(b)+C_n(x-b)\) 和式 (9)、(10)，价值、恢复 surplus 与独立平滑 risk 均在这些正参数内部以 \(C^1\) 方式跨 regime 接合。

真实折现计数一般不具有这种一阶光滑性：界面正 gap 侧
\(dD_r=-dq+q\,dy\)，cycle 侧 \(dD_r=-dq\)，法向差为
\(q\lambda\,d\delta\)。对固定严格活动输入，其分子依赖的 \(b\) 已经 \(C^1\)，但分母的法向导数仍通常跳变。
此外，真实 hit transform 与计数在状态阈值 \(x=b\) 本来就有 kink。不能把价值与设计通道的 \(C^1\) 接合概括成所有真实事件统计都“处处平滑”。

式 (18) 与这一点一致：价值的一阶成本导数是连续的计数，但计数的一阶法向导数跳变意味着价值一般没有对应连续二阶导数。

## 8. 实现、资格和可主张范围

本文对应的实现只处理正 gap 子类，必须拒绝非正 \(\sigma,\rho,r,a,K\)、非有限参数以及 \(\chi\le q\)，并保留数值域余量。不能通过换 Lambert 分支、clip 负 gap 或改变数学定义使域外 case 通过。有限精度中还需检查 discriminant、\(\lambda\)、边界和 Jacobian 的可表示性；物理参数有限不保证中间运算不溢出。

Surplus 在小距离有抵消，使用 expm1 或稳定 Taylor 求值是数值实现，不改变定义。Lambert 根、matching、生成元、八参数 Jacobian、两设计通道 \(C^1\) 界和真实统计的 API 域应分别资格核对。本文是解析推导与静态审阅，不包含任何新数值资格通过或训练执行的声明。

这一模型使 reset boundary 真正由 reward、cost、discount 和 refractory 共同内生决定。它没有证明任意动态耦合网络的最优控制、训练效率、BP-free 表示学习或跨模态泛化；通用 verification、smooth fit、Lambert W 与隐式微分也不构成 HCSN 独有优势。
