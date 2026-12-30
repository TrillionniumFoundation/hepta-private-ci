# 四模态 allocation 有限求解器：独立完整源码与数学审阅

## 结论及绑定身份

**结论：`ADMIT_CONDITIONAL_SOURCE_ONLY`。** 在本包明确的固定 state、critic、W、R、D、凸费用及完整四维单纯形域内，未发现必须修改的数值公式、收敛证明或保存 checker 的确定语义阻断。这个结论不是一次运行成功，也不是一般神经 critic、真实硬 codec、shared W 或 HJB 全局最优资格。

本报告仅绑定以下冻结原件：

- 源根：`ndu_theory/four_modal_allocation_solver_v1`。
- `SOURCE_MANIFEST.json`：2,773 B，SHA-256 `3dd6aca0d67a10204e8ee3c2dc7c5b2b218785dd0325964cdcb93a8b622909cf`。
- 完整 `SOURCE_ORIGINALS.zip`：48,972 B，SHA-256 `86a77b823f03a94d4e55a792c59d26eb5b84a7dc4b3ebcfb883c4d2e6aa06ce7`，15 payload 加 manifest，共16成员。
- 数学稿 `THEORY_ZH.md`：16,562 B，SHA-256 `f662be33bd30f9bf8cd4d1ba6724efe78541bf02da4065cbad61215bedd0e1d4`。
- 父四模态 law manifest：`39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467`。

完整审阅三份活跃源码：`allocation_core.py` 14,506 B、`allocation_run.py` 9,567 B、`check_saved.py` 25,844 B，合计49,917 B。87,004 B 的 `ACTIVE_SOURCE_VIEW.txt` 还包含固定输入、理论和运行说明，不能把87,004 B全部计作三份Python源码。八个案例、完整数学稿、README、资源合同、作者自审及元数据封包器也已全文读取。父 law 的数学稿与 `four_modal_law.py` 已读；父 `check_four_modal_law.py` 只核原字与AST，不冒称再次完成其全部语义同行审阅。

独立元数据程序只使用标准库读字节、JSON、ZIP和AST，不导入任何项目源码。它核完整源目录、全16成员CRC/EOF/物理ZIP布局、五个Python AST、父七件原字、八例固定字段、资源计数及审阅前后源字节不变。元数据检查数量仅说明这些机器可核关系的覆盖，不能代替下文证明。producer、保存 checker、平方根搜索、优化迭代、模型、native、H、云以及refs操作均为0。

## 1. 被证明的目标与必要假设

目标是同一个固定上下文中的

\[
H(\alpha)=k+r^T\alpha+\tfrac12\alpha^TB\alpha-\ell(\alpha)
+c\beta\{1-\sqrt{1+\alpha^TQ\alpha/c}\},\qquad \alpha\in\Delta_4.
\]

这里必须保持 \(c>0\)、\(\beta\ge0\)、\(Q\succeq0\)、\(B\preceq0\)，费用有限、下半连续且凸。运行输入中的费用是线性加PSD二次项加有限 max-affine；该函数在整个实向量空间有连续凸延拓，故不存在一般闭边界费用缺少有限次梯度的困难。代码在 `allocation_core.py:105–155` 对数值字段、方法、预算及 \(-B,C,Q\) 的全部主子式施加检查。不是只检查对角或随机方向。

父 law 在规范切片 \(u=(1/2)^4\) 上给 \(R_{ii}=1\)、\(R_{TA}=-1/8\)、其余五对为 \(-1/64\)。`allocation_core.py:17–20` 的直接矩阵与 `check_saved.py:182–184` 从系数及方差写出的矩阵相同。二者始终采用 law 的 `(T,A,I,V)` 顺序，实际项目 `(T,I,A,V)` 必须同时对向量和矩阵两轴用 `(0,2,1,3)` 转换。

当 \(M=D^TD^2VD\preceq0\) 时，\(B=R\circ M\preceq0\) 的论证成立。取均值零、协方差R的有限噪声，任意x满足
\(x^TBx=E[(\operatorname{diag}(\xi)x)^TM(\operatorname{diag}(\xi)x)]\le0\)。对单一当前点，只需该点的B满足条件；全状态critic凹是更强充分假设，不是冻结案例已经证明的神经网络性质。

风险根是 \(\|(1,Q^{1/2}\alpha/\sqrt c)\|_2\)，所以凸；减去它且 \(\beta\ge0\) 给凹项。由费用下半连续，H在紧单纯形上上半连续，最大值取得。唯一性、可微性和正强凹常数不是存在性前提。

全部推导要求R、D、概率、critic及费用定义在本次α搜索中固定。若它们随α变化，遗漏的导数不能用本包gap补偿；有预算mask时需真实可行face的LMO，不能仍对全部四个顶点取max。Stop、reset和真实硬质量仍在外层另行比较。源码没有将allocation成功等同于这些外层门成功。

## 2. 风险曲率、退化切空间与唯一性

令 \(q=\alpha^TQ\alpha\)、\(A=\sqrt{1+q/c}\)。直接微分给

\[
\nabla H=r+B\alpha-\nabla\ell-\beta Q\alpha/A,
\quad
T=Q/A-(Q\alpha)(Q\alpha)^T/(cA^3).
\]

这里梯度前系数是β，不是cβ；Hessian外积项分母保留c。代码的值用cβ，而带符号梯度除法用β，二者一致（core:163–201；checker:207–246）。

PSD Cauchy–Schwarz给 \((z^TQ\alpha)^2\le(z^TQz)q\)，于是

\[
\frac{z^TQz}{A^3}\le z^TTz\le\frac{z^TQz}{A}\le z^TQz.
\]

下界使用 \(1/A-q/(cA^3)=1/A^3\)。另外
\(\sum_i\alpha_iQ_{ii}-\alpha^TQ\alpha
=\frac12\sum_{ij}\alpha_i\alpha_j(e_i-e_j)^TQ(e_i-e_j)\ge0\)，
所以 \(q\le\max_iQ_{ii}\)。固定Amax的根区间给一个向外的Amax上端，再取其三次方作分母，不会高估强凹常数。

在切空间 \(T_0=\{z:\mathbf1^Tz=0\}\)，若二次费用与B贡献至少m0、Q贡献至少mQ，则
\(\mu=m_0+\beta m_Q/A_{max}^3\) 是有效强凹下界。代码的m0用 \(C-B\) 的有理Gershgorin下界，并与0取max；由于它本来PSD，截到0是合法保守处理。

父R的行绝对和给 \(R\succeq(27/32)I\)。因此：

- 四个s非零：\(m_Q\ge(27/32)\min_i s_i^2\)。
- 恰一项s为零：写该坐标 \(z_j=-\sum_{i\ne j}z_i\)，有 \(\|z\|^2\le4\sum_{i\ne j}z_i^2\)，所以切空间下界 \((27/128)\min_{s_i\ne0}s_i^2\) 正确。
- 两项以上s为零：某个 \(e_i-e_j\) 是风险平坦方向；代码不给伪造正风险下界。B或费用仍可能带来强凹性，线性收益也可能给唯一顶点，故μ下界为0不能推出多解。
- β=0或全部s=0：风险梯度严格为0，根仍在至少1的域，无0/0；程序没有除以μ，只有μ>0时才输出距离界。

core:139–151和checker:193–202逐项对应。强凹时，由约束最优点的一阶可行方向条件，\(H^*-H(\alpha)\ge\mu\|\alpha-\alpha^*\|^2/2\)，因此保存的gap上界g给距离平方上界2g/μ。这里使用的是约束最优条件，未错误假设边界最优点梯度为零。

第一个案例的独立纸面基准也成立。由对称性写 \(\alpha=(a,a,b,b)\)，方程 \(R\alpha=\lambda\mathbf1\) 化为58a=65b、2a+2b=1，所以 \(a=65/246\)、\(b=29/123\)，且 \(q=\lambda=881/3936\)。该解析点未喂入求解器，也未在本审阅中运行求解。它不能当作八例实际结果。

## 3. 根区间、带符号梯度与完整单纯形gap

设S=2^48。对于x≥1，producer取
\(n=\operatorname{isqrt}(\lfloor xS^2\rfloor)\)。因n为整数，这等于 \(\lfloor\sqrt xS\rfloor\)。因此n/S和(n+1)/S夹住根；若 \(n^2=xS^2\)，上下端相等。checker不调用isqrt，而独立核 \(n^2\le xS^2<(n+1)^2\)、radicand来源、精确整平方分支及两个端点（core:88–93；checker:148–159）。每一个实际点与每个案例Amax都走该检查。

风险值的根前是负cβ，故下界使用根上端、上界使用根下端。对于可能为负的 \(\beta(Q\alpha)_i\)，producer显式交换除法端点；checker分别算两个商再min/max，属于独立的符号处理。取梯度区间中点后向下dyadic量化，保存其到两个端点的最大距离，覆盖真实所选超梯度。

根宽≤1/S且两端≥1，故倒数宽≤1/S。又 \(|(Q\alpha)_i|\le\|Q\|_\infty\)，区间宽≤β\|Q\|∞/S。中点向下量化误差严格小于1/S，故文中较保守的
\(e\le(1+\beta\|Q\|_\infty)/S\) 成立。代码逐点验证实际e没有超过这个统一界，不将误差设为零。

对任一合法凹超梯度g，\(H(y)-H(\alpha)\le g^T(y-\alpha)\)，全单纯形LMO给
\(G=\max_i g_i-g^T\alpha\ge0\)。因此G是全域条件regret上界。区间梯度 \(g_i\in[l_i,u_i]\) 中，\(g^T(e_i-\alpha)\) 的系数只有自身非负、其余非正，故其上界恰可取
\((1-\alpha_i)u_i-\sum_{j\ne i}\alpha_jl_j\)。代码和独立checker都使用这一符号结构，不以逐项绝对值或局部采样替代全域界。

`gap`保存的是所选超梯度G的区间。其正下界不是价值regret的正下界。非光滑时选择最小active plane给一个合法超梯度，但最优点也可能因该选择而有G>0。报告与代码均没有据此反证最优。

每个可行点的值下端都是H*下界；其值上端加gap上端是H*上界。取所有可行下界max与全部合法上界min仍夹住H*。退出必须满足 `global_upper-best_lower <= target_gap`；否则只因迭代预算结束输出 `BUDGET_HOLD`。没有容差容忍负gap、删掉失败案例或将HOLD重标为优化成功。

## 4. Frank–Wolfe递推与初点边界

光滑费用只有一个affine plane。由风险Hessian上界，
\(L\le\|C-B\|_\infty+\beta\|Q\|_\infty\)，
而单纯形直径平方为2，所以 \(C_{FW}\le2L\)。对近似梯度逐坐标误差≤e，取其最大坐标顶点v，真实LMO误差≤2e。具体是最优真实顶点与所选顶点两处误差，各至多e。

凹smooth下Taylor界与 \(G\ge H^*-H\) 给

\[
h_{t+1}\le(1-\gamma_t)h_t+2\gamma_te_t+\tfrac12C_{FW}\gamma_t^2,
\qquad\gamma_t=2/(t+2).
\]

首步γ0=1确实消掉未知h0。因此代码初始化 `fw_bound=0` 后，只从iteration>0才把该递推用于全局上界，未将b0=0当作初点最优。对于T≥1，乘积权重给

\[
h_T\le\frac{2}{T(T+1)}\sum_{t<T}(t+1)\delta_t
+\frac{2C_{FW}}{T(T+1)}\sum_{t<T}\frac{t+1}{t+2},\quad\delta_t=2e_t.
\]

固定e时得到2e+2C_FW/(T+2)的保守界。误差地板未趋零时，不保证任意ε都能达成。L=0也不会触发除零。

core:251–278记录同一点近似梯度、最小索引tie、步长、下一个点和下一递推界。checker:275–306从保存点独立重算这些关系，要求连续index、当前点严格等于前一步的next_alpha，没有可插入的另一条轨迹。它仅核已有点及其更新关系，不生成新的优化试验。

## 5. 非光滑投影、平均点与两种界的分离

core:204–216的排序阈值算法是精确有理Euclidean simplex投影。checker没有调用该函数，而以 \(x_i>0\Rightarrow y_i-x_i=\tau\)、\(x_i=0\Rightarrow y_i\le\tau\)、可行性及active-count/阈值等式验证投影KKT（checker:308–321）。投影严格凸，KKT确定唯一解；排序tie保持固定索引。

对 \(\alpha^+=\Pi(\alpha+\eta\tilde g)\)，非扩张性给距离平方递推。用凹超梯度不等式，并以 \(\|\alpha-\alpha^*\|_1\le2\) 控制近似误差，得到

\[
2\eta(H^*-H(\alpha_t))\le
\|\alpha_t-\alpha^*\|^2-\|\alpha_{t+1}-\alpha^*\|^2
+\eta^2\|\tilde g_t\|^2+4\eta e_t.
\]

求和后，使用初点到单纯形的最大平方距离
\(D_0^2=\max_i\|\alpha_0-e_i\|^2\)，便得到理论式(15)。程序累加的是每次真正更新前的 \(\alpha_0,\ldots,\alpha_{T-1}\)、值上端、近似梯度范数及误差；没有混入未使用的最终 \(\alpha_T\)。每个t>0处的 `projected_average` 是历史点平均值加误差的全局上界，不能被误读为当前点的regret上界。

终止后若至少更新过一次，程序另外评价真实平均点。checker要求恰有一个最后的average记录，完整比较平均坐标、`iteration=None`、`update=None`，并核每个参与平均的原点，不能以某个较优标签替代平均点。

理论式(16)也成立：维度4使 \(\|\tilde g\|^2\le4M^2\)，\(D_0^2\le2\)、T=m²、η=1/(2Mm)，距离项≤2M/m、梯度范数项≤M/m，加上2e地板即3M/m+2e。源码使用较紧的实际累加界，不强迫粗界通过。M为0时其统一误差预算仍正，故步长分母不会为0；常数例可由零gap直接退出。

额外smooth强凹投影距离率只在文中更强的邻域Hessian假设下成立，源码没有依赖它。文中也正确拒绝将一般边界最优点的价值损失上界写成L乘距离平方的一半；一阶梯度项不能无条件删除。

## 6. 保存 checker 的完整性与独立性

独立性在这里是独立标准库实现、完整保存数据消费和不同证书核法，不是声称一份源码能替代实际来源准入。

| 保存关系 | 对应独立检查 | 已核边界 |
|---|---|---|
| 固定输入/parent/law顺序 | checker:427–441 | 完整CASES原字pin、原词1/2、固定置换；不接受一般u |
| 全部PSD主子式 | checker:125–145、185–187 | 排列式行列式，区别producer消元；8×3×15个至多4阶主子式 |
| A与Amax根 | checker:148–159、193–194、219–221 | 保存相邻平方不等式及整平方分支；0新根搜索 |
| 每一点值/超梯度/误差/gap | checker:207–246 | Qa、q、active planes、负号、量化及完整四坐标关系 |
| 连续迭代与选择 | checker:260–306 | 每条记录字段集、index、case、same-alpha、FW tie与下一点 |
| 投影及平均 | checker:308–322 | 独立KKT、真实used points、唯一末尾average |
| 全局上下界与所有HOLD | checker:285–331 | 原候选上界来源、严格更新规则、最终整份summary类型敏感比较 |
| 全源与十二原件 | checker:350–358、411–454 | complete namespace、全长度/SHA/EOF、首尾重读、目录token |
| 真实进程/normal/云所有权 | 不由本checker填入 | `runtime_normal_owned_lifecycle_root_admission=null`；必须外层另核 |

数值记录通过规范约分Fraction字符串解码；每个保存point中的Qa、值、近似梯度、gap、root及投影阈值有明确Fraction类型门，整份summary用`same`核类型，避免bool/int/float等值顶替。JSON list与producer tuple的比较被明确作为该JSON边界处理：保存checker统一decode并以`same`对list/tuple序列比较；没有225旧wrapper那种直接把live tuple返回与JSON list返回比较的门。

完整source/hash关系不能单独证明操作系统调用真实成功；外层必须绑定该manifest、实际normal、start/status、完整stdout/stderr和producer输出。作者README已经将这部分列为外部准入，不存在已完成Colab/carrier/owned释放的伪字段。

## 7. 资源、source-before/after与失败保全

冻结结构上界由七个smooth例各128更新/129点，加一个nonsmooth例64更新/65迭代点及一个平均点得到：960更新、969点、加8个Amax共977风险根区间，另有两次小整数64的isqrt用于预算。没有额外FD、模型、物理kernel或旧native调用。

输出为8份trace，每份≤3MiB、每行≤64KiB；另4小件各≤128KiB。总文件内容硬帽为25,690,112 B，全部单文件低于4MiB。超过行/文件帽会FAIL，不允许丢点、删case或仅保summary。固定维度与步数给有限结构，不等于已经证明120秒/256MiB必能完成；有理分母增长、实际CPU及fsync耗时仍须真实执行观察。

producer工作/关闭/绝对墙钟为120/最多30/150秒，CPU110/140秒；reader为60/最多15/75秒，CPU60/75秒；二者AS256MiB、FSIZE4MiB、NOFILE64、单CPU、nice至少15、core dump为0。现有硬限制只进一步收紧，不擅自升高。外层建议timeout180/90秒仍必须真实绑定。开始计时在各模块START，解释器最早启动部分由外层覆盖。

producer在源码全量首次SHA后才导入本地数学模块，拒绝预载同名模块并核实际`__file__`；完成所有八例后全量再次核source。逐条trace写后fsync，完成trace再全读；小件O_EXCL写、fsync、父目录fsync、全读相等。新输出必须是全新绝对目录，在只读source之外；保存reader另在原件目录之外。

工作错误先进入一次有限关闭；关闭signal直接exit124。失败不自动重试，已fsync前缀不删。失败中的当前trace可能已存在而尚未列入STATE完整输出pin，这不是完整成功trace；下一层收集器必须按实际文件收齐失败前缀，不能只提取`STATE.outputs`后声称全档。源码的成功reader要求十二件完整成功原件，拒绝把这类前缀当完整资格。

### FMA-C01：最终写盘错误与早期成功字段的边界（非数学阻断）

`allocation_run.py:198–214`在写STATE前构造`state['passed']=success`。若STATE的持久化或回读随后失败，程序把进程返回变量改为False、向stdout对象加`preservation_error`、返回1，但没有同时把该对象中早期的`passed`改为False。磁盘上也可能已写入较早的STATE原字。保存checker自身在最终报告写入失败时同样可能留下一个先前序列化的报告；其stdout明确false且exit1。

这不破坏本合同已要求的“实际exit0 + 完整日志 + 无保全错误 + 独立保存检查”组合门，也不产生错误的数学证书，但**不能只看磁盘或stdout的一个`passed=true`字段**。本报告不要求改冻结3dd6；根的运行carrier必须遵守已有完整外层准入。若以后专门修订该外层，宜将最终保全错误后的权威receipt明确标False，同时保留早期写入原件，不回写掩盖失败。

同样，任何工作异常发生后，producer并不承诺一定完成SOURCE_AFTER；它保证的只是已fsync前缀。完整SOURCE_AFTER是成功条件，缺失时只能保留FAIL，不能根据before快照推定after未变。输出创建/资源设置在try之前的拒绝也不保证生成STATE；没有已创建原件时应依正常进程错误保全。

## 8. 真实接入前仍未闭合的范围

1. **没有actual。** 八例是否达到1/1000、多少例HOLD、实际时间/RSS/字节，以及producer和reader是否正常退出都未在本审阅中执行或预填。
2. **参考系数域有限。** 一般u产生的无理R、神经critic值/一阶/二阶导数、真实费用的凸性与可行域都还需来源及严格误差资格。本包固定的八例不能替代这些接口。
3. **系数误差式(18)成立但需要全域前提。** 在两个Q都PSD、相同c/β时，根差给βeQ/2；加上线性、二次、费用、常数误差得到E。代理gap g只给真实条件regret≤g+2E。经验MSE、单点FD及某条实际梯度不是这一uniform E。
4. **部署份额要真实可行。** 机器份额必须按实际词证明非负且和恰为1；若只改变α，额外损失可由G∞乘L1位移控制。若同时改变law/route，仍需新系数误差，不能只算坐标漂移。
5. **非凸启用费用不在凸求解内。** 文中正固定费的完整15个非空support枚举论证成立，但源码尚未实现它；也没有新增或删除真实费用。
6. **外层目标独立。** allocation Hamiltonian条件改善、共享W的条件surrogate梯度、实际hard codec/ordinary paid-J严格改善是三个独立事实。本源码不调用真实端点，不能据此推断真实训练收益或全局最优。
7. **云载体未实现。** 本包仅CLI源与建议normal，没有Colab/Kaggle allocation、artifact/release/正常请求准入。后续carrier要完整保存12原件及失败前缀，并保持上述资源与全检查，不能把旧其他实验的云PASS贴到这里。

## 9. 审阅产物及使用方式

`STATIC_METADATA_RESULT.json`记录精确字节/AST/结构检查；`READSET.json`列原件pin；`readset/source/`保留全16成员；`readset/SOURCE_ORIGINALS.zip`保留指定整ZIP；`readset/delivery/`保留五份审阅上下文。`VERIFY_METADATA.py`是本审阅实际运行过的独立元数据代码，不是候选或保存checker。

本报告可作为根首次有限运行前的条件源码同行证据。其结论明确保留FMA-C01的正常退出/保全边界，以及全部资源/数学/真实模型资格的未执行范围。原3dd6冻结源和所有作者原件均未修改，根审旗标与未来actual均保持null。
