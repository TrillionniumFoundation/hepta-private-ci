# 扩块参考上界、同裕量余地与实际验收

## 0. 对象与范围

本包仅作符号推导、实际保存源码阅读和源字节保存；不计算新模型、梯度、LP、Hessian 或诊断。下述结论是有限维线性参考性质，不是整数 q+、真实端点或一般递归 NDU 的全局最优结论。具体文件身份见 SOURCE_BINDINGS.json；参数和节点依赖见 PARAMETER_MAP_ZH.md；E96 新导数接线见 E96_DIAGNOSTIC_ZH.md。

带符号行固定为 \(a_0=g_{\rm root},a_1=g_{\rm quality},a_2=-g_{\rm pixel},a_3=-g_{\rm MAC}\)。保存 gradients[2] 已是负 pixel 行，cost_gradient 是正 MAC 行。旧坐标为原 STEP600 的 image_refiner 最末层 64 维 bias，\(r=1/16\)。不能改为已接受候选的基线后继续继承原点的旧行、对偶和余项。

Root 已独立完成保存数据核算并发表 commit 0816af4d49b51c12f1f79765dda931c3d4a6874e；本包不重算。其完整原 stdout 身份另列。下文只转述 Root 已读的展示近似：三 seed 的 \(V/U\) 约 0.02751、0.01688、0.02987；实际步 root 预测占 \(tV\) 约 0.49841、0.49968、0.49652，其余主要为约束裕量收费，MAC 收费占主导。证明不依赖这些展示近似。

## 1. 旧盒问题与精确分解

令 A 的三行为 \(a_j^\top,j=1,2,3\)，r>0，并定义
\[
 V(r)=\max_{\|d\|_\infty\le r,\ Ad\ge0}a_0^\top d,\qquad
 v_\lambda=a_0+A^\top\lambda,\quad\lambda\ge0 .
\]
任一可行 d 满足 \(a_0^\top d\le v_\lambda^\top d\le r\|v_\lambda\|_1\)。有限盒 LP 的强对偶与最优解可取得给出
\[
 V(r)=\min_{\lambda\ge0}r\|a_0+A^\top\lambda\|_1. \tag{1}
\]
“旧最优对偶”必须已验证同值 \(V(r)=r\|v_\lambda\|_1\)；若只有一个可行对偶，须保留其实际上界值，不得称为 V。

对任意 \(\|s\|_\infty\le R\)，记
\[
 B_R(s)=R\|v_\lambda\|_1-v_\lambda^\top s
       =\sum_i|v_{\lambda,i}|(R-\operatorname{sgn}(v_{\lambda,i})s_i)\ge0 .
\]
则恒等式
\[
 a_0^\top s=R\|v_\lambda\|_1-B_R(s)-\lambda^\top As \tag{2}
\]
把低预测分成坐标盒损失与约束裕量收费，不能将两者统称为梯度尺度小。对 \(R=tr,t>0\)，弱齐次问题 \(V(R)=tV(r)\)。实际 F64 步 s、有效有理方向 s/t、理想 LP 方向须分列；s/t 不自动是可实现字值更新。

## 2. 保持已实现裕量时，重设 root 主目标的空间

固定实际保存的 \(s_*\in[-R,R]^n\)，令 \(m=As_*\)，考虑
\[
 P_R(m)=\max_{\|s\|_\infty\le R,\ As\ge m}a_0^\top s .
\]
s* 自身可行。原旧对偶用于该新右端项，给出
\[
 a_0^\top s_*\le P_R(m)\le R\|v_\lambda\|_1-\lambda^\top m
             =a_0^\top s_*+B_R(s_*). \tag{3}
\]
不要求旧对偶对新右端项也最优。若 B=0，s* 已是该参考问题最优解；若 B 小，保持同半径、同实际裕量而只改目标，最多改善 B。Root 实际核算中 B/(tV) 约为 \(9.86\times10^{-17},7.43\times10^{-19},7.09\times10^{-4}\)，不能据“root 主目标”这一名称承诺显著增益。

若使用保存 required_signed_margins 中的三个约束下界 \(\underline m\le m\)，则
\[
 a_0^\top s_*\le P_R(\underline m)
 \le tV(r)-\lambda^\top\underline m
 =a_0^\top s_*+B_R(s_*)+\lambda^\top(m-\underline m). \tag{4}
\]
其中 j=1,2,3；required_signed_margins[0] 是 root 自身的准入要求，不混入三约束的收费。若另要求 \(a_0^\top s\ge\underline m_0>0\)，(4) 仍为上界，只有实际 s* 也满足该要求时才保留其下界见证。降低 \(\underline m_j\) 仅增加条件上界，不证明该上界可取得或真实门可通过；\(\lambda_j=0\) 不允许删除该真实约束。

## 3. 新独立参数块

扩展行为 \((a_i,b_i)\)，令 B 的三行为新约束 \(b_j^\top\)，新坐标 \(\|u\|_\infty\le\rho,\rho>0\)。定义
\[
 V_{\rm ext}(r,\rho)=\max\{a_0^\top d+b_0^\top u:
 Ad+Bu\ge0,\ \|d\|_\infty\le r,\ \|u\|_\infty\le\rho\}.
\]
此处矩阵 B 与标量盒损失 \(B_R(s)\) 不同。旧最优点 \((d_*,0)\) 可行，故新值至少为 V。将目标加上非负项 \(\lambda^\top(Ad+Bu)\)，再分别对两独立盒取上界，得到
\[
 V(r)\le V_{\rm ext}(r,\rho)
 \le V(r)+\rho\|w_\lambda\|_1,\qquad
 w_\lambda=b_0+B^\top\lambda . \tag{5}
\]
逐维半径 \(\rho_k\ge0\) 时，末项为 \(\sum_k\rho_k|w_{\lambda,k}|\)。

这是参考 LP 的嵌入。实际模型新增块取原字值时，还须验证原运行图、算子顺序、权重、分布及评分均回到旧对象；重新编码、重参数化或换内核不自动保留旧实际值。若实际参数相关，独立盒仅是松弛上界，下界仍要求旧点属于实际可行集合。半径按参数坐标定义，不能在比较时无说明地变更归一化。

## 4. 新块完全不提高参考值的充要条件

令
\[
 \Lambda_*=\{\mu\ge0:r\|a_0+A^\top\mu\|_1=V(r)\}.
\]
对有限维、正半径独立盒和弱齐次约束，
\[
 V_{\rm ext}=V(r)\quad\Longleftrightarrow\quad
 \exists\mu\in\Lambda_*:\ b_0+B^\top\mu=0 . \tag{6}
\]
充分性来自 (5)。必要性用扩展 LP 可取得的对偶
\[
 \min_{\mu\ge0}\big[r\|a_0+A^\top\mu\|_1+
                         \rho\|b_0+B^\top\mu\|_1\big].
\]
在同值 V 时，第一项减 V 和第二项均非负，因此必须同时为0。若有零半径新坐标，只要求正半径坐标上的加权残差消失。保存的一组 λ 有非零残差，不意味着整个旧最优对偶集合均不能抵消新列。

一个精确判定接口是线性可行性：
\(\mu\ge0,\ z\ge\pm(a_0+A^\top\mu),\ r\sum z=V,\ b_0+B^\top\mu=0\)。
可行给出无新增参考收益依据；确切不可行才由 (6) 推出严格参考增益。本包不运行此问题；实际新 b 未取得，不能宣称 E96 或 E80 已满足有利判据。

## 5. 有限反例与作用域

**单一保存对偶未抵消仍可能无提升。** 旧一维 r=1，a0=1，三个约束行均0，V=1，保存 λ=0。新 ρ=1，b0=1，b1=1，b2=-1，b3=0，约束强制 u=0，故 Vext=1。保存残差1只给上界2；另一个旧最优 μ=(0,1,0) 恰抵消新列。

**新列相关不等于无收益。** 旧无约束目标 d、|d|≤1，新增同效果坐标 u、|u|≤ρ、目标 d+u，最优值变为1+ρ。这是增加有效扰动预算，不是证明新表示能力。不能仅凭新列在旧列空间中断言无改善。

**零一阶新列不排除高阶收益。** F0(u)=u²、三个约束恒为0，在 u=0 所有新一阶行均0，但非零 u 真实改善。故 (6) 不可标为非线性模型或 q+ 全局不可改善。

对旧实际 s*、相同右端项 \(m=As_*\) 和旧半径 R，新盒满足
\[
 a_0^\top s_*\le P^{\rm ext}_{R,\rho}(m)
 \le a_0^\top s_*+B_R(s_*)+\rho\|w_\lambda\|_1 . \tag{7}
\]
改为较低 \(\underline m\) 再加 \(\lambda^\top(m-\underline m)\)。这里 λ 未必对带 m 的旧问题最优，故 wλ=0 只给 (7)，不能一般断言新值等于该未知旧最优值；若旧 B=0，则 wλ=0 直接使上下界同值。

## 6. 从新方向到原五门

对实际存储步 \(z=(s,u)\)，先声明一致的四个参考函数 Fi 及保存字值行 \(c_i=(a_i,b_i)\)。必须分别控制
\[
 \Delta J_i^{\rm actual}\ge c_i^\top z-\varepsilon_i(z).
\]
余项须包含新块与交叉曲率/非光滑项、导数字值误差、参考到 row-wise/F64/q+ 的成对变化、以及最终实际区间下端的误差。旧64维曲率或基线差值不自动覆盖新块；未知项不记0。

五门保持：root CE 下端严格正、物理均值 quality 非减、pixel 非增、物理期望路径 MAC 非增、root CE 下端至少为 \(c_0^\top z/4\)，并先核 \(c_0^\top z>0\)。上述下界针对最终存储步和验收区间时，充分条件为 i=1,2,3 各 \(\varepsilon_i\le c_i^\top z\)，root 为 \(\varepsilon_0\le3c_0^\top z/4\)。这些充分界未实际建立，不阻止完整端点直接验收，但不得伪装成已证明的八槽成功保证。

新字值形成须从相同原基线一次 RN-even，按各块自己的缩放半径进行预声明的内向修正，再精确复核实际半径和四个内积。连续盒 LP 不自动解决离散 F64 候选域。仍用固定八槽和首个完成且五门通过的 first-feasible；不把首过选择改称遍历全部可行候选后的 root 最优。

本轮优先 E96：先取得同基线四个新 b 行及保存 λ 投影，0 新优化/候选训练；投影只说明条件上界。E80 是更广节点依赖的下一阶。两者均不能自动闭合全状态共享 θ 策略改进、critic 误差、全模态 backend 或分布迁移。每次推理 θ 固定；不同可达状态的动作可以不同，但不能把共享参数政策当成可逐节点任意拼接的最优动作表。
