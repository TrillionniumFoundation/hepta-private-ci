# 序贯 useful work：增长条件、有限样本能力与未来漂移

## 结论与来源

Trillionnium-Chain 的研究分支已经实现按簇更新的条件效用账本、候选风险预算、八账户混合押注和跨来源／类别联合门。本文补充其检测能力边界，不改变阈值、簇上限或授权。

对应 scripts/dev_clustered_usefulness.py，提交 f47dd87a23cb8ab9793c5afcb94f21e2d468a70f，Git blob f99a70282be84cef0d3d4c52c4ed4200d7bf5d1e，30,654 字节，SHA256 43176e0abee08ff01d51229e953e1002384d0f198809112c60f1bea90d8af42d。文件与先前读取的 8ec1f0ed 版本相同，未出现在核验的 main 660e56dd 中。这是研究分支已有能力。

原脚本本轮只按字节读取，没有 import、执行或数据库写入。独立 Fraction 程序验证六组解析后果，实际结果另存。

核心结果：在后文固定的正均值 1/10,000 情形，任何在零均值基线下误接纳概率不超过 1/40、最多观察 4,096 个独立簇的检验，接纳概率不超过 0.028201。正确控制误接纳概率，并不能保证在当前上限内发现微小正收益。

## 一、已有实现

成员列表先固定，完整测量到齐后，簇内等权均值只记一次更新。损失在 [0,1]，成本在 [0,C]，成本权重 rho>=0。令 M=1+rho C，目标边际满足 0<=gamma<M。成员净收益下界为

\[
L=\ell_{\rm parent}^{lo}-\ell_{\rm child}^{hi}
 -\rho(c_{\rm child}^{hi}-c_{\rm parent}^{lo}).
\]

簇的 L 是成员下界的均值，-M<=L<=M。测量区间真实覆盖时才有 L<=D，其中 D 为真实簇净收益；类型检查本身不能证明覆盖。归一化

\[
X_t=(L_t-\gamma)/(M+\gamma)\in[-1,1].
\]

候选 j 预分配 alpha_j=alpha_total/[j(j+1)]；同条款重读不获得新预算。V2 将七个固定押注 1/2,...,1/128 和一个自适应账户等权混合。已有 n 个分数、和为 S_n 时，自适应押注是

\[
\lambda_n=\frac{\lfloor d_n\operatorname{clip}(S_n/(2n),0,1/2)\rfloor}{d_n},
\quad d_n=2^{\operatorname{bitlength}(n+1)},\quad\lambda_0=0.
\]

V3 对预定来源／类别组合分别累计，全部曾通过才通过联合门。同一候选 alpha 可用于“全部合格”的交并检验，不能转换成每层同时覆盖率。代码保留抽样真实性、成本真实性、独立运营者、回滚、采纳和结算授权为 false。

## 二、误接纳控制的前提与证明

令 F_t 包含截至簇 t 的观测和已固定设计。零假设为每一步 E[D_t|F_{t-1}]<=gamma。真实下界 L_t<=D_t 蕴含 E[X_t|F_{t-1}]<=0。对 F_{t-1} 可测的 lambda_{t-1}∈[0,1/2]，

\[
W_t=W_{t-1}(1+\lambda_{t-1}X_t)\ge0,\qquad
E[W_t|F_{t-1}]\le W_{t-1}.
\]

固定权重混合仍是初值 1 的非负超鞅。Ville 不等式给出

\[
P_0\{\exists t:W_t^{mix}\ge1/\alpha_j\}\le\alpha_j.
\]

最低簇数及最多簇数只缩小接纳事件。sum_{j>=1}alpha_j=alpha_total；有限 m 个候选使用 alpha_total*m/(m+1)。

跨数据库重复预算、看结果后才冻结候选、选择性上传、漏记成本、复制轨迹冒充独立簇，都不满足上述前提。本地数据库去重不能证明网络整体满足前提。

V3 的联合零假设是至少一个固定分层不合格。选取其中一个，全部分层曾通过的事件包含于该层曾通过的事件，概率最多 alpha_j；不要求分层相互独立。无需声称分层资本最小值本身是共同超鞅。事后选择分层集合需要另行论证。

## 三、无上限理想模型下，自适应账户的正增长

假定 X_t 独立同分布、值在 [-1,1]、均值 delta>0，继续观察无上限。这是用于检验能力的额外假设。

强大数定律给出 S_n/n->delta 几乎必然。取整误差小于 1/d_n<=1/(n+1)，故 lambda_n->delta/2。对 lambda∈[0,1/2]，log(1+lambda X) 关于 lambda 的导数绝对值不超过 2。因此

\[
\frac1n\log W_n^{adapt}
-\frac1n\sum_{t=1}^n\log(1+\tfrac\delta2X_t)\to0
\]

几乎必然，这是收敛押注差的 Cesaro 平均。对 |u|<=1/2 有 log(1+u)>=u-u^2；对差函数求导可验证。再次使用强大数定律，

\[
\lim_{n\to\infty}\frac{\log W_n^{adapt}}n
=E\log(1+\tfrac\delta2X)
\ge\frac{\delta^2}{2}-\frac{\delta^2}{4}E[X^2]
\ge\frac{\delta^2}{4}>0.
\]

混合资本至少为该账户的 1/8，因而任何固定阈值最终几乎必然被越过。原代码最多 4,096 簇，不能直接采用“无上限”保证。

E[D]>gamma 也不推出 E[L]>gamma：测量区间过宽时真实收益无法在保守分数中体现，提高测量质量有统计价值。

### 固定账户的微小均值反例

令 X 取 ±1，概率分别为 (1±delta)/2。固定押注 lambda 的期望对数增长为

\[
g(\lambda)=\tfrac12\log(1-\lambda^2)
 +\tfrac\delta2\log\frac{1+\lambda}{1-\lambda}.
\]

由 log(1-z)<=-z、log((1+lambda)/(1-lambda))<=2lambda/(1-lambda)，以及 lambda<=1/2，

\[
g(\lambda)\le-\lambda^2/2+2\delta\lambda.
\]

delta=1/10,000 时，七个固定押注都至少为 1/128>4delta，所以上界严格为负。这些账户在该独立同分布模型下几乎必然指数衰减。已实现的自适应账户因而有数学作用；仍不能推出它在当前上限前可靠通过。

## 四、有限样本的充分条件

若 X_t∈[-1,1] 且每一步 E[X_t|F_{t-1}]>=delta>0，条件 Hoeffding 界给出，概率至少 1-beta 时，

\[
\sum_{t=1}^nX_t\ge n\delta-\sqrt{2n\log(1/\beta)}.
\]

这个界可由条件 Hoeffding 引理 E[exp(s(E[X_t|F_{t-1}]-X_t))|F_{t-1}]<=exp(s^2/2)，逐次条件期望及 Chernoff 最优化得到；只需上述条件均值和有界性。

逐步用 log(1+lambda X)>=lambda X-lambda^2，固定账户满足

\[
\log W_n^\lambda\ge n(\lambda\delta-\lambda^2)
-\lambda\sqrt{2n\log(1/\beta)}.
\]

混合资本至少为其 1/8。若 n 达到最低簇数，且

\[
n(\lambda\delta-\lambda^2)-\lambda\sqrt{2n\log(1/\beta)}
\ge\log(8/\alpha_j),
\]

则截至 n 越过混合阈值的概率至少为 1-beta。令 a=lambda delta-lambda^2>0、
b=lambda sqrt(2 log(1/beta))、L=log(8/alpha_j)，显式充分条件为

\[
n\ge\left(\frac{b+\sqrt{b^2+4aL}}{2a}\right)^2.
\]

alpha_j 按 j^-2 缩小，阈值对数约增加 2 log j；lambda 与 delta 同阶时，样本量为 delta^-2 乘对数项的数量级。Cell 数量并不等于有效统计信息量。

固定 delta=1/16、lambda=1/32、alpha_j=1/40、beta=1/20。有限正项 Taylor 和可证明 exp(3)>20、exp(6)>320。由 log20<3、log320<6，用有理数得到：

| 簇数 n | 固定账户对数资本保守下界 | 是否达到充分阈值 6 |
|---|---:|---|
| 4,096 | -29/32 | 否 |
| 16,384 | 99/16 | 是 |

后一行仅为数学比较，超过当前上限，未修改程序或启动更多采样。前一行说明这个充分界不足，不能反推实际检验能力低。下一节给出真正的能力上界。

## 五、当前上限下微小正收益的严格能力上界

仍取独立 ±1 分数。P_0 下均值零，P_delta 下均值 delta>0。N 次观测的似然比为

\[
R_N=\prod_{t=1}^N(1+\delta X_t),\quad
E_0R_N=1,\quad E_0(R_N-1)^2=(1+\delta^2)^N-1.
\]

任意接纳事件 A，包括 N 之前可选停止及同分布的独立内部随机数，满足

\[
P_\delta(A)\le P_0(A)+\|P_\delta-P_0\|_{TV}
\le P_0(A)+\tfrac12\sqrt{(1+\delta^2)^N-1}.
\]

第二步使用总变差 E_0|R_N-1|/2 与 Cauchy–Schwarz。若 Nx<1，二项式展开及 binom(N,k)<=N^k 给出 (1+x)^N<=1/(1-Nx)。所以当 P_0(A)<=alpha_j 时，

\[
P_\delta(A)\le\alpha_j+
\tfrac12\sqrt{\frac{N\delta^2}{1-N\delta^2}}.
\]

固定 N=4096、delta=1/10,000、alpha_j=1/40。精确平方比较证明根号项的一半不超过 3201/1,000,000，故

\[
P_\delta(A)\le1/40+3201/10^6=0.028201<0.03.
\]

该分数模型可由零成本权重、真实的退化损失区间、独立单成员簇实现，符合净收益范围。结论适用于在该零均值情形满足 alpha_j 误接纳控制、最多看 N 个簇的任何接纳规则。它同时约束现有混合账户和其他合法规则。正均值本身无法保证小错误概率、极小样本上限与高检出概率兼得。

## 六、过去有效与未来有效

一个确定序列先给出 20 个 +1，再给出 100 个 -1。固定押注 1/2 的前 20 步资本为 (3/2)^20>40，达到候选阈值；全部 120 步均值却为 -2/3。

这不是第二节定理的反例：前段条件均值为正，零假设本来就不成立。停止的历史检验只回答冻结的历史／采样对象，不能保证未来任务分布不漂移。持续部署需要另定义窗口、漂移条件、再资格预算以及测量和回滚所有者。一次 crossing=true 不能确立长期正收益。

## 七、实现约束

1. 保留现有八账户固定混合，不用事后最佳账户替换。
2. 最小可检测收益、测量区间宽度与簇上限必须一起设计。负结果可能来自编辑无效，也可能来自任务难以辨别。
3. 候选和再评价窗口需要网络层统一风险预算。本地原语可复用，跨数据库／运营者的预算所有者仍须实现。
4. 分层联合门不能代替真实独立来源，重复切分同一用户轨迹不能增加独立证据。
5. 编辑可以频繁提出；采纳需要独立、未提前暴露且成本完整的验证。候选生成与鉴别有各自的资源需求。
6. 本文未提高 4,096 上限、开启结算或认定生产效用。

## 参考与方法归属

非负超鞅、混合检验和时间一致性控制是已有方法。本文解释固定源码，并展开特殊情形的界：

- Howard, Ramdas, McAuliffe and Sekhon. Time-uniform Chernoff bounds via nonnegative supermartingales. Probability Surveys 17 (2020), 257–317. DOI: 10.1214/18-PS321。作者公开版本：https://arxiv.org/abs/1808.03204。
- Howard, Ramdas, McAuliffe and Sekhon. Time-uniform, nonparametric, nonasymptotic confidence sequences. Annals of Statistics 49 (2021), 1055–1080. DOI: 10.1214/20-AOS1991。

独立同分布、条件均值与区间真实性等假设均已列出。六组 Fraction 控制只验证有限代数，不替代一般证明或真实网络实验。
