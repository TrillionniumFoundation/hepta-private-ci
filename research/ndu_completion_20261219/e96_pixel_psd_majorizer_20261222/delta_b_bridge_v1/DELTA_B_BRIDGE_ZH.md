# 固定像素理想图的 δ / B 严格误差桥

## 1. 状态、目标和三个不同对象

本稿是新证明和验证接口，不修改 PSD_MAJORANT、sharp-quarter、原 T 输出或已冻结 ray 28 件。没有执行新 exp/log、模型、AD、LP、H、候选 import/AST 或 Git ref；保存仅使用不可变 Git blob。三 seed、512 IDs、96 坐标 d64/u32、r=1/16、η=5、ε=1/512、原八槽与所有历史失败不变。实际 δ、B、梯度区间、机器认证和新端点结果仍为 null。

固定一个 seed 和输入 x。以下对象不可混称：

- \(\widehat a_x\)：已保存 E96 gradients[x,2,:] 的96个有限 F64 字，按精确实数读取；原 batched、floating-normalized 参考图的返回值。
- \(\Phi_x(s)\)：原 PSD_MAJORANT 式(2)–(3)的固定物理 context 理想实函数。固定 F64 参数/context/skip 按其精确实数解释，非线性取数学 tanh/sigmoid。
- \(P_x^{\rm mach}(s)\)：实际完整 q+ 物理 forward 和保存 F64 scorer 的像素期望。s 是最终 proposed−original 的精确96维差。

本稿证明区间算法可以独立包围 \(a_x=\nabla\Phi_x(0)\)，因此不需要先证明 Torch AD 正确才能认证 \(\delta_x\)。它没有证明实际 Torch affine/tanh/sigmoid 正确舍入；该问题仍属于 B。若改变输入、信息、任意参数角色、权重 W/V、执行 epoch 或已认证的固定上游，必须重新建立来源与适用域。

## 2. 原始依赖图与十个理想 context 的合并

全读依据为固定 model.py、row_ops.py、endpoint_row.py、endpoint_metrics.py、exact_law.py、endpoint_law.py、row_metrics.py、reference_graph.py、pixel_row.py、两个原证明；精确身份见 SOURCE_BINDINGS。该图有 image_refiner = linear.2(tanh(linear.0(context)))，最终图像是 sigmoid(il+refiner)。I/TI 每条路径只作一次 I。T 不改 h/image/image_logits；第二次 I 不合法。

完整320叶的原整数计数与 I/IT 同图像门给出固定非负 \(\kappa_{I,j},\kappa_{TI,ij}\)，总和 \(M_x\le1\)。I 后可变 actor2/pit 的分流在像素期望中精确消去；不将此消去用于 quality、MAC 或 root。

在原 context 顺序 h16/one_hot10/image64 下，
\[
 c_{I,j}=(h,e_j,image_0),\qquad c_{TI,ij}=(h,e_j,image_0).
 \tag{B1}
\]
这来自 T 的状态更新规则；最小数据验证还应逐字检查 feature_0 的前90列、feature_1 的前90列和相应 h/image0。不得只从相同 token 标签猜测相同 context。若实际保存字段不满足这些门，十 context 快路拒绝，不用缺失字段填补。

令 \(\beta_j=\kappa_{I,j}+\sum_i\kappa_{TI,ij}\)。同一理想图可精确写为十项 context 之和。实际110个返回图像仍各自保留；本合并不声称 rowwise、batched、不同调用顺序的浮点输出逐字相同。合并的仅是以相同精确输入定义的数学函数。

写 \(w_\ell=(1+3t_\ell)/\Omega,\ \Omega=\sum_\ell(1+3t_\ell)>0\)，\(t\in[0,1]^{64}\)，则
\[
 z_{jk}=v_{0k}+(Vc_j)_k,\quad h_{jk}=\tanh z_{jk},\quad
 v_{j\ell}=\ell_\ell+d_{0\ell}+\sum_kW_{\ell k}h_{jk},\quad
 y_{j\ell}=\sigma(v_{j\ell}),
\]
\[
 \Phi_x(s)=\sum_{j=0}^9\beta_j\sum_{\ell=0}^{63}
 w_\ell\left[\sigma\!\left(\ell_\ell+d_{0\ell}+s_{d,\ell}
       +\sum_kW_{\ell k}\tanh(z_{jk}+s_{u,k})\right)-t_\ell\right]^2 .
 \tag{B2}
\]
STOP/T 的固定项未写进 Φ，但在实际与理想的增量中均精确抵消。其抵消依赖原同图像/同 scorer/完整叶门。

## 3. 不依赖 AD 正确性的理想梯度证书

定义 \(f_t(v)=(\sigma(v)-t)^2,\ F_{j\ell}=2(y_{j\ell}-t_\ell)y_{j\ell}(1-y_{j\ell})\)。由有限和的链式法则，
\[
 a_{d,\ell}=\sum_j\beta_jw_\ell F_{j\ell},\qquad
 a_{u,k}=\sum_j\beta_j(1-h_{jk}^2)\sum_\ell w_\ell W_{\ell k}F_{j\ell}.
 \tag{B3}
\]
W、V、skip、β 均固定；没有权重导数或可变概率导数遗漏。若这些固定前提不能建立，B3 不能继续使用。

设认证区间 \(A_{x,c}=[L_{x,c},U_{x,c}]\) 包含 B3 的每个精确分量。直接比较已保存 \(\widehat a\) 得到
\[
 \delta_x=\sum_c\max(|L_{x,c}-\widehat a_{x,c}|,
                         |U_{x,c}-\widehat a_{x,c}|),
 \qquad \|a_x-\widehat a_x\|_1\le\delta_x.                 \tag{B4}
\]
证明只是逐分量包含和求和。即使 \(\widehat a\) 由有误的 AD、不同参考归一化或不同批形产生，B4 仍成立；差距会如实进入 δ，不能被命名为唯一 AD 误差。

对一个已确定的实际字位移 s，更紧的有符号支持为
\[
 E_x(s)=
 \sum_{s_c\ge0}(U_{x,c}-\widehat a_{x,c})s_c+
 \sum_{s_c<0}(L_{x,c}-\widehat a_{x,c})s_c .
 \tag{B5}
\]
于是 \((a_x-\widehat a_x)\cdot s\le E_x(s)\le\delta_x\|s\|_\infty\)。E 可以为负；无需将其强制截成正数。每个分量按 s 的符号取正确端点即得证明。它只替换新增像素证书中的误差上包，不改变原2048行或 uniform-root 目标。

若只需固定 z0 的方向证书，可直接区间计算
\[
 a_x\cdot z_0=\sum_{j\ell}\beta_jw_\ell F_{j\ell}
 \left[z_{0,d,\ell}+\sum_k W_{\ell k}(1-h_{jk}^2)z_{0,u,k}\right] ,
 \tag{B6}
\]
避免先用96项绝对误差丢掉方向信息。随后仍从最终实际 s 复核，不能假定 RN 后 s 与 z0 精确共线。

原 sharp-quarter 还给无新非线性计算的粗界
\[
 \|a_x\|_1\le {8\over27}\sum_\ell b_{x\ell}
                  (1+\sum_k|W_{\ell k}|)
 ={64\over135}\sum_\ell (T_x^{old})_{d_\ell d_\ell},
 \quad b_{x\ell}=M_xw_\ell .                             \tag{B7}
\]
旧保存 T 是向上对角，代入其上端仍有效。但用
\(\delta\le\|\widehat a\|_1+\)B7 通常会消掉一阶下降；这是保守界退化，不是任务不可行证据。

## 4. 现有认证区间库能闭合什么

已全文核固定 interval_math.py 7826 B / d676ccf4…fa017d：它是160位整数区间，所有四则向外；exp 只接受 \([-32,32]\)，48项 Taylor、显式余项、10次平方；不调用宿主 exp/log 供给边界。其 log/CE 不用于本桥。不能直接把任意模型 logit 传入该 exp。

本包小适配固定 \(G=2^{160}, A=160\)。对一个有界实区间 X：

1. 若 \(X\le-A\)，用 \(\sigma(X)\subset[0,1/G]\)；若 \(X\ge A\)，用 \([1-1/G,1]\)。
2. 其余把端点裁到 \([-A,A]\)，对 \(E=\exp(-X/8)\) 使用原 exp，再向外平方三次，得到 \(\exp(-X)\) 的包含区间。
3. 用 \(1/(1+E)\)，分母下端至少1。对原 X 越出裁剪域的左/右端分别将输出端点扩到0/1。
4. \(\tanh X=2\sigma(2X)-1\)，并与 \([-1,1]\) 相交。

尾界来自 \(e>2\)，故 \(e^{-160}<2^{-160}\)；不调用 log2，不假定 libm。裁剪使用单调性而非把原参数截断成另一个模型。区间 X 跨两个尾部时 \([0,1]\) 是正确但可能无用的包含。

原 exp 的48项尾界在 \(|y|\le1/32\) 下成立：Taylor余项绝对值不超过 \(2/(32^{49}49!)\)。我们的缩放参数在 \([-20,20]\)，严格落在旧域内；其内部 over(1024) 的区间也仍落在 \([-1/32,1/32]\)。后续平方的输入非负，所以保留包含。区间除法要求的正分母真实成立。

所有中间值有限有界。一个保守证明是：内部级数项绝对值至多 \((1/32)^j+2/G\)，总和含尾项小于9/8。取上包 \((3/2)^{2^k}-1/8\)，每次平方及最多一个网格向上误差仍在此上包内。13次平方后小于 \((3/2)^{8192}<2^{6144}\)，存储整数小于6305位，最大平方临时整数小于12610位；16384位足够。这个解析界不冒充每次已执行的整数检查。

B3 的其余操作只需精确字解码、dyadic仿射、区间乘加和正权重。target是f32，160格可精确表示它；W/V/context 的F64可以更细，必须向外转换，不能静默截到160格。大权重会放大区间宽度，证书可变得未决；精度固定不保证 δ 很小。首次源计算、预算和失败都必须另计。

## 5. 同权重聚合及避免异分母增长

每个 x 的 B3 梯度先向外保存为96个160格区间，或 B6 一个方向区间；不把512个不同 Ω 的 Fraction 一次连乘累加。对 \(v_i=(511/512)u+(1/512)e_i\)，
\[
 A^{(i)}={511\sum_x A_x+512A_i\over512^2},
 \quad \delta^{(i)}=v_i\cdot\delta,\quad E^{(i)}(s)=v_i\cdot E_x(s).
 \tag{B8}
\]
各端点使用相同权重并再次向外投影。T、参考行、δ/B、ID 和 target 必须同 i；不能把分别最有利的顶点拼接。B5 若先逐行计算再聚合，保留其有符号性；B4 是另一个非负范数上包。

原 saved_error_math.hard_support 对512个精确 dyadic 值求
\((511\sum d+512\max d)/512^2\)，可以消费明确的上包向量，给真实支持的上界。此时结果名应写 upper-bound certificate，不能改成原 actual_delta。其 robust 的 root 分支只接受原同权重正 moment 区间，不消费像素梯度；它不证明 Torch 的数值误差。

## 6. B 的精确含义与不可能仅靠历史观察闭合的部分

定义残差 \(e_x(s)=P_x^{mach}(s)-\Phi_x(s)-C_x\)，其中 C_x 是任意固定常数。其增量恒等式为
\[
 \Delta P_x^{mach}(s)=\Phi_x(s)-\Phi_x(0)+e_x(s)-e_x(0). \tag{B9}
\]
把 C 设为校准基线不改变右边残差增量；不会自动使 B(s)=o(\|s\|)。实际 no-update 的差为0，但这不提供邻近不同参数字的误差斜率。

**有限观察反例。** 给定任意有限已核端点集合，两个有界、确定的黑盒数值函数可在该集合相同，而在一个未查询参数字上分别返回0和1。仅这些观察和“返回在[0,1]”不能给未来点小误差界。代码/库 SHA 识别被固定的程序，却不是该程序的正确舍入定理。本反例不声称实际 Torch 有此错误，只否定从有限观测外推全段精度的推理。

因此存在三种不同闭合范围：

- **仅范围的先验界**：两端实际可变像素项和 Φ 都在 \([0,M_x]\)，故 \(B_x\le2M_x\)。它可验证却通常太松，不能把迫使零步当方法成功。
- **已返回点的认证**：利用该点的完整返回字和独立理想区间，包围 \(e_x(s)-e_x(0)\)。不需要 Torch/libm正确舍入，但它是点证书，不能迁移至未运行槽。
- **未来输入域的机器合同**：证明选定内核在全部相关仿射/非线性输入域的误差包络，或让后继每个实际输出通过独立包络检查。未给这项证据时，未来 B 仍 unknown。

固定8个已形成参数字可以逐个验证，不需要连续全段机器平滑性；理想 T 的全段性质仍用于 Taylor。只有被实际检查的字属于这个有限结论。

## 7. 可执行的点证书与机器预算接口

设独立认证 \(\Phi_x(0)\in[F_{0L},F_{0U}]\)、\(\Phi_x(s)\in[F_{1L},F_{1U}]\)。实际 complete parent 已给精确 \(\Delta P_x^{mach}\)。则
\[
 e_x(s)-e_x(0)\in
 [\Delta P_x^{mach}-F_{1U}+F_{0L},
  \Delta P_x^{mach}-F_{1L}+F_{0U}].                     \tag{B10}
\]
此为可从保存字重新计算的最窄简单独立端点区间；两端相关性可以另行收紧，但不能无证删掉宽度。B10 完全不需要猜测库误差符号。它包含实际 scorer 和图像计算误差，不能把整个量命名为 AD 错误。

若要分项，原像素分解的 exact image loss \(E_x^r\)、Rscore 与此处 Φ 一起给
\(e(s)-e(0)=Rscore+[E_x^1-\Phi_x(s)]-[E_x^0-\Phi_x(0)]\)。
可分别保留各区间；不能从一个 X 或 Rscore 唯一识别 affine/tanh/sigmoid/AD/曲率。

对未来实际点，可事前分配输出与 scorer 的误差预算，随后逐点验证。若理想图像 Y* 的区间为[L,U]、机器图像返回 yhat，满足
\(\max(|yhat-L|,|yhat-U|)\le\epsilon\)，则 \(|yhat-Y^*|\le\epsilon\)；该充分检查可能因区间宽而未决。不要用“yhat在[L,U]内”声称 yhat 精确等于 Y*。

对 \(yhat,Y^*,t\in[0,1]\)，平方误差的差至多 \(2|yhat-Y^*|\)。若机器 scorer 与保存图像的精确加权平方差分别被 ζ 包含，则
\[
 B_x(s)\le\sum_b\kappa_b\left[
 2\sum_\ell w_\ell(\epsilon_{b\ell}(s)+\epsilon_{b\ell}(0))
 +\zeta_b(s)+\zeta_b(0)\right].                         \tag{B11}
\]
所有110个机器图像分别核；理想函数可用十 context。ζ 可以在返回字上以精确算术直接求值，不需要 NumPy正确舍入假设。B11 是足够而非必要；可用 B10 的有符号值更紧地事后归因。

不得循环认证：用已知 \(\Delta P^{mach}\) 构造 B10 后再称“事前预测了该点可行”是错误的。B10 用于分离误差/验证未来计划的误差预算；真正未运行点要靠上述独立机器合同或后继实际验证。全部新增认证 exp、整数/区间计算与读取都要收费。

## 8. 像素可行定理及非零步窗口

对每个固定 ε 顶点，令 \(T_i\) 为已认证 sharp 对角上包，且 B9 的残差增量有单侧上界 B_i(s)。由 sharp Taylor、B5 和同权重聚合，
\[
 \Delta P_i^{mach}(s)\le
 \widehat a_i\cdot s+E_i(s)+\tfrac12s^\top T_i s+B_i(s). \tag{B12}
\]
用 δ_i||s||∞ 代 E_i 仍成立。每行右端≤0是像素门的充分条件。它不自动证明 root/quality/MAC、来源、字格、Armijo或总九门。

为说明真正非零步而非“不断缩小必成功”，考虑暂不含写值误差的 \(s=\tau z,\ \|z\|_\infty\le1\)。若
\(\widehat a_i z=-m_i,\ B_i(\tau z)\le b_{0i}+b_{1i}\tau+b_{2i}\tau^2/2\)，所有 b 非负，定义
\(c_i=m_i-\delta_i\|z\|_\infty-b_{1i}\)，
\(Q_i=z^\top T_i z+b_{2i}\ge0\)。
充分式为 \(b_{0i}-c_i\tau+Q_i\tau^2/2\le0\)。

若 \(Q_i>0,c_i>0,c_i^2\ge2Q_ib_{0i}\)，其完整非负可行区间是
\[
 \tau\in[\tau_{i,-},\tau_{i,+}],\quad
 \tau_{i,\pm}={c_i\pm\sqrt{c_i^2-2Q_ib_{0i}}\over Q_i}. \tag{B13}
\]
若 \(Q_i=0,c_i>0\)，则 \(\tau\ge b_{0i}/c_i\)。若 \(c_i\le0\)，所有非负项仅在退化 \(b_{0i}=Q_i=c_i=0\) 时允许任意正 τ；否则没有正 τ 可由这个式认证。判别式负亦只有“此界未证”，不是实际不可行证明。需要验算时可以完全用有理交叉乘法核候选 τ 的二次式，不必数值求平方根。

当所有 b0=0、所有非平坦行 c>0，有限个行存在一个连续正小步窗口。若 b0>0，则可能有严格正的下界 \(\tau_-\)：继续缩小会离开认证窗口。所有行窗口与固定 \(\tau=r\alpha2^{-k}\) 的交集可能为空；八槽不保证覆盖任何连续窗口。活动硬行 m=0、Q>0 且所有误差上包非负时，该 ray 仍只有零步。四分之一曲率不能解除这个结构阻断。

实际 s 必须从原字相减后重算 B12。若只做事前写值包络 \(s=\tau z+e,\ \|e\|_\infty\le\rho\)，则还需
\[
 s^\top T_i s\le\tau^2 z^\top T_i z+
 2\tau\rho\sum_c T_{i,cc}|z_c|+\rho^2\sum_cT_{i,cc}.
\]
线性误差亦需 \(\|\widehat a_i\|_1\rho\)；δ使用实际范数上包。已有实际 s 的点积/二次复核后，不重复扣同一写值误差。不同字即使非常接近也不能继承未认证的机器 B。

一个纯手算非退化例：单输出、t=0、baseline logit0、z=-1，理想 a=1/4，Tsharp=5/32，δ=0。若另有已认证 B≤2^-20，则在最小原槽 τ=1/2048，充分式为
\(-1/8192+5/(64·2048^2)+2^{-20}=-32507/268435456<0\)；
在[1/2048,1/16]上该二次式严格递减，所以八槽均为负。这里 B 是例子的前提，不是本次 Torch 的实测值。相反粗三角 δ=1/2 会使此好方向也未决，说明有符号/认证梯度的价值。

## 9. 本轮已闭合与仍缺的证据

已闭合的是 B1–B13 的条件证明、原函数依赖范围、认证 sigmoid/tanh 的有界复用算法、160格聚合的方向及非零/退化情形。没有把 sharp quarter 改写成参数 Hessian，也未把“所有区间返回”当实际九门成功。

仍需新的有界实际工作：从完整原数组/模型读取 V/v0/W/d0/context/target，执行解析区间梯度；对需要的既存或新端点执行理想点包围；或者给完整实际内核域的误差证明。缺 source/H/ID、读失败、输入越帽、exp/位数/时间超限和宽区间都应保留 incomplete/unresolved，而不是填零。

现有 interval_math 证明理想实函数；saved_error_math 证明保存量的有理聚合。二者加起来仍不是 Torch全前向正确舍入证明。后继应先产生可审的数值界，再判断它是否足以覆盖相应参考裕量；不能预填本次真实 δ/B 或宣称新的非零候选已可行。
