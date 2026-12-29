# 同批小更新与稀有跳转的联合误差界

## 1. 固定对象

本推导把本目录此前的 paired-risk 增量估计与主线 `57d41979821e437f08befe4de4116fc9aca30744` 的 rare-transition CTMC 估计结合，直接控制完整价值小更新的风险算子增量误差，保持原物理转移概率。

固定时间步 $h>0$、风险尺度 $\kappa>0$、值域宽度 $M>0$、$\beta\geq0$，且 $\beta M\leq1$。一次完整后继状态服从实际联合概率律 $p_h=I+hQ$，退出率上界为 $\bar q$，$0\leq h\bar q\leq1$。每个当前控制行有一个“不跳转”完整后继原子 $y_*$，其概率至少为 $1-h\bar q$。时间坐标可以前进；$y_*$ 不必在字面上等于当前状态。

在采样前冻结完整后继价值函数 $f_0,f_1\in[-M,0]$，全支持集上 $\lVert f_1-f_0\rVert_\infty\leq\delta\leq M$。一行的 $n$ 个实际联合后继在冻结后的历史条件下独立同分布；旧、新函数使用同一批后继。$J$ 是所有控制行和所有函数族中的**完整函数对总数**。若 $J$ 仅计控制行且同时检验最优值、实际策略值两族，下式须用 $2J$。不要求不同控制行批次相互独立。

定义

$$\psi_\kappa(v)=\beta\kappa(\sqrt{1+v/\kappa}-1),\qquad
\Phi_p(f)=\mathbb E_pf-\psi_\kappa(\operatorname{Var}_pf),$$

$$G=\Phi_p(f_1)-\Phi_p(f_0),\qquad
\widehat G=\Phi_{\widehat p}(f_1)-\Phi_{\widehat p}(f_0).$$

经验方差采用同批经验概率的二阶矩减均值平方，即分母 $n$，不采用无偏方差修正。

## 2. 定理及证明

令 $\ell=\log(8J/\alpha)$。当 $\bar q>0$ 时设

$$a_h=\min\{1,\sqrt{2\bar qh\ell/n}+\ell/(3n)\},\qquad
K_\kappa=2+3\beta M+5\beta M^3/(16\kappa).$$

则 $J$ 个完整函数对同时满足

$$|\widehat G-G|\leq\xi_{\rm rare}=\min\{2\delta,\delta K_\kappa a_h\}$$

的条件概率至少为 $1-\alpha$。若 $\bar q=0$ 且完整后继确为确定原子，误差为零，取 $a_h=0$。

### 2.1 四个共同样本量

记 $X=f_0+M/2$、$D=f_1-f_0$、$H=(X+D)^2-X^2$。$X,X^2,D,H$ 的值域宽度依次不超过 $M,M^2/4,2\delta,2M\delta$。其中 $|H|=|D(2X+D)|\leq M\delta$，因为 $X,X+D\in[-M/2,M/2]$。

每个随机量 $W$ 在不跳转原子上取固定值 $W(y_*)$。值域宽度若为 $R$，则

$$\operatorname{Var}W\leq\mathbb E[(W-W(y_*))^2]\leq R^2\bar qh.$$

由 $|W-\mathbb EW|\leq R$、$k!\geq2\,3^{k-2}$（$k\geq2$）及幂级数可得

$$\log\mathbb E e^{\lambda(\widehat{\mathbb E}W-\mathbb EW)}
\leq\frac{v\lambda^2}{2(1-c\lambda)},\quad
v=R^2\bar qh/n,\quad c=R/(3n),\quad0<\lambda<1/c.$$

当 $v>0$，取 $s=\sqrt{2\ell/v}$、$\lambda=s/(1+cs)$，Chernoff 指数恰为 $-\ell$，故阈值 $\sqrt{2v\ell}+c\ell$ 的单侧失败概率不超过 $e^{-\ell}$。另一侧同理。这给出线性项 $\ell/(3n)$；不混用较松二次 Bernstein 反解的常数。阈值超过 $R$ 时使用确定性值域界。对每对四量两侧，共 $8J$ 个事件取并集，四个经验均值误差同时不超过对应的 $Ra_h$。

### 2.2 基准方差与方差增量

记 $m=\mathbb EX$、$d=\mathbb ED$、$v=\operatorname{Var}f_0$、$q=\operatorname{Var}f_1-\operatorname{Var}f_0$，帽号表示同一经验概率。因为 $|m|,|\widehat m|\leq M/2$，

$$|\widehat v-v|\leq
|\widehat{\mathbb E}X^2-\mathbb EX^2|+
|\widehat m-m|\,|\widehat m+m|\leq5M^2a_h/4.$$

又有 $q=\mathbb EH-(2md+d^2)$。集合
$\{|m|\leq M/2,|m+d|\leq M/2,|d|\leq\delta\}$ 为凸集；其中 $F(m,d)=2md+d^2$ 的偏导满足 $|\partial_mF|\leq2\delta$、$|\partial_dF|\leq M$。沿真实点与经验点之间线段积分可得

$$|\widehat q-q|\leq2M\delta a_h+2\delta(Ma_h)+M(2\delta a_h)=6M\delta a_h.$$

此外 $q=\operatorname{Cov}(f_1-f_0,f_1+f_0)$，两个量的宽度为 $2\delta,2M$，因此 $|q|\leq M\delta$；经验量同样成立。

### 2.3 风险增量

令 $R(v,q)=\psi_\kappa(v+q)-\psi_\kappa(v)$。凸域 $v\geq0,v+q\geq0,|q|\leq M\delta$ 上

$$|\partial_qR|\leq\beta/2,\qquad
|\partial_vR|\leq\beta M\delta/(4\kappa),$$

后一式来自 $|\psi_\kappa''|\leq\beta/(4\kappa)$。于是

$$|\widehat G-G|\leq2\delta a_h+
(\beta/2)(6M\delta a_h)+
(\beta M\delta/(4\kappa))(5M^2a_h/4)=\delta K_\kappa a_h.$$

为证明截断项，沿 $f_t=(1-t)f_0+tf_1$ 微分，$\Phi$ 对方向 $u$ 的导数为

$$\mathbb E\left[\left(1-
\frac{\beta(f_t-\mathbb Ef_t)}{\sqrt{1+\operatorname{Var}(f_t)/\kappa}}\right)u\right].$$

括号权重非负且均值为一，所以 $|G|\leq\delta$。经验概率也成立，从而 $|\widehat G-G|\leq2\delta$。正权重所需条件正是 $\beta M\leq1$。

## 3. 适用边界

1. 不跳转原子必须固定完整后继价值。若仍重新采样 decoder、dropout、成本或隐变量，应扩大联合状态或增加条件方差项。
2. $\delta$ 约束完整价值差；权重距离、embedding 距离、局部 head 距离不能直接代入。统计估计的 $\delta,\bar q$ 另需失败概率预算。
3. 结论是冻结后采样的同时置信事件。自适应筛选后不能把它改称对每个已通过候选的条件覆盖。连续尝试须累计全局预算，例如权重乘 $1/[k(k+1)]$；拒绝、回滚、重启均不重置计数。
4. 物理概率改变时须另加概率律漂移。值域下总变差 $\eta$ 导致单个算子项至多 $(M+\beta M^2/2)\eta$；本定理保持原联合物理概率。
5. 生产式 $\kappa=h$ 导致 $K_h$ 含 $1/h$。本增量界不能直接继承单独 rare-transition 基准值界的 $nh/\log(\cdot)\to\infty$ 充分条件。连续时间结论还须联合控制 $\delta_h,K_h$、时间层累积与离散偏差；此次只验证固定网格。
6. 较小估计误差不替代旧锚点误差、Bellman 残差、完整实际策略差、新鲜数据、真实费用及下一代消费链条。

## 4. 执行前固定的有限实例

`INPUT.json` 固定 $M=1,\beta=1/10,h=\kappa=1/64,\bar q=1,\delta=1/20,n=128,J=2,\alpha=1/100$。$J=2$ 是两行各一对完整终端价值，不另含最优/实际策略两族。风险尺度在执行前选择为生产式网格尺度，未根据枚举输出改阈值。

四状态生成元仅有首行非零，A 行 $(-1,1/6,1/3,1/2)$，B 行 $(-1,1/2,1/3,1/6)$，其他行为吸收态。因此

$$p_A=(378,1,2,3)/384,\quad p_B=(378,3,2,1)/384.$$

完整终端价值 $f_0=(-17,-17,-3,-3)/20$、$f_1=(-9,-8,-2,-1)/10$；旧、新值共用同一计数，物理概率不变。

精确检验严格事件 $|\widehat G-G|>r$，$r=1/200$。无需浮点对数即可证明

$$7<\ell=\log1600<8,\quad K_\kappa=43/10,\quad\delta K_\kappa=43/200.$$

由指数级数 $8/3<e<87/32$，以及 $87^7<1600\,32^7$、$8^8>1600\,3^8$ 得到前一式。因此

$$1/32<a_h=\sqrt\ell/64+\ell/384<13/192,$$
$$43/6400<\xi_{\rm rare}<559/38400<1/10.$$

同一 $J,\alpha,n$ 的 Hoeffding 系数 $a_H=\sqrt\ell/16>1/8$，所以 $\xi_H>43/1600>559/38400$；两个截断均不活跃，且 $r=32/6400<43/6400$。

脚本枚举 $\binom{131}{3}=366145$ 个计数向量，两行共 732290 次分类。精确概率质量为多项式系数乘 $378^{c_0}2^{c_2}3^{c_3}/384^{128}$（A）或 $378^{c_0}2^{c_2}3^{c_1}/384^{128}$（B）。根号用整数 `isqrt` 给出向外区间，依次 32、64、96 位，未决质量保守归入尾界。科学判定只用整数、有理数。

`verify.py` 仅导入此前已发表并核对 SHA-256/Git blob 的数学工具函数，不执行旧主程序；本次概率、风险尺度、真值和分类器独立定义。`FREEZE.json` 在执行前固定输入、脚本、本文、工具身份。`RESULT.json` 与 `RUN_RECEIPT.json` 是本次新执行，不是旧结果的恢复或重命名。

这是已知有限终端表上的概率枚举，随机采样、训练、HIA 调用、生产采纳均为零。它检验该实例的覆盖，不证明自然任务策略提升、完整网络学习收益或一般 RSI。
