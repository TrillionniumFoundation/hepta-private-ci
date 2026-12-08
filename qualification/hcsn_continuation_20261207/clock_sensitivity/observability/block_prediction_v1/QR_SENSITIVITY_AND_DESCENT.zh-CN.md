# 原 QR 残差的窄界，以及下一优化的下降条件

状态：数学推导与下一阶段建议；没有新数值诊断、拟合、候选或 future。
原曲率阶段 `63c4fd4` 的 600 个 true-H 敏感性符号全部 UNRESOLVED，
本文件不回写那一结论。它解释如何在原完整数组上另做更窄的只读诊断，
以及为什么新的变量投影优化不应依赖把负特征值宣称为已证明鞍点。

## 1. 原界为什么可能很松

原界先用 ||Gᵀr||/σmin(G)² 估计 δu，再对
2FᵀF−2(FᵀG+M)(GᵀG)^−1(GᵀF+Mᵀ) 分项取大范数。
这同时丢失了两个结构：r 在 G 列空间的实际投影很小，且 Schur 中
大项 FᵀG 的消去与正交投影相关。把抵消项分别放大，可能远宽于实际误差。
宽界不代表实际误差那么大；也不允许未经计算就把它删去。

以下沿用原冻结目标、λ、mesh、单位及 `VARIABLE_PROJECTION_PROOF.zh-CN.md`
的 r,F,G,M。先给 exact-arithmetic 不等式，再明确 FP64 观测的限度。
不形成新的 u*，不改变原 A/C，也不通过重新拟合偷换检查点。

## 2. 在原 QR 上界定线性消元误差

令保存的 a,Q_a,R_a 满足 a=Q_aR_a+E_a，
G=a⊗I_4，Q=Q_a⊗I_4，R=R_a⊗I_4，E=G−QR。
对矩阵数据作为精确实数时，定义可计算的保守量

\[
 \eta=\|Q_a^TQ_a-I\|_F<1,\quad e=\|E_a\|_F,
 \quad s=\sigma_{\min}(R_a),
\]
\[
 q_-=\sqrt{1-\eta},\qquad s_b=q_-s,\qquad
 s_g=s_b-e>0.
\]

Kronecker I_4 不改变算子范数；所以 e 上界 ||E||₂，η 上界
||QᵀQ−I||₂，s_b、s_g 分别下界 σmin(QR)、σmin(G)。
任何 η≥1、s_g≤0 或非有限结果均使此界不可用，不能换阈值/精度重试。

记 z=Qᵀr，可用原 994×4 residual 与 Q_a 相乘获得，且只需原分解。
数学上可定义 Qbar=Q(QᵀQ)^−1/2，但不需要实际形成它：

\[
 \zeta=\|z\|_2/q_-\ge\|Qbar^Tr\|_2.
\]

设 δu=\hat u−u*，r 是原 \hat u 对同一目标的增广残差。
从 Gᵀr=(GᵀG)δu，可改写为

\[
 \delta u=G^+Qbar(Qbar^Tr)
 +(G^TG)^{-1}E^T(I-Qbar Qbar^T)r.
\]

于是

\[
 \boxed{\varepsilon_u=\zeta/s_g+e\|r\|_2/s_g^2},\qquad
 \boxed{\varepsilon_r=\zeta+e\|r\|_2/s_g}.
\]

第二个量直接界定 ||Gδu||；不先用 smax ε_u 放大。
若分解精确且 Q 正交，简化为 ε_u=||Qᵀr||/s、ε_r=||Qᵀr||。
计算 z 和这些非负上界没有求解 δu，也没有形成新的 u*。
若以后实际解 Rδu=z 并用它得到 u*，那就是新的真实线性拟合，必须另计预算。

### 残差本身的计算误差不能隐身

上述 r 若只是保存的浮点 residual ν，理想残差还可能满足
||ν−r_exact(\hat u)||≤ρ。对同一原目标，应增加

\[
 \varepsilon_u=(\zeta+\rho)/s_g+e\|\nu\|_2/s_g^2,
 \qquad \varepsilon_r=\zeta+e\|\nu\|_2/s_g+\rho.
\]

第二式来自 ν−r*=P_Gν+(I−P_G)(ν−r_exact)，不是对两项粗暴
重复加 ρ。原阶段没有给出 directed-rounding 的 ρ，因此下一只读阶段
可报告“ρ=0 时的线性消元分量估计”及公式，但不能据此声称原理想目标
的严格谱证书。重新贴一个更小的经验 round scale 不能替代缺失的 ρ。
同样，机器计算的 s/e/η 本身不是区间界；原 `interval_certified=false`
持续保留。这些限制不妨碍检验“旧界是否主要被代数放大”的具体假说。

## 3. 在投影形式传播误差，让小 M 承担逆算子

固定原 chart T，令 F_h=FT、M_h=TᵀM。
为清晰起见先按 T 正交的理论形式；实际固定 T 的正交缺陷要继续报告，
或以 ||T|| 的保守上界放大下面的 ε_F、ε_M，不能 silently 归一新 chart。
原已保存 L²=Σ_i||∂G/∂b_i||_F²，因此

\[
 \|F_h(\hat u)-F_h(u*)\|_F\le\varepsilon_F=L\varepsilon_u,
 \qquad \|M_h(\nu)-M_h(r*)\|_F\le\varepsilon_M=L\varepsilon_r.
\]

使用完全相同的真实 Hessian 的另一表达：

\[
 H_h=2F_h^T(I-P_G)F_h
 -2\{M_hG^+F_h+(M_hG^+F_h)^T
             +M_h(G^TG)^{-1}M_h^T\}.
\]

设 F0=||F_h(\hat u)||_F，M0=||M_h(ν)||_F。
在固定精确 G 下，线性消元污染可界为

\[
 \boxed{\begin{aligned}
 \varepsilon_{\rm elim}\le{}&
 2(2F0\varepsilon_F+\varepsilon_F^2)\\
 &+\frac4{s_g}(M0\varepsilon_F+F0\varepsilon_M
                         +\varepsilon_F\varepsilon_M)\\
 &+\frac2{s_g^2}(2M0\varepsilon_M+\varepsilon_M^2).
 \end{aligned}}
\]

推导只用正交投影收缩性、||G+||≤1/s_g、||K^-1||≤1/s_g²
和乘积差恒等式。与原大 N=FᵀG+M 的界不同，二次逆的系数是小 M0；
并没有忽略 residual correction，也没有把 full-Newton 改成 GN。
此式可能更窄，但尚未代入任何新数组计算；不能预承诺结果。

## 4. QR 的非正交与重构误差也进入账

上面的 ε_elim 只比较同一精确 G 的两个 u。保存的实现实际上用了
Q,R，因此还要界定算子替代的影响。令 B0=QR，以下均为算子范数界：

\[
 \beta= e/(s_gs_b)+e/s_g^2.
\]

满列秩时有确切恒等式

\[
 G^+-B0^+=-G^+E B0^+
 +(G^TG)^{-1}E^T(I-B0B0^+),
\]

从而 ||G+−B0+||≤β。再把 Q 非正交带入实现使用的 R^-1Qᵀ：

\[
 \delta_P\le \min(1,e/s_g)+\eta,
\]
\[
 \delta_+=\beta+
 \frac{\eta\sqrt{1+\eta}}{s(1-\eta)},
\]
\[
 \delta_K=\beta(1/s_g+1/s_b)
       +\frac{\eta}{s^2(1-\eta)}.
\]

这三量分别控制 P_G−QQᵀ、G+−R^-1Qᵀ、K^-1−R^-1R^-T。
δ_P 用等秩子空间 projector 差与 (I−P_B0)G=(I−P_B0)E；
δ_K 用 K^-1=G+G+ᵀ 及 B0+ 的同式，不把大 normal matrix 差再平方放大。

还需注意实际 joint-GN 由 FperpᵀFperp 形成：Q 不严格正交时，它包含
(I−QQᵀ)²，而非 I−QQᵀ。令 S=QᵀQ，则
(I−QQᵀ)²=(I−P_B0)+Qbar(S−I)²Qbarᵀ；因此可用
δ_Gram=min(1,e/s_g)+η² 控制它与 I−P_G 的差。

因此在同一 \hat u、同一原 residual 下，QR 算子替代造成的曲率差满足

\[
 \boxed{\varepsilon_{\rm QR}
 \le2F0^2\delta_{\rm Gram}+4M0F0\delta_++2M0^2\delta_K}.
\]

这些式子只需要原 a,Q_a,R_a、原小奇异谱、F,M,T,r。
不需要新 QR、SVD、eigh、预测拟合、原 target 解码或新未来。

## 5. 已返回诊断线性系统的实际残差

原保存 D 满足实现的 RᵀDᵀ≈Mᵀ。先投影到水平空间：
D_h=TᵀD，C_h=QᵀF_h，S_h=D_hR−M_h。
精确对应此 R 的 D_h*=M_hR^-1，故

\[
 d_D=\|S_h\|_F/s\ge\|D_h-D_h*\|_F.
\]

在同一冻结数值 C_h 上，替换 D 造成的曲率差可界为

\[
 \boxed{\varepsilon_{\rm solve}
 \le4(\|C_h\|_F+\|D_h\|_F)d_D+2d_D^2}.
\]

此处只乘回保存的 D，量化其实际残差；不重解原三角方程。
最后分别报告 ε_elim、ε_QR、ε_solve 及它们的和，另留原矩阵乘法/
eigh 交叉误差、原 chart 缺陷和未认证的 residual assembly ρ。
不能把三项的数值和改名为 complete machine error interval。

## 6. 下一最窄只读阶段建议

固定原全部 8 个诊断检查点，原 344 个数组与每文件 SHA 作为输入；
只读原 a,Q_a,R_a、R_a 小谱、F,M,CF,D,r,Qperp 和原 H/梯度/特征值。
用原 JSON 的 L²，不重新读取 TRAIN target 或挑中间点。
本阶段应明确新增矩阵乘法、范数、元素运算和 label-derived residual
读取成本；0 新分解、0 新线性系统求解、0 新 u*、0 参数更新。

预先固定同时报告：原 eps_H、ρ=0 的三个新分量、相对缩紧比、原 raw
最小/最大特征值、原 round scale、原 chart/QR/三角残差，以及
“完整 residual/FP64 区间未认证”。即使数值新分量不再覆盖 raw 负谱，
也只能提高数值诊断的可分辨性，不能回写旧阶段 UNRESOLVED 或声称
已经完成严格数学/机器证书。若新界仍宽，原样保留，不自适应换公式选最好看结果。

实现/确切操作上限与新身份需另封后再运行。此建议没有启动数值程序。

## 7. 不依赖负谱证明的变量投影下降规则

rank3 和目标均不改变。精确线性消元时，g 为 f 的水平梯度。
选择一种预先固定的 GN 矩阵 A（joint-GN 或 full reduced-GN，不能事后
选更好结果），加预定 μ>0 得到 P=A+μI，求 d=−P^-1g，则

\[
 g^Td=-g^TP^{-1}g<0\quad(g\ne0).
\]

以原 Qperp 映射 D，并用 B+αD 的 QR 固定基底；对于精确水平 D，
(B+αD)ᵀ(B+αD)=I+α²DᵀD，任意实 α 都满列秩。
每个试探点必须在新 B 上真实求解原 A/C 子问题，得到 f(B_trial)。
在精确平滑模型、精确梯度、μ>0 下，Armijo 条件

\[
 f(B_{\rm trial})\le f(B)+c\alpha g^Td,\qquad 0<c<1
\]

对足够小 α 成立。这只证明无限可缩步情形存在局部下降步；
预定有限试探次数可能全部失败，并不提供全局收敛或未来收益保证。

浮点实现必须另有门：有限值、原 rank/单位/来源不变、实算 gᵀd<0，
完整真实试探拟合、独立目标重算，以及预冻结的实际 J 不增/Armijo
数值条件。先持久所有 proposal、求解返回、目标三项和成本，再改变
当前参数。方向求解、QR、拟合、后检查任一失败都保留原点；未知终态
不重放；有限预算耗尽后保留最后已明确接纳的点。不能因泛化门未通过
再释放旧 future 或以最好的单一 family 选择候选。

信赖域可用同一 GN 正定模型定义预测下降和实际下降比；每一次真实
函数评估同样要新拟合 A/C。固定半径/接受/收缩规则不等于额外免费搜索。
目前没有证据表明必须引入另一套信赖域超参数搜索；最小实验优先一种
确定的 GN+有限 Armijo 程序，保留失败，比同时比较多个调参算法更可审计。

## 8. 公平预算与原块坐标的比较条件

任何后续比较从同一原 K20 B/A/C、同一 TRAIN/尺度/λ/mesh 出发，
8 个配置全保留。普通模型执行与 H 完全相同的算法和停止/接纳规则。
原 328 次 block solves 和全部上游搜索、未知成本继续累计。

最小有限比较可以考虑每配置一个 GN 方向、最多 6 个预定缩步 trial，
与同起点的 3 个 B→QR→A 周期对照；这只是候选协议形状，未授权执行。
每个 trial 是一项新的 994×26/4-RHS 真实拟合，任何拒绝同样记 2048
标签 RHS 位置及原独立残差/目标核验。BCD 的 B-fit 是 3976×92，
A-fit 是 994×26/4-RHS；两者“6 fits”不等于相同 FLOPs/墙钟。

因此不能只凭拟合次数声称相同总预算。方案必须同时冻结并报告：
标签暴露上限、全部 design/derivative/QR/SVD/方向 solve、每次失败 trial、
持久化及实测外层/CPU 成本。若要求严格同 compute envelope，应在运行前
给出共同可审计的算术预算及原子步骤预留规则；不能在看到结果后补账或
为耗尽配额做无意义工作。否则只报告改善–实耗 Pareto 比较，不能叫同预算净胜。

若只读窄界已经回答数值问题、但共享 rank3 并无任务依据，仍应保留
“该结构约束可能没有必要”的替代解释。所有新优化仍仅 TRAIN 证据；
新 future 必须另冻结并与算子选择分开，更不等于结构发育 D、自动后代 E 或 RSI。
