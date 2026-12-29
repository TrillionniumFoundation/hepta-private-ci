# C0 单调与动态控制：独立手核

结论：**V2 在明确前提下可接受作为数学文稿。** 不构成新profile实际资格、全局共享参数最优性或完整IEEE误差证明。V1及V2全文均已读；0数学函数/模型/native/H执行，原稿未改。

V1：7411B，SHA `dd6fdb311d8f2bee346508e3acebc009b1ff6b0e01c12576e697608fa3404e33`。

V2：9744B，SHA `080dcbf4b0085da656fbf880c1f12b9fcaa6c4093049b9935ab737907be633ff`。

## 三项修订已经闭合

**C01 有限值前提。** V1的有限树Bellman陈述没有显式排除空控制集或无限上确界。一步反例：控制λ∈(0,1]，a=λ、κ=A=t=0、终端恒1，则每个控制均连续单调，却有sup 1/λ=∞，普通有限值ε最优证明不能照用。V2 §5加入每个可达A非空、递归V有限或共同有界不变域，关闭该条件缺口。

**C02 正性范围。** max|2z(1−z²)|=4/(3√3)，其小于4/5等价25<27；代A=(5/4)d m r得 |s|≤5mr/(3√3)<m。因此分子有严格裕量，每个有限输入点两个partial为正。κ>0时D可随无界y增大，partial的全域下确界可为0。V2 §3明确该区别，未声称统一正Jacobian下界。

**C03 参数折点。** min(w−,w+)在相等权重处一般不可微；值单调性证明仍有效，但训练不能把单分支实现称唯一普通导数。V2说明分支/广义导数规则，并给更保守的光滑选择m=w−w+≤min(w)。若其它映射光滑，该替代只消除min自身折点；全部d/r/w链仍须在完整伴随中保留。

## 核心公式

固定状态、控制、参数、权重和费用时，F(y)=ay+κy³有F'>0且值域R，唯一根成立。隐函数导数 `(w−+s)/D`、`(w+−s)/D` 的符号正确。单调域内两偏导和1/D≤1/a，沿线段得到sup-norm 1/a；不需要正下界。

固定正律的归一CE梯度是posterior，和为1，故单调且1-Lipschitz。raw固定log律只差质量常数，在效用方向也有同一Lipschitz常数；改变log质量则另计。逐层误差 `e+L max child_error` 要求同源、同律、同控制/费用与共同域，V2明确了这些限制。

有限树上，上界由子值≤V及单调性，下界由当前ε控制、有限个子策略的ε逼近及矩形组合，再用连续性/Lipschitz控制误差，反向归纳成立。这里的策略类须确实允许该组合；若要求全状态可测选择，相应选择条件须与策略类一致。无限时域收缩只适用于良定义、自映射的完备有界函数空间，γ须统一；有限N2不证明这些条件。

共享θ同时影响多节点，各子树独立选θ不能组合为同一模型，故不能套内层矩形Bellman证明。内层approx actor也不能无条件用envelope。局部logit bar=(p−tilt)/η正确；仍需祖先伴随和全部共享位置累加，正祖先不排除共享梯度抵消或零Jacobian。

## 当前实验范围核实

A=d=1反例在一般数学族中正确，但A=1超出现有Coefficients的A∈[.10,.25]，并非当前实际成功profile的反例。已读driver的rho∈[.05,.125]、κ∈[.02,.0625]、ContinuationBox.check的精确Fraction门，以及adapter的非零bar下child/bar>0门。

已读 `modal_error_contract.whole_box` 的全盒判据 `min(normalized_w)*dx²−2*A*width>0`。旧 `modal_finite_objective` 调它时会捕获失败并保存 `passed:false/no_contraction_claim:true`；它不是所有新GC forward的硬门。新gc_objective直接依赖adapter区间/实际pullback门。V2 §1a把这个区别明确写入，不能只因函数存在就追认所有实际输入的全盒证书。

真实soft_policy先归一得到policy，再保存np.log；context保存−np.log(2)。意图是概率log律，非自由移动未归一logits的free-energy接口。把保存log词解释为实数时仍未证明sum exp恰为1。V2 raw/normalized质量修正符号正确，各层差异不能一般用根部单常数补齐。

本报告未改变三臂、B、GC、interval薄层或任何实际门。V2没有剩余所审范围的确定阻断；新的参数化、实际来源和误差桥仍须各自完成。
