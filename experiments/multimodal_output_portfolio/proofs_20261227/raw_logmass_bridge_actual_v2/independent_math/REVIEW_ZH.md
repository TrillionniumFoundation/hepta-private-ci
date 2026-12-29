# raw-logmass 实际应用 V2：独立数学适用性审阅

## 结论

在本次绑定的训练行 8、9、固定物理树／策略 log 字／ψ 系数／费用范围内，未发现理论阻断。44 行 action mass 的外包、共同盒不变性、整盒 M2、两层定量增益以及两行同 owner Stop 下界能够连成完整实数证明。

这不是实际 native 舍入归一化的误差为零证明，也不把保存机器运行的全图 NDU 数值包围起来。原 G 保持 FAILED，原硬头科学保持 PASSED；当前另一个 T v2 的状态不属于本证明输入。

本审完整阅读 apply_saved.py、interval_math.py、原 mth_objective.py 与根 BOX_AND_RAW_LOG_MASS_ZH.md，并读 RESULT/RESULTS_ZH。另以独立 stdlib Fraction 脚本只复算保存报告端点代数，未导入应用或科学模块、未重算 exp/log/tanh/sqrt、未读取目标正文、未运行模型/native/旧资格。未重复根和原作者完成的全档／全部 capture provenance 审计。

## 1. 44 行 W 及共同盒

正项 Taylor 的次数 k=0..96，首遗漏项97；当 |ℓ|≤16，余项后的比率≤|ℓ|/98<1，故几何余尾正确。负 ℓ 的倒数反序、2^-200 的定向整数取整均保守。−∞ 项严格为0，强制 Emit 的 (0,−∞,−∞) 严格总质量1。

从逐项指数区间求 W∈[L,U]，ε=max(|L−1|,|U−1|)<1，得到 |log W|≤ε/(1−ε)。raw action CE 与正规化 action CE 相差 −log(W)/4，因此 h=ε/[4(1−ε)] 同时控制上下偏移。44 行（10 active、34 forced Emit）的完整端点相加、ε/h/max-h 在独立 Fraction 复核中一致；本审不再次执行 Taylor 函数。

若共同 child 盒 I=[−7/20,1] 上 C0 单调，常子值的 Z=0 给 continuation 净值区间 [−1/3−cR,20/21−cR]，Emit 区间 [−cE,1−cE]。原保存 cE/cR 和实际 h 使合并上下界加减 h 后严格落在 I 内。故这是一项覆盖整次逆深度归纳的实数不变集证明，不是只检查原两个端点 child 在盒内。

## 2. 真实 raw law 与 native F64 输出严格分开

实数 law 定义为 p*=p/(p+q)、q*=q/(p+q)，increments 用保存两字，C=p*q*(Δx)^2，Z=(v+−v−)/Δx。此处 p*/q* 是精确有理数。独立复核20个位置 p+q 恰为1，但40次返回共80个 native normalized F64 字中8个与精确值不同，最大差1/2^54；原应用正确保留了它们，没有冒充相等。

由 |2 tanh z sech²z|≤2|z|，child RHS 偏导相对 p*／q* 的最大减量≤2AR/(Δx)^2。R=27/20 是区间宽，不是半径。所有20处满足 min(p*,q*)Δx²>2A·27/20，且两概率正、Δx>0，因此两偏导在整个 I² 严格正。独立复核全部 M2 左／右／margin 和范围，最小 margin 与保存值一致。

保存 native 的 covariance、normalization residual 或 z 不被当成精确 raw-law 运算。本证明也没有补出 native 运算→该实数 law 的完整数值误差界。这一剩余缺口已在结果范围中明确，不阻断所声称的实数结论。

## 3. 256/2205 的增益下界

原ρ≤1/8、κ≤1/16，且全盒 RHS 的隐式根位于(−1,1)，故 F′≤1+1/8+3/16=21/16。两 child 同增 τ 时 Z 不变、均值增 τ，得到 C0 至少保留 ατ，α=16/21。对于非同幅但均≥τ的增量，先用整盒单调性降低到共同增量，再用这个同移估计。

共同增量比较点也在盒内：new child≥old child+τ，new child≤1 且 old child≥−7/20。因此不需越出已证盒。动作／context CE 在固定相同 raw mass 下仍单调且平移等变，未正规化的 W 不削弱同移量。

有限深度2中，提前 Emit 的改善至少δ，继续分支至少αδ或α²δ；因α≤1，统一下界α²δ合法，并没有把提前 Emit 的误差错误地额外收缩。42个保存 gross 字的增量均严格大于1/5，因此实数 root gain严格大于

\[
(1/5)(16/21)^2=256/2205.
\]

独立复核保存字更紧下界为116562893907083/969769255698432；原 exact quality 版本为96509239/802928700。两者分别是以保存 gross 字或 exact quality 作终端实数的模型。费用常数相同，逐次 terminal 浮点减法误差没有被悄悄纳入该定理。

## 4. 两行静态优势下界

F_min(15/16)=(21/20)(15/16)+(1/50)(15/16)^3=8199/8192。它严格大于1−cE+h；设R*=15/16−cR<1−cE，逆深度归纳给每个 continuation 的值严格小于R*。各节点 raw CE 上界仍≤1−cE+h，从而归纳闭合。

根正规化 continuation 总权重 sC=(wA+wB)/W，用两个指数下界之和除总质量上界给合法 sC 下界。对收益 entropic CE，Jensen 给 CE≤加权算术平均；当 E=g−cE>R*，有

\[
U_{static,i}-U_{dynamic,i}>d_i+\underline{sC}_i(E_i-R^*)-h_i.
\]

应用使用真实 combined root fee 字差 d_i=288230376151711/576460752303423488，而非名义1/2000。两行独立复核得正下界，约0.03570434568342524与0.03051777519165547；权威值是报告中的完整 Fraction。共同 context CE 保留逐行最小严格下界。这里没有借用理想 floor=1/16 的概率下限。

## 5. 必须保持的声明边界

* 新共享头相对旧动态头的正增益，与同一新头 static 严格优于 dynamic，是两个不同参照；无矛盾。
* “保存词实数递归”从固定 gross、fee、coefficient、law 和 logpolicy 定义。它不是声称原保存 F64 root 落在这两个理论端点里；没有整个 IEEE 图外包。
* law、coeff、策略、费用、节点对应与 context 权重必须保持这些实际绑定。不移植到新 T 输入、不同 head/driver/actor、不同 depth 或 withheld cohort。
* 相同 context 函数／同 n=2 提供共同正权重；差值证明不要求其总质量精确为1，也不补造未保存的临时 log 字。
* 原科学、原失败 G、独立只读审计和本次数学应用的状态各自保留。本审不授予新运行或部署。

无需修改当前应用原件来支持上述结论；引用时保留这套实数对象定义及有限已曝光数据范围即可。
