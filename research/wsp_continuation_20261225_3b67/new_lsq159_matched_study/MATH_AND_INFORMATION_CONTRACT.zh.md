# 新命名的 learned-law LS159 对照：数学和信息合同

## 1. 研究对象与状态

本包准备一个新研究。原 D/A 的 1,272 字节工件、原拟合数据包及原 512-world 流没有被替代或重建。新结果不能沿用它们的身份、计数或历史结论。源准备与解析夹具资格不构成真实世界、模型训练或端到端质量结果。

固定父工件为已恢复的 E6 renewal checkpoint：172,222 字节，SHA256 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。该对象是有限控制图政策，不能当作正在运行的 Laya 交易模型，也不能把此研究中的收益称为交易收益。

可编辑坐标只有三个 continuation 读出行，每行 53 个 F64 参数；中心是零残差。encoder、checkpoint transition tables、合法动作、deadline、fee 算法、STOP/SUBMIT decoder 和 first-index argmax 全部固定。eta=1 在任何新 entropy/world 之前声明，是风险 hinge surrogate 的阈值，不是训练估计值，也不是球乘子 lambda。

## 2. 信息与计算边界

learned loader 只执行已 pin 源文件中逐项列出的定义。它不调用旧 load_context，不执行脚本主函数，不导入 Owner，不读取 truth_transitions.npz，不构建独立 law。Actor 的两处 head MatMult 保留原实现；task Oracle 和法则路径保留原 checked_mm 的显式归约语义。重复 head 重建只用于逐字核对，并列入实际成本。

TRAIN 的两臂共同材料一次形成：完整 learned-law 结构图、exact fee keys、H49、parent4、phi53、合法 continuation mask、相同 teacher residual targets、相同权重。实际拟合 worker 只收到共同封存的 G、b、c、球半径和数值 profile。它没有 world/Oracle/Actor 接口。teacher、feature、图构造与封存都是共同准备成本，不能从直接法成本账中消失。

独立 law 的固定表只允许在最终两臂参数封存后由 TEST loader 打开。这个 law 以前已被研究过；“未传入 fit”不等于“新 law”。新 IID/OOD 世界来自另行冻结的 generator 与后取 entropy，所评价的总体仍以该固定 generator 为条件。

## 3. 可表示动作类内的 teacher

动作编号为 0 STOP、1 WAIT、2 READ、3 REPAIR、4 SUBMIT_0、5 SUBMIT_1。对每个合法非终端节点，先断言三个 terminal action 都合法，再使用实际 F64 decoder 的三个 terminal score 与 first-index tie 选择 b*。teacher 只允许这个 b* 与合法 continuation；不允许另一个更自由的 terminal 策略偷偷作为可实现标签。

令累计精确费用为 f，风险阈值 eta=1，c=1/100 为一次 inclusive decision call 的逻辑成本。定义：

- h_z=max(f+z-eta,0)，z=-1,0,1；
- A=1+5(h_1-h_-1)/2，1<=A<=6；
- shift=5((h_-1+h_1)/2-h_0)/A；
- U_0=-f-5h_0；
- U_4、U_5 是按各自正确概率加权的 +/-1-f payoff 再减 5 倍相应 loss hinge。

U_b 不含当前 call 的 -c。root teacher value 也省略所有政策共同的 -eta/4；这不改变排序，但不能当作 true-CVaR NDU 数值。V 包含当前及以后所有 call。因此 terminal total 是 U_b-c，continuation total 是 E[V_child]-c。当前 call 恰好相消。对实际 F64 terminal score t_b*，正确相对目标为

q*_a = t_b* + (E[V_child]-U_b*)/A。

存储目标 residual 是 RN64(q*_a-parent_q_a)。拟合所有合法 continuation 的残差；非法动作保持 NaN+独立合法 mask，不进入 Gram。

restricted 与 unrestricted exact DP 都保存 root value；两者之差只度量此固定 terminal decoder 的自由度损失。F64 目标舍入造成的节点选择变化单独记录。它们都不是全 159 参数类的最小不可表示误差证书。实际 compiled quadratic loss 也不能未经误差核对就称作逐 row 精确 MSE 或策略 regret。

为后续误差分解，只对预先固定 TRAIN world0 附存已计算的 restricted V* 与实际 terminal score 的 F64 hex，最大 8 MiB；达到该保存上限就标注该诊断 unavailable，不改换 world 或重算。全部世界已有的 phi、parent、target、mask、fee keys 和 max residual rounding error 继续保存。此步骤没有新增 DP、PMF 或 student head/occupancy。现在不能声称逐行验证 performance-difference identity；将来若需要新的 student score 或同 law occupancy，必须另行冻结调用与成本。`restricted_teacher_actions_changed_by_residual_F64_rounding` 比较的是受限 teacher 的动作，不是自由 teacher。

每个 TRAIN world 的合法 (row,action) 数为 M_w，每个这样的目标权重固定为 1/(N_train M_w)。这不是 candidate-dependent occupancy。所有支持、权重与目标在两臂拟合前一致；任何日后额外 oracle 查询都必须另行对齐并记账。

## 4. 同一球约束二次问题

对于三行 d_a，实际封存的 F64 编译目标为

f(d)=c0+sum_a(d_a^T G_a d_a-2 b_a^T d_a),
sum_a ||d_a||^2<=R^2。

R=708199901541993/1125899906842624；ridge mu=1/65536；没有 whiten/normalize 后偷换坐标度量。按固定 world/action/256-row block 顺序累计 G、b、c，最后对 G 对称化并加 mu I；实际矩阵字节定义本次拟合目标。这里只认证这个已编译目标，不宣称它恰等于任意精确实数 row reduction。

以 exact Fraction 对三个实际 F64 G_a-mI 作无 pivot LDL，m=mu/2。每个 D pivot 必须严格正。失败不能 clamp eigenvalue、增加 ridge 或换目标后仍称同一次实验。

直接法对三个 G_a 作 eigh，使用一个共同 lambda>=0：

d_a(lambda)=Q_a diag(1/(eig_a+lambda)) Q_a^T b_a。

无约束解在保留球内则 lambda=0；否则从 1 开始至多 64 次 doubling，再固定 96 次二分，保留可行 high。两臂都使用同一内部半径 R_work=RN64(R(1-2^-40))。最终仍用 actual F64 words 的精确 Fraction 范数检查原 R 球；保留量不替代精确检查。

给任意实际可行 d 和非负 lambda，r_a=(G_a+lambda I)d_a-b_a。由 G_a>=mI，

f(d)-f* <= lambda(R^2-sum||d_a||^2)
             + sum||r_a||^2/(m+lambda)。

证明：L_lambda(y)=f(y)+lambda(||y||^2-R^2) 的曲率至少 2(m+lambda)，故其无约束最小值不少于 L_lambda(d)-sum||r_a||^2/(m+lambda)。对球内最优解，f* 不少于该无约束下界。整理即得上式。代码逐个用 exact Fraction 计算球条件、残差和证书；保存完整 LDL。该界只认证 compiled F64 quadratic，不认证 NDU、CVaR 或模型能力改善。

Adam 以同一 G/b、同一球与零初值执行固定 4096 次更新，beta1=.9、beta2=.999、eps=1e-8、lr=.01，采用相同保留球的全 159 坐标投影。最终选 step0..4096 中 F64 compiled objective 最小者，严格比较时最早 tie。没有 validation/teacher 重查询。它是同坐标一阶优化，有 4096 次解析梯度更新，model backward=0；不是整模型 encoder BP。谱解有零优化梯度更新；其事后 KKT residual 是验收成本，照常记账。

## 5. learned-only selection 与完整混合 CVaR

两臂各预声明尺度菜单 {0,1/4,1/2,3/4,1}。九个唯一 residual 工件（共同 canonical zero 加每臂四个非零尺度）在 selection entropy 前封存。每项都再核 actual F64 范数。只对 64 个 learned-law IID 世界评价，连同 E6 共十个政策/世界，不读取独立 law。

不能平均 world CVaR。对每个阈值 theta 累计完整 world-conditional functional：

H_n(theta)=theta+(20/n)sum_i E_i[(L-theta)+]。

复用已证明的全合法政策 source alphabet/grid，非某个旧候选的实际支持。每个 actual loss 原子有向上 grid cover 距离 <=epsilon=2^-38。取 pooled VaR 的向上覆盖点，由 hinge 单调不增，H(theta_up)-H(VaR)<=theta_up-VaR<=epsilon。因此

min_grid H_lower-epsilon <= pooled CVaR <= min_grid H_upper。

每 world 用原 functional_bounds 向外包围，再以 Q48 floor/ceil 转为整数累计。64*128*2^48=2^61，未溢出 int64。2 的整数幂缩放在此有限 F64 域精确；mean、calls 同样向外累计。风险误差不是任意 tolerance。

候选入选要求 mean_lower>=E6_mean_upper、risk_upper<=E6_risk_lower、calls_upper<=E6_calls_lower，且 J_lower>E6_J_upper，其中 J=mean-risk/4-calls/100。全 world 完整分布逐字相等时可证明三个差都为零，但不能算严格 J 改善。合格项按最高 J_lower、最早尺度选择；无合格项返回 zero159，并明确该回退不自动具有 E6 安全性。此门只描述 selection 有限集合，没有人口置信含义。

## 6. 候选冻结后的 TEST

TRAIN128、selection64、TEST1024 对；每对独立取得 IID/OOD 各一个 world，共2048个 world。每阶段一次固定长度 entropy tape，先持久化，再用原 proposal AST 与 PCG64 转换。每个 proposal 保留；不因为重复、已见、坏结果或算法失败删样本/重抽。全局既往 exposure union 仍不完整，不能声称无重叠或“全部未见”。程序报告本研究内跨阶段 overlap；未知全局覆盖范围保留。

四个固定政策 E6/zero159/谱解/Adam 在同一 world、同一 law 配对，两个旧固定 law 分别产生完整条件 PMF。每个 world 的实际 Actor 特征缓存可共享，两臂动作始终只读 learned posterior；evaluation-law 身份不进入 policy。所有模型/teacher/PMF、代数统计、I/O 成本分开记录。共16384个请求的条件 PMF；实际共享的 Actor 工作不能伪装为每臂独立端到端耗时。

五比较为 D-E6、D-zero、A-E6、A-zero、D-A。每比较两个 law、IID/OOD/pooled 三 cohort；每个 candidate eta 都固定1。parent-A 使用全 source grid。risk improvement 的下界来自 min_theta E[H_parent(theta)-H_candidate(1)]-epsilon。mean/call 是对应的配对差。

pooled 的每个样本是同一对两分量在 pooled 同 grid/eta 下 functional 的平均 Y_i。平方必须是实际 Y_i^2，含交叉项；confidence n=1024，而不是2048。独立 world 内的完整 PMF 积分不增加独立样本数。

CI family M=10*((480+2)+(300+2)+(729+2))=15150。family failure alpha=1/20 与 CVaR tail=1/20 是不同参数。使用单侧经验 Bernstein lower bound；不是双侧CI。原更正后的证明及 Theorem4 来源保存在 reference/PAIRED_PROOF.v2.zh.md。log(2M/alpha)=log606000<14。所有30行完整报告，不能只挑正的一行。旧证明的一侧修订原文及 diff 保留，不改旧身份。

描述性 TEST 表另用 Q40 向外累计 full pooled functionals，给24个 cohort/law/policy 组合的经验混合 mean/CVaR/calls/J 区间；它们不是人口CI，也不能用来重新选参数。pooled 描述性分布含2048个 world PMF，confidence 仍按1024个配对样本。

## 7. 数值、资源和声明限制

单 world 物理态上限5461、fee态32768、PMF Fraction位长16384；配对组件的外部 rational 字段另有8192位上限。任何达到预算、非有限、输入变更或序列化超限都失败关闭，保留已有文件，不删样本替代完成，不换 gate 重跑。TEST 的256KiB raw record限制在 JSON/Fraction parsing 前执行。

新人数使用新累计预算，旧524288总fee态上限没有被重置来冒称旧合同。每阶段明确 CPU/AS/alarm、输出总字节和单文件上限；声明的 systemd 资源请求与进程实际观察值分开。provider 选择须先按现有授权路线考虑 Colab/Kaggle，本包不读取凭据、修改绑定或抢占别的会话。

主证据只能按实际终态陈述。1024对的置信门可能保守/不确定，未承诺统计功效。无论结果怎样，本包都不自动部署参数，不触交易授权，不宣称生产 adoption。固定有限图改进不能替代 HeptaTrader 现场行情/订单、跨世界泛化或完整 Hepta Neuron 六模块的质量证据。

## 8. v2 来源门与依赖补充

entry 对 train 空集合、两 fit 的 train、selection 的 train/两 fit、TEST 的 train/selection 回执要求精确键集；每项在任何科学/entropy 前按冻结 pin 验成功终态字段、source/protocol，完成前再核相同原字节。ASSETS.json 自身也 before/after 绑定；TEST 在 CANDIDATES_FROZEN 与两实际参数的身份和球条件验证后才读取独立 law 原 bytes。外部 trusted job 状态仍须另外归档核验，文件回执不冒充系统终态。

threadpoolctl 3.6.0 是此任务的私有只读依赖，官方 wheel 与其模块原字节全部 pin，旧 Python/NumPy 安装保持。numeric_profile 报告实际导入该模块的版本和身份。它只观测原 BLAS pool；数值算法、预算、选择门和 fixture 源没有因环境缺件而放宽。

总 phase 计时包含其工作，但 TEST 的统计/I/O 没有单独分项计时；不足以给每臂独立端到端速度。失败时未保存完整 Counter 只能标 unknown/partial，不等于零。
