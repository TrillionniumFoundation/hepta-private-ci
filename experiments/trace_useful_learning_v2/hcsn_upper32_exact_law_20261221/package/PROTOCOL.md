# 固定 round 0、sample 0 的精确有理数人口 law 检查

版本 v1；用户日期 2026-12-21（America/New_York）。在原生观测完成、总体 parity 已知通过之后制定，在本次精确计算之前冻结。样本固定为原索引 0 以限制精确算术成本；保留全部 8 个原候选、4 个 upper cell、80 个时步，不按误差或收益选择。这不是新确认集。

## 输入和算子

相邻 `upper32-population-observation-round0-v1` 的 reference、candidate-00..07 状态/速度及原清单、RESULT、源码和推导逐字固定，执行前后核 SHA256。每个 binary64 数转为精确二进制有理数。没有新 forward、训练、CE、目标生成、回归、梯度、云请求；精确人口算子计算单独计数。

取源码 binary64 常量 h=0.05、dt=0.1/8、mu=-0.5、sigma=0.25、reset=0.2 的精确有理值，再计算 D=sigma²/2，r=D/h²+(mu-v)/(2h)，l=D/h²-(mu-v)/(2h)，kill=2D/h²，中间不舍入。按保存实际 v_t、b_(t+1) 构造 cubic B3 deposition；精确 floor 和多项式的权重和为1。top loss 反射回 active[39]，底部进入 age[7]，旧 age0 释放，其余 age 左移。

逐个转移精确核验非负系数、每列和1及 B3 支撑。Fraction 恒等式/不等式不设 epsilon。令 p、p* 为候选和参考的保存人口，按其实际控制量形成 T、T*。核验

\[
f=(T-T^*)p^*=\frac{dt}{2h}(v-v^*)Ha^*+z_0^*[d(b_{next})-d(b^*_{next})].
\]

H 两端为 a0+a1、-(a38+a39)，内部 a(j+1)-a(j-1)。完整算子差与独立差分公式逐分量相等，f 总质量为0，且 T(p-p*)=Tp-Tp*。

## 浮点余项和路径界

定义 ξ=p_next-Tp、ξ*=p*_next-T*p*、ν=ξ-ξ*；从 e_next-T e-f 独立求 ν 核对。保存真实有理数质量、ν 总质量及 b_next-(b+dt v)，不强行归一化。共同初态 e0=0，理想 s0=0、s_next=T s+f，由列随机性和已核恒等式归纳得

\[
\|e_t-s_t\|_1\le\sum_{j<t}\|\nu_j\|_1,\qquad
\|e_t\|_1\le\sum_{j<t}(\|f_j\|_1+\|\nu_j\|_1).
\]

程序精确算右侧及实际 e，不展开完整有理数矩阵乘积。这是保存实际控制量条件下的有限路径结论，不覆盖新候选、反馈先验稳定性、libm 全域误差、Call/Risk 或 CE 下降。

设 A=sum(active*)、R=old age0*、M=sum(p*)、γ=dt/(2h)||Ha*||1、L=3/(2h)，核验

\[
\|f\|_1\le\gamma|\Delta v|+R\min(2,L|\Delta b|)
\le(dt/h)A|\Delta v|+R\min(2,L|\Delta b|)
\le M\max((dt/h)|\Delta v|,\min(2,L|\Delta b|)).
\]

dt/h 精确1/4；L取二进制 h，略小于十进制30；M不假定为1。CSV使用 numerator/denominator，十进制仅展示。

## 预算和记录

固定320个reference与2560个candidate单cell时步，2880次精确 deposition；reference T*p* 320次，候选 Tp、Tp*、T(p-p*) 7680次，共8000次48维算子作用。逐步CSV记录精确范数/质量/累计界和完整 f、ν 精确向量的规范SHA。向量可由固定输入重建。记录pins、Python/PID、wall/CPU、真实异常和计数。

显式 `--execute-frozen-protocol`，`execution-v1` create-only；一个允许CPU，RLIMIT_CPU180秒、AS512MiB、单文件64MiB，外层240秒。预算超限保留已有产物，不扩样/重试；输出关闭后生成清单，只报告实际工作。
