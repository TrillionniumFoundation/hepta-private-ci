# 有限联合目标律的终端求解器：实现与资格合同

本片把已经审阅的终端几何命题落实为一个**固定步数、完整计费、可反传的有限求解器**。它使用事先可见的完整联合目标分布，分别为每个有限离散输出候选求解连续输出，再按统一净效用选择。本片首轮只做合成数学资格，不改已有 QVI、原生执行器、任何旧训练或验证结果。

执行环境重连使未发布草稿丢失，现目录按已审理论和接口记录重新构建。唯一直接存活的 `qualification_bridge.py` 原字另存恢复证据；现在的资格文件使用 `finite_qualification_` 前缀，避免与冻结上游 `qualification_support` 同名导致错误模块绑定。重建不是一次科学复跑：此前和本次冻结前均未导入执行本片科学模块。

## 1. 复用结论与信息合同

几何证明来自已发布的 [终端联合律理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed3a1975a3664d7414f77d231a0cb25b5c5a0f12/experiments/multimodal_output_portfolio/terminal_joint_law_solver_20261225/THEORY_ZH.md)，其 SHA256 为 `f0b430a2c1ade8ccf579c057378c031cd0712487b5aca71ca8dacaaf09220348`。完整条件目标律及单次积分接口复用 [冻结源码 d062b73b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d062b73b645cf53987694813db3e3afd94c9e99c/experiments/multimodal_output_portfolio/hepta_conditional_target_law_20261225)，对应 [首次资格原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b110a34dcca4b2c84946009edd80248f28f5914/experiments/multimodal_output_portfolio/hepta_conditional_target_law_20261225/results/qualification_v1/qualification.json)。本片逐 SHA 核对其 55 项源闭包，再导入实际旧终端与固定偏好驱动器。

输入为每个已知观察的有限联合律 \(\beta_r>0\)，支持原子保留目标离散类别与连续媒体内容的相关性。未知实现目标 \(Y\) 不作为求解器参数，也不用于逐样本反选律或候选。两种合法接口分开：

- **固定律快照偏导**：改变原始可见输入时，支持和概率保持固定，只传复制像素的直接链。
- **冻结可见输入律映射总导数**：在上述偏导上，加冻结映射的概率与支持 VJP。映射只读取真正可见像素，不读取缺失像素或该例真实标签。

`source_id` 和内容哈希提供身份绑定，不证明一个任意外部调用方提交的律来自真实条件分布。将来如拟合律，须独立规定训练、校准及推理输入合同；本片没有完成这一实证步骤。

## 2. 优化目标、迭代与实际输出类

对固定候选 \(c\)，令 \(a_{cr}\) 是与待生成连续输出 \(J\) 无关的奖励项，\(W=\operatorname{diag}(w_d)>0\)，固定 \(\eta=4\)。最小化损失

\[
 F_c(J)=\eta^{-1}\log\sum_r\beta_r
 \exp\{-\eta a_{cr}+\eta(J-I_r)^TW(J-I_r)\}.
\]

定义倾斜律 \(\lambda_{cr}\) 与 \(T_c(J)=\sum_r\lambda_{cr}I_r\)，则

\[
 \nabla F_c=2W(J-T_c),\qquad
 DT_c=-2\eta\operatorname{Cov}_{\lambda_c}(I)W,
\]

\[
 \nabla^2F_c=2W+4\eta W\operatorname{Cov}_{\lambda_c}(I)W.
\]

正定 \(W\) 给出唯一自由连续最优解；支持在单位盒内时，可用 \(L=\eta\sum_d w_d/2\) 作为 \(W\) 范数下的 Lipschitz 上界。实现固定执行

\[
 J_{s+1}=(1-\alpha)J_s+\alpha T(J_s).
\]

默认 \(\alpha\) 是 \(2/(2+L)\) 的 F64 表示。参数字的 \(L\) 用精确有理数求和，实际存储的 \(\alpha\) 也视为精确二进制有理数，再将 \(q=\max\{|1-\alpha|,|1-\alpha(1+L)|\}\) 向外舍入。这样报告的参数级实数界不会因普通求和舍入而低估；它仍不覆盖每步 `exp`、归一化、加法的完整浮点误差。简单迭代 \(\alpha=1\) 仅在可表示的严格收缩界成立时准入。

本任务的 32 缺失像素桥取 \(W=I/128\)。实数理想参数为 \(L=1/2\)、最优阻尼 \(\alpha=4/5\)、\(q=1/5\)。它对十个确定性 token 分别求解，完整保留图像与 token 奖励在指数内的耦合。对于没有熵奖励、概率下界或混合约束的有限 token 彩票，最优值可由 simplex 顶点达到；这只证明自由终端类中的枚举充分性，不证明已有有限宽 softmax 头能够表示所有这些输出。

所有候选固定执行同样声明的步数。无残差触发停止，也没有将自适应停止条件当作可微常量。真实终端输出可能需要另行 PNG/音频等编码；本片不调用实际媒体编码器，不能把浮点连续目标当作已经验证的物理 payload 收益。

## 3. 完整有限迭代 VJP

给局部 \(F\) 的 cotangent \(u\) 和均值 \(T\) 的 cotangent \(v\)，对每个支持原子定义

\[
 b_r=\lambda_r\left[u/\eta+v^T(I_r-T)\right].
\]

局部回传为

\[
 \bar J=\sum_r2\eta b_rW(J-I_r),\quad
 \bar I_r=\lambda_rv-2\eta b_rW(J-I_r),\quad
 \bar a_r=-\eta b_r,
\]

\[
 \bar\ell_r=b_r-\beta_r\sum_s b_s,
\]

其中 \(\ell\) 是归一化 \(\beta\) 的 logits；共享同一个联合律的全部候选对其 cotangent 求和。每次实际迭代反向使用 \(\bar T_s=\alpha\bar J_{s+1}\)，并累加 \((1-\alpha)\bar J_{s+1}\) 的直通链。最后一次支持扫描的 \(F\) 梯度、所有中间迭代的支持/概率/奖励链和初始输出链均保留。

若初始输出由外部 Hepta 或其他解码头生成，调用方必须把返回的 `initial` cotangent 接回该实际初值生成图；默认常数中点没有这个外部参数链。桥的 `total_input` 只处理终端复制项和已声明律映射，**不自动猜测外部初始输出如何依赖输入**。本片资格分别核对固定初值的输入偏导，以及旧随机 token、sigmoid 图像头的零步完整局部回传。

`stationary_output_linearization` 是独立接口：在给定点构造 \((I-DT)^Tv=\bar J\) 的条件 IFT 算子。返回值始终标记 `exact_stationary_point_certified=false` 和 `finite_iteration_gradient=false`。资格中的对称例拥有数学上已知的驻点，但函数本身不会根据一个很小的浮点残差将任意输入宣告为精确最优；专门的负对照禁止用它替代非驻点零步程序的导数。

## 4. 候选成本、根效用及非线性递归费用时点

每个观察的完整公共抽象工作量为

\[
 U_{\rm common}=U_{\rm external}+C(U_{\rm setup}+U_{\rm compare})
 +CK(S+1)+CD(SU_{\rm update}+U_{\rm residual}).
\]

\(S+1\) 包括最后输出处的支持扫描；全部 \(C\) 候选的迭代、残差和比较均计入，最终另加被选候选的已声明 render tariff。预算先检查整个候选集合的最坏 render 费用，不能删掉昂贵候选后悄称完成同一枚举。工作日志保存逐候选扫描、逐步坐标更新和最终残差；数值失败保留已经尝试的前缀，失败条目不冒充完成的支持访问。

这是一套明确的抽象计价合同，不是实测 MAC、FLOPs 或延迟。`external_units` 是上游输入律获得成本的声明位置，没有真实 posterior 建模就不能据此声称估计成本已得到测量。资格记录 kernel 完成/尝试次数和总 wall time，保留原始数组；没有实际 codec 时，render 条目明确标注仅为 tariff。

选择 \(c_i\) 最小化 \(F_{ic}+p(U_{\rm common}+U_{{\rm render},c})\)，并按 render 费用、固定索引处理精确并列。若要回传选择后的梯度，默认拒绝并列点。调用方显式关闭该守卫时，只获得固定所选分支的 cotangent，不获得不可微选择算子的唯一导数。

令 \(L_i=F_{i,c_i}+\mathrm{fee}_i+\mathrm{additionalEmitFee}_i\)，均匀上下文根损失为

\[
 \mathcal L=\eta^{-1}\log\left(N^{-1}\sum_i e^{\eta L_i}\right).
\]

回传的上下文权重是 \(\operatorname{softmax}(\eta L_i)\)，不是条件 CE 的等权平均梯度。若将本 solver 接入已有中间随机创新递归，`EmitSettlement.terminal_value=-L_i` 应作为真实 Emit 值进入父算子。对固定 cubic implicit driver，把子值先扣费与父值算完后再减同一费用通常不相等；资格直接使用已冻结真实 driver 比较这两种操作，而不重写一个替代算子。

## 5. 资格与结论边界

预注册共 92 个双步长中心差分比较：局部 24、有限六步 24、唯一候选根目标 16、已知对称驻点 IFT 12、固定律桥 12、冻结律映射总链 4。另有 24 个核调用前拒绝例、4 个明确数值拒绝例。保留删除有限迭代链、遗漏律输入链、只计胜者成本和错误费用时点等负对照。全部 seeds、步长、阈值及计数在 `PROTOCOL.json` 固定；源发布前不执行资格。

实数残差结论 \(F(J)-F^*\leq\|J-T(J)\|_W^2\) 在本片只作为有明确假设的理论界。浮点计算得到的残差和误差对照是诊断；若将来要求可信区间，须另给 `exp/log`、矩估计和输出数值误差的严格界，按已发布数值附注修正上下界。显式非零乘积及残差平方下溢会报错，不宣称穷尽所有 IEEE 误差。

本片可审查的新增工作是有限程序、完整梯度、成本和现有联合律接口的接线。它不代表学到了真实 posterior，不代表重建了自然四模态大模型，不证明 Hepta 比直接头更优，也不证明中间继续控制有额外价值。当同一固定 \(\beta_x\) 和同一自由终端类在每段历史都可用时，本片的最优**毛终端**解并不会因自生成历史自动获得新的目标信息；继续演化的价值必须另由可达输出类、实际新增观察、计算约束或明确的动态偏好说明。
