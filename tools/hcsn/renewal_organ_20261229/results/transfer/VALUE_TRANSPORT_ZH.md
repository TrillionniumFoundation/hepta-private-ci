# 物理核迁移时，续值和概率共同变化的精确单步界

复核 [31c959d1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/31c959d1f5e25e6bd8399aba1e321dad7fbd489d) 到 [f6e3c952](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc) 的[新增对象](source_delta.json)，60 条路径、52 种内容。下文直接处理 [物理核迁移第二篇](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md) 式 (24)–(27) 的单步最坏误差。另有有限信念、伴随与 CTMC 更新。仅核文件身份不表示这些协议已获准或已在实际模型上验证。

## 结论

同一有穷输出空间，两个分布 p、q，总变差不超过 d。两边后继值 $v,w\in[-M,0]^K$ 同一位置之差不超过 e，$0\le e\le M$。定义

$$
\Phi_p(v)=E_p v-\beta(\sqrt{1+\operatorname{Var}_p v}-1),\qquad
0\le\beta M\le1 .
$$

令 $D=M-e$。只要允许至少两个可能结果，给定这些条件的最小统一上界为

$$
\left|\Phi_p(v)-\Phi_q(w)\right|
\le S(e,d)=e+Dd+\beta\left(\sqrt{1+D^2d(1-d)}-1\right).
$$

第一项是共同续值可移动的宽度，余项只受剩余宽度 D 影响。旧界 $e+(M+\beta M^2/2)d$ 在 e 和 d 同时大时可能明显偏宽。若只有一个可选结果，使用 d=0。附加限制若排除以下取等例，上界仍有效，最优性需要重证。

## 证明

偏导 $p_i(1-\beta(v_i-E_pv)/\sqrt{1+\operatorname{Var}_p v})$ 逐项非负，故同一概率空间上逐点提高结果不会使泛函下降。取实际总变差 t，以共同部分 $\min(p_i,q_i)$ 的质量 $1-t$ 和两边各自的剩余质量 t 进行分解。把每个位置拆成共同与单方两份不改变其均值、方差。为上界正向差，可以放宽拆分后两份数值必须相同的限制。

单方部分令左侧全取 0、右侧全取 −M。共同部分取 $X=\max(v,-M+e)$ 和 $X-e$，逐点提高左侧并降低右侧，因为 $w\ge v-e$ 且 $w\ge-M$。令 X 在共同部分的均值为 $u\in[-D,0]$，方差为 b。两边均值差为 $e+Dt$，方差分别为

$$
V_p=(1-t)b+t(1-t)u^2,\qquad
V_q=(1-t)b+t(1-t)(u+D)^2.
$$

因此 $\sqrt{1+V_q}-\sqrt{1+V_p}$ 至多为 $\sqrt{1+t(1-t)D^2}-1$，取 $X=0$ 可达。端点 t=0、1 直接成立。对 t 求导得到 $D+\beta D^2(1-2t)/(2\sqrt{1+D^2t(1-t)})\ge D/2$，可用 d 替代 t。交换左右给出绝对值版本。最后令 $p=(1,0),q=(1-d,d),v=(0,-M),w=(-e,-M)$。这是拆分前就合法的两点见证，故没有松弛损失。

## 费用和价值

取原协议的 $h(x)=(1+\rho)x+\lambda\log\cosh x$，$\rho>\lambda\ge0$，$B=\Pi_{[-M,0]}h^{-1}(\Phi-c)$。费用非负且相差至多 k。令 $L=-h(-M)$，$R=\min(L,S(e,d)+k)$。固定仅有这些标量约束，精确单步最坏值差是

$$
M+h^{-1}(h(-M)+R).
$$

理由是先把两个输入截到 $[h(-M),0]$，输入间距不增。h 递增凸，其反函数递增凹，给定间距时把区间移到最左端得到最大值差。前面的取等例有 $\Phi_p=0$ 和 $\Phi_q=-S$。因为 $S\le M\le L$，取 $c_q=L-S,c_p=L-R$ 均非负，费用差为 $R-S\le k$，正好达到上界。若费用本身更受限制，这个见证未必适用。

在有限树上，取每个共同动作的真实叶误差、后继误差最大值 e、该行 d 和 k，逐层代入，再取动作最大值。共同可行的固定策略以及共同可行域上的最优值都成立。停止时间、可用输出、合法动作、隐藏的已付费用和不可达分支仍要满足共同合同。节点上可达不等于多层能同时取等。若是非固定、与行动相关的观察流，不应用这一式子直接重用旧统计。

## 精确整数验证和对模型的限制

[独立整数检算](value_transport.py)将 M 规范为 1，在 1 到 3 类、样本分母 1 到 4、两套值各取五级的全体组合，逐项检验风险系数 0 和 1 两端，内部由仿射性推出。对一般 M 的结论由上面的证明给出。含根式的不等式通过判断符号后两次平方核对。完整网格 5,815,100 组，其中 5,232,000 组的续值和分布同时变化，无违反。两点取等检验另有 18,761 组，比较未经 h 逆映射的两个误差界在 1 截断后的结果，18,086 组严格收紧。测试包含 18,259 组符号判别控制。见[可重放结果](value_transport.json)。

举例取 $M=\beta=1,\rho=1/2,\lambda=0,k=0$。若两边续值误差与 TV 上界都为 1/2，原式给 5/6，精确单步界在 $[572315158356,572315158357]2^{-40}$，约 0.521。程序按有理数外包检查此例，未求一般非线性 h 的浮点根。

[八轮记忆](../sqa/ROW_CLOCK_ZH.md)给出了固定扰动域内输出端完全相同的证据。若共同合同只读取这些选择、两边都在可达集合且后续驱动一样，则对应离散选择的 d=0。若合同读取原始 A、时间或费用，不能把它们算成相同。判定值完全相同也无法把预测准确率提升归于换码。六代坐标编辑实际改变了决策，必须重新测量，不能把这项推导用于补齐未见用户的真实条件律。

~~~sh
python3 -I -B value_transport.py > "$WORK/value_transport.json"
cmp value_transport.json "$WORK/value_transport.json"
~~~
