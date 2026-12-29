# 固定 action CE 的严格有理区间层

## 用途和范围

本模块补齐 action-CE 有限时域稿中尚未实现的 exp/log 区间层。输入是五项预测值、固定 log-mass 原字的精确实数解释、动作支持及外部给定误差半径。输出包含规范化 CE、原始未归一 CE、log-mass 偏移、策略 gap、posterior 误差盒及所有 log-sum-exp 的完整返回。固定风险参数为4；函数不会重算 soft policy。

本层执行实数表达的区间计算，不执行 Hepta dynamics、模型、编码器、硬输出、评分或策略部署。它不证明输入误差半径对真实动作有效，也不等于对生产 F64 图逐指令的误差证明。原始 policy 数组与原始 log_policy 数组是两个不同返回，不能未经额外论证把前者等同于后者指数归一后的概率。

## 1. 输入词与区间运算

全部内部数值使用 Python Fraction。有限 IEEE binary64 的16位十六进制大端位串经过标准库解码后，以 as_integer_ratio 得到精确有理数；没有十进制重新舍入。正负零对应同一个实数零，但原输入位串仍须保留。NaN和无穷拒绝；排除的动作质量只用None表示。

区间端点按有理数精确运算。若需压缩端点，固定P=192，取

\[
 [a,b]\longmapsto[2^{-P}\lfloor2^Pa\rfloor,
                    2^{-P}\lceil2^Pb\rceil].
\]

这一步向外包围，包含负数端点的floor/ceil。加减和有符号比例乘法采用端点公式。对正区间，平方和倒数使用单调性。所有算术仍是整数／有理数；没有调用浮点exp/log，也没有把普通高精度近似作为严格oracle。

## 2. exp的完整余项

对0≤x≤64，选整数s≥0，使y=x/2^s≤1/2。固定N=64，

\[
 T_N(y)=\sum_{k=0}^{N}\frac{y^k}{k!},\qquad
 R_N(y)\le\frac{y^{N+1}}{(N+1)!}
                    \frac1{1-y/(N+2)}.
\]

首个省略项之后每一项与前项的比值均不超过y/(N+2)<1。非负项给下界T_N，几何尾给上界；随后s次正区间平方，每次向外取整。负x通过exp(x)=1/exp(-x)的正倒数包围；x=0精确返回1。

公共exp_point只接受|x|≤64。log-sum-exp先减去精确最大值，内部只求[-64,0]上的指数；若输入跨度超过64，显式拒绝。该声明域不是对任意负无穷尾或生产下溢行为的证明。

## 3. log的完整余项

对精确有理x>0，使用整数位长及精确比较取得x=2^k y，1≤y<2。令z=(y-1)/(y+1)，则0≤z≤1/3，

\[
 \log y=2\sum_{j=0}^{N-1}\frac{z^{2j+1}}{2j+1}+R_N,
 \quad0\le R_N\le
 \frac{2z^{2N+1}}{(2N+1)(1-z^2)}.
\]

分母用2N+1统一下界后求几何尾即得该式。log2用同一个公式在y=2处包围；log x=log y+k log2在k<0时按有符号比例乘法处理。对正区间[A,B]，log的包围取log(A)下端和log(B)上端。

每次logsumexp的移位正和至少含一个精确exp0=1，下端≥1，无需以很小的概率作整个和的分母。单支持时logsumexp(x)=x直接精确返回。

## 4. 固定策略的四个log-sum-exp

令支持S中的固定log词为ell_a，预测值q_a，非负误差e_a，eta=4。定义

\[
 L=\log\sum_Se^{\ell_a},\quad
 A=\log\sum_Se^{\ell_a-4q_a},\quad
 A_- =\log\sum_Se^{\ell_a-4(q_a-e_a)},\quad
 A_+ =\log\sum_Se^{\ell_a-4(q_a+e_a)}.
\]

数学策略始终是同一个pi_a=exp(ell_a-L)。上述四式没有根据比较后的值重推策略。

\[
 C_{raw}=-A/4,\quad C_\pi=(L-A)/4,\quad b=L/4,
\]
\[
 \gamma=\max_{a\in allowed}q_a-C_\pi(q),\qquad
 M_\pi(e;q)=(A_- - A)/4.
\]

因此C_raw=C_pi-b，质量偏移不能被未声明地删除。CE在误差盒上的上下端分别是(L-A_-)/4和(L-A_+)/4。相应posterior是exp(ell_a-4q_a-A)，与pi一般不同。

区间运算可能多计相关量的不确定性，但仍向外包围。再与已证明范围相交：CE位于支持值的最小／最大之间，gamma在[0,max_allowed q-min_support q]，M在[min_support e,max_support e]。这些范围来自正归一权及log单调性；相交为空会抛出错误，不能静默输出预期值。

## 5. 接有限时域界

输出gamma.hi可用于原Fraction node_envelope的策略gap上界。它仍针对规范化固定log词的策略，原raw CE的一侧偏移b需单独保留。M.hi可用于已经证明的精细posterior传播式，保守接口仍可取支持上的最大动作误差。

本层不负责建立单动作epsilon：law变化、导数界、求积、真实根残差和费用须先在各自正确层完成。C0前score只经过一次inverse转换；C0后费系数1；共同critic费仅在相同真实收费的两参考策略之间抵消。

接口不把Stop支持等同于只允许Stop的最优比较菜单。规范化单支持Stop的策略未来传播为0，但若allowed包含continuation，gamma和最优侧机会损失仍须保留。

## 6. 执行状态

当前准备阶段只创建理论与源码。功能资格将使用独立冻结的固定案例和完整原返回，先保存返回再核条件。此前九案、B2、Gaussian八案、正漂移实验均不被追认为本模块已执行。真实B2原件的数值接入还需要捕获身份与全部支持词，不从目标侧重选policy。
