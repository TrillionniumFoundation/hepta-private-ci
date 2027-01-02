# 固定事件 NDU 到连续控制：风险尺度的统一选择

状态：解析推导，待独立逐式复核；本节没有新增神经训练或数值运行。

## 1. 两条已有路线需要显式区分

固定提交8403ecd72bcc57559ac3b1a6cea24184d46dd1c1中的NDU_MERTON_TIME_SCALE_V2_ZH.md（blob 4ee867f0bc6d59eaf3628ccbf59ba887da86f5e8）保留固定方差正则尺度，得到二次风险生成元beta*Gamma/2。continuous_ndu_portfolio_v2/CONTINUOUS_LIMIT_AND_RESET_V1_ZH.md则使用一步风险beta*h*(sqrt(1+Var/h)-1)，得到平方根风险生成元。该目录LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md（blob279e99fdf0ee99c0f82c35753846048b1864eda9）的无约束持仓公式对应后一种。

这些全文来源已经读取。两种族在名义事件步长1处节点相同，但细分时指定不同偏好。固定步长的实验不能识别其连续化意图。下面统一两种族，并给出尺度变化对误差与最优控制的影响。

## 2. 统一有限步算子

步长h>0，方差正则尺度d_h>0，beta>=0，定义

\[
\Phi_{d_h,\beta}(X)=E[X]
-\beta\sqrt{d_h}\left(\sqrt{d_h+\operatorname{Var}X}-\sqrt{d_h}\right).
\]

效用节点和运行费用为

\[
H_h(u)=u+h f(u),\quad f(u)=\rho u+\lambda\log\cosh u,\qquad
T_hu=H_h^{-1}\sup_a\{\Phi_{d_h,\beta}(u(t+h,X'))-hc_a\}.
\]

全部动作使用共同H_h。d_h有方差单位，h有时间单位；d_h=h须解释为选定参考时间与参考方差后，两者成比例的无量纲记法。

假设对光滑测试函数，一致地有

\[
E[\phi(t+h,X')]=\phi+h(\partial_t+\mathcal L^a)\phi+O(h^2),\quad
v_h^a=h\Gamma^a\phi+O(h^2),
\]

其中v_h^a>=0且0<=Gamma^a phi<=G。共同值域、逆节点存在、域保持、控制集和余项的一致性仍须满足；encoder本身不提供这些条件。

## 3. 精确缩放恒等式

记kappa_h=d_h/h、Gamma_h=v_h/h，则

\[
\frac{\sqrt{d_h}(\sqrt{d_h+v_h}-\sqrt{d_h})}{h}
=K_{\kappa_h}(\Gamma_h),\qquad
K_\kappa(\Gamma)=\sqrt{\kappa(\kappa+\Gamma)}-\kappa
=\frac{\Gamma}{\sqrt{1+\Gamma/\kappa}+1}.
\]

最后一式避免两个接近数的直接相减。对kappa>0、Gamma>=0，

\[
0\le K_\kappa(\Gamma)\le\Gamma/2,\quad
\partial_\Gamma K_\kappa=\frac1{2\sqrt{1+\Gamma/\kappa}}\le\frac12.
\]

因此局部方差余项满足对全部kappa一致的界

\[
|K_{\kappa_h}(\Gamma_h)-K_{\kappa_h}(\Gamma)|\le
\tfrac12|\Gamma_h-\Gamma|=O(h).
\]

另外，

\[
\partial_\kappa K_\kappa
=\frac{(\sqrt{1+\Gamma/\kappa}-1)^2}{2\sqrt{1+\Gamma/\kappa}}\ge0.
\]

## 4. 三种极限与误差

kappa_h趋向有限正kappa时，风险率趋向beta*K_kappa(Gamma)；在kappa的正紧区间上，第3节导数给出关于|kappa_h-kappa|的一致Lipschitz界。

kappa_h趋向无穷时，

\[
0\le\Gamma/2-K_\kappa(\Gamma)
=\frac{\Gamma^2}{2\kappa(\sqrt{1+\Gamma/\kappa}+1)^2}
\le\frac{\Gamma^2}{8\kappa}.
\]

kappa_h趋向0时，0<=K_kappa(Gamma)<=sqrt(kappa*Gamma)，风险率趋向0。统一候选方程为

\[
\partial_tV+\sup_a\{\mathcal L^aV-c_a-f(V)
-\beta K_\kappa(\Gamma^aV)\}=0,\qquad V(T,x)=g(x),
\]

约定K_infinity(Gamma)=Gamma/2，K_0(Gamma)=0。边界、reset、比较原则和策略取得仍需对应条件，不能只由局部展开宣布整个问题适定。

在已有光滑解、共同值域和节点稳定条件下，若每步另有输出误差eta_h，则固定期限、终端无误差时，已有误差递推给出充分上界

\[
e_0=O\left(h+
\sup_{0\le\Gamma\le G}|K_{\kappa_h}(\Gamma)-K_\kappa(\Gamma)|
+\eta_h/h\right).
\]

该界不排除额外结构产生误差抵消。

| 无量纲尺度族 | 极限风险 | 尺度与局部矩贡献的上界 |
| --- | --- | --- |
| d_h=1 | beta*Gamma/2 | O(h) |
| d_h=sqrt(h) | beta*Gamma/2 | O(sqrt(h)) |
| d_h=kappa*h，固定kappa>0 | beta*K_kappa(Gamma) | O(h) |
| d_h=h*h | 0 | O(sqrt(h)) |

## 5. 与尺度无关的一步单调性

共同值域长度为L且beta*L<=1时，

\[
D\Phi_{d,\beta}(X)[D]=E\left[
\left(1-\frac{\beta\sqrt d(X-EX)}{\sqrt{d+\operatorname{Var}X}}\right)D\right].
\]

括号非负且期望为1，因为sqrt(d)/sqrt(d+Var)<=1。沿值域内线段积分，得到每个d>0上的单调性和
|Phi_d(X)-Phi_d(Y)|<=||X-Y||_infinity，常数不依赖d。该稳定前件不能代替条件核局部矩展开或边界分析。

## 6. 尺度会改变局部最优组合公式

设原局部接口成立，Sigma正定、beta>0、无额外费用，q=a^T Sigma^{-1}a。有限kappa>0时，

\[
J_\kappa(w)=a^\top w-\beta K_\kappa(w^\top\Sigma w).
\]

若q<beta^2*kappa，则唯一有限最优点和最大值为

\[
w_\kappa^*=\frac{\Sigma^{-1}a}{\sqrt{\beta^2-q/\kappa}},
\quad
J_\kappa(w_\kappa^*)=
\beta\kappa-\sqrt{\kappa(\beta^2\kappa-q)}.
\]

一阶条件a=beta*Sigma*w/s、s^2=1+w^T Sigma*w/kappa给出
s^2=beta^2*kappa/(beta^2*kappa-q)。风险Hessian正定，故驻点唯一且全局最优。q>beta^2*kappa时沿w=t*Sigma^{-1}a无界；等号时上确界为beta*kappa而有限w不能达到。kappa=1恢复已有平方根公式。

kappa趋向无穷时，

\[
J_\infty(w)=a^\top w-\tfrac\beta2w^\top\Sigma w,\qquad
w_\infty^*=\Sigma^{-1}a/\beta,\quad
J_\infty(w_\infty^*)=q/(2\beta).
\]

二次模型对每个有限a都有有限最优点，平方根模型存在上述阈值。实际资源紧域保证最大值存在，但一般不再使用这些无约束解析式。漂移a必须包含价值生成元的全部控制项，不能遗漏Itô二阶项。

## 7. 对训练、推理和HIA的接线

现有128任务原子的一次F优化与二维固定输出组合均未提供小步条件核，不能用它们证明某个连续极限。新动态版本须同时固定参考时间、d_h尺度族、beta、H_h、条件核、费用位置与停止/reset合同。

名义h=1时，d_h=1和d_h=h两种族对所有终值法则给出同一算子。因此仅凭该步长的结果无法选择连续化；应由任务偏好定义和可验证时间模型决定，不能因某个持仓解析式方便而倒推选择。

HIA可以实现显式profile、状态/预算推进和相应算术核，并把profile身份纳入可恢复状态与策略绑定。物理时间单位、联合收益法则与encoder充分性仍是建模义务。改变风险尺度就是改变目标，必须形成新的目标身份并重新验收。
