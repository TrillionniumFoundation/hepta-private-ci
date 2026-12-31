# 总体保持风险的单边算子包络：独立数学审阅 V1

## 结论与范围

**审阅结论：主命题成立。** 设 \(d,N\) 为正整数，\(0<\delta<1\)，固定特征映射的样本 \(h_1,\ldots,h_N\) 独立同分布，并有事先有效、确定的几乎处处界 \(\|h\|_2\le B\)。定义
\[
X_i=h_i h_i^\top,\quad L=B^2,\quad
\Sigma=\mathbb E[h h^\top],\quad
\widehat\Sigma=N^{-1}\sum_{i=1}^N X_i.
\]
当 \(L>0\) 时，至少以 \(1-\delta\) 的概率，
\[
\boxed{\quad
\Sigma\preceq\widehat\Sigma+\varepsilon_H I,\qquad
\varepsilon_H=L\sqrt{\frac{\log(d/\delta)}{2N}}.
\quad}
\tag{1}
\]
\(L=0\) 时 \(h=0\) 几乎处处，取半径零即可。\(\Sigma\) 是未中心化二阶矩，不要求特征均值为零。

非交换性不构成该证明的缺口。把确定矩阵 \(N\Sigma\) 当作额外独立求和项，再使用 trace-Laplace 主界即可；不应分解 \(\exp(\theta\Sigma-\theta X_i)\)。最后用对数的算子单调性和整个指数矩阵的标量谱上界，不使用一般矩阵指数的算子单调性。

本稿审阅任务中给出的命题与证明路径，是已有矩阵浓缩方法的具体应用，不主张新的基础数学发现。未修改旧稿，未执行随机模拟、数组计算、模型、求解器、旧测试或 HIA；阅读和文档保全不冒充科学实验。

## 1. 原始来源与亲读范围

Joel A. Tropp, *User-Friendly Tail Bounds for Sums of Random Matrices*, published FoCM article, DOI [10.1007/s10208-011-9099-z](https://doi.org/10.1007/s10208-011-9099-z)，[作者提供的出版版 PDF](https://users.cms.caltech.edu/~jtropp/papers/Tro11-User-Friendly-FOCM.pdf)。

本次亲读了 §2.3–2.5 的谱函数、trace exponential 与 operator logarithm 性质；Proposition 3.1、Corollary 3.3、Lemma 3.4、Theorem 3.6 的陈述及证明；Lemma 5.8 的弦界证明和负指数用法；Theorem 6.1(ii) 的完整 Bernstein 陈述。没有将来源获取称为整篇审完，也没有声称重新证明 Lieb 的深层凹性定理或阅读其原始论文。

关键来源依赖是：master bound 适用于独立自伴求和项，不附加零均值条件；Corollary 3.3 和 Lemma 3.4 支撑非交换 trace 步骤；Theorem 6.1(ii) 提供后文的 Bernstein 备选。以下是针对当前 PSD 二阶矩问题的独立推导。

没有下载或归档 PDF 原始字节，因此不声称核验其文件 SHA。随包来源清单只记录 DOI、URL、阅读范围和已实际返回的检索引用，不是原始 PDF 字节快照。

## 2. 确定平移进入 master bound

固定 \(\theta>0\)，考虑 \(N+1\) 个自伴随机矩阵
\[
Z_0=N\Sigma,\qquad Z_i=-X_i\quad(1\le i\le N).
\]
\(Z_0\) 是常量随机变量，独立于其余变量；其余项因采样独立而独立。所有项有界，指数期望存在。Theorem 3.6 直接给出
\[
\begin{aligned}
&\Pr\!\left\{\lambda_{\max}
\left(N\Sigma-\sum_{i=1}^N X_i\right)\ge N\varepsilon\right\}\\
&\quad\le e^{-\theta N\varepsilon}
\operatorname{tr}\exp\left[
\theta N\Sigma+\sum_{i=1}^N\log\mathbb E e^{-\theta X_i}
\right].
\end{aligned}
\tag{2}
\]
确定项的贡献恰为
\[
\log\mathbb E e^{\theta Z_0}
=\log e^{\theta N\Sigma}
=\theta N\Sigma.
\]
这是自伴矩阵谱函数恒等式，不是指数的乘法分解。

\(\Sigma\) 是固定分布的真实期望，不是同批样本自适应生成的随机矩阵。它未知并不影响其确定性。式 (2) 无需 \(X_i\)、\(X_j\)、\(\Sigma\) 交换，也无需各求和项零均值。

等价地，逐次条件化使用 Corollary 3.3，并把 \(\theta N\Sigma\) 留在当前条件期望外的固定部分，可得到同一式子。这是合法的 trace-Jensen 链，不是多因子 Golden–Thompson 公式。

## 3. 弦界、正定性与对数

对 \(x\in[0,L]\)，凸函数的弦界为
\[
e^{-\theta x}
\le1+\frac{e^{-\theta L}-1}{L}x.
\]
两边作为同一 \(X_i\) 的谱函数，故
\[
e^{-\theta X_i}
\preceq I+\frac{e^{-\theta L}-1}{L}X_i.
\]
期望保持 Loewner 次序。记
\[
A_\theta=\mathbb E e^{-\theta X_i},\qquad
C_\theta=I+(e^{-\theta L}-1)\Sigma/L.
\]
iid 使 \(A_\theta\) 不依赖 \(i\)，且
\[
e^{-\theta L}I\preceq A_\theta
\preceq C_\theta,\qquad
e^{-\theta L}I\preceq C_\theta\preceq I.
\tag{3}
\]
因此两矩阵严格正定；即使 \(\Sigma\) 奇异或含特征值 \(L\)，对数也有定义。对数的算子单调性给出
\[
\log A_\theta\preceq\log C_\theta.
\]
式 (2) 中的指数矩阵满足
\[
H_\theta:=N\theta\Sigma+N\log A_\theta
\preceq N[\theta\Sigma+\log C_\theta].
\tag{4}
\]
此处只在 Loewner 次序中加同一矩阵，没有合并对数或交换随机矩阵。

## 4. Bernoulli 谱函数界与常数

此时才使用交换性：\(C_\theta\) 是 \(\Sigma\) 的函数，故式 (4) 右边在 \(\Sigma\) 的同一特征基下对角化。对特征值 \(s\in[0,L]\)，令 \(\mu=s/L\)、\(t=\theta L\)，对应特征值除以 \(N\) 为
\[
g_\mu(t)=\mu t+\log(1-\mu+\mu e^{-t}).
\]
当 \(0<\mu<1\) 时令
\[
p_t=\frac{\mu e^{-t}}{1-\mu+\mu e^{-t}}.
\]
直接求导，
\[
g_\mu(0)=g_\mu'(0)=0,\quad
g_\mu'(t)=\mu-p_t,\quad
g_\mu''(t)=p_t(1-p_t)\le\tfrac14.
\]
对 \(t\ge0\) 积分两次，
\[
g_\mu(t)=\int_0^t(t-v)g_\mu''(v)\,dv\le t^2/8.
\tag{5}
\]
\(\mu=0,1\) 时 \(g_\mu\equiv0\)，同样成立。这就是中心化 Bernoulli log-mgf 的直接证明，无需凭记忆引用常数。

由 (4)–(5)，
\[
H_\theta\preceq (N\theta^2L^2/8)I.
\]
故 \(H_\theta\) 每个特征值至多为该标量，
\[
\operatorname{tr}e^{H_\theta}
\le d\,e^{N\theta^2L^2/8}.
\tag{6}
\]
**矩阵指数不是一般的 operator-monotone 函数。** 本证明没有从任意 \(H\preceq K\) 推出 \(e^H\preceq e^K\)；式 (6) 仅使用标量单位矩阵上界与谱分解。也可使用已读的 trace exponential 单调性，但无须作更强的错误断言。

将 (6) 代入 (2)，对任意 \(\varepsilon>0,\theta>0\)，
\[
\Pr\{\lambda_{\max}(\Sigma-\widehat\Sigma)\ge\varepsilon\}
\le d\exp[-N\theta\varepsilon+N\theta^2L^2/8].
\]
取 \(\theta_*=4\varepsilon/L^2\) 得
\[
\boxed{\Pr\{\lambda_{\max}(\Sigma-\widehat\Sigma)\ge\varepsilon\}
\le d\,e^{-2N\varepsilon^2/L^2}.}
\tag{7}
\]
代入 \(\varepsilon_H\) 即得 (1)。失败事件的 \(\ge\) 界足以推出所声明的非严格 Loewner 成功事件。

这是单边上包络，前因子 \(d\) 正确。双边算子范数事件需要另证明反方向并分配置信预算，不能把当前单边式直接称为同一 \(\delta\) 下的双边结论。

## 5. Bernstein 备选的独立核对

令 \(Y_i=\Sigma-X_i\)，则
\[
\mathbb E Y_i=0,\qquad Y_i\preceq\Sigma\preceq LI.
\]
保留乘法顺序展开平方：
\[
\begin{aligned}
\mathbb E Y_i^2
&=\Sigma^2-\Sigma\,\mathbb E X_i-(\mathbb E X_i)\Sigma
  +\mathbb E X_i^2\\
&=\mathbb E X_i^2-\Sigma^2.
\end{aligned}
\tag{8}
\]
这里没有假设 \(X_i\Sigma=\Sigma X_i\)。同一 \(X_i\) 的谱界 \(X_i^2\preceq LX_i\) 给出
\[
0\preceq\mathbb E Y_i^2
\preceq L\Sigma-\Sigma^2
\preceq L^2I/4.
\tag{9}
\]
末步是 \(\Sigma\) 上的标量函数 \(Ls-s^2\le L^2/4\)。

因此 Theorem 6.1(ii) 可取
\[
R=L,\qquad
v=\left\|\sum_i\mathbb E Y_i^2\right\|\le NL^2/4.
\]
阈值取 \(N\varepsilon\)，得到
\[
\Pr\{\lambda_{\max}(\Sigma-\widehat\Sigma)\ge\varepsilon\}
\le d\exp\left[
-\frac{N\varepsilon^2}{L^2/2+(2/3)L\varepsilon}
\right].
\tag{10}
\]
令 \(u=\log(d/\delta)>0\)，取正二次根：
\[
\boxed{\varepsilon_B
=L\left[
\frac{u}{3N}+
\sqrt{\frac{u}{2N}+\left(\frac{u}{3N}\right)^2}
\right].}
\tag{11}
\]
这与待审备选一致。对 \(L>0,u>0\) 有 \(\varepsilon_B>\varepsilon_H\)，所以这里它是较弱的独立备选。若真实方差为零，各 \(Y_i=0\) 几乎处处，结论直接成立；使用正的保守上限也无除零问题。

主审线程另有具体参数下的纯公式评价。本 peer 没有重算其数值，也没有运行模拟。由 \(\varepsilon_H/L\le\eta\) 得到
\[
N\ge \left\lceil \frac{\log(d/\delta)}{2\eta^2}\right\rceil
\]
是本界导出的**充分样本数**，不是任何信息论必要样本数或 minimax 下界。

## 6. 同样本自适应编辑与风险接线

式 (1) 是对所有方向同时成立的 PSD 事件。令
\[
C_H=\widehat\Sigma+\varepsilon_H I.
\]
在该事件上，对任意矩阵 \(\Delta W\)，包括看过这批样本后选择的任意可测 \(\Delta W\)，
\[
\operatorname{tr}(\Delta W\Sigma\Delta W^\top)
\le\operatorname{tr}(\Delta W C_H\Delta W^\top).
\tag{12}
\]
因此无需再对最终权重或候选数量做并集界。样本依赖的优化目标和线性保护约束不破坏这个同时成立的事件。

对固定 body、固定父前缀分布 \(\mu\)、相同 softmax 语义下的理想实数头编辑，沿用此前已证明的逐点关系
\[
D_{\rm KL}(p(\cdot\mid x)\|q(\cdot\mid x))
\le\tfrac14\|\Delta W h(x)\|_2^2,
\]
便有
\[
\mathbb E_\mu D_{\rm KL}(p\|q)
\le\tfrac14\operatorname{tr}(\Delta W C_H\Delta W^\top).
\tag{13}
\]
这是总体 KL 的二次上界，不是实际 KL 值或其精确最优解。

可以将 \(C_H\) 代入原有共同保护、可达性及 SPD 风险矩阵求解理论；\(L>0\) 时 \(\varepsilon_H>0\)，因此 \(C_H\succ0\)。不过经验二阶矩一般有跨物理分块项，新的统计界不允许直接丢掉这些项。仍须全局耦合求解，或明确采用另行证明的可分块保守上包络。

统一性不允许随意改变特征映射或分布。如果编辑 body 后 \(h\) 依赖 \(\Delta W\)，或同批样本先选出了没有统一控制的特征映射，固定 \(h\) 的事件不能直接沿用。若 body 和分布由独立历史信息决定，可在该历史条件下应用本证明，但须明确条件化假设。

## 7. 全样本硬保护后的退化

若 \(K\) 的列空间包含全部 \(h_i\)，并且 \(\Delta W K=0\)，则
\[
\Delta W h_i=0\quad\forall i,\qquad
\operatorname{tr}(\Delta W\widehat\Sigma\Delta W^\top)
=N^{-1}\sum_i\|\Delta W h_i\|_2^2=0.
\]
于是
\[
\mathbb E_\mu D_{\rm KL}(p\|q)
\le\frac{\varepsilon_H}{4}\|\Delta W\|_F^2.
\tag{14}
\]
较小的 \(\varepsilon_H\) 改善保证常数，却没有产生新的编辑方向：在同一非空可行域中，最小化正标量乘 Frobenius 范数平方与最小化 Frobenius 范数平方有相同最优解集合。不能声称它自动找到了更优的真实总体 KL 编辑。

式 (14) 依然要求原采样满足 iid 条件。把固定拟合点全部放进 \(K\) 不会反过来使它们成为 iid 样本。

## 8. 必须保留的统计与工程边界

| 项目 | 本次有效范围 | 不能据此替换为 |
|---|---|---|
| 特征和分布 | 固定 \(h\)、固定父前缀分布 | 编辑后 body 的特征、未控制的分布漂移 |
| 样本来源 | \(N\) 个 iid 样本 | 挑选拟合点、同轨迹相关 token、重复同一样本 |
| 范数界 | 确定且总体几乎处处有效的 \(B\) | 未加论证的样本最大范数 |
| 保持对象 | 单前缀分布的父方向 KL 上界 | 32 点经验通过即总体/全路径保持 |
| 序列 | 另有父 rollout、horizon/终止和链式 KL 条件 | 单前缀界自动等于整序列界 |
| 数值 | 精确 \(h,\widehat\Sigma,\Delta W\) 的数学命题 | 未计 F32 写入、特征和归约误差的原生保证 |
| 分块 | 保留跨块项或明确保守上包络 | dense metric 直接当独立局部和 |
| 旧证据 | 原32拟合保护点保留原经验身份 | 追溯称其为新 iid heldout 数据 |

依赖性反例可完全符号化给出：取 \(d=1\)，共同 Bernoulli 变量 \(T\in\{0,1\}\) 等概率，令所有 \(h_i=BT\)。每个边缘分布均满足界，\(\Sigma=L/2\)，但样本全相关。当 \(T=0\) 时 \(\widehat\Sigma=0\)，概率恒为 \(1/2\)。取 \(\delta<1/2\) 且整数 \(N>2\log(1/\delta)\)，就有 \(\varepsilon_H<L/2\)，iid 声明在这组相关样本上失败。此处没有模拟。

如果仅构造了近似 \(\widetilde\Sigma\)，须另有确定误差
\(\|\widetilde\Sigma-\widehat\Sigma\|_{\rm op}\le e_{\rm arith}\)，才可写
\[
\Sigma\preceq\widetilde\Sigma+
(\varepsilon_H+e_{\rm arith})I.
\]
统计证明不自动提供该数值预算，也不提供未知的全局 LayerNorm 参数范数。

## 9. 对原研究目标的实际推进

本次闭合了“从 iid 有界固定特征得到更紧统一 PSD 上包络”的数学环节，去除了逐元素并集加谱范数转换产生的线性 \(d\) 损失，且保留同样本自适应编辑的有效性。

真实父分布抽样、全局 \(B\) 的来源、当前拟合点与 iid 样本的区分、序列接线、二阶矩可靠计算、浮点误差与实际总体风险，均未由本次纯证明自动解决。不得重写旧实验的统计身份。

阅读、推导、文档和保全有实际成本；本稿只说明科学执行为零，不声称工作零计算或零成本。没有完整计量文献网络读取和人工推导的 CPU/RSS，因此不编造数字。

## 10. 最终意见

主证明和 Bernstein 备选均可接受，未发现数学阻断。正式稿应保留 \(N,d\ge1\)、\(0<\delta<1\)、确定全局 \(B\)、\(L=0\) 分支、单边因子 \(d\)、固定特征与 iid 来源。证明宜保留确定求和项构造及式 (4)–(6)，避免后续误写为矩阵指数乘法或一般 operator exponential monotonicity。

可以作为独立数学增补发布。它不改变原32保护点的非 iid 身份，也不改变全样本硬保护时仅剩范数保证的结论。
