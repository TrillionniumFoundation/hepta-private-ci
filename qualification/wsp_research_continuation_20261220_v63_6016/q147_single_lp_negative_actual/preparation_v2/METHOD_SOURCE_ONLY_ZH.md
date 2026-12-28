# 六个固定根修复目标：单次 Q147 LP 与原始存储后验

SOURCE_ONLY。当前未调用求解器、编译数值矩阵、创建候选、运行 Actor/native/DP。旧 SLSQP 草案保留且未执行。本版选择 LP 是因为原外盒在固定 B49 下充分蕴含 R4，不是根据一次新求解失败改算法。运行时、完整输入和唯一封套尚待冻结及根节点审阅。

## 1. 固定问题与身份

消费已经完成的 rootreach177 原件：177 原世界、固定根0、两条各自冻结的共同评价 law。两 law 的两父动作联合正概率闭包须逐标记全字相等，不能只比较计数。共同轴固定1569状态，按原world ordinal及state ID排序。下列六项恢复原R3动作，其余1563项保留E6动作。

|ordinal|case|state|E6|target|
|---:|---|---:|---:|---:|
|66|exposed128_iid_17|251|1|4|
|75|exposed128_iid_26|117|3|5|
|80|exposed128_iid_31|20|2|1|
|90|exposed128_iid_41|8|1|2|
|104|exposed128_iid_55|116|2|1|
|112|exposed128_iid_63|30|2|1|

不重新BFS、算Γ、筛根或挑标签。全部支持已曝光，Fresh6不读取。六点固定终止门已实际通过；它只消除两个终止目标之间的常量阻塞，不证明共享Q可行、旧46686、Actor或NDU通过。

Q147是三条continuation行，每行48权重+bias，对应动作1/2/3。动作0/4/5是固定终止分数。每状态使用E6同次Actor保存H48与forward50，不重算H/tanh/belief/mass/bank/public。H追加精确+1仅作数学读出。

E6完整gzip SHA=e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4。其B49按原F64的49词与COMMON完全一致。B49不是F32提升值，禁止再次量化；所有body/core/其他non-Q字段保持。原字检查曾误加“B49须F32提升”的额外断言并失败，该失败与随后必需F64身份通过均保留。新196头=147个新F32精确提升+49个原F64字。

半径中心为原P196，不是R3/E6/563a。686共同参数布局是q0[0:147]、历史lower[147:294]、upper[294:441]、B49[441:490]、P196[490:686]。

## 2. 所有first-legal约束

对目标t、每个其他合法对手a，令φ=(H,1)。A在目标continuation块放+φ，对手continuation块放−φ；b=c_a−c_t，其中continuation常量项为0，terminal常量是原保存分数。原从小动作号开始的first-legal要求：

- t<a：Aq≥b；
- t>a：Aq>b。

所有合法行保留，不按slack、重复H或常量状态删行。最多7845行、768810个带符号系数拷贝。常量行须精确核验并保留，失败则solver_calls=0。此时只排除固定B下指定目标合同，不能外推其他动作目标或body编辑。

## 3. 原外盒的F32向内端点

L_j=P_j−h，U_j=P_j+h；proposal取l_j=ceil_F32(L_j)、u_j=floor_F32(U_j)，再精确提升给F64 LP。旧COMMON lower/upper含额外RN32 reserve，本次不把它们冒称原外盒，也不沿用其收紧。

端点用既有有理RN-even及必要的一次相邻数值移动构造，独立验证方向与紧邻外侧值。±0数值相同，端点精确零规范+0；候选−0不因此被排除。294端点构造单列，不叫294候选。此连续盒包含原外盒所有F32值；RNE单调且两端可精确表示，故盒内连续点RN32后仍在盒内。越界solver末点不裁剪，交完整后验拒绝。

原COMMON证明147h²≤16−||B−P_B||²。本次固定B相同，故原外盒充分保证R4。仍重新核固定B消耗与原half关系，并对唯一候选逐196项验证原R4、逐147项验证原外盒，不依赖solver状态。

## 4. 唯一LP与末点

变量(q,τ)∈R^148，maximize τ，0≤τ≤1：

    A_i q − strict_i τ ≥ b_i
    l_j≤q_j≤u_j.

weak行不加margin。有限严格行有严格可行点当且仅当存在正共同τ；τ上界1不改变正可行性。若无strict行，τ与q可行性分离。

预定唯一 scipy.optimize.linprog(method="highs-ds")。最终协议固定options/真实SciPy与HiGHS原件/单线程/时间与迭代上限。没有第二solver、SLSQP、Adam、重启、搜索初值、调margin或best-iterate。数值A/b的F64转换须逐项无损核对；不能表示则失败，不静默改变数学行。保留实际matrix/objective/bounds分页字节。

原solver status/message/nit与完整返回向量先保存。最多消费一个完整有限148末点；若非成功status仍有有限末点，可按预先固定流程作一次存储诊断，status和精确可行性分别报告。无向量则candidate0；不从数值失败推出原盒/F32/Actor无解。不声称最优，除非另有精确最优性证明（当前没有）。

## 5. 唯一RN32、完整原模型与后验

147个Q各RN32一次，精确零保留输入符号；独立相邻值门，再逐word核实际F32→F64数组转换。B49原F64不动。E6完整副本只替Q147，确定性gzip保存后完整读回，核196head字与所有non-Q字段。失败候选也隔离保全，无clip、projection、修一格、邻点选择或重选。

必须全部通过：

1. 新1569状态所有合法行的精确有理后验；strict>、weak≥不变，逐行slack和失败完整保存。
2. 原P196完整196项R4、147项外盒。
3. 原46686独立完整后验：13165active原exact RHS，17116原常量，16404固定B trust，1半径。复用已资格loader/exact_final及38483保存有理数，不重编译旧矩阵、不重算旧B点积或log/tanh，不选新witness。常量继承还要求所有non-Q身份未变。

旧46686不进本次LP硬域，失败就不准入后续。保留原门，不靠放宽门让候选过关。

## 6. 舍入和真实Actor的边界

weak等号可能被RN32破坏，strict正τ也未必超过舍入误差。保持首次LP不加reserve，完整后验裁决。其失败不排除盒内存在其他F32点。

理论解释界：令每坐标r_j为盒内最大半ULP保守界，例如r_j=2^max(floor(log2 M_j)−24,−150)，M_j=max(|l_j|,|u_j|)，M_j=0时可取0。则每行误差≤Σ|A_ij|r_j。把该值加入LP会形成新的充分内域；本次不计算或使用该reserve，也不复用COMMON历史逐行reserve。

当前约束是精确实数读出+原保存固定terminal分数。即使全部存储门通过，也不能自动说原NumPy/BLAS Actor或native seq48动作相同。原n["w2"] @ H+b2与顺序RN64归约可能不同。只有全部门通过后，再单独冻结必要的saved-H实际头/严格误差桥及价值验证。本次Actor/body/sigmoid/native head/DP均0。

进一步根值结论需要实际动作与抽象计划绑定。净NDU还含任务fee、调用次数、风险和终止损失；Q147同架构没有新增head算子，但策略可能改变轨迹调用数。后继若准入，应同时报告这些固定目标项，不能仅报根均值。没有新OOS、任意law或部署收益结论。

## 7. 费用、失败与待绑定部分

分别记字节恢复/来源核验、H解码、公共编译结果继承、294端点、≤7845行、唯一LP、≤147候选RN32、模型读回、新逐行后验、旧46686、封包和父进程成本。历史COMMON/E6 Actor/DP/rootreach/六点门成本不能称免费。准备期错误额外F32检查单列，不改旧结果。

拟child45/46CPU、60wall、1GiB、一核单线程；实际venue/runtime仍待绑定。内部coop、HiGHS限时/迭代、输出分页须受硬预算约束；完整失败前缀保留，UNKNOWN不重投。完整请求由根节点读源及原字审阅后唯一派发。

## 首次求解前根审修订

仅将 HiGHS primal／dual feasibility tolerance 预先固定为 `1e-9`；保留原 `1e-7` 草稿及完整差异。原目标、20 秒内部时限、1000 次迭代上限与唯一求解调用不变。完整 E6 与 COMMON R3 的 canonical 非 Q 字段及 49 个原 F64 B 字的相等门必须在矩阵／求解前完成，唯一候选写后再复核。该提前门不新增参数选择。

## V2：已观察依赖修订，数学合同不变

V1 已实际启动一个子进程，在 runtime_before_model_inputs 因正常导入的 charset_normalizer 不在旧清单中而失败。未进入模型输入绑定、LP、候选舍入或原 46686 后验；该失败和 wait4/父层费用永久保留。

根明确授权的一次正常纯导入来源诊断已完成，包含原 NumPy/SciPy/linprog/threadpoolctl 导入和同一 libc cache 适配。完整 688 个模块、1199 个观察文件列出；16 个旧清单缺项均为已装 charset_normalizer 的实际 py、pyc 和两份 ELF；旧清单观察到的文件 0 不同。诊断自身 0 模型数据、0 显式 RNG 调用、0 solver/forward，实际费用单独保存。

V2 只在完整路径、字节数、SHA、owner/mode 的白名单中补这 16 项，不放开目录、不安装依赖、不修改系统文件。13 个 helper 全字相同；worker 与父监督器仅 KEY 字面量由 V1 改为 V2，逆替换后 AST 与全文均一致。新 profile 的 task source paths 和派生引用使用独立目录；新 claim/root 必须不存在，由根独立审核后派发。新子预算仍为 45/46 CPU、60 wall、1 GiB，累计 LP 和候选上限仍各 1。旧失败子进程和纯导入诊断不是免费工作，也不计成已进行 LP。

协议与父层逐字绑定旧失败三小件、Library/byte review、纯导入诊断完整源、原工具、结果及全来源列表。正常数据和数学目标、原 B49 F64、strict+tau/weak0、原盒、唯一 RN32 与完整旧门均不改变。
