# Q147 共同旧保护与新根目标：一次 robust LP 的完整负结果

## 1. 本次结果

唯一冻结请求已由根节点执行一次，进程正常结束，完整原件保全成功。科学合同状态为完成，但 **没有取得候选**：HiGHS 返回 status 2，message 为 “The problem is infeasible”，迭代数 855；返回的 x、fun、slack、ineqlin marginals/residual 均为 null。因此本次候选数、候选 RN32 次数、新候选几何后验、新 5,086 比较后验和旧 46,686 完整候选后验均为零。

这个结果只记录求解器对本次保守装配 LP 的数值判断。没有保存精确 Farkas 乘子或精确矛盾支撑，不能宣称已经证明该连续 LP 精确不可行，更不能宣称原共同旧保护和六个根目标在整个原 F32 参数盒内无解。

进程和结果的两个通过字段含义不同：

| 字段 | 实际值 | 含义 |
|---|---:|---|
| PROCESS overall_passed | true | 唯一进程、资源、收尾和原件保全合同完成 |
| RESULT scientific_completed | true | 本次预定有限研究按合同完成，含完整数值负结果 |
| report.status | NO_FINITE_COMPLETE_SOLE_LP_ENDPOINT | 求解器没有提供完整有限的唯一末点 |
| report.stored_exact_gates_passed | false | 没有取得可验证的候选；不是把未运行的后验计成已运行失败 |
| errors / denied_events | 0 / 0 | 包括原 PID maps 收尾问题已经通过本次实际检查 |
| timeout / unknown_launch_outcome | false / false | 本次终态明确 |

证据：原 RESULT.json，4,531 B，SHA256 b079f7e5d7cc3332c831ea6cce90af4a5357649e1bbd798fb538b7e4ebfda04a；原 PROCESS_RECEIPT.json，60,758 B，SHA256 3e1d107c6253f49d41537bfc977ee8ecb8e85df9b0ea578943186b5635c7fbfc。

## 2. 本次问题与以前尝试的关系

参数仍是同一 147 个 continuation Q 权重与偏置，固定原 F64 B49、body 和其余全部字段。原 P196 为几何中心，使用原 P196 ± half 外盒的向内 F32 端点；没有改用 COMMON 中含历史 reserve 的额外收紧盒。预先的 49 个 B49 F64 word 比较、全部 non-Q 规范结构比较、原输入与保存支持绑定均通过。B49 没有重新量化。

旧保护与新目标在同一个 LP 中出现：

| 内容 | 数量 | 本次处理 |
|---|---:|---|
| 原 COMMON 活动行为不等式 | 13,165 | 全部进入 LP，使用 original_active_rhs，原 margin 不变 |
| 其中旧来源 / 后增来源 | 8,865 / 4,300 | 保留原顺序和身份，不去重 |
| 新固定支持 | 1,569 状态 | 六个目标动作，另外 1,563 个状态保留 E6 动作 |
| 新 first-legal 比较 | 5,086 | 全部进入 LP |
| 新 strict / weak | 2,506 / 2,580 | τ 只承载新 strict 的共同正裕量 |
| 新比较中不含 Q 系数的常量行 | 1,336 | 完整保留在 LP，常量语义不改 |
| 联合 LP 行数 / 列数 | 18,251 / 148 | 147 个绝对 Q 参数加 τ∈[0,1] |

完整原旧候选门仍是 46,686 项：13,165 活动行、17,116 常量、16,404 固定 B trust 和 1 个完整半径门。本次求解前已按原源检查 11,094 个旧常量、6,022 个后增常量、16,404 个固定 B trust；这 33,520 个既有标量检查通过，不等于一个新候选通过了完整 46,686 后验。候选半径和完整行为后验因无末点没有运行。

旧 V1 的 charset_normalizer 依赖失败、显式一次纯 import 诊断、旧 V2 的一个候选及其八个新弱比较失败和 517 个旧门失败均保持原样。本次是另一个明确预注册的共同 robust 问题，不是悄悄补跑旧请求或在旧候选周围挑点。

## 3. RN32 裕量的数学作用及限制

在同一向内 F32 盒 [L_j,U_j] 内，记 M_j=max(|L_j|,|U_j|)。若 M_j=0，则 r_j=0；否则使用

r_j = 2^max(floor(log2 M_j)−24,−150)。

这给出每个坐标从精确连续值舍入为 F32 的保守绝对误差界。对任一原行 a_i·q≥b_i，使用 E_i=Σ_j|a_ij|r_j，再把 b_i+E_i 向上包围为最小不小于它的有限 F64 数。新 strict 行另外减 τ；旧 margin 保留在原 b_i 中。旧行不以 τ 替换原 margin。

证明仅是条件命题：如果连续点精确满足这些收紧行，则存储后的 RN32 点满足相应原闭不等式；对新 strict 行，正 τ 还给出严格裕量。HiGHS 的 success、tolerance 或打印 slack 都不证明这个精确前提。实际存储后验始终是必需门。

RN32 cushion 产生的是充分子域。即使将来取得该收紧子域的精确不可行证明，也不能自动推出没有满足原未加 cushion 约束的 F32 点。保留行可以用于下一项精确障碍诊断，须把“原问题冲突”和“统一舍入 cushion 过于保守”分开。

本次原 A 系数向 F64 的转换逐项要求无损；旧原 RHS 加 cushion 后向 F64 只作保守向上收紧。此前旧 V2 的新 A/b 转换同样有无损门并已实际通过，旧报告若把未分解误差写成“浮点约束装配”，不应读成观测到了 A/b 近似损失。旧八个失败只证明保存的最终 F32 候选不合格；此前没有对 pre-RN 连续末点重做精确点积来分摊求解器残差和存储舍入贡献。本次不补做那个未授权计算。

## 4. 实际完成的工作量

| 工作 | 本次实际值 |
|---|---:|
| 原 codec 的 H word 检查 | 619,850 |
| 原 dense A word 检查及本次 reserve 扫描 | 各 1,935,255 |
| 原保存有理数重新解码 | 38,483 |
| 原盒 F32 定向端点检查 | 294 |
| 原盒 RN seed / 邻点修正 | 294 / 154 |
| 新选择支持 H word 解码 | 75,312 |
| 新保存六分数有限性 word 检查 | 9,414 |
| 新固定终止分数 Fraction 解码 | 4,707 |
| 坐标 RN32 cushion | 147 |
| 旧行 reserve 乘积与累计 | 各 695,261 |
| 新行 reserve 乘积与累计 | 各 219,912 |
| reserve 乘积合计 | 915,173 |
| 原 RHS 加 reserve | 18,251 |
| F64 RHS seed / 向上修正 | 18,251 / 8,541 |
| nextafter 调用 / 精确 F64 lift | 26,792 / 54,753 |
| 保守 RHS 方向检查 | 18,251 |
| LP 调用开始 / 返回 | 1 / 1 |
| LP 迭代 | 855 |
| 候选、候选 RN32、B49 RN32 | 0 / 0 / 0 |
| 新 Actor、forward、H、B dot、native head、DP、训练 | 全部 0 |

原盒的 294 个端点 RN seed 与候选的 RN32 不是同一计数。不能把前者记成产生了一个候选，也不能因为候选为零把原盒算术成本抹去。

真实 LP 矩阵保留为 72 个连续逻辑页，完整尺寸 18,251×148，原始 A 字节 21,609,184，b 字节 146,008。连同 objective 和 bounds，保留数值数组共 21,758,744 B。未取得求解后数组；原 OptimizeResult 的 22 个树节点以及 warning 全部保留。SciPy 的 warning 明写 threads/random_seed 被原样传给 HiGHS，没有在结果后换选项。

## 5. 成本与预算

| 阶段 | CPU 秒 | wall 秒 |
|---|---:|---:|
| 数值环境与源资格 | 1.446581894 | 1.457870541 |
| 原来源和保存支持绑定 | 0.375932203 | 0.374003787 |
| solver 前 non-Q / B49 身份门 | 0.055991566 | 0.056691881 |
| 原 COMMON codec 与固定标量门 | 0.865535355 | 0.872708246 |
| 原外盒向内 F32 端点 | 0.011998059 | 0.014011275 |
| 新支持保存 word 解码 | 0.140219077 | 0.140072770 |
| 新目标行构造 | 0.508825729 | 0.513803686 |
| 旧、新行精确 RN32 cushion | 8.631873614 | 8.716001399 |
| 数值装配、唯一 LP 与完整返回保全 | 4.274468908 | 4.304478506 |

最后一行包含数值矩阵装配、数组保全和返回处理，不能当作纯 HiGHS 求解时间。九个完成阶段 CPU 合计 16.311426405 秒；worker 全部 CPU 为 17.345723382 秒，包含阶段外的记录与结束核验。环境全字核验实际共 8,282 文件、553,528,130 B，包含开始与结束两次，不作为免费前处理。

独立父进程 wait4 原值：child user=15.320527 秒、system=2.256203 秒，合计 17.576730 秒。父进程从 START 到归档后的增量 CPU 为 0.958735177 秒，两者合计 **18.535465177 秒 CPU**；父层归档后 wall 为 **18.588814582 秒**。原 parent_initial_rusage、parent_final_rusage、归档前后计时范围均保留，不混同为同一个时钟边界。

资源保持 child 45/46 CPU 秒、60 wall 秒、1 GiB；唯一 solver time_limit=20 秒、maxiter=1,000、primal/dual tolerance=1e−9。没有扩大预算或追加调用。实际 raw work 为 30,114,470 B；完整归档含源、输入与控制，40,794,089 B。科学文件上限 64 MiB、原封包上限 80 MiB均未触发。

以前尝试的成本继续单列：旧 V1 child+parent 1.941828708 秒 CPU；显式纯 import 诊断 1.281483515 秒 CPU；旧 V2 child+parent 9.880975805 秒 CPU。三次明确科学进程共两次实际 LP、一个历史候选，再加独立 import 诊断，上述已记录进程 CPU合计 31.639753205 秒。此合计不包含根节点额外静态审阅、原件哈希、Library 上传等控制工作，不冒称研究总成本已经完整归集。

## 6. after-only 验证和保全

本次保全先保存完整 OUTPUTS.zip 和原 PROCESS_RECEIPT，再进行只读 after-only。

完整原档含 387 ZIP 成员；全部条目完整 SHA256、原本地字节和 ZIP CRC 一致。333 个 work 原件及 331 个 scientific 文件的完整索引关系、关闭/fsync状态均一致。另按保存索引逐页检查 18,251 reserve 行、5,086 新比较行、147 坐标 cushion、147 原盒行，以及所有 LP 数组页的连续位置、shape、dtype、字节长度和完整 SHA。

该检查没有重新计算 E、RHS、任何 Q/H 点积，没有读取新世界、运行求解器、模型、DP或 native。数值结论仍全部来自唯一实际进程。after-only 的脚本和自身控制成本独立保存。

主要证据：

- COMPLETE_BYTE_REVIEW.json：581 B，SHA256 0f2980eeb595b37fb6202a8e0e64930874dd608584d3777901acd50e155e3518。
- SAVED_PAGES_COUNTS_AND_BUDGET_REVIEW.json：5,481 B，SHA256 5c0b9cb833d340d50ea92c17d5cd77b677899dc882b481d0480b0571f5dbc429。
- 唯一请求：469 B，SHA256 8934bff015c2d91aa2e91f50d3dc6bf6765b19f03f59de46599d93376e690a90。
- 协议：21,944 B，SHA256 7f4771e7636367377a28a398bd0347208688bb6bacbd6d6a26c9c3d16479f321。
- 封套：15,244 B，SHA256 d1a89d7677e1312d52177be7286a1858ee704a9123c28f6d3d60a6fd680de6aa。

完整实际归档：
[OUTPUTS(20261221-211015).zip](https://chatgpt.com/library?file_id=libfile_fde3_f-2a2ed57854248191b1cfbf97a08d4517_8da960a3c0b48191a74898256d846263&account_id=personal)
，40,794,089 B，SHA256 e56c2a3473f88d14a08052b1a9a3285c7d13d22344f3a099ee2105d17df76567。

原进程回执：
[PROCESS_RECEIPT(20261221-211016).json](https://chatgpt.com/library?file_id=libfile_fde3_f-a8ecc356b6e48191a0562b577a945296_8da960a3c0b48191a74898256d846263&account_id=personal)
，60,758 B，SHA256 3e1d107c6253f49d41537bfc977ee8ecb8e85df9b0ea578943186b5635c7fbfc。

完整准备：
[Hepta_Q147_Joint_Robust_LP_Frozen_Preparation_20261221.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-fbb30cf70be48191ae840f6962b02a59_8da960a3c0b48191a74898256d846263&account_id=personal)
，8,289,951 B，SHA256 06d1fc99a73410fc11b012e91d2eb41044fe4185381a4e718e68a70d60e77dbe。

## 7. 后续问题的边界

下一项只能先设计有限精确障碍诊断：常量行、相同/相反法向的闭式矛盾，或者未来在明确新预算下取得并精确复核的对偶见证。当前没有乘子原件，不能从 status 2 臆造一个对偶证明。

诊断需要分别保存原未加 reserve 的旧+新约束，以及本次 guarded RHS；只有前者的精确矛盾才可能说明原共同目标本身冲突。仅后者冲突至多说明该充分 robust 子域无解。未找到简单支撑也不证明共同可行。原旧49世界与六个已曝光 IID 新目标没有找到同 world/H 的直接反向重复行，是来源对齐事实，不是共享147参数可实现性的证明。

本次还没有任何原 Actor 的 BLAS 语义桥、完整动作验收或价值/NDU结果。即使后续精确存储门通过，仍需独立建立原实际头语义、根可达价值、调用费用与风险边界；保存的六目标抽象价值结论不能代替一个实际权重候选。
