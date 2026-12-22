# 终端梯度共同 θ 九核心：独立静态审查

## 结论

CORE_DEL `0770e6a0bf7b5c770078b0d1b6f8f1c1bacf4629` 所列九核心的独立全文审查完成，未发现需要修改当前冻结核心的新增静态 blocker。此结论只覆盖核心；最终 21 源 warm/cold 载体、完整 source manifest、INPUT、stage、bootstrap、process 和 late binder 尚待完整闭包审查，不能凭核心 DEL 直接发射原生任务。

正常 Git 全文接收并核验本次 36 个对象、3,656,190 字节，包括九个新源、八个 before 源、实际 terminal 原件和既有独立评审。九个新源共 164,312 字节。纯 JS 同义数据核验实际执行 6,757 项并通过；另逐项确认七类 admission evidence 的大小/SHA 与源码 PINS 完全相同。没有 Python compile、模型、autograd、LP、H 或 ref 操作。

八个 before 源的顶层定义字节比较得到 58 个未变定义、21 个改变定义、6 个新增定义，无删除定义。该比较是完整函数/类文本比较，不是执行 Python AST，也不代替本次对九源全文的语义阅读。

## 1. 实际读取的核心与责任

| 源 | 最终 Git blob | 主要审查点 |
|---|---|---|
| anchored_norm_matrix.py | bd96fecf9b6c8477bbf005d935eb24a24bdcdf01 | 六块投影、新范数/缩放、全新 48×48 收缩 |
| contract_common_objectives.py | 28961855be5584b30185bdefc660e6d2c41166e5 | 同一 basis 的三目标 3×48 收缩，资源零 |
| certify_target_objectives.py | 7a0492e62144d2ff9f530edfbb57427e2daf2862 | 原单位精确弱对偶、无 elastic t、解析零 |
| solve_common_targets.py | 0fb5c1ad340ae1ce09890720061d7477916e2264 | 两次 LP、原始数值状态、一次 cleanup、失败零参考 |
| common_actual_family.py | 35384a095f39808457a898214500b093fe51d431 | 九角色冻结、真实 96 门、counts/membership、费用 |
| common_seed_admission.py | 9ceb8b179ecad17e381749344f3f3d5d76789538 | 完整历史 θF/θ0/κ/档案身份、实际 bank 解码 |
| common_selection.py | 29af077f0b43831ec12e1fdd47f5a426bf48393a | 当前零参考先准入、完整 cold 后有限族选择 |
| terminal_gradient_admission.py | af2391cdff387f4de074ee5a2822e47b749b5ead | 当前 terminal 原件、75 向量 ROOT 审计与 51 消费输入 |
| run_common_theta.py | 9f8b919a392d5c6988f5ba4410a07c72064e3b77 | 成本、两阶段流程、源闭包、cold 全字复算与空选择 |

两个数学后端保持先前终端版本：joint `14f1faff3bb5baea782a44177ea069b48f3b43b6`、collect `9f9be310766d9dffebd7336c936b8afbc80705e7`。本次不重新声称这些旧数学后端有新的原生执行。

## 2. 新 admission 与真实 terminal 证据相容

新入口固定原诊断 job 1a29abc53ea-d253-64b0，完整 COLLECTION SHA `94ee7c47cd9367c0dcbc4841b3691aa79b00dfadd9bcf7c15a49b463d67dd515`，共同 seed SHA `e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1`。

本复核对实际 JSON 做了独立数据同义核验：

- 完整 manifest 为 3,554 成员、556,825,937 字节；原任务为完成 exit0，scientific_training_completed=false。
- 八份完整 independent diagnostics 与 72 份 native diagnostic 全文均绑定原 manifest；144 个对偶比较、48 个根值比较、144 个终端差分比较按原 tolerances 重算通过。
- 每个 all16_sparse 有 73 个非零终端切向量。没有把原 finite probe 写成空探针，也没有增加方向或 epsilon。
- 48 个逐上下文质量梯度未平均；24 个目标 VJP 走 terminal channel；3 个目标均值已有一次、且只有一次顺序 /8。
- 原 ROOT 只读审计的 75 个向量身份、有限分类、115 个 policy 坐标统计、三个均值全字节复算结果与新 admission 一致。24 个 continuous_q 质量梯度的 policy 坐标确实非零；24 个固定 law 质量梯度、24 个目标梯度及 3 个均值的 policy 坐标为数值零。
- 8 个 resource 原上下文向量加 1 个 resource 均值均为数值零。带负零的不同哈希不能解释成非零梯度。
- 新任务只消费 48 质量向量加 3 均值，共 51 个完整 F64 文件、337,466,184 字节。新 native VJP 和新 gradient forward graph 都为 0。

原 496,273,800 字节梯度由 ROOT 在固定只读任务中全文读哈希；本审阅者接收的是完整 642,624 字节审计 JSON，未接收这些大向量原字节，也未再次读取远端 host。新任务仍会按所有 51 个完整原 SHA 在 host 上读取并多次核对；不能用本次 JS 数据复核替代该原生 I/O gate。

七类精确 evidence 为 manifest、collection、result、runtime、bank_ledger、gradient_audit、independent_review，源码大小与 SHA 均从真实正常 Git 原件验证。不能混用先前 proxy 梯度、旧 basis 或旧 LP 结果。

## 3. 投影、半径与共享空间

原四个保护块共 291,920 个参数，额外冻结 θF 的 policy_w / policy_b 共 115 个词。因此冻结 292,035，允许更新 535,088；不是旧 535,203。

投影在计算 gmax、归一化指数、represented-v 精确整数范数和基底缩放之前执行。全向量投影和流式 48×4096 投影使用同一六块区间；独立核对的并集是 [0,12304) 与 [14272,294003)，边界块和末尾不整块均一致。目标收缩重建完全相同的基底，质量矩阵是 G B，目标矩阵是三条已平均目标与 B 的收缩；不能给不同 arm 换 basis 或多做平均。

该 basis 至多是 48 维的提案表示。535,088 是可写坐标集合大小，不等于算法已优化了整个该维空间。精确范数是实际 represented-v 的范数；最后 ldexp、F64 累加、F32 写回仍有已声明的舍入误差，源码没有将它称为硬程序导数或完整全局范数证书。

所有 arm 从同一 θF 同时提案；radius admission 根据原 θ0 精确编辑范数和原 nominal rho，最终每个 F32 checkpoint 重新用 exact_parameter_edit 从原 θ0 测量，要求平方距离 <=1/64。没有滚动半径中心、逐臂累积训练或修改 κ。

实际写回只修改非零方向坐标，显式保全所有零方向坐标的字节，包括负零；原保护块同时等于 θ0 与 θF 的字节，policy 块等于 θF 字节。资源方向的三个尺度都必须生成完整字节等于 θF 的 checkpoint。

保留的旧 remaining_radius / make_fresh_lp_input 辅助函数带有旧 anchor/elastic 提案语义；本轮 runner 不调用它们，实际使用 seed.admit 的当前半径与 build_target_model 的无 elastic 数据。不能拿旧辅助函数的记录说明本轮实际调用。

## 4. 两个 LP 与解析资源零的证明边界

本轮 represented 目标模型为

P_a = max v_a^T c,  subject to A c >= d, ||c||_1 <= 1,

其中 d 是原签名 κ−Q(θF)，保留负 slack，所有 d<=0，因此 c=0 可行。文本行保留为原零行；fine64 行只使用 continuous 提案梯度，其独立真实门仍须逐候选评价。

对任意 z>=0 和可行 c，

v^T c <= (v+A^T z)^T c − z^T d
       <= ||v+A^T z||∞ − z^T d。

源码从数值 quality marginal 及正的 dyadic 缩放恢复原单位 z，用精确 Fraction 计算上下界；不添加 sum(z)<=1。精确乘积数仍为三套固定算术共 28,368。它证明的是保存的 F64 A/v 所代表的线性模型界，不证明这些 F64 数等于数学网络导数。

mean、NDU 各一次 linprog；resource 分支在 LP 调用前处理，实际 solver_calls 必须为 2。失败、warning 不符或 cleanup 不可行保留数值原件，candidate_available=false，对应 arm 使用显式零参考；不重试 LP，不把失败写成成功求解。数值小系数筛选、缩放、容差与一次 cleanup 均保留记录。

固定实际 law 下，资源终端仅依赖深度，参数梯度为零；新完整收缩还要求 resource 的 48 项全为数值零。取 v_resource=0、z=0，则 represented 模型最大值上下界都为 0；c=0 是一个规范最优点，并非唯一最优点。该证明不表示可变 Hamilton law 或任意策略下资源已全局最优。真正执行费用与该 expected terminal fee 也须继续分列。

## 5. 三种质量语义与真实可行性门

48 个质量方向不是 96 个硬约束的真梯度。24 个 continuous_q 方向包含 law 与终端切向量；24 个 legacy_fixed_mass_terminal 固定实际叶质量。fine64 提案映射明确是 continuous surrogate。所有候选最终仍要逐位置计算原 3 laws ×8 contexts ×4 modes=96 个精确不等式；任何 unavailable 位置按未通过处理，没有事后容差或 threshold 改写。

eligible 同时要求：

- 全部原 96 门；
- 全部 laws/profiles 可用、没有 domain_failure 或 incomplete_path；
- 全部实际文本字节和质量为原要求、五个动作全部合法；
- 原 θ0 半径与冻结 policy；
- 72 个实际 legacy integer-count 节点不变；
- 原 root classes 与 global child leaf-membership 分区不变。

冻结 policy 参数本身不能保证 counts，因为上游 h 仍会变；代码确实比较候选执行产生的 counts。仅 counts 相同也不能代替公共分区条件，代码分别核对 membership。原共同先验固定、对应叶序/深度固定且所有这些门通过时，primary legacy law 的条件概率与嵌套公共分区才保持一致。不能将该条件推到 continuous/fine64 law。

固定 law 的 NDU 单调性、曲率下界可以解释终端变化，但本轮未实现包含 F64 adjoint/J 与点积误差的严格区间证书。任何理论下界应用都仍需显式控制完整终端 delta、遗漏坐标以及近似导数误差；不能把本次 finite native probe 当作全 Jacobian 或全 θ 凹性证明。

## 6. 当前零参考与历史 θF 的分离

实际 family.evaluate_candidate 沿用 inference_mode，但 loader 仍 training=True，且只冻结 policy。按当前 wrapper 三因素定义，它是 (I,E,F)=100；旧 producer 为 000，完整 product 为 111。本轮没有悄悄把三者宣称相同。字节相同的 θF 仍可能因实际数值路径差异而改变硬结果。

选择器先要求三个 resource 零角色本轮都 scientific_eligible，且三者 objectives / expected_fees 完全一致；之后才创建比较基准。比较所用 seed 的 mean、NDU 和 fee 全来自本轮实际零角色；历史 seed_member 的数值单独保存为 historical_seed_values。

若任何零参考不合格或三者数值不一致，返回 reference_not_reproduced、selection=None、selected=None、strict flag=false。九个实际端点和失败原件保留。外层实验仍可以 status=complete，因为固定实验菜单执行完整；ROOT 必须继续检查 selection_status 和 scientific eligibility，不能仅据外层 complete 宣称训练成功。

新候选若会变化 actual law 或分区，只能记录为本轮不合格，而不能用连续 surrogate 的预测收益覆盖该失败。反之，零参考成功也只是当前环境下的准入；不自动闭合产品 V5 的 95/96 问题。

## 7. 九角色、cold 和比较范围

菜单仍为 mean / NDU / resource ×(1,1/2,1/4)。全部 9 个 checkpoint 在第一份硬得分之前冻结；重复、零参考和失败候选不删除。实际 72 树、5,472 heads 与全部 864 质量位置必须完整保留。没有新的 heldout 访问、自动采用或 raw encoder forward。

warm 没有选择。cold 从同一完整冻结方向重新 F32 写回，验证全部 checkpoint/layout/edit，再重新执行 72 树；逐字比较全部 72 ZIP、9 assessment、9 structure、9 endpoint。原 warm job 身份、nonce、exit0、完整 durable 日志与 source closure 均须绑定后才接收。cold 不重新求解 LP、VJP 或 Gram；它证明对应冻结候选的独立实际重建，不等于独立优化器求解证明。

选择用原实际指标：mean 为精确均值最大，resource 为精确 expected fee 最小，NDU 以区间下界排序且明确未分离状态。严格优势标志要求选中 NDU 下界超过完整 eligible mean family 的 NDU 上界，包括当前 seed；不能把比较降为同一 lambda 或只比一个较弱 mean 候选。

该优势即使为 true，也只属于本次实际有限族和这 8 个 train contexts。若 mean LP 失败而对应角色成为零参考，不得称超过一个成功强 mean 优化器；即使其数值求解成功并有闭合证书，也只是在这 48-column 表示内的局部线性模型最优。没有全参数最优、统计显著、heldout 优势、任意 prompt 分布或连续时间 HJB 的结论。

## 8. 成本、载体待办与接收限制

每个 warm/cold 的 bank 入场 64 次 decode 通过 entered/returned 和 finally 恢复明确计入。实际生成另 5,472 次 decode，合计 5,536；4 种 codec routine 合计 21,952。warm 共享 51 原始向量、新 2,304 质量收缩、新 144 目标收缩及 2 LP，不能乘三虚报成本，也不能忽略共享成本。资源分支零是数学含义，不是 CPU 成本零。

预算未扩大：warm 工作 900 CPU /1200 wall 秒，cold 300 CPU /420 wall 秒，均为 2 GiB、swap0、单 CPU；出版限额仍分列。runner 先验证私有 TMPDIR，随后才导入 Torch；solver 在 SciPy 前验证同一私有目录。bootstrap 创建时机、容量和所有外部 H 参数须由最终载体 peer 再确认。

ROOT 仍须取得完整原 native 终态、manifest 与每一成员原件，并核实际最终成本。任何 hard kill、OOM、出版失败或不完整日志不能凭预期菜单补造成功记录。核心静态复核没有授权自动重试或增加方向。

## 附件

- 全部实际检查：`518b47016e07abb1192bdb92e7dd7c4f251020b4`，195,998 B，6,757 项通过。
- 纯 JS verifier：`296ce6281b643b080300f2a53237a1f2e016854c`，15,104 B；使用已存在的 3,103 B integrity helper `1fbd35d69d8e24fd9fa5d09de2212a68bf77990a`。
- 完整 before/new 定义差异及七类实际 evidence pins：`b46e2669e95885bea886d20e5bbb1c815f6df21f`，5,548 B。
- 独立 READSET 随本次交付列出全部正常对象及未覆盖范围。

原 N3/N4/terminal 证据不改。本审查只关闭这九个冻结核心的独立静态审查环节；新实际候选结果尚不存在。
