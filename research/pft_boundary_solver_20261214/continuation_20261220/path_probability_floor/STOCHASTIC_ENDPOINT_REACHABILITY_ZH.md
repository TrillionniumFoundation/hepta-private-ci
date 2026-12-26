# 随机端点可达性：知道输出仍不等于给定有限 FBSDE 终值

2026-12-20（America/New_York）。这是与既有PFT二次控制/Riccati框架衔接的边界分析。下面只研究一个可完整求解的加性噪声模型，不把它等同于Transformer或实际SGD；没有新增模型实验。

## 1. 模型与允许控制

固定T>0、确定x,y，过滤概率空间满足通常条件，W为相对于该过滤的标准一维Brownian motion。σ:[0,T]→R确定可测且平方可积。允许控制u逐步可测，满足E∫₀ᵀu_t²dt<∞，状态
\[
X_t=x+\int_0^t u_sds+\int_0^t\sigma(s)dW_s.
\]
目标为X_T=y几乎必然，并最小化J(u)=E∫u²/2。不能使用未来噪声或预知整条W路径的控制。

定义
\[
I_1=\int_0^T\frac{\sigma(t)^2}{T-t}\,dt.
\]
**精确结论：有限能量硬端点可达当且仅当I₁有限。可达时唯一最小能量控制为u_t*=(y−X_t*)/(T−t)，且**
\[
J^*=\frac{(y-x)^2}{2T}+\frac{I_1}{2}.
\]
唯一性指dt⊗dP几乎处处，标准的可测版本视为相同控制。

## 2. 任意可行控制的下界

若X_T=y，则条件期望未来噪声为零，
\[
y-X_t=\mathbb E[\int_t^T u_sds\mid\mathcal F_t],\qquad
\frac{\mathbb E|X_t-y|^2}{T-t}
\le\mathbb E\int_t^T u_s^2ds\longrightarrow0.
\]
对t<T应用Ito公式并配方，得到
\[
\frac12\mathbb E\int_0^t u_s^2ds
=\frac{(x-y)^2}{2T}-\frac{\mathbb E|X_t-y|^2}{2(T-t)}
+\frac12\int_0^t\frac{\sigma(s)^2}{T-s}ds
+\frac12\mathbb E\int_0^t\left[u_s+\frac{X_s-y}{T-s}\right]^2ds.
\]
有限t区间的二阶矩条件使期望中的随机积分为零；必要时先局部化再取极限。令t趋于T，端点项趋零、最后平方项非负，所以J≥(x−y)²/(2T)+I₁/2。若I₁无穷，则没有上述有限能量可行控制。

## 3. 下界的达到与终端极限

若I₁有限，对t<T定义
\[
X_t^*=y+(x-y)\frac{T-t}{T}
+(T-t)\int_0^t\frac{\sigma(s)}{T-s}dW_s.
\]
局部随机积分存在。令u_t*=(y−X_t*)/(T−t)，由Ito等距与Tonelli，
\[
\mathbb E\int_0^T(u_t^*)^2dt
=\frac{(y-x)^2}{T}
+\int_0^T\int_0^t\frac{\sigma(s)^2}{(T-s)^2}dsdt
=\frac{(y-x)^2}{T}+I_1.
\]
因此控制全程平方可积，状态可连续延伸到T。并且
\[
\frac{\mathbb E|X_t^*-y|^2}{T-t}
=\frac{(x-y)^2(T-t)}{T^2}
+(T-t)\int_0^t\frac{\sigma(s)^2}{(T-s)^2}ds\to0.
\]
第二项由I₁可积及支配收敛得到：对s≤t，(T−t)/(T−s)≤1，逐点趋零。于是X_T*=y在L²及状态连续版本下几乎必然成立。配方中的平方项为零，达到下界；任何达到同一下界的控制都满足同一反馈关系，其线性状态方程的局部唯一性给出上述唯一控制。

## 4. 有限控制能量与标准L²伴随是两个条件

沿最优解设
\[
Y_t=\frac{X_t^*-y}{T-t}
=\frac{x-y}{T}+\int_0^t\frac{\sigma(s)}{T-s}dW_s,
\quad Z_t=\frac{\sigma(t)}{T-t}.
\]
于是t<T时dX=−Ydt+σdW、dY=ZdW。但是Y具有有限L²终端值且Z全程平方可积，还需要
\[
I_2=\int_0^T\frac{\sigma(t)^2}{(T-t)^2}dt<\infty.
\]
I₂条件是该伴随具有有限L²终端值的充要条件；充分性由Ito等距与Doob不等式给出，必要性由其二阶矩公式给出。I₂无穷时E[Y_t²]发散，不能把这个局部关系冒充具有有限L²终端伴随的普通FBSDE解。硬状态约束的终端乘子本来也不是文本y；在I₂有限的例子中它由状态和噪声共同决定，是随机变量。

例如σ(t)=σ₀(T−t)^a、σ₀≠0：a>0即可使控制能量有限，I₁=σ₀²T^(2a)/(2a)；只有a>1/2才有有限L²终端伴随。0<a≤1/2是有限能量可达而标准L²终端伴随条件失败的明确区间。常非零σ则I₁无穷，硬端点不可达。

## 5. 有限软端点的显式FBSDE

改为J_β=E[∫u²/2+β(X_T−y)²/2]，β>0。Riccati解
\[
p(t)=\frac{\beta}{1+\beta(T-t)},\quad
u_t=-p(t)(X_t-y),\quad Y_t=p(t)(X_t-y),\quad Z_t=p(t)\sigma(t)
\]
满足dX=−Ydt+σdW、dY=ZdW和Y_T=β(X_T−y)。这是由目标推出的终端伴随。

一般确定σ下，最优值为
\[
J_\beta^*=\frac{\beta(x-y)^2}{2(1+\beta T)}
+\frac12\int_0^T\frac{\beta\sigma(t)^2}{1+\beta(T-t)}dt.
\]
常σ时，后项等于σ²log(1+βT)/2，且
\[
\mathbb E(X_T-y)^2=\frac{(x-y)^2}{(1+\beta T)^2}
+\frac{\sigma^2T}{1+\beta T}.
\]
β增大可使端点MSE趋零，但非零常噪声下最优总成本按logβ发散。这给出不能把有限软边界结果升级为零成本精确硬端点的直接原因。

对一般确定σ∈L²，终端误差为
\[
\mathbb E(X_T^\beta-y)^2=\frac{(x-y)^2}{(1+\beta T)^2}
+\int_0^T\frac{\sigma(s)^2}{[1+\beta(T-s)]^2}ds\to0.
\]
即使I₁无穷，该误差仍可趋零。只有在I₁有限、硬最优控制存在时，才有如下精确控制空间收敛式：
\[
\mathbb E\int_0^T|u_t^\beta-u_t^*|^2dt
=\frac{(x-y)^2}{T(1+\beta T)^2}
+\int_0^T\frac{\sigma(s)^2}{(T-s)[1+\beta(T-s)]^2}ds\to0.
\]
该式直接由两个显式控制相减、Ito等距和Tonelli得到。完整软问题配方、唯一性证明、运行能量和总成本的区分见[独立审阅与补证](STOCHASTIC_ENDPOINT_REVIEW_ZH.md)。

## 6. 对参数场和Cell研究的含义

已知输入输出不自动给出可行的参数随机边界。需要先区分激活深度、训练时间、参数状态、可写控制和噪声；并核对实际想约束的是连续状态点、输出分布还是含EOS的离散事件。

当前固定head问题约束完整路径概率≥.95，不要求随机的整个参数状态命中一个确定点，因此不能直接套用“常噪声硬点不可达”否定它。反过来，若把PFT升级为真实随机全参数控制，就不能省略可达性、控制成本和伴随函数空间。具体非线性网络仍需另立动力学与条件；本一维结论没有证明它们已经闭合。
