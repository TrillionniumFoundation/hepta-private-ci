# 利用稀有跳转收紧方差增量：固定网格与统计极限

本补充是在 `31755cf02e0c2bc1097882bb0598ee1f863d1c83` 冻结的证明和一次有限枚举完成后推导的解析改进。原 `METHOD_ZH.md`、输入、脚本和执行记录保持不变；本文件没有增加一次枚举、采样或训练。它使用原证明相同的四个置信事件，不增加失败概率预算。

## 1. 方差增量也具有稀有性

沿用原定理的全部条件和符号，令 $\varepsilon=\bar qh$。原证明用全局 $|q|\leq M\delta$，其中

$$q=\operatorname{Var}f_1-\operatorname{Var}f_0
=\operatorname{Cov}(D,S),\qquad D=f_1-f_0,\quad S=f_1+f_0.$$

$D,S$ 在同一个不跳转完整原子上均为常数。二者的值域宽度不超过 $2\delta,2M$，因此

$$\operatorname{Var}D\leq4\delta^2\varepsilon,\qquad
\operatorname{Var}S\leq4M^2\varepsilon.$$

由 Cauchy–Schwarz 不等式，

$$|q|\leq4M\delta\varepsilon.$$

在原四事件上，$|\widehat q-q|\leq6M\delta a_h$。结合真实量与经验量各自的全局界 $|q|,|\widehat q|\leq M\delta$，得到

$$|q|,|\widehat q|\leq M\delta r_h,\qquad
r_h=\min\{1,4\varepsilon+6a_h\}.$$

这里不要求用额外事件约束经验跳转频率。真实概率的稀有性与已有方差增量误差界足够。

## 2. 收紧后的联合半径

原风险增量 $R(v,q)=\psi_\kappa(v+q)-\psi_\kappa(v)$ 的线段积分始终位于

$$v\geq0,\quad v+q\geq0,\quad |q|\leq M\delta r_h.$$

这些条件均描述凸集，所以真实点、经验点之间的整条线段满足它们。因而

$$|\partial_vR|\leq\frac{\beta M\delta r_h}{4\kappa},\qquad
|\partial_qR|\leq\beta/2.$$

将原定理其他项原样保留，即得同时概率至少 $1-\alpha$ 下

$$|\widehat G-G|\leq\xi_{\rm sharp}
=\min\{2\delta,\delta K_{\kappa,h}^{\rm sharp}a_h\},$$

$$K_{\kappa,h}^{\rm sharp}
=2+3\beta M+\frac{5\beta M^3}{16\kappa}
\min\{1,4\bar qh+6a_h\}.$$

此界不大于原定理的界。当非截断项生效且 $4\bar qh+6a_h<1$、$\beta\delta>0$ 时，界严格变小。若 $\delta=0$ 或完整后继确定，误差直接为零。

## 3. $\kappa=h$ 时统计贡献的充分条件

考虑一列固定有限时间区间上的网格。假设 $M,\beta,\bar q$ 一致有界，所有完整值函数仍满足原值域、同律、冻结与新鲜条件，且 $\beta M\leq1$。每个网格在全部被检验的完整函数对和时间层上分配总失败预算；$\ell_h$ 必须包含这些事件总数或等价的预分配预算，不能遗漏时间层或复用一次检验的额度。

令 $n_h$ 为每行样本量的下界，$t_h=\ell_h/(n_hh)$。若 $t_h\to0$，则在 $\bar q>0$ 的非平凡分支上

$$a_h/h\leq\sqrt{2\bar q t_h}+t_h/3\longrightarrow0.$$

当 $\kappa=h$，

$$K_{h,h}^{\rm sharp}
\leq2+3\beta M+\frac{5\beta M^3}{16}
\left(4\bar q+6a_h/h\right),$$

右侧保持有界。进一步，**若既有传播分析已独立证明**非负误差权重满足 $\sum_jw_{h,j}\leq C_T/h$，其中 $C_T$ 在网格序列上一致有界，而 $\delta_{\max,h}\leq M$，则在每个网格的联合成功事件上，点态增量估计误差的统计贡献满足

$$\sum_jw_{h,j}\xi_{h,j}
\leq C_T\delta_{\max,h}K_{h,h}^{\rm sharp}(a_h/h)\longrightarrow0.$$

固定失败预算给出相应置信度下趋零的上界。若要推出概率收敛，可选择 $\alpha_h\to0$ 并将它计入 $\ell_h$；若要沿离散网格序列得到几乎处处结论，可分配可求和的失败预算，再使用 Borel–Cantelli。两者均需继续满足 $t_h\to0$。

例如有限时域非扩张传播下可取与时域长度相关的 $C_T$；更一般的稳定权重必须单独验证。上述结论解决原粗界中 $1/h$ 项造成的统计松弛，但不代替时间离散一致性、稳定性、完整策略取得、锚点误差或真实费用证明。它也不自动把未冻结、复用训练批次的自适应候选纳入结论。

## 4. 对已冻结有限实例的解析应用

原实例 $h=\kappa=1/64,\bar q=M=1,\beta=1/10,\delta=1/20,n=128,J=2,\alpha=1/100$ 不变，$7<\ell=\log1600<8$。由 $\sqrt7>5/2$ 得到比原文更紧的下界

$$11/192<a_h<13/192.$$

因此 $r_h<1/16+6(13/192)=15/32<1$，并有

$$23/10\leq K_{h,h}^{\rm sharp}<23/10+2(15/32)=259/80.$$

这给出

$$1/200<253/38400<\xi_{\rm sharp}<3367/307200<1/10.$$

两个半径的截断均不生效，且 $K_{h,h}^{\rm sharp}<43/10$，故 $\xi_{\rm sharp}<\xi_{\rm rare}<\xi_H$。严格比较来自同一 $a_h$ 下的系数比较，不来自两组粗区间的端点比较。

已经执行的枚举直接计算了更严格事件 $|\widehat G-G|>1/200$ 的两行概率。因此相同、未修改的 `run_v1/RESULT.json` 同时支持收紧后的半径，其联合尾界至多

$$0.000130876699292389221711210635<0.01.$$

这是原事件概率上界对新解析半径的复用，不是第二次实验。精确计数质量与整数根号分类维持原记录；没有根据输出调整物理概率、终端表、风险尺度或阈值。
