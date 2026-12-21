# 恢复端点质量变化的精确分解与失败解释

## 范围

这是接收器之后的静态方法附录。它不计算任何新的候选、分数、Gram 或 VJP，不修改已冻结 L2 作业或接收器，也不依据 heldout 数据选择方法。实际应用必须先取得 ROOT 对 full_theta_phase1_l2_receiver_v1 完整正常结果的接收。这里只给代数恒等式、充分条件和诊断边界，不能把生产者概要当作独立数据结论。

物理目录固定为每个训练 context 的 73 条叶路径。参数改变可以改变媒体、离散分配和公开分组，但同一物理叶序仍能用于逐路径比较。若某条 law 在某个端点 unavailable，则该端点/law 的分解也 unavailable；不得只挑可用路径重新归一化。

## 1. 唯一主分解

固定 context、modality、law，记 baseline 与候选的叶质量为 q_i、q'_i，概率为 p_i、p'_i。它们来自同一原物理路径；所有概率非负且各自和为1。质量在[0,1]。定义

D_codec = Σ_i p'_i(q'_i-q_i)，
D_allocation = Σ_i(p'_i-p_i)q_i。

则严格恒等：
Q'-Q = D_codec + D_allocation。

证明只需在 Σ_i p'_i q'_i − Σ_i p_i q_i 中加减 Σ_i p'_i q_i。没有小步、可微性、独立分组或固定 Hamilton cell 假设。q 可取原精确byte-edit或sample-MSE有理数；p取原实际F32词对应的完整有理law，因此整个分解可使用精确有理运算。

D_codec 是在候选分配下重加权的实际媒体质量变化，D_allocation 是在baseline质量固定时的重新分配贡献。两项的符号不必相同。本式不是梯度归因，也不是因果实验：同一个θ同时影响两项，不能把它们当成可独立操控的两组参数。

按当前冻结物理目录，两阶段law的概率可包含0，公式仍成立。原真实公开分组若改变，不妨碍这个线性质量恒等式，但它会影响递归NDU：不能直接把该质量分解作为NDU分解。

## 2. 可以直接核验的逻辑结论

若一条law的全部叶概率不变，则D_allocation=0，所有质量变化来自候选媒体在该固定law下的加权变化。对于legacy，若同context所有9个实际Hamilton节点的count完全相同，则全部73叶概率相同。这是充分条件；仅一部分节点相同不能代替完整概率向量比较。

反之，如果全部叶媒体质量相同，则D_codec=0，变化完全来自分配。仅看到某个mode的多数payload相同不够：一份payload可能被多叶重用，概率权重也不同。

记TV = 1/2 Σ_i|p'_i-p_i|，baseline质量范围R=max_i q_i-min_i q_i，则

|D_allocation| ≤ R·TV。

证明：写q_i=(min q)+r_i，ΣΔp=0消去常数；正负质量各为TV，0≤r_i≤R，所得上下界分别为±R·TV。由此D_codec≥R·TV足以保证质量不回退。但这是充分条件；不满足该松界不能证明实际退步或不可行。

逐路径q'_i≥q_i也不独自保证Q'≥Q，因为可能把质量权重移向较差路径；配合D_allocation≥0才足够。反过来，即使部分路径质量下降，总期望也可能增加。因此不得把单个head/payload改善率等同原每context质量门。

## 3. 为什么总缺口下降不保证96条不回退

原Phase I目标以每坐标target_j=max(κ_j,Q0_j)定义缺口
d_j(θ)=[target_j-Q_j(θ)]_+，记录(max d_j, Σd_j)。

考虑两个合法质量坐标，Q0=(1/2,1/2)，κ=(1/2+d,1/2)，0<d<1/2。取候选Q'=(1/2+d/2,1/2-ε)，0<ε<d/2。baseline缺口是(d,0)，候选是(d/2,ε)。最大和总缺口均严格下降，但第二个质量坐标严格低于Q0。

此处 d 与 κ 仅用于门之间逻辑关系的反例，不替换真实原32κ，也不声称当前共享神经参数类能独立实现这两个质量点。

所以“缺口下降、norm/text/domain通过，但不回退门失败”完全可能。它既不说明接收器不一致，也不证明原共同可行集为空。对有限提案而言，先保持完整96门，再诊断哪一贡献造成负ΔQ；不能把严格不回退偷偷改成平均不回退或带未授权容差。

## 4. 与保存的质量代理相连时的限制

有限方向模块中的J是历史固定反馈proxy的VJP。实际codec、反馈进入flow、policy概率和Hamilton分配都可能改变。即使保存的线性约束Jd≥0成立，也不直接推出上述实际ΔQ≥0。需要分别处理：

1. 有限Hildreth及系数cleanup后的真实代理残差，而非优化器的理想可行解。
2. F64方向、box投影及F32参数舍入导致的实际编辑。
3. 模型非线性以及历史固定feedback代理与当前实际feedback的差异。
4. codec量化与非法/不完整输出。
5. 连续、fine64、legacy三种分配律以及公开分组边界。

本次接收器只独立闭合实际第2项与真实端点的媒体、law和门，不独立重构Jd或Gram。若要把某个实际退步归因为“代理误差”，还需要一个明确固定预算的保存梯度×实际编辑精确收缩任务；不能仅比较生产者打印的model residual就称微分路径已证明。

## 5. 量化界只能在明确理想变量下使用

一个独立的通用引理：假设理想样本z_i、target t_i及量化样本r_i都在[0,1]，且|r_i-z_i|≤ε。令quality(x)=1−mean((x_i-t_i)^2)，则

|quality(r)-quality(z)| ≤ 2ε。

因为差的每项是(r_i-z_i)(r_i+z_i-2t_i)，第二因子的绝对值≤2。若r为M等分格点的nearest rounding，ε≤1/(2M)，可得每端点≤1/M，两端点差的安全误差≤2/M。边界饱和、浮点算术和反馈依赖若尚未满足该引理前提，必须另外处理，不能直接套用。

这种全域量化界通常远松于很小的恢复收益，故它不能代替实际codec端点验收。更精确的范围界或固定格点间的局部结论可能有用，但只有经真实输入/节点绑定才可使用。文本target κ=1是精确等号边界，不能用连续soft CE接近1代替实际byte equality。

## 6. 下一次可执行诊断的固定菜单草案

若ROOT需要执行分解，可只消费本次独立receiver已保存的完整leaf vectors：

- 全部3候选 × 3laws × 8contexts × 4modalities，共288个坐标；无删选失败或成功坐标。
- 每坐标73叶，固定计算D_codec、D_allocation及ΔQ，并精确核三者恒等、原已有质量记录和原不回退布尔值。
- 同时保存每个候选/context/law的完整TV和baseline质量range界，不能以这些松界替换实际门。
- 对unavailable law保留32个None位置；不分解也不重新归一化。
- 不读eval、不调用codec/model/VJP/solver、不更新候选或selected、不重求任何NDU inverse。
- 这只是数据诊断。资源、输入正常终态和具体pins必须在新合同中冻结后由ROOT执行；本附录没有运行授权或实际结果。

该菜单能够区分“真实媒体质量贡献”和“真实分配贡献”，仍不能单独解释历史代理为何给出该方向，也不能宣称下一个恢复候选已经存在。

## 7. 当前保存的代理残差不能被误读

已正常完整回读的原 FINITE_PROPOSAL.json 为1,127,358 B，SHA256 4b5d0c140f0dbe3477b3c83ee8a419aae017f7f9ef1a317337e8ee4ccc4994b3，Git 097aae73d35cf00db210e857c769408d5d3bf2f7。其保存字段 after_cleanup_max_nonregression_violation=0，after_cleanup_max_quality_violation=8.189110368714572e-8，gamma=2^-10。

ROOT另行委派T只解码保存的192个F64残差；其报告为：cleanup后nonreg有24个零、72个正、0个负；full-quality有22个负、24个零、50个正。这是保存数据的解释，不是本附录执行了矩阵收缩。所有16个先前Hildreth iterate保存的minimum_residual为负，也不能因此推断cleanup后nonreg为负。

这些打印/保存的F64残差不自动等于对原保存A、c做精确有理收缩的证明，更不等于实际codec不回退。当前不能把真实负ΔQ归因于“线性nonreg本来就为负”；两项质量分解先陈述实际叶数据事实，代理误差的机制仍需后继独立、预先固定的收缩或余项界。

若能另行证明精确represented A c≥0且||c||1≤1，令t=max(0,max_j(δ_j−(A c)_j))即可得到原线性elastic模型的可行t≤t0。这只是固定模型的命题；不会修复任何实际媒体输出，也不是共同可行θF。

## 8. 本包程序与实际状态

decompose_quality.py使用全部288坐标，source/INPUT之外仅消费复制到新inputs目录的五份独立receiver报告。源码的archive身份表只作不可变元数据核对；原媒体和旧desktop路径不重新打开。它不读FINITE_PROPOSAL、不重算proxy/Gram，故不会把两项不同的独立任务混为一次证明。

ROOT已报告独立receiver正常终态和四份输出针；本源码冻结时完整ROOT_NORMAL及终态原字节仍待实际绑定，INPUT.template不具运行授权。程序与资源边界详见PROCESS_DRAFT_ZH.md和WORK_BUDGET.json。后续固定媒体行为策略可行性分析另见FIXED_MEDIA_BEHAVIOR_ZH.md，尚无LP或新候选执行。
