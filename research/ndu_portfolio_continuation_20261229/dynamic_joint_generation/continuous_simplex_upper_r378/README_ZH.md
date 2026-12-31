# R378 Bernstein 第二次实际：保全恢复重复验证及保存结论窄审

## 1. 身份和执行性质

本件是 Root 明确授权的 **retention-recovery replication，实际运行序号 2**。第一次运行曾返回成功，但其 /tmp 原始目录和归档在环境重置中丢失；现存第一次结果摘要与哈希不能还原原始字节。本件没有将第二次输出称为第一次原件，没有修改第一次失败保全记录。

第二次只将已审 owner 的 ARCHIVE 改为恢复后、完全同 SHA 的输入 ZIP，将 OUT 改为独占 workspace 目录。原 owner 3,324 B / 3d5b0e35a3ef5e9f3716703e5c80c41034313e5f753a9b56b71bad5e4ce24624；后继 3,407 B / a92d352bd070b58a54e92aeadb3fd23179204a5d8ab165c15cbb0b6602e6bcfa。完整两行补丁和运行前 18 件源码核同见源包 blob 0451e416e54fce7f0870434d6abb58b2e6e7ad86，已完整读回。未改任何科学源码、菜单、精度、操作预算、450 秒子软门或 480 秒外部超时。

输入是原 dynamic ZIP：3,195,335 B / 31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0。它从已保存 Library 版本恢复；不是新模型采样。

## 2. 唯一第二次运行的实际结果

owner 退出 0，child_started=true、child_exit_code=0、complete=true，timeout=false，error=null。owner 71.44439933299873 秒，科学段 71.0027085019974 秒。原 stdout 629 B，stderr 0 B。

科学 RESULT：15,884 B / 68de7a42a649c0201660cde1ae89ae34b1e8d017554f44aa01264221820f46ae。状态 COMPLETE_GLOBAL_VERTEX_PROOF，15 个候选状态及 15 个独立核对状态均开始并完成；源前后完全相同，原输入后核相同，无 primary_failure 或 cleanup_failure。

两种实现实际比较 15,759 个有理区间：

| 保存量 | 数量 |
|---|---:|
| degree-8 均值系数 | 2,475 |
| 48 条一阶交换方向的两个端点族 | 11,520 |
| 24 条二阶交换方向的两个端点族 | 1,764 |
| 独立比较的符号矩 | 45 |

候选实际 Fraction 操作：add 2,617,323，multiply 3,471,534；独立核对实现 add 3,240,245，divide 215,178，multiply 3,443,200。两者最大有理操作数 104 bits，最大多项式项数分别 10,455 / 22,440。

这是新的精确代数验证工作。新模型、native、训练、provider、risk 求解、H inverse、isqrt 及原 runner import 全为 0；不能把这些零计数写成“没有进行新计算”。

## 3. 独立保存数据窄审

在第二次实际完整封存之后，另以 READ_SAVED_CONCLUSIONS.py 只读原 JSON。它没有导入候选或独立多项式生成器，也没有重新计算矩、导数或 Bernstein 系数；仅检查 byte pins、状态/方向索引、已保存区间大小关系、系数最小值、原核对计数以及已保存上下界的有理数相减。

本次保存读取实际完成 45,499 项检查，0 失败，读取 15,759 个系数区间。输出 SAVED_CONCLUSIONS_REVIEW.json 为 4,406 B / 2e2e543c0785471b57a259eb1e1e91187fbe0a902a67d89c8b8c62675fe11607。

所有方向族的保存下界均严格为正：

| 族 | 全部保存下界的最小值 | 所在状态/方向 |
|---|---|---|
| 一阶 | 18296791273412550653983 / 149418626997047368089600 ≈ 0.12245321511202288 | progress=1110，e3−e2，eight |
| 二阶 | 350476531656248374025389 / 172130258300598568039219200 ≈ 0.0020361122740209683 | progress=0000，e2−e3，eight |

这里的数是 8 Dμ−Dv 或 8 D²μ−D²v 等多项式族的系数界，不直接等于 F 的导数或 Hessian 下界。换回 F 的导数仍要使用原证明中的同一点 ψ 因子和共同 ψ 区间。正系数仅针对已冻结的完整 continuation 区间，不允许改成新的 continuation 或神经参数范围。

原点 STATE_0000 的一阶方向集合为空，因为没有“已完成坐标”；这是一项正确的空集合边界。其 6 条未完成坐标对在完整四坐标 face 上给出 1,008 个二阶端点族系数。仅剩一个未完成坐标的状态二阶方向为空，一阶方向负责严格移除完成坐标。审阅程序明确逐个验证了这两个边界，未以“有 15 个 PASS”替代完整方向覆盖。

## 4. 完整有限状态覆盖与连续控制结论

原 finite_fixture.py 的两例分别为 horizon=0 和 horizon=2，budget_cap=2、四个二元 progress、一个 context。因此原始完整状态数是 48 + 144 = 192。

对 horizon=2 的 144 个状态：

- budget=0 或 remaining=0 的 80 个状态直接 STOP；
- budget>0、remaining>0 且 progress=1111 的 4 个状态由 STOP=0、非负费用及负 reward 闭合；
- budget=1 或 remaining=1 的其余 45 个状态，由已审 ONE_STEP_VERTEX_THEOREM 的完整交换证明闭合；
- budget=2、remaining=2 的其余 15 个状态，正是本轮全部保存 Bernstein 记录。

horizon=0 的 48 个状态全部直接 STOP。没有遗漏一个未计算的高预算或更长时域状态；也没有把上述有限覆盖推广到 budget>2、remaining>2、其他 contexts 或其他 rates。

原一阶段证明先得到真实 V1 的保存区间；本轮把每个未知真实 V1 保留为区间内同一变量，合并符号依赖后向外包围系数。没有把区间中点当作真实 continuation。完成资源转移以及未完成 face 上的交换凸性将任意连续 simplex 动作推到一个未完成顶点，H 的严格递增只传递动作排序。顶点之间仍可存在并列；本件不声称选中的顶点在每个状态都唯一最优。

同一 profile 的全 payoff 盒满足 βD=283/1024<1，因此单调扩展与 original F0 在整个相关盒相等。该结论保持随机同事件费用在风险算子内、reward 在风险后且 H inverse 前、STOP 独立于 H 的原顺序。它是原递归目标的有限模型结论，不是把终端 episode law 扁平化后另算一次风险。

## 5. 初始 global gap 的精确接合

保存初始状态 progress=0000、budget=2、remaining=2 的 grid upper 与固定反馈策略 lower 为：

U = −54840195 / 268435456，
Lπ = −877443123 / 4294967296。

连续动作最大值由四顶点集合达到的充分条件现已在全部所需状态核通。故：

0 ≤ V*continuous − Vπ ≤ U−Lπ = 3 / 4294967296。

这不是使用区间中点的近似，也不是把同一 upper 当作 policy lower。其它 14 个二阶段节点的保存差距上界为 3/2^32 或 1/2^30；完整表在独立保存读取输出中。原 coarse upper=0 及其较宽 gap 原件不变，此处是有新依据的后继收紧。

此全局性只涉及冻结两 tick 模型的有限状态反馈策略和连续 allocation simplex。它不证明真实 encoder 充分性、实际全模态 decoder 质量、神经训练参数全局最优、数据分布外泛化或实际硬件费用模型。原目标也未计入本次额外代数审计的运行成本；RESULT 显式保留 actual_verification_cost_in_original_target=false。

## 6. 完整保全

第二次完整 ZIP 含 46 个成员：18 份冻结源、21 份科学产物、4 份原 owner 产物、后继 owner 源和外层 stdout/stderr。全部成员写入后逐件完整读回，与工作区原字节相等。

- ZIP：470,689 B / dca718390940d23d36dc34e3f54b047cf50ed8181161179ffc066a7c4b01f0db。
- 不可变完整文本包：blob e79be5a1c530776d3cd52ca69948ae3ab27c1a74，640,115 B / 217b1fa410e82c163dbbfbada2f9ada1c9f30a8bd03e597227380f274429f74c，完整 fetch 相等。包内含全部 46 件的 ZIP 精确 base64、逐件字节 pin、两行 owner delta 和明确 run_ordinal=2 的来源。
- Library：libfile_fde3_f-a1529fd931e08191bed78b1a94139ace_8da960a3c0b48191a74898256d846263；创建成功后本地 library-file-id/version xattrs 已设置并回读，ZIP SHA 未变。
- 工作区：/workspace/scratch/282018167c22/ndu_r378_simplex_upper_execution_v2/；保全目录 /workspace/scratch/282018167c22/ndu_r378_simplex_upper_retention_v2/。

本件没有移动普通 Git ref。第一次临时原件丢失仍作为事实保留，不能用这份第二次原件消去该保全失败。
