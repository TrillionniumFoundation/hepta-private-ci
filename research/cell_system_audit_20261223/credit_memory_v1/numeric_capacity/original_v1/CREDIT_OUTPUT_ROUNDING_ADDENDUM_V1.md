# 信用读出和祖先乘积的末端舍入补充

本说明针对 CREDIT_NUMERIC_CAPACITY_ZH.md V1（21325 B，SHA256 a9433de69c5f6d00ffa85582cb22e38b8bd3a4040f5e18157e9d9a98ee293f0d）。
原 307 行冻结稿、原来源和 FREEZE_V1.json 不改。本补充由 /root/neuroscience 独立静态审阅指出的实现范围条件触发；0 数值/模型/native/Cargo 执行。
主稿第 3 节把 \(\widehat c_v=\widehat E_v^\top\widehat f\) 定义为精确实乘积。因此原 \(e=gD+\gamma V\) 在所定义对象上成立，但不会自动覆盖实际信用点积的后续舍入。

## 1. 实际信用输出

若实现返回
\[
\widetilde c_v=\widehat E_v^\top\widehat f+\xi_{c,v},
\qquad \|\xi_{c,v}\|_2\le r_c ,
\]
则
\[
\|\widetilde c_v-c_v\|\le e_{\rm out}:=gD+\gamma V+r_c,\qquad
\|\widetilde c_v\|\le(g+\gamma)V+r_c .
\]
γ 只界定 \(\widehat f-f\)，一般不能吸收各版本不同的点积残差 \(\xi_{c,v}\)；\(r_c\) 与 trace 更新残差 r 也是不同对象。
当每个信用坐标在已存储的 \(\widehat E,\widehat f\) 上精确宽累加，且只在最后对 p 个输出分别做一次无饱和 RNE 时，才有 \(r_c\le\sqrt p\,\Delta_c/2\)。
中间逐乘积/逐和舍入、缩放、饱和和溢出要另计；并不由这条末舍入界保证安全。

## 2. 实际祖先输出

若每个保留版本又返回
\[
\widetilde d_v=\widehat A_v^\top\widetilde c_v+\xi_{A,v},
\qquad \|\xi_{A,v}\|\le r_A ,
\]
则用原 \(\|A_v\|\le M,\ \|\widehat A_v-A_v\|\le\zeta\) 得到
\[
e_{a,\rm out}
:=M e_{\rm out}+\zeta\big((g+\gamma)V+r_c\big)+r_A
=e_a+(M+\zeta)r_c+r_A .
\]
其中主稿的 \(e_a=Me+\zeta(g+\gamma)V\)。原 ζ 只界祖先矩阵本身的误差，不自动包含这个矩阵乘积的末端舍入。
若该乘积按同样的精确宽累加加一次 RNE 合同生成 \(p_a\) 个祖先坐标，可另证 \(r_A\le\sqrt{p_a}\,\Delta_{a,\rm out}/2\)。

## 3. 对联合界和 K 选择的影响

当 \(r_c,r_A\) 是对所有保留版本成立且不随 K 改变的统一证书，独立块界直接把 e 替换为 \(e_{\rm out}\)，祖先界把 \(e_a\) 替换为 \(e_{a,\rm out}\)。
相邻差相应变为 \(e_{\rm out}^2-R^2\rho^{2K}\) 与 \(e_{a,\rm out}-MR\rho^K\)；主稿取整、并列和容量证明仍适用。
上述祖先项相加本身若再次舍入，还须另加完整求和残差 \(s_{\rm sum}(K)\)。
若它不随 K 改变，祖先上界只增加常数；若它依赖 K，相邻差还需增加 \(s_{\rm sum}(K+1)-s_{\rm sum}(K)\)，不能直接沿用原闭式最优 K。
没有独立证据时，不假定舍入无偏、误差相消或不同版本误差独立。本补充也没有将整数输出当作通常精确实梯度。
