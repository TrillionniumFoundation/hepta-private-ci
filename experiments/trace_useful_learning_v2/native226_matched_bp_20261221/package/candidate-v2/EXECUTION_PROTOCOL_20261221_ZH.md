# Native226 同92坐标 BP 候选：冻结源码与执行合同 V1

状态 SOURCE_ONLY：0编译、0新前向、0执行VJP、0训练。任何数值结果均待后续独立准入；本候选不修改原模型包、publisher、其他工作树或退役产物。

## 源码与实现范围

source/p15_profile.rs 的原14,242字节是完整未改前缀，仅尾加private reverse子模块。PROFILE_HOOK.patch可直接审。law/network/data/reflected_ops原字来自已执行native226，反向law/phase原字来自固定9ea7。CORE_SOURCE_MANIFEST_V1.json及revisions保留最初核心；R2只在trace分配前增加既有MAX_SEQUENCE_STEPS准入、移除未用import、澄清原branch_signature仅P15 clip。未发生编译/模型失败，不能将静态修订写成实测修复。

Linearization226借用同一个immutable Network226和输入，通过实际forward_observed创建私有primal；不接受外部trace。返回4×23系数梯度，保留law/phase/self/lower/Call/Risk的全部状态链；不输出或更新134冻结位。参数为零不跳过P15系数梯度。upper gain直接有效坐标，无softplus链；lower原语义冻结。投影更新只有gain floor，from_fixed_edit核134逐位不变。

## 先执行独立资格事件Q，不自动训练

固定已曝光fit position17。原decoder验证5999文件结构/标签范围；不称未读到的新数据。model0为原166零扩展；model1只设P15=(-1)^(u+k)·.02·(k+1)/15，其余原32不变。原gain若≤floor+2e−5则预检拒绝，不临时缩步长/抬gain/换样本。

- 两模型×92坐标×两个h=1e−5、1e−6：全部中心差分保存和判定，不挑最好h。
- 两模型的固定方向 v[u,c]=(((7(23u+c)+3) mod11)−5)/5，两个h均判。
- 另一gain全floor模型：8个gain×两个h的可行单侧差分。
- 每项绝对误差≤2e−6+2e−3·max(|AD|,|FD|)，值全有限，实际clip端点计数0，以下明确枚举的数值piece一致。
- 原166零扩展初始、80完整控制/状态、最终输出位级比较；零60系数实际收到新feature梯度；92每项数值检查。
- 精确floor投影、134冻结、invalid gain/NaN seed/NaN gradient/empty sequence拒绝。
- 所有完成行保留；任一失败整体FAIL，绝不自动继续训练、调整容差或补挑样本。

预计成功路径为763个226 forwards：3基点+736中心探测+8方向探测+16单侧探测；3VJP/240 reverse steps。另1个166 parity forward、一次额外原初始化用于解释检查。此是计划，不是已执行计数。成功模型构造、受检失败调用、保存输出另计，实际结果为准。

## 数值piece的精确适用范围

原core的branch_signature仅clip_flags。本driver另从真实OLD state与actual completed step构造明确piece：
1. P15 clip flags；
2. sigmoid的drive≥0与bounded target的fraction≤.5；
3. reset在NEW boundary的B3 deposit floor索引；
4. phase reset gap下的|k_plus*y|>.5、|k_minus*y|>.5，以及y≤L/2。

这些是已读Rust源的算术分支，不宣称枚举libm内部或全部浮点非光滑行为。两个中心扰动与基点必须具备相同列表，否则该固定资格失败而不忽略该行。B3分段在实数上C2，same-floor要求是本次保守数值资格范围，不是说跨结点必不可微。

实际law_step没有速度符号upwind切换：left/right都是MU−v的线性函数。速度符号不纳入piece拒绝，而单独保存negative/zero/positive次数。所有perturbed forward仍经过真实速度、CFL、非负状态、边界准入；没有假设非法输入导数。reset gap由固定域约束处于[.25,.65]，远离deposit要求(.1,1.9)的边界；基点与扰动实际输出仍要通过原校验。

phase_pullback沿用解析场导数对原近零多项式分支的截断精度近似；即使piece相同也不能称整个f64程序严格处处可微或区间认证。原166资格不能替代新226资格。

## 后续独立训练事件T（未授权启动）

仅当Q权威终态PASS，Q原结果、全部source/input、编译二进制与运行时身份都被外部管理runner验证且后续执行获授权时可运行T。不能接受任意可改的PASS字符串；必须绑定实际冻结manifest和结果全字节。此源码CLI本身不是权限owner，执行准入由管理流程负责。

固定算法：同原166零扩展226，同134冻结，同92直接坐标及gain floor；24步full-batch projected SGD，lr=.01，无momentum/line search/调参/早停。每步同round0 32条原固定顺序，每例一次retained primal和一次92VJP；梯度/32，投影只限gain。保存25份模型、24份梯度、所有逐例CE/更新前均值、最终32预测。

预期完整路径800个226 forward=768retained+32endpoint，768VJP/61,440 reverse steps。当前没有运行。endpoint固定24，不按中途CE选最好；RESULT的COMPLETE只表示诊断完成，不表示改善。任何负结果完整保存，不追加超参数搜索。dev1495和官方test3498均不用于本次选择。

编辑臂保留已冻结3/3/2/3向量/原forward结果，本次不重拟合/目标/选面。相同profile、数据、可训练维与约束不等于相同优化目标：编辑解内部drive SSE，BP优化完整动态CE。可比较训练诊断的结果和成本，不能当同目标解析解与SGD优劣证明。

## 资源与计量合同

未创建或绑定计算runtime。未来须在实际可用合法hepta-runtime profile中执行，先核资源/工具链/任务冲突/退役marker。不能编辑profile、绕过private限制、占他人任务或重建retired target。

拟定Linux单CPU、硬地址空间≤512MiB；Q CPU≤60s/wall≤90s，T CPU≤120s/wall≤180s；总输出≤32MiB、单文件≤4MiB；新独立输出目录，禁止覆盖。若配置合同更小或不能强制/观察这些上界，任务状态为不可承载，先交root，不能换名放大。

编译独立事件：精确Rust1.95.0、edition2021、opt-level3，无fast-math/target-native/未披露RUSTFLAGS。先核源码，产生新binary后冻结其SHA/完整rustc/运行库身份再运行。当前没有binary、版本实测或编译结果。拟用 std-only rustc source/bp226.rs，无Cargo全仓门槛。实际资源资格前不运行：
- binary qualify INPUT_DIR NEW_Q_DIR
- 之后另获准入的 binary train-exposed INPUT_DIR NEW_T_DIR

Rust Instant只记录阶段wall。真实CPU、RSS、信号、限制、exit来自外部managed runner。不能用wall推CPU或把512MiB预留写为实际峰值。初始化、primal、reverse、gradient聚合、投影/重建、评估、输出与准入/编译分别报告；中断、失败、未知作业不得自动重试或视为成功。

## 科学边界

P15 y来源是解析标签CE输出梯度→固定W逆问题→内部forced轨迹→logit(q)。原Direct没有主体VJP，但不是全链gradient-free，warm-start祖先也有BP。不能称已验证外部agent轨迹模仿。

当前763资格前向/800训练前向只是固定计划。所有旧数据已曝光；即使Q/T通过也不建立新的确认泛化、基础模型能力或训练时间优势。完整编辑成本包含目标/forced law/全部面/选择/验证/失败；已完成96forward的时间不能作编辑训练总耗时。源审计69文件原包不改。
