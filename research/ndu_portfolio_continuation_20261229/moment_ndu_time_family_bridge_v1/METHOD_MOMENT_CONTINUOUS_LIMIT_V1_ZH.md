# M9 moment-NDU 的时间族接口与局部一致性增量 V1

状态：SOURCE_ONLY。没有执行源码、AST、模型、数值根、参考、provider 或 Git ref。
本稿只补当前源码绑定、两种时间族的区别、一般条件矩余项；不重做已存在的CTMC/encoder/完整策略证明。

## 1. 实际源码与查重

[S1] 的 _moments/_phi_point/enclose 实际计算
\[
\Phi_\beta(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1),\qquad
u=H_1^{-1}(\Phi_\beta(Y)-c),\quad H_1(u)=(1+\rho)u+\lambda\log\cosh u.
\]
顺序是完整条件行风险、外部确定动作费用、隐式逆；没有entropic聚合。
[S2,S4] 固定导入RHO/LAMBDA，h_point没有步长实参；[S3] 强制DELTA=ONE，
M=9、RATE=1/32、BITS=256。只改elapsed标签没有改变算子；改DELTA本身会触发原profile拒绝。
[S1] 的weights混合预测概率形成log叶，并不自动改变物理漂移、扩散或reset率。

[P1] §0/§7/§9/§10已经给未缩放族、有限Euler行全局误差、一般局部式及Merton特例。
[P2,P3] 研究方差率族；[R1] §2的连续driver未含moment风险，[R2] §3仅列Brownian二次driver而明确未加jump敏感度。
本文复用这些定位，不把已存在结论重标为新证明，也不由论文正文推断其实际执行或接受状态。

## 2. h=1 不能唯一决定时间细化

固定时间/效用单位，取 \(M>0,\rho>\lambda\ge0,\beta\ge0,\beta M\le1\)。
一个明确的新版本选择是保持未缩放风险公式，并定义
\[
g(u)=\rho u+\lambda\log\cosh u,\quad H_h(u)=u+h g(u),\quad
C_h=[1+h(\rho-\lambda)]^{-1},
\]
\[
B_h^av=H_h^{-1}\{\Phi_\beta(v(t+h,X_h^a))-c_h^a\},\qquad c_h^a=hc^a+o(h).
\]
实现系数为 \(h\rho,h\lambda\)，beta保持固定；这是另定义的h家族，不是旧M9已支持的接口。
\(H_h'\ge1+h(\rho-\lambda)\)，且在实线上满射，所以逆唯一、全局 \(C_h\)-Lipschitz。

对 \(v_h=\operatorname{Var}(Y_h)=h\Gamma+o(h)\)：
| 风险扣项 | 除以h的极限 |
|---|---|
| 未缩放族 \(\beta(\sqrt{1+v_h}-1)\) | \(\beta\Gamma/2\) |
| 方差率族 \(\beta h(\sqrt{1+v_h/h}-1)\) | \(\beta(\sqrt{1+\Gamma}-1)\) |
| 再误乘h：\(\beta h(\sqrt{1+v_h}-1)\) | \(0\) |

前两族在h=1对全部输入相同；任何固定h=1测试都不能区分其连续极限。
反复使用固定非退化law不满足 \(v_h=O(h)\)。固定正调用费也不能假装成 \(hc\)。
若仍使用旧 \(H_1^{-1}\)，取 \(Y_h\equiv v<0,c=0\)，则 \(H_1^{-1}(v)>v\) 与h无关；
故 \((B_hv-v)/h\) 不收敛到有限生成元。rho/lambda的时间缩放不能省略。

## 3. 可逐项核验的局部余项

所有矩按当前可见信息和已选动作条件化，展开对所用状态、时间与动作一致。
令 \(v=v(t,x)\in[-M,0]\)，\(Y_h=v(t+h,X_h^a)\)，假设
\[
EY_h=v+hA+e_\mu,\quad \operatorname{Var}Y_h=h\Gamma+e_v\ge0,\quad
c_h=hc+e_c,\qquad \Gamma\ge0.
\]
若原始二阶矩为 \(E(Y_h^2)=v^2+hB+e_2\)、\(e_\mu=e_1\)，则精确地
\[
\Gamma=B-2vA,\quad e_v=e_2-2ve_1-(hA+e_1)^2.
\]
例如 \(|e_i|\le K_i h^2,\ |A|\le A_0,\ h\le h_0\) 时，
\[
|e_v|\le K_vh^2,\qquad K_v=K_2+2MK_1+(A_0+K_1h_0)^2.
\]
若原始矩余项均为o(h)，A有界，方差余项也是o(h)；Gamma非负由非负方差率极限得到。

对任意 \(x\ge0\)，有精确有理化恒等式
\[
0\le x/2-(\sqrt{1+x}-1)
={x^2\over2(\sqrt{1+x}+1)^2}\le x^2/8.
\]
记
\[
F=A-c-\beta\Gamma/2-g(v),\qquad
E_h=|e_\mu|+|e_c|+\beta|e_v|/2+\beta(h\Gamma+e_v)^2/8.
\]
**定理。** 精确实数备份 \(u_h=B_h^av\) 满足
\[
\boxed{|u_h-v-hF|\le C_h[E_h+h^2(\rho+\lambda)|F|].}
\]
证明：逆函数输入写成 \(r=v+h(A-c-\beta\Gamma/2)+\epsilon\)，\(|\epsilon|\le E_h\)。
对 \(z=v+hF\)，\(r-H_h(z)=\epsilon-h[g(z)-g(v)]\)；
g全局 \((\rho+\lambda)\)-Lipschitz，应用逆的 \(C_h\) 界即得。
辅助z可在盒外，因为本证明使用实线上定义的逆；实际备份的盒准入仍须单独满足。

因此三项矩/费用余项为o(h)时，\((u_h-v)/h\to F\)。
若 \(|e_c|\le K_ch^2,\Gamma\le\Gamma_0,|F|\le F_0\)，可核的局部上界为
\[
C_hh^2[K_1+K_c+\beta K_v/2+\beta(\Gamma_0+K_vh_0)^2/8+(\rho+\lambda)F_0].
\]
它包含均值、方差、费用、根式和隐式逆的余项，尚未计数值实现误差。

## 4. Brownian 与有限率jump的不同来源

在同一受控生成元域、非爆炸/可积性和上述统一矩展开下，
\[
A=(\partial_t+\mathcal L^a)v,\quad
\Gamma^a(v)=\mathcal L^a(v^2)-2v\mathcal L^av.
\]
二阶矩相减时时间导数抵消。对扩散加有限强度reset，
\[
\mathcal L^av=b^a\cdot\nabla v+\tfrac12\operatorname{tr}(\Sigma^aD^2v)
+\int[v(R^a(x,z))-v(x)]\,\nu_x^a(dz),
\]
\[
\Gamma^a(v)=\nabla v^\top\Sigma^a\nabla v+
\int[v(R^a(x,z))-v(x)]^2\,\nu_x^a(dz).
\]
代入 \(v^2\) 后漂移抵消，扩散与reset各留下其平方项；用的是同一真实核，不是额外指定的协方差。
Brownian部分给 \(-\beta|Z|^2/2\)，\(Z=\sigma^\top\nabla v\)。
有限jump大小可为O(1)，发生概率O(h)已经使方差O(h)；
其项为 \(-\beta\int U(z)^2\nu(dz)/2\)，\(U=v(R)-v\)，不能仅保留Brownian风险。
在有限/统一控制目录取max，局部方程为
\[
V_t+\sup_a\{\mathcal L^aV-c^a-\beta\Gamma^a(V)/2\}
-\rho V-\lambda\log\cosh V=0.
\]

**不能改成entropic的具体理由。** 取 \(Y_h=v+dI_h\)，\(P(I_h=1)=\nu h+O(h^2)\)，两值在同盒。
当前moment的生成元贡献为 \(\nu(d-\beta d^2/2)\)。
换成 \(-\beta^{-1}\log E e^{-\beta Y_h}\)（beta>0）却得到
\(\nu(1-e^{-\beta d})/\beta\)，一般不同；有限jump的更高幂仍能以O(h)出现。
Brownian在额外小增量/尾部条件下可能有相同二次局部项，不意味着两种完整目标等价。

可预测first-passage、elapsed=0仍推进的renewal、固定setup，不是有限率jump的自动特例。
均值增量若不再O(h)，内部展开只能用到该边界以前；传递、真实duration、费用和非Zeno条件另定。
随机成本若要进入风险，应对 \(Y_h=v(t+h,X_h)-C_h\) 的联合矩展开；
稀有jump成本会把该jump值差改成 \(U-\kappa\)。不能直接改成当前外部确定费 \(E C_h\)。
真实动作duration不同，应保留相应半Markov/持续时间合同，不偷偷把所有操作都视作同一个h。

## 5. 复用已有稳定性，保留全局边界

[P1] §2已证明在共同盒与beta M≤1时Phi单调、sup非扩张；
\(0\le c_h\le h[\rho M-\lambda\log\cosh M]\) 保证盒保持，备份及有限max为 \(C_h\)-收缩。
这些条件固定同一law、费用和动作族；provider随待比较v改变law时不能直接套用。
已有平滑真解、正确终端/reset边界和全域局部误差≤\(h\eta_h\) 时，[R1] §3/[P3] §6的递推给
\[
e_0\le C_h^Ne_T+h\eta_h(1-C_h^N)/(1-C_h)\le e_T+T\eta_h,\quad Nh=T.
\]
本文不重做[P1] §§3–8已有的有限状态唯一值、反馈取得、Euler全局O(h)和模型误差。
一般Brownian/混合HCSN仍须比较、边界一致、非爆炸、可测控制/取得和统一近似条件；
没有平滑解时，适用的黏性/非局部比较与收敛论证也不能由局部展开替代。

总算术误差与条件律误差需要进入同一递推，通常要求逐步误差为o(h)。
同盒概率行的TV误差有 \(|\Phi_p-\Phi_q|\le(M+\beta M^2/2)\mathrm{TV}(p,q)\)；
这是[P1,P3]的已有误差口径，不自动额外乘h。
[S4]固定ROOT_BITS=160、128次inverse上限、固定series截断均需计入总数值误差；
不能仅以 \(2^{-256}\) 代表求逆误差，或用固定P256/count资格声称任意细网格收敛。
单个冻结函数的历史两矩界，也不证明未来所有critic/actor版本上的统一生成元。

## 6. Merton / HCSN 接线范围

[R2] §4的真实共同风险敞口 \(\sigma(w)=\sigma_0+\sum_mw_m\sigma_m\) 产生二次协方差项。
其Brownian风险系数若要承接本稿，必须绑定gamma=beta并保留Hessian的Itô项；
PSD/PD、可行域及KKT适用条件仍沿原稿，不从M9预测混合weights自动获得。
对正交服务时钟，振幅为 \(\sqrt{\alpha_m}\sigma_m\)、jump率为 \(\alpha_m\nu_m\)；
故 \(\mathcal L^\alpha,\Gamma^\alpha\) 均仿射，本稿冻结V后的Hamiltonian也仿射。
simplex至少有顶点最优，一般多面体顶点可同时服务多模态，完整任务仍可随状态切换。
共享噪声、拥塞、切换耗时、非线性费用需真实建模，不能为得到内点权重反选物理律。

最小版本接口与五个未执行解析验例见 INTERFACE_AND_CHECK_CASES_V1_ZH.md。
当前没有新增h参数逆函数、自然条件生成元校准或owner执行；source身份只绑定声明，不证明物理模型。
本稿不改变已冻结科学任务、旧失败费用、模型版本或HIA权限。

## 固定来源（完整原文随包）

[S1] consumer 9c129fb4539b2fa2296596a12266810f8cb750c0。
[S2] inverse wrapper 2c01e690377be3a1c3eb104b18a66fda74d09bd1。
[S3] M9 interval/PROFILE_WORDS 7d7bf149a0492c24849bdfc3a28a302202d7a437。
[S4] M9 elementary 93b1fec5081d5a3f045ec24a180ab40dde261b9e。
[R1] dynamic理论 8ba724db1ad8637e1701da3142780fa46bd96d09。
[R2] compute-clock 56f1b8c250223ad5be4f634a739de4da0b184153。
[P1] unscaled有限CTMC 3ba27e8240873d0db00aa8b40b0c69c0878e112f。
[P2] 方差率有限CTMC 42d095ff347965d9b5325c68ab4650c2c82f2857。
[P3] 方差率生成元 908b7e5064a9519417850c3941b1c45d4545e566。
