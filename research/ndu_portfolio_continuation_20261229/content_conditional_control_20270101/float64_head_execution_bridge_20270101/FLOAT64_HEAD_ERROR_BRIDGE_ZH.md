# 从实数dyadic训练步到binary64执行的误差桥

本稿独立于已装配的零点方向资格。不写权重、不调用模型、不改变其冻结源或费用。前项增益属于存储W/b/h、精确PCM及固定profile定义的实数函数；binary64执行能否实现它，还需以下条件。

## 1. α=1不是新候选

α=1即k=0时，参数就是既有η=1000 fullfit CANDIDATE的原字节。它不改变该头已未通过validation采用门的事实，也不要求再次模型回放。只复用匹配的原件身份及已有finite-word准入；新增的是训练目标的严格解释，不能重新包装成一次新训练改善。

检查器的k=0分支只报告恒等映射，不逐word重算，不声称又验过finite域，不请求模型回放。缺少匹配原件身份不能继承旧资格。

## 2. 精确缩放条件

以下定义IEEE binary64编码数学模型，不冒充硬件测量。有限非零word唯一写成
\(x=(-1)^s m2^e\)，m为奇正整数且bitlength≤53。
normal尾数是 \(2^{52}+f\)、指数 \(E-1075\)；subnormal尾数f、指数−1074。去掉尾数末尾2因子即得规范形式。

对 \(0\le k\le1074,\alpha=2^{-k}\)，没有overflow，缩放精确可表示当且仅当

\[
e-k\ge-1074.
\tag{1}
\]

必要性来自每个非零binary64都是 \(2^{-1074}\) 的整数倍，奇m不能再消分母。充分性来自尾数仍≤53bit且缩放不增大值。零可保持正负零word；normal变subnormal不自动失真，例如1缩成 \(2^{-1074}\) 仍精确。

若式(1)失败，真实值落在subnormal网格。令q=2^-1074，
\(r=-1074-(e-k)>0\)，则 \(|\alpha x|=(m/2^r)q\)。
整数商、余数及最近偶数规则给出预测word，包括舍成正负零及舍到最小normal的边界，且

\[
|\operatorname{RN}(\alpha x)-\alpha x|\le q/2.
\tag{2}
\]

源码不执行浮点乘法，只预测这个舍入模型。FTZ/DAZ、舍入模式变化、隐式dtype转换不由此排除；以后实际参数还须与预测payload逐word匹配。可表示的α不保证W/b全部精确缩放。

对预测参数误差，检查器累计
\(E_{\rm param}=\max_j(\sum_k|\Delta W_{jk}|+|\Delta b_j|)\)。
在|h|∞≤1时，这是尚未计affine算术的uniform logit误差界。最近偶数/gradual-underflow模型下 \(E_{\rm param}\le65q/2\)，完全精确缩放时为0。预测payload SHA不是已写NPY的SHA，也不是实际执行证明。

## 3. 参数、hidden、affine和激活分别接桥

记理想参数 \(W_*=\alpha W,b_*=\alpha b\)，实际参数 \(\widehat W,\widehat b\)，
保存hidden为h，回放hidden为\(\widehat h\)。精确分解

\[
\widehat W\widehat h+\widehat b-(W_*h+b_*)
=(\widehat W-W_*)h+(\widehat b-b_*)+\widehat W(\widehat h-h).
\]

故再加实际affine舍入界ε_aff后，单坐标

\[
|\widehat z-z_*|
\le E_{{\rm param},j}
+\|\widehat W_j\|_1\|\widehat h-h\|_\infty+\epsilon_{\rm aff}.
\tag{3}
\]

原上游权重未改不等于新运行hidden已逐位相同；需复用匹配缓存，或在必要的未来回放中校验hidden并保留差异界。本文不为此启动新模型。

若另有证明表明实际内核是所声明的binary64最近偶数dot/bias运算，且无overflow、underflow，则可用经典直接运算界
\(\epsilon_{\rm aff}\le\gamma_N(\sum_k|\widehat W_{jk}\widehat h_k|+|\widehat b_j|)\)，
\(\gamma_N=Nu/(1-Nu),u=2^{-53}\)。
N必须覆盖已证明的乘加传播路径；不能只凭64维shape或Torch版本猜测。对直接64乘64加、允许gradual underflow且每步绝对舍入残差≤q/2的模型，可保守再加 \(128(1+u)^{128}q/2\)，取N=128。FTZ不满足这个绝对残差前提。

另一条可核路线是未来已批准回放保留实际pre-tanh logits，将其与相同参数/hidden words的精确整数dot比较，直接得到该次观察的ε_aff。它是该次数据的证据，不是整个内核误差定理。

tanh是1-Lipschitz。若独立认证实际激活的点误差ε_tanh，则

\[
|\widehat x-\tanh z_*|\le|\widehat z-z_*|+\epsilon_{\tanh}.
\tag{4}
\]

Torch/NumPy/libm版本和输入输出dtype本身不提供ε_tanh的严格上界；普通allclose也不认证数学tanh。

可用独立向外区间参考核查观察点，例如对 \(0\le x\le B\) 截断正系数sinh/cosh级数：
\(S_n=\sum_{j=0}^n x^{2j+1}/(2j+1)!\)，
\(C_n=\sum_{j=0}^n x^{2j}/(2j)!\)。
若
\(r_S=B^2/[(2n+4)(2n+5)]<1\)，
\(r_C=B^2/[(2n+3)(2n+4)]<1\)，
首个遗漏项除以1−r分别包住余项R_S、R_C。因此

\[
S_n/(C_n+R_C)\le\tanh x\le(S_n+R_S)/C_n.
\tag{5}
\]

负x用奇对称，0精确。小slab下可用有理数实现，不需要给Torch的tanh虚构ulp保证。本稿只给此可行参考方案，未实现/执行批量激活认证，也没有为α=1重新生成旧头输出。

## 4. 误差怎样消耗严格增益

令e_i^(1)、e_i^(0)包住候选和基线在第i行有效坐标的最大输出误差。若实际输出也经验证在[-1,1]，每行MSE误差≤4e_i；若尚无此范围证明，可用 \(D_i=4e_i+e_i^2\)。后者只用理想输出与target在[-1,1]以及已认证的输出误差。

保持同一image atoms、评分和费用，两个speech原子向量及连线须在合法盒[-4,0]内。原βM≤1给Φ的L∞非扩张性，故增益误差至多

\[
\epsilon_F^{\rm out}
=\tfrac12\max_iD_i^{(1)}+\tfrac12\max_iD_i^{(0)},\quad
\epsilon_M^{\rm out}=\tfrac1{64}\sum_i[D_i^{(1)}+D_i^{(0)}].
\tag{6}
\]

不能把两次最大值之和缩成同一行之和的最大值。基线误差只有认证后才能设0，不能仅凭“silence”标签推断。若前项实数下界为δ_F、δ_M，则

\[
\Delta F_{\rm delivered}\ge\delta_F-\epsilon_F^{\rm out},\quad
\bar\ell_{\rm before}-\bar\ell_{\rm delivered}
\ge\delta_M-\epsilon_M^{\rm out}.
\tag{7}
\]

两项严格为正才有严格双改善。第一项为正时
\(\Delta U_{\rm delivered}\ge
(\delta_F-\epsilon_F^{\rm out})/(a_H+\lambda)\)。

若要认证普通F64评价器报告的数值，还须加入两次评分reduction误差；报告U也须独立逆函数误差界。普通libm计算的H残差不是自动的严格区间。可保留实际输出words，以独立算术包围同一评分，不能混换mask、概率、image atoms或成本。

即使式(7)成立，它仍是fullfit训练结论，不保证OOF、validation或未见任务。原采用门继续执行，不能因为训练改善就改门。核验成本未自动扣进common_value，不能由这些质量界推导付费portfolio净收益。

## 5. 独立小检查

binary64_scale_math.py只审缩放编码；α<1最多扫描262144个W words和4096个b words，返回counts、预测payload摘要与按行参数误差界，不写参数文件、不运行模型。α=1恒等分支不扫描数值，要求匹配前项有限原件准入并维持既有未采用结论。

qualify_binary64_scale.py定义17个有限word边界、7个非法输入拒绝及1个α=1控制，覆盖normal/subnormal、正负零、两种tie-even方向、远下溢、舍到最小normal、非有限拒绝。没有读取真实W/b、模型或逆根；本稿不把源代码写成已执行结果。真实word扫描前，须另绑前项结果、support身份、k与CANDIDATE两个原件SHA，冻结新的once计划。它不扩正在运行的主资格，也不认证未知libm能力。


来源绑定：实数步核心为 b34f7630904d2372679064bfc61821669467f9fc 与 06b4c942158795004aa4eecfe8de7c636aa637ac，协议为 0e995f4fa1e8558ebdcf0ffd63780ffa8b50dad2。实际H系数更正提交为 3a17a043393dd6f9612f8a1f7d9f85effc7ec86b。本稿未依赖新actual尚未回收的数据。
