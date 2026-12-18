# CE 凸 critic 完整科学包独立静态复核

审阅者 event_control；无科学 import、拟合、oracle 执行或模型调用。初始四源审阅 0e6196e0724d320734e0bcc684ce6e6b20ddebe0 保留。本次补全11个科学Python、推导和最终协议；最终 source manifest b4134d1a1abbc719d02453a2343160f38de5511b，protocol ef542d424160ce868f65c85673e76d5d9576dfb5，derivation 38672fe7ad9a5155867aae509d968c89957cae63。

已独立读取实际本地最终11源，先核最终manifest SHA256，再与本审阅实际读取的原始源码比较ast.dump(include_attributes=False)，11/11相同。这只解析AST，不导入模块。另读实际格式化回执db2f8564c918d04072d71b8fb8f6ef3dc3c317c8。RUN_ONCE的final-wall gate是根代理单独复核的管理变更，不纳入本报告“仅格式变化”结论。

## 数学与实现

1. 固定条件law的proper loss、条件最优CE、真CE处曲率1、ridge强凸以及梯度残差到参数/目标误差的公式成立。预先指定的outcome-dependent权重仍会改变CE目标，最终稿保留正确限制。预算先mask；完整终端law费用单位不冒充真实decoder NFE。

2. exp的40阶Fraction Taylor与尾界243*5^41/41!在z∈[-5,2]成立。risky moment的全域真实支持包含于[1/2,5]：正指数项至少1，两个指数上界分别小于9和不超过1。将所得包围区间与这个解析支持取交，仍为有效包围；不是按观察值截断真实量。

3. log变换y=(M−1)/(M+1)有|y|≤2/3<3/4。80个奇次项、各自向下量化至2^-112，上端加入80个量化单位及双侧解析尾界，方向正确。负y的向下舍入同样被覆盖。CE区间端点的负号、上下顺序正确。

4. CE风险导数为−eta^-2∫_0^eta t Var_t(X)dt。risky支持宽7/2，故|CE'|≤49/32；degree3真实多项式Lip≤Σ(k/2)|c_k|。33个j/16风险点覆盖[0,2]，最近点距离≤1/32，所以grid_interval_error+(Lip(p)+Lip(CE))/32是对真实多项式的全域界。neutral明确只覆盖eta=0。

5. 最终稿补上初审指出的非dyadic风险舍入项。对已表示binary64 eta，逐乘至三次幂、逐项乘积和fsum，在明确列出的round-to-nearest、gradual underflow、fsum最终≤1ulp、无FTZ等条件下，32u(1+Σ|c|)是足够宽的包络；登记2^-40(1+Σ|c|)更宽。系数≤10^6与eta∈[0,2]排除预测链溢出。该结论带浮点模型条件，不能把环境读数或33个点说成libm全域证明。

6. mask-first实际浮点argmax保留同分规则，不用真最优动作改写选择。两可行动作统一分数误差≤E时真CE regret≤2E；B=1只有safe，其regret为0。全部正regret保留，不以零regret为门槛。

7. 70位reference直接对独立目标mp.diff，参考从零初始化，不使用生产系数作为初始值；neutral使用精确Fraction分块正规方程。有理整风险误差界不依赖把mpmath点值充当区间。参考仍是独立数值验证，不是libm形式证明，也不覆盖未知内容统计/逼近误差。

## 计数独立手工复算

|部分|records|numeric|boolean|
|---|---:|---:|---:|
|h/loss/offset/interval/refusal|113|209|155|
|4 data records|4|0|12|
|2 neutral + 2 entropic fit|4|110|20|
|2 neutral policy profiles|8|12|20|
|2 entropic policy profiles|200|268|468|
|合计|329|599|675|

neutral fit每次1 objective+2 gradient+3上三角Hessian+2优化误差=8 numeric；entropic每次1+8+36+2=47。每个entropic policy profile有33 prediction、66 policy、1 envelope。计数与最终协议一致；异常或失败保留并使总验收失败，不缩减分母。

## 结论与边界

未发现阻止该冻结有限实验的数学或科学源码阻断。初审关于非dyadic舍入的缺口已由明确条件的全域项闭合。Newton的Armijo allowance允许微小非单调，未被包装成浮点全局收敛保证，最终独立梯度门槛仍必要。本报告不代表运行通过，不预言优化或regret数值，不推断真实大模型训练效果。未读新8质量，未改变旧策略或偏好。
