# Matched-noise FBSDE：独立静态审阅

## 结论与身份

对下列最终三文件，未发现阻止按既定协议冻结的具体数学或实现错误。审阅没有执行求解器、数值积分、模型、训练、抽样或准备自检。数值门尚未运行，不能预判通过。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| PROOF_ZH.md | 14986 | 0cce785eb2a0c18a6e981aa985dbf2b9b76ca4844c40038cade715d7323f662e |
| check_synthetic.py | 20548 | 9744e4357fe7461ebf3b4188d48e98f59e1f78918de53bdf4ce542250c7b93ba |
| PROTOCOL.json | 2767 | a006e6295d45237d986c59afae5c37d5d5eb2028e5ab8745580b4789f9ea565e |

三文件位于 theory/matched_noise_fbsde_v1。初读 proof b8294d93… 的路径熵假设问题保存在 INITIAL_FINDING.json。初读 checker 166c3e98… 的计数、非有限序列化及失败观测问题在最终源码中修正；没有把未执行旧稿记为实验失败。

## 路径熵修正的直接理由

设 P 为驱动 Brownian 原测度，σ=(εA)^(1/2)，v=σ^(-1)u。在指数鞅为真鞅、能量可积等相应条件下，以 dR/dP=exp(-∫v·dB-∫|v|²/2) 改变测度。R 下 X 的路径律是 P0，P 下是 Q。数据处理给出

    ε KL(Q||P0) <= ε KL(P||R) = C(u).

任意 Brownian 渐进强控制不能自动取等号。canonical 自然状态滤过漂移且满足相应有限熵/Girsanov 条件时可取等；本文有界 Lipschitz Markov 最优反馈也满足它。因此一般强控制下界、最优反馈达到性与 Gibbs 最优值仍成立。最终 §1/§3 现已分开这两种情形。

[Üstünel 一手论文](https://arxiv.org/abs/0903.3891)关于适应 Wiener shift 能量、像测度熵与可逆性的关系提供交叉参照；本项结论的直接依据是上述数据处理及规范漂移论证。

## 任意中心移位与下界

写 ξ=y−a、r=A^(-1)(a−x)/τ+λ∇L(a)，展开

    S(a+ξ)=S(a)+rᵀξ+ξᵀA^(-1)ξ/(2τ)+λB_L(a,ξ).

将 exp(-rᵀξ/ε) 吸入 N(0,ετA)，均值为 m=-τAr，常数因子为 exp(τrᵀAr/(2ε))。所以式(11)的 S_low=S(a)−τrᵀAr/2、proposal 终端均值 a+m=x−τλA∇L(a) 均正确。Bregman 非负对任意 a 成立，不依赖浮点点恰为 mode；强凸度量 A^(-1)/τ 给出 S_low<=min S<=S(a)。

令 Q=Hbar^(1/2)、M=I+λτQAQ、v=Qm。对 B_L<=ηᵀHbarη/2 的非中心 Gaussian 积分配方，得到式(12)的

    c_a=det(M)^(-1/2) exp[-λvᵀM^(-1)v/(2ε)] <= μ_a <= 1.

M 正定，Hbar 半正定也可使用。符号、τ、ε和非中心项正确。λ=0 的代数退化回 reference；未执行这个数值特例。精确 mode 才直接恢复固定 λ 的 O(ε) 界；没有由此证明随 ε 变化的边界乘子稳定性。

## 固定样本区间及期望约束

固定中心/proposal（或给定选择后的条件 IID）、固定 N、0<δ<1和数值误差受控是前提。e=sqrt(log(2/δ)/(2N)) 正确；l>=c_a、u−l<=2e 给出宽度<=εlog(1+2e/c_a)，移项后式(14)的因子2正确。交集为空须保留失败，不能重抽。

F 凹，三个联合有效区间给出

    ell_lo=[F_lo(λ+h)−F_hi(λ)]/h,
    ell_hi=[F_hi(λ)−F_lo(λ−h)]/h.

只有 ell_hi<=α 支持该反馈的期望可行性。成本上界 F_hi−λell_lo、原最优值下界 F_lo−λα 方向正确。预先固定网格可作联合界后在网格内选择；跨网格独立并非 union bound 的要求，未注册追加点或见到通过才停则不继承保证。

无界 L 不能直接使用有界 Hoeffding。Gauss–Hermite 相邻阶数一致只是确定性数值诊断，不能替代 IID 推断或向外误差包围。

## HJB、实现与预算

剩余时间 τ 的 HJB 为 εtr(A Hess F)/2−grad FᵀA grad F/2。代码采用正确符号。积分微分给出 grad F=λE grad L、Hess F=λE Hess L−λ²Cov(grad L)/ε，协方差负号正确。二分类 margin 的 A=2Γ 同时进入能量与噪声。quadratic oracle 的 Gaussian 均值/协方差、损失方差和 KL 常数也一致；它是独立解析特例，不扩大一般 CE 有界梯度定理。

代码的两个固定求积阶数为128/96；6个λ网格、3个导数点、5个ε值及root括号均与协议一致。根预算80、mode最多60步/每步30回退，容差和固定常量相符；根α由事先定义的 reference quadrature 规则构成，仍是数值边界而非严格积分可行性。

最终源码已删除 future import；stats/direct/naive 积分记录 started/completed 与点数；主函数持有可变 observations，异常保留已完成组；非有限值转换为明确 marker，并强制 all_checks_passed=false。末尾再次检查deadline和source/manifest身份。保存的是完成观测组及检查记录，未宣称逐个Newton内部向量或所有暂存求积点都归档。

40秒是协作检查，不能中断任意底层线性代数；90秒硬外限、1CPU、512MiB、单线程、无自动重试须由启动器落实。源码freeze和原输出路径唯一性由manifest/发布/新目录机制共同约束。普通F64通过不提供严格原始可行性、积分误差包围或高维速度保证。

## 与原目标的边界

终端 adjoint 是 λ∇L(X_T)，不是输出 token；FBSDE 与积分形式等价不消除计算量。逐路径保护还需噪声与漂移都在保护零空间。有限熵非退化参考类不能集中到一个参数点；正概率事件的最小熵条件化是另一个路径律问题，不能识别历史权重或保证任意事件由有界反馈实现。

mode、相关Gaussian、完整L和共享核通信均需计成本。维数恶化的是通用充分保证，不是全部实例的复杂度下界。分布式因子必须对同一全局样本合成损失；独立局部指数权重平均不能替代联合Gibbs权重。

经典变换出处已核对：[Kappen 2005](https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.95.200201)、[Todorov 2009作者论文](https://www.roboti.us/lab/papers/TodorovPNAS09.pdf)。这次审阅不把经典方法、二维诊断或冻结表示的控制问题称为通用LLM训练完成。
