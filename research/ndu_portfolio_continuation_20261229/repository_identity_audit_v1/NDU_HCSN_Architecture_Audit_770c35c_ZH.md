# NDU–HCSN 全模态输出组合：审计与实现判断

版本：770c35c 固定快照与随后已复核的源码、理论。

## 1. 研究判断

encoder → forward output process 初值 → 全局 NDU → 动态最优输出组合，可以定义为包含资源、观测、停止和参数编辑的随机控制问题，并用于 Hepta neuron / cell / HCSN 的训练与推理。仓库已有真实编码投影、有限递归效用求解、持久 owner、若干 HCSN 状态推进核与精确终端混合算术。[R2–R6]

核心工作是让它们消费同一个任务、条件后继律、NDU 目标和完整实际费用。完整 foundation model 还需要生成能力、continuation value、合法执行和独立未来评价。Merton 的动态分配结构适合借鉴；文本、音频、图像与视频保留各自的输出类型，共同尺度应是预先定义的任务效用、风险与费用。[R3,R4,E1]

## 2. 覆盖与版本

固定主干为 770c35ce298cc06046ce1b9ce748aa5453f484e0，root tree 为 b8522c2b692f4ba4b58783d0f925504d00fd8ce9。

全量 Git 清单有 62,359 entries：53,470 blob 路径、8,889 tree 路径、1,291,101,136 路径字节。401 个完整递归叶分区中，390 个按相同 tree SHA 复用已验证清单，11 个变化分区重读；另读三个非递归父树。父边全部覆盖、分区前缀不重叠、读取错误为零。最新全局唯一 blob 数未重算，不沿用旧去重统计。[R1]

这是全量目录与对象覆盖。直接相关的固定 06bd Rust 接口审计全文读 38 件、373,413 字节、10,047 行；41c PhaseBelief 增量全文读 16 件、138,362 字节、3,793 行。两个 readset 可能有重叠，不相加冒充唯一文件数，也不据此宣称全部 53,470 文件均已语义验证。[R2,R13]

770c35c 保留并发主干，交付 971 路径、37,743,441 路径字节、529 唯一 blob。ROOT 在新鲜树上逐条核 mode、size、blob，并直接确认 main 指向该提交。发布本身未执行新模型。[R7]

## 3. 完整状态与控制量

编码初值可取：

\[
z_0=E_\theta(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video},
{\rm mask},{\rm timestamp},{\rm task}).
\]

控制状态还包含 cell/生成记忆 h、隐藏状态 belief b、部分输出 d、资源余量 B、真实时钟与费用 C、owner 前沿 o、参数及目标版本：

\[
S_t=(z_t,h_t,b_t,d_t,B_t,C_t,o_t,\vartheta_t).
\]

encoder 压缩不证明 Markov 充分性；若这些量不足以决定条件后继，就保留所需历史或输入引用。推理策略只能使用已可见信息，训练标签与未来工具返回不进入当时状态。[R3–R6]

联合终值应明确表达任务：

\[
G_\psi(d_{\rm text},d_{\rm audio},d_{\rm image},d_{\rm video},
{\rm alignment},{\rm failure},{\rm cost}).
\]

缺失模态、一致性与同步须预先定义。看到结果后改变风险或费用尺度，会改变被优化的问题。

| 控制量 | 含义 | 接入位置 |
| --- | --- | --- |
| a | cell、模型、observe、reset、STOP | 原 owner 合法目录 |
| alpha | 计算份额、服务率、生成深度 | 内部服务时钟与实际资源 |
| w | 同时风险敞口或终端候选组合 | 联合动力学或明确 renderer |
| e | 参数编辑 | 版本、验证、失败、回退 |
| Delta、sensor | 等待时长与传感器 | 物理预测核及观测似然 |

Cell 属于现有 System / Domain / Agent / Episode subject 下的优化单元，不需要第五类全局目标 owner。[R4–R6]

## 4. NDU 与类 Merton 结构

对明确声明的扩散与有限强度 reset，可以使用生成元：

\[
\mathcal L^aV=b_\theta\cdot\nabla V+
\tfrac12{\rm tr}(\sigma_\theta\sigma_\theta^\top D^2V)
+\int[V(R_\theta(s,a,\xi))-V(s)]\nu_\theta(d\xi\mid s,a).
\]

first-passage 边界另有边界/reset 条件，不自动是 Poisson 事件。固定策略的递归效用可写为：

\[
dY_t=-f_\psi(t,S_t,a_t,Y_t,Z_t,U_t)dt+
Z_t\,dW_t+\int U_t(\xi)\widetilde N(dt,d\xi),
\quad Y_\tau=G_\psi(\tau,S_\tau).
\]

存在性、可积性、比较和策略取得要针对实际 driver 证明。Duffie–Epstein 提供连续时间递归效用基础；He–Xiong 研究展期损失与内生违约边界，映射到 HCSN 是项目自身的建模工作。[R3,E2,E3]

在动态规划和正则条件成立时，可停止控制的候选方程是：

\[
\max\{G_\psi-V,\;
\partial_tV+\sup_{a\in A(s)}
[\mathcal L^aV+f_\psi(t,s,a,V,\sigma^\top\nabla V,U)]\}=0.
\]

全局优化要包含后续合法策略与最终交付，逐步挑最高局部 logit 不足以实现它。

### 4.1 计算份额与风险敞口

服务时钟 \(A_m(t)=\int_0^t\alpha_m(u)du\) 且噪声正交时，扩散振幅为 \(\sqrt{\alpha_m}\sigma_m\)，生成元对 alpha 线性。若收益、费用与风险 driver 也满足已声明结构，simplex 上至少有一个局部极点最优解；状态改变后仍可切换模态。并发、拥塞与切换费用可改变分配结构。[R4]

同时振幅敞口 \(D(w)=\sigma_0+\sum_mw_m\sigma_m\) 的协方差含交叉项，才可能得到 \(H(w)=a^\top w-\tfrac12w^\top Rw\)。R 包含价值梯度、曲率与偏好，不能直接当成经验输出 covariance。满足凹性与全部约束再使用 KKT/二次规划。

外部 phase rate 不因 GPU 份额而自动加速。物理等待、观测频率与内部生成服务时钟分别建模。[R4]

## 5. 原 moment-NDU 与误差传播

本研究线原有限目标使用：

\[
\Phi_\beta(F)=\mathbb EF-
\beta(\sqrt{1+{\rm Var}(F)}-1),\qquad
Q=h_\Delta^{-1}(\Phi_\beta(F)-c),
\]

\[
h_\Delta(y)=(1+\rho\Delta)y+\lambda\Delta\log\cosh y,\quad \rho>\lambda\ge0.
\]

它与 ExpectedValue、Entropic 是不同目标。Rust generation_control 已有这两种后者，但尚不能据此宣称已接原 moment-NDU。F64 点值也不能直接复制为相等的 P256 上下端点。[R2,R8]

新推导对宽 M 的共同净效用值域建立：

\[
|\Phi_\beta(P)-\Phi_\beta(Q)|
\le (M+\beta M^2/2)\operatorname{TV}(P,Q).
\]

该分布误差界不要求 beta M<=1；同律下的单调与 sup 范数 1-Lipschitz 传播另要求 beta M<=1。真实 M9 binary64 字给出：

\[
\beta=\frac{3602879701896397}{36028797018963968},\quad
9\beta=\frac{32425917317067573}{36028797018963968}<1.
\]

未将该参数改成精确十进制 0.1。原 M9 inverse 是 unit-step profile，一般物理时长的接线仍须独立验证。[R8]

共同有限历史树上的保守传播可写为：

\[
e_h\le\max_a\{\varepsilon^{out}_{h,a}
+C_{\Delta(h,a)}[\eta^{rhs}_{h,a}
+(M+\beta M^2/2)\delta_{h,a}+\max_{h'}e_{h'}]\},
\quad C_\Delta=[1+(\rho-\lambda)\Delta]^{-1}.
\]

inverse 求值后的数值误差在 C 之外。时钟近似若改变预测核，也要进入分布误差。相同历史与动作集内，所有 Q 误差<=e、求解残差<=epsilon，可推出所选动作损失<=2e+epsilon；任意重新规划或全模型参数最优仍须另证。[R3,R8]

## 6. Gamma belief 的自适应观测扩展

在原 Gamma-Poisson 条件模型、完整记录的历史和非预见选择条件下，自适应等待时长及 sensor 不破坏给定计数 n、累计时间 t 的 Gamma(alpha+n,beta_prior+t) 结构。隐藏事件触发停止或未记录的选择因素，需要不同的似然。[R8]

冻结实际观测日程计算 likelihood，不等于把随机总时长代入无条件尾概率。保留证据 S 与遗漏证据 D 给出完整 (N,rate,phase) 潜空间上的 TV=D/(S+D)，边际 TV 只保证不增。尾质量小但证据也小时，后验误差仍可能显著。

流式 killed-count 截断已丢失的越界路径，不会因扩大数组恢复。若按 action gap 增大 cap，要从完整原历史重新计算并计费，或预先冻结足够的 cap。连续观测密度可用已知公共有限上界缩放而保持后验比率，跨模型 evidence 比较须保留缩放因子；embedding/softmax 本身不证明密度校准。

原 Gamma exogenous 测试不能改名为自适应控制测试。新资格应覆盖有限历史树的全部合法动作与后继，并使 sensor、等待或 STOP 真正依赖已见历史。理论已独立复核；其新数值资格单独推进。[R8]

## 7. 可复用接口与实质缺口

| 层 | 已有实现 | 接到原目标所需 |
| --- | --- | --- |
| 多模态 encoder | F32 身份/shape/generation、F32→Q24、共享 projection | 自然 tokenizer/codec/decoder、真实输入与成本 |
| Cell head | Q24 logits、value、uncertainty 与版本绑定 | 完整 continuation law、同目标 Q 区间 |
| HCSN | phase/renewal/HX/ACT 等 profile；部分原生推进 | 明确状态布局、时钟、decoder |
| 有限生成控制 | Expected/Entropic、预算、完成握手 | 原 moment-NDU/P256 与物理费用 |
| 联合 MP1 | 真实 joint evaluator、四块 latent 与输出确认 | 与 Active 同一 Work/owner/动作语义 |
| Active 候选 | 原 JointOwner 上的 next-generation 与全局 STOP | provider 完整条件律与实际调用 |
| 终端混合 | image/speech 候选权重、一次舍入 renderer | 自然联合质量与交付价值 |
| 参数修订 | amplitude edit、simplex projection、probability ridge | 未来任务净效用与保持能力 |

Population CLI 使用 IdentityEncoder，不能当作 HCSN body；EventStem 数值回声夹具不能当自然模型。CellHead 的 uncertainty 不是 P256 Q 区间。Active、F32、MP1 的 text/image/audio/speech/video 顺序也不同，需要显式排列转换。[R2]

41c 新 Rust PhaseBelief 已实现固定 F32 rate 的四相位后验、完整 F64 位状态、整数时间、typed journal replay 与同模型双子 shadow clone。父状态仍可继续写；clone lineage 不授予副作用或参数发布权。[R13]

普通 CJ03 日志已有只读 readback。Phase clone 独立只读 reopen 在该 readset 中尚无对应接口；writer reopen 可修复/witness，不能当只读 fallback。旧 503 测试回执明确 phase_clone=false，不能覆盖后加三个 clone 测试。已知 rate 四维状态也不是未知 rate Gamma 混合状态。[R13]

## 8. 实际证据的能力范围

**Bank6。** 六项原普通测试实际通过并完整交付到 770c35c。33 次 h1 进入/返回、首遍 2,478 节点图、取得路径一个槽有原记录；未运行第二图与路径 inverse。test 2.732s、supervised 3.163745s、outer 3.433713s 是嵌套时间。真实 Bank 模型/owner/renderer 在这些测试中调用为零。完整外层 ZIP 不含全部内存图 Journal。[R9]

**八输入。** 新只读原任务核对 8/8 私有输入，累计 1,446,115B，一致。未加载模型或执行组合。真实 Bank caller 与原件保留层独立冻结并运行，不能用这次文件检查代替。[R10]

**HIA renderer。** 旧窗口完成准备、12 份参考、四 artifact、context/candidate/core verification；emit/evaluate 为零。原 elapsed 578.303747799s 超过 540s 科学期限，partial 与失败保留。新串行窗口复用参考并建立新 context，不能复活旧时钟；真实执行次数以 worker 原件为准。Core admission 不自动证明整个 native backend。[R11]

**自然文字 readout。** Natural46 baseline NLL=2.3773329657；validation 选择的 seed30301 为2.3711210615，另一个30302为2.3719261232。validation ECE 从0.0222823077变成0.0275945329和0.0229128494，校准未同步改善。它包括128次梯度 readout 更新，属于固定历史特征上的有限训练，非完整 foundation 无梯度训练。holdout已重复使用，按探索性解释。严格gap/完整NDU净优势未建立；38,893,365B私有完整ZIP的Library交付仍有缺口。[R3]

**HCSN full native。** 41c 原报告含179 numeric+33 ABI，共212 FFI；180接受、32拒绝。host 指定求值顺序的1,611值无bit差异，独立解析误差在声明阈值内。这是已知rate四相位核，非Gamma混合、自然生成、Rust binary跨运行时或throughput结论。同179个numeric cases的两轮不算358个不同案例。本文复核源与报告，未重跑或重新验收整个ZIP。[R12]

## 9. 训练、推理与 HIA 的实现路线

首先学习生成/预测对象：encoder、HCSN cell、各模态 decoder，以及观测与后继模型。其次训练同一 objective 的 continuation critic，包含后续合法动作、等待、失败、编辑和交付费用。再训练或求解 actor/scheduler；有限问题优先使用可完整核验的求解器，大规模近似保留适用域与独立评价。

三者可联合训练，外部评价规则与独立未来任务保持固定。NLL 下降不直接推出完整 NDU 上升，也不推出所有模态的保持能力。

参数编辑可作为原生动作：

\[
(S_n,\theta_n)\longrightarrow(S_{n+1},\mathcal E(\theta_n,e_n)).
\]

提案可用局部闭式解、概率修订、搜索或梯度；递归控制的形式不要求 BP。实际前向、验证、失败与回退费用全部进入目标。只有新效用下界超过旧上界及额外未计费用，且界适用于同一真实任务域，才能据此推出净改进。单个 input/output 边界不能唯一确定全部参数场。[R3]

推理闭环应为：输入/目标 → 编码与belief → 合法目录 → 同目标continuation估值 → 原owner执行 → 观察/费用/状态更新。STOP 使用真实交付边界。预先固定权重、终端可观测后选权重、全程改变forward dynamics，是不同策略类。[R3,R4]

HIA最明确的用途是固定算子、状态推进、严格缓冲ABI、动作和参数编辑的可重复执行。优先完成原 renderer 与phase核的native对照；再接Gamma belief、moment inverse与区间算术；随后让encoder/cell/decoder在同一owner资源接口下运行。最后以真实任务测首尾成本、数值正确性与自然质量，决定哪些路径采用更快近似。

原生编译可改变成本与可审查性；生成能力、未知条件律与任务净收益仍须对应的数据和实验。[R2–R4,R11,R12]

## 10. 尚需闭合的实质 blocker

| ID | 缺口 | 完成依据 |
| --- | --- | --- |
| B1 | 真实 Bank→单 envelope→attained path→renderer | 同Work、真实输入/owner/模型计量、完整结果原件 |
| B2 | Active ordinary6与真实provider | 同目标Q区间、完整费用/状态、实际调用 |
| B3 | 新HIA emit/evaluate和不变checker | 原job终态、完整artifact、VM/native实际次数 |
| B4 | Gamma自适应观测控制 | 完整历史树、独立参考、尾误差与Q传播 |
| B5 | 自然四模态联合后继/质量 | 同任务观测、calibration、跨步与跨模态依赖 |
| B6 | 原moment/P256到Rust actor | 同目标、完整数值界、成本和布局 |
| B7 | foundation独立未来净效用 | 固定任务、完整成本、基线、保持能力、失败 |
| B8 | 历史自然实验完整私有交付 | 原归档校验与真实收集回执 |

源码接受、条件定理、普通测试和发布各保留自己的完成依据。未来运行或接口改变以新版本增量记录，不回写旧失败为成功。本表记录本文冻结时的状态，后续实际由新回执更新。

## 11. 来源与固定身份

仓库证据使用不可变Git blob；已发布文件另可沿固定commit/path查看。来源清单不将未读文件算作语义覆盖。

- [R1] MAIN_TREE_COVERAGE_770c35c_V2：93b10f62183601b6e51079756cf33e348981415c；SHA256 70afa295f93d58dfb09c76165e5281c9a8fba1b0e1536afca36c9bdec601ccb5。
- [R2] Rust接口独审：b0d11e6e5f9ccc77dbf068bf24074e865b1c011c；readset ec31d54689291da129d439eef05a980e9441e6ac。
- [R3] Live Control V2：91e70d94333e8ba9f79320fca1adb7b163b7daba；Dynamic Extension：8ba724db1ad8637e1701da3142780fa46bd96d09。
- [R4] Compute Clock / Risk：56f1b8c250223ad5be4f634a739de4da0b184153。
- [R5] NDU system：9e21bd587e229de3a0b51d11c3d6e8de81505c6b；NDU FBSDE：be04f02fbc5e509ef0076bce890f1584e7bd6d5d。
- [R6] Neuron runtime：4e5c6f9f19af21ae21ac76e9ba25f588e4002a3a。
- [R7] 发布回执：b260ce16eae7965cae73eacdceea6426cf934324；[实际提交770c35c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/770c35ce298cc06046ce1b9ce748aa5453f484e0)。
- [R8] Gamma adaptive V3：f4d7141af72b32402505db631cb5b72b092f4c9e；完整peer dc9fdfa1f7134ca9fc463b095a67eff48c5c73f8；V3 delta 48de6f6a7047cecad383034c0d85afd07eb291e9；ROOT接受1dc12ad58e84e433f9060350d831f66ac5cfb35c；实际M9源7d7bf149a0492c24849bdfc3a28a302202d7a437。
- [R9] Bank6 ROOT实际接受：6e3e42c75999c549fc836740fadc6ec52c753abc。
- [R10] 八输入只读实际carrier：714ae85e4bf3d3ba653e3504eb553daae4bca833；事前源码接受fad5efeaefc904420766c3ab2804762e08a23adf，不将事前接受称为实际结果。
- [R11] HIA旧partial carrier：d542b4d2a6b3f2597d1f779ad98ac782a04e7101；ROOT partial review64c84e17594f7d1f0e100aff2b2512ae8cba3591。
- [R12] HCSN full native原报告8dbc0108de010f96f576dc4498c75085758c5027；summary19e4c8051e782ca039ebf6463da9b9b563033def。
- [R13] 41c PhaseBelief独审e01cecc3580aee62ed330978418b9442baafb3d1；readset57d743ef5e90c95c2f4e9ded7c8ab5b00a1263ad；完整包bbf3f038678abd1031218d5117209444b8bf1d80。
- [E1] Merton (1969), Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case, Review of Economics and Statistics 51(3),247–257，[DOI](https://doi.org/10.2307/1926560)。
- [E2] Duffie and Epstein (1992), Stochastic Differential Utility, Econometrica 60(2),353–394，[发表版本](https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf)。
- [E3] He and Xiong (2012), Rollover Risk and Credit Risk, Journal of Finance 67(2),391–430，[发表版本](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)。

本文为固定快照综合判断。新增scientific execution、model、fixture、AST、H、Git ref写入均为零。源码、实际运行与发布继续保留各自回执。
