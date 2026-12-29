# Encoder → Hepta → NDU 输出组合：方法与剩余工程距离

本报告接续研究提交 `73d8db04659bb8df13aada7ab6f213bc08a90d66`，保留原实验、失败、费用及目标释放顺序。新增证明、源码审阅和实际运行分别记录。前批完整主分支正文审计固定于 `60366fd8c451991e185c54c8b2bdc4eb9c125439`；本批又观察到 main=`7719608ac61ad748381e56485fe8544000b9e02e`，其后三个提交、142个变更文件正在单独审查，不能把旧候选补丁称为最新 main 的未修复问题。完整 changed-body 取得不等于每个文件都已作完整语义证明。

## 1. 原始思想可行，组合须有明确的物理含义

把文字、声音、图片、视频编码为 Hepta 正向生成过程的初值，再用递归 NDU 优化完整生成策略，是一个可明确定义和实现的研究路线。核心是受控的联合生成过程：输入编码、状态推进、观测、预算分配、停止和交付共同决定结果。编码器初值本身既不提供联合条件分布，也不保证控制状态充分。

| 控制对象 | 实际发生的事 | 可使用的结构 |
|---|---|---|
| 同时实现的随机产出暴露 | 同一 episode 的联合奖励向量确实按权重组合 | 固定联合律下，entropic CE 的 Hessian 为负倾斜协方差加负费用 Hessian；可有分散风险收益 |
| 随机路由 | 按策略选择一项动作，实际只实现其净结果 | 固定动作净律、无附加约束时，CE 优化等价于 simplex 上的线性指数矩最小化，存在纯动作最优 |
| 生成计算与观测分配 | 改变物理演化、精化次数、信息获取或时钟 | 用真实受控动力学、条件信息及费用；不能把路由概率改名为财富暴露 |

文本、图片、声音、视频没有天然共同的线性加法空间。若任务要求四种输出全部交付，应把完整输出、一致性和任务质量定义为同一联合终端效用，控制如何获得它们。已有 B2 的 mask9 精化 text/video，仍生成四种输出，不能把 mask 解释为只交付两种模态。详细既有推导见 [Merton 暴露、路由与时钟](portfolio_exposure_merton_20261225/THEORY_ZH.md)。

## 2. 应固定的数学问题

合法可见状态至少包括编码器输出、完整 Hepta carry、输入记忆／belief、各模态输出前缀、边界与 reset 状态、剩余预算和已付费用。可记为

\[
 S_0=\mathcal E_\theta(x),\qquad
 dS_t=b_\theta(t,S_t,a_t)dt+\Sigma_\theta(t,S_t,a_t)dW_t+dJ_t.
\]

这里 E 表示完整合法初始化，不是声称一个压缩向量已被证明充分。跳跃项只能在具体 first-passage/reset 合同建立后使用；控制必须对可见过滤适应。不可见真值评分不能作为推理状态送给 controller。

在一次完整比较中固定偏好和风险参数 psi，用

\[
 dY_t=-f_\psi(t,S_t,Y_t,Z_t,a_t)dt+Z_t^\top dW_t,
 \qquad Y_T=\Phi_\psi(O_T^{text},O_T^{audio},O_T^{image},O_T^{video},x)
\]

定义递归目标，费用放在实际支付的层。若同时任意改变 psi 和生成器，效用数值上涨可能只是更换评分尺度。对 generator、encoder、belief、controller 的更新应以固定偏好下的完整新输出和真实费用重新评价。

在状态充分、可容许控制、比较／适定性和光滑候选条件成立时，停止型 HJB 形式为

\[
 \max\left\{G-V,\;\partial_tV+
 \sup_{a\in\mathcal A(S)}[\mathcal L^aV+
 f_\psi(t,S,V,\Sigma_a^\top\nabla V,a)]\right\}=0.
\]

强制 reset 有自己的边界条件；可选择 impulse 要另加干预算子。剩余预算的受控漂移、共同噪声的交叉导数和 belief 更新不能省去。这是声明条件下的建模／验证方向，不等于当前完整大模型已满足全部连续时间假设。

Merton 型局部二次问题只在对应结构下出现。共同噪声、二次风险特例中，局部控制可写成 `ell^T alpha - alpha^T H alpha/2`；H 在可行方向上正定时才有相应 metric QP。对冲项、预算项、约束和 NN 可实现性仍在。局部 QP 的唯一解不是共享非凸神经参数的全局最优证明。

## 3. 本批数学连接

### 3.1 正核与原 Gaussian direct 的比较

原完整 Gaussian direct score

\[
 S_D=P_hu+hH(Z_h),\quad H(z)=-\nu\tanh^2\|z\|,
 \quad Z_h=h^{-1/2}E[u(X_h)\xi]
\]

一般不保序，已有有界光滑反例。原离散两点盒的充分单调门不能直接覆盖完整 Gaussian。新固定控制域正漂移形式为

\[
 S_P=\inf_{\alpha\in A}\sup_{\|\beta\|\le L}
 \{E[u(X_h+h\Sigma\beta)]+h[H(\alpha)-\beta\cdot\alpha]\}.
\]

每个 continuation 期望是正核，固定 inf/sup 保序且不放大 sup 范数。若 u∈C_b²、全域 Hessian 范数≤M2、||Sigma||≤s，固定 A 覆盖实际 Z_h，则

\[
 |S_P-S_D|\le\tfrac12s^2L^2M_2h^2.
\]

此桥不要求 M3、M4 或物理漂移界。实际 Z_h 覆盖、固定噪声维数／控制域、固定求积的 Stein 缺陷仍须保留。有限网格没有自动获得旋转不变性或同样的二阶量级。这给出一个单调新参照问题及明确误差，不把两个有限步算子说成相同。见 [正漂移桥](positive_kernel_finite_horizon_v1/gaussian_proxy_remainder_v1/POSITIVE_DRIFT_BRIDGE_ZH.md)。

### 3.2 Entropic 代理的真实偏差

完整 Gaussian entropic score `S_E=-tau log E exp(-u/tau)` 也保序，但其一阶风险为二次 z，通常不等于 tanh²。新 C_b⁴ 余项界为

\[
 S_D-S_E=h[\|z_0\|^2/(2\tau)-\nu\tanh^2\|z_0\|]+R,
 \qquad |R|\le(K_D+K_E)h^2.
\]

K_D、K_E 已展开为导数／漂移／协方差包络多项式。正核加权的相对导数界免去不必要的指数幅值放大；K_E 随正 tau 非增，可用 tau 的下界统一控制。

即使 tau=1/(2nu)，主项通常仍为一阶模型差。固定总时间下细分步长不会自动消除累计偏差。相应小风险包络或明确的新目标选择须进入真实比较。见 [一般余项定理](positive_kernel_finite_horizon_v1/gaussian_proxy_remainder_v1/THEORY_ZH.md)。

### 3.3 B2 action CE 与有限时域

动作 CE 与物理 innovation 内的 entropic 代理处于不同层。B2 使用 eta=4 的五动作 CE；比较真实与近似动作值时固定已经推断的 pi。策略差距为

\[
 \gamma=\max_a\widehat Q_a-C_\pi(\widehat Q).
\]

即使动作值完全准确，soft policy 仍可能有 gamma>0。令动作误差与后继传播合成 e_a，精细误差盒为

\[
 M_\pi(e;\widehat Q)=\tfrac14\log\sum_a\widehat w_a e^{4e_a}.
\]

它不能一般替换成 pi 加权平均或中心 posterior 的线性平均。规范化固定策略问题的直接界为

\[
 0\le V^*-V^\pi\le\gamma+\max_a e_a^*+M_\pi(e^\pi;\widehat Q).
\]

当前 scalar critic residual 和同一真实公共费用可从直接差值中消去；未来 residual／费用误差仍传播。仅 policy 支持 Stop 只截断 policy 侧未来，比较菜单中的 continuation 机会损失仍在。见 [完整 action-CE 理论](positive_kernel_finite_horizon_v1/b2_action_ce_v1/THEORY_ZH.md)。

原 `_ce` 用保存 raw log 词，不重新归一质量。W=sum exp(ell) 时，raw CE=规范化 CE-log(W)/4。row-specific 偏移须在本层进入误差，不能穿过非现金可加的 C0 统一挪到根。实际 B2 的 whole_box 失败会保留诊断后继续评分，因此 normal 成功不能替代共同盒单调性／不变性的证明。此点在 [完整独立审阅](positive_kernel_finite_horizon_v1/b2_action_ce_peer_v1/REVIEW_ZH.md) 明列。

### 3.4 严格区间实现已完成一次实际资格

新 [action_ce_interval_v1](positive_kernel_finite_horizon_v1/action_ce_interval_v1/THEORY_ZH.md) 用 Fraction、exp／atanh 的解析余项和192-bit向外取整，完整返回 normalized/raw CE、质量偏移、gamma、posterior误差及四个log-sum-exp。没有用普通浮点结果冒充外包。

独立源码复核后只执行一次冻结七组资格：子进程exit0，1.261539654秒，RSS11136KiB，stdout/stderr为50/0字节。实际25次API尝试含17返回、8预期拒绝；75项内部检查通过，125条journal均保留。七组属于一次接口资格，科学实验／模型／native／新目标调用为0。全部源码前后原字相同。

固定案例中，理想softmax表达的gamma约0.289380879124，而非0；非均匀误差盒约0.109914685787，大于其线性均值0.1。负raw质量偏移例的raw值0.7对应规范化值0.2，接口不会把它当作策略提升。罕见正支持的误差约1.17333e-25仍被保留。独立原件读回核对完整125行、17返回图和10个归档成员，主要区间的最大实际宽度为2^-191，满足原2^-120门；这个精度门仅覆盖冻结案例。该复核共1043项只读检查，不构成新的模型实验。复核末尾元数据序列化失败及随后仅修复元数据的记录一并保留，未重跑候选函数。见 [实际原件独立复核](positive_kernel_finite_horizon_v1/action_ce_interval_actual_peer_v1/REVIEW_ZH.md)。

这没有建立真实B2的uniform epsilon，也没有取得缺失的pre-target critic五值。实际B2输入的接入须恢复完整捕获；不能从log-policy反推或以目标后的action_values替代。

### 3.5 B2 可在原离散概率律上精确表示为正核控制

不必为了得到正核结构先把实际B2换成Gaussian。固定保存的两个正raw权重并精确归一为q、p，令d=x_plus-x_minus>0，则population回归严格给出Z=(v_plus-v_minus)/d。对孩子共同盒I=[l,u]、宽R，固定J=[-R/d,R/d]，取L≥Lip(H|J)，其中H(z)=-A tanh²z。只要L/d≤min(p,q)，便有

\[
 S(v)=\inf_{\alpha\in J}\sup_{|\beta|\le L}
 \left[(q-\beta/d)v_-+(p+\beta/d)v_+
 +H(\alpha)-\beta\alpha\right].
\]

这与原score逐点相等。辅助核非负且和为1，但实际采样概率、原端点和费用不变；证明不交换inf/sup，也不要求H凸。取L=2AR/d，充分条件就是min(p,q)d²-2AR≥0，与现有whole_box的严格正余量门对齐。cubic反解的收缩因子仍为1/(1+rho)，后置费用系数仍为1。

原源码参数范围允许A≤1/4、rho≥1/20、kappa≥0，取I=[-7/20,1]。理想source-formula增量给统一余量至少47/120；对实际F64增量，只要两个明确的有理词不等式成立，保守余量仍至少17/120。新证明还给出pre-fee盒不变性、一般递归后置费的充分准入门，以及当前一层B2的完整费用条件e+r+13P+B_copy≤7/20。后者保留terminal、current、dynamic-root和critic，不能漏掉共同已付成本。

这些常数是定理，不是新采样的经验收益。当前保存RESULT中的16个whole_box检查均为passed=true；它们原本明确没有证明IEEE误差或输入盒不变性。新的原词／费用实例化须逐项给出自己的记录。完整同law证明及Gaussian law、moment、时钟和风险模型差见 [离散概率律与Gaussian的连接](positive_kernel_finite_horizon_v1/b2_discrete_gaussian_law_bridge_v1/THEORY_ZH.md) 及 [已采纳的两项文档更正](positive_kernel_finite_horizon_v1/B2_LAW_BRIDGE_CORRECTIONS_ZH.md)：entropic温度须tau>0，已完成inverse的局部误差分别进入F01 Action.epsilon或C03 action_errors，不能重复衰减。独立全文审阅支持核心恒等式及常数。因此，B2正性路线可保留原分布；选择Gaussian近似时才需支付相应模型差。

另有一个后续接线要点：原context层也调用raw CE，并用机器计算的-log(n)作log质量。其规范化实数参照与实际raw context偏移须分列；本地row原词不自动提供context调用中的实际log词，不能用通常的ln(2)数值猜补。

## 4. 训练和推理如何接入

训练先固定联合任务、可见信息、偏好、费用和比较臂，再用完整生成后的 NDU／外部风险约束评价物理参数更新。可微的已证明原语可用隐式梯度；硬 codec、离散停止、参数共享和真实评分不能因局部 VJP 通过而被称为全可微链。critic 的学习与物理生成器的学习应分别记录；局部 surrogate 的改善不代替全局目标改善。

推理时 controller 读取真实 carry 与预算，选择继续、付费信息获取、精化或停止。预期收益须超过新费用，最终四模态输出和一致性按同一任务评分。免费 oracle 上界、完整离线枚举成本和部署选中路径费用分别保留。

严格区间层可以保留原 critic/policy 词，计算 gamma、raw偏移和误差盒上界，再进入有限时域或 robust decision。它不会凭空得到小的uniform critic误差；缺少物理误差前提时只能给条件性界，不用训练MSE填无依据的小半径。

## 5. 实证对方法的实际约束

| 已保存证据 | 实际结果／作用 | 尚未支持的结论 |
|---|---|---|
| B2四模态开发实验 | shared静态mask9 CE=0.8164151459538317；独立Direct静态mask9=0.8163727833400132；shared动态=0.7401673022938778 | 动态已优于强静态；未见任务泛化；基础模型已训练完成 |
| 原固定九例有限时域资格 | 一次exit0；75内部谓词、22 API尝试、27有限策略枚举；独立原件读回完成 | 75次独立实验或共享NN全局最优 |
| 正漂移scalar资格 | 原径向负尾例上新正核保留正响应；固定残差序列与证明界相符 | 自然任务质量提升或所有高维网格通过 |
| 主分支T4–T7完整原件 | 核35226历史native调用；T4 recursive在24项中全负，T5/T6增益不稳定或极小；T7微小增益伴随4.385倍native调用 | native变多就是净收益；规范utility费已作时间／能耗标定 |
| CPU28与N7 | 检查点运输、环境锁和源准备已有原件；新科学执行未启动 | 已完成真实28编码、七视频评估或独立确认收益 |

T7在等权family、其它费用相同且每native调用为后置加性费用的条件下，保存数据对应的盈亏临界价格约1.3631e-11 utility/call。这是条件价格诊断，不能当成实际硬件成本。不利结果继续保留，不通过改价格、删负行或重复挑选制造“闭合”。

来源：[B2实际分析](four_modal_training_20261227/recovery_actual_v2r2/ROOT_PUBLIC_RESULT_ANALYSIS.json)、[九例原件](positive_kernel_finite_horizon_v1/qualification_v1/)、[主分支正文和T4–T7读回](repository_audit_20261227/main_60366fd_complete_bodies_v1/README_ZH.md)。

## 6. HIA的具体作用与实现距离

本批 [HIA/native接线审计](positive_kernel_finite_horizon_v1/native_port_review_v1/REVIEW_ZH.md) 已逐个区分实际native与host：

| 路径 | 实际native部分 | 未被该路径覆盖 |
|---|---|---|
| B2 scalar worker | 加权population矩、实际协方差/cross moment、Cholesky回归Z；底层同私有factor具有局部VJP | 风险tanh、系数sigmoid、cubic反解、费用、action/context CE、400-state和训练仍在host |
| B2本次保存运行 | 16次LINEARIZE、0次native VJP | 两个critic partial pullback不能称完整NDU反传 |
| 独立multinoise Rust | component/radial C0、固定F64 h、children与系数VJP、有限MAX | 不等于B2非等权law、Gaussian正漂移game或HIA浮点 |
| 保存的HIA backend | 整数、布尔、字节buffer/chain和所有权操作 | catalog没有F64、sqrt/tanh/exp/log或tensor运算；这是历史观测而非本次live刷新 |
| Runtime worker | artifact、进程、完整返回、RuntimeReceipt的真实绑定模式 | 现有admission限定Learned22 N2，不是任意数值函数注册器 |

HIA有用的层是明确语义之后的状态推进、资源／所有权合同、数值原语及可追溯机器码。当前T4–T7确实执行过定点更新，但forward／gradient仍是host，不能称完整训练图已迁移。F64位串放入u64只保存原字，不产生HIA浮点算术。

最小native开发合同已具体到独立 supplied-q positive-table worker：给定q、a、b和参数词，计算完整energy、hard/soft值、权重、两次真实raw root、输出及q局部VJP。最大两矩阵530448字节，须用完整F64 artifacts，不能挤进旧32KiB JSON行。Gaussian积分及误差证明、Fraction费用和有限时域／CE误差层仍在host。新wire/profile/注册和验收矩阵已写明，尚未实现或执行。

真正的HIA数值路线还需F64类型与舍入语义、transcendental／root定义、lowering／ABI、数组布局、内存／循环界和实际执行验证。HIA不会补上缺失的联合数据律，也不会将非凸训练自动化为全局可解问题。性能优势必须在同输入、语义、精度和完整成本下测试。

## 7. 工程审计与未闭合项目

Objective/Prompt已补齐17文件候选、10文件base和6个owner依赖，另读取固定error ABI。同步provider.build位于runner总预算起算前；新run先插入Admitted/revision1，后续clock／attach失败没有原同步清理。

限定补丁使用现有cancel→实际cancelled revision→remove，仅补偿本次非幂等新插入。独立源码复核未发现该分支的确定新阻断；真实error.rs确认service error在in-process转换中保留boxed typed source和receipt。Rust编译／状态验收、late-bind事务、完整preparation预算和durable cleanup返回仍未完成。见 [owner完整上下文与差分](repository_audit_20261227/objective_owner_full_context_v1/REVIEW_ZH.md) 及 [error ABI附注](repository_audit_20261227/objective_error_abi_addendum_v1/ADDENDUM_ZH.md)。

| blocker | 本批达到的状态 | 完成出口 |
|---|---|---|
| Gaussian direct不保序 | 原反例保留；新正核及二阶桥已证明 | 实际采用的控制问题、law、网格和完整误差资格 |
| 代理风险与原NDU不一致 | 一阶模型差和二阶常数已明确 | 固定目标选择，真实比较计入偏差 |
| action CE与有限时域 | 固定pi、gamma、posterior、Stop和raw质量完整证明 | 真动作误差、共同域、保存原词的实例化 |
| exp/log严格数值层 | 新源码经过独审并完成一次固定七组资格 | 真实capture接入及生产F64返回到实数解释的独立桥 |
| 两原子与Gaussian law | 已得原两原子score的精确正核inf–sup表达、统一参数余量及后置费条件；Gaussian另立误差桥 | 保存原词／费用条件实例化；生产浮点误差与可达域接线 |
| 自然输入与N7确认 | 源、模型锁和运输准备保留 | 原镜像状态核清，实际plan发布，窗口→CPU28→N7完整执行 |
| 动态净收益 | 当前开发数据仍未胜强静态 | 固定价格、全输出、独立确认集的可复现净增益 |
| 完整HIA训练／推理图 | 已明确实际native范围及新port合同 | 实现、编译、ABI／精度、同语义性能验证 |
| Owner与预算 | 限定source补丁、错误ABI和失败边已审 | Rust真实gate、完整事务／预算验收 |
| 共享网络全局最优 | 有限控制定理不代替非凸参数问题 | 另立可证明参数类，或报告可复现受约束优化结果 |

这些项目不能统一标为“全部闭合”。证明、有限资格、历史结果读回、源码提案与真实多模态运行各有自己的证据范围。

## 8. 远端恢复与提交

主机目录接口恢复过，返回配置主机；随后原COMPACT同键process_start、host_health、process_list_page及只读operation_start仍返回Internal error，没有新job／operation ID。旧CPU28 metadata镜像维持UNKNOWN；四次并发file_info的结果因本地格式处理失败未保留，不能推断其状态或文件是否存在。

恢复沿原 `ndu-cpu28-env-samepath-reconcile-29c21622-v1` 身份：先核十件metadata、原normal两流及镜像receipt，再安装N7源码、发布实际preselection plan并推进科学阶段。源字／参数不同的非COMPACT请求不能替代它。完整说明和只读核验源保存在 [同键续接包](prospective_modal4_20261227/cpu28_n7_resume_review_v1/RESUME_ZH.md)。Colab/Kaggle优先保持；当前访问错误不是云端完成证据。

本批沿既有研究分支自动提交，未修改main或HIA分支。GitHub在73d8上返回四个Actions均queued/pending、conclusion=null，不能宣布CI通过。实际新commit、CAS更新和native Git回读身份保存在publication receipt，PR正文按实际结果更新。
