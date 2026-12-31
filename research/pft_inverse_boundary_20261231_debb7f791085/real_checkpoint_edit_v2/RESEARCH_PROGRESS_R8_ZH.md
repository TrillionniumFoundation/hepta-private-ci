# PFT、Hepta Neuron 与 HIA 研究进度 R8

冻结时间：2026-12-31 14:53:19 EST（19:53:19 UTC）。本文在[R7](RESEARCH_PROGRESS_R7_ZH.md)基础上更新已完成结果与剩余实际接口。研究分支为 research/pft-joint-transport-20261229-9712；每项数学或运行结论均有单独来源，未重复原98次模型前向。

## 一、现在可以回答什么

**给定prompt及最终答案，通常不能唯一反推出原LLM全部权重。** 原因已有明确的端点与参数等价反例：时间参数场可有相同积分，层间可存在可逆变换，注意力还保留Q/K与V/O的等价方向。PFT的初态包含参数、优化器记忆和训练上下文，终值来自定义好的成本或效用；它们不是仅由文本输入与答案给出的两个数值边界。见[原理论与源文核验](../theory/inverse_theory_ZH.md)、[注意力等价性](../theory/attention_parameter_equivalence_v1/)。

**可执行的对象是给定父权重和实际接口之后的约束编辑。** 固定读出、可写通道、物理度量、保护条件和连续目标时，部分问题有直接线性解或已知动力学的精确控制解。选择准则可以产生唯一最优编辑；输入/输出本身仍不识别历史全权重。

**Hepta Neuron已有可复用部件及真实两机工作，但高效去中心化持续训练尚未验收。** 同父模型、同参数规范与同任务定义下的统计聚合可与集中式二次问题等价。端到端净收益仍要把特征、矩阵、通信、校验、失败修改和真实任务评价全部计入。新增main部件及当前运行边界见[518项完整增量审计](../audit/main_delta_79313_v1/INCREMENTAL_AUDIT_ZH.md)。

**HIA有实际实现作用，目前不能据本任务测试宣称更快。** 新Unit9内核已逐字节核对真实输入/输出；在所测完整小块路径上仍比同轮强Python基线慢约3.07/3.12倍。它关闭有限域内的算术实现问题，速度问题继续保留。

## 二、全控制类硬终点证明及独立复核

三篇新增正文和[完整独立数学审阅](../theory/fbsde_hard_endpoint_v1/independent_peer/INDEPENDENT_THREE_THEOREMS_REVIEW_ZH.md)已推送。独立审阅对全部声明假设下的必要性、达到性、离散末步和伴随可积性未发现需修正的问题。此项是解析证明，新增数值积分、Gram、模型和native执行均为0。

### 1. 加性噪声积分器

对于已知 \(dX=u\,dt+\Sigma(t)dW\)、\(X_0=x\)、\(X_T=y\) 与费用 \(\frac12E\int\|u\|^2dt\)，整个平方可积适应控制类中硬终点可达当且仅当

\[
I_\Sigma=\int_0^T\frac{\|\Sigma(t)\|_F^2}{T-t}dt<\infty.
\]

最小费用为 \(\|x-y\|^2/(2T)+I_\Sigma/2\)。全控制类下界由每一个有限惩罚κ的配方恒等式和单调收敛得到，显式控制达到下界。固定非零噪声使积分发散；幂次噪声 \((T-t)^\alpha S\) 在α>0时允许硬终点。有限容差有精确误差—能量前沿，离散系统则必须检查噪声发生顺序与末步噪声。见[完整证明](../theory/fbsde_hard_endpoint_v1/HARD_ENDPOINT_AND_NOISE_SCHEDULE_ZH.md)。

### 2. 部分读出与编辑通道

对 \(dX=Bu\,dt+\Sigma dW\)、\(LX_T=y\)，令C=LB、D=LΣ、Π=CC†。硬读出必须同时满足：目标误差位于range(C)；噪声没有不可控读出分量；\(\int\|C^\dagger D\|_F^2/(T-t)dt\)有限。不可见状态可以继续随机，完整参数硬点的否定结论不能直接套到部分输出。物理费用采用给定R，非正交编辑基的BᵀB仍须保留。见[固定通道证明](../theory/fbsde_hard_endpoint_v1/LINEAR_READOUT_ENDPOINT_ZH.md)。

### 3. 状态耦合、方向退火与真正的FBSDE终值条件

对已知线性时变系统 \(dX=AXdt+Budt+\Sigma dW\)，通过状态转移Φ得到

\[
C=L\Phi(T,t)BR^{-1/2},\quad D=L\Phi(T,t)\Sigma,\quad
G(t)=\int_t^TCC^\top ds.
\]

当每个t<T的G(t)正定时，硬读出有限能量的精确条件为

\[
\int_0^T\operatorname{tr}(G^{-1}DD^\top)dt<\infty.
\]

r阶积分器链的噪声进入第j态，幅度为 \(\sigma_j(T-t)^{\alpha_j}\)，仅要求第一态终点：每个非零独立噪声通道须满足 \(\alpha_j>r-j\)。自然完整伴随若还要求S²/H²，则需更强的 \(\alpha_j>2r-j-\tfrac12\)。例如二阶链中速度噪声按(T−t)退火，控制能量有限，但该自然伴随没有平方可积终值。不能把硬终点和标准FBSDE解空间混为一项通过。见[耦合系统完整推导](../theory/fbsde_hard_endpoint_v1/TIME_VARYING_GRAMIAN_ENDPOINT_ZH.md)。

并发提交[b0610a0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b0610a0eac917c1b06166dd80ae1a25d9db631e2)已给出允许变秩与不同Cell观测延迟的更一般Gramian判定。root全文读其正文、peer及扩散/容差正文，本次耦合推导明确衔接该结果；没有重复计数为新的实验。上述“能量”均为二次控制费用，不是CPU/GPU时间或设备能耗。

## 三、真实物理目标：已取得无需完整M的严格界

已在两父原源矩阵上实际验证零增量的物理目标界，并由独立复核器读取保存结果确认。对原精确二次目标

\[
J(x)=\frac12\sum_iw_i(h_i^\top x-r_i)^2+\frac12\|x\|^2,\qquad K^\top x=0,
\]

任意乘子ν给出 \(G=\|g_0+K\nu\|^2/2\)，满足
\(J(0)-G\le J^*\le J(0)\) 及 \(\|x^*\|^2\le2G\)。浮点QR/solve仅用于提出ν，最终不等式按原二进制源转精确数值核对。

| 父候选 | J(0)约值 | 经核对的最优改进上界G | 相对改进上界 |
|---|---:|---:|---:|
| configured_parent | 0.143141628005354345 | 2.1340232378×10⁻⁸ | 1.49084739879×10⁻⁷ |
| latest_retained | 0.142088093850905642 | 2.1193013808×10⁻⁸ | 1.49154044040×10⁻⁷ |

两者“相对改进小于1.5×10⁻⁷”的结论有精确整数比较支持。表中小数用于阅读，原机器结果保留严格表示。零增量严格满足保护；这是该冻结物理二次目标的最优性信息，不是新模型能力收益。实际工作共1,032,192项逻辑源乘积，两个FP64 QR及两个solve提案；新增模型、forward与B/M构造均为0。完整子进程CPU7.923747秒、wall7.978167703秒。见[原实际结果](real_source_zero_bound_v1/OBSERVED_RESULTS_ZH.md)与[独立复核](real_source_zero_bound_v1/independent_peer/INDEPENDENT_ZERO_BOUND_REVIEW_ZH.md)。

共享评分头的后续审计已明确：当前是同一标量w对各候选的隐藏状态评分，正margin使用 \(h_y-h_c\) 的差分不等式。不能改成每个样本/类别各自有一组独立权重。硬保护和物理范数下的QP、半正定对偶及近似零空间边界见[共享评分头审计](../audit/main_delta_shared_scorer_v1/)。新的main结构差分未改变tools/parameter_field目录，原小预算的严格不可达间隔继续保留[R6](RESEARCH_PROGRESS_R6_ZH.md)的固定范围。

## 四、HIA Unit9：精确宽整数桥已执行，速度仍未通过

原B的2⁻¹²⁴提升值超出旧62位内核。此前R2三Gram恒等式已实际通过，但完整路径比强Python慢约12.23/11.46倍；该负结果仍保留。

新Unit9直接编码53位奇数尾数、二进制移位与符号，计算单位行权重的宽整数Gram。域为m≤32、k≤33、提升整数位宽≤124，结果为9个radix-2³¹ limb。它并不覆盖任意124位整数：输入还须满足该有限二进制浮点编码合同。零值、保留位、输入输出区间、完整workspace及规范前缀均有明确检查。

一次新的prepare/build/qualify/actual流程已结束：24项合成合法输入、42项native拒绝、20项host拒绝，以及两父各1次warmup和4次实测native，共76次native、44次BigInt参考与1次构建，0模型/forward。原48+4和R2流程没有重跑。root独立复核保存的299个清单成员、152个完整allocation、2536个资格整数和5280个实际整数；两个实际输出的完整字节与先前R2同源结果一致。见[已发布Unit9包](decentral_bridge/hia_unit_f64_gram9_v1/)，固定提交561dfbfc。

| 父候选 | Unit9四实测中位数 | 同轮最佳Python中位数 | Unit9/基线 |
|---|---:|---:|---:|
| configured_parent | 4.244188 ms | 1.3820985 ms | 3.0708288881 |
| latest_retained | 4.270883 ms | 1.3672015 ms | 3.1238138636 |

单次基准路径计入编码、guarded allocation、FFI、验证、解码及共同序列化；构建和全过程资源另记。四阶段递归children CPU合计2.695677秒，归档也另计成本。四次测量只是该小块合同下的观察，不能写成训练速度比。

FFI窗口覆盖约71%的单次路径，但窗口同时包含包装器和核心执行，不能把它全称作ABI开销。当前保持固定编译器，下一候选围绕可证明的重复常量/纯运算消除和全路径数据处理；没有把尚未生成或执行的优化登记为性能通过。

## 五、正常Colab与四批物理先验

四批物理先验仍对应两父各512/256行。保留所有坐标组交叉项和原物理BᵀB，全部make/verify记录均纳入成本，共342,551,472项声明标量工作槽。批次没有启动，不能把准备好的源和协议计成实际M。

新的owner v2源、23文件冻结包、启动模板与15项接口资格已发布[1a88a473](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1a88a473787a5f550433f0bb4fe44c9c98706f46)。15/15在一次实际本地资格中通过，entry CPU0.0143034秒、wall0.0146277秒，外层退出0。资格覆盖固定producer/consumer身份与文件接口；实际云runtime及完整distribution映射尚未由成功metadata提供，因此四批expected_runtime仍为空并拒绝派发。

正常metadata的真实尝试已经allocate、bind、prepare claim、上传1025字节输入并完整回读。随后唯一完整wrapper在科学child启动前以 private_chunk_source_binding_mismatch 拒绝：部署adapter已是db53e9d6，runner仍绑定旧d973794a。之后缺status.json导致的FileNotFoundError是后续现象。保存的40条完整phase链、iopub、前后来源和原worker身份检查支持限定的“该wrapper未启动科学child”结论；它不表示没有远端副作用。

新candidate只修正runner中的这一处精确源码绑定，另外33模块逐字节保持。正常Ledger.submit→Engine.run→实际provider/SDK对象→完整wrapper的离线资格已唯一执行并通过7项：旧版精确复现错误，新版精确身份通过，旧pin、错sink、错protocol、缺capture及超wall均拒绝。实际CPU0.919042秒、wall1.768444052秒；0真实网络、0task child。root独立读回24616字节结果及authoritative exit0/完整持久stdout、空stderr。prepare网络响应为fixture，trace在绑定通过后的第一条main import前截停，尚未覆盖在线科学生命周期。

冻结时仍需完成原metadata请求的正常收尾/owned释放，及新版本的正常部署和在线metadata验收。旧未知q224请求、本地1435/1680前缀的终态未知和这次metadata失败均保留各自身份；新任务不能覆盖旧UNKNOWN，也不能盲目重发。Kaggle此前的账号401观察保留原时间范围，没有自动重试认证。

## 六、去中心化、独立收益与当前blocker

R17的真实两机三组对照均慢于单机；dense风险轮77,268,160字节，factor版本25,805,496字节。原Pythia14m实验有119次手工梯度更新和120次评价，构造约束8/8通过；64篇文章ΔNLL=+0.01101750、CVaR=+0.07173769失败，KL=0.00353518通过。已暴露数据保留其暴露身份。见[固定R17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a45025343c6953b93ce20f19bab233e91810f819/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md)。

main新增记忆部件、有限Bellman、Direct13及普通worker入口都有具体进展。Direct13的strict_global_gap、natural_law_calibration、net_utility_improvement仍为null；新普通worker路径尚未消费新的HCSN Model/Parameters，完整live任务也待执行。它们应连接到同一真实消费者，再验收能力与成本。新WSP的权限及成本核对见[文献更新](../literature/WSP_UPDATE_20261231_ZH.md)，局部拟合/有限差分/梯度成本不省略，程序迁移不同于复制Δ。

| 对象 | 已完成的具体结果 | 尚待实际闭合 |
|---|---|---|
| 仅端点恢复历史全权重 | 非唯一反例与原PFT变量已核 | 一般命题不成立，实际编辑须指定对象与选择准则 |
| 线性硬终点与伴随 | 必要充分条件、精确费用、离散门、S²/H²和独立peer | 真实模型的状态/通道/扩散绑定与实现 |
| 原小预算可达性 | 固定捕获输入理想后缀内严格排除 | 其他合法端口须独立验收，不能改旧门冒充通过 |
| 原物理二次目标 | 两父零点实际严格最优性界 | 新候选的实际任务作用；原小目标改进空间极小 |
| 共享评分头 | 差分不等式、联合保护、物理QP已审 | 实际储存、原生读出及独立消费者 |
| 原q224数据任务 | 完整协议及观察前缀保留 | 原请求完整终态、cache及残差，UNKNOWN保持 |
| 四批物理M | 原B、全cross分批、owner v2和15项接口资格 | 成功metadata、四批终态、owner后置凭据及source复核 |
| HIA宽整数 | Unit9有限域、76 native及完整字节复核 | 改变域/接口须另有资格；总成本净收益尚未取得 |
| 正常Colab | 部署恢复、session修复、源码绑定7项资格 | 原metadata正常收尾、新版本在线metadata和科学生命周期 |
| HCSN实际模型 | 直接构造部件、有限算子、普通owner入口 | Model/Parameters消费、独立任务、后继采用及回滚 |
| 去中心化效率 | 同目标聚合理论、真实两机测量 | 多来源/运营商异步运行与完整成本净收益 |
| 长期质量 | 保持/KL界和失败记录保留 | 新独立任务上可重复收益及连续代次改善 |

关闭一个数值或工程子项不改变其他行。已被严格反例排除的固定对象停止重复训练；开放的工程和实验对象沿实际结果推进。

## 七、提交与保全

新增关键提交：fc36aeb7/d6cb9f8f（真实源界及peer），c7e6466f/238d2f3e（共享评分头），9a46407e（WSP文献），40328558/9a52d079/3f03d989及ee61c81a（三篇硬终点证明与独立审阅），561dfbfc（Unit9），1a88a473（owner v2），84890834（518项完整增量）。

已发布文件按固定commit全文及Git blob回读。并发更新使用expected SHA与force=false；旧parent被拒后读取新head，保留b0610a0全部34个并发文件再提交。

Unit9完整私有包已入Library，940467字节，SHA256 0616cf1e1b85706ca81203f8eac5242dbf9d773fc3ed1d488f1b6cc974d770b7。容器离线后的新增源码/结果继续保存在Git、V8及任务专属ROG目录，待文件服务恢复补齐相应Library副本。恢复文件不等于恢复旧进程身份，环境变化也没有触发科学重跑。

本文按已发生的推导、源码审阅和实际执行登记状态，不将运行时长或准备态工件登记为研究目标已经闭合。
