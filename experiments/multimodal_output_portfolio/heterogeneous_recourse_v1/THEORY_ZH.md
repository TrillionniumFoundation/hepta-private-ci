# 异质四过程、任意正八事件law：从20D到严格凹4D

状态：解析与SOURCE_ONLY设计；0 solver/reference/model/H入口。原80-case程序、菜单和容差全部不变。

## 1. 对象与必要信息前提

固定原归一化carry集合
P={q=(x,y₁,…,y₄)≥0: 1ᵀx+1ᵀy_j≤1}。
每过程α_i∈(0,log2)，非负有限单位价格d_i；令A_i=1−e^(−α_i)，g_i(s)=(1−e^(−α_i s))/A_i。保持原one-hot terminal：

$$
G_j(w)=-\sum_{i=1}^4(g_i(w_i)-{\bf1}_{i=j})^2.
$$

允许任意p_Dj>0、p_Lj>0、Σ_j(p_Dj+p_Lj)=1，不要求deadline与target独立。j必须在late行决策前确实公开；若j只是私有标签，四行可各自选动作的策略类就不合法。以下不是任意真实多输出损失的支配性声明：若同一行多个目标同时非零，不能据此删除非j服务。

沿用t>0、ρ>η≥0、γ≥0，a=1+tρ、b=tη、H(v)=av+b logcosh(v)、ψ=H⁻¹。定义

$$
D_j=G_j(x),\quad L_j=\psi(G_j(x+y_j)-d^\top y_j),\quad z=(D,L),
$$
$$
F(z)=p^\top z-t\gamma\left(\sqrt{1+\operatorname{Var}_p(z)/t}-1\right),
\qquad V(q)=\psi(F(z)-d^\top x).
$$

这是同一完整八事件/七维创新目标。不能把非均匀p偷偷放入仍使用均匀target的旧PolicyBatch，也不能沿用旧Hadamard坐标而忽略实际协方差。

假定每个事件的严格单调余量

$$
m_e=1-\gamma\sqrt{t(1-p_e)/p_e}>0. \tag{1}
$$

则F_e≥p_e m_e>0、∇²F≼0。所有净terminal和层级值≤0，因此ψ'≥1/a、ψ''≤0。

## 2. 每个late行唯一只服务target

固定x，S=Σ_i x_i、R=1−S≥0。根F和两层ψ严格递增，因此可以同时逐行最大化各自late输入；law的相关性不妨碍这一点。

对i≠j，late输入关于y_ji的偏导为

$$
-2g_i(x_i+y_{ji})g_i'(x_i+y_{ji})-d_i\le0.
$$

任何正的非target服务都严格恶化该项：即使d_i=x_i=0，y_ji>0也严格增加平方损失。减少它同时释放carry预算，故唯一行最优有y_ji=0（i≠j）。这依赖非负服务和可留置未用预算的“≤”约束；被迫花完预算或允许负服务时不能照搬。

令v_j=y_jj。它唯一最大化

$$
-(g_j(x_j+v_j)-1)^2-d_jv_j-\sum_{i\ne j}g_i(x_i)^2,\qquad0\le v_j\le R.
$$

定义严格递减边际M_i(s)=2(1−g_i(s))g_i'(s)，M_i(0)=2α_i/A_i，M_i(1)=0。四个独立、与x无关的阈值为

$$
s_i=
\begin{cases}
1,&d_i=0,\\
0,&d_i\ge M_i(0),\\
-\alpha_i^{-1}\log\left[
\frac{e^{-\alpha_i}+\sqrt{e^{-2\alpha_i}+2d_iA_i^2/\alpha_i}}2
\right],&0<d_i<M_i(0).
\end{cases} \tag{2}
$$

于是

$$
\boxed{v_j(x)=\min\{R,\max(0,s_j-x_j)\}.} \tag{3}
$$

数值实现应复用已修小α下溢的原target_threshold有理化形式，不直接按(2)计算A_i²。每个结果绑定自身(α_i,d_i)。现在d_i≥M_i(0)是异质profile的合法无late分支，不再仅为旧同质Profile外的helper测试。

## 3. Carry-active偏导与接缝

写T_j(x)=G_j(x+v_j(x)e_j)−d_jv_j(x)，β_i(x_i)=−2g_i(x_i)g_i'(x_i)，c_j=x_j+R=1−Σ_{i≠j}x_i。

| 区域 | 条件 | v_j | ∇v_j（严格区内） |
|---|---|---|---|
| N：无late | s_j<x_j | 0 | 0 |
| I：内部target | x_j<s_j<c_j | s_j−x_j | −e_j |
| C：carry绑定 | c_j<s_j | R | −1 |

令λ_j(x)=[M_j(c_j)−d_j]_+。直接求导得：

| 区域 | ∂T_j/∂x_j | ∂T_j/∂x_i，i≠j |
|---|---|---|
| N | M_j(x_j) | β_i(x_i) |
| I | d_j | β_i(x_i) |
| C | d_j | β_i(x_i)+d_j−M_j(c_j) |

C区中增加任意early份额都会缩小该行carry；非target early偏导的补偿价格是d_j，不是d_i。target最终份额c_j独立于x_j，所以own偏导为d_j。

统一的连续相对梯度是

$$
\boxed{\partial_jT_j=\min(M_j(x_j),d_j),\qquad
\partial_iT_j=\beta_i(x_i)-\lambda_j\ (i\ne j).} \tag{4}
$$

N/I边界有M_j(x_j)=d_j；I/C边界有M_j(c_j)=d_j，两侧梯度吻合。v_j通常不可微，但T_j具有连续梯度，不能把服务份额的分支切换误判为价值梯度跳变。

R=0时v_j=0，上下界同时活动，不能任挑dual multiplier当作环境梯度。式(4)取闭域内部连续极限，对所有可行方向给出正确一阶导数。s_j=x_j=c_j时λ_j=0且边际相等；d_j≥M_j(0)与d_j=0端点按(2)处理。不在负carry域求值，也不宣称接缝具有普通连续Hessian。

## 4. 严格凹的4D early问题

令Y*(x)每行仅含(3)的target份额，U(x)=V(x,Y*(x))，定义域Δ={x≥0: Σx≤1}。每个T_j是联合凹问题在仿射carry集合上的partial maximum，故在Δ上凹；ψ递增凹使L_j*(x)=ψ(T_j(x))凹。结合F和root ψ，U也凹。

设

$$
k_i=2\left(\frac{\alpha_i}{1-e^{-\alpha_i}}\right)^2
e^{-\alpha_i}(2e^{-\alpha_i}-1)>0,\qquad k_{\min}=\min_i k_i,
$$
$$
A=\sum_{j=1}^4p_{Dj}m_{Dj}>0.
$$

每个deadline行对x有共同k_min强凹下界。其Jensen增量经F至少乘A，经root ψ至少乘1/a；late只增加凹性。因此全Δ上，包括活动集接缝，

$$
\boxed{\mu_E=k_{\min}A/a>0} \tag{5}
$$

是U的强凹下界。这个Jensen证明不需要接缝有Hessian。U有唯一early最优x*，(3)恢复唯一全策略。一般不能令x₁=⋯=x₄，也不能用一个标量u优化全部early份额。

## 5. 精确完整Γ与simplex Γ相等

以下g=(g_x,g_y)专指原完整20D目标在q=(x,Y*(x))的梯度，不是未加权terminal边际。设

$$
w_e=\frac{F_e(z)}{H'(U)},\qquad
c_j^w=\frac{w_{Lj}}{H'(L_j^*)}>0.
$$

完整late梯度为

$$
g_{y_{ji}}=c_j^w\left[2g_i'(x_i+y_{ji})
({\bf1}_{i=j}-g_i(x_i+y_{ji}))-d_i\right].
$$

完整early梯度同时为

$
g_{x_i}=\sum_j w_{Dj}\,2g_i'(x_i)({\bf1}_{i=j}-g_i(x_i))
+\sum_j c_j^w\,2g_i'(x_i+y_{ji})({\bf1}_{i=j}-g_i(x_i+y_{ji}))
-\frac{d_i}{H'(U)}.
$

非target late分量≤0；target分量的正部是c_j^w λ_j。定义

$$
\Lambda=\sum_j\max(0,g_{y_{jj}})
       =\sum_j c_j^w\lambda_j.
$$

Envelope对carry的贡献在所有early坐标上相同，故

$$
\boxed{\nabla U(x)=g_x-\Lambda\mathbf1.} \tag{6}
$$

不能用Σλ_j代替Λ：root、late H及实际law的权重必须全部保留。

原20D多面体support为max(max_i g_xi, Σ_j max(0,max_i g_yji))。late行最优性还给Σ_j g_yjj v_j=RΛ；所以

$$
\begin{aligned}
\Gamma_{\rm full}
&=\max(\max_i g_{xi},\Lambda)-g_x^\top x-R\Lambda\\
&=\max(0,\max_i \nabla_iU)-\nabla U^\top x
=\boxed{\Gamma_\Delta(x)}. \tag{7}
\end{aligned}
$$

这包括R=0和所有价格端点。它不是只测一个对称方向的残差，而是严格等于原20D完整FW gap。

F64阈值/根若只有近似stationarity，(7)不能未经误差项当成数值恒等式。实现应独立保存原20D梯度与原support得到的gap、4D gap、late stationarity/complementarity及二者差值；不得把差值强行置0。

## 6. 非均匀law下的全20D强凹下界

在任意q∈P（不仅是canonical late策略），令

$$
A=\sum_jp_{Dj}m_{Dj},\qquad B_j=p_{Lj}m_{Lj}/a>0.
$$

与同质稿相同的链式法则、但保留每个过程曲率及每个事件权重，得到

$$
-D^2V(q)[h,h]\ge\frac1a\sum_{i=1}^4 k_i
\left[A u_i^2+\sum_{j=1}^4 B_j(u_i+v_{ji})^2\right]. \tag{8}
$$

每个coordinate对应的5×5 arrowhead矩阵为

$$
M=\begin{pmatrix}A+\sum_jB_j&B^\top\\B&\operatorname{diag}(B_j)\end{pmatrix},
\quad
M^{-1}=\begin{pmatrix}
1/A&-\mathbf1^\top/A\\
-\mathbf1/A&\operatorname{diag}(1/B_j)+\mathbf1\mathbf1^\top/A
\end{pmatrix}.
$$

所以λ_min(M)≥1/trace(M⁻¹)，给出无需求五次方程的显式正下界

$$
\boxed{\mu_F=
\frac{k_{\min}}{a\left(5/A+\sum_{j=1}^4 1/B_j\right)}>0.} \tag{9}
$$

也可令B_min=min_j B_j，以矩阵下界比较使用
(k_min/a)·2AB_min/[A+5B_min+sqrt((A+5B_min)²−4AB_min)]；
这是对20D矩阵的保守比较，不是令四个控制相等。

因此精确可行策略及完整精确Γ满足

$$
\|q-q^*\|\le\sqrt{\Gamma_{\rm full}(q)/\mu_F},\quad
0\le V(q^*)-V(q)\le\Gamma_{\rm full}(q).
$$

对canonical late策略，另由(5)(7)得到

$$
\|x-x^*\|\le\sqrt{\Gamma_\Delta(x)/\mu_E}.
$$

这些是逐profile的正常数。允许α_i→log2、极小事件质量或风险余量趋0时，不给无条件统一正μ。误差预算和严格可行性要求沿用前稿：observed F64 Γ不是实数证书，不能用容差feasible冒充精确可行。

旧price mixed bound中的||Q||≤1/4也不能直接搬到任意p：这里可用||Q||≤max_e p_e。若要进一步做异质price/law/clock参数envelope，需要重算对应mixed bounds并保留全部直接参数项。

## 7. 方法边界与复用

此推广允许α_i、价格及deadline/target联合law全部异质，确实将原20D目标等价归约为严格凹4D；但保留one-hot目标、非负服务、可闲置carry、late target公开及同一driver。这些条件不能被“真实多输出”字样替代，更不能据此剪掉真实任务必须完成的四模态输出。

可原字复用：
- adopted scalar_control.py 的稳定target_threshold和通用H根/斜率数学helper；
- main31d policy_residual.py 的完整20D support与feasible集合逻辑。

不可原样复用：
- scalar_control.solve的对称u策略及右端必负规则；
- PolicyBatch的同α、同price、均匀target law构造；
- 旧innovation坐标在新law下未经协方差核验的投影。

初始同行只做了纯符号窄核，确认(4)、carry的own=d_j、完整加权Λ以及(7)。未读取本完整稿、未运行数值，也未声称审完(8)(9)或solver设计。新源设计单列；原80-case和已经派发的唯一资格入口没有改动。
