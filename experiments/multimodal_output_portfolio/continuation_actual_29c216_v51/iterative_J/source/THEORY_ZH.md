# 固定外部目标下的共享 W 两次端点更新

## 1. 外部定义不训练

固定两行、四模式的塔输出H与mask，唯一参数为共享末层W：

\[
q_{im}(W)=\frac{\sum_t M_{imt}WH_{imt}}{\sum_t M_{imt}},\qquad
e_{im}(W)=q_{im}(W)/\|q_{im}(W)\|.
\]

实际沿原Linear/pool次序，norm须大于`1e-12`，F32 unit词精确提升成NDU的F64输入。以下微分是相应光滑实数表达式的条件链式说明，不是量化/IEEE导数证明；新Torch单次八输出VJP、seed舍入及原词均保全。

原`natural400_media.exact_reward`给四个硬Fraction，joint外部效用固定为

\[
u=\tfrac12\left(\tfrac14\sum_m q_m+\min_mq_m\right).
\]

没有可训练reward head。eta固定4。J沿原action/context **raw-log** CE；四H沿原event/action/context **normalized** gross CE，不含现金费。不将它们改名成同一标量。

费用固定`mm4_fees`的exact PRICE=1/2000与原位置：Stop扣static15；paid child进入C0前扣terminal；current在inverse外扣；dynamic_root在action payoff扣；critic在行action CE后扣，context再按原源码合成。这是规范tariff，非CPU/墙时/I/O计费，也没有新的部署抽样器。

偏好映射的WEIGHT、BIAS、BASE、SCALE词固定：

\[
(\rho,\kappa,A)_j=b_j+s_j\sigma(\sum_{r=1}^8 f_rw_{rj}+a_j).
\]

原BASE=(.05,.02,.10)，SCALE=(.075,.0425,.15)；三个范围分别[.05,.125]、[.02,.0625]、[.10,.25]，完整实际词以frozen driver为准。f是当前根状态八维边界特征。“映射参数固定”不等于每个节点的系数值固定。W改变状态后系数必须重算，链式导数也须保留一次。

## 2. 条件伴随的切口

令G(W,U)为完整状态/控制/NDU图，U为18叶×五列hard表。实际目标为

\[
J_{\rm impl}(W)=G_{J,\rm impl}(W,U_{\rm impl}(W)).
\]

W_k实际新图得到U_k后，计算的是

\[
g_k^{\rm cond}=\partial_WG_J(W,U_k)|_{W_k}.
\]

它包含W→embedding→input/initial→state→critic/event/ψ/C0通路，未包含codec/reward随W变化项。若相应实数全导数存在，形式是

\[
dJ=\partial_WG_J\,dW+\sum_{i,\ell,c}\partial_{U_{i\ell c}}G_J\,dU_{i\ell c}.
\]

本包不声称第二项为零，也不以两个端点payoff相同推邻域常数。完整新硬端点检验覆盖条件伴随不能证明的变化。训练W可能改变控制、生成内容或风险评估，各项均须据实际原件解释。

原implicit C0为

\[
(1+\rho)y+\kappa y^3=\mu-A\tanh^2z,\quad D=1+\rho+3\kappa y^2.
\]

固定h=1时

\[
dy=\frac{d\mu-2A\tanh z\operatorname{sech}^2z\,dz-y\,d\rho-y^3d\kappa-\tanh^2z\,dA}{D}.
\]

这里使用的是单调三次方程在其正导数域内的隐函数关系；不把原64次二分程序说成可微，也不据该关系声称其有限词解与实数根或导数逐字相等。实际候选仍按原native返回和完整新硬端点验收。

原`modal_native_adapter.pullback`已将后三项经固定sigmoid/affine、readout边界和2/SPAN变成full_state。`gc_reverse._row_scalar`只加一次state bar；coefficient_bars_diagnostic仅诊断，不再次累加。root readout、initial、input的真实VJP随后汇总到embedding。既不删除ψ链，也不重复加入W。

旧两行R求和与新八输出单次Torch VJP在实数链式上同属共享W累加，但F32求和次序可不同。本包明确新数值profile，不声称逐字等于旧两R之和。两上下文权重已由GC context CE传回，Torch层不再除二。

## 3. 固定候选及实际词过滤

原`word_direction.proxy_column`把完整J bar投影为dyadic20整数proxy p。唯一候选为

\[
\widehat W_k=\operatorname{RN}_{32}\bigl(W_k+\tfrac1{16}p/2^{20}\bigr).
\]

再以原F64 bar词、实际F32位移，完整393216项精确整数点积检查

\[
\langle g_k^{\rm word},\widehat W_k-W_k\rangle>0.
\]

固定分母2^(1074+149)，每4096项保存局部/累计分子。此词斜率不是硬目标方向导数。失败停止，不改变步长、精度或方向，不根据评价再挑候选。

## 4. 有限条件单调性

**命题。** 固定输入、外部utility/费用/ψ映射与算术来源；当前点新执行逐字再现上一个接受owner的五个scalar；候选完整新图及原件闭合成功；仅当新J词对应有理数严格大于当前J才接受。则被选择owner的已验收J序列非下降，每次更新严格上升，更新数至多2。

**证明。** 初值与实际接受W/RESULT绑定。反向前重建当前五词，因此不把另一个环境下的当前标量作旧基准。候选未执行或拒绝时owner不变；成功且严格比较成立时，选择的新J严格增大。下一轮须再现该值后才继续。有限归纳成立。后续normal失败时只保留已经完整关闭、耐久写成的局部选择事实，不自动授权外部采用。证毕。

不需要将条件伴随认证成完整硬梯度或具有统一Hessian界；这是有限实际词端点的选择保证。它不保证找到候选、两轮都接受、严格实数目标上升、四质量改善、泛化或参数全局最优。

若以后要求不用实际端点就预先保证步长，须完整目标有效导数及共同域二阶余量，或离散output cell可证稳定域；那是另一profile。本包既不冒称已具备这些界，也不把缺少先验界误写成不能做有限端点研究。

## 5. 目标规范与推理边界

四H floor是可选额外规范，不是NDU必然要求。本包仅按原J接受，完整披露四H取舍；旧equal-five/Jpriority四H门不改。J上升不单独证明外部偏好校准成功：固定ψ的评估值可随表示变化。所有系数/状态/费用/hard返回保留，不据结果改偏好。

仍离线完整枚举Stop和八paid branches，不把离线全图成本称单条抽样路径成本。懒生成、真实action/event整数采样、停止预算、在线费用与环境law匹配是独立问题；已有sampler/lazy源码不在本包执行。闭合的是固定开发两行的新有限训练步，不是全部动态HJB/FBSDE最优性。
