# 新 h 家族的最小实现合同与未执行解析验例 V1

状态：接口设计/纸面验例，不是已实现入口，不是新增实际运行或测试授权。
对应 METHOD_MOMENT_CONTINUOUS_LIMIT_V1_ZH.md；旧M9、旧owner、原Work与全部实际原件保持。

## 1. 首版有限参数域

建议独立命名空间 moment_ndu_time_step_v1，目标标识必须含
risk_scaling=unscaled_conditional_variance；禁止把它与variance_rate_sqrt共用一个objective身份。
首个可实现数值域可明确限定 \(h=2^{-k},\ 0\le k\le20\)，而非声称支持任意实数h。
rho/lambda/beta保留原PROFILE_WORDS作为精确有理数，时间单位与效用单位另冻结。
令 \(m=\mathrm{0x147ae147ae147b}\)，原字精确给
\[
\rho=m/2^{58},\quad\lambda=m/2^{60},\quad
\beta=3602879701896397/2^{55},\quad M=9.
\]
因此 \(h\rho,h\lambda\) 的分母分别至多 \(2^{78},2^{80}\)，在P256上精确可表示；
beta不乘h。此结论仅关于参数表示，不包括logcosh、variance、sqrt或inverse的总误差。
\(9\beta=32425917317067573/36028797018963968<1\)，满足同盒单调条件。
若已注册运行费率 \(0\le c\le1/32\)，则 \(hc\le h/32\)；且
\(\rho=4\lambda,\lambda>1/256\)，所以 \(9(\rho-\lambda)>27/256>1/32\)，足够保持M9盒。
这些是新数学profile的条件，不能据此声称实际decoder一次调用费用随h缩小。
原owner的固定setup、预付、失败和交付费用仍按真实时点；不符合运行率假设的动作不纳入这条流。

## 2. 最小输入与输出字段

| 输入字段 | 必须保留的含义 |
|---|---|
| objective/time_profile | unscaled时间族、固定rho/lambda/beta字、h分子分母、效用和时间单位、M |
| state_binding | 原task/encoder/model/参数版本、可见信息时刻、owner快照/frontier、资源/已付费用 |
| action_binding | 原完整合法动作标签、control_axis、同一步内保持/反馈规则、停止/reset的单独边界合同 |
| transition_binding | 同一条件核/有序child轴/完整归一行、时钟、核或生成元来源、实际校准/未知状态 |
| cost_binding | 本步实际确定费用与单位、运行率/一次性/随机成本分类、失败费用及其风险位置 |
| value_binding | 原terminal/child区间与来源；不能把latent状态交给actor，也不能伪造ScoreLeaf |
| numeric_binding | P256精度、每步总误差包围、根/级数门、同一个caller Work、原绝对deadline |
| consistency_witness | 若声称局部界：A/Gamma、e_mu/e_v/e_c的有效范围与共同事件；不能只给hash或Boolean |

最小输出为同scope/h/risk_scaling下的向外value interval、原输入身份、实际费用、
原Work/counter前后值和失败前缀；局部一致性界只在完整witness成立时附带。
原M9的log叶、权重、law、费用类型门仍需保留；新h入口不能仅放宽旧私有方法或修改全局常量。
既有 inverse/Arithmetic.slope 都使用h=1系数，二者必须一起版本化为
\[
H_h'(u)=1+h\rho+h\lambda\tanh u.
\]
可以复用原向外logcosh基本式，但新的h_point/inverse/slope及其Work上界仍须独立审源。
真实h=1相容性应保留原exact参数与费用，再核数值原件；不能以浮点中点代替区间。
整个rhs必须证明处于 \(H_h([-9,0])\) 的像内；不能先剪裁而掩盖实际费用或终值越界。
当前e.inverse的200000预留不是新算法已证明的预算，原全局counter也不得按每一步清零。

## 3. 五个可复核但尚未执行的解析验例

它们检验数学/接口，不是自然模态训练，也不是用合成成功代替真实核校准。
若未来实现有限对照，可先用固定h=1/4、1/16、1/64；没有在本稿调用solver或生成fixture。

1. **确定子值及费用。** \(Y_h\equiv-2,\ c_h=h/64\)。variance为0，
   \(H_h(u_h)=-2-h/64\)，故 \((u_h+2)/h\to-1/64-g(-2)\)。
   同时检查返回的完整rhs域、h系数、真实费用和原counter累计。
2. **真正Brownian的有界测试函数。** \(X_h=\pi/2+W_h,\ v(x)=-2+\cos x\)。
   \(EY_h=-2,\operatorname{Var}Y_h=(1-e^{-2h})/2=h+O(h^2)\)，所以Gamma=1；
   原moment极限风险为beta/2，方差率族为 \(\beta(\sqrt2-1)\)。
   这是解析条件矩参考；旧有限row consumer不能把连续Gaussian直接当已准入有限行。
   若使用有限求积行，须另外给其一、二矩及费用误差，不称该行就是原Brownian law。
3. **有限率吸收reset。** 初态值-2，吸收态值-1，jump率1，
   \(p_h=1-e^{-h}\)，均值 \(-2+p_h\)，方差 \(p_h(1-p_h)\)，Gamma=1。
   moment的jump贡献 \(1-\beta/2\)；entropic则为 \((1-e^{-\beta})/\beta\)，beta>0时不相等。
   Euler行 \(p=h\) 可作单独有限行验例，但须标记其与真实 \(1-e^{-h}\) 的O(h²)差。
4. **必须拒绝的时间冒用。** 对所有h仍用两值-2/-1各半的law，variance恒为1/4，
   不满足小步条件；或确定子值-2却仍用旧H1，逆映射变化不趋0；或每步固定正启动费。
   这些不应获得“连续极限已验证”标记，不因数值求根成功而接受。
5. **控制轴不可互换。** 取局部 \(v'\ne0,v''=0\)，两通道漂移/费用相同。
   正交服务时钟在 \(\alpha_1+\alpha_2=1\) 时给variance率
   \((\alpha_1+\alpha_2)(v')^2\)，没有额外分散收益；
   同一Brownian上的真实敞口 \(D(w)=w_1-w_2,w_1+w_2=1\) 则给 \((w_1-w_2)^2(v')^2\)，
   半权消除这一噪声。它们是假设不同的物理模型；不能从计算份额直接推出后一种covariance。

## 4. 尚未由本接口交付的事项

真实生成元/条件矩的统一校准、encoder充分性、可观测信息、reset边界和动作可执行性仍由实际模型证据承担。
M9固定概率报告融合的weights不是新的物理风险敞口；HCSN环境时钟也不能因GPU份额而自动加速。
当前未实现h版本、未产生数值误差或普通测试收据、未改变owner/模型，也未声称全局自然净收益。
即使首版k≤20全部合格，那也是有限h域资格；连续极限还需随h改变的总模型/数值误差趋零条件。
