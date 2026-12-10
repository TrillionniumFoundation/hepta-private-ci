# d=4、两时步、D/E四臂：信息维数与可辨认性实验草稿

**状态：前瞻设计草稿，未冻结、未打包、未执行。** 当前d=3三核12步CD包完全独立，字节不变。本草稿只使用真实 `60f4d384` 的 `Model("diag_ssm",...)`，不实现一份替代递归模型。独立数学核验可以复算归档方程；这种读取原件的数学计算不能冒充真实source调用。

## 1. 本次要改变的研究判断

本次问题不是“clone数值是否不同”，而是：

1. 一次实际更新后的完整history→state映射，能否在固定两步历史附近提供8个独立且可在源浮点计算中分辨的变化方向？
2. 这些方向的最小奇异值/逆条件有多差；形式上非零的尾数是否根本无法通过当前精度使用？
3. D、E各自无效而联合有效的信用相互作用，是否出现在原BPTT的**pre-clip梯度**中？
4. 固定外生action查询的真实head能否读出这些方向；U′满秩是否仍被Wy/激活/query集合丢失？

任务准确率、闭环控制改进和RSI均不在本轮结论内。四臂没有必要增加seed搜索或长训练。

CD 已完成后的独立原件审阅进一步发现：旧 active D 的列仍成对相同，实际三个 state→head 矩阵均有精确 Fraction rank 4。主推导保留的一般 rank≤5 上界正确但不紧；详见 `../recurrent_symmetry_release_research/results_v1/independent_scope_review_20261209/INDEPENDENT_RESULT_REVIEW.zh-CN.md`。本草稿的 rank-4 反对称 D 改变的是这个具体结构障碍，没有重跑或改写旧实验。本轮补订前的草稿保存在 `pre_result_review/`。

## 2. 实际父体及不可替代的前置检查

建议固定constructor seed=41，input=4、action=2、output=3、hidden=head=4，原Adam lr=0.003、clip=5、epsilon=1e−8。只将父体Wy前两列设为0、第三列设为κ=1/8、by=0；m/v/step原样为0。**保留实际构造器生成的Wx和Wh的state块U，不默认换成I来制造可逆性。** 这仍是显式cold readout fixture，不是训练过的生产parent。

在任何loss/BPTT之前，归档真实参数并将每个Float64视为精确dyadic，用Fraction消元计算Wx与U的determinant、rank、inverse。不得以“Gaussian几乎总可逆”、`numpy.matrix_rank`默认阈值或浮点det不等0代替证据。若任一矩阵精确奇异，记录本seed前置失败，不换seed、矩阵或任务。

若可逆，同时保留严格范数界：σmin(Wx)≥1/||Wx⁻¹||F、σmax(Wx)≤||Wx||F；U同理。精确可逆不意味着条件良好。Wx与U是两个不同矩阵，必须分别检查。

Wx=U=I可以作另一个明确声明的存在性fixture，但不与本推荐方案混用；若将来改选，必须在冻结前公开修改设计，不能见到实际seed结果后替换。

## 3. 输入factory：参数条件化几何探针，不是fresh任务样本

固定目标投影

\[
z_1=(1/4,1/2,-1/4,-1/2),\qquad z_2=-z_1.
\]

先用精确Wx⁻¹计算x_t=z_tWx⁻¹，再按预声明规则将x舍入到最近的2⁻²⁴ dyadic网格（恰好中点时 ties-to-even），保存转换前Fraction和实际Float64。该规则只读取初始化参数，不读取loss、标签、梯度或已完成实验结果。它用于构造定理需要的点，**不是独立于模型参数的科学数据集，也不计fresh confirmation**。

实际参数/输入仍须独立核：|x_j|≤2²⁰、实际实数投影|x_tWx|≤1、每个投影对差至少1/8。失败不重选探针。固定中心差分步长ε=2⁻¹⁶；归档并以Fraction核每个实际x±εe_j确实对称、没有被Float64舍入吞掉。八个history坐标各两个方向，共16个perturbation，固定顺序并一次batch评估。

预设四个外生action为(0,0)、(1/4,0)、(0,1/4)、(−1/4,−1/4)。它们不读取state或evaluator。首个action随forward计算，另外三个可用原predict_from_state做一个batch=3的调用，所有行共享同一已计算state。

另复用 after-stencil 的16个源状态，每臂一次原 `predict_from_state(batch=48)` 补另外三个 action 的16点响应，顺序固定为 action1全部16点、action2全部16点、action3全部16点。它增加192个真实head样本，**不增加 recurrent forward、BPTT 或 Adam**。

## 4. 四臂与两时步学习信号

宽体hidden=head=8，C=J=[I4 I4]、A=B=Cᵀ/2、K=[I4;−I4]。使用主推导的D=ρKKᵀ、E=γKF，γ=1/8，F每行为(1,−1,0)，ρ=1+max|AUJ|。ρ和U+D的浮点舍入按精确dyadic原件核对，不能把理想ρ−L=1当作实际数组事实。

| 臂 | D | E | 作用 |
| --- | --- | --- | --- |
| none | 0 | 0 | 普通复制宽化与一次原Adam基线 |
| D-only | ρKKᵀ | 0 | state→head矩阵可满秩，但JE信用项缺失 |
| E-only | 0 | γKF | head可收到normal信用，但state输入仍经rank≤4压缩 |
| D+E | ρKKᵀ | γKF | 检查联合信用与新增history方向 |

每臂从同一个cold宽体独立深拷贝；无warm moments映射或owner身份重绑。学习episode也明确采用**两个零事件**、一个零candidate action、label0。与之前d=3包的单事件学习不同，diagonal的本轮实际bias梯度因子应是

\[
g_{bx}=(1-\alpha)(1+\alpha)\lambda=(1-\alpha^2)\lambda.
\]

不能照搬单事件的1−α。Wx和decay梯度为0；最终state/action/hidden均为0，故Wh、Wy梯度也为0。by梯度非零，四臂loss均为log3，均需一次真实fit_step。每臂一次显式source BPTT存档，fit_step内再实际BPTT一次；不把外部梯度塞给源优化器。

head bias **bh 也会真实更新**：其 pre-clip 梯度就是 q′，E-only 与 D+E 可让 bh 的复制对分化；D-only 与 none 的 bh 在理想公式中保持复制。Wh/Wy 不变不能写成“head 不变”，后续读出式必须使用各臂实际更新后的 bh/by。E-only 的 head 分化本身也不证明 recurrent history 维数增加。

信用主判据使用四臂**未clip的原梯度**：

\[
g_{D+E}-g_D-g_E+g_0
=(1-\alpha^2)\odot(q_ED^T).
\]

其中q_EDᵀ两个半部是−2γρ和+2γρ。global clip和Adam非线性不能当作这个线性相互作用式的一部分；它们另行逐坐标核验。后态不要求四臂更新有相同norm/clip，须如实记账。

## 5. history Jacobian：严格实数界与源有限差分各做什么

连续参考函数定义为：把**实际归档参数和输入Float64当作精确实数常量**，再用数学sigmoid/tanh与普通实数运算定义source方程。IEEE逐次舍入的程序本身不是一个处处具有该经典导数的光滑函数，不能把参考Jacobian标成“机器程序的精确导数”。

对每臂前/后态，按真实Wx、decay、bias和实际投影建立四个K_i。α使用数学sigmoid(decay)，同时保留source计算的α以量化实现差异。用严格区间求detK_i和Frobenius范数，进而计算

\[
L_J=\min_i\frac{\underline{|\det K_i|}}{\overline{\|K_i\|_F}}
\frac1{\overline{\|Wx^{-1}\|_F}},\quad
U_J=\max_i\overline{\|K_i\|_F}\,\overline{\|Wx\|_F}.
\]

若L_J>0，参考Jacobian的rank8成立，并有κ₂(J)≤U_J/L_J。若det区间含0，只报告未判定，不调用默认rank阈值补判。

U、Wx 的精确可逆与理想 `diag(U,2ρI)` 分块不替代 **实际保存 U′** 的检验。参数相加逐项舍入可能破坏理想 CD=0/DJᵀ=0；应另外存实际 U′ 的精确 Fraction rank、非零 minor 或 inverse、约束残差，及实际矩阵对理想构造的误差。初始源 logits/state 的匹配门与这份误差预算绑定，不能从几次 probe 一致升级成全域浮点函数相同。

区间草稿使用**固定2⁻²⁵⁶网格的有向端点**，每次乘除立刻向外舍入，避免Fraction分母随矩阵/函数运算链无限增长。exp经二分range reduction到|y|≤1/8，48阶Taylor并用(8/7)(1/8)⁴⁹/49!界定统一余项；之后区间平方、正分母除法构造sigmoid/tanh/sech²。平方根用整数平方根给相同网格的向外界。exp输入绝对值≤64，区间运算≤200万次、数学核验≤120 CPU秒，并有端点/精确消元位数门；超限报告incomplete，不偷偷降精度。所有模型参数来自已保存原件；不导入模型、不新增source调用。有限算术核验通过不替代对完整区间实现和适用条件的独立审阅。

对source实际state的16点中心差分，存全部原forward值。diagonal函数对单个history坐标的三阶导数满足

\[
|\partial^3 s_{i,\pm}/\partial x_{t,j}^3|
\le2c_{t,i}|Wx_{j,i}|^3,
\quad c_{1,i}=\alpha_i(1-\alpha_i),\ c_{2,i}=1-\alpha_i.
\]

因此每坐标中心差分截断界为ε²c|Wx|³/3。这个解析式可作独立交叉检查。草稿 verifier 的主门更直接地将**保存的源中心差分矩阵**（Float64输出按精确dyadic读取）减去严格区间Jacobian，每坐标取覆盖该差的绝对上界，形成E_FD。其Frobenius范数同时包含这批stencil的实际截断与源数值误差，不需要把任意默认SVD阈值当证据。另用区间函数评估已保存的两个端点，分开报告参考差分截断量和源端点偏差；这些是数学复算，不是新增source调用。

建议区分两项结果：

- `REAL_REFERENCE_RANK_8`：L_J>0。
- `SOURCE_RESOLVES_HISTORY_8`：L_J>4||E_FD||F，且L_J大于三个负控**源差分**tail奇异值上界的4倍。后者为各负控参考tail界再加其完整FD误差，不能遗漏负控自身的数值噪声；这两个固定4倍余量不是结果后选择。

前者通过而后者不通过是有价值的否定结果，不能放大bias、换输入或换epsilon救回。

对三负控，不以参数尾数差宣称rank8。用两行平均构造rank≤4参考J_sym，核

\[
\sigma_5(J),\ldots,\sigma_8(J)\le\|J-J_{sym}\|_F.
\]

这个上界可由归档的实际bias差和主推导式(5a)传播到Wx得到；即使float后态使形式det非零，也能判断额外方向是否只在不可分辨的舍入尺度。

## 6. 读出是独立门，不能由U′可逆代替

对四个固定action，计算原head实际logits并保留head activation；采用两个softmax公共方向不变的log-odds对比(ℓ0−ℓ2,ℓ1−ℓ2)，合计8个输出。连续参考的state读出Jacobian为四个

\[
R W_y'^T\operatorname{diag}(1-v_a^2)U'^T,
\qquad R=\begin{pmatrix}1&0&-1\\0&1&-1\end{pmatrix}
\]

按行堆叠。输出用原predict_from_state验证，导数用保存参数/缓存的独立区间式计算，不能另外造一个推理实现充当source观测。

若需要给严格σmin界，可对区间矩阵中点M做精确Fraction逆，使用σmin(M)≥1/||M⁻¹||F，再减区间半径矩阵的Frobenius范数；下界≤0时只能写未证明，不能换action直到满rank。ordinary浮点SVD只作为描述值并披露算法/阈值。

本fixture中none/D-only的Wy前两列仍为0，四个action的两对比导数逐对重复，读出rank至多4；E-only的U′仍rank≤4。D+E虽然避免这些结构障碍，**四个固定query仍可能近乎共线或非常病态**。若history满8而读出不稳定，应结论为“新增state方向当前不可可靠读取”，不可写成任务能力增益。

新增的batch48读出stencil使每臂都保存了四个action、八个history坐标的源响应。将8个log-odds对比对history的源中心差分与区间 `R·J` 比较，计算完整误差上界E_comp；只有 `L_R>0`、`L_R L_J>4||E_comp||F`，且同一乘积超过各负控composite FD误差界的4倍，才记 `SOURCE_RESOLVES_COMPOSITE_8`。三个负控的参考复合映射rank≤4，所以其源差分额外奇异值不超过自己的FD误差界。对于无E两臂，除了Wy前两列精确0，还核源有限差分的两对比行逐action完全相同，作为明确的rank≤4否控。D+E的读出/复合门可能失败或未判定，原件保留，不换query、epsilon、seed或γ。

噪声/量化先只给预先声明的局部线性敏感度表，例如每state坐标误差界2⁻⁵²、2⁻³⁶、2⁻²⁴时的逆放大范围。它不是实测硬件噪声，也不是整个邻域的非线性恢复保证。真正任务评估另立协议。

## 7. 最小源调用账单（batch和样本工作量均列）

parent仅做一次base history forward和一次batch=3的其它action预测。四臂分别做：before base forward与batch=3查询；显式BPTT和fit内BPTT；after base forward、一次batch=16的固定差分stencil forward、一次batch=3查询、一次复用stencil-state的batch=48查询。所有source.forward的history长均为2。

| 原操作 | 物理调用数 | 样本/事件工作量 |
| --- | ---: | ---: |
| constructor | 2 | 一个narrow parent、一个wide template；4臂深拷贝 |
| source.forward | 21 | 81条两事件history，其中8条为实际BPTT内部forward |
| loss_and_grads/BPTT | 8 | 4次显式+4次fit内；每次batch1、T2 |
| 原fit_step / Adam | 4 | 四臂各一次真实更新 |
| predict_from_state | 13 | 9次batch3与4次batch48，共219个额外action查询 |
| _head | 34 | 300个head样本评估 |
| _step | 42 | 162个state事件评估 |
| initial_state | 21 | 每次forward重置 |
| coarsened loss | 8 | 8个训练样本 |

这里的batch节省Python调用开销，不把16个差分输入伪装成一次样本工作。数学区间、消元、Jacobian/SVD、原件核验和序列化成本另计完整CPU/wall。预计无GPU必要；尚未执行，不能把预计CPU写成实测。未来外层仍需child回收、失败归档、全tar成本和预先封存SHA。

## 8. 决策与停止条件

本草稿仍需独立审阅区间实现、两事件BPTT因子、batch工作量和rank/条件数报告规则后才能冻结。没有新worker或新job。候选结果不论正负都能决定下一步：

- Wx/U实际奇异或probe不可辨认：说明固定自然初始化不满足本轮条件，不换seed。
- 联合梯度式失败：先关实现/源映射机制，不开任务campaign。
- 联合history rank8但数值余量不足：下一问题是conditioning/precision/学习速率，不是增加更多cell类别。
- history方向可分辨而读出病态：需要head/query训练或普通读出基线，不宣称完整系统已利用8维。
- 两个层次均通过：仍只能进入新任务与equal-total-cost强普通基线比较；不能直接通过任务或RSI。

## 9. 未冻结实现的接续边界

可在独立 `experiment_draft/` 准备 worker、protocol 和只读 verifier，但必须标明 DRAFT 且默认拒绝调用模型。当前批准只覆盖草稿；root 完成独立审阅、确认精确源 hash、所有数值门与完整调用账单后，才能另行冻结并使用 HeptaRuntime 的 Colab/Kaggle。写好代码或静态解析成功不等于已经运行它，也不能提前给四臂、rank、condition number 或任务效用填写通过结果。

目前该目录已准备原source vendor、worker、protocol、区间模块和archive verifier；worker及archive verifier未执行。区间算术用与其range-reduction算法不同的512项正Taylor/Fraction余项oracle完成113项有限数学检查，0fail；这不是d4模型实验，也不是整个verifier的独立通过。具体范围、证明义务、未解决冻结前事项见该目录README和原始检查JSON。
